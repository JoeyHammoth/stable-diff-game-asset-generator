# The 2026 landscape

The December 2026 review compares the open-weight 2D asset stack by licence, quality evidence and
fit for a deterministic pipeline.

**Canonical:** [2026 pipeline landscape](https://joeyhammoth.github.io/stable-diff-game-asset-generator/08-pipeline-landscape-2026/) ·
[Model and tool register](https://joeyhammoth.github.io/stable-diff-game-asset-generator/09-model-register/) ·
[Roadmap](Roadmap)

The licence facts live in
[`model-register.yaml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml).

## What is verified, conditional and still a lead

| Area | Position | Notes |
|---|---|---|
| Image baseline | **SD 1.5 + a pixel-art LoRA** | Verified by the live smoke path |
| Commercially clean image target | **FLUX.2 klein 4B** | Apache-2.0; profile drafted, no live evidence yet |
| Native 64×64 anchor | **RD Flow 64** | Non-commercial weights; prototype only |
| Motion | **Wan 2.2** (Apache-2.0) and **Qwen-Image-Edit-2511** | Frames-to-sheet half implemented; Wan route open |
| True grid recovery | **`grid_recover`** | Native op with deterministic fixtures; external comparisons remain valid |
| Music and SFX | **ACE-Step 1.5** (MIT) | Client and reference shim implemented; live run pending |
| Conditional image models | FLUX 3 Image Klein, Krea 2 | Revenue caps and content-filtering duties apply |

## Verification protocol

A model becomes supported only when all four exist:

1. A recipe with declared capability requirements and output node.
2. A gate run that passes the documented thresholds.
3. Tests that pin the new code path without a GPU.
4. A live evaluation that records the backend, model files, VRAM and gate values.

An appearance in a table is a lead, not support. A failure is recorded with its measurement, not
rounded away.
