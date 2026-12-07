# FLUX.2 klein base 4B spritesheet profile

This is the profile for **svntax's** 4x4 spritesheet adapter. Like the other two FLUX.2 profiles
it is a **candidate under test**: no artifact from a real GPU run exists, no adapter is registered,
and [issue #24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24) stays
open.

## Why a third profile

The [primary-source review](../../docs/14-flux2-pixel-lora-candidates.md) records two reasons the
base-4B terrain profile cannot evaluate this adapter:

1. **It renders a sheet, not a tile.** The adapter emits a fixed 4x4 grid, so the terrain recipe
   would grade a spritesheet as a seamless tile and the gate failures would say nothing about the
   adapter.
2. **It renders at the wrong size.** The card trains at 512x512 and downscales by four to a
   128x128 sheet, giving a 32 px cell. `render_size` scales a sheet up to fill the profile's
   `generation_size`, so a 1024 profile would render this sheet at 1024x1024, twice the trained
   size. Generation size is profile-wide, not per-asset, which is why this is a separate profile.

| | `flux2-klein-base-4b` | this profile |
|---|---|---|
| Adapter it targets | adirik (`PXART4`) | svntax (no token) |
| Render size | 1024x1024 | 512x512 (adapter training size) |
| Asset | terrain tile + normal map | one 4x4, 16-frame sheet |
| Status | candidate under test | candidate under test |

## The sheet

`assets/world.yaml` declares one `sprite_sheet` asset: `char/hero_sheet`, a 32 px cell, 16 frames,
4x4 layout, so the published file is 128x128. The row order and clip names come from the adapter
card, not from the example project:

| Row | Frames | Clips |
|---|---|---|
| 1 | 3 walking down + 1 arms raised | `walk_down`, `arms_raised` |
| 2 | 3 walking left + 1 jumping left | `walk_left`, `jump_left` |
| 3 | 3 walking right + 1 jumping right | `walk_right`, `jump_right` |
| 4 | 3 walking back view + 1 lying | `walk_up`, `lying` |

The prompt is the card's template with a knight as the subject. The grid sentence is part of the
adapter's contract; keep it intact when changing the subject.

`recipes/sprite_sheet.yaml` is text-to-sheet: checkpoint, LoRA, two CLIP encodes, one sampler, no
ControlNet. `frame_grid` performs the documented 4x downscale for the whole sheet, then each cell
is hardened, trimmed, feet-anchored, palette-snapped, and padded. The gates are `dimensions_exact`,
`frame_count`, `frames_aligned`, `grid_consistency`, `palette_conformance`, `max_unique_colors`,
`alpha_required`, and `binary_alpha`.

## Settings are not published by the adapter

Neither the step count nor the strength comes from svntax's card. 50 steps at guidance 4.0 is the
base model card's reference example (the same posture as the base-4B terrain profile), and 0.85 is
a starting LoRA weight. The card offers 2750- and 3000-step LoRA variants and prefers the 3000-step
one for humanoid characters; record which file you installed. A measured sweep belongs in the run
notes, not here.

## Licence posture

The base checkpoint is Apache-2.0 and the register's `flux-2-klein-4b` row covers the 4B family,
including the Base variant. **The adapter is a separate licence and is not registered.** svntax's
adapter is Apache-2.0, but its card credits a spritesheet template by George Bailey under
**CC BY 4.0**, which is an attribution obligation an Apache-2.0 adapter tag does not erase. So
`[licensing]` stays commented in `sdga.toml`; a policy that skipped the adapter would be worse than
none. Before enabling it, resolve the attribution position, record it in `model-register.yaml`,
uncomment `[licensing]`, alias the checkpoint, and run `sdga doctor`.

## VRAM

The base card states roughly 13 GB. The 512x512 render and the smaller sheet make this profile
cheaper than the 1024 profiles, but 50 non-distilled steps still dominate. Run `sdga doctor` on the
target machine and attach its JSON to issue #24 rather than quoting a vendor figure.

## Rehearsal baseline

`python tools/live_smoke.py --fake --profile flux2-klein-base-4b-sprites` runs the five steps on
the fake backend and compares its gate values with `rehearsal-baseline.json`. Those values
describe fake pixels, so the file is a drift check on the recipe, not a quality baseline; CI runs
the same comparison. If an intended recipe change moves a gate, re-record it with `--fake
--write-baseline` and review the diff.

## Run it

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=flux2-klein-base-4b.safetensors
export SDGA_LORA=your_spritesheet_lora.safetensors
python tools/live_smoke.py --profile flux2-klein-base-4b-sprites \
  --workdir /tmp/sdga-flux2-sprites-smoke --force --json
```

Or dispatch the **live-comfyui** workflow with `profile: flux2-klein-base-4b-sprites`; it uploads
`live-smoke-flux2-klein-base-4b-sprites` as an artifact even when the smoke fails. The runner
requirements and evidence checklist are in the
[GPU runner guide](../../docs/13-gpu-runner-and-flux2-profile.md).
