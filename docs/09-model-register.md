# Model and Tool Register

> Generated from [`model-register.yaml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml). Do not edit this page by hand: run `python tools/model_register.py render`.

Register date: **2026-12-06**. This is a licence inventory, not legal advice.

## Freshness policy

Pull requests check that `updated` is no more than **90 days** old. A monthly scheduled
workflow checks a **120-day** limit and opens or updates one review issue, assigned to
the repository owner, when the register is stale. The check never edits a licence fact; a
human re-reads the source,
updates the row and `updated`, then regenerates this page. See
[Register freshness](11-licensing-enforcement.md#register-freshness).

## How to read it

| Field | Meaning |
|---|---|
| **Model use** | Whether the weights/model may be used in a commercial product. |
| **Outputs** | Whether generated assets may be shipped. This can differ from model use. |
| **Training** | Whether the component may be used to train or fine-tune a model. |
| **Cap** | Maximum trailing annual revenue for the community licence, when one exists. |
| **Evidence** | `primary` = owner repository/licence; `secondary` = reputable report; `unverified` = treat as a research lead. |
| **Obligations** | Attribution or notice text the licence requires when the model itself is redistributed, not when only generated images are shipped. |

A permissive LoRA does **not** make a non-commercial base model commercial. Check the base checkpoint, every adapter, and the training-data provenance separately.

## Register

| Component | Category | Licence | Model use | Outputs | Training | Cap | Evidence | Status |
|---|---|---|---|---|---|---:|---|---|
| [ACE-Step 1.5](https://github.com/ace-step/ACE-Step-1.5) | audio | MIT | allowed | allowed | allowed | — | primary | recommended |
| [Kokoro 82M](https://huggingface.co/hexgrad/Kokoro-82M) | audio | Apache-2.0 | allowed | allowed | allowed | — | secondary | recommended |
| [Stable Audio 3.0 Small, Small-SFX, Medium](https://stability.ai/news-updates/meet-stable-audio-3-the-model-family-built-for-artistic-experimentation-with-open-weight-models) | audio | Stability AI Community License | capped | capped | restricted | US\$1,000,000 | primary | recommended |
| [MusicGen](https://github.com/facebookresearch/audiocraft) | audio | CC-BY-NC-4.0 (weights) | prohibited | prohibited | prohibited | — | primary | benchmark |
| [FLUX.2 [klein] 4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B) | image | Apache-2.0 | allowed | allowed | allowed | — | primary | recommended |
| [Qwen-Image-Edit-2511](https://huggingface.co/Qwen/Qwen-Image-Edit-2511) | image | Apache-2.0 | allowed | allowed | allowed | — | secondary | recommended |
| [FLUX 3 Image Klein](https://bfl.ai/blog/flux-3-image-klein) | image | FLUX Kommunity License | capped | capped | restricted | US\$5,000,000 | secondary | conditional |
| [Krea 2 Raw and Turbo](https://www.krea.ai/krea-2-licensing) | image | Krea 2 Community License | capped | capped | restricted | US\$1,000,000 | primary | conditional |
| [RD Flow 64](https://huggingface.co/Retro-Diffusion/rd-flow-64/blob/main/LICENSE.md) | image | RD Flow 64 Model License 1.0 | prohibited | allowed | prohibited | — | primary | conditional |
| [Z-Image Turbo](https://huggingface.co/Tongyi-MAI/Z-Image-Turbo) | image | Apache-2.0 (reported) | allowed | allowed | allowed | — | secondary | conditional |
| [Stable Diffusion 1.5](https://huggingface.co/runwayml/stable-diffusion-v1-5) | image | CreativeML OpenRAIL-M | allowed | allowed | restricted | — | primary | legacy |
| [Stable Diffusion XL 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0) | image | CreativeML OpenRAIL-M | allowed | allowed | restricted | — | primary | legacy |
| [FLUX.2 [klein] 9B](https://huggingface.co/black-forest-labs/FLUX.2-klein-9B) | image | FLUX Non-Commercial License | prohibited | prohibited | prohibited | — | primary | benchmark |
| [Qwen-Image 2.1](https://huggingface.co/Qwen) | image | Qwen Research License | research_only | prohibited | prohibited | — | secondary | avoid |
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) | tool | MIT | allowed | allowed | restricted | — | secondary | recommended |
| [ComfyUI](https://github.com/comfyanonymous/ComfyUI) | tool | GPL-3.0 | allowed | allowed | not_applicable | — | secondary | recommended |
| [Pixelorama](https://github.com/Orama-Interactive/Pixelorama) | tool | MIT | allowed | allowed | not_applicable | — | secondary | recommended |
| [proper-pixel-art](https://github.com/KennethJAllen/proper-pixel-art) | tool | MIT | allowed | allowed | not_applicable | — | primary | recommended |
| [unfake](https://pypi.org/project/unfake/) | tool | MIT | allowed | allowed | not_applicable | — | secondary | recommended |
| [Aseprite](https://www.aseprite.org/license) | tool | Source-available, paid | source_available | allowed | not_applicable | — | primary | conditional |
| [PixelOE](https://github.com/KohakuBlueleaf/PixelOE) | tool | Apache-2.0 | allowed | allowed | not_applicable | — | secondary | conditional |
| [BRIA RMBG-2.0](https://huggingface.co/briaai/RMBG-2.0) | tool | BRIA RMBG-2.0 non-commercial | prohibited | prohibited | prohibited | — | secondary | avoid |
| [Wan 2.2](https://github.com/Wan-Video/Wan2.2) | video | Apache-2.0 | allowed | allowed | allowed | — | secondary | recommended |
| [LTX-2.5](https://github.com/Lightricks/LTX-Video) | video | LTX-2.x Community License | capped | capped | restricted | US\$10,000,000 | secondary | conditional |

## Operational notes

### ACE-Step 1.5

Full-song generation with vocals, covers, repaint, and reference audio. Prefer it over MusicGen when the soundtrack ships commercially.

### Kokoro 82M

Lightweight TTS candidate. Review voice-cloning consent and disclosure terms before shipping character dialogue.

### Stable Audio 3.0 Small, Small-SFX, Medium

Primary source gives 433M parameters for the Small models, 1.4B for Medium, and 120 s / 380 s maximum generation. Free commercial use below US\$1M annual revenue; above that an Enterprise licence is required. Small-SFX is the on-device sound-effect candidate.

### MusicGen

The repository's MusicGen bed path is useful for prototyping, but the released weights are non-commercial. Do not ship a bed generated by this backend.

### FLUX.2 [klein] 4B

The safest fully permissive current FLUX option. The 4B Base variant is the fine-tuning target; run distilled checkpoints for iteration. VRAM reports vary with precision and offload, so measure on the target card.

### Qwen-Image-Edit-2511

Pose-transfer and reference-edit route. Earlier Qwen-Image-Edit releases are Apache-2.0; confirm the exact checkpoint card because newer Qwen releases have changed licence.

### FLUX 3 Image Klein

Open weights, 5.6B parameters, released 15 October 2026. The primary source confirms the FLUX Kommunity License; the US\$5M revenue cap is reported by the research input and must be re-read in the licence text before use. Gated download. Train on Klein Base, not the distilled checkpoint.

### Krea 2 Raw and Turbo

Commercial use is permitted only below US\$1M trailing annual revenue, and deployers must implement content filtering or an equivalent review process. Train LoRAs on Raw and run them on Turbo.

### RD Flow 64

271M parameters, native 64x64, real palette and alpha. The weights are non-commercial, but generated images may be used commercially. Outputs may not be used to train or improve any AI model, a limit that survives termination. A product that ships the model, or calls it at runtime, is a commercial use and needs a separate licence; generating images in advance and shipping them is not. Redistributing the model or a derivative requires this licence, the copyright notice, and "RD Flow 64 by Retro Diffusion" linking https://retrodiffusion.ai. Code is MIT; the prompt reader is Apache-2.0. The model card's prose still says CC BY-NC 4.0; the licence file (v1.0, 25 November 2026) replaced it, so read the licence file.

### Z-Image Turbo

Reported Apache-2.0 and fast at eight steps. Confirm the licence on the exact checkpoint and on each LoRA.

### Stable Diffusion 1.5

The current verified recipe baseline. Commercial use is permitted subject to the OpenRAIL-M use restrictions; record the restrictions in the pack.

### Stable Diffusion XL 1.0

Still a legitimate low-VRAM fallback. It is the previous generation, not the current default.

### FLUX.2 [klein] 9B

Prototype and benchmark only. A permissive LoRA does not change a non-commercial base licence.

### Qwen-Image 2.1

Research and evaluation only unless separately licensed. Do not make it the default for a shipped game.

### BiRefNet

Preferred open background-removal family. Check the exact weights and any training-data terms on the model card.

### ComfyUI

Runs out of process behind the HTTP/WebSocket seam. sdga does not import or redistribute ComfyUI.

### Pixelorama

Final palette locking, onion-skinning, tilemap work, and sheet export.

### proper-pixel-art

Grid and palette recovery for noisy AI pixel art. sdga now implements native grid recovery (`grid_recover`) and palette snapping; this tool remains an optional external comparison, not a required dependency.

### unfake

Scale detection, quantisation, and dominant-colour downscaling with optional fractional-grid support.

### Aseprite

Industry standard, but not OSI open source. The source is available under a paid licence; LibreSprite, Pixelorama, and PixiEditor are the FOSS options.

### PixelOE

Classical, deterministic pixelisation. Best for photographs and 3D renders; not a replacement for palette locking.

### BRIA RMBG-2.0

Do not use the default rembg model for a commercial release without a BRIA licence. Select an MIT model explicitly.

### Wan 2.2

Image-to-video motion route for walk, idle, and run cycles. Expect to pick a loop, stabilise the feet, and re-draw at the pixel grid; raw frames are not a finished sprite sheet.

### LTX-2.5

Large video model with native audio. The revenue cap and VRAM requirements are reported by the research input, not measured here.

## Redistribution obligations

These apply when the model or an adaptation of it is redistributed. Shipping only generated images does not trigger them. A pack copies the resolved rows into its own `LICENSES.md`.

### RD Flow 64

- When redistributing the model or a derivative, ship the RD Flow 64 Model License, the copyright notice, and "RD Flow 64 by Retro Diffusion" linking https://retrodiffusion.ai.
- Do not use generated images to train or improve any AI model; the licence says this limit survives termination.

## Current project position

- The **verified baseline** is SD 1.5 with a pixel-art LoRA. That is what the live GPU smoke test exercises today.
- **FLUX.2 klein 4B + a compatible LoRA** is the preferred commercially clean modernisation target. A checked-in live-smoke profile and runner guide exist, but this project cannot claim support until a real GPU run is attached.
- **RD Flow 64** is an anchor-sprite option for non-commercial work only.
- **MusicGen** remains available as a prototype bed backend. Its weights are non-commercial, so it must not produce a shipped soundtrack.
- New model families become supported by adding a recipe and a live evaluation, not by adding a row to this table.
