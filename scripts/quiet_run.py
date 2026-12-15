"""Bounded subprocess execution with fixed, non-diagnostic outcomes."""

from enum import Enum
import subprocess
from collections.abc import Mapping, Sequence


class Outcome(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    TIMEOUT = "timeout"
    LAUNCH_ERROR = "launch_error"


def run_quiet(
    argv: Sequence[str], *, timeout: float, env: Mapping[str, str]
) -> Outcome:
    """Do not forward child output or exception details.

    The caller supplies a reviewed command and explicit environment.
    This function is not a sandbox and does not isolate descendant processes.
    """
    if isinstance(argv, (str, bytes)) or not argv:
        return Outcome.LAUNCH_ERROR
    if not isinstance(timeout, (int, float)) or not 0 < timeout < float("inf"):
        return Outcome.LAUNCH_ERROR
    try:
        completed = subprocess.run(
            list(argv),
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=dict(env),
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return Outcome.TIMEOUT
    except (OSError, ValueError, TypeError, OverflowError):
        return Outcome.LAUNCH_ERROR
    return Outcome.SUCCESS if completed.returncode == 0 else Outcome.FAILURE
