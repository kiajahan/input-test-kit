"""Input test kit: finds functions that turn international input into a wrong value without an error.

    python kit.py my_checks.py            also .php, .js and .mjs files
    python kit.py -- ruby my_checks.rb    any other command

Options, put before the file:
    --only date,comma-*                   only these kinds or inputs
    --json report.json                    also write all results to a file
    --accept comma-decimal,sep-*          results you know about and accept, in every function
    --accept parse_price:comma-decimal    the same for one function
    --strict                              also fail when text was kept or a refusal looks like a crash

Exit code: 0 = nothing wrong, 1 = at least one WRONG result (--strict: or kept text or a crash), 2 = the checks could not run or a function was not tested.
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

VERSION = '0.2.0'
HERE = pathlib.Path(__file__).resolve().parent
CASES = HERE / 'cases.json'
PROGRAMS = {'.py': sys.executable, '.php': 'php', '.js': 'node', '.mjs': 'node'}
KINDS = ('number', 'integer', 'decimal', 'exact', 'date', 'phone', 'postcode', 'text')
# These usually mean a mistake in the function, not a decision to refuse the input.
CRASHES = (NameError, AttributeError, TypeError, LookupError, ZeroDivisionError, RecursionError, NotImplementedError, ImportError)
VERDICTS = ['correct', 'refused', 'kept', 'WRONG', 'accepted', 'skipped']


# ---- For your own checks in Python: from kit import run ----

def run(checks):
    """checks = {'name': (kind, function)}. kind: number, integer, decimal, exact, date, phone, postcode or text."""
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
            row['got'], _, row['crash'] = _answer(function, case['input'], extra)
            row['control'], row['error'], _ = _answer(function, case['control'], extra)
            row['garbage'], _, _ = _answer(function, 'abc', extra)
            results.append(row)
    pathlib.Path(sys.argv[2]).write_text(json.dumps(results, ensure_ascii=False), encoding='utf-8', errors='backslashreplace')


def _answer(function, text, extra):
    """The returned value as text, or None when the function refused the input. Then the error message, and again if it looks like a crash."""
    try:
        value = function(text, *extra)
    except Exception as error:
        message = f'{type(error).__name__}: {error}'
        return None, message, message if isinstance(error, CRASHES) else None
    if value is None or value is False or (isinstance(value, float) and math.isnan(value)):
        return None, None, None
    # Python writes 2 to the power of 63 as 9.223372036854776e+18. The float itself has all the digits.
    if isinstance(value, float) and abs(value) >= 1e16 and value.is_integer():
        value = int(value)
    return str(value), None, None


# ---- The verdict ----

def same(kind, value, expected):
    if kind in ('integer', 'decimal', 'exact'):
        if not re.fullmatch(r'[-+0-9.eE]+', value):
            return False
        try:
            return Decimal(value) == Decimal(expected)
        except InvalidOperation:
            return False
    if kind == 'date':
        return re.fullmatch(re.escape(expected) + r'([T ]00:00(:00(\.0+)?)?(Z|[+-](0\d|1[0-4]):?[0-5]\d)?)?', value, re.ASCII) is not None
    if kind in ('phone', 'postcode'):
        return re.sub(r'[\s\-()]', '', value) == expected
    return value == expected


def judge(case, row):
    """First the plain version must work. Without that, the check says nothing about the special input."""
    plain = case['control'] if case['type'] == 'text' else case.get('control_value', case['expected'])
    if row['control'] is None or not same(case['type'], row['control'], plain):
        return 'skipped'
    if row['got'] is None:
        return 'refused'
    if case['expected'] is not None and same(case['type'], row['got'], case['expected']):
        return 'correct'
    if row['got'] == case['input']:
        return 'kept'
    return 'WRONG'


# ---- The command ----

def visible(text):
    """Show invisible characters and unusual spaces as \\u codes."""
    hidden = lambda ch: ch in '\u00a0\u061c\u202f\ufeff' or '\u200b' <= ch <= '\u200f' or '\u202a' <= ch <= '\u202e'
    return '"' + ''.join(f'\\u{ord(ch):04x}' if hidden(ch) else ch for ch in text) + '"'


def start(command, cases):
    """Run the checks of one program with these cases and return its rows."""
    with tempfile.TemporaryDirectory(prefix='input-test-kit-') as folder:
        selected, output = pathlib.Path(folder) / 'cases.json', pathlib.Path(folder) / 'results.json'
        selected.write_text(json.dumps(list(cases.values()), ensure_ascii=False), encoding='utf-8')
        paths = [str(HERE)] + [p for p in [os.environ.get('PYTHONPATH')] if p]
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(paths), PYTHONUTF8='1')
        try:
            done = subprocess.run(command + [str(selected), str(output)], env=env, timeout=120)
        except FileNotFoundError:
            raise stop(f'Could not find the program "{command[0]}". Give its full path: python kit.py -- /path/to/{pathlib.Path(command[0]).name} your_file')
        except subprocess.TimeoutExpired:
            raise stop('The checks took longer than 2 minutes and were stopped.')
        if done.returncode or not output.exists():
            raise stop(f'The checks did not finish (exit code {done.returncode}). Does your file call run()?')
        try:
            return json.loads(output.read_text(encoding='utf-8'))
        except ValueError as error:
            raise stop(f'The results are not valid JSON: {error}')


def check_rows(rows, cases):
    """Rows can come from any program, so look at them before they are used."""
    if not isinstance(rows, list):
        raise stop('The results must be a JSON list.')
    if not rows:
        raise stop('No checks ran. Your file called run() without any checks, or --only left none for it.')
    for number, row in enumerate(rows, 1):
        problem = None
        if not isinstance(row, dict):
            problem = 'is not an object'
        elif not isinstance(row.get('name'), str):
            problem = 'needs a "name"'
        elif not isinstance(row.get('id'), str) or row['id'] not in cases:
            problem = f'has an unknown id: {row.get("id")}'
        else:
            for key in ('got', 'control', 'garbage'):
                if key not in row:
                    problem = f'has no "{key}"'
            for key in ('got', 'control', 'garbage', 'error', 'crash'):
                if not isinstance(row.get(key), (str, type(None))):
                    problem = f'has a "{key}" that is not text or null'
        if problem:
            raise stop(f'Result {number} {problem}.')


def stop(message):
    print(message, file=sys.stderr)
    return SystemExit(2)


def plain_answer(case, row):
    """What the function did with the plain version, in words."""
    answer = 'refused' if row['control'] is None else f"got {visible(row['control'])}"
    return f"{visible(case['control'])} {answer}"


def short(message):
    return ' '.join(message.split())[:150]


def add_verdicts(cases, rows, accepted):
    for row in rows:
        row['verdict'] = judge(cases[row['id']], row)
        if row['verdict'] == 'WRONG' and ((None, row['id']) in accepted or (row['name'], row['id']) in accepted):
            row['verdict'] = 'accepted'


def check_json_file(path):
    """A new file or an older report. Any other file could be somebody's data."""
    if not path.lower().endswith('.json'):
        raise stop(f'--json: the name must end in .json: {path}')
    if not os.path.lexists(path):
        return
    try:
        old = json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        old = None
    if not (isinstance(old, dict) and 'kit_version' in old and isinstance(old.get('results'), list)):
        raise stop(f'--json: {path} exists and is not a report of this kit, so it was not replaced. Choose another name.')


