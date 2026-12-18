<p align="center">
  <img alt="stable-diff-game-asset-generator: pixel art as a reproducible build output" src="https://raw.githubusercontent.com/JoeyHammoth/stable-diff-game-asset-generator/main/.github/assets/banner-dark.svg" width="100%">
</p>

# stable-diff-game-asset-generator wiki

**A provenance-first, backend-agnostic 2D game asset pipeline for ComfyUI.** It turns declarative
asset specs into pixel-art sprites, tiles, UI frames, normal maps, retro SFX and leitmotif-based
soundtracks, then gates and packs them with a licence record.

The wiki holds the live [Changelog](Changelog) and [Roadmap](Roadmap), plus the community pages:
questions, symptoms, recipes and vocabulary. The
**[documentation site](https://joeyhammoth.github.io/stable-diff-game-asset-generator/)** stays
canonical for architecture, contracts, pipeline stages and operations, and it is versioned with the
code.

## How it works

```mermaid
flowchart LR
  spec["assets/*.yaml<br/>sdga.toml<br/>palette"] -->|plan| plan[Resolved request]
  plan -->|submit| backend[ComfyUI or fake backend]
  backend -->|artifacts| post[Deterministic postprocess]
  post -->|candidates| gates[Gates]
  gates -->|pass or reject| review[Human review]
  review -->|approved| pack[Immutable pack]
  pack -->|data only| adapter[Engine adapter]
```

Stages before and after the backend need no server. That is why the contracts, cache, postprocess,
gates, review, publishing, retention and engine adapter all run in GPU-free CI.

## Wiki contents

| Page | What it gives you |
|---|---|
| [Changelog](Changelog) | Every notable change, generated from `CHANGELOG.md` on each sync |
| [Roadmap](Roadmap) | The ordered modernization phases and the open tickets that block them |
| [FAQ](FAQ) | Short answers to common questions |
| [Troubleshooting](Troubleshooting) | Symptom, diagnosis and action for common failures |
| [Recipes and examples](Recipes-and-Examples) | Working setups to copy |
| [Glossary](Glossary) | The exact vocabulary used in code and docs |
| [Architecture](Architecture) | Hard rules, layering and the single backend seam |
| [Pipeline stages](Pipeline-Stages) | The eight stages, gate formulas and audio loop rules |
| [Operations](Operations) | Checks, exit codes, retention and live GPU status |
| [Licensing](Licensing) | Model, adapter and output rights, with the current caps |
| [The 2026 landscape](2026-Landscape) | Verified, conditional and research-lead model candidates |
| [Contributing](Contributing) | The local loop, review rules and where a change starts |

## Start in three commands

The example project uses the deterministic fake backend, so this needs no GPU, no ComfyUI and no
model downloads.

```bash
sdga doctor --project examples
sdga run --project examples --asset terrain/moss_stone
sdga publish --project examples --allow-unreviewed
sdga validate --project examples
```

## Status

The **verified generation baseline is SD 1.5 + a pixel-art LoRA**. Modern models — FLUX.2 klein 4B,
RD Flow 64, Wan 2.2, Qwen-Image-Edit, Stable Audio 3, ACE-Step — are documented candidates. A
profile becomes supported when a recipe, a gate, a test and a live evaluation exist, not when it
appears in a table.

The full GPU-free suite and an end-to-end fake pipeline run in CI. The live ComfyUI smoke and LoRA
training are opt-in workflows that need a self-hosted GPU runner and real model files. The
[roadmap](Roadmap) names the open tickets and what blocks each one.

## Project links

- [Documentation site](https://joeyhammoth.github.io/stable-diff-game-asset-generator/)
- [Source](https://github.com/JoeyHammoth/stable-diff-game-asset-generator)
- [Changelog source](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CHANGELOG.md)
- [Project board](https://github.com/users/JoeyHammoth/projects/15)
- [Issues](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues)
- [Releases](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/releases)
