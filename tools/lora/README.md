# Style-LoRA track

This is the opt-in half of the project that needs a GPU and a licensed dataset. It does not
run in the normal CI job and it does not import torch into `sdga`.

The split is deliberate:

| Piece | Runs where | What it proves |
|---|---|---|
| `lora.py validate` / `hash` / `prepare` | any laptop | the dataset is licensed, hashed, captioned, and large enough |
| `lora.py train` | GPU runner with `sd-scripts` | the LoRA is produced at the configured rank and checkpoints |
| `tests/test_live_comfyui.py` | GPU runner with ComfyUI | each checkpoint generates the unseen eval assets through the real recipes |

## What you need

- **A NVIDIA GPU runner** with enough VRAM for SD1.5 training. A 12–16 GB card is a
  reasonable floor for 512 px, batch 1, rank 8. Label the GitHub self-hosted runner
  `self-hosted`, `gpu`, and `lora`.
- **A licensed dataset.** Every image must be owned or explicitly licensed for ML training
  and derivative distribution. Do not scrape game art. The `rights_confirmed` flag is a
  human assertion, not an automated licence check.
- **A trainer checkout.** `kohya-ss/sd-scripts` on the runner, with `accelerate` installed.
  Point `SDGA_SD_SCRIPTS` at it.
- **A ComfyUI server and model files.** The same `SDGA_COMFY_URL`, `SDGA_CKPT`, and
  `SDGA_COMFY_LORA_DIR` used by the live smoke test. Put the trained checkpoint in the
  ComfyUI loras folder so the evaluation can bind it by filename.

## Dataset rules

The validator enforces the safety rules in
[the gap analysis](../../docs/05-gap-analysis.md#d1--lora-training-configuration-will-overfit--s2):

- at least 8 training images; 15–30 is the recommended range;
- the template starts at rank 8, alpha 4, 10 epochs, checkpoints every 5; the gap analysis
  recommends staying in rank 8–16 and not raising epochs to compensate for a weak dataset;
- flat, uncluttered images; captions describe **style and material**, not content that should
  vary;
- the trigger token appears in every caption;
- each image has a real SHA-256 and a recorded source/licence;
- the dataset-level licence must permit training and derivatives.

Start from the template:

```bash
cp tools/lora/dataset.example.yaml tools/lora/my_style.yaml
# edit the licence, trigger, images, and base model
python tools/lora/lora.py hash --dataset tools/lora/my_style.yaml
# paste the hashes into the manifest, then:
python tools/lora/lora.py validate --dataset tools/lora/my_style.yaml
```

The example template intentionally starts with `rights_confirmed: false` and placeholder
hashes, so it cannot be trained by accident.

## Prepare and train

`prepare` is torch-free and writes exactly what kohya reads: numbered images, one `.txt`
caption per image, `dataset.toml`, and `dataset.resolved.json` with the provenance:

```bash
python tools/lora/lora.py prepare \
  --dataset tools/lora/my_style.yaml \
  --out lora-output/my-style
```

`train` prints the full command by default. Add `--run` only on the GPU runner:

```bash
SDGA_SD_SCRIPTS=/opt/sd-scripts \
python tools/lora/lora.py train \
  --dataset tools/lora/my_style.yaml \
  --out lora-output/my-style \
  --sd-scripts "$SDGA_SD_SCRIPTS" \
  --run
```

The wrapper uses kohya's `train_network.py` with `--network_module networks.lora`,
`--network_dim 8`, `--network_alpha 4`, cosine LR, gradient checkpointing, cached latents,
and `--save_every_n_epochs 5`. It saves epoch 5 and epoch 10 checkpoints. If the style will
not hold at rank 8, fix the dataset consistency before raising the rank.

## Evaluate checkpoints

Copy each checkpoint into ComfyUI's loras folder and run the opt-in live test with the
unseen assets from the manifest. The test writes `eval.json`, `run.json`, `review.html`, and
the post images into `SDGA_ARTIFACT_DIR`:

```bash
cp lora-output/my-style/checkpoints/my-style-000005.safetensors \
  "$SDGA_COMFY_LORA_DIR/my-style-e5.safetensors"

SDGA_COMFY_URL=http://127.0.0.1:8188 \
SDGA_CKPT=sd_v1-5.safetensors \
SDGA_LORA=my-style-e5.safetensors \
SDGA_ASSETS=terrain/moss_stone,concept/ranger_portrait,ui/button_normal,terrain/moss_stone_normal \
SDGA_ARTIFACT_DIR=eval/e5 \
pytest tests/test_live_comfyui.py -m gpu -rs
```

Compare epoch 5 and epoch 10 contact sheets. Gates answer "is it shippable?"; the human
review answers "is it the right style?" Reject a checkpoint that repeats the same rock,
background, or composition across unrelated prompts — that is memorisation, not style.

The manual GitHub workflow [`lora-training.yml`](../../.github/workflows/lora-training.yml)
runs validation, training, and this evaluation for every checkpoint. It is not triggered by
pushes.
