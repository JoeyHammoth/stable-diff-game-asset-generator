---
title: Reproducible 2D game assets
description: A provenance-first, backend-agnostic asset pipeline for ComfyUI.
hide:
  - navigation
  - toc
---

<div class="sdga-hero" markdown>

# Pixel art as a build output

**stable-diff-game-asset-generator** turns declarative asset specs into an engine-neutral pack:
pixel-art tiles, sprite sheets, UI frames, normal maps, SFX, and a leitmotif-derived soundtrack.
It drives a remote ComfyUI over HTTP/WebSocket, then makes every step after the sampler
deterministic, gated, and traceable.

[Get started](getting-started.md){ .md-button .md-button--primary }
[Read the architecture](01-architecture.md){ .md-button }
[View on GitHub](https://github.com/JoeyHammoth/stable-diff-game-asset-generator){ .md-button }

</div>

<div class="grid cards" markdown>

-   **Backend-agnostic**

    No ComfyUI, torch, or Godot import in `src/sdga`. A fake backend runs the whole pipeline on a
    GPU-less CI runner; a live backend is one config line away.

-   **Provenance first**

    Every published file resolves to a `run.json` job: prompt, seed, recipe, backend profile,
    gate results, review decision, and file hash.

-   **Style as a contract**

    Palette, grid, checkpoint, LoRA, prompts, and seed policy are hashed into a style contract.
    A change invalidates the cache by design; an unrelated asset change does not.

-   **A gate or it didn't happen**

    Palette conformance, binary alpha, foot-line alignment, 9-slice symmetry, seam continuity,
    normal-map validity, audio loop seams, and byte-level pack integrity are all asserted.

-   **Engine-neutral output**

    A pack carries `pack.json`, files, `MANIFEST.sha256`, and `LICENSES.md`. The optional Godot
    adapter emits import hints, `SpriteFrames` data, nine-patch margins, and audio buses as data.

-   **Human review stays human**

    The pipeline measures; it does not judge taste. Candidates, approvals, rejections, and
    superseded variants are recorded instead of implied.

</div>

## The pipeline

```text
assets/*.yaml + sdga.toml + palette
        │
        ▼
   plan ──► resolve ──► ComfyUI ──► postprocess ──► gates ──► review ──► pack ──► adapter
   │          │                        │              │                     │
   └──────────┴── deterministic ───────┴──────────────┴─── provenance ─────┘
                     and testable on a GPU-less runner
```

Stages 1–2 and 4–6 need no backend. That is why the project can test its contracts, cache,
postprocessing, gates, review, publishing, retention, and engine adapter without a GPU.

## What is verified today

| Claim | Evidence |
|---|---|
| P0–P6 pipeline implemented | `364` GPU-free tests in the last full run; CI replays the fake pipeline end to end |
| Cache, resume, and retention behave as documented | Kill-and-resume tests plus a deterministic republish diff |
| Pack integrity is byte-level | `validate` re-hashes the manifest and every advertised file |
| Godot is a data consumer, not a dependency | Adapter output is schema-checked; no Godot binary in CI |
| A real ComfyUI can run the smoke path | `tools/live_smoke.py` is the opt-in, self-hosted workflow; it needs real model files |
| A style LoRA can be trained and evaluated | `tools/lora/` plus a manual GPU workflow; it needs a licensed dataset |

The **verified generation baseline is SD 1.5 + a pixel-art LoRA**. The December 2026 research
in [the pipeline landscape](08-pipeline-landscape-2026.md) maps the newer open-weight stack and
separates what is supported from what is merely planned. New model families become supported by a
recipe and a live evaluation, never by changing a table.

## 2026 modernization

The project is moving from a single SD 1.5-era stack to a **profile-based pipeline**:

- a commercially clean target: **FLUX.2 klein 4B** plus a compatible pixel LoRA;
- a native 64×64 anchor option: **RD Flow 64** for non-commercial work;
- motion: **Wan 2.2** image-to-video or **Qwen-Image-Edit-2511** pose transfer;
- true grid recovery: native `grid_recover` instead of naive nearest-neighbour, with
  `proper-pixel-art` / `unfake` / PixelOE kept as external comparisons;
- audio: **Stable Audio 3** or **ACE-Step 1.5** instead of non-commercial MusicGen weights.

Those are **research-selected candidates**, not claims of verified support. The register records
their licences, and the [modernization roadmap](10-modernization-roadmap.md) tracks the work.

!!! warning "Licensing is part of the build"
    A permissive LoRA on a non-commercial base is still non-commercial. RD Flow 64 weights are
    non-commercial (its outputs are not), Krea 2 and FLUX 3 Klein have revenue caps, and MusicGen
    weights are non-commercial. Read [Licensing](licensing.md) and the generated
    [model register](09-model-register.md) before shipping.

## Start here

<div class="grid cards" markdown>

-   [**Getting started**](getting-started.md)

    Install, run the fake pipeline, and connect a real ComfyUI.

-   [**Architecture**](01-architecture.md)

    The single backend seam and the rules that keep CI GPU-free.

-   [**Domain model**](02-domain-model.md)

    The vocabulary: asset, style contract, recipe, run, pack, gate, review.

-   [**Contracts and schemas**](03-contracts-and-schemas.md)

    `sdga.toml`, asset specs, recipes, request/run/pack formats, and the CLI contract.

-   [**Pipeline stages**](04-pipeline-stages.md)

    Exact algorithms and thresholds for plan, postprocess, gates, review, publish, and adapt.

-   [**Testing and operations**](07-testing-and-operations.md)

    Fixtures, contract tests, CI, live GPU smoke, LoRA training, and the runbook.

</div>
