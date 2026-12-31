# phi_scan

Patient data that should never have reached the logs.

A healthcare product handles records properly and then writes the whole request body to the
log for debugging. It sits there in plain text, ships to a log service, and outlives the
request by a year. Nobody notices, because the feature works.

This reads application logs and reports the lines carrying patient identifiers, so the fix is
a specific line rather than a policy reminder.

## Run it

```bash
python3 phi_scan.py app.log
python3 phi_scan.py --selftest
```

## What it looks for

- Indian mobile numbers, with or without the country code
- Aadhaar-shaped numbers
- email addresses
- a labelled medical record number or UHID
- a labelled date of birth
- a name attached to a `patient` or `name` field

Two details that matter in practice:

- **One span is one identifier.** A twelve digit phone with its country code is not also an
  Aadhaar number, so overlapping matches are dropped rather than double counted.
- **Already masked values are left alone.** A line carrying `[redacted]` or `***` next to the
  value is not reported, so a log that already redacts does not drown in noise.

## Limits

It is a detector, not a classifier: it will miss a patient name written without a label, and
it can flag a clinic's own support number. It reads one log file at a time rather than a live
stream, so it belongs in the pipeline that writes logs, or in a review of what the pipeline
already wrote.

Python 3 standard library only.

Deepak Adhikari - https://deepak-ai369.github.io
