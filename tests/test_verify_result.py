import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

from scripts.quiet_run import Outcome, run_quiet
from scripts.verify_result import Receipt, VerifiedOutcome, verify_result


def digest(data):
    return hashlib.sha256(data).hexdigest()


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.state = b"synthetic-state"
        self.diagnostic = b"synthetic-diagnostic"
        self.receipt = Receipt("attempt-1", True, digest(self.state), digest(self.diagnostic))

    def verify(self, outcome=Outcome.SUCCESS, receipt=None, **kwargs):
        args = dict(attempt_id="attempt-1", receipt=self.receipt if receipt is None else receipt,
                    read_state=lambda: self.state, read_diagnostic=lambda: self.diagnostic)
        args.update(kwargs)
        return verify_result(outcome, **args)

    def test_complete(self):
        self.assertEqual(self.verify(), VerifiedOutcome.COMPLETE)

    def test_continuation(self):
        receipt = Receipt("attempt-1", False, digest(self.state), digest(self.diagnostic))
        self.assertEqual(self.verify(Outcome.CONTINUE, receipt), VerifiedOutcome.RESUMABLE)
        self.assertEqual(self.verify(Outcome.SUCCESS, receipt), VerifiedOutcome.UNVERIFIED)
        self.assertEqual(self.verify(Outcome.CONTINUE), VerifiedOutcome.UNVERIFIED)

    def test_stale_attempt(self):
        self.assertEqual(self.verify(attempt_id="attempt-2"), VerifiedOutcome.UNVERIFIED)

    def test_missing_receipt(self):
        self.assertEqual(
            verify_result(Outcome.SUCCESS, attempt_id="attempt-1", receipt=None,
                          read_state=lambda: self.state, read_diagnostic=lambda: self.diagnostic),
            VerifiedOutcome.UNVERIFIED,
        )

    def test_mismatched_bytes(self):
        self.assertEqual(self.verify(read_state=lambda: b"changed"), VerifiedOutcome.UNVERIFIED)
        self.assertEqual(self.verify(read_diagnostic=lambda: b"changed"), VerifiedOutcome.UNVERIFIED)

    def test_readback_error(self):
        def fail():
            raise OSError("synthetic-sensitive-detail")
        self.assertEqual(self.verify(read_state=fail), VerifiedOutcome.UNVERIFIED)
        self.assertEqual(self.verify(read_diagnostic=fail), VerifiedOutcome.UNVERIFIED)

    def test_invalid_receipt(self):
        for receipt in (
            Receipt("attempt-1", 1, digest(self.state), digest(self.diagnostic)),
            Receipt("attempt-1", True, "invalid", digest(self.diagnostic)),
            Receipt("attempt-1", True, digest(self.state), None),
        ):
            with self.subTest(receipt=receipt):
                self.assertEqual(self.verify(receipt=receipt), VerifiedOutcome.UNVERIFIED)

    def test_non_success_cannot_be_promoted(self):
        for outcome in Outcome:
            if outcome not in (Outcome.SUCCESS, Outcome.CONTINUE):
                self.assertEqual(self.verify(outcome), VerifiedOutcome.FAILED)
        self.assertEqual(self.verify("success"), VerifiedOutcome.UNVERIFIED)

    @unittest.skipUnless(sys.platform == "linux", "Linux subprocess execution required")
    def test_synthetic_resume_across_processes(self):
        # The fixture is local, not a remote storage durability test.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / "state"
            diagnostic = root / "diagnostic"
            receipt_path = root / "receipt"
            code = """import hashlib, json, os, pathlib, sys
root = pathlib.Path(sys.argv[1])
attempt = sys.argv[2]
state = root / 'state'
value = int(state.read_text()) + 1 if state.exists() else 1
def write(path, data):
    temp = path.with_suffix('.tmp')
    with temp.open('wb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)
body = str(value).encode()
detail = ('synthetic attempt ' + attempt).encode()
write(state, body)
write(root / 'diagnostic', detail)
receipt = dict(attempt_id=attempt, complete=value == 2,
               state_sha256=hashlib.sha256(body).hexdigest(),
               diagnostic_sha256=hashlib.sha256(detail).hexdigest())
write(root / 'receipt', json.dumps(receipt).encode())
raise SystemExit(0 if value == 2 else 75)
"""
            def run(attempt):
                return run_quiet([sys.executable, "-c", code, directory, attempt],
                                 timeout=5, env={})
            def verify(outcome, attempt):
                receipt = Receipt(**json.loads(receipt_path.read_bytes()))
                return verify_result(outcome, attempt_id=attempt, receipt=receipt,
                                     read_state=state.read_bytes, read_diagnostic=diagnostic.read_bytes)
            first = run("one")
            self.assertEqual(first, Outcome.CONTINUE)
            self.assertEqual(verify(first, "one"), VerifiedOutcome.RESUMABLE)
            self.assertEqual(verify(first, "two"), VerifiedOutcome.UNVERIFIED)
            # An interrupted attempt cannot turn the previous receipt into success.
            interrupted = run_quiet([sys.executable, "-c", "import time; time.sleep(10)"],
                                    timeout=0.1, env={})
            self.assertEqual(interrupted, Outcome.TIMEOUT)
            self.assertEqual(verify(interrupted, "two"), VerifiedOutcome.FAILED)
            self.assertEqual(state.read_bytes(), b"1")
            second = run("three")
            self.assertEqual(second, Outcome.SUCCESS)
            self.assertEqual(verify(second, "three"), VerifiedOutcome.COMPLETE)
            self.assertEqual(state.read_bytes(), b"2")
            diagnostic.write_bytes(b"damaged")
            self.assertEqual(verify(second, "three"), VerifiedOutcome.UNVERIFIED)


if __name__ == "__main__":
    unittest.main()
