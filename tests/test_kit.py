"""python -m unittest discover tests"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import kit
import make_cases

# Set KIT_PHP or KIT_NODE when the program is not on your path.
PHP = os.environ.get('KIT_PHP') or shutil.which('php')
NODE = os.environ.get('KIT_NODE') or shutil.which('node')

CASES = {case['id']: case for case in json.loads((ROOT / 'cases.json').read_text(encoding='utf-8'))}


def row(got, control, garbage=None):
    return {'got': got, 'control': control, 'garbage': garbage}


class Verdict(unittest.TestCase):
    def check(self, case, got, control, verdict):
        self.assertEqual(kit.judge(CASES[case], row(got, control)), verdict)

    def test_number(self):
        self.check('int-persian', '1234', '1234', 'correct')
        self.check('int-persian', '1234.0', '1234', 'correct')
        self.check('int-persian', None, '1234', 'refused')
        self.check('int-persian', '۱۲۳۴', '1234', 'kept')
        self.check('int-persian', '0', '1234', 'WRONG')
        self.check('int-persian', '', '1234', 'WRONG')
        self.check('comma-decimal', '125', '12.5', 'WRONG')

    def test_plain_version_must_work(self):
        self.check('int-persian', '0', '0', 'skipped')
        self.check('int-persian', '0', None, 'skipped')

    def test_date(self):
        self.check('date-persian', '2026-12-29 00:00:00', '2026-12-29', 'correct')
        self.check('date-persian', '2026-12-28', '2026-12-29', 'WRONG')
        for time in ('T00:00', 'T00:00:00Z', ' 00:00:00.000', 'T00:00:00+00:00', 'T00:00+14:00', 'T00:00-0930'):
            self.check('date-persian', '2026-12-29' + time, '2026-12-29', 'correct')
        for time in ('T00:00garbage', 'T00:001', 'T00:00:59', 'T00:00+99:99', 'T00:00+15:00', 'T00:00+01:60', 'garbage'):
            self.check('date-persian', '2026-12-29' + time, '2026-12-29', 'WRONG')

    def test_phone_and_text(self):
        self.check('phone-fullwidth', '03-1234-5678', '0312345678', 'correct')
        self.check('text-fa-half-space', 'علی‌رضا', 'Sara Smith', 'correct')
        self.check('text-fa-half-space', 'علیرضا', 'Sara Smith', 'WRONG')


    def test_must_be_refused(self):
        self.check('refuse-letter-o', None, '100', 'refused')
        self.check('refuse-letter-o', '1', '100', 'WRONG')
        self.check('refuse-letter-o', '1O0', '100', 'kept')
        self.check('refuse-feb-30', '2026-03-02', '2026-02-28', 'WRONG')
        self.check('refuse-nov-31', '2026-12-01', '2026-11-30', 'WRONG')
        self.check('refuse-nov-31', '2026-12-01', None, 'skipped')

    def test_plain_numbers(self):
        self.check('plain-minus', '-15', '1234', 'correct')
        self.check('plain-minus', '15', '1234', 'WRONG')
        self.check('plain-group', '1', '1250.5', 'WRONG')


    def test_exact(self):
        self.check('exact-over-2-53', '9007199254740993', '1234', 'correct')
        self.check('exact-over-2-53', '9007199254740992.0', '1234', 'WRONG')
        self.check('exact-over-64-bit', '9223372036854775807', '1234', 'WRONG')
        self.check('exact-over-64-bit', None, '1234', 'refused')
        self.check('exact-over-2-53-minus', '-9007199254740993', '-15', 'correct')
        self.check('exact-many-decimals', '0.12345678901234568', '12.5', 'WRONG')


class Cases(unittest.TestCase):
    def test_file_is_up_to_date(self):
        self.assertEqual(list(CASES.values()), make_cases.cases)

    def test_version_is_in_the_changelog(self):
        text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
        self.assertEqual(text.split('## ')[1].split()[0], kit.VERSION)

    def test_ids_are_unique(self):
        self.assertEqual(len(CASES), len(make_cases.cases))


class Command(unittest.TestCase):
    def run_kit(self, *arguments):
        """Returns the exit code and the printed lines."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kit.main([str(a) for a in arguments])
            except SystemExit as stopped:
                code = stopped.code
        return code, out.getvalue() + err.getvalue()

    def test_python_example(self):
        code, text = self.run_kit(ROOT / 'examples/example.py')
        self.assertEqual(code, 1)
        self.assertIn('strip_and_read(): "۱۲۳۴" should be 1234, got "0"  (any text gives this)', text)
        self.assertIn('strip_and_read(): "12٫5" should be 12.5, got "125.0"', text)

    @unittest.skipUnless(PHP, 'PHP is not installed')
    def test_php_example(self):
        code, text = self.run_kit('--', PHP, ROOT / 'examples/example.php')
        self.assertEqual(code, 1)
        self.assertIn('(float): "12,5" should be 12.5, got "12"', text)

    @unittest.skipUnless(NODE, 'Node.js is not installed')
    def test_javascript_example(self):
        code, text = self.run_kit('--', NODE, ROOT / 'examples/example.mjs')
        self.assertEqual(code, 1)
        self.assertIn('parseFloat(): "12,5" should be 12.5, got "12"', text)

    def test_unknown_kind_is_not_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            checks = pathlib.Path(folder) / 'my_checks.py'
            checks.write_text("from kit import run\nrun({'good': ('number', float), 'bad': ('price', float)})\n", encoding='utf-8')
            self.assertEqual(self.run_kit(checks)[0], 2)

    def run_checks(self, code, *options, name='my_checks.py', command=()):
        with tempfile.TemporaryDirectory() as folder:
            checks = pathlib.Path(folder) / name
            checks.write_text(code, encoding='utf-8')
            return self.run_kit(*options, *command, checks)

    def test_a_function_that_never_works_is_not_a_success(self):
        code, text = self.run_checks("from kit import run\nrun({'typo': ('number', lambda text: flot(text))})\n")
        self.assertEqual(code, 2)
        self.assertIn('NOT TESTED', text)
        self.assertIn('typo: "1234" refused (NameError: name \'flot\' is not defined)', text)
        # also when another function has normal results
        code, text = self.run_checks("from kit import run\nrun({'good': ('number', float), 'bad': ('number', lambda text: [float(text)])})\n")
        self.assertEqual(code, 2)
        self.assertIn('bad: "1234" got "[1234.0]"\n', text)

    def test_skipped_inputs_have_a_reason(self):
        code, text = self.run_checks("from kit import run\nrun({'float': ('number', float)})\n")
        self.assertEqual(code, 0)
        self.assertNotIn('NOT TESTED', text)
        self.assertIn('float: "125,000" refused, "1,250.75" refused', text)

    def test_accept(self):
        checks = "from kit import run\nrun({'us': ('number', lambda text: float(text.replace(',', '')))})\n"
        self.assertEqual(self.run_checks(checks)[0], 1)
        code, text = self.run_checks(checks, '--accept', 'comma-decimal')
        self.assertEqual(code, 1)
        self.assertNotIn('[comma-decimal]', text)
        self.assertIn('[comma-decimal-dot-group]', text)
        self.assertEqual(self.run_checks(checks, '--accept', 'comma-decimal,comma-decimal-dot-group')[0], 0)
        self.assertEqual(self.run_checks(checks, '--accept', 'comma-*')[0], 0)
        self.assertEqual(self.run_checks(checks, '--accept', 'coma-*')[0], 2)
        self.assertEqual(self.run_kit('--accept')[0], 2)
        self.assertEqual(self.run_kit('--accept', 'comma-*')[0], 2)

    def test_accept_for_one_function(self):
        checks = "from kit import run\nus = lambda text: float(text.replace(',', ''))\nrun({'us': ('number', us), 'A::b': ('number', us)})\n"
        code, text = self.run_checks(checks, '--accept', 'A::b:comma-*')
        self.assertEqual(code, 1)
        self.assertIn('us: "12,5"', text)
        self.assertNotIn('A::b: "12,5"', text)
        self.assertEqual(self.run_checks(checks, '--accept', 'A::b:comma-*,us:comma-*')[0], 0)
        self.assertEqual(self.run_checks(checks, '--accept', 'su:comma-*')[0], 2)

    def test_kept_and_strict(self):
        checks = """from kit import run
def keeps(text):
    try:
        return float(text)
    except ValueError:
        return text
run({'keeps': ('number', keeps)})
"""
        code, text = self.run_checks(checks)
        self.assertEqual(code, 0)
        self.assertIn('keeps: "1O0"  [refuse-letter-o]', text)
        self.assertEqual(self.run_checks(checks, '--strict')[0], 1)
        self.assertEqual(self.run_checks("from kit import run\nrun({'float': ('number', float)})\n", '--strict')[0], 0)

    def test_crash_is_shown(self):
        checks = "import re\nfrom kit import run\nrun({'crash': ('integer', lambda text: re.match('-?[0-9]+$', text).group())})\n"
        code, text = self.run_checks(checks)
        self.assertEqual(code, 0)
        self.assertIn("more (AttributeError: 'NoneType' object has no attribute 'group')", text)
        self.assertEqual(self.run_checks(checks, '--strict')[0], 1)

    def test_which_errors_are_crashes(self):
        for error, crash in (('ZeroDivisionError', True), ('KeyError', True), ('RecursionError', True), ('NotImplementedError', True),
                             ('ValueError', False), ('UnicodeError', False), ('decimal.InvalidOperation', False), ('Exception', False)):
            checks = f"""import decimal
from kit import run
def check(text):
    if text.isascii() and text.lstrip('-').isdigit():
        return int(text)
    raise {error}('no')
run({{'check': ('integer', check)}})
"""
            code, text = self.run_checks(checks, '--strict')
            self.assertEqual((code, 'crashed:' in text), (1, True) if crash else (0, False), error)

    def test_exact_kind(self):
        code, text = self.run_checks("from decimal import Decimal\nfrom kit import run\nrun({'Decimal': ('exact', Decimal), 'int': ('exact', int)})\n")
        self.assertEqual(code, 0, text)
        code, text = self.run_checks("from kit import run\nrun({'float': ('exact', float)})\n")
        self.assertEqual(code, 1)
        self.assertIn('float: "9007199254740993" should be 9007199254740993, got "9007199254740992.0"  [exact-over-2-53]', text)
        self.assertNotIn('[exact-over-64-bit]', text)  # 2 to the power of 63 fits in a float
        # a price function may use float, so the normal kind does not ask for it
        self.assertEqual(self.run_checks("from kit import run\nrun({'float': ('number', float)})\n")[0], 0)

    def test_only(self):
        checks = "from datetime import date\nfrom kit import run\nrun({'us': ('number', lambda text: float(text.replace(',', ''))), 'day': ('date', date.fromisoformat)})\n"
        for names, expected, absent in (('date', 'day', 'us'), ('number', 'us', 'day'), ('comma-*,refuse-feb-30', '--only: 4 of', None)):
            code, text = self.run_checks(checks, '--only', names)
            self.assertIn(expected, text)
            if absent:
                self.assertNotIn(absent + ' ', text.split('\n', 1)[1])
        self.assertEqual(self.run_checks(checks, '--only', 'date')[0], 0)
        self.assertEqual(self.run_checks(checks, '--only', 'comma-decimal')[0], 1)
        self.assertIn('--only: 2 of', self.run_checks(checks, '--only', 'comma-decimal', '--only', 'refuse-feb-30')[1])
        self.assertEqual(self.run_checks(checks, '--only', 'comma-decimal', '--accept', 'us:comma-decimal')[0], 0)
        self.assertEqual(self.run_checks(checks, '--only', 'date', '--accept', 'us:comma-decimal')[0], 0)
        self.assertEqual(self.run_checks(checks, '--only', 'phone')[0], 2)
        self.assertEqual(self.run_checks(checks, '--only', 'dates')[0], 2)
        self.assertEqual(self.run_checks(checks, '--only', 'date,')[0], 2)
        self.assertEqual(self.run_kit('--only')[0], 2)

    def test_json_report(self):
        checks = "from kit import run\nprint('noise from the checks')\nrun({'us': ('number', lambda text: float(text.replace(',', ''))), 'typo': ('number', lambda text: flot(text))})\n"
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / 'report.json'
            code, text = self.run_checks(checks, '--accept', 'comma-decimal', '--json', target)
            self.assertIn('NOT TESTED', text)
            data = json.loads(target.read_text(encoding='utf-8'))
            self.assertEqual((data['format'], data['kit_version'], data['exit_code']), (1, kit.VERSION, code))
            self.assertEqual(data['functions']['us']['tested'], True)
            self.assertEqual(data['functions']['typo']['tested'], False)
            found = {(row['function'], row['id']): row for row in data['results']}
            self.assertEqual(found['us', 'comma-decimal']['verdict'], 'accepted')
            row = found['us', 'comma-decimal-dot-group']
            self.assertEqual((row['input'], row['expected'], row['got'], row['verdict']), ('1.250,50', '1250.50', '1.2505', 'wrong'))
            self.assertIn('NameError', found['typo', 'int-persian']['error'])
            for name, counts in data['functions'].items():
                self.assertEqual(sum(row['function'] == name for row in data['results']), sum(n for key, n in counts.items() if key != 'tested'))
            self.assertEqual(self.run_checks(checks, '--json', pathlib.Path(folder) / 'no-folder' / 'report.json')[0], 2)
            code_file = pathlib.Path(folder) / 'mine.py'
            code_file.write_text('keep me', encoding='utf-8')
            self.assertEqual(self.run_checks(checks, '--json', code_file)[0], 2)
            self.assertEqual(code_file.read_text(encoding='utf-8'), 'keep me')

    def test_json_report_replaces_only_a_report(self):
        checks = "import pathlib\nfrom kit import run\nrun({'float': ('number', float)})\n"
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / 'mine.json'
            for content in ('{"name": "my-shop"}', '[{"id": "int-persian"}]', 'not json', '', '{"kit_version": 1}'):
                target.write_text(content, encoding='utf-8')
                code, text = self.run_checks(checks, '--json', target)
                self.assertEqual(code, 2, content)
                self.assertNotIn('checks\n', text)  # stopped before the checks ran
                self.assertEqual(target.read_text(encoding='utf-8'), content)
            target.unlink()
            self.assertEqual(self.run_checks(checks, '--json', target)[0], 0)
            self.assertEqual(self.run_checks(checks, '--only', 'date,number', '--json', target)[0], 0)  # replaces the older report
            self.assertEqual(len(json.loads(target.read_text(encoding='utf-8'))['results']), 63)
        before = (ROOT / 'cases.json').read_bytes()
        with unittest.mock.patch.object(pathlib.Path, 'write_text', side_effect=AssertionError('nothing may be written')):
            self.assertEqual(self.run_kit('--json', ROOT / 'cases.json', ROOT / 'examples/example.py')[0], 2)
        self.assertEqual((ROOT / 'cases.json').read_bytes(), before)

    def test_half_an_emoji(self):
        checks = "from kit import run\nrun({'half': ('text', lambda text: text if text == 'Sara Smith' else text + chr(0xd83d))})\n"
        with tempfile.TemporaryDirectory() as folder:
            mine, target = pathlib.Path(folder) / 'mine.py', pathlib.Path(folder) / 'report.json'
            mine.write_text(checks, encoding='utf-8')
            done = subprocess.run([sys.executable, str(ROOT / 'kit.py'), '--json', str(target), str(mine)], capture_output=True)
            self.assertEqual(done.returncode, 1, done.stderr)
            self.assertTrue(json.loads(target.read_text(encoding='utf-8'))['results'][0]['got'].endswith(chr(0xd83d)))

    @unittest.skipUnless(PHP, 'PHP is not installed')
    def test_php_precision(self):
        checks = "<?php require '%s'; run( array( 'float' => array( 'exact', 'floatval' ), 'int' => array( 'exact', 'intval' ), 'normal' => array( 'integer', 'floatval' ) ) );" % (ROOT / 'kit.php').as_posix()
        code, text = self.run_checks(checks, name='my_checks.php', command=('--', PHP))
        self.assertEqual(code, 1)
        self.assertIn('float: "9007199254740993" should be 9007199254740993, got "9007199254740992', text)
        self.assertIn('int: "9223372036854775808" should be 9223372036854775808, got "9223372036854775807"', text)
        self.assertNotIn('[plain-over-32-bit]', text)
        self.assertNotIn('float: "9223372036854775808"', text)

    @unittest.skipUnless(NODE, 'Node.js is not installed')
    def test_javascript_precision(self):
        checks = "import { run } from '%s';\nrun( { Number: [ 'exact', Number ], BigInt: [ 'exact', BigInt ], bits: [ 'integer', ( text ) => text | 0 ] } );" % (ROOT / 'kit.mjs').as_uri()
        code, text = self.run_checks(checks, name='my_checks.mjs', command=('--', NODE))
        self.assertEqual(code, 1)
        self.assertIn('Number: "9007199254740993" should be 9007199254740993, got "9007199254740992"', text)
        self.assertIn('bits: "3000000000" should be 3000000000, got "-1294967296"', text)
        self.assertNotIn('  BigInt: "9', text)
        self.assertNotIn('[exact-over-64-bit]', text)

    def test_bad_results_from_another_program(self):
        good = {'name': 'a', 'id': 'int-persian', 'got': None, 'control': '1234', 'garbage': None}
        write = "import sys; open(sys.argv[3], 'w').write(sys.argv[1])"
        for text in ('not json', '{}', '[]', '[1]', json.dumps([{**good, 'id': 'nope'}]), json.dumps([{**good, 'id': []}]),
                     json.dumps([{**good, 'got': 0}]), json.dumps([{**good, 'name': None}]), '[{"name": "a", "id": "int-persian"}]'):
            code, output = self.run_kit('--', sys.executable, '-c', write, text)
            self.assertEqual(code, 2, text)
            self.assertTrue(output.strip())
        self.assertEqual(self.run_kit('--', sys.executable, '-c', write, json.dumps([good]))[0], 0)

    @unittest.skipUnless(PHP, 'PHP is not installed')
    def test_php_crash_is_shown(self):
        checks = "<?php require '%s'; run( array( 'crash' => array( 'integer', function ( $t ) { return is_numeric( $t ) ? $t : nofunction(); } ), 'strict' => array( 'integer', function ( int $t ) { return $t; } ) ) );" % (ROOT / 'kit.php').as_posix()
        code, text = self.run_checks(checks, name='my_checks.php', command=('--', PHP))
        self.assertEqual(code, 0)
        self.assertIn('more (Error: Call to undefined function nofunction())', text)
        self.assertNotIn('  strict: "', text)

    @unittest.skipUnless(PHP, 'PHP is not installed')
    def test_php_error_is_shown(self):
        checks = "<?php require '%s'; run( array( 'typo' => array( 'number', 'flotval' ) ) );" % (ROOT / 'kit.php').as_posix()
        code, text = self.run_checks(checks, name='my_checks.php', command=('--', PHP))
        self.assertEqual(code, 2)
        self.assertIn('typo: "1234" refused (Error: Call to undefined function flotval())', text)

    @unittest.skipUnless(NODE, 'Node.js is not installed')
    def test_javascript_async_and_errors(self):
        checks = "import { run } from '%s';\nrun( { 'later': [ 'number', async ( text ) => parseFloat( text ) ], 'typo': [ 'number', async ( text ) => parseFlot( text ) ] } );" % (ROOT / 'kit.mjs').as_uri()
        code, text = self.run_checks(checks, name='my_checks.mjs', command=('--', NODE))
        self.assertEqual(code, 2)
        self.assertIn('later: "12,5" should be 12.5, got "12"', text)
        self.assertIn('typo: "1234" refused (ReferenceError: parseFlot is not defined)', text)
        checks = "import { run } from '%s';\nrun( { crash: [ 'integer', ( text ) => text.match( /^-?[0-9]+$/ )[ 0 ] ] } );" % (ROOT / 'kit.mjs').as_uri()
        code, text = self.run_checks(checks, name='my_checks.mjs', command=('--', NODE))
        self.assertEqual(code, 0)
        self.assertIn('more (TypeError: Cannot read properties of null', text)

    def test_problems_give_exit_code_2(self):
        for arguments in (['checks.txt'], ['--'], ['--', 'no-such-program-here'], ['--', sys.executable, '-c', 'pass']):
            code, text = self.run_kit(*arguments)
            self.assertEqual(code, 2, text)
            self.assertTrue(text.strip())


if __name__ == '__main__':
    unittest.main()
