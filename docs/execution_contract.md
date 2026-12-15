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
