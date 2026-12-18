# Modernization Roadmap

> Generated from [`docs/10-modernization-roadmap.md`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/docs/10-modernization-roadmap.md) by `tools/wiki_sync.py`. The live state is on the [project board](https://github.com/users/JoeyHammoth/projects/15) and [open issues](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues).

> The 2026 landscape is documented in [The 2026 Pipeline Landscape](https://joeyhammoth.github.io/stable-diff-game-asset-generator/08-pipeline-landscape-2026/).
> This page turns it into an ordered, verifiable programme. GitHub issues carry the live state;
> this page is the map.

The rule for every item: **a capability is supported when a recipe, a gate, a test, and a live
evaluation exist.** A model name in a table is not support.

---

## Phase M0 — Make the current project publishable

| Outcome | Why it comes first | Acceptance |
|---|---|---|
| Developer site and current docs | The project is hard to evaluate from the README alone | GitHub Pages builds in strict mode from `docs/` |
| Governance and security files | Contributors need a route to report bugs and vulnerabilities | `CONTRIBUTING`, `SECURITY`, `CODE_OF_CONDUCT`, issue/PR templates present |
| Repository metadata | Search and discovery reflect the actual project | Description and topics set on GitHub |
| CI/CD baseline | Every later change needs a trustworthy gate | Lint, format, types, tests, docs build, model-register check, CodeQL, dependency review |
| Wiki front door | Users who land in the wiki get the same current architecture | Wiki Home, architecture, pipeline, licensing, operations, contributing |

---

## Phase M1 — Enforce model and licence choices

**Problem (before M1):** the register recorded licences, but the generator did not consult it. A
project could configure a non-commercial checkpoint and publish a pack with only a warning in the
model name.

**Work:**

1. Add a `[licensing]` table or a project-level register path.
2. Resolve the configured checkpoint and each LoRA to a register entry.
3. `doctor` fails on an unknown model or a prohibited use; warns on secondary evidence.
4. `publish` records the resolved licence facts in `LICENSES.md`.
5. A `--prototype` switch permits non-commercial weights but marks the pack non-shippable.

**Acceptance:** a fake project with a non-commercial checkpoint fails `doctor`; a commercial
project with an Apache-2.0 base and compatible adapter passes; the pack's licence file contains the
resolved model, adapter, and cap facts.

**Status:** implemented as an opt-in `[licensing]` policy. Projects that do not opt in report the
check as skipped. See [Licensing Enforcement](https://joeyhammoth.github.io/stable-diff-game-asset-generator/11-licensing-enforcement/).

---

## Phase M2 — Verify a commercially clean modern image profile

**Candidate:** FLUX.2 klein 4B + a compatible pixel LoRA, with an RD Flow 64 anchor experiment
kept separate and non-commercial. The separation is proposed in
[RD Flow 64 boundary](https://joeyhammoth.github.io/stable-diff-game-asset-generator/17-rdflow64-boundary/).

**Work:**

1. Add a profile recipe with capability requirements and output node.
2. Record the actual VRAM, ComfyUI version, node packs, and model filenames.
3. Generate one terrain tile, one UI frame, one sprite sheet, one icon, one normal map, and one
   concept.
4. Compare gates against the SD 1.5 baseline; investigate any material drift.
5. Add a live smoke profile and run it on a real GPU runner.

**Acceptance:** every representative asset passes the same gates as the baseline, the live smoke
reports the new profile, and the docs no longer call the profile "planned".

**Status:** the checked-in
[FLUX.2 klein 4B profile](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/tree/main/profiles/flux2-klein-4b)
and the runner guide are drafted. The
[pixel-LoRA candidate review](https://joeyhammoth.github.io/stable-diff-game-asset-generator/14-flux2-pixel-lora-candidates/) found structural candidates but
no adapter with a reconciled training-data licence, so no row is registered. A second profile
now targets the non-distilled base 4B for the two base-trained adapters, with the same
candidate status. No live artifact exists yet, so issue #24 stays open and the profile is a candidate under test, not a verified
support claim.

**Do not:** add a model without a recipe, or claim quality superiority without a documented test.

---

## Phase M3 — True pixel recovery

**Problem:** `downscale_box` averages a render into the target size. It is deterministic and
better than naive nearest-neighbour, but it does not recover a non-integer fake grid. AI output
often has uneven "pixels"; a true recovery pass is the current quality-critical upgrade.

**Candidates:** `proper-pixel-art` (MIT), `unfake` (MIT), PixelOE (Apache-2.0). Prefer
`proper-pixel-art` for already-pixel-style sources and shared frame grids; PixelOE for photos/3D.

**Work:**

1. Add an optional postprocess op or external adapter before `palette_snap`.
2. Infer scale and grid; apply one palette across a frame sequence.
3. Record the inferred scale, grid, and palette hash in the run.
4. Add a gate that fails a drifting grid or a per-frame palette.
5. Keep the existing deterministic chain as the fallback and CI path.

**Acceptance:** a fixture with a non-integer fake pixel scale becomes a clean grid; every frame in
a sequence shares one palette; the run records the inferred values; no new mandatory GPU or
network dependency.

**Status:** implemented natively as `grid_recover`, with `grid_consistency` and deterministic
fixtures. The existing box/nearest chain remains the fallback. See
[True Grid Recovery](https://joeyhammoth.github.io/stable-diff-game-asset-generator/12-grid-recovery/).

---

## Phase M4 — Motion: video and pose, side by side

**Problem:** the pose-transfer route is implemented; the open-source video route is not. Cycles
(walk/idle/run) usually want temporal consistency; attacks and specials want exact designed poses.

**Work:**

1. Add an opt-in Wan 2.2 image-to-video recipe family.
2. Normalise frame order numerically, pick one loop period, stabilise feet and scale.
3. Re-draw at the pixel grid and apply one shared palette.
4. Keep the pose recipes and document when each route is appropriate.
5. Gate loop continuity, foot-line stability, and frame count.

**Acceptance:** a walk cycle from one anchor produces a loopable sheet with stable feet and one
palette; the existing pose path still passes; the docs explain the trade-off.

**Hardware note:** the full Wan + Krea chain is a 24 GB-class workflow. Do not advertise it as an
8 GB path without measured evidence.

**Status:** the frames-to-sheet half is implemented as `src/sdga/motion.py` with the
`tools/motion_sheet.py` command (numerical frame order, one loop period, foot-line
stabilisation, sheet assembly), with tests that need no GPU. The Wan recipe family and the live
run are open. See [Motion route](https://joeyhammoth.github.io/stable-diff-game-asset-generator/18-motion-route/).

---

## Phase M5 — Commercial audio and SFX

**Problem:** the MusicGen bed is useful but non-commercial. The shipping options are Stable Audio
3 (Community licence, US\$1M cap) and ACE-Step 1.5 (MIT).

**Work:**

1. Add one provider behind the existing audio seam, keeping the offline synth for CI.
2. Keep the authored leitmotif mixed at fixed gain; the model supplies texture and harmony only.
3. Preserve beat alignment, loop seam, peak, and clip gates.
4. Add licence-aware pack output and a prototype-only flag for MusicGen.

**Acceptance:** eight tracks from one leitmotif pass the same gates through a commercial-safe
provider; MusicGen output is refused for a shipping pack by default.

**Status:** the provider choice is proposed in [Audio provider decision](https://joeyhammoth.github.io/stable-diff-game-asset-generator/16-audio-provider-decision/).
The `ace-step` client, the `tools/ace_step_server.py` reference shim, and the refusal of a
MusicGen shipping pack are implemented and tested; issue
[#27](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/27) stays open
until a live run records its gates.

---

## Phase M6 — Tiles, backgrounds, and engine handoff

**Work:**

1. Document Tiled and LDtk assembly without embedding either editor.
2. Add parallax layer guidance and seam checks.
3. Document Material Maker for PBR and lit 2D textures.
4. Keep the Godot adapter data-only; add another engine adapter only when a consumer exists.

**Acceptance:** a generated tileset can be assembled in Tiled or LDtk following the docs; the pack
carries enough hints for import; no engine binary enters CI.

**Status:** the walkthrough is [Tiled and LDtk handoff](https://joeyhammoth.github.io/stable-diff-game-asset-generator/15-tiled-and-ldtk-handoff/). Neither
editor is embedded or run in CI; the pack's advisory `engine` hints and the data-only Godot output
are the contract, and the adapter's determinism stays asserted by the existing tests.

---

## Phase M8 — Keep the register fresh

**Problem:** a licence register becomes dangerous when it is treated as permanent. Caps, output
rights, and training bans change between model releases, and a checked document can silently
become wrong.

**Work:**

1. Add an age check to `tools/model_register.py`.
2. Use a PR-sized window in CI and a longer scheduled window.
3. Open or update one review issue when the scheduled check fails; never edit a licence
   automatically.
4. Give the reviewer a primary-source checklist for caps, output rights, and training bans.

**Acceptance:** a stale register fails visibly, the scheduled job maintains a single issue, and
the generated docs link the policy. See [Register freshness](https://joeyhammoth.github.io/stable-diff-game-asset-generator/11-licensing-enforcement/#register-freshness).

**Status:** implemented with a 90-day PR window and a 120-day monthly workflow. The issue
create/reuse/assignment path lives in `tools/register_review.py` and has deterministic tests, so
the scheduled job does not rely on untested inline shell.

---

## Out of scope

- Hosting or downloading model weights.
- Judging aesthetics automatically.
- Training on art whose rights are not recorded.
- A general-purpose image editor.
- Claiming a model is "state of the art" without a benchmark.

---

## How to read the live backlog

The GitHub issues are the source of truth. The current tranche mirrors the phases above; in
this table, "Blocked by" is the planning dependency, not the live blocker:

| Ticket | Phase | Intent | Blocked by |
|---|---|---|---|
| [#23](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/23) | M1 | Enforce the model and licence register in `doctor` and `publish` | — |
| [#24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24) | M2 | Verify FLUX.2 klein 4B as the first commercially clean image profile | #23 |
| [#25](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/25) | M3 | Recover a true pixel grid before palette snapping | — |
| [#26](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/26) | M4 | Add an opt-in Wan 2.2 video-motion route | #25 |
| [#27](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/27) | M5 | Replace shipping MusicGen with a commercial-safe audio provider | #23 |
| [#28](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/28) | M6 | Document Tiled/LDtk assembly, parallax, and texture handoff | #24 |
| [#29](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/29) | M7 | Emit model-profile evidence from the live GPU smoke | #23 |
| [#30](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/30) | M8 | Add licence-register freshness checks and scheduled review | — |
| [#31](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/31) | M9 | Pin Actions by SHA and add OpenSSF Scorecard | — |
| [#32](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/32) | M10 | Evaluate RD Flow 64 as a non-commercial 64×64 anchor | #23, #25 |

Labels used by the programme:

| Label | Meaning |
|---|---|
| `area: pipeline` | Generation, postprocess, gates, packing |
| `area: models` | Model profiles, recipes, capability probes |
| `area: licensing` | Register, policy checks, pack licence output |
| `area: docs` | Developer docs, site, wiki |
| `area: ci` | Workflows, security, release |
| `area: governance` | Contribution, conduct, repository settings |
| `phase:modernization` | Part of this programme |
| `ready-for-agent` | Scoped, testable, no unresolved product decision |
| `needs:gpu` | Requires a real GPU/ComfyUI run to close |
| `needs:decision` | A human must choose a licence/product posture |

The [StableDiff board](https://github.com/users/JoeyHammoth/projects/15) holds the current status.

## Open tickets today

As of 2026-12-15, four tickets are open. All four need a real GPU run, so none can close in
GPU-free CI. The GPU-free halves of #26 and #27 are merged, and PR #80 closed the last stale bed
remedy text. Here is what stops each one and the smallest step that moves it.

| Ticket | Blocked by | Who must act | Smallest next step |
|---|---|---|---|
| [#24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24) M2: FLUX.2 klein 4B profile | No GPU runner; the local RTX 4060 Laptop has 8188 MiB against the ~13 GB the model needs; no registered pixel LoRA | Owner: provide the GPU and decide the adapter | Approve a pixel-LoRA candidate, then run `tools/live_smoke.py` for this profile on a GPU with ~13 GB |
| [#26](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/26) M4: Wan 2.2 motion route | No GPU runner; no reviewed Wan 2.2 checkpoint row; the full chain is a 24 GB-class workflow | Owner: choose the checkpoint and the card | Review one Wan 2.2 checkpoint from primary sources, generate one walk clip, and pass its frames to `tools/motion_sheet.py` |
| [#27](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/27) M5: commercial-safe audio provider | Provider decision is open on scope; no live ACE-Step run | Owner: answer the scope questions; GPU owner: run the check | Accept ACE-Step 1.5, answer the three open questions in [Audio provider decision](https://joeyhammoth.github.io/stable-diff-game-asset-generator/16-audio-provider-decision/#open-questions-for-the-owner), then run its shim check |
| [#32](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/32) M10: RD Flow 64 anchor | No GPU runner; prototype-pack publication is not decided | Owner: decide publication and provide the node pack; GPU owner: run the comparison | Decide whether a non-commercial prototype pack may be published, then compare RD Flow 64 with the FLUX profile on a GPU |

"GPU owner" is the owner of the machine that has a GPU.
