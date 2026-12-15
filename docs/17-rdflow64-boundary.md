# RD Flow 64 Boundary (M10)

> **Status: proposed, refusal verified.** Issue
> [#32](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/32) is open and
> needs both a decision and a GPU run. No live evaluation exists.
>
> The rule below is checked without a GPU: `tests/test_rdflow_boundary.py` reads the register
> row, refuses a commercial pack that names the checkpoint, and allows a prototype pack that is
> marked non-shippable. The profile directory is not checked in yet, because it needs a node
> graph for RD Flow 64 that no live run has verified.

## The problem

RD Flow 64 draws a 64×64 sprite with a real palette and alpha instead of downscaling a diffusion
render, which is the most interesting thing about it. Its weights are also non-commercial while its
output may be sold. That combination is exactly where a project drifts into shipping something it
may not, so the boundary has to be written down before a profile is added rather than after.

The facts below come from the
[register](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml),
which records the primary
sources; the model card's prose still says CC BY-NC 4.0 and the licence file replaced it.

| Field | Value |
|---|---|
| Licence | RD Flow 64 Model License 1.0 (25 November 2026) |
| Model use | prohibited |
| Output use | allowed |
| Training use | prohibited |
| Revenue cap | none |
| Obligations | licence copy, plus "RD Flow 64 by Retro Diffusion" and a link, on any redistribution of the model or a derivative |
| Code | MIT; the prompt reader is Apache-2.0 |

## Proposed boundary

1. **Its own profile, with the policy on.** `profiles/rd-flow-64/` enables `[licensing]` and
   aliases the checkpoint to the register row, so the refusal below is enforced rather than
   remembered.
2. **Shipping is refused by default.** `sdga publish` without `--prototype` fails while the
   profile names that checkpoint. `--prototype` marks the pack non-shippable, which is the only
   way a pack from this profile may exist.
3. **Its outputs never enter a training set.** The licence forbids using outputs to train or
   improve any model, and that limit survives termination, so no LoRA dataset may contain them.
4. **It stays out of `examples/` and out of the default CI path.** CI rehearses the profile on the
   fake backend and records a baseline; the live run is opt-in.
5. **Every pack from it carries the attribution.** The register's obligations are rendered into
   `LICENSES.md`, so a redistributed pack names Retro Diffusion without anyone retyping it.
6. **It is never described as supported**, and its packs never mix with a commercial profile's
   pack.

## What the decision changes

- A profile directory with its recipes, a `[licensing]` block, and a placeholder filename.
- A rehearsal baseline so its gates are compared in CI.
- A note in the [modernization roadmap](10-modernization-roadmap.md) M10 row and in the register's
  human page, which is generated rather than hand-edited.

## How the decision is accepted

- [ ] A recipe or a documented external node path loads RD Flow 64 with its prompt reader.
- [ ] The profile marks itself non-commercial, and `publish` refuses a shipping pack.
- [ ] `--prototype` produces a pack that `validate` reports as non-shippable.
- [ ] The fake rehearsal records a baseline, and its gates are compared in CI.
- [ ] The live comparison with the downscale path is recorded on issue #32.

## What would reverse it

- Retro Diffusion offering a commercial licence for the weights.
- The evaluation showing its anchors are no better than a downscaled diffusion render, in which
  case the profile is deleted and the comparison is kept as the finding.

## Open questions for the owner

1. Is a prototype pack worth publishing at all, or is the comparison enough?
2. Does a native 64×64 anchor replace `grid_recover` for sprites, or sit beside it as a second
   path with its own gates?
