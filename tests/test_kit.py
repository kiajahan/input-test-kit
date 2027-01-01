"""python -m unittest discover tests"""
import contextlib
import io
import json
import os
import pathlib
import shutil
import sys
import tempfile
import unittest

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

    def test_phone_and_text(self):
        self.check('phone-fullwidth', '03-1234-5678', '0312345678', 'correct')
        self.check('text-fa-half-space', 'علی‌رضا', 'Sara Smith', 'correct')
        self.check('text-fa-half-space', 'علیرضا', 'Sara Smith', 'WRONG')


class Cases(unittest.TestCase):
    def test_file_is_up_to_date(self):
        self.assertEqual(list(CASES.values()), make_cases.cases)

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

    def test_problems_give_exit_code_2(self):
        for arguments in (['checks.txt'], ['--'], ['--', 'no-such-program-here'], ['--', sys.executable, '-c', 'pass']):
            code, text = self.run_kit(*arguments)
            self.assertEqual(code, 2, text)
            self.assertTrue(text.strip())


if __name__ == '__main__':
    unittest.main()
