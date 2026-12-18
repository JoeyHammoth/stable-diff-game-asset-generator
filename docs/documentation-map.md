# Documentation

Design and operating documentation for a modular, backend-agnostic game asset generation pipeline.
The implementation lives in `src/sdga/`; the published site is built from this directory with
MkDocs Material.

## Read in this order

| Doc | What it answers | Status |
|---|---|---|
| [index.md](index.md) | What is the project, what is verified, and where do I start? | current |
| [getting-started.md](getting-started.md) | How do I install it and produce a pack? | current |
| [01-architecture.md](01-architecture.md) | What are the modules and seams? Why is this separate from ComfyUI and Godot? | implemented |
| [02-domain-model.md](02-domain-model.md) | What do the words mean? What are the core types and invariants? | implemented |
| [03-contracts-and-schemas.md](03-contracts-and-schemas.md) | What exactly is in `sdga.toml`, an asset spec, a recipe, a request, a run record, a pack? | implemented |
| [04-pipeline-stages.md](04-pipeline-stages.md) | What happens in each of the eight stages, with exact algorithms and gate thresholds? | implemented |
| [05-gap-analysis.md](05-gap-analysis.md) | What in the existing guide is wrong, fragile, or missing — and why | research |
| [06-implementation-plan.md](06-implementation-plan.md) | In what order was it built, and how do we know each step is done? | implemented through P6 |
| [07-testing-and-operations.md](07-testing-and-operations.md) | How is it verified and operated? | current |
| [08-pipeline-landscape-2026.md](08-pipeline-landscape-2026.md) | What changed in the open 2D asset stack by December 2026? What is real, licensed, and still missing? | research/decision |
| [09-model-register.md](09-model-register.md) | Which models and tools may be used, under what licence and cap? | generated |
| [10-modernization-roadmap.md](10-modernization-roadmap.md) | What is the ordered path from SD 1.5 to a modern, verified pipeline? | current |
| [11-licensing-enforcement.md](11-licensing-enforcement.md) | How does an opt-in policy make the register refuse a pack? | implemented |
| [12-grid-recovery.md](12-grid-recovery.md) | How does `grid_recover` infer a non-integer grid, and what does it record? | implemented |
| [13-gpu-runner-and-flux2-profile.md](13-gpu-runner-and-flux2-profile.md) | How is the live GPU smoke run, and what are the FLUX.2 klein 4B profiles? | setup guide; live evidence pending |
| [14-flux2-pixel-lora-candidates.md](14-flux2-pixel-lora-candidates.md) | Which FLUX.2 pixel LoRA is structurally compatible, and why is none registered yet? | decision record; no adapter approved |
| [15-tiled-and-ldtk-handoff.md](15-tiled-and-ldtk-handoff.md) | How do I assemble a pack in Tiled or LDtk, build parallax layers, and hand textures to a PBR matcher? | walkthrough; editor steps not run in CI |
| [16-audio-provider-decision.md](16-audio-provider-decision.md) | Which commercial-safe audio provider replaces MusicGen, and what does the choice commit us to? | decision record; client and reference shim implemented, live run pending |
| [17-rdflow64-boundary.md](17-rdflow64-boundary.md) | How is RD Flow 64 kept non-commercial and separate from the shipping profile? | decision record; no live run |
| [18-motion-route.md](18-motion-route.md) | How do frames from a video model become one loopable sheet? | frames-to-sheet half implemented; Wan 2.2 half open |
| [19-distribution-and-packaging.md](19-distribution-and-packaging.md) | Can the project be installed from a registry such as npm or PyPI, and what is missing? | research/decision record; no registry publish yet |
| [licensing.md](licensing.md) | How do code, model, data, and output rights interact? | current |
| [changelog.md](changelog.md) | What changed recently? Rendered from `CHANGELOG.md` by a snippet, so there is one source. | generated |
| [stable-diffusion-pixel-art-pipeline.md](stable-diffusion-pixel-art-pipeline.md) | The original end-to-end guide: models, nodes, prompt craft, music layers, Godot setup | reference |
| [research/open-source-2d-game-asset-pipeline-dec-2026.md](research/open-source-2d-game-asset-pipeline-dec-2026.md) | The full December 2026 research input retained verbatim | reference |

## Build the site

```bash
python -m pip install -r requirements-docs.txt
mkdocs serve
mkdocs build --strict
```

The site is deployed to GitHub Pages by `.github/workflows/docs.yml`. The root community files are
included into the site with snippets, so `CONTRIBUTING.md`, `SECURITY.md`, and `CODE_OF_CONDUCT.md`
have one source of truth.

The repository wiki is authored in `docs/wiki/` and published by `.github/workflows/wiki.yml`. It
holds the FAQ, troubleshooting, recipes, glossary and guides, and links back here for canonical
depth. `Changelog.md` and `Roadmap.md` are generated from `CHANGELOG.md` and
`docs/10-modernization-roadmap.md` by `tools/wiki_sync.py`; docs-lint fails when either copy is
stale. Math uses `$...$`/`$$...$$` (KaTeX here, GitHub's native renderer on GitHub) and diagrams
use ```mermaid fences in both places.
The banner, social card and font sources are generated or stored under `.github/assets/` and
`docs/assets/`; `DOCS_AUDIT.md` records how they are produced and what was verified.

Two checks keep the prose honest. `python tools/readme_facts.py check` fails when the README's
badge row or verified-test block no longer matches the code, and `python tools/docs_links.py`
resolves every relative link and anchor here, in the README and in `docs/wiki/`
(`.github/workflows/docs-lint.yml`).

## The one-paragraph summary

A Python package (`sdga`) turns declarative asset specs into an **engine-neutral asset pack** by
driving a *remote* ComfyUI over its HTTP/WebSocket API. It never imports ComfyUI, never requires
Godot, and never hardcodes a path. Everything after the sampler — palette snapping, grid
  recovery/downscaling, sprite anchoring, 9-slice mirroring, depth→normal conversion, loop crossfading,
validation, packaging — is deterministic, in-repo, and asserted by named gates. Style consistency
is therefore a build failure rather than an aesthetic judgement, and the whole pipeline except the
GPU step runs in CI.

## Conventions used in these docs

- **Must** = enforced in code or CI. **Should** = review-level. **May** = optional.
- Code fences marked `json`/`yaml`/`toml` are schema examples, not illustrative fragments; field
  names match the implementation.
- Cross-references use relative links; section anchors are stable.
- Claims that depend on a live machine name the profile and date. Vendor performance claims are
  labelled as reported, not measured.
- Licence facts live in `model-register.yaml`; generated docs are not hand-edited.
