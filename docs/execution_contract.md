# Execution contract (draft)

- Select a task by reviewed code, not arbitrary shell text.
- Use an argument vector without a shell and an explicit environment.
- Bound execution time and suppress child output.
- Keep state, validation, recovery, and authorization separate from invocation.

## Outcomes

| Outcome | Meaning |
| --- | --- |
| success | Task leader exited with code 0 |
| continue | Task leader exited with reserved code 75 |
| failure | Other nonzero exit or termination by signal |
| timeout | Supervisor reached its execution deadline |
| cancelled | Cooperative cancellation or keyboard interruption |
| launch_error | Unsupported platform, invalid invocation, or launch failure |
| cleanup_error | Process observation or cleanup failed |

Neither success nor continue proves durable state, completed work, or a verified checkpoint. A task returning continue must first persist and verify its checkpoint under the integration's own contract. Never interpret interruption as completion.

## Linux execution boundary

A new session and process group are created for each task. The supervisor observes the leader without reaping it, signals the group with SIGKILL on exit, timeout, or cooperative cancellation, then waits for the leader for up to five seconds. The group signal is also sent on normal exit to stop lingering group members. Tasks must join required workers before exiting. No child output is forwarded.

The deadline is not a hard wall-clock bound on process creation or uninterruptible I/O. Processes that change groups or sessions, a hard-killed supervisor, externally reaped children, and platform-level cancellation are not guaranteed to be contained. The primitive assumes exclusive ownership of the child and normal SIGCHLD semantics. It is not a sandbox, a complete process-tree containment mechanism, a durable lock, or a monitoring service.

Before enabling persistent writes, validate ownership, exclusive execution, durable state, recovery semantics, and termination behavior in the integration. The current implementation is for synthetic testing only.

## Result verification

The process outcome is separate from the integration result. A trusted adapter
may use `verify_result` to match a receipt to a unique execution attempt and
compare SHA-256 digests of independently read-back state and diagnostics.

- `complete`: successful process outcome and a matching completion receipt.
- `resumable`: continuation outcome and a matching partial-state receipt.
- `failed`: process outcome does not permit completion or continuation.
- `unverified`: missing, stale, inconsistent or unreadable evidence.

The receipt is an internal interface, not a required persistent data format.
The adapter must verify semantic completeness, the authorized storage target,
receipt provenance, actual persistence, exclusive ownership and any recovery
preconditions independently. Never treat the hash of the original write input
as read-back evidence. Failure diagnostics must be recorded independently;
a failure cannot be promoted by a previous receipt. Do not emit receipts,
digests, identifiers, raw diagnostics or exception details to public outputs.
The synthetic test uses local files across separate subprocesses; it does not
prove remote storage durability or recovery after host loss.

## Invocation policy

A trusted adapter can use `verify_invocation` to check an exact allowlist of
repository identities, workflow path and revision, branch, task code identity
and revision, event, original and triggering actor, task, and mode. It compares
the expected task revision to independently observed checkout facts. The
initial policy supports scheduled and explicitly allowed manual invocations
on a branch, with a positive run identity and first attempt only. Disabled
tasks, mismatches, unsupported events and reruns are denied. An allowed
invocation is not a deletion approval or permission to write.

The adapter must authenticate all facts, load the policy from a trusted
source, confirm the actual executable tree is clean and matches the pinned
revision, and independently enforce freshness, replay prevention, ownership,
write authorization and recovery. Matching caller-supplied strings is not
authentication. Do not print identities or policy contents in public logs.
No credentials or privileged workflow are provided by this implementation.
