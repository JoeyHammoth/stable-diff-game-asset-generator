# The 2026 2D Asset Pipeline Landscape

> **Status:** research synthesis and engineering decision record, 6 December 2026.
> The full research input is retained verbatim at
> [`research/open-source-2d-game-asset-pipeline-dec-2026.md`](research/open-source-2d-game-asset-pipeline-dec-2026.md).
> This page fills its evidence gaps, corrects claims that changed under primary-source review, and
> states what this repository actually supports.

---

## 1. The short version

The supplied workflow — character design → pose transfer → pixelation → palette lock → hand
polish — is a sound **pose-driven baseline**, not a universal state of the art. The important
changes since the SD 1.5/SDXL era are:

1. **Base models.** The current open-weight frontier is built around FLUX.2 klein, FLUX 3 Image
   Klein, Krea 2, Z-Image Turbo, and Qwen-Image-Edit. Licensing differs sharply by checkpoint.
2. **True pixel recovery.** Dedicated tools can infer a noisy AI image's grid and palette. Naive
   nearest-neighbour downscaling is no longer the best post-processing default.
3. **Motion from video.** Wan 2.2 image-to-video is the strongest open route for walk/idle/run
   cycles. Pose transfer remains better for designed attack and special-move poses. A hybrid is
   usually stronger than either alone.
4. **Audio replaced.** Stable Audio 3 and ACE-Step 1.5 are the sensible open options for shipping.
   MusicGen's released weights are non-commercial and are prototype-only.
5. **Licensing is a pipeline input.** Revenue caps, output restrictions, and training bans can
   invalidate an otherwise excellent technical choice.

No benchmark in the research compares whole sprite pipelines. Treat every "best" statement as a
selection heuristic, not a measured ranking.

---

## 2. What the primary sources changed

The research input is useful, but it is a secondary synthesis. These points were checked against
the owner's repository, model card, or licence.

| Claim in the input | Finding | Consequence for this project |
|---|---|---|
| FLUX 3 Image Klein is real | **Confirmed.** Black Forest Labs released a 5.6B open-weight model on 15 October 2026, with distilled and Base variants. | Add it as a conditional profile, not a default. Train on Klein Base; run the distilled checkpoint. |
| FLUX 3 Klein's revenue cap is US\$5M | The FLUX Kommunity License is confirmed; the exact cap is **reported by the research input**, not established by the primary snippet reviewed here. | The register marks the row `evidence: secondary` because the exact cap is not in the reviewed snippet. Re-read the licence before shipping. |
| RD Flow 64 code is MIT, weights non-commercial | **Confirmed, with a naming trap.** The weights use the **RD Flow 64 Model License 1.0** (25 November 2026), not CC BY-NC 4.0: the Hugging Face card body and a third-party roundup still say CC BY-NC 4.0, while `LICENSE.md` and the card's own metadata (`license_name: rd-flow-64-model-license`) say otherwise. Outputs are commercially usable; the model and any derivative are not; outputs may not train another model. The inference code is MIT and the prompt reader is Apache-2.0. | Keep it as a non-commercial anchor-sprite option. Never use its outputs as training data. |
| Krea 2 has a US\$1M commercial cap and content-filtering duty | **Confirmed.** The Community License permits commercial use below US\$1M trailing annual revenue and requires filtering or equivalent review. | Conditional profile only. Record the deployer obligation in the pack's licence notes. |
| Stable Audio 3 Small SFX is 459M parameters | **Corrected:** the owner's repository lists 433M parameters for Small-Music and Small-SFX, 1.4B for Medium, and 2.7B API-only for Large. | Use the owner's figures in the register. Small models run on CPU; Medium needs CUDA. |
| ACE-Step 1.5 is MIT | **Confirmed** by the repository licence and model card. | Preferred open music profile when the soundtrack ships commercially. |
| MusicGen is acceptable for production | **Not acceptable for shipping.** Code is MIT, but the released weights are CC-BY-NC-4.0. | Keep the local MusicGen bed path for prototyping, clearly marked. Gate shipped packs on a commercial-safe provider. |
| FLUX.2 klein 4B is an 8 GB model | The model card describes roughly 13 GB VRAM; the exact figure depends on precision, offload, and runtime. | Do not promise an 8 GB path. Measure `doctor` output on the target machine and record it. |
| Qwen-Image-Edit-2511 is Apache-2.0 | Reported by the input and consistent with the 2511 family; verify the exact model card. | Mark as secondary evidence until the checkpoint card is archived. |
| `proper-pixel-art` handles frame sequences with one grid/palette | **Confirmed** by the project and its ComfyUI video node. | It remains a valid external comparison; `sdga` now has its own native grid-recovery op. |
| A single pipeline is "state of the art" | **Not established.** No whole-pipeline benchmark exists. | The project claims verified behaviour, not aesthetic superiority. |

