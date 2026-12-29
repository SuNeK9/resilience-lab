import errno
import os
import subprocess
import sys
import tempfile
import unittest
from itertools import combinations
from pathlib import Path


FILE_INPUTS = {
    "--file": "examples/healthy.json",
    "--exercise": "examples/recovery-exercise.json",
    "--evaluate": "examples/evaluation.json",
}
INPUTS = {**FILE_INPUTS, "--scenario": "healthy"}


class CliErrorTests(unittest.TestCase):
    def assert_cli_error(self, args, *expected):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", *args],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn("error:", result.stderr)
        # argparse lists every option in the usage text before the error.
        message = result.stderr.partition("error:")[2]
        for fragment in expected:
            self.assertIn(fragment, message)

    def assert_file_error(self, path, *expected):
        for option in FILE_INPUTS:
            with self.subTest(option=option):
                self.assert_cli_error([option, str(path)], *expected)

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.json"
            self.assert_file_error(path, path.name, os.strerror(errno.ENOENT))

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text('{"service": }', encoding="utf-8")
            self.assert_file_error(path, "Expecting value", "line 1")

    def test_excessive_json_nesting(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "deep.json"
            path.write_text("[" * 50_000, encoding="utf-8")
            self.assert_file_error(path, "JSON", "nested too deeply")

    def test_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_bytes(b'{"service": "\xff"}')
            self.assert_file_error(path, "utf-8", "decode")

    def test_missing_input_option(self):
        self.assert_cli_error([], "required", *INPUTS)

    def test_missing_option_value(self):
        for option in INPUTS:
            with self.subTest(option=option):
                self.assert_cli_error([option], option, "expected one argument")

    def test_conflicting_options(self):
        for first, second in combinations(INPUTS, 2):
            with self.subTest(first=first, second=second):
                args = [first, INPUTS[first], second, INPUTS[second]]
                self.assert_cli_error(args, first, second, "not allowed")


if __name__ == "__main__":
    unittest.main()
