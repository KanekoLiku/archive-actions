import os
import subprocess
import sys
import unittest

from scripts.quiet_run import Outcome, run_quiet


class QuietRunTests(unittest.TestCase):
    def run_python(self, code, timeout=5):
        return run_quiet([sys.executable, "-c", code], timeout=timeout, env={})

    def test_success(self):
        self.assertEqual(self.run_python("pass"), Outcome.SUCCESS)

    def test_failure(self):
        self.assertEqual(self.run_python("raise SystemExit(7)"), Outcome.FAILURE)

    def test_timeout(self):
        self.assertEqual(self.run_python("import time; time.sleep(10)", 0.1), Outcome.TIMEOUT)

    def test_invalid_invocation(self):
        self.assertEqual(run_quiet([], timeout=5, env={}), Outcome.LAUNCH_ERROR)
        self.assertEqual(run_quiet("echo", timeout=5, env={}), Outcome.LAUNCH_ERROR)
        self.assertEqual(run_quiet([sys.executable], timeout=float("nan"), env={}), Outcome.LAUNCH_ERROR)
        self.assertEqual(run_quiet(["/nonexistent/synthetic-executable"], timeout=5, env={}), Outcome.LAUNCH_ERROR)

    def test_output_is_not_forwarded(self):
        child = (
            "import sys; print('SYNTHETIC_STDOUT'); "
            "print('::error::SYNTHETIC_STDERR', file=sys.stderr); raise SystemExit(1)"
        )
        driver = (
            "import sys; from scripts.quiet_run import run_quiet; "
            f"print(run_quiet([sys.executable, '-c', {child!r}], timeout=5, env={{}}).value)"
        )
        result = subprocess.run(
            [sys.executable, "-c", driver], capture_output=True, text=True, check=True
        )
        self.assertEqual(result.stdout.strip(), "failure")
        self.assertEqual(result.stderr, "")

    def test_parent_environment_is_not_inherited(self):
        key = "SYNTHETIC_TEST_VALUE"
        previous = os.environ.get(key)
        os.environ[key] = "synthetic"
        try:
            self.assertEqual(
                self.run_python(f"import os; assert {key!r} not in os.environ"),
                Outcome.SUCCESS,
            )
        finally:
            if previous is None:
                del os.environ[key]
            else:
                os.environ[key] = previous


if __name__ == "__main__":
    unittest.main()
