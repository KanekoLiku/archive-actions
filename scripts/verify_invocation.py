"""Exact-match policy checks for independently authenticated invocation facts."""

from dataclasses import dataclass
from enum import Enum
import re


class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"


@dataclass(frozen=True)
class Invocation:
    repository_id: int
    workflow_path: str
    ref: str
    workflow_sha: str
    code_repository_id: int
    code_sha: str
    event: str
    actor_id: int
    triggering_actor_id: int
    task: str
    mode: str
    run_id: int
    attempt: int


@dataclass(frozen=True)
class Rule:
    repository_id: int
    workflow_path: str
    ref: str
    workflow_sha: str
    code_repository_id: int
    code_sha: str
    event: str
    actor_id: int
    triggering_actor_id: int
    task: str
    mode: str


def _positive(value: object) -> bool:
    return type(value) is int and value > 0


def _sha(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


def verify_invocation(
    invocation: Invocation, rules: tuple[Rule, ...], *, enabled: bool,
    observed_code_repository_id: int, observed_code_sha: str,
) -> Decision:
    """Deny unless a trusted invocation matches one reviewed rule exactly.

    Facts, rules and observed revision must originate from a trusted adapter.
    This is not authentication of event payloads, token validation, a replay
    guard, proof of clean checkout, or approval to mutate persistent state.
    """
    if enabled is not True or not isinstance(invocation, Invocation):
        return Decision.DENY
    if not isinstance(rules, tuple) or not all(isinstance(rule, Rule) for rule in rules):
        return Decision.DENY
    if not all(_positive(value) for value in (
        invocation.repository_id, invocation.code_repository_id,
        invocation.actor_id, invocation.triggering_actor_id,
        invocation.run_id, invocation.attempt, observed_code_repository_id,
    )):
        return Decision.DENY
    if invocation.attempt != 1:
        return Decision.DENY
    if invocation.event not in ("schedule", "workflow_dispatch"):
        return Decision.DENY
    if not all(isinstance(value, str) and value for value in (
        invocation.workflow_path, invocation.ref, invocation.task, invocation.mode,
    )):
        return Decision.DENY
    if not invocation.ref.startswith("refs/heads/"):
        return Decision.DENY
    if not all(_sha(value) for value in (
        invocation.workflow_sha, invocation.code_sha, observed_code_sha,
    )):
        return Decision.DENY
    if (invocation.code_repository_id != observed_code_repository_id
            or invocation.code_sha != observed_code_sha):
        return Decision.DENY
    candidate = Rule(
        invocation.repository_id, invocation.workflow_path, invocation.ref,
        invocation.workflow_sha, invocation.code_repository_id,
        invocation.code_sha, invocation.event, invocation.actor_id,
        invocation.triggering_actor_id, invocation.task, invocation.mode,
    )
    return Decision.ALLOW if candidate in rules else Decision.DENY
