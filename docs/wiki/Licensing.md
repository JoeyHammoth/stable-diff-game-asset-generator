# Licensing

Licensing is part of the build. The project's own MIT licence covers the code, not model weights,
datasets or generated art. A permissive adapter does not change a non-commercial base.

**Canonical:** [Licensing](https://joeyhammoth.github.io/stable-diff-game-asset-generator/licensing/) ·
[Licensing enforcement](https://joeyhammoth.github.io/stable-diff-game-asset-generator/11-licensing-enforcement/) ·
[Model and tool register](https://joeyhammoth.github.io/stable-diff-game-asset-generator/09-model-register/)

The source of truth is
[`model-register.yaml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml).

## Current positions

| Component | Licence position | Practical rule |
|---|---|---|
| SD 1.5 + pixel-art LoRA | CreativeML OpenRAIL-M / adapter terms | The verified baseline; check both base and adapter |
| FLUX.2 klein 4B | Apache-2.0 | Preferred commercially clean target; no pixel LoRA is registered yet |
| FLUX 3 Image Klein | FLUX Kommunity License, reported US\$5M cap | Conditional; re-read the licence and record the deployer duty |
| Krea 2 | Krea 2 Community License, US\$1M cap, content filtering | Conditional; above the cap needs a commercial licence |
| Stable Audio 3 | Stability AI Community License, US\$1M cap | Commercial only below the cap or with an enterprise licence |
| ACE-Step 1.5 | MIT | Proposed commercial-safe audio provider; live run pending |
| MusicGen | Code MIT, released weights CC-BY-NC-4.0 | Prototype only; `publish` refuses a shipping pack that used it |
| RD Flow 64 | Non-commercial weights, code MIT | Non-commercial anchor experiment; prototype pack only |

## Rules

- Check the base checkpoint, every adapter and the training-data provenance separately.
- Revenue caps are usually company-wide, trailing, and include affiliates.
- `sdga licenses --prototype` resolves the policy without a backend; `sdga licenses --pack DIR`
  reads the licensing block a published pack recorded.
- An opt-in `[licensing]` policy makes `doctor` and `publish` enforce the register. Without a
  policy, `doctor` reports the check as skipped instead of claiming it ran.
- A `--prototype` pack permits non-commercial weights and is marked non-shippable.

Read the [licensing guide](https://joeyhammoth.github.io/stable-diff-game-asset-generator/licensing/)
before shipping. Model weights are not distributed with this repository or with any pack.
