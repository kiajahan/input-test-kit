"""Input test kit: finds functions that turn international input into a wrong value without an error.

    python kit.py my_checks.py            also .php, .js and .mjs files
    python kit.py -- ruby my_checks.rb    any other command

Exit code: 0 = nothing wrong, 1 = at least one WRONG result, 2 = the checks could not run.
"""
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from decimal import Decimal, InvalidOperation

HERE = pathlib.Path(__file__).resolve().parent
CASES = HERE / 'cases.json'
PROGRAMS = {'.py': sys.executable, '.php': 'php', '.js': 'node', '.mjs': 'node'}
KINDS = ('number', 'integer', 'decimal', 'date', 'phone', 'postcode', 'text')
VERDICTS = ['correct', 'refused', 'kept', 'WRONG', 'skipped']


# ---- For your own checks in Python: from kit import run ----

def run(checks):
    """checks = {'name': (kind, function)}. kind: number, integer, decimal, date, phone, postcode or text."""
    cases = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding='utf-8'))
    results = []
    for name, (kind, function) in checks.items():
        if kind not in KINDS:
            raise SystemExit(f'{name}: unknown kind "{kind}". Use one of: {", ".join(KINDS)}.')
        for case in cases:
            if case['type'] not in (('integer', 'decimal') if kind == 'number' else (kind,)):
                continue
            extra = (case['country'],) if 'country' in case else ()
            row = {'name': name, 'id': case['id']}
            for key, text in (('got', case['input']), ('control', case['control']), ('garbage', 'abc')):
                row[key] = _answer(function, text, extra)
            results.append(row)
    pathlib.Path(sys.argv[2]).write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8')


def _answer(function, text, extra):
    """The returned value as text, or None when the function refused the input."""
    try:
        value = function(text, *extra)
    except Exception:
        return None
    if value is None or value is False or (isinstance(value, float) and math.isnan(value)):
        return None
    return str(value)


# ---- The verdict ----

def same(kind, value, expected):
    if kind in ('integer', 'decimal'):
        if not re.fullmatch(r'[-+0-9.eE]+', value):
            return False
        try:
            return Decimal(value) == Decimal(expected)
        except InvalidOperation:
            return False
    if kind == 'date':
        return re.fullmatch(re.escape(expected) + r'([T ]00:00\S*)?', value) is not None
    if kind in ('phone', 'postcode'):
        return re.sub(r'[\s\-()]', '', value) == expected
    return value == expected


def judge(case, row):
    """First the plain version must work. Without that, the check says nothing about the special input."""
    plain = case['control'] if case['type'] == 'text' else case['expected']
    if row['control'] is None or not same(case['type'], row['control'], plain):
        return 'skipped'
    if row['got'] is None:
        return 'refused'
    if same(case['type'], row['got'], case['expected']):
        return 'correct'
    if row['got'] == case['input']:
        return 'kept'
    return 'WRONG'


# ---- The command ----

def visible(text):
    """Show invisible characters and unusual spaces as \\u codes."""
    hidden = lambda ch: ch in '\u00a0\u061c\u202f\ufeff' or '\u200b' <= ch <= '\u200f' or '\u202a' <= ch <= '\u202e'
    return '"' + ''.join(f'\\u{ord(ch):04x}' if hidden(ch) else ch for ch in text) + '"'


def start(command):
    """Run the checks of one program and return its rows."""
    with tempfile.TemporaryDirectory(prefix='input-test-kit-') as folder:
        output = pathlib.Path(folder) / 'results.json'
        paths = [str(HERE)] + [p for p in [os.environ.get('PYTHONPATH')] if p]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths), PYTHONUTF8='1')
        try:
            done = subprocess.run(command + [str(CASES), str(output)], env=env, timeout=120)
        except FileNotFoundError:
            raise stop(f'Could not find the program "{command[0]}". Give its full path: python kit.py -- /path/to/{pathlib.Path(command[0]).name} your_file')
        except subprocess.TimeoutExpired:
            raise stop('The checks took longer than 2 minutes and were stopped.')
        if done.returncode or not output.exists():
            raise stop(f'The checks did not finish (exit code {done.returncode}). Does your file call run()?')
        return json.loads(output.read_text(encoding='utf-8'))


def stop(message):
    print(message, file=sys.stderr)
    return SystemExit(2)


def report(cases, rows):
    """Print the table and every wrong result. Returns the number of wrong results."""
    counts, wrong = {}, []
    for row in rows:
        verdict = judge(cases[row['id']], row)
        counts.setdefault(row['name'], dict.fromkeys(VERDICTS, 0))[verdict] += 1
        if verdict == 'WRONG':
            wrong.append(row)
    width = max([len(name) for name in counts] + [8])
    print(f'{len(rows)} checks\n')
    print(' ' * width + ''.join(f'{v:>9}' for v in VERDICTS))
    for name, count in counts.items():
        print(f'{name:<{width}}' + ''.join(f'{count[v]:>9}' for v in VERDICTS))
    if wrong:
        print('\nWRONG: a different value came back, without an error')
    for row in wrong:
        case = cases[row['id']]
        note = '  (any text gives this)' if row['got'] == row['garbage'] else ''
        print(f"  {row['name']}: {visible(case['input'])} should be {case['expected']}, got {visible(row['got'])}{note}")
    return len(wrong)


def main(arguments):
    if not arguments or arguments[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    if arguments[0] == '--':
        command = arguments[1:]
    else:
        program = PROGRAMS.get(pathlib.Path(arguments[0]).suffix.lower())
        if not program:
            raise stop('Unknown kind of file. Use: python kit.py -- your command')
        command = [program] + arguments
    if not command:
        raise stop('No command after "--".')
    cases = {case['id']: case for case in json.loads(CASES.read_text(encoding='utf-8'))}
    rows = start(command)
    if not rows:
        raise stop('No checks ran. Your file called run() without any checks.')
    return 1 if report(cases, rows) else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
