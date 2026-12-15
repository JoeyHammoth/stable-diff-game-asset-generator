<!-- BANNER:START -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/banner-dark.svg">
    <img alt="stable-diff-game-asset-generator: pixel art as a reproducible build output" src=".github/assets/banner-light.svg" width="100%">
  </picture>
</p>
<!-- BANNER:END -->

# stable-diff-game-asset-generator

Turn declarative asset specs into an engine-neutral pack — pixel-art tiles, sprite sheets, UI
frames, normal maps, SFX and a leitmotif-derived soundtrack — by driving a remote ComfyUI over its
HTTP/WebSocket API. Everything after the sampler is deterministic, gated and recorded, so style
consistency is a build failure instead of an opinion.

<!-- BADGES:START -->
[![CI](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-online-a8481c?style=flat-square&labelColor=0d1114)](https://joeyhammoth.github.io/stable-diff-game-asset-generator/)
[![Licence](https://img.shields.io/badge/licence-MIT-a8481c?style=flat-square&labelColor=0d1114)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-a8481c?style=flat-square&labelColor=0d1114)](pyproject.toml)
<!-- BADGES:END -->

[Documentation](https://joeyhammoth.github.io/stable-diff-game-asset-generator/) ·
[Wiki](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/wiki) ·
[Getting started](https://joeyhammoth.github.io/stable-diff-game-asset-generator/getting-started/) ·
[Changelog](CHANGELOG.md) · [Model register](model-register.yaml)

## Why this exists

Art generation is the least reproducible part of a 2D game pipeline. This project keeps the
generative step replaceable and makes every step around it ordinary, testable code.

- **Not part of ComfyUI.** Nothing here imports ComfyUI. It is a client of a server on the LAN, a
  GPU box, or a recorded fixture in CI.
- **Not part of Godot.** It emits a pack (`pack.json` + files + provenance). The Godot adapter in
  `examples/godot/` is an optional consumer, never a dependency, and no engine binary is required.
- **No GPU for the default suite.** A fake backend runs the whole pipeline on a CPU-only runner;
  the live smoke is opt-in.

| | |
|---|---|
| **One seam** | `GenerationBackend` is the only place behaviour varies by an external system. |
| **Capability probing** | `doctor` asks `/object_info` and `/system_stats` instead of assuming a node pack. |
| **Byte-stable plans** | The same inputs produce the same `plan.json`; seeds derive from asset identity and style hash. |
| **Cache with teeth** | Raw artifacts are cached; gates always re-run, so a threshold change never serves stale validation. |
| **Immutable packs** | Every pack has an id, a manifest, and provenance for every file. |
| **Human review** | Candidates, approvals, rejections and superseded variants are recorded, not implied. |

## Quick start

The example project uses the deterministic fake backend, so this needs no GPU, no ComfyUI and no
model downloads.

**1. Install.** Python 3.11 or newer.

```bash
git clone https://github.com/JoeyHammoth/stable-diff-game-asset-generator.git
cd stable-diff-game-asset-generator
python -m venv .venv
# macOS/Linux: . .venv/bin/activate    Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
```

**2. Generate one asset.**

```bash
sdga doctor --project examples
sdga run --project examples --asset terrain/moss_stone
```

`doctor` prints one row per check and names any missing node or model file. `run` writes
`runs/<run-id>/run.json` plus a review sheet.

**3. Publish and validate.**

```bash
sdga publish --project examples --allow-unreviewed
sdga validate --project examples
```

The pack lands in `packs/<pack-id>/` with `pack.json`, `MANIFEST.sha256` and `LICENSES.md`.
`validate` re-runs every gate and re-hashes every file without a backend:

```text
ASSET                          GATE                   STATUS  VALUE
terrain/moss_stone             dimensions_exact       pass    [32, 32]
terrain/moss_stone             grid_divisible         pass    [0, 0]
terrain/moss_stone             palette_conformance    pass    0
terrain/moss_stone             max_unique_colors      pass    1
terrain/moss_stone             seamless_tile          pass    0.0
ok
```

Next: [connect a real ComfyUI](https://joeyhammoth.github.io/stable-diff-game-asset-generator/getting-started/#connect-a-real-comfyui).

## How it works

```mermaid
flowchart LR
  spec["assets/*.yaml<br/>sdga.toml<br/>palette"] -->|plan| plan[Resolved request]
  plan -->|submit| backend[ComfyUI or fake backend]
  backend -->|artifacts| post[Deterministic postprocess]
  post -->|candidates| gates[Gates]
  gates -->|pass/reject| review[Human review]
  review -->|approved| pack[Immutable pack]
  pack -->|data only| adapter[Engine adapter]
```

Stages before and after the backend need no server, which is why the contracts, cache,
postprocessing, gates, review, publishing, retention and adapter are all testable in CI.
Deeper material: [architecture](docs/01-architecture.md) and
[contracts](docs/03-contracts-and-schemas.md).

## What is verified today

<!-- FACTS:START -->
The GPU-free suite is **561 tests**. CI runs every one of them on each pull
request, on a runner with no GPU, no ComfyUI and no torch.
<!-- FACTS:END -->

| Area | State |
|---|---|
| Core pipeline, cache, resume, gates, pack integrity | Verified by the GPU-free suite and an end-to-end fake pipeline in CI |
| Godot adapter (data only) | Verified; adapter output is schema-checked, no Godot binary in CI |
| Live ComfyUI smoke (`tools/live_smoke.py`) | Runnable, opt-in, self-hosted GPU workflow |
| Style-LoRA training (`tools/lora/`) | Runnable, opt-in, needs a licensed dataset and a GPU |
| Verified generation baseline | **SD 1.5 + a pixel-art LoRA** |
| FLUX.2 / Qwen / Wan / modern audio profiles | **Documented candidates, not yet verified** |

The December 2026 review of the open-weight stack is in
[docs/08-pipeline-landscape-2026.md](docs/08-pipeline-landscape-2026.md). The machine-readable
[`model-register.yaml`](model-register.yaml) records licence facts and is checked in CI; the
generated [model register](docs/09-model-register.md) is the human view. Nothing becomes
"supported" by appearing in a table — only by a recipe, a gate, a test and a live evaluation.

> [!IMPORTANT]
> Licensing is part of the build. A permissive LoRA on a non-commercial base is still
> non-commercial, and model weights are distributed neither with this repository nor with a pack.
> Read [docs/licensing.md](docs/licensing.md) before shipping.

## Commands

```text
sdga doctor                     # probe backend, validate recipes, list gaps
sdga plan  [--asset ID…]        # resolve specs → requests; no backend
sdga run   [--asset ID…] [--dry-run] [--resume [RUN]] [--force] [--no-cache]
sdga status [--run ID] [--json] # backend queue + latest run state
sdga validate [PACK|RUN]        # re-run gates and byte-level integrity; no backend
sdga review  [--asset ID] [--approve|--reject] [--note]
sdga publish [--run ID] [--json]  # write packs/<pack_id>/
sdga licenses [--prototype|--pack DIR]   # licence facts and obligations; no backend
sdga palette extract IMAGE      # author a palette once; never per asset
sdga adapt   --engine godot     # optional engine data from a pack
sdga gc      [--keep-runs N]    # provenance-safe retention
```

Exit codes are part of the contract: `0` success, `1` gate/review failure, `2` usage error,
`3` backend unavailable, `4` schema/validation error.

## Compatibility

| Component | Supported | Notes |
|---|---|---|
| Python | 3.11+ | CI tests 3.12; the package targets 3.11 syntax |
| ComfyUI | Optional | Separate process, reached over HTTP/WebSocket |
| GPU | Optional | The fake backend and every gate run on CPU |
| Godot | Optional | Packs are data; no engine binary is used by the generator |
| Platform | Any Python-supported OS | Recipes and config are project-relative, never absolute paths |

## Documentation

| | |
|---|---|
| Getting started | [docs/getting-started.md](docs/getting-started.md) |
| Architecture | [docs/01-architecture.md](docs/01-architecture.md) |
| Domain model | [docs/02-domain-model.md](docs/02-domain-model.md) |
| Contracts and schemas | [docs/03-contracts-and-schemas.md](docs/03-contracts-and-schemas.md) |
| Pipeline stages and gates | [docs/04-pipeline-stages.md](docs/04-pipeline-stages.md) |
| Testing and operations | [docs/07-testing-and-operations.md](docs/07-testing-and-operations.md) |
| 2026 landscape | [docs/08-pipeline-landscape-2026.md](docs/08-pipeline-landscape-2026.md) |
| Modernization roadmap | [docs/10-modernization-roadmap.md](docs/10-modernization-roadmap.md) |

The full index is [docs/documentation-map.md](docs/documentation-map.md). The
[wiki](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/wiki) holds the FAQ,
troubleshooting and recipes and links back here for anything canonical.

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

The default suite has **no GPU, no ComfyUI and no torch**. A live test belongs behind
`@pytest.mark.gpu`; CI installs no model weights. `slow` marks tests that spawn a real `sdga`
process, so the marker is a local convenience rather than a coverage switch.

## Non-goals

- Authoring or running game code.
- Bundling or downloading models, node packs, or a ComfyUI checkout.
- Judging whether art is *good* — that is the human review stage, recorded per asset.
- Being a general-purpose image tool. If a feature does not end up in `pack.json`, it is out of
  scope.
- Claiming a model is state of the art without a reproducible evaluation.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request; run `pytest -m "not gpu"`
and `mkdocs build --strict` first. Questions that are not bugs belong in
[SUPPORT.md](SUPPORT.md); security reports follow [SECURITY.md](SECURITY.md), never a public
issue.

## Licence

[MIT](LICENSE). Model weights, datasets and generated art carry their own terms — see
[NOTICE](NOTICE) and [docs/licensing.md](docs/licensing.md).
