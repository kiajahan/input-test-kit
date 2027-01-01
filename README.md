# Input Test Kit

Does your code read `۳۰۰` as 300, refuse it, or quietly save 0?

People type numbers in many ways: `۳۰۰` in Persian, `३००` in Hindi, `12,5` in much of Europe, `１２５` on a Japanese keyboard. Refusing such input is fine. Turning it into a **different number without an error** is not, because nobody notices until a product is on sale for 0.

This kit gives your function 89 such inputs and shows which ones come back wrong. It needs Python 3.9 or newer and no packages. Your own code can be in any language.

## Try it

```sh
python kit.py examples/example.py
```

```
                      correct  refused     kept    WRONG  skipped
float()                    27       13        0        0       16
strip_and_read()           12        8        0       29        7

WRONG: a different value came back, without an error
  strip_and_read(): "۱۲۳۴" should be 1234, got "0"  (any text gives this)
  strip_and_read(): "12٫5" should be 12.5, got "125.0"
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

Then run `python kit.py my_checks.py` (or `.php`, `.mjs`). If PHP or Node.js isn't on your path, give the full command: `python kit.py -- /path/to/php my_checks.php`.

| Kind | Your function gets | It should return |
|---|---|---|
| `number` | whole and decimal numbers | the number |
| `integer` or `decimal` | only one of the two | the number |
| `date` | dates | a date, or text like `2026-12-29` |
| `phone`, `postcode` | the text and a country code, such as `EG` | the number in plain digits |
| `text` | names and other text | the same text |

An exception, `null`, `None`, `false` or `NaN` counts as "refused".

## What the results mean

| Result | Meaning |
|---|---|
| correct | The right value came back. |
| refused | No value came back. This is safe: you can show an error. |
| kept | The text came back as it was typed. Check what your code does with it next. |
| **WRONG** | A different value came back, without an error. |
| skipped | Your function can't read the plain version either, such as `125,000`, so the special one says nothing. |

"Any text gives this" means that `abc` gives the same value. Some functions do that on purpose, such as `(int)` in PHP. It is still a problem when that value is saved.

The command ends with exit code 1 if anything is wrong, so you can use it in automatic tests.

## What is in the 89 inputs

- digits in Persian, Arabic, Hindi, Bengali, Thai, Khmer, Burmese and full-width form
- decimal and thousands signs: `12٫5`, `12,5`, `1.250,50`, `1,25,000`, `1’250.50`
- real minus signs and invisible characters that come along with copy and paste
- dates, phone numbers and postcodes
- names and text that must not change, such as `علی‌رضا` and `Zoë`

They are in [cases.json](cases.json), and [make_cases.py](make_cases.py) shows how each one was made. An input like `1,250` is left out on purpose, because it can mean two different numbers.

## Other languages

Your program gets two file names: the cases, and where to write the results. For each case, call your function three times and write a JSON list of these:

```json
{"name": "parse_price", "id": "int-persian", "got": "0", "control": "1234", "garbage": "0"}
```

`got` is the answer for `input`, `control` for `control`, and `garbage` for the text `abc`. Use `null` when the input was refused. Then run `python kit.py -- your command`.

## Found with these inputs

- WooCommerce: product import saves `12٫5` as 125 ([report](https://github.com/woocommerce/woocommerce/issues/72928), [proposed fix](https://github.com/woocommerce/woocommerce/pull/72929))
- OpenCart: the product form saves `۳۰۰` as 0 and `12,5` as 12 ([report](https://github.com/opencart/opencart/issues/16158), [proposed fix](https://github.com/opencart/opencart/pull/16159))

## Run the tests

```sh
python -m unittest discover tests
```

## Licence

[MIT](LICENSE)
