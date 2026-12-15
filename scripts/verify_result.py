"""Fail-closed verification of a task's claimed completion or continuation."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
import hashlib
import hmac
import re

from scripts.quiet_run import Outcome


class VerifiedOutcome(str, Enum):
    COMPLETE = "complete"
    RESUMABLE = "resumable"
    FAILED = "failed"
    UNVERIFIED = "unverified"


@dataclass(frozen=True)
class Receipt:
    attempt_id: str
    complete: bool
    state_sha256: str
    diagnostic_sha256: str


def _matches(data: bytes, expected: str) -> bool:
    return (
        isinstance(data, bytes)
        and isinstance(expected, str)
        and re.fullmatch(r"[0-9a-f]{64}", expected) is not None
        and hmac.compare_digest(hashlib.sha256(data).hexdigest(), expected)
    )


def verify_result(
    outcome: Outcome, *, attempt_id: str, receipt: Receipt | None,
    read_state: Callable[[], bytes], read_diagnostic: Callable[[], bytes],
) -> VerifiedOutcome:
    """Check a receipt against independently read-back state and diagnostics.

    The trusted integration must supply a unique attempt identity, obtain the
    receipt from an authorized source, and validate the state semantically.
    Callbacks must read the intended persistent storage, not cached write
    inputs. This function does not establish storage durability, authorization,
    exclusive execution, or the correctness of the underlying task.
    """
    if not isinstance(outcome, Outcome):
        return VerifiedOutcome.UNVERIFIED
    if outcome not in (Outcome.SUCCESS, Outcome.CONTINUE):
        return VerifiedOutcome.FAILED
    if (
        not isinstance(attempt_id, str) or not attempt_id
        or not isinstance(receipt, Receipt)
        or receipt.attempt_id != attempt_id
        or receipt.complete is not (outcome is Outcome.SUCCESS)
    ):
        return VerifiedOutcome.UNVERIFIED
    try:
        if not _matches(read_state(), receipt.state_sha256):
            return VerifiedOutcome.UNVERIFIED
        if not _matches(read_diagnostic(), receipt.diagnostic_sha256):
            return VerifiedOutcome.UNVERIFIED
    except Exception:
        # The caller can record a fixed verification failure privately.
        # Do not return arbitrary exception details.
        return VerifiedOutcome.UNVERIFIED
    return (
        VerifiedOutcome.COMPLETE
        if outcome is Outcome.SUCCESS
        else VerifiedOutcome.RESUMABLE
    )
