# GPU Runner and the FLUX.2 klein 4B Profile

> This page is a checked-in setup guide and a candidate profile. It is **not** a report of a
> completed live run. Issue
> [#24](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/24) stays open until
> a run on real hardware produces the evidence described below.

The normal CI workflow is GPU-free and fake-backend based. The `live-comfyui` workflow is the
other half: it talks to a real ComfyUI server, real weights, and real node names. It cannot
provision a GPU itself, so it runs on a self-hosted runner.

## What the runner must provide

- A machine with a working NVIDIA (or supported) GPU and enough VRAM for the selected profile.
- ComfyUI already installed and listening on an HTTP port, with the selected checkpoint and LoRA
  in its `models/` tree.
- Python 3.12, `git`, and network access to this repository.
- A GitHub Actions self-hosted runner registered to this repository with the `gpu` label. The
  workflow selector is `runs-on: [self-hosted, gpu]`.

Do not put model weights in the repository. The runner owns its model storage; the workflow only
passes filenames.

## Register the runner

Use a dedicated or disposable machine. A self-hosted runner executes repository code, so do not
attach it to public pull requests or reuse it for unrelated trusted workloads.

1. In the repository, open **Settings → Actions → Runners → New self-hosted runner**.
2. Install the runner for the operating system and register it with the label `gpu`.
3. Run it as a service so a reboot does not silently remove the only live-test capacity.
4. Keep the ComfyUI service independent of the runner service, so a crashed generation does not
   take the runner offline.

For a short-lived cloud GPU, register the runner immediately before the smoke, run the workflow,
download the artifact, and remove the runner. That keeps the repository's credentials and model
files off a long-lived public machine.

## Configure ComfyUI

Install ComfyUI and start it with the API reachable from the runner. A loopback URL is fine when
ComfyUI and the runner share a machine:

```bash
python main.py --listen 127.0.0.1 --port 8188
curl -fsS http://127.0.0.1:8188/system_stats
```

The smoke uses the same HTTP/WebSocket client as a normal project. It does not import ComfyUI.

## Repository secrets

Create these as **Actions secrets** on the repository:

| Secret | Meaning |
|---|---|
| `SDGA_COMFY_URL` | Base URL, for example `http://127.0.0.1:8188` |
| `SDGA_CKPT` | Checkpoint filename installed on that server |
| `SDGA_LORA` | Style-LoRA filename installed on that server |

The values are filenames, not paths on the runner's filesystem and not download URLs. Do not put
the same values in a checked-in profile: the profile's names are placeholders.

Before spending GPU time, prove the runner is ready. This asks the server the two questions the
smoke needs answered, and names the missing file if one is absent:

```bash
python tools/runner_check.py            # reads SDGA_COMFY_URL, SDGA_CKPT, SDGA_LORA
python tools/runner_check.py --json --write /tmp/environment.json
```

Exit codes: `0` ready, `2` a value is missing, `3` the server is unreachable or does not have the
configured checkpoint or LoRA. The `live-comfyui` workflow runs the same check before it generates,
so a stopped ComfyUI fails in seconds instead of at the job timeout.

Then rehearse the same profile on the fake backend:

```bash
python tools/live_smoke.py --fake --profile flux2-klein-base-4b-sprites \
  --workdir /tmp/sdga-rehearsal
```

This runs doctor, run, publish, validate, and adapt with no server or weights and writes the same
`profile-report.json` with `"fake": true`. Gate values are compared with the profile's
`rehearsal-baseline.json` and drift fails the run. It cannot judge pixels, so it does not stand in
for the live run.

`python tools/live_smoke.py --fake --all --workdir /tmp` rehearses every shipped profile this way,
one `/tmp/sdga-rehearsal-<profile>` each; that is the command CI runs.

## Run the baseline smoke

Dispatch **live-comfyui** with `profile: baseline`, or run it by hand:

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=sd_v1-5.safetensors
export SDGA_LORA=my_style.safetensors
python tools/live_smoke.py --profile baseline --workdir /tmp/sdga-smoke --force --json
```

The scheduled run uses the baseline unless a dispatch overrides it.

## Run the FLUX.2 klein 4B profile

The profile lives in
[`profiles/flux2-klein-4b/`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/tree/main/profiles/flux2-klein-4b).
It supplies:

- a ComfyUI project with placeholder checkpoint/LoRA names;
- the baseline terrain and normal-map graphs, with `grid_recover` replacing `downscale_box` in the
  terrain recipe;
- a commented licence policy, because no specific adapter has been selected and recorded yet;
- a [candidate review](14-flux2-pixel-lora-candidates.md) recording why no adapter is registered;
- a README that states the profile's candidate status.

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=flux2-klein-4b.safetensors
export SDGA_LORA=your_pixel_lora.safetensors
python tools/live_smoke.py --profile flux2-klein-4b --workdir /tmp/sdga-flux2-smoke --force --json
```

Or dispatch **live-comfyui** with `profile: flux2-klein-4b`. The workflow uploads
`live-smoke-flux2-klein-4b` as an artifact even when the smoke fails.

Do not describe the profile as an 8 GB path. The model card reviewed for the register describes
roughly 13 GB VRAM; the measured figure depends on precision, offload, and the ComfyUI build.
Record `doctor`'s output instead of repeating a vendor number.

## Run the FLUX.2 klein base 4B profile

`profiles/flux2-klein-base-4b/` is the non-distilled companion, for adapters trained on
`FLUX.2-klein-base-4B` rather than on the distilled checkpoint. It runs the same two-asset
smoke, but with the base card's reference settings (50 steps, guidance 4.0) instead of the
distilled path, and its placeholder trigger token is adirik's `PXART4`. The
[candidate review](14-flux2-pixel-lora-candidates.md) explains which adapter fits which
profile. svntax's spritesheet adapter has its own profile, described next, so neither terrain
smoke evaluates it.

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=flux2-klein-base-4b.safetensors
export SDGA_LORA=your_base_pixel_lora.safetensors
python tools/live_smoke.py --profile flux2-klein-base-4b --workdir /tmp/sdga-flux2-base-smoke --force --json
```

Or dispatch **live-comfyui** with `profile: flux2-klein-base-4b`; the artifact is
`live-smoke-flux2-klein-base-4b`. It needs the same ~13 GB as the distilled profile and is
materially slower, because the base model is not step-distilled.

## Run the svntax spritesheet profile

`profiles/flux2-klein-base-4b-sprites/` renders one asset: a 32 px cell, 4x4, 16-frame sheet at
**512x512**, the adapter's training resolution, so `render_size` applies the card's documented 4x
downscale instead of the 8x a 1024 profile would. It is a third profile rather than a second asset
in the base profile because generation size is a profile-wide setting, and because a sheet graded
by the terrain recipe would fail gates meant for a seamless tile.

```bash
export SDGA_COMFY_URL=http://127.0.0.1:8188
export SDGA_CKPT=flux2-klein-base-4b.safetensors
export SDGA_LORA=your_spritesheet_lora.safetensors
python tools/live_smoke.py --profile flux2-klein-base-4b-sprites \
  --workdir /tmp/sdga-flux2-sprites-smoke --force --json
```

Or dispatch **live-comfyui** with `profile: flux2-klein-base-4b-sprites`; the artifact is
`live-smoke-flux2-klein-base-4b-sprites`.

## What the evidence must contain

A run is evidence only when the artifact contains:

- `profile-report.json` with the selected profile (one of the three `flux2-klein-*` profiles), the ordered
  steps, and an `environment` block: ComfyUI, PyTorch and Python versions, the device name and its
  VRAM as the server reports them, and the probe time this run measured. A live report without
  that block is refused, and a fake report that carries one is refused too, so the artifact says
  which machine produced it;
- a `baseline` block: every gate the run measured next to the value in the profile's
  `rehearsal-baseline.json`, each row flagged `match` or not, with `matched` and `changed` counts.
  A live run does not fail on a difference, because real pixels move a measurement; the block is
  how a reviewer sees which gates moved. A fake rehearsal still fails on drift;
- `project/sdga.toml` showing the actual checkpoint and adapter filenames used;
- `project/runs/.../run.json`, including the `postprocess_meta.grid_recover` entry on the terrain
  profiles and the frame count and layout on the spritesheet profile;
- the published pack, `LICENSES.md`, and `pack.json`;
- the generated Godot adapter output.

Attach the artifact link and a short comparison to issue #24. At minimum compare dimensions,
palette conformance, alpha, seam, and anchoring against the baseline. Do not claim aesthetic or
quality superiority from one smoke; this profile tests compatibility, not a benchmark.

## Enabling licence enforcement for the profile

The profile leaves `[licensing]` commented so its smoke does not fail on an unregistered adapter.
Before calling the profile commercial:

1. Resolve the adapter's base model, training-data obligations, and attribution position; choose a
   pixel LoRA whose licence permits the intended use and add it to
   [`model-register.yaml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml).
2. Uncomment `[licensing]` in the profile, set the register path and aliases, and run
   `sdga doctor`.
3. Run `sdga publish` without `--prototype`; the policy refuses a prohibited or over-cap component.

See [Licensing Enforcement](11-licensing-enforcement.md) for the policy fields and output.
