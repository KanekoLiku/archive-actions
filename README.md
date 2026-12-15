# archive-actions

Generic execution utilities and automated checks.

## Development

```sh
python3 -m unittest discover -s tests -v
```

The initial implementation tests a bounded subprocess interface that returns fixed outcome codes without forwarding subprocess output. The CI workflow uses synthetic inputs only and does not require credentials.

See [execution contract](docs/execution_contract.md) and [security](docs/security.md). No deployment integration is included.
