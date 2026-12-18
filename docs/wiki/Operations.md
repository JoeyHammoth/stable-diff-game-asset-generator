# Operations

The canonical runbook is
[Testing and operations](https://joeyhammoth.github.io/stable-diff-game-asset-generator/07-testing-and-operations/).
This page is the quick reference for the commands, exit codes and retention rules.

## Checks CI runs

```bash
ruff check .
ruff format --check .
mypy                              # src/sdga
pytest -m "not gpu"               # no GPU, no ComfyUI, no torch
mkdocs build --strict
python tools/model_register.py check --docs docs/09-model-register.md
python tools/readme_facts.py check
python tools/docs_links.py
python tools/wiki_sync.py --check
```

CI runs on Linux with no model weights. A test that needs live generation sits behind
`@pytest.mark.gpu` and stays out of the default job. `slow` marks tests that spawn a real `sdga`
process; CI runs those too.

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Success |
| 1 | Gate or review failure |
| 2 | Usage error |
| 3 | Backend unavailable |
| 4 | Schema or validation error |

## Disk retention

`sdga gc` is the only command that deletes runs or packs. Raw artifacts of published assets are
protected forever. An interrupted run, a run named by a readable `pack.json`, and a pack whose
`pack.json` cannot be parsed are protected too. A dry run lists targets separately from kept and
protected entries:

```bash
sdga gc --keep-runs 20 --keep-packs all --dry-run
```

Runs and packs are ordered by the record written last (`run.json`, `pack.json`) and then by name,
the same rule `run --resume latest`, `validate` and `adapt` use.

## Live GPU work

The live smoke and LoRA training are opt-in workflows on a `[self-hosted, gpu]` runner. They are
never required checks. `tools/live_smoke.py --fake` rehearses every shipped profile on the fake
backend in CI, and the live run compares its gates with the checked-in baseline.

At present the repository has no self-hosted GPU runner, so the live-only tickets stay open. See
the [roadmap](Roadmap) for what each one needs.

## Where to look when a command fails

- Start with [Troubleshooting](Troubleshooting).
- `run.json` is the structured log: requests, seeds, profile, gate values and errors.
- A failed gate prints the measurement, not just the gate name.
