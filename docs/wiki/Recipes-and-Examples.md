# Recipes and examples

Working setups to copy, and where the canonical detail lives. Every command below is from the
repository and needs no GPU.

## The example project

`examples/` is a complete project: `sdga.toml`, four asset files, a 16-colour palette, recipes,
a MIDI leitmotif, and an optional Godot consumer. It is what the quick start runs.

```bash
sdga doctor --project examples
sdga run --project examples
sdga review --project examples --asset terrain/moss_stone --approve
sdga publish --project examples
sdga validate --project examples
```

## What is in the repository

| Path | What it gives you |
|---|---|
| `examples/assets/` | Asset specs for terrain, characters, UI, audio and extras |
| `examples/recipes/` | Graph JSON recipes with `requires` blocks and declared outputs |
| `examples/palettes/` | A locked 16-colour palette |
| `examples/godot/` | A consumer sample that reads pack data; not part of the generator |
| `examples/licensing/` | A runnable `[licensing]` policy example |
| `examples/external-model/` | A register and config for a model outside the repository |
| `profiles/` | FLUX.2 klein 4B and base-4B candidate profiles (unverified) |
| `recipes/` | The default recipe set |

## Common tasks

| Task | Start with |
|---|---|
| Add an asset | An existing spec in `examples/assets/`, then the [asset spec contract](https://joeyhammoth.github.io/stable-diff-game-asset-generator/03-contracts-and-schemas/) |
| Author a palette | `sdga palette extract IMAGE` — once per project, never per asset |
| Try the pipeline without a GPU | The fake backend in `examples/sdga.toml` |
| Run a real server | [Getting started: connect a real ComfyUI](https://joeyhammoth.github.io/stable-diff-game-asset-generator/getting-started/#connect-a-real-comfyui) |
| Assemble a pack in Tiled or LDtk | [Tiled and LDtk handoff](https://joeyhammoth.github.io/stable-diff-game-asset-generator/15-tiled-and-ldtk-handoff/) |
| Evaluate a new model | [Verification protocol](https://joeyhammoth.github.io/stable-diff-game-asset-generator/08-pipeline-landscape-2026/#7-verification-protocol-for-a-new-model-profile) |

## Rules that keep examples working

- Paths are project-relative. No absolute paths or machine names in specs, recipes or packs.
- A recipe is data with `${slot}` markers; never fork Python code for a model.
- A candidate profile stays out of the supported table until a live evaluation is recorded.
- Generated output (`runs/`, `packs/`, `.sdga/`) is never committed.
