<p align="center">
  <img alt="stable-diff-game-asset-generator: pixel art as a reproducible build output" src="https://raw.githubusercontent.com/JoeyHammoth/stable-diff-game-asset-generator/main/.github/assets/banner-dark.svg" width="100%">
</p>

# stable-diff-game-asset-generator wiki

**A provenance-first, backend-agnostic 2D game asset pipeline for ComfyUI.** It turns declarative
asset specs into pixel-art sprites, tiles, UI frames, normal maps, retro SFX and leitmotif-based
soundtracks, then gates and packs them with a licence record.

This wiki is the community notice-board: questions, symptoms, recipes and vocabulary. The
**[documentation site](https://joeyhammoth.github.io/stable-diff-game-asset-generator/)** is
canonical for architecture, contracts, pipeline stages and operations, and it is versioned with
the code.

## Start here

| If you want to… | Read |
|---|---|
| install it and produce a pack | [Getting started](https://joeyhammoth.github.io/stable-diff-game-asset-generator/getting-started/) |
| understand why it is built this way | [Architecture](https://joeyhammoth.github.io/stable-diff-game-asset-generator/01-architecture/) |
| know what a word means | [Glossary](Glossary) |
| fix an error | [Troubleshooting](Troubleshooting) |
| answer a common question | [FAQ](FAQ) |
| copy a working setup | [Recipes and examples](Recipes-and-Examples) |
| check what is actually supported | [What is verified](https://joeyhammoth.github.io/stable-diff-game-asset-generator/#what-is-verified-today) |
| check a model licence | [Model register](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml) |
| contribute | [CONTRIBUTING.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CONTRIBUTING.md) |

## Status

The **verified generation baseline is SD 1.5 + a pixel-art LoRA**. Modern models — FLUX.2 klein 4B,
RD Flow 64, Wan 2.2, Qwen-Image-Edit, Stable Audio 3, ACE-Step — are documented candidates. A
profile becomes supported when a recipe, a gate, a test and a live evaluation exist, not when it
appears in a table.

The full GPU-free suite and an end-to-end fake pipeline run in CI. The live ComfyUI smoke and LoRA
training are opt-in workflows that need a self-hosted GPU runner and real model files.

## What this wiki does not do

- It does not restate the reference. Pages link to the canonical doc instead of copying it.
- It does not record release notes; those live in
  [CHANGELOG.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CHANGELOG.md).
- It does not promise GPU results. Hardware and model claims name the profile and date, or they
  are marked unverified.

## Project links

- [Documentation site](https://joeyhammoth.github.io/stable-diff-game-asset-generator/)
- [Source](https://github.com/JoeyHammoth/stable-diff-game-asset-generator)
- [Project board](https://github.com/users/JoeyHammoth/projects/15)
- [Issues](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues)
- [Releases](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/releases)
