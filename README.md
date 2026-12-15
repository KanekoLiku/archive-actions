# archive-actions

Generic execution utilities and automated checks.

## Development

Run on Linux:

```sh
python3 -m unittest discover -s tests -v
```

The execution primitive returns fixed outcome codes without forwarding subprocess output. It uses an isolated process group, a deadline, and cooperative cancellation. A separate result verifier checks attempt-bound receipts against independent read-back bytes. The CI workflow uses synthetic inputs only and does not require credentials.

See [execution contract](docs/execution_contract.md) and [security](docs/security.md) for limitations. No deployment integration is included.
