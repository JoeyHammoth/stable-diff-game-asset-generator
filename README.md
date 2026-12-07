# stable-diff-game-asset-generator

**Pixel art as a reproducible build output.**

[![CI](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/actions/workflows/ci.yml)
[![Docs](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/actions/workflows/docs.yml/badge.svg)](https://joeyhammoth.github.io/stable-diff-game-asset-generator/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

A modular, backend-agnostic pipeline that turns declarative asset specs into an **engine-neutral
asset pack** — pixel-art tiles, sprite sheets, UI frames, normal maps, SFX, and a
leitmotif-derived soundtrack — by driving a ComfyUI server over its HTTP/WebSocket API.

It is deliberately separate from both ends of the problem:

- **Not part of ComfyUI.** Nothing in this repo imports ComfyUI. It is a client of a remote
  ComfyUI, a GPU box on the LAN, or a recorded fixture server in CI.
- **Not part of Godot.** It emits a pack (`pack.json` + files + provenance). An engine importer is
  a separate concern; `examples/godot/` is an optional consumer sample, never part of the
  generator or its CI. No Godot binary is required to generate or validate art.

Everything after the sampler is deterministic and versioned here: palette locking, grid
downscaling, sprite anchoring, 9-slice symmetry, depth→normal conversion, loop crossfading,
validation gates, and packaging. That is what makes style consistency a build failure instead of
an opinion.

**Documentation:** [joeyhammoth.github.io/stable-diff-game-asset-generator](https://joeyhammoth.github.io/stable-diff-game-asset-generator/) · **Wiki:** [github.com/JoeyHammoth/stable-diff-game-asset-generator/wiki](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/wiki)

---

## Status

**P0–P6 implemented and CI-verified** on a GPU-less runner: generation, caching, resume, review,
publishing, integrity-checked audit, retention, and the optional Godot adapter. A full GPU-free run
is **369 tests** plus an end-to-end fake pipeline.

| Area | State |
|---|---|
| Core pipeline, cache, resume, gates, pack integrity | Verified |
| Godot adapter (data only) | Verified |
| Live ComfyUI smoke | Opt-in, self-hosted GPU workflow |
| Style-LoRA training/evaluation | Opt-in, licensed dataset + GPU workflow |
| Current verified generation baseline | **SD 1.5 + pixel-art LoRA** |
| FLUX / Qwen / Wan / modern audio profiles | **Documented candidates, not yet verified** |

The two GPU-dependent tracks are runnable:
`tools/live_smoke.py` exercises doctor/run/publish/validate/adapt against a real ComfyUI (its
`--fake` mode runs the same five steps locally, with no server or weights), and
[`tools/lora/`](tools/lora/README.md) validates a licensed dataset, prepares kohya's input, and
wraps checkpoint training. Neither needs to run in the GPU-free CI job.

## Quick start

```bash
python -m venv .venv
# activate the virtual environment for your shell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"

sdga doctor --project examples
sdga run --project examples --asset terrain/moss_stone
sdga publish --project examples --allow-unreviewed
sdga validate --project examples "$(ls -d examples/packs/* | tail -1)"
```

The example uses the deterministic fake backend, so this works with no GPU, no ComfyUI, and no
model downloads. See [Getting Started](docs/getting-started.md) to connect a real server.

## What it does

```
assets/*.yaml + sdga.toml + palette
        │
        ▼
   plan ──► resolve ──► ComfyUI ──► postprocess ──► gates ──► review ──► pack ──► adapter
   │          │                        │              │                     │
   └──────────┴── deterministic ───────┴──────────────┴─── provenance ─────┘
```

- **One seam.** `GenerationBackend` is the only place behaviour varies by an external system.
  `ComfyUIBackend` is real; `FakeBackend` makes the whole pipeline testable on CPU.
- **Capability probing.** `doctor` asks `/object_info` and `/system_stats` for nodes, model files,
  input shapes, versions, and VRAM instead of assuming a node pack.
- **Plans are byte-stable.** The same inputs produce the same `plan.json`; seeds derive from asset
  identity and style hash, so adding an asset does not reshuffle existing art.
- **Raw artifacts are cached; gates always re-run.** A cache hit is byte-identical to a fresh
  generation, and changing a threshold does not serve stale validation.
- **Publishing is immutable.** A pack has a new id, a manifest, and provenance for every file.
- **Review is human.** Candidates, approvals, rejections, and superseded variants are recorded.

## Commands

```text
sdga doctor                     # probe backend, validate recipes, list gaps
sdga plan  [--asset ID…]        # resolve specs → requests; no backend
sdga run   [--asset ID…] [--dry-run] [--resume [RUN]] [--force] [--no-cache]
sdga status [--run ID] [--json] # backend queue + latest run state
sdga validate [PACK|RUN]        # re-run gates and byte-level integrity; no backend
sdga review  [--asset ID] [--approve|--reject] [--note]
sdga publish [--run ID]         # write packs/<pack_id>/
sdga licenses [--prototype|--pack DIR]
                                # licence facts and obligations; no backend
sdga palette extract IMAGE      # author a palette once; never per asset
sdga adapt   --engine godot     # optional engine data from a pack
sdga gc      [--keep-runs N]    # provenance-safe retention
```

Exit codes are part of the contract: `0` success, `1` gate/review failure, `2` usage error,
`3` backend unavailable, `4` schema/validation error.

## 2026 pipeline landscape

The December 2026 research review is in
[docs/08-pipeline-landscape-2026.md](docs/08-pipeline-landscape-2026.md). It covers the newer
open-weight stack and, importantly, the licence traps:

- **FLUX.2 klein 4B** is the commercially clean modern candidate (Apache-2.0).
- **FLUX 3 Image Klein** and **Krea 2** are revenue-capped; **RD Flow 64** weights are
  non-commercial even though its outputs are not.
- **Wan 2.2** is the open video-motion route; **Qwen-Image-Edit-2511** is the pose-transfer route.
- **Stable Audio 3** and **ACE-Step 1.5** replace **MusicGen**, whose released weights are
  non-commercial.
- **Grid recovery is implemented** as the native `grid_recover` op before `palette_snap`; the
  `downscale_box` chain stays as the deterministic fallback. `proper-pixel-art` / `unfake` /
  PixelOE remain external comparisons.

The machine-readable [`model-register.yaml`](model-register.yaml) records the licence facts and is
checked in CI. An opt-in `[licensing]` policy makes `doctor` and `publish` refuse unknown,
prohibited, or over-cap components; see
[licensing enforcement](docs/11-licensing-enforcement.md). The generated
[model register](docs/09-model-register.md) is the human view. The
[modernization roadmap](docs/10-modernization-roadmap.md) tracks the work that requires code or a
GPU run.

> **Licensing is not optional.** A permissive LoRA on a non-commercial base is still
> non-commercial. Model weights are not distributed with this repository or with a pack. Read
> [docs/licensing.md](docs/licensing.md) before shipping.

## Architecture and contracts

| | |
|---|---|
| Architecture | [docs/01-architecture.md](docs/01-architecture.md) |
| Domain model | [docs/02-domain-model.md](docs/02-domain-model.md) |
| Formats & contracts | [docs/03-contracts-and-schemas.md](docs/03-contracts-and-schemas.md) |
| Pipeline stages & gates | [docs/04-pipeline-stages.md](docs/04-pipeline-stages.md) |
| Review of the source guide | [docs/05-gap-analysis.md](docs/05-gap-analysis.md) |
| Build order | [docs/06-implementation-plan.md](docs/06-implementation-plan.md) |
| Testing & operations | [docs/07-testing-and-operations.md](docs/07-testing-and-operations.md) |
| 2026 landscape | [docs/08-pipeline-landscape-2026.md](docs/08-pipeline-landscape-2026.md) |
| Model and tool register | [docs/09-model-register.md](docs/09-model-register.md) |
| Modernization roadmap | [docs/10-modernization-roadmap.md](docs/10-modernization-roadmap.md) |

The original end-to-end guide is retained as the domain reference:
[docs/stable-diffusion-pixel-art-pipeline.md](docs/stable-diffusion-pixel-art-pipeline.md).

## Development

```bash
ruff check .
ruff format --check .
mypy
pytest -m "not slow and not gpu"   # fast loop: skips the subprocess end-to-end tests
pytest -m "not gpu"                # everything CI runs
python tools/model_register.py check --docs docs/09-model-register.md
mkdocs build --strict
```

The default suite has **no GPU, no ComfyUI, and no torch**. A live test belongs behind
`@pytest.mark.gpu`; the CI workflow installs no model weights. `slow` marks the tests that spawn a
real `sdga` process, so the marker is a local convenience rather than a coverage switch.

- [Contributing](CONTRIBUTING.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Security policy](SECURITY.md)
- [License](LICENSE) and [NOTICE](NOTICE)

## Non-goals

- Authoring or running game code.
- Bundling or downloading models, node packs, or a ComfyUI checkout.
- Judging whether art is *good* — that is the human review stage, recorded per asset.
- Being a general-purpose image tool. If a feature does not end up in `pack.json`, it is out of
  scope.
- Claiming a model is state of the art without a reproducible evaluation.