def write_json(path, cases, rows, exit_code):
    """All results in one file, for other programs. "format" changes only when old readers would break."""
    functions = {}
    for row in rows:
        counts = functions.setdefault(row['name'], dict.fromkeys((v.lower() for v in VERDICTS), 0))
        counts[row['verdict'].lower()] += 1
    for counts in functions.values():
        counts['tested'] = counts['skipped'] < sum(counts.values())
    results = []
    for row in rows:
        case = cases[row['id']]
        results.append({
            'function': row['name'], 'id': row['id'], 'kind': case['type'], 'why': case['why'],
            'input': case['input'], 'expected': case['expected'], 'got': row['got'], 'verdict': row['verdict'].lower(),
            'control': case['control'], 'control_got': row['control'], 'error': row.get('error'), 'crash': row.get('crash'),
        })
    data = {'format': 1, 'kit_version': VERSION, 'exit_code': exit_code, 'functions': functions, 'results': results}
    try:
        pathlib.Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', errors='backslashreplace')
    except OSError as error:
        raise stop(f'--json: could not write the file: {error}')


def report(cases, rows, strict=False):
    """Print the table and the reasons. Returns the exit code."""
    counts, wrong, kept, crashed, skipped, errors = {}, [], [], [], {}, {}
    for row in rows:
        verdict = row['verdict']
        counts.setdefault(row['name'], dict.fromkeys(VERDICTS, 0))[verdict] += 1
        if verdict == 'WRONG':
            wrong.append(row)
        if verdict == 'kept' and cases[row['id']]['expected'] is None:
            kept.append(row)
        if verdict == 'refused' and row.get('crash'):
            crashed.append(row)
        if verdict == 'skipped':
            reasons = skipped.setdefault(row['name'], [])
            reason = plain_answer(cases[row['id']], row)
            if not reasons and row.get('error'):
                errors[row['name']] = short(row['error'])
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
        right = 'refused' if case['expected'] is None else case['expected']
        print(f"  {row['name']}: {visible(case['input'])} should be {right}, got {visible(row['got'])}{note}  [{row['id']}]")
    if kept:
        print('\nkept: this is not a number or date, but it came back as it was typed')
    for row in kept:
        print(f"  {row['name']}: {visible(row['got'])}  [{row['id']}]")
    if crashed:
        print('\ncrashed: counted as refused, but the error looks like a mistake in the function')
    for name in dict.fromkeys(row['name'] for row in crashed):
        found = [row for row in crashed if row['name'] == name]
        more = f' and {len(found) - 1} more' if len(found) > 1 else ''
        print(f"  {name}: {visible(cases[found[0]['id']]['input'])}{more} ({short(found[0]['crash'])})")
    if len(skipped) > len(untested):
        print('\nskipped: your function does not read the plain version either')
    for name, reasons in skipped.items():
        if name not in untested:
            print(f'  {name}: ' + ', '.join(reasons))
    if untested:
        print('\nNOT TESTED: these did not read a single plain version. Is the function or its kind right?')
    for name in untested:
        print(f'  {name}: {skipped[name][0]}' + (f' ({errors[name]})' if name in errors else ''))
    failed = wrong or strict and (crashed or any(count['kept'] for count in counts.values()))
    return 2 if untested else 1 if failed else 0


