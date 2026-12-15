"""Linux subprocess execution with bounded waits and fixed outcomes."""

from collections.abc import Mapping, Sequence
from enum import Enum
import os
import signal
import subprocess
import sys
import time
from threading import Event


class Outcome(str, Enum):
    SUCCESS = "success"
    CONTINUE = "continue"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    LAUNCH_ERROR = "launch_error"
    CLEANUP_ERROR = "cleanup_error"


# Reserved by the task contract; callers must verify durable progress separately.
CONTINUE_EXIT_CODE = 75
_POLL_INTERVAL = 0.02
_CLEANUP_TIMEOUT = 5.0


def _stop_and_reap(process: subprocess.Popen) -> bool:
    """Signal the original group before reaping its leader.

    Retaining the unreaped leader avoids reusing its PID as a group ID
    during cleanup. The caller must own this child and must not reap it
    elsewhere. This is not containment of processes that leave the group.
    """
    stopped = True
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except OSError:
        stopped = False
    try:
        process.wait(timeout=_CLEANUP_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        stopped = False
    return stopped


def run_quiet(
    argv: Sequence[str], *, timeout: float, env: Mapping[str, str],
    cancel: Event | None = None,
) -> Outcome:
    """Run a reviewed command in a new Linux session.

    Cancellation is cooperative at the supervisor boundary. A hard kill of
    the supervisor, escaped descendants, and uninterruptible I/O are not
    covered by this primitive. No child output or exception details escape.
    """
    if sys.platform != "linux":
        return Outcome.LAUNCH_ERROR
    if isinstance(argv, (str, bytes)) or not argv:
        return Outcome.LAUNCH_ERROR
    if not isinstance(timeout, (int, float)) or not 0 < timeout < float("inf"):
        return Outcome.LAUNCH_ERROR
    if cancel is not None and cancel.is_set():
        return Outcome.CANCELLED
    deadline = time.monotonic() + timeout
    try:
        process = subprocess.Popen(
            list(argv), shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=dict(env), start_new_session=True, close_fds=True,
        )
    except (OSError, ValueError, TypeError, OverflowError):
        return Outcome.LAUNCH_ERROR

    outcome = Outcome.FAILURE
    try:
        while True:
            if cancel is not None and cancel.is_set():
                outcome = Outcome.CANCELLED
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                outcome = Outcome.TIMEOUT
                break
            # Observe termination without reaping the group leader.
            status = os.waitid(
                os.P_PID, process.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT
            )
            if status is not None:
                if status.si_code == os.CLD_EXITED:
                    if status.si_status == 0:
                        outcome = Outcome.SUCCESS
                    elif status.si_status == CONTINUE_EXIT_CODE:
                        outcome = Outcome.CONTINUE
                break
            time.sleep(min(_POLL_INTERVAL, remaining))
    except KeyboardInterrupt:
        outcome = Outcome.CANCELLED
    except OSError:
        outcome = Outcome.CLEANUP_ERROR
    finally:
        if not _stop_and_reap(process):
            outcome = Outcome.CLEANUP_ERROR
    return outcome
