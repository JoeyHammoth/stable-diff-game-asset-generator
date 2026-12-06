# Support

## Read first

- [Getting started](docs/getting-started.md) for installation and the fake-backend quickstart.
- [Testing and operations](docs/07-testing-and-operations.md) for the runbook and live GPU setup.
- [Troubleshooting](docs/07-testing-and-operations.md#61-runbook) for `doctor`, model, graph, and
  gate failures.
- [Model register](docs/09-model-register.md) before choosing a checkpoint or adapter.

## Ask a question

Use [GitHub Discussions](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/discussions)
for usage questions, workflow design, and ideas that are not yet a scoped issue. Use the issue
templates for reproducible bugs and concrete proposals.

## Report a bug

Use the bug report template and include:

- the exact command and exit code;
- a minimal project/spec or fixture;
- `run.json` or the gate measurement;
- Python, OS, ComfyUI/torch, and VRAM for a live-backend bug.

Remove secrets, private prompts, and model weights.

## Report a security issue

Follow [SECURITY.md](SECURITY.md). Do not open a public issue.

## Support scope

This is a pre-1.0 open-source project. Maintainer support is best effort. The repository does not
provide:

- model weights, training datasets, or a hosted GPU;
- legal clearance for a model or generated asset;
- support for a modified ComfyUI or custom-node fork;
- custom game-engine integration.

Commercial licensing questions about a third-party model must go to that model's owner.
