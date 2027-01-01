# Changelog

## 0.2.0

- `--json report.json` also writes all results to a file, for other programs
- `--only date,comma-*` runs only some kinds or inputs
- new kind `exact` for numbers that may not change at all, such as order numbers: 7 inputs that are too big or too long for a 64-bit float or integer
- new input for all number functions: `3000000000`, too big for a 32-bit integer
- PHP: decimal numbers are reported with all their digits; before, long ones were shortened to 14

## 0.1.1

- Python: division by zero and a few other errors are now listed as crashes too, so `--strict` fails on them
- a date with an impossible time zone, such as `+99:99`, no longer counts as correct

## 0.1.0

First release.

- 98 inputs: numbers, dates, phone numbers, postcodes and text in many scripts, plain numbers, and input that must be refused
- helpers for Python, PHP and JavaScript, also async functions; any other language through a JSON file
- finds wrong values that came back without an error
- shows functions that were never really tested, refusals that look like a crash, and the reason for skipped inputs
- `--accept` for results you know about, `--strict` to also fail on kept text and crashes
