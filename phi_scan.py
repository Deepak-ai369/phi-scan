#!/usr/bin/env python3
"""phi_scan - patient data that should never have reached the logs.

A healthcare product handles patient records properly and then writes the whole request
body to the log for debugging, where it sits in plain text, gets shipped to a log service,
and outlives the request by a year. Nobody notices because the feature works.

This reads application logs and reports the lines carrying patient identifiers, so the
fix is a specific line rather than a policy reminder.

Usage:
    python3 phi_scan.py app.log
    python3 phi_scan.py --selftest
"""
import argparse
import re
import sys

PATTERNS = (
    ("indian mobile", re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")),
    ("aadhaar-like", re.compile(r"(?<!\d)\d{4}\s?\d{4}\s?\d{4}(?!\d)")),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("mrn", re.compile(r"\b(?:mrn|patient[_-]?id|uhid)\s*[:=]\s*[A-Za-z0-9-]{4,}", re.IGNORECASE)),
    ("date of birth", re.compile(r"\b(?:dob|date[_-]?of[_-]?birth)\s*[:=]\s*\d{2}[/-]\d{2}[/-]\d{4}", re.IGNORECASE)),
    ("labelled name", re.compile(r"[\"']?\b(?:patient|name)[\"']?\s*[:=]\s*[\"']?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+")),
)
SAFE_MARKERS = ("[redacted]", "***", "<redacted>")


def scan_line(line):
    """Which identifiers this line carries, ignoring ones already masked."""
    found = []
    lowered = line.lower()
    for label, pattern in PATTERNS:
        for match in pattern.finditer(line):
            if any(marker in lowered[max(0, match.start() - 12):match.end() + 12]
                   for marker in SAFE_MARKERS):
                continue
            found.append((match.start(), match.end(), label, match.group(0)))

    # One span is one identifier: a 12 digit phone is not also an Aadhaar number.
    found.sort()
    kept = []
    for start, end, label, text in found:
        if any(start < kept_end and end > kept_start for kept_start, kept_end, _, _ in kept):
            continue
        kept.append((start, end, label, text))
    return [(label, text) for _, _, label, text in kept]


def scan(text, max_examples=3):
    """Findings per line, plus a count by identifier type."""
    rows = []
    counts = {}
    for number, line in enumerate(text.splitlines(), start=1):
        findings = scan_line(line)
        if not findings:
            continue
        for label, _ in findings:
            counts[label] = counts.get(label, 0) + 1
        rows.append({"line": number,
                     "types": sorted({label for label, _ in findings}),
                     "examples": [value for _, value in findings][:max_examples]})
    return {"rows": rows, "counts": counts}


def report(text):
    result = scan(text)
    if not result["rows"]:
        return "no patient identifiers found in the log"
    lines = ["%d line(s) carry patient identifiers." % len(result["rows"])]
    lines.append("by type: %s" % ", ".join("%s %d" % kv for kv in sorted(result["counts"].items())))
    for row in result["rows"]:
        lines.append("  line %d: %s -> %s" % (row["line"], ", ".join(row["types"]),
                                              ", ".join(row["examples"])))
    return "\n".join(lines)


LOG = """2026-12-31 09:00:01 INFO booking created for patient_id: MRN-44821
2026-12-31 09:00:02 DEBUG request body {"name": "Ravi Kumar", "phone": "9876543210"}
2026-12-31 09:00:03 INFO reminder queued to +919876543210
2026-12-31 09:00:04 INFO user logged in, token=[redacted]
2026-12-31 09:00:05 WARN aadhaar 1234 5678 9012 failed verification
2026-12-31 09:00:06 INFO dob: 14/03/1990 loaded for profile
2026-12-31 09:00:07 INFO health check ok in 12ms
2026-12-31 09:00:08 ERROR mail to ravi.kumar@example.com bounced
2026-12-31 09:00:09 INFO appointment count 42 for clinic 7"""


def selftest():
    result = scan(LOG)
    by_line = {row["line"]: row for row in result["rows"]}

    assert by_line[2]["types"] == ["indian mobile", "labelled name"], by_line[2]
    assert 7 not in by_line, "health check line must stay clean"
    assert 9 not in by_line, "a clinic count is not an identifier"

    assert by_line[1]["types"] == ["mrn"], by_line[1]
    assert "indian mobile" in by_line[2]["types"], by_line[2]
    assert by_line[3]["types"] == ["indian mobile"], by_line[3]
    assert 4 not in by_line, "a redacted token is already safe"
    assert "aadhaar-like" in by_line[5]["types"], by_line[5]
    assert "date of birth" in by_line[6]["types"], by_line[6]
    assert by_line[8]["types"] == ["email"], by_line[8]

    assert result["counts"]["indian mobile"] == 2, result["counts"]
    assert scan("nothing to see here\nall clean")["rows"] == []

    text = report(LOG)
    assert text.startswith("6 line(s) carry patient identifiers."), text
    assert "no patient identifiers found" in report("clean line"), text
    print("all checks passed")


def main(argv):
    if "--selftest" in argv:
        selftest()
        return 0
    parser = argparse.ArgumentParser(description="Find patient identifiers in application logs.")
    parser.add_argument("path")
    args = parser.parse_args(argv[1:])
    with open(args.path, encoding="utf-8") as handle:
        print(report(handle.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