def accepted_ids(text, cases):
    """comma-decimal,parse_price:sep-* as a set of (function or None, id). A name that fits nothing is a typing mistake."""
    found = set()
    for pattern in text.split(','):
        function, _, name = pattern.strip().rpartition(':')
        ids = fnmatch.filter(cases, name)
        if not ids:
            raise stop(f'--accept: no input is called "{name}". The names are in cases.json.')
        found.update((function or None, id) for id in ids)
    return found


def only(text, cases):
    """The cases of --only: kinds such as date, or names such as comma-*."""
    found = set()
    for pattern in (part.strip() for part in text.split(',')):
        types = ('integer', 'decimal') if pattern == 'number' else (pattern,)
        ids = [id for id, case in cases.items() if case['type'] in types] or fnmatch.filter(cases, pattern)
        if not ids:
            raise stop(f'--only: no kind or input is called "{pattern}". Kinds: {", ".join(KINDS)}. The names are in cases.json.')
        found.update(ids)
    return {id: case for id, case in cases.items() if id in found}


def main(arguments):
    if not arguments or arguments[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cases = {case['id']: case for case in json.loads(CASES.read_text(encoding='utf-8'))}
    selected, accepted, strict, json_file = cases, set(), False, None
    while arguments and arguments[0] in ('--accept', '--json', '--only', '--strict'):
        option, arguments = arguments[0], arguments[1:]
        if option == '--strict':
            strict = True
            continue
        if not arguments:
            raise stop(f'Nothing after "{option}".')
        value, arguments = arguments[0], arguments[1:]
        if option == '--accept':
            accepted |= accepted_ids(value, cases)
        elif option == '--only':
            selected = only(value, cases) if selected is cases else {**selected, **only(value, cases)}
        else:
            check_json_file(value)
            json_file = value
    if not arguments:
        raise stop('No file with checks. Options go before the file: python kit.py --strict my_checks.py')
    if arguments[0] == '--':
        command = arguments[1:]
    else:
        program = PROGRAMS.get(pathlib.Path(arguments[0]).suffix.lower())
        if not program:
            raise stop('Unknown kind of file. Use: python kit.py -- your command')
        command = [program] + arguments
    if not command:
        raise stop('No command after "--".')
    rows = start(command, selected)
    check_rows(rows, selected)
    unknown = {function for function, _ in accepted if function} - {row['name'] for row in rows}
    if selected is cases:  # --only can leave a function without checks
        for function in unknown:
            raise stop(f'--accept: your file has no function called "{function}".')
    add_verdicts(cases, rows, accepted)
    if selected is not cases:
        print(f'--only: {len(selected)} of {len(cases)} inputs')
    exit_code = report(cases, rows, strict)
    if json_file:
        write_json(json_file, cases, rows, exit_code)
    return exit_code


if __name__ == '__main__':
    # A function can return half an emoji, which UTF-8 cannot hold.
    sys.stdout.reconfigure(encoding='utf-8', errors='backslashreplace')
    sys.exit(main(sys.argv[1:]))
