import pathlib
import sys
import tempfile
import threading
import time
import unittest

from scripts.quiet_run import CONTINUE_EXIT_CODE, Outcome, run_quiet


@unittest.skipUnless(sys.platform == "linux", "Linux process groups required")
class ProcessGroupTests(unittest.TestCase):
    def test_continue_is_not_success(self):
        self.assertEqual(
            run_quiet([sys.executable, "-c", f"raise SystemExit({CONTINUE_EXIT_CODE})"],
                      timeout=5, env={}),
            Outcome.CONTINUE,
        )

    def test_cancel_before_launch(self):
        event = threading.Event()
        event.set()
        self.assertEqual(run_quiet([sys.executable, "-c", "pass"],
                                   timeout=5, env={}, cancel=event), Outcome.CANCELLED)

    def check_group_cleanup(self, mode):
        with tempfile.TemporaryDirectory() as temp:
            ready = pathlib.Path(temp) / "ready"
            escaped = pathlib.Path(temp) / "late"
            child = (
                "import pathlib, time; "
                f"pathlib.Path({str(ready)!r}).touch(); "
                "time.sleep(1.5); "
                f"pathlib.Path({str(escaped)!r}).touch()"
            )
            parent = (
                "import subprocess, sys, time, pathlib\n"
                f"subprocess.Popen([sys.executable, '-c', {child!r}])\n"
                f"while not pathlib.Path({str(ready)!r}).exists(): time.sleep(0.01)\n"
                + ("time.sleep(10)\n" if mode != "exit" else "")
            )
            cancel = threading.Event()
            watcher = None
            if mode == "cancel":
                def request_cancel():
                    deadline = time.monotonic() + 3
                    while not ready.exists() and time.monotonic() < deadline:
                        time.sleep(0.01)
                    cancel.set()
                watcher = threading.Thread(target=request_cancel)
                watcher.start()
            try:
                result = run_quiet([sys.executable, "-c", parent],
                                   timeout=0.8 if mode == "timeout" else 5,
                                   env={}, cancel=cancel)
            finally:
                if watcher:
                    watcher.join(timeout=4)
            self.assertTrue(ready.exists(), "child must have started")
            self.assertEqual(result, {"timeout": Outcome.TIMEOUT,
                                      "cancel": Outcome.CANCELLED,
                                      "exit": Outcome.SUCCESS}[mode])
            time.sleep(1.6)
            self.assertFalse(escaped.exists(), "child must not survive cleanup")

    def test_timeout_stops_group(self):
        self.check_group_cleanup("timeout")

    def test_cancel_stops_group(self):
        self.check_group_cleanup("cancel")

    def test_normal_exit_stops_lingering_group(self):
        self.check_group_cleanup("exit")


if __name__ == "__main__":
    unittest.main()