The research input's own correction of its earlier FLUX 3 error is good practice. The remaining
issue is that several claims are sourced to vendor blogs or roundups. The register therefore has
an **evidence** column and distinguishes owner sources from secondary reports.

---

## 3. Choosing a profile by shipping posture

Do not choose a model by benchmark screenshot alone. Choose by the constraints that can stop a
release.

### Commercially clean default

**FLUX.2 klein 4B** is the safest open-weight base in the current landscape: Apache-2.0 on the
base and distilled model. Pair it with a LoRA whose own licence permits your use. The 4B Base is
the training target; the distilled 4B is for iteration. Verify VRAM on the actual runtime.

### Revenue-capped but technically strong

**FLUX 3 Image Klein** (FLUX Kommunity, reported US\$5M cap) and **Krea 2** (US\$1M cap, filtering
duty) are attractive for studios below their thresholds. They are not interchangeable with
Apache-2.0: the licence is a product constraint, not a footnote.

### Non-commercial anchor

**RD Flow 64** is uniquely suited to a 64×64 anchor sprite: it draws on the grid, chooses from a
palette, and has real alpha. Its licence splits model use from output use in a way that matters
for a generator, so read `LICENSE.md` rather than the card's prose:

- **The model and derivatives are non-commercial.** Fine-tunes, merges, LoRAs, quantised copies,
  and distillations inherit the restriction.
- **A product that ships the model, or calls it at runtime, is a commercial use.** A game that
  generates images with it while running needs a separate licence.
- **Outputs are yours, commercial use included.** Generating PNGs in advance and shipping them as
  assets is expressly allowed, which is exactly the `sdga` shape: the model never reaches the game.
