# Getting Started

This is the shortest path to a valid pack. The example project uses the deterministic fake backend,
so it needs no GPU, no ComfyUI, and no model downloads.

## Requirements

| Component | Version | Notes |
|---|---|---|
| Python | 3.11+ | CI tests 3.12; the package targets 3.11 syntax |
| Git | any recent | The project is a normal Python package |
| ComfyUI | optional | Only for live generation; it runs out of process |
| GPU | optional | The fake backend and all gates run on CPU |

## Install

```bash
git clone https://github.com/JoeyHammoth/stable-diff-game-asset-generator.git
cd stable-diff-game-asset-generator
python -m venv .venv
```

Activate the environment for your shell, then:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Verify the CLI and the example project:

```bash
sdga --help
sdga doctor --project examples
sdga plan --project examples
sdga run --project examples --asset terrain/moss_stone
sdga publish --project examples --allow-unreviewed
sdga validate --project examples "$(ls -d examples/packs/* | tail -1)"
```

A successful run reports one accepted asset and writes a pack containing `pack.json`,
`MANIFEST.sha256`, and `LICENSES.md`.

## The project file

Every project contains `sdga.toml`, `assets/**/*.yaml`, a palette, and optionally recipes and
references. Paths are always project-relative. The complete schema is in
[Contracts and Schemas](03-contracts-and-schemas.md).

```toml
schema = 1

[project]
name = "mygame"
root = "."
asset_globs = ["assets/**/*.yaml"]

[style]
name = "mygame"
trigger_token = "MyGameStyle"
grid = 32
generation_size = [512, 512]
palette = "palettes/my-palette.gpl"
palette_colors = 16
checkpoint = "my-checkpoint.safetensors"
seed_policy = "derived"
positive_anchors = ["MyGameStyle", "clean pixel art", "flat colors"]
negative_anchors = ["blurry", "anti-aliasing", "photorealistic"]

[[style.loras]]
name = "my-style.safetensors"
strength_model = 0.85
strength_clip = 0.85

[backend]
kind = "fake"          # switch to "comfyui" when a server is listening
url = "http://127.0.0.1:8188"
ws_url = "ws://127.0.0.1:8188/ws"
```

## Connect a real ComfyUI

ComfyUI is a separate process with its own Python environment, custom nodes, and model files.
`sdga` is a client; it never imports ComfyUI.

1. Start ComfyUI with `--listen` if it is on another machine.
2. Put the checkpoint and LoRA files in ComfyUI's `models/checkpoints` and `models/loras` folders.
3. Set `[backend].kind = "comfyui"` and the URL/WS URL.
4. Run `sdga doctor`. It probes `/object_info` and `/system_stats` and names every missing node or
   model file, with the folder it belongs in.
5. Generate one representative asset with `--no-cache` before running the whole pack.

```bash
sdga doctor --project mygame
sdga run --project mygame --asset terrain/moss_stone --no-cache
sdga review --project mygame --asset terrain/moss_stone --approve
sdga publish --project mygame
sdga adapt --project mygame --engine godot --pack mygame/packs/<pack-id>
```

The live GPU smoke test is the same path in one command:

```bash
SDGA_COMFY_URL=http://127.0.0.1:8188 \
SDGA_CKPT=my-checkpoint.safetensors \
SDGA_LORA=my-style.safetensors \
python tools/live_smoke.py --workdir /tmp/sdga-live-smoke
```

## Check licences before generating

The register records model and tool terms, including revenue caps and output restrictions:

```bash
python tools/model_register.py check --docs docs/09-model-register.md
python tools/model_register.py render
```

The generated [model register](09-model-register.md) is a licence inventory, not legal advice.
A permissive adapter does not change a non-commercial base model. The pack's `LICENSES.md` records
what produced the art, but the project does not grant third-party model rights.

## Current baseline and the modernization path

The live recipes and the verified smoke test use **SD 1.5 + a pixel-art LoRA**. The
[December 2026 landscape](08-pipeline-landscape-2026.md) describes a newer, mostly open-weight
stack. The project treats those as candidates:

1. Choose a model profile by licence, VRAM, and output rights.
2. Add a recipe and capability requirements.
3. Run a live smoke and compare gate values against the SD 1.5 baseline.
4. Record the result in the pack and the model register.
5. Only then describe the profile as supported.

The backlog for this work is in [Modernization Roadmap](10-modernization-roadmap.md).

## Next steps

- Read [Architecture](01-architecture.md) for the one seam that makes the pipeline testable.
- Read [Testing and Operations](07-testing-and-operations.md) before connecting a GPU.
- Read [Contributing](contributing.md) before opening a pull request.
