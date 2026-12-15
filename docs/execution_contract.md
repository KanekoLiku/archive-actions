# Execution contract (draft)

- A task is selected by reviewed code, not by evaluating arbitrary user-supplied shell text.
- Invoke a subprocess using an argument vector without a shell.
- Specify its environment explicitly. Do not inherit credentials implicitly.
- Bound execution time. Return only a fixed outcome: success, failure, timeout, or launch error.
- Do not forward subprocess output to the caller's console.
- Keep state management, validation, recovery, and authorization separate from invocation.
- Before enabling persistent writes, validate ownership, exclusive execution, durable state, and recovery semantics in the integration.
- A failed or interrupted run must not be interpreted as successful.

The current implementation is a subprocess primitive for synthetic testing, not a complete production runner. It does not provide a sandbox, process-tree termination guarantee, durable locking, or a monitoring service.
