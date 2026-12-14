# Working in this repository

`sdga` turns declarative asset specs into an engine-neutral pack: it plans the request, submits
it to a remote ComfyUI (or the fake backend), postprocesses deterministically, gates the result,
packs it with provenance, and adapts it for an engine. Everything after the sampler must stay
deterministic and testable without a GPU.

`CONTRIBUTING.md` holds the review process and the rules. This page is what you need before your
first edit.

## The commands CI runs

```bash
python -m venv .venv
. .venv/bin/activate                 # Windows: .venv/Scripts/activate
python -m pip install -e ".[dev]"

ruff check .
ruff format --check .
mypy                                 # src/sdga only
pytest -m "not gpu"                  # no GPU, no ComfyUI, no torch
mkdocs build --strict
python tools/model_register.py check --docs docs/09-model-register.md
python tools/readme_facts.py check
python tools/docs_links.py
```

Every command must pass with no GPU, no ComfyUI and no model weights. A test that needs live
generation is behind `@pytest.mark.gpu` and stays out of the default job; `@pytest.mark.slow` is
for a test that spawns real processes and CI still runs it.

A red check is the point of the check. Gates, thresholds and assertions are the product here, so
fix the cause and keep the assertion.

## Layout

| Path | Holds |
|---|---|
| `src/sdga/` | The package: planning, backends, postprocess, gates, review, packing, adapter |
| `tests/` | GPU-free suite; `tests/fixtures/` and `tests/replay.py` drive the seam |
| `examples/` | The fake-backend project every CI step and the quick start use |
| `profiles/` | Live ComfyUI profiles, each with its own `sdga.toml` and recipes |
| `tools/` | Checkers and gates that CI calls: `gates.py`, `live_smoke.py`, `model_register.py` |
| `docs/` | The MkDocs site; `docs/wiki/` is the wiki source |

## Where each change starts

- **A module, its seams, or the backend contract** — `docs/01-architecture.md` first, then
  `src/sdga/`. `tests/test_architecture.py` holds the structural rules; a new cross-module import
  probably belongs there instead.
- **A postprocess op, a gate, or a stage** — `docs/04-pipeline-stages.md` for the algorithm and
  threshold, `CONTRIBUTING.md` for the checklist. Ship the gate that detects the op's absence.
- **A model profile or a new model claim** — the verification protocol in
  `docs/08-pipeline-landscape-2026.md`, a row in `model-register.yaml`, and a `tools/live_smoke.py`
  profile. A model is supported when a recipe, a gate, a test and a live evaluation exist.
- **A word or a contract** — `docs/02-domain-model.md` and `docs/03-contracts-and-schemas.md` are
  the vocabulary and the field names. Use their words in code, commits and issues.
- **The README, the site, or the wiki** — `docs/documentation-map.md` says where a page belongs and
  `DOCS_AUDIT.md` records the theme and preset decisions. Run `python tools/readme_facts.py render`
  after adding tests, and `python tools/docs_links.py` after moving a page.
- **The licence register** — regenerate its page (`python tools/model_register.py render`) instead
  of editing `docs/09-model-register.md` by hand.

## Facts that must stay true

- `src/sdga` never imports ComfyUI; the backend is reachable only over HTTP/WebSocket.
- A pack is data. Godot is a consumer in `examples/godot/`, and no engine binary is required.
- Configuration is project-relative. Absolute paths and personal machine names fail review.
- Every published file has a manifest entry and provenance.
- A number in the README or on the site comes from the code: regenerate it rather than typing it.
- Claims name their evidence. The verified baseline is SD 1.5 + a pixel-art LoRA; FLUX.2, RD Flow
  64, Wan, Qwen and the audio models are documented candidates until a live evaluation is recorded.

## Commits

One logical change per commit, imperative mood, and the reason in the body. Reference the issue
when one exists. Do not commit `runs/`, `packs/`, `.sdga/`, built sites, model weights, or data.
