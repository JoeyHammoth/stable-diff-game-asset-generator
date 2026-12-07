# FLUX.2 klein base 4B live-smoke profile

This is the second FLUX.2 profile: the **non-distilled** 4B Base model, for pixel adapters that
were trained on it. Like the distilled profile, it is a **candidate under test**. No artifact from
a real GPU run exists yet, and
[issue #24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24) stays open.

## Why a second profile

The distilled profile assumes a 4-step, guidance-distilled checkpoint, because its adapter
(`Limbicnation`) was trained on that model. Both other candidates in the
[primary-source review](../../docs/14-flux2-pixel-lora-candidates.md) were trained on
`black-forest-labs/FLUX.2-klein-base-4B`, and svntax's card says the distilled model "ruins the
quality of the pixels and the consistency". Selecting either adapter therefore means selecting a
different checkpoint, a different step/guidance posture, and a different VRAM/latency trade-off —
not a filename swap in one profile.

| | `flux2-klein-4b` | `flux2-klein-base-4b` |
|---|---|---|
| Checkpoint | `FLUX.2-klein-4B` (distilled) | `FLUX.2-klein-base-4B` |
| Sampler settings | 25 steps, cfg 7.0 | 50 steps, cfg 4.0 (base card's example) |
| Adapter trained for it | Limbicnation | adirik, svntax |
| Status | candidate under test | candidate under test |

## Which adapter this smoke can test

The checked-in smoke is a terrain tile plus its derived normal map. That exercises **adirik's**
style adapter, whose trigger is `PXART4` and whose samples are scenes and objects.

It does **not** exercise **svntax's** spritesheet adapter. That adapter emits a fixed 4×4 layout of
four rows: three walking frames plus one special frame per row — arms raised facing down, jump
left, jump right, and lying on the floor, with the last row facing up.

Two things are missing before it can be evaluated. The first is a sprite-sheet recipe with frame
gates; running the terrain recipe here would grade a sheet against a seamless tile. The second is
the render size: the card trains at **512×512** and downscales by four to a 32 px cell, while this
profile asks for 1024×1024, so `render_size` would render the sheet at twice its trained size.
Generation size is a profile setting, not a per-asset one, which makes svntax a third profile
rather than a second asset here. It is listed only because it shares the base checkpoint.

## Filenames and token are placeholders

`sdga.toml` names checkpoint `flux2-klein-base-4b.safetensors` and LoRA
`flux2_pixel_art.safetensors`. `SDGA_CKPT` and `SDGA_LORA` replace them at run time; never commit
a machine-specific path or a private model file.

`trigger_token = "PXART4"` matches adirik's card. It is a real contract for that adapter, not a
generic token: change it when you install a different adapter, and drop it for svntax, whose card
uses a descriptive prompt with no token.

LoRA strength 0.85 is a starting value. Neither adapter card publishes a recommended weight, so a
measured sweep belongs in the run notes rather than in this file.

## Licence posture

The base checkpoint is Apache-2.0 on the
[model card](https://huggingface.co/black-forest-labs/FLUX.2-klein-base-4B), and the register's
`flux-2-klein-4b` row covers the 4B family including the Base variant. **The adapter is a separate
licence, and neither candidate is registered.** adirik's Apache-2.0 adapter was trained on 463
images from `bghira/free-to-use-pixelart`, which is MIT-tagged but describes a subset of PixilArt
art rather than a per-image chain of title. svntax's adapter carries a CC BY 4.0 attribution
obligation to a template by George Bailey.

So `[licensing]` stays commented. Before enabling it:

1. Resolve the installed adapter's training-data and attribution position and record it in
   `model-register.yaml`.
2. Uncomment `[licensing]`, alias both filenames, and run `sdga doctor`.
3. Run `sdga publish`; a commercial policy refuses unregistered components.

A policy that skipped the adapter would be worse than no policy, which is why this profile ships
the block commented instead of shipping one that appears to pass.

## VRAM

The base card states ~13 GB VRAM. The distilled and base checkpoints have the same parameter count,
but 50 steps at 1024×1024 is materially slower than the distilled profile's 4-step path. Do not
describe either profile as an 8 GB path; run `sdga doctor` on the target machine and attach its
JSON to the issue.

## Rehearsal baseline

`python tools/live_smoke.py --fake --profile flux2-klein-base-4b` runs the five steps on the fake
backend and compares its gate values with `rehearsal-baseline.json`. Those values describe fake
pixels, so the file is a drift check on the recipe, not a quality baseline; CI runs the same
comparison. If an intended recipe change moves a gate, re-record it with `--fake
--write-baseline` and review the diff.

## Run it

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=flux2-klein-base-4b.safetensors
export SDGA_LORA=your_base_pixel_lora.safetensors
python tools/live_smoke.py --profile flux2-klein-base-4b --workdir /tmp/sdga-flux2-base-smoke --force --json
```

Or dispatch the **live-comfyui** workflow with `profile: flux2-klein-base-4b`; it uploads
`live-smoke-flux2-klein-base-4b` as an artifact even when the smoke fails. The runner requirements
and the evidence checklist are in the
[GPU runner guide](../../docs/13-gpu-runner-and-flux2-profile.md).
