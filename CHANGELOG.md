# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project aims to follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- A checked model and tool licence register (`model-register.yaml`) with generated documentation.
- A December 2026 pipeline landscape review, including primary-source corrections and a
  commercially aware selection guide.
- A modernization roadmap for model profiles, true grid recovery, video motion, and commercial
  audio.
- A MkDocs Material developer site deployed to GitHub Pages.
- Contribution, security, conduct, support, and citation files.
- Issue forms, pull-request template, CODEOWNERS, Dependabot, CodeQL, dependency review, and a
  tagged release workflow.
- Opt-in `[licensing]` enforcement in `doctor` and `publish`, with alias resolution, commercial
  caps, prototype packs marked non-shippable, and licence facts in `pack.json` and `LICENSES.md`.
- Native `grid_recover` postprocess op for non-integer fake-pixel grids, run metadata, and a
  `grid_consistency` gate for frame sequences.
- A checked-in FLUX.2 klein 4B live-smoke profile and a self-hosted GPU runner guide.
- A self-contained `examples/licensing/` policy example with alias resolution and no GPU dependency.
- A configurable licence-register freshness check, with a 90-day PR window and a monthly 120-day
  review workflow that maintains one owner-assigned issue without editing licence facts.
- A primary-source review of FLUX.2 klein 4B pixel-LoRA candidates, recording why no adapter is
  registered yet.
- A non-distilled FLUX.2 klein base 4B live-smoke profile for adapters trained on the base
  checkpoint, wired into `tools/live_smoke.py` and the `live-comfyui` workflow.
- `tools/register_review.py`, with deterministic tests for stale-register issue creation, reuse,
  reassignment, dry-run output, and missing-assignee failure.

### Changed

- README and docs now distinguish the verified SD 1.5 baseline from documented modernization
  candidates.
- MusicGen is explicitly marked as a prototype-only bed because its released weights are
  non-commercial.
- CI now checks the licence register and keeps the generated docs in sync.
- `doctor` reports licensing as skipped when no policy is configured, rather than claiming a
  licence check happened.

## [0.1.0] - 2026-11-16

### Added

- P0–P6 pipeline: planning, fake and ComfyUI backends, deterministic postprocess, gates, review,
  caching, resume, retries, concurrency, publishing, integrity validation, retention, audio, and
  the optional Godot adapter.
- GPU-free CI plus opt-in live ComfyUI and style-LoRA training workflows.
- The original domain guide and the architecture, domain, contract, pipeline, gap-analysis,
  implementation, and operations documents.
