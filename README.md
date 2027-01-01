# Input Test Kit

[![Tests](https://github.com/kiajahan/input-test-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/kiajahan/input-test-kit/actions/workflows/tests.yml)

Does your code read `۳۰۰` as 300, refuse it, or quietly save 0?

People type numbers in many ways: `۳۰۰` in Persian, `३००` in Hindi, `12,5` in much of Europe, `１２５` on a Japanese keyboard. Refusing such input is fine. Turning it into a **different number without an error** is not, because nobody notices until a product is on sale for 0.

This kit has 106 inputs, most of them like these, and shows which ones come back wrong. It needs Python 3.9 or newer and no packages. Your own code can be in any language.

## Found with these inputs

- WooCommerce: product import saves `12٫5` as 125 ([report](https://github.com/woocommerce/woocommerce/issues/72928), [proposed fix](https://github.com/woocommerce/woocommerce/pull/72929))
- OpenCart: the product form saves `۳۰۰` as 0 and `12,5` as 12 ([report](https://github.com/opencart/opencart/issues/16158), [proposed fix](https://github.com/opencart/opencart/pull/16159))

## Try it

```sh
python kit.py examples/example.py
```

```
                      correct  refused     kept    WRONG accepted  skipped
float()                    30       17        0        0        0       16
strip_and_read()           15        9        0       32        0        7

WRONG: a different value came back, without an error
  strip_and_read(): "۱۲۳۴" should be 1234, got "0"  (any text gives this)  [int-persian]
  strip_and_read(): "12٫5" should be 12.5, got "125.0"  [sep-arabic-decimal-ascii]
  strip_and_read(): "-15" should be -15, got "15.0"  [plain-minus]
  strip_and_read(): "1O0" should be refused, got "10.0"  [refuse-letter-o]
```

(Shortened.) `strip_and_read()` deletes everything except `0-9` and the dot, then reads the rest. It is a common way to read a price.

## Test your own function

**Python**, in `my_checks.py`:

```python
from kit import run
from my_shop import parse_price

run({'parse_price': ('number', parse_price)})
```

**PHP**, in `my_checks.php`:

```php
<?php
require '/path/to/input-test-kit/kit.php';

run( array( 'parse_price' => array( 'number', 'parse_price' ) ) );
```

**JavaScript** (Node.js), in `my_checks.mjs`:

```js
import { run } from '/path/to/input-test-kit/kit.mjs';

run( { parsePrice: [ 'number', parsePrice ] } );
```

Async functions work too.

Then run `python kit.py my_checks.py` (or `.php`, `.mjs`). If PHP or Node.js isn't on your path, give the full command: `python kit.py -- /path/to/php my_checks.php`.

| Kind | Your function gets | It should return |
|---|---|---|
| `number` | whole and decimal numbers | the number |
| `integer` or `decimal` | only one of the two | the number |
| `exact` | numbers that are too big or too long for a normal decimal type, such as `9007199254740993` | exactly that number |
| `date` | dates | a date, or text like `2026-12-29` |
| `phone`, `postcode` | the text and a country code, such as `EG` | the number in plain digits |
| `text` | names and other text | the same text |

Use `exact` for numbers that may not change at all, such as order numbers. `Number()` in JavaScript and `float()` in Python round them without an error. For a price that is usually fine, so `number` does not test it.

An exception, `null`, `None`, `false` or `NaN` counts as "refused".

## What the results mean

| Result | Meaning |
|---|---|
| correct | The right value came back. |
| refused | No value came back. This is safe: you can show an error. If the error looks like a mistake in your function, it is listed under "crashed". |
| kept | The text came back as it was typed. Check what your code does with it next, above all with input that must be refused, such as `1O0`. |
| **WRONG** | A different value came back, without an error. |
| accepted | A wrong value that you chose to accept, see below. |
| skipped | Your function can't read the plain version either, such as `125,000`, so the special one says nothing. Look at the list: if the plain version gave a wrong value, that is a mistake too. |

"Any text gives this" means that `abc` gives the same value. Some functions do that on purpose, such as `(int)` in PHP. It is still a problem when that value is saved.

### Accept results you know about

A shop that only sells in the US may not care about `12,5`. Put the names from the square brackets before your file, and they no longer count as wrong:

```sh
python kit.py --accept comma-decimal,comma-decimal-dot-group my_checks.py
```

`comma-*` accepts all names that start with `comma-`. It applies to every function in the file. For one function, write its name first: `--accept parse_price:comma-decimal`.

### Run only some of the inputs

```sh
python kit.py --only "date,comma-*" my_checks.py
```

Use a kind from the table or a name from the square brackets. A function without a matching input is not in the table then.

### Get a JSON report

```sh
python kit.py --json report.json my_checks.py
```

The table is printed as usual, and the file has every result:

```json
{
 "format": 1,
 "kit_version": "0.2.0",
 "exit_code": 1,
 "functions": {"parse_price": {"correct": 15, "refused": 9, "kept": 0, "wrong": 32, "accepted": 0, "skipped": 7, "tested": true}},
 "results": [
  {"function": "parse_price", "id": "comma-decimal", "kind": "decimal", "why": "decimal comma", "input": "12,5",
   "expected": "12.5", "got": "125.0", "verdict": "wrong", "control": "12.5", "control_got": "12.5", "error": null, "crash": null}
 ]
}
```

`expected` is `null` when the input must be refused, and `got` is `null` when it was. No file is written if the checks could not run. An older report is replaced, any other existing file is not.

### Use it in automatic tests

| Exit code | Meaning |
|---|---|
| 0 | Nothing wrong. |
| 1 | At least one wrong value. |
| 2 | The checks could not run, or a function did not read a single plain version and so was not tested. |

With `--strict`, kept text and crashes give exit code 1 too: `python kit.py --strict my_checks.py`.

In GitHub Actions:

```yaml
- run: git clone --depth 1 --branch v0.2.0 https://github.com/kiajahan/input-test-kit ../input-test-kit
- run: python ../input-test-kit/kit.py my_checks.py
```

## What is in the 106 inputs

- digits in Persian, Arabic, Hindi, Bengali, Thai, Khmer, Burmese and full-width form
- decimal and thousands signs: `12٫5`, `12,5`, `1.250,50`, `1,25,000`, `1’250.50`
- real minus signs and invisible characters that come along with copy and paste
- dates, phone numbers and postcodes
- names and text that must not change, such as `علی‌رضا` and `Zoë`
- a few plain numbers: `-15`, `12.5`, `1,250.50`, `3000000000`
- numbers that lose digits in a 64-bit float or integer, for the kind `exact`
- input that must be refused: `1O0` with the letter O, `12.5.3`, and days that don't exist. PHP's `strtotime()` and JavaScript's `new Date()` read `2026-02-30` as 2 March.

They are in [cases.json](cases.json), and [make_cases.py](make_cases.py) shows how each one was made. An input like `1,250` is left out on purpose, because it can mean two different numbers.

## Other languages

Your program gets two file names: the cases, and where to write the results. For each case, call your function three times and write a JSON list of these:

```json
{"name": "parse_price", "id": "int-persian", "got": "0", "control": "1234", "garbage": "0"}
```

`got` is the answer for `input`, `control` for `control`, and `garbage` for the text `abc`. Write numbers with all their digits, not as `9.2e+18`. Use `null` when the input was refused. You can add `error` with the error message for `control`, and `crash` with the one for `input` if it looks like a mistake in the function. Then run `python kit.py -- your command`.

## Run the tests

```sh
python -m unittest discover tests
```

The PHP and JavaScript tests are skipped if `php` or `node` isn't on your path. Set `KIT_PHP` or `KIT_NODE` to the full path to run them.

## Contributing

New inputs are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md). Changes are in [CHANGELOG.md](CHANGELOG.md).

## Licence

[MIT](LICENSE)
