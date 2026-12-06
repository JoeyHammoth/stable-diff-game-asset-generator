# FLUX.2 klein 4B Pixel-LoRA Candidates

> **Decision: no adapter is approved or added to the register.** This page compares primary
> sources so the next live test starts from a known licence position. It is not legal advice and
> it is not a quality benchmark.

The [FLUX.2 klein 4B profile](13-gpu-runner-and-flux2-profile.md) needs a pixel-art adapter, not
just a commercially usable base checkpoint. A permissive adapter does not resolve the base model,
the training data, or the output terms. This review was made on **2026-12-06** from the model and
dataset cards below; re-read them before relying on it.

## Candidate matrix

| Candidate | Base model on card | Adapter licence | Training data stated on card | Fit for this project | Decision |
|---|---|---|---|---|---|
| [`Limbicnation/pixel-art-lora`](https://huggingface.co/Limbicnation/pixel-art-lora) | `FLUX.2-klein-4B` (distilled) | Apache-2.0 | `Limbicnation/pixel-art-character`, 500 images | Best structural fit: distilled 4B, 512×512 RGBA, sprite prompts, ComfyUI workflow included | **Evaluation candidate only; not registered** |
| [`adirik/pixel-art-lora-flux.2-klein-4B`](https://huggingface.co/adirik/pixel-art-lora-flux.2-klein-4B) | `FLUX.2-klein-base-4B` (model tree and usage; training table says 4B) | Apache-2.0 | `bghira/free-to-use-pixelart`, 463 images at 64×64 upsampled to 512 | Needs a separate base-4B profile; trigger `PXART4`; style is scene/object pixel art rather than sprite-sheet output | **Fallback candidate; not registered** |
| [`svntax-dev/pixel_spritesheet_4walk_small_lora_v1`](https://huggingface.co/svntax-dev/pixel_spritesheet_4walk_small_lora_v1) | `FLUX.2-klein-base-4B` | Apache-2.0 adapter | Spritesheets derived from a CC BY 4.0 template by George Bailey | Strong animation layout, but the card explicitly says the distilled model ruins pixel quality; current profile is distilled | **Base-model candidate; 512x512 profile added, not registered** |

The fal `flux-2-klein-4b-spritesheet-lora` and its mirror were not selected: they are
spritesheet-edit adapters, not a general pixel-art style adapter for this text-to-image profile.
That is a scope decision, not a licence finding.

## What the primary sources actually say

### Limbicnation

The model card says the adapter is Apache-2.0 and the base is Apache-2.0. It advertises
512×512 RGBA sprites and a 4-step distilled workflow, which matches the checked-in profile. It
also says **“CC0 training data — 100% public domain”**. Its own training table says 500
images while its provenance section claims 1,010, so the card also contradicts itself.

That claim is contradicted by the linked dataset card:

- the dataset is marked **Apache-2.0**, not CC0;
- it contains **500 synthetic images**, not the model card's “1,010 images”;
- it says the images were generated with `Tongyi-MAI/Z-Image-Turbo`,
  `Qwen/Qwen-Image-Edit-2511`, and `fal/Qwen-Multiple-Angles-LoRA`;
- it warns that the base models' training-data sources are not publicly disclosed;
- it marks roughly 10–15% of the images as NSFW/suggestive.

Apache-2.0 still permits commercial use, but it requires licence/NOTICE attribution, and this
project's register records provenance as well as the adapter licence. The contradiction means the
model card is not a reliable primary source for the training-data claim. **Do not add a register
row from the model card alone.** The dataset card is the stronger source, and it does not support
“CC0”.

### adirik

The adapter is Apache-2.0 and was trained on 463 images from
[`bghira/free-to-use-pixelart`](https://huggingface.co/datasets/bghira/free-to-use-pixelart).
That dataset is tagged **MIT** on Hugging Face, while its card describes a subset of PixilArt
images that were “covered by permissive terms that allow commercial use” at collection time. Those
are not the same statement: the MIT tag is a repository declaration, not a per-image chain of
title. The dataset is also third-party art, not synthetic output from an Apache-2.0 generator.

The adapter itself is therefore a plausible commercial candidate, but its model tree and usage
example target `FLUX.2-klein-base-4B` (the training table names the distilled 4B, an inconsistency
worth resolving), not the distilled model in the current profile. Selecting it means using
a second profile and accepting a different VRAM/latency posture. That profile exists as
[`profiles/flux2-klein-base-4b/`](
https://github.com/JoeyHammoth/stable-diff-game-asset-generator/tree/main/profiles/flux2-klein-base-4b),
but no live quality comparison exists for either profile.

### svntax

The adapter is Apache-2.0, but its card credits a spritesheet template by George Bailey under
**CC BY 4.0**. Attribution is an output/training obligation that an Apache-2.0 adapter licence does
not erase. The credit points at George Bailey's
[16×16 game assets](https://opengameart.org/content/16x16-game-assets) on OpenGameArt, whose page
states the obligation precisely: credit "George Bailey" and link back to the pack page. CC BY 4.0
adds the requirement to indicate changes. That is a small, stated notice rather than an unknown
one, but whether it binds a *user* of the adapter or only svntax's dataset is a licence decision;
inferring it from the card is not something this repository should do, so the adapter still has no
register row.

The card is also unusually direct about compatibility: it is technically compatible with the
distilled model, but “the distilled model ruins the quality of the pixels and the consistency. Use
the base model.”

The card publishes the two numbers a faithful test needs, and both differ from what the profiles
ship:

- **Layout.** Four rows of four cells (16 frames). Row 1 is three walking frames facing down plus
  one arms-raised frame, row 2 is three walking frames facing left plus one jump-left frame, row 3
  is three walking frames facing right plus one jump-right frame, and row 4 is three walking frames
  back view facing up plus one lying frame. The card's prompt template asks for exactly that grid.
- **Render size.** Generate at 512×512, "the size of the spritesheets used in training", then
  downscale by four to 128×128 — a 32 px cell, which matches this project's grid.
- **Weights.** The repository offers 2750- and 3000-step variants; the card prefers the 3000-step
  one for humanoid characters. It publishes no recommended LoRA strength.

The two terrain profiles ask for 1024×1024, which would make `render_size` emit this sheet at twice
its trained size. A third profile,
[`profiles/flux2-klein-base-4b-sprites/`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/tree/main/profiles/flux2-klein-base-4b-sprites),
therefore renders at 512×512 with a text-to-sheet recipe and the frame gates (`frame_count`,
`frames_aligned`, `grid_consistency`). No run exists for it yet, so the adapter is still not a
drop-in for either terrain profile, and it does not have a clean output-licence statement.

## Register decision

No row is added and no alias is configured. The register's evidence field is not a place to hide a
contradiction; recording `Limbicnation` as `primary` would overstate what its own linked dataset
says, while `unverified` would understate the adapter licence. The honest state is **candidate
under review**, which belongs in this document, not in the shipping inventory.

The same rule applies to the other two: an Apache-2.0 adapter metadata tag is necessary, not
sufficient. Base-model identity, training-data obligations, and output rights must all be recorded
before `[licensing]` is enabled.

## What would change the decision

1. Limbicnation corrects the model card or supplies a provenance manifest that reconciles the
   dataset's Apache-2.0/500-image/NSFW disclosure with the “CC0” claim.
2. A human licence review accepts the synthetic-data risk and records the exact attribution and
   NOTICE obligations.
3. A live GPU run on a ≥13 GB runner produces the profile artifact and attaches it to
   [#24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24).
4. The run passes the existing gates; only then is the adapter compared with the SD 1.5 baseline.
5. If the distilled model is rejected, evaluate the base-4B candidates in
   `profiles/flux2-klein-base-4b/` rather than silently changing the distilled profile. Its
   smoke covers a terrain tile and normal map, which fits adirik. svntax has a separate 512×512
   spritesheet profile with frame gates; it still needs a live run and an attribution decision
   before it can be compared.

Until then, the profile keeps its placeholder LoRA filename and its commented-out licensing
policy.

## Sources

- Limbicnation model card: <https://huggingface.co/Limbicnation/pixel-art-lora>
- Limbicnation dataset card: <https://huggingface.co/datasets/Limbicnation/pixel-art-character>
- adirik model card: <https://huggingface.co/adirik/pixel-art-lora-flux.2-klein-4B>
- bghira dataset card: <https://huggingface.co/datasets/bghira/free-to-use-pixelart>
- svntax model card: <https://huggingface.co/svntax-dev/pixel_spritesheet_4walk_small_lora_v1>
- Live profile and evidence requirements: [GPU runner and FLUX.2 profile](13-gpu-runner-and-flux2-profile.md)
