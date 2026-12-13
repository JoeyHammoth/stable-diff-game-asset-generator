# Troubleshooting

Start with the exit code: `0` success, `1` gate or review failure, `2` usage error, `3` backend
unavailable, `4` schema or validation error. The canonical runbook is
[Testing and operations §6.1](https://joeyhammoth.github.io/stable-diff-game-asset-generator/07-testing-and-operations/#61-runbook).

## Generation

| Symptom | Diagnosis | Action |
|---|---|---|
| `doctor` says unreachable | ComfyUI is not running, or is bound to `127.0.0.1` on another host | Start it, or use `--listen` and the LAN URL |
| `missing_capability: <node>` | Custom node pack absent or renamed | Install the pack, or update the recipe's `requires` block |
| `missing_capability: <model>` | File absent from the loader folder | `doctor` prints the folder (checkpoints or loras) |
| `rejected_graph` | A renamed input, usually after a ComfyUI upgrade | The response body is in `run.json`; fix the recipe |
| Repeated `execution_error` on one asset | Prompt/model interaction, or VRAM pressure | Fewer candidates or a smaller size; check VRAM in the profile |
| Gate `palette_conformance` fails | `palette_snap` skipped, or a non-sRGB source | Check the chain order in the spec |
| Gate `seamless_tile` fails | Generated without circular padding and no tile op | Add `tile_offset_blend` or fix the recipe |
| An asset is "missing" from a pack | The job was unapproved, rejected or failed | `sdga status`, then read the gate reasons in `run.json` |
| The second run regenerates everything | The style contract changed | Compare `contract_hash` in both runs |

## Local checks and docs

| Symptom | Check |
|---|---|
| `No module named tools` | Run from the repository root; `pythonpath = ["."]` is set in `pyproject.toml` |
| `mkdocs build --strict` fails on a link or anchor | Fix the link; strict mode is the docs gate and is not bypassed |
| `ruff` or `mypy` not found | Install the dev extra: `python -m pip install -e ".[dev]"` |
| Tests pass locally but not in CI | CI runs `pytest -m "not gpu"`, which includes the `slow` subprocess tests |
| `model_register.py check` fails on age | Re-review the cited licences and update the review date; never park the failure |

## Live GPU work

| Symptom | Check |
|---|---|
| The live workflow stays queued | No self-hosted runner with the required labels is online |
| The LoRA job fails on the dataset stage | The dataset must be licensed and in the declared layout |
| A live run passes locally but not in CI | Live jobs are manual by design; they are never required checks |

## Disk and retention

`sga gc` is the only thing that deletes runs or packs. Published assets are protected forever, an
interrupted run is protected, and a dry run lists targets separately from kept and protected
entries. Full semantics:
[Testing and operations §6.2](https://joeyhammoth.github.io/stable-diff-game-asset-generator/07-testing-and-operations/#62-disk-growth).
