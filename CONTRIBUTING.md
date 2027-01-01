# Contributing

The most useful things to send are a new input that real people type, or a mistake this kit found in a public project.

## A new input

Open an issue or a pull request with:

- the input, and where people type it like this
- the right answer, and why there is only one. `1,250` is not in the kit, because it can mean 1250 or 1.25.
- a function that gets it wrong, if you know one

Inputs are added in `make_cases.py`. Then run:

```sh
python make_cases.py
python -m unittest discover tests
```

Please don't edit `cases.json` by hand.

## Code

The kit has no dependencies and should stay small. Please open an issue before you add a new option. A change to what counts as wrong needs a test.
