"""Input test kit: finds functions that turn international input into a wrong value without an error.

    python kit.py my_checks.py            also .php, .js and .mjs files
    python kit.py -- ruby my_checks.rb    any other command

    --accept comma-decimal,sep-*          results you know about and accept, put before the file

Exit code: 0 = nothing wrong, 1 = at least one WRONG result, 2 = the checks could not run or a function was not tested.
"""
import fnmatch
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
VERDICTS = ['correct', 'refused', 'kept', 'WRONG', 'accepted', 'skipped']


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
            for key, text in (('got', case['input']), ('garbage', 'abc')):
                row[key], _ = _answer(function, text, extra)
            row['control'], row['error'] = _answer(function, case['control'], extra)
            results.append(row)
    pathlib.Path(sys.argv[2]).write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8')


def _answer(function, text, extra):
    """The returned value as text, or None when the function refused the input. Then the error message, if any."""
    try:
        value = function(text, *extra)
    except Exception as error:
        return None, f'{type(error).__name__}: {error}'
    if value is None or value is False or (isinstance(value, float) and math.isnan(value)):
        return None, None
    return str(value), None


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


def plain_answer(case, row):
    """What the function did with the plain version, in words."""
    answer = 'refused' if row['control'] is None else f"got {visible(row['control'])}"
    return f"{visible(case['control'])} {answer}"


def report(cases, rows, accepted=()):
    """Print the table and the reasons. Returns the exit code."""
    counts, wrong, skipped, errors = {}, [], {}, {}
    for row in rows:
        verdict = judge(cases[row['id']], row)
        if verdict == 'WRONG' and row['id'] in accepted:
            verdict = 'accepted'
        counts.setdefault(row['name'], dict.fromkeys(VERDICTS, 0))[verdict] += 1
        if verdict == 'WRONG':
            wrong.append(row)
        if verdict == 'skipped':
            reasons = skipped.setdefault(row['name'], [])
            reason = plain_answer(cases[row['id']], row)
            if not reasons and row.get('error'):
                errors[row['name']] = ' '.join(row['error'].split())[:150]
            if reason not in reasons:
                reasons.append(reason)
    untested = [name for name, count in counts.items() if count['skipped'] == sum(count.values())]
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
        print(f"  {row['name']}: {visible(case['input'])} should be {case['expected']}, got {visible(row['got'])}{note}  [{row['id']}]")
    if len(skipped) > len(untested):
        print('\nskipped: your function does not read the plain version either')
    for name, reasons in skipped.items():
        if name not in untested:
            print(f'  {name}: ' + ', '.join(reasons))
    if untested:
        print('\nNOT TESTED: these did not read a single plain version. Is the function or its kind right?')
    for name in untested:
        print(f'  {name}: {skipped[name][0]}' + (f' ({errors[name]})' if name in errors else ''))
    return 2 if untested else 1 if wrong else 0


def accepted_ids(text, cases):
    """comma-decimal,sep-* as a set of ids. A name that fits nothing is a typing mistake."""
    found = set()
    for pattern in text.split(','):
        ids = fnmatch.filter(cases, pattern.strip())
        if not ids:
            raise stop(f'--accept: no input is called "{pattern.strip()}". The names are in cases.json.')
        found.update(ids)
    return found


def main(arguments):
    if not arguments or arguments[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cases = {case['id']: case for case in json.loads(CASES.read_text(encoding='utf-8'))}
    accepted = set()
    while arguments and arguments[0] == '--accept':
        if len(arguments) < 2:
            raise stop('No names after "--accept".')
        accepted |= accepted_ids(arguments[1], cases)
        arguments = arguments[2:]
    if not arguments:
        raise stop('No file with checks. Use: python kit.py --accept names my_checks.py')
    if arguments[0] == '--':
        command = arguments[1:]
    else:
        program = PROGRAMS.get(pathlib.Path(arguments[0]).suffix.lower())
        if not program:
            raise stop('Unknown kind of file. Use: python kit.py -- your command')
        command = [program] + arguments
    if not command:
        raise stop('No command after "--".')
    rows = start(command)
    if not rows:
        raise stop('No checks ran. Your file called run() without any checks.')
    return report(cases, rows, accepted)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
