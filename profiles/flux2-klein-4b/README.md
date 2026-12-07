# FLUX.2 klein 4B live-smoke profile

This directory is a **checked-in live-smoke profile**, not evidence that FLUX.2 klein 4B beats
the SD 1.5 baseline. Until a GPU run's artifact is attached to
[issue #24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24), the profile
is a candidate under test.

[`profiles/flux2-klein-base-4b/`](../flux2-klein-base-4b/README.md) is the companion profile for
adapters trained on the non-distilled base checkpoint.

## What it exercises

- The same two-asset smoke as the baseline: a terrain tile and its derived normal map.
- `grid_recover` before `palette_snap`, so the run records the inferred fake-pixel scale in
  `run.json` instead of only producing a pack.
- The real ComfyUI path, including node/model capability probes, generation, gates, publish,
  manifest verification, and the Godot adapter.

The graph files are the baseline graphs. They are copied unchanged because FLUX.2 klein uses the
same ComfyUI node names for this pipeline; change them only with a live run that proves the node
contract.

## Filenames are placeholders

`sdga.toml` names:

- checkpoint `flux2-klein-4b.safetensors`
- LoRA `flux2_pixel_art.safetensors`

Those are the names the live smoke expects until `SDGA_CKPT` and `SDGA_LORA` replace them. The
actual installed filenames depend on the download and ComfyUI's `models/` layout. Never commit a
machine-specific path or a private model file.

## Licence posture

FLUX.2 klein 4B is Apache-2.0 on the model card reviewed for the register, so the base is a
commercial candidate. **The adapter is a separate licence.** This profile does not alias the LoRA
into the register because no specific adapter is selected yet. The
[primary-source candidate review](../../docs/14-flux2-pixel-lora-candidates.md) explains why the
closest structural fit (Limbicnation) is still an evaluation candidate: its model card says CC0
training data, while its linked dataset is Apache-2.0, synthetic, and partly NSFW. Before shipping:

1. Resolve the adapter's training-data and attribution position, choose a pixel LoRA whose licence
   permits your use, and record it in `model-register.yaml`.
2. Uncomment `[licensing]` in `sdga.toml`, add the adapter alias, and run `sdga doctor`.
3. Run `sdga publish`; a commercial policy refuses unregistered or prohibited components.

The configuration leaves the policy commented rather than shipping a policy that would fail its
own smoke on an unregistered adapter. That is deliberate: an opt-in check that claims to pass while
skipping the adapter would be worse than no check.

## VRAM

Do not describe this profile as an 8 GB path. The model card reviewed for the register describes
roughly 13 GB VRAM, and the real figure depends on precision, offload, and the ComfyUI build. Run
`sdga doctor` on the target machine and attach its JSON to the issue.

## Rehearsal baseline

`python tools/live_smoke.py --fake --profile flux2-klein-4b` runs the five steps on the fake
backend and compares its gate values with `rehearsal-baseline.json`. Those values describe fake
pixels, so the file is a drift check on the recipe, not a quality baseline; CI runs the same
comparison. If an intended recipe change moves a gate, re-record it with `--fake
--write-baseline` and review the diff.

## Run it

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=flux2-klein-4b.safetensors
export SDGA_LORA=your_pixel_lora.safetensors
python tools/live_smoke.py --profile flux2-klein-4b --workdir /tmp/sdga-flux2-smoke --force --json
```

Or dispatch the **live-comfyui** workflow with `profile: flux2-klein-4b`. The runner setup is in
[the GPU runner guide](../../docs/13-gpu-runner-and-flux2-profile.md).
