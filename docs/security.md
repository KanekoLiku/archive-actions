# Security

Treat public repository contents, workflow metadata, logs, summaries, caches, and artifacts as public information.

- Do not include credentials, sensitive identifiers, private configuration, real input data, or detailed operational records in public files.
- Do not expose arbitrary process output, error messages, command arguments, or environment contents.
- Do not rely on automatic secret masking as the sole confidentiality control.
- Use synthetic fixtures for public tests.
- Keep CI free of deployment credentials and restrict workflow token permissions.
- Review workflow and dependency changes before introducing privileged execution.
- Do not publish sensitive artifacts or caches.

Suppressing child output is only one control. It does not prevent network exfiltration, disclosure by the workflow runtime, or access by other processes. Production integration requires an independent security review before credentials or real data are introduced.