- **Outputs may not train another model**, a restriction that survives termination.
- **Attribution** ("RD Flow 64 by Retro Diffusion", linking <https://retrodiffusion.ai>) is required
  when redistributing the model or a derivative, not when shipping the images.

Use it for prototypes, hobby projects, or as an inspiration reference before moving to a licensed
pipeline. Do not register it as a shipping component: the register row is `model_use: prohibited`
with `output_use: allowed`, which is why a commercial policy refuses it and only `--prototype`
publishes it.

**Calling it.** RD Flow 64 is a ComfyUI custom node pack, not a checkpoint the pipeline loads.
Clone <https://github.com/Retro-Diffusion/rd-flow-64> into `ComfyUI/custom_nodes`, install its
requirements, and build a graph from two nodes:

| Node | Inputs |
|---|---|
| `RDFlow64Loader` | `text_device`, `model_device`, `precision` (`auto`/`cpu`/`cuda`/`mps`), optional `weights_path`; downloads the 542 MB drawing model and the 6.2 GB prompt reader on first use |
| `RDFlow64Generate` | `rd_flow_64` (the loader output), `caption`, `seed`, `batch_size`, `background` (`transparent`/`opaque`), `steps`, `guidance`, `scale`, optional `palette`; the fourth output `rgba` is what `SaveImage` writes as a transparent PNG |

Set `scale` to 1 for the real 64×64 pixels, and pass a 120–200 word caption: the model was trained
on long plain descriptions, and the pack ships a Caption Writer node that asks an external
OpenAI-compatible LLM for one.

The schema now supports a primary model a custom node loads. `[style.external_model]` records the
loader `node`, the weights `file`, and an optional ComfyUI `folder`; `doctor` checks the node (and
the file only when a folder exposes it), `[licensing]` resolves the file under the `model` role,
and a recipe refers to `${style.external_model.file}`. That removes the old checkpoint-only
blocker.

There is still no `profiles/rd-flow-64/`. The loader downloads both models itself on first use, so
there is no installed filename a user chooses to put in `file`, and the profile would be another
unrun candidate: the GPU comparison in issue #32 has not happened. Ship the profile when both are
true, and keep the row's non-commercial limit in force until then.

### Motion

- **Wan 2.2** for cycles where temporal consistency matters more than exact pose control.
- **Qwen-Image-Edit-2511 + pose references** for designed key poses.
- **Hybrid** for production: anchor → video for cycles, pose transfer for specials, then one shared
  grid and palette across every frame.

### Audio

- **ACE-Step 1.5** (MIT) for full songs and covers.
- **Stable Audio 3 Small/Medium** below US\$1M revenue, or an enterprise licence above it.
- **Jfxr/rFXGen** for deterministic retro SFX where a model adds nothing.
- **Kokoro 82M** for lightweight TTS, subject to voice-consent terms.

---

## 4. What this repository supports today

| Capability | Current state | Honest description |
|---|---|---|
| Declarative image/audio assets | Implemented | Eight asset kinds, strict schemas, dependency ordering |
| ComfyUI client seam | Implemented | HTTP/WebSocket, capability probe, retries, resume |
| Deterministic palette and grid postprocess | Implemented | Box/nearest downscale, OKLab palette snap, alpha hardening, feet anchoring, tile and normal ops |
| True grid recovery | Implemented | Native `grid_recover` infers a non-integer scale and origin, takes one dominant colour per cell, and records the facts in the run |
| Pose transfer | Implemented as recipes | SD 1.5 ControlNet and img2img variants; live-verified on the baseline stack |
| Video-model motion | **Not implemented** | Wan 2.2 is a tracked modernization item |
| MusicGen bed | Implemented but **non-commercial** | Prototype only; do not ship its output |
| Stable Audio 3 / ACE-Step provider | **Not implemented** | Candidate providers are in the register and backlog |
| Model/licence register | Implemented and opt-in enforced | Checked in CI; `[licensing]` makes `doctor` and `publish` refuse unknown, prohibited, or over-cap components, and register obligations reach the pack |
| Tileset/background assembly | Partially implemented | Tile generation and seams exist; Tiled/LDtk assembly is external |
| Engine adapter | Implemented for Godot | Data only; no engine binary in CI |

The project's differentiator is not the model list. It is the **deterministic, gated half after
the sampler** and the provenance around it. A new base model can be adopted without weakening that
contract if it enters through a recipe and a live evaluation.

---

## 5. The missing stages, in priority order

### P0 — Make the model choice enforceable

The register is now a runtime policy, not only a CI inventory. A project that opts into
`[licensing]` gets a `doctor` refusal for an unknown, prohibited, or over-cap checkpoint or
adapter. `publish` refuses before writing a pack and records the resolved facts in `LICENSES.md`
and `pack.json`. Projects without the table report the check as skipped, so the gap stays visible.

**Acceptance met:** `sdga doctor` resolves the configured checkpoint/adapter against the register,
and `publish` records the facts. See [Licensing Enforcement](11-licensing-enforcement.md).

### P0 — Evaluate one modern profile end to end

Pick FLUX.2 klein 4B + a compatible pixel LoRA. Add a recipe, capability requirements, and a
representative asset set. Run `tools/live_smoke.py` against a real server. Compare dimensions,
palette conformance, alpha, seam, and sprite anchoring against the SD 1.5 baseline. Do not claim
support until the live run passes.

### P1 — True grid recovery

A native `grid_recover` op now fits the fake-pixel period from edge positions, recovers the
origin, and takes the dominant colour per cell before palette snapping. It runs on the whole
sheet, so a sequence shares one grid and palette. `proper-pixel-art`, `unfake`, and PixelOE remain
valid external comparisons; none is a required dependency.

**Acceptance met:** a fixture with a non-integer fake pixel scale recovers the original cell
bytes; a frame sequence shares one palette; the run records the inferred values; `grid_consistency`
rejects a drifting grid. See [True Grid Recovery](12-grid-recovery.md).

### P1 — Video motion route

Add a documented, opt-in path: anchor sprite → Wan 2.2 image-to-video → loop selection → shared
grid/palette → aligned sheet. Keep the pose-transfer recipes; use each route for what it is better
at. This is a separate recipe family, not a switch inside the existing binder.

### P1 — Commercial audio provider

Add a Stable Audio 3 or ACE-Step client behind the existing audio seam. Keep the offline synth for
CI. Make `bed = musicgen` fail a shipping policy check unless explicitly overridden as prototype.

### P2 — Tilesets, backgrounds, and engine assembly

Generate and validate individual tiles now; integrate Tiled/LDtk through data and docs rather than
embedding an editor. For parallax, generate layers separately with one palette and verify seams.
Material Maker is the recommended PBR path for 3D-adjacent or lit 2D work.

### P2 — Audio SOTA evaluation

Benchmark ACE-Step 1.5 and Stable Audio 3 against the authored-leitmotif mix. The invariant is the
melody: the AI must provide texture and harmony, not a second tune. Keep loop-seam and beat gates.

---

## 6. Licensing rules that must not be softened

1. **Base model and LoRA are separate.** The stricter licence wins.
2. **Output rights can differ from model rights.** RD Flow 64 is the clearest example.
3. **Revenue caps are trailing, company-wide, and include affiliates.** Read the exact definition.
4. **Filtering duties are deployer duties.** Krea 2 is explicit; a local pipeline does not remove
   the obligation.
5. **Non-commercial weights cannot be laundered through a permissive adapter.** The base still
   governs.
6. **Training data is a separate right.** Open-source game *code* does not license game *art* for
   ML training.
7. **AI disclosure is a platform rule, not a licence term.** Steam, itch.io, and publishers may
   require disclosure regardless of the model licence.
8. **Generated assets are not automatically free of third-party rights.** Record prompt, model,
   checkpoint, adapter, seed, and training-data provenance in the pack.

The machine-readable source of truth is [`model-register.yaml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml);
the generated page is [Model and Tool Register](09-model-register.md).

---

## 7. Verification protocol for a new model profile

A profile is not supported because it produced a nice image. It is supported when it survives the
same contract as the baseline.

1. **Probe.** `sdga doctor` sees every node and model file, and records ComfyUI, torch, and VRAM.
2. **Bind.** Every `${slot}` resolves; the output node is declared; the graph is acyclic.
3. **Generate one representative asset per kind.** Use `--no-cache`.
4. **Gate.** Dimensions, palette, alpha, frames, feet alignment, seams, normals, and audio checks
   must pass at the documented thresholds. Record failures with measurements.
5. **Compare.** Diff gate values against the baseline. A still-passing asset whose seam ratio or
   palette count moved materially is style drift, even if it passes.
6. **Reproduce.** Re-run with the same seed/profile and confirm the cache/republish contract.
7. **Record.** Add the model and adapter to the register, the recipe to the repo, and the evidence
   to the run record.
8. **Review.** A human approves the art. Gates do not judge taste.

Performance figures in the research input are **reported, not measured here**. Record the target
machine's actual timings and VRAM; do not turn a vendor claim into a project promise.

---

## 8. Hardware reality

| VRAM | Realistic work |
|---|---|
| 8 GB | RD Flow 64; small/quantised image profiles; CPU audio; not comfortable for the full Wan + Krea chain |
| 12–16 GB | Modern image profiles with offload; Qwen-Edit quantised; smaller video models |
| 24 GB | The reference community chains; LoRA training with offload; larger video batches |
| 32 GB+ | Large video models, higher resolution, and faster batches |

The repository's local RTX 4060 has 8 GB. That is enough for the existing SD 1.5 smoke and RD Flow
64 experimentation, not enough to promise the full modern chain. CI stays GPU-free; live claims
require the live runner.

---

## 9. Decision

- Keep the **deterministic post-sampler contract** as the core asset.
- Make **FLUX.2 klein 4B** the first modern profile to verify, because it is Apache-2.0 and the
  recipe seam can absorb it.
- Keep **RD Flow 64** as a non-commercial anchor option.
- Use the native **true grid recovery** before adding more image models; it improves every source.
- Add **Wan 2.2** as an opt-in motion route, not a replacement for pose transfer.
- Replace shipping MusicGen with **ACE-Step 1.5** or **Stable Audio 3**.
- Treat every new capability as a recipe + test + live evidence, never as a documentation claim.
