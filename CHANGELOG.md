# Changelog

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
