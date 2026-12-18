# Open-Source 2D Pixel Art & Game Asset Generation: State of the Art (December 2026)

*Research compiled 6 December 2026. Covers pixel art generation, cleanup, animation, editors, backgrounds/tiles/textures, and audio (SFX, music, voice).*

---

## 0. Read this first

**Verdict on the workflow you supplied (details in §0.1):** it is a sound, current *architecture* (decouple character design → pose transfer → pixelation → palette lock → hand polish) and most of its named parts exist and match what I found. But "state of the art" is too strong a label: its model names check out (**correction:** an earlier draft of this doc wrongly said "FLUX 3 Klein" didn't exist; **FLUX 3 Image Klein** was released 15 Oct 2026, see §2.2), but it has one important licensing omission (RD Flow 64's weights are **non-commercial**, and FLUX 3 Klein carries a revenue cap), and it leaves out the video-model route and the true-pixel-recovery tools that are now the main alternatives. One team that tried 42 image-model approaches reports that per-frame pose/edit methods flicker and that a Wan 2.2 video model worked better (§4.1), so the pose-transfer route is not clearly the best. Treat it as a good **pose-driven baseline**, not the single best workflow.

**What "up to date" looks like right now, in one paragraph:**
The older default (SD 1.5 / SDXL + a pixel-art LoRA in A1111, then nearest-neighbour downscale) still works but is no longer the frontier. The current open-weight stack is built around newer base models (FLUX.2 klein 4B, FLUX 3 Image Klein, Krea 2, Z-Image Turbo, Qwen-Image-Edit-2511) with pixel-art LoRAs, run in ComfyUI. §11 catalogues the libraries and packages for every stage; §13 covers quality and performance. The biggest practical change is on the *post-processing* side: dedicated tools now recover a true pixel grid and palette from AI output, and video models (Wan 2.2) have become the open-source answer to sprite animation. For audio, Stable Audio 3 (May 2026) and ACE-Step 1.5 replaced MusicGen as the sensible open options, mainly because MusicGen's weights are non-commercial.

**Important framing:** the best-known *dedicated* production pixel-art generators (PixelLab, Retro Diffusion's hosted models) and the top general image models (GPT-Image) are **not open source**. They're listed below only as benchmarks. One exception worth knowing: Retro Diffusion released **RD Flow 64** (late November 2026) as open *weights* with a non-commercial license (see §2.5).

### 0.1 Review of your supplied workflow

**The claim:** "No open-weight model natively generates flicker-free, pixel-perfect multi-frame sprite sheets from a single prompt, so decouple design, pose and pixelization."
**Assessment: largely true.** I found no open model that does this end to end. RD Flow 64 is native pixel art but generates single 64×64 images, not animation. The decoupled approach is how the community pipelines work.

| Stage | What you wrote | Verified? | Notes / corrections |
|---|---|---|---|
| 1a | RD Flow 64 via `Retro-Diffusion/rd-flow-64` ComfyUI node for 64×64 base sprites | ✅ Real (271M params, native 64×64, own palette, real alpha, ComfyUI nodes in the repo) | **Weights are non-commercial** (code is MIT). Generated images are yours, including commercial use, but you may not use outputs to train any AI model. Retro Diffusion says to use its hosted service for commercial *use of the model*. Also: it only does 64×64, and the authors list limited seed variation and weaker opaque scenes. The 120–200 word captions are required, but the expansion is done by an **external LLM** (Ollama, LM Studio, OpenRouter, etc.) through its Caption Writer node. Qwen3-VL is its *text encoder*, not a built-in prompt expander. |
| 1b | FLUX.1 Dev "or FLUX 3 Klein" + pixel LoRA at 1024², solid white/#00FF00 | ✅ Names are real (my earlier draft was wrong here) | **FLUX 3 Image Klein** (5.6B, 15 Oct 2026) is real: open weights under the **FLUX Kommunity License** (free commercial output use only below US\$5M annual revenue; fine-tuning/distribution limits). FLUX.1 Dev is non-commercial. FLUX.2 klein 4B remains the only fully permissive (Apache 2.0) FLUX option. Pick by your revenue and licensing needs. |
| 2 | Qwen-Image-Edit + OpenPose skeleton per frame, batch mode | ✅ Plausible and in use | Community workflows use Qwen-Image-Edit (2509/2511) with DWPose/OpenPose references to force poses. Strict skeleton adherence in a single pass is reported as inconsistent in some forum threads, and ControlNet-style pose conditioning for Qwen-Edit is still being worked out by users. Expect per-frame identity drift and hand/limb defects that need fixing. The newest Qwen-Image 2.1 is under a research-only license per one model card, so check which Qwen version you use. |
| 2 alt | 2×2 chroma-key grid with FLUX/Qwen, then slice | ✅ Reasonable | Fast for 4-frame loops, but every frame comes from one image, so alignment and per-cell drift are the usual failure points. |
| 3.1 | `comfyui-rmbg` for background/shadow removal | ✅ | BiRefNet-based removal is the other common choice. |
| 3.2 | SDXL Pixel Art LoRA + `pixelateX8VAEForSDXL`, denoise ≈0.25–0.35 | ⚠️ Partly verified | The Tidwell32 repo confirms an SDXL base + Pixel Art SDXL LoRA + a "specialized VAE" pixelation step. I did not independently confirm the exact VAE name or the denoise range. **Risk:** img2img on each frame separately can re-introduce frame-to-frame variation and per-frame colour drift, which undermines the pose-locked frames you just built. |
| 3.3 | Nearest-neighbour downscale to 32/48/64 px | ✅ | Correct. This only works cleanly if the previous step produced an *exact integer* pixel grid. `proper-pixel-art` is a more robust alternative because it infers the grid and shares one palette across frames. |
| 4 | LibreSprite/Pixelorama, indexed palette, align pivot, horizontal sheet | ✅ Strong | This is the right finishing step. Lock **one palette across all frames** before aligning. |
| Starter | `Tidwell32/comfyui-sprite-generator` | ✅ Real | Packaged workflow: Qwen-Image-Edit **2509** (Q3_K_M GGUF) + Lightning 4-step LoRA + SDXL base + Pixel Art SDXL LoRA, target height default 64 px. It is a small personal project (the author says they built it while learning Unity), so treat it as a starting point. |

**What your workflow leaves out (and what I'd add):**
1. **Video-model route (Wan 2.2).** Several open repos get motion consistency from image-to-video instead of per-frame pose transfer (see §4.1). It is the main competitor to your Stage 2, and the better choice for walk cycles where timing and gait matter more than exact skeleton control. Pose-transfer wins when you need precise, designed poses (attacks, special moves).
2. **Grid-recovery tooling** (`proper-pixel-art`, ixpix) in place of or after Stage 3.2.
3. **Licensing column.** Several named components are restricted: RD Flow 64 weights (non-commercial), FLUX.1 Dev and FLUX.2 klein 9B (non-commercial), FLUX 3 Image Klein (US\$5M revenue cap), Krea 2 (community license with a revenue cap), Qwen-Image 2.1 (research-only). Qwen-Image-Edit-2511 is Apache 2.0. See §9.
4. **A verification pass:** palette count, alpha fringe, foot-line jitter, loop continuity (first/last frame match).

**Is it "the" SOTA?** I can't verify that any single pipeline is state of the art; no benchmark compares them. It's best described as a **well-designed, current, pose-driven baseline**. A hybrid is probably stronger than either route alone: use RD Flow 64 (if non-commercial) or klein 4B + LoRA for the anchor sprite, Wan 2.2 or Qwen-Edit pose transfer for motion, `proper-pixel-art` for snapping, and Pixelorama for the final polish.

---

## 1. Quick-pick summary

| Need | Best open option today | Notes |
|---|---|---|
| Generate pixel-art-style images/sprites | FLUX.2 klein 4B + pixel LoRA in ComfyUI | 4B is Apache 2.0; 9B is non-commercial |
| Native 64×64 pixel sprites (non-commercial) | RD Flow 64 (open weights) | Weights non-commercial; outputs usable commercially; no training on outputs |
| Turn AI output into *true* pixel art | `proper-pixel-art` (Python/CLI/web) | Grid + palette recovery |
| Grid/palette recovery | `proper-pixel-art`, `unfake`, PixelOE, Krea2 refiner node | See §11.7 for which to use when |
| Sprite animation | Wan 2.2 image-to-video **or** Qwen-Image-Edit pose transfer, then cleanup | Both experimental; expect manual fixes; hybrid is likely best |
| Hand-editing / finishing | Pixelorama (best FOSS), LibreSprite, PixiEditor | Aseprite is source-available, not open source |
| Level / tilemap design | LDtk, Tiled | Both have Godot importers |
| Procedural/PBR textures | Material Maker | Node-based, exports to Godot/Unity/Unreal |
| Retro SFX | Jfxr, rFXGen, Bfxr/sfxr-family | Deterministic, tiny, license-clean |
| AI SFX | Stable Audio 3.0 Small SFX | Open weights, Community License |
| AI music | ACE-Step 1.5 (MIT), Stable Audio 3.0 Small/Medium | Avoid MusicGen weights for shipping |
| Chiptune composition | Furnace tracker, hUGETracker, GoatTracker | Real sound-chip emulation |
| Voice/TTS | Kokoro 82M (Apache 2.0) | Also Chatterbox, Qwen3-TTS |

---

## 2. Image generation for pixel art

### 2.1 Why it's hard (and still is)
Diffusion models don't draw on a pixel grid. They paint a high-res image that *looks* pixelated. Typical defects: uneven "pixel" sizes, anti-aliased edges, dozens of near-identical colours instead of a tight palette, baked backgrounds instead of real transparency, and character drift between generations. Every workflow below exists to compensate for this.

### 2.2 Base models and pixel-art LoRAs (open weights)

| Base model | Pixel-art adapters seen | License notes |
|---|---|---|
| **FLUX.2 [klein] 4B** (Jan 2026) | `Limbicnation/pixel-art-lora` (sprite-focused, 4-step inference, Apache 2.0 LoRA), `adirik/pixel-art-lora-flux.2-klein-4B` | Base model is **Apache 2.0**; runs in roughly 8 GB VRAM class hardware per BFL |
| **FLUX 3 Image Klein** (15 Oct 2026, 5.6B; distilled + Base) | Fresh; check Hugging Face. Trainable on Klein Base with ai-toolkit (`arch: flux3`) or Diffusers; LoRAs also load on the distilled model | **FLUX Kommunity License v1.0**: non-commercial use plus commercial output use for "Qualifying Users" under US\$5M gross annual revenue (with affiliates). Gated download. BFL's model card says the exception is not blanket permission for commercial fine-tuning/distribution. INT8 build reportedly runs in 8 GB VRAM. |
| **Krea 2** (Raw + Turbo, 12.9B DiT, June 2026) | `k2-pixel` pixel-art LoRAs by Envy (run at exactly 1024×1024), used with a grid-collapse refiner node (§11.7) | **Krea 2 Community License** (open weights, not OSI open source): reported US\$1M commercial revenue cap and mandatory content filtering; LoRAs count as derivatives. Train LoRAs on Raw, run on Turbo (8 steps). |
| **FLUX.2 [klein] 9B** | `artificialguybr/PIXELART-REDMOND-FLUXKLEIN9B` (triggers: `Pixel Art, PixArFK`) | 9B base is under the **FLUX Non-Commercial License** |
| **Qwen-Image 2512** | `prithivMLmods/Qwen-Image-2512-Pixel-Art-LoRA` (trigger: `Pixel Art`) | Earlier Qwen-Image and Qwen-Image-Edit releases are Apache 2.0 (Edit-2511 card confirms); **Qwen-Image 2.1 moved to a research-only license** |
| **Qwen-Image 2.1** | `Sharm-QwenImage2.1-PixelArt-V2` (Nov 2026) | Base is under the **Qwen Research License** (research/eval only unless licensed). The card's own benchmark shows the LoRA did *not* beat the base, and it doesn't establish reliable transparency. Treat as experimental. |
| **Z-Image Turbo** (6B, Nov 2025, 8 steps) | `artificialguybr/PIXELART-REDMOND-ZIMAGETURBO`, `tarn59/pixel_art_style_lora_z_image_turbo` | Base reported **Apache 2.0**; LoRA licenses vary. Runs in roughly 16 GB, with 8 GB FP8 repacks available |
| **SDXL 1.0** (legacy) | `nerijs/pixel-art-xl`, PixelArtRedmond | CreativeML OpenRAIL-M (commercial use allowed with restrictions). The Pixel Art XL card recommends downscaling by 8 with nearest neighbour. |
| **FLUX.1 dev/schnell** (legacy) | PixelWave, various | FLUX.1 dev is non-commercial; check per model |

**Takeaways**
- If you need a *commercially clean* open stack: **FLUX.2 klein 4B (Apache 2.0) + a LoRA whose own license permits your use.** Check *both* licenses; the LoRA and the base are separate.
- The 4-step distilled klein models make iteration fast, which matters because pixel-art generation is a "generate many, keep few" process.
- SDXL + Pixel Art XL is still a legitimate low-VRAM fallback, but it's the previous generation.
- Prompt pattern that recurs across LoRA cards: `pixel art sprite, <subject>, game asset, transparent background`. Treat "transparent background" as a hint, not a guarantee (see §3).

### 2.3 Frontends
- **ComfyUI**: the dominant node-based UI (the Wikipedia page reports ~122k GitHub stars as of July 2026). Day-0 support for new models (e.g. Stable Audio 3 on the audio side) is typical, and most pixel workflows ship as ComfyUI graphs.
- **Diffusers** (Python): `Flux2KleinPipeline` is available in recent diffusers (the klein LoRA card asks for a git-main build of 0.37-dev at time of writing).
- **A1111 / SD.Next / InvokeAI**: still around, but the community energy for new models is in ComfyUI.
- Niche: `ComfyUI-FL-PixelGen` runs pixel-space diffusion (no VAE) with LoRA training nodes; interesting for research, not yet a mainstream pixel-art path.

### 2.4 Benchmarks you can't self-host (for calibration only)
- **PixelLab**: directional (4/8-way) characters, skeleton/text animation, tilesets, Aseprite extension, API/MCP. Subscription; proprietary.
- **Retro Diffusion (hosted production models)**: small-resolution models with palette locking, tilesets, animation presets; pay-per-image, plus a paid Aseprite extension. Proprietary. (Its open-weights research model, RD Flow 64, is covered in §2.5.)
- **GPT-Image-class models**: best prompt-following for single sprites/icons, but "draw" pixel art rather than compute it, so they need the same cleanup pass.

### 2.5 RD Flow 64: a native pixel-art model (open weights, non-commercial)
Released by Retro Diffusion in late November 2026.

- **What it is:** a 271M-parameter text-to-image model trained from scratch to draw real 64×64 pixel art directly on the grid, with its own palette and true transparency. No VAE, no upscaling or downscaling step, so there is essentially nothing to "clean up" for the base sprite.
- **Hardware:** very light; a community post reports four sprites in under a second on a 2 GB GPU, and it also runs on Apple silicon. It ships ComfyUI nodes (Loader, Generate, Caption Writer, System Prompt, Clean Caption).
- **Prompting:** it expects long, detailed captions. The repo's Caption Writer node expands a short idea using any OpenAI-compatible LLM (e.g. Ollama, LM Studio, OpenRouter).
- **Limits (per its authors/coverage):** 64×64 only, limited variation between seeds, weaker on opaque scenes than on transparent sprites, unreliable text/logos. Single images, not animation.
- **License (important):** code is MIT; **weights are under the custom RD Flow 64 Model License, non-commercial**. Images you generate are yours (commercial use of outputs allowed), but **outputs may not be used to train or improve any AI model**. The license text was changed from CC BY-NC 4.0 shortly before this report, so re-read it before relying on it.
- **Best use:** anchor sprites, props, icons and tiles at 64×64 for hobby/non-commercial projects, or as an inspiration/prototyping tool before switching to a commercially licensed pipeline.

---

## 3. Making AI output into *real* pixel art

This is the most important modern upgrade over older workflows.

### 3.1 `proper-pixel-art` (Kenneth Allen) ⭐ recommended
- Python package, CLI (`ppa`) and local web UI (`ppa-web`); `pip install proper-pixel-art`.
- Takes noisy, high-res "pixel-style" images and recovers the underlying grid and a quantised palette. Pipeline includes edge detection, morphological gap closing, and grid-mesh inference.
- Newer versions can also snap a sequence of frames to one shared grid and palette (useful for animation).
- Beats naive nearest-neighbour downscaling when the AI's fake pixels aren't an integer size.

### 3.2 Others
- **ixpix** (itch.io, AGPL v3, HTML5): browser tool to convert AI pixel art into true pixel art and handle transparency.
- **Dominant-colour-voting downscaler** described in the DEV Community article "How to Tame Your AI Pixel Art": detect pseudo-pixel scale → align grid → quantise palette → downscale with voting → clean noise. Good to understand even if you use a packaged tool.
- **Pixelorama / Aseprite palette tools**: for final palette remapping and manual touch-up (Lospec palettes are the common source).

### 3.2b More grid-recovery and pixelization packages
Full comparison and "which to use when" guidance is in §11.7. In short: **`unfake`** (MIT, Python + Rust, scale detection + Wu quantisation), **PixelOE** (Apache 2.0, v1.0.0 Sep 2026, ComfyUI node, contrast-aware), **ComfyUI-Krea2-Pixel-Art-Refiner** (MIT, OKLab palette + grid collapse) and **ComfyUI-PixelArt-Detector** (MIT, Lospec palettes) complement `proper-pixel-art`.

### 3.3 Cleanup checklist (applies to any generator)
1. Decide final sprite size and display scale first (e.g. 32×32 shown at 4×).
2. Recover/downscale to that size with nearest-neighbour or a grid-recovery tool, never bilinear/bicubic.
3. Reduce to a fixed palette (8–32 colours).
4. Hand-fix outlines and stray pixels.
5. Check alpha: no semi-transparent fringe pixels.
6. Import with point/nearest filtering, no compression, no mipmaps (Unity: `FilterMode.Point`; Godot: default texture filter = Nearest).

---

## 4. Sprite animation

Still the weakest link in AI asset generation. Realistic expectations: AI frames are *keyframes to fix*, not finished animation.

### 4.1 The emerging open-source approach: video model → sprites
Several independent repos converged on the same idea: use **Wan 2.2 image-to-video** to get consistent motion from a single character image, then extract, align and pixelate frames.

| Project | What it does |
|---|---|
| `zenith4eva/sprite-studio` | Plain HTML/JS. Pixel character generator, sprite-sheet inspector, and "Video → Sheet" (Wan 2.2 clip → picks a clean loop → aligns feet → sheet). Ships with sample clip. |
| `themessie/comfy-sprite-lab` | ComfyUI: Qwen-Image design sheets + Wan 2.2 walk loops → 48×64 four-direction walk sheet, with a lossless ÷8 downscale and pixel cleanup rules; exports strips, GIFs, anim JSON, TexturePacker sheets. |
| `mortiery/sprite-art-pipeline` | Concept art → RPG-Maker-style assets: Qwen-Image 2.1 for stills, Wan 2.2 for turns and walk cycles, automatic gait-cycle detection. |
| `cueqzapper/pixel-video-sprites` | One native sprite + a sentence of text → pixel animation: Wan 2.2 motion, then a pixel re-draw pass and a shared-palette refiner. |
| `mor-o/comfyui-2d-character-pipeline` | Single image → layered sprite sheets with separately tintable cosmetic layers (BiRefNet for background removal, SAM3 for segmentation). |

**Evidence note:** the `pixel-video-sprites` authors report trying 42 image-model approaches (per-frame edits, skeletons, SD/SDXL ControlNet, FLUX.2 klein walk LoRA, whole sheets) and finding that motion flickered because image models have no memory across frames; their chain is Wan 2.2 motion → Krea 2 pixel re-draw → grid refiner with a shared palette. This is one team's experience, not a benchmark, but it is the most detailed public evidence I found on the pose-transfer-vs-video question.

**Caveats:** these are small community repos (treat as starting points, not products); 49–81 frame video generation takes minutes per clip on a high-end consumer GPU; results still need foot alignment, palette locking, and manual fixes. Several hosted "sprite sheet creator" repos in search results call paid APIs (fal.ai etc.), so they are open-source *code* around closed models, which is not the same thing.

### 4.1b The other route: pose transfer with an image-edit model
This is the route in the workflow you supplied: take one anchor sprite plus a skeleton image per frame, and have an image-edit model (Qwen-Image-Edit 2509/2511) redraw the character in each pose, then pixelate.

| Project / resource | What it does |
|---|---|
| `Tidwell32/comfyui-sprite-generator` | Single ComfyUI workflow: character image + pose reference → Qwen-Image-Edit-2509 (Q3_K_M GGUF, Lightning 4-step LoRA) → shadow removal → SDXL + Pixel Art LoRA + specialised VAE pixelation → downscale to a target height (default 64 px). Small personal project. |
| TawusGames tutorial (itch.io) | Consistent character animation using ComfyUI: character in T/A-pose, side/back views via Qwen-Image-Edit 2511, then pose/depth ControlNet images (optionally from a 3D model) to build sheets of up to ~6 frames on 16 GB VRAM; background removal at the end. Notes that generating frames one-by-one varies more. |
| VNCCS-style workflows | Visual-novel character sheets with an OpenPose grid and RMBG cleanup (not pixel art by itself). |

**Pose transfer vs. video model:**
- *Pose transfer* gives you control over exact key poses (attacks, special moves) but each frame is an independent generation, so identity, colour and line weight can drift and limbs can break.
- *Video model (Wan 2.2)* gives natural temporal consistency for cycles (walk, idle, run) but less control over exact poses and needs gait-cycle picking, stabilisation and a pixel re-draw pass.
- In practice, expect to combine them with manual correction.

### 4.2 Practical rules
- Generate the character once as a clean reference, then animate each action *separately* from it.
- Align frames to a common pivot (feet), fixed cell size, one shared palette.
- For effects (sparks, smoke, magic), prefer engine particle systems over drawn frames.
- Slice in-engine by cell size, not automatically.

---

## 5. Editors and finishing tools

| Tool | License / status | Notes |
|---|---|---|
| **Pixelorama** | Open source (MIT), built with Godot | The most-recommended free dedicated editor in 2026 roundups: layers, onion skinning, tilemaps (incl. isometric/hex), non-destructive effects; has a browser version |
| **LibreSprite** | GPL fork of the last GPL Aseprite commit | Near-identical UI to old Aseprite; lacks newer Aseprite features (e.g. newer tilemap/slice features per one 2026 review) |
| **PixiEditor** | Open source | v2 widened into a general 2D editor (raster + vector, node-based, shaders) |
| **Aseprite** | **Source-available**, paid (not OSI open source) | Still the industry standard; strong scripting/extension ecosystem; can build from source |
| **Piskel** | Open source, browser | Development has stopped but it still works; good for jams |
| **Krita / GIMP** | Open source | General editors that can be set up for pixel work; animation is awkward |
| **Stipple Effect** | Open source, scriptable | Smaller, newer |

Palette source: **Lospec** (free palette library and tool directory).

---

## 6. Backgrounds, tiles, levels and textures

### 6.1 Level and tilemap tooling
- **Tiled**: long-running, engine-agnostic tilemap editor; unlimited layers, object layers with properties, TMX/JSON export.
- **LDtk**: entity-centric level editor with strong constraints; community Godot 4 importer (`godot-ldtk-importer`) imports `.ldtk` as scenes, with tilesets as atlases and custom tile data.
- Both are free and open source; pick LDtk for modern entity-heavy 2D games, Tiled for maximum compatibility.

### 6.2 Procedural / PBR textures
- **Material Maker** (Godot-based): free, open-source, node-based procedural material editor; 200+ nodes, community material library, exports for Godot, Unity, Unreal (UE5 via a generated Python script). Runs on desktop and in the browser. (It is also sold on Steam; the source/free build remains available.)
- Seamless procedural noise: simple MIT-licensed browser generators exist (e.g. a 4D simplex-noise-on-torus approach for guaranteed tiling).
- **Retro/pixel textures**: TexTiler is a layered procedural tool with pixel-art-friendly output, but it's a paid itch.io product, not open source.

### 6.3 AI-generated backgrounds and tiles
- Use the same base models as sprites (FLUX.2 klein, Qwen-Image, Z-Image) with a pixel LoRA, then run the §3 cleanup. Tileability from diffusion is *not guaranteed*: prompt for "seamless" and inspect edges (a September 2026 comparison says it tiles "most of the time but not every time"). Fix with offset-and-inpaint or hand-edit.
- A common hybrid: generate base colour with AI, derive normal/roughness/height in Material Maker.
- Parallax backgrounds: generate layers separately (far/mid/near) with consistent palette; background removal via BiRefNet in ComfyUI.
- Dedicated tileset generation (square/iso/hex) is currently better served by the proprietary PixelLab/Retro Diffusion; open-source equivalents are mostly LoRAs plus manual assembly in Tiled/LDtk.

### 6.4 3D-adjacent (if you mix 2D and 3D)
Open 3D asset models (e.g. Hunyuan3D 2.1 with PBR texture synthesis) now run in ComfyUI. Out of scope for pure 2D, but useful for pre-rendered sprites.

---

## 7. Audio

### 7.1 Sound effects: deterministic retro generators
Cheap, tiny, no licensing ambiguity. Ideal when you want a consistent 8/16-bit palette of sounds.

- **sfxr** (the original; every later tool descends from it) and **Bfxr** (adds waveforms, filters, mixer; runs in browser).
- **Jfxr**: browser-based, more powerful and intuitive than bfxr; actively updated in 2026.
- **rFXGen**: portable sfxr-style generator (zlib license), Windows/Linux, with a web version.
- **wafxr**: plays sounds dynamically via Web Audio (older, unmaintained since ~2022).
- **ChipTone**: layered oscillators/envelopes, more control than sfxr; free, but listed as proprietary in one directory, so don't assume open source.

### 7.2 Sound effects: AI
- **Stable Audio 3.0 Small SFX** (May 2026): 459M params, open weights, designed for on-device SFX; up to ~2 minutes. Trained on licensed data; Stability AI Community License lets you own and commercialise outputs, but organisations over ~$1M annual revenue need an enterprise license.
- **Stable Audio Open 1.x** (2024): ~47 s max, sound design/textures; same community-license logic.

### 7.3 Music: AI (open weights)

| Model | Strength | Weights license | Notes |
|---|---|---|---|
| **ACE-Step 1.5** (Jan 2026; XL 4B variant Apr 2026) | Full songs with vocals, covers, repaint, reference audio; 10 s–10 min | **MIT** (v1 was Apache 2.0) | Reported to run on under 4 GB VRAM for the smaller configs; XL wants 12 GB+ |
| **Stable Audio 3.0 Small / Medium** | Instrumental, 2 min (Small) / ~6:20 (Medium), inpainting/continuation | Stability Community License (free under ~$1M revenue) | Day-0 ComfyUI support; Large is API/enterprise only |
| **DiffRhythm 2** (Feb 2026) | Fast full songs | Apache 2.0 (per one roundup) | Less battle-tested |
| **YuE** | Lyrics-to-song | Reported Apache 2.0 | Heavy (7B) |
| **MusicGen** (Meta, 2023) | Good for prototyping | Code MIT, **weights CC-BY-NC 4.0** | Non-commercial: prototype only |
| **Magenta RealTime** | Real-time generation | check | Mentioned as open/self-hostable |

**License discrepancy to verify:** secondary sources disagree on whether ACE-Step/YuE are Apache 2.0 or MIT (ACE-Step v1 was Apache, 1.5 is MIT per its model card). Always read the license on the exact checkpoint you ship.

### 7.4 Music: composition tools (hand-made / chiptune)
- **Furnace**: open-source multi-chip tracker (NES, Game Boy, arcade FM, etc.), VGM export, DefleMask-compatible.
- **hUGETracker** (Game Boy), **GoatTracker** (SID/C64), **BambooTracker** (YM2608), **Arkos Tracker 2** (AY/YM): chip-specific trackers; verify each one's license individually.
- **Schism Tracker**: Impulse Tracker rewrite for sample-based module music.
- **SunVox**: tracker + modular synth, desktop/mobile/web (freeware; not open source).

### 7.5 Voice / dialogue (open)
- **Kokoro 82M** (Apache 2.0): tiny, fast TTS.
- **Chatterbox** and **Qwen3-TTS**: open TTS models available as ComfyUI nodes / pipelines.
- Check each voice model's cloning/consent terms before shipping character voices.

---

## 8. Engine integration notes

- **Godot**: set project default texture filter to Nearest; Pixelorama, Material Maker and the LDtk importer are all Godot-native or Godot-friendly. Several 2026 AI-for-engine MCP servers exist, but they're proprietary/vendor tools, so I haven't evaluated them here.
- **Unity**: import pixel art with Point filter, no compression, no mipmaps, PPU = sprite size (an `AssetPostprocessor` can enforce this by folder). Use Sprite Editor → Grid By Cell Size for sheets.
- **Atlases**: TexturePacker-compatible JSON/atlas export is supported by several of the pipelines above.

---

## 9. Licensing gotchas (the part that bites at ship time)

1. **Base model ≠ LoRA license.** A permissive LoRA on a non-commercial base is still non-commercial. (FLUX.2 klein 9B and Qwen research-licensed bases are the usual traps.)
2. **RD Flow 64 weights are non-commercial** (code MIT); outputs are yours but can't be used to train models. **FLUX.1 Dev** and **FLUX.2 klein 9B** are also non-commercial. **FLUX 3 Image Klein** (US\$5M cap), **Krea 2** (reported US\$1M cap + mandatory content filtering) and **LTX-2.x** (paid above US\$10M) are revenue-capped community licenses. **Qwen-Image 2.1** is research-only, while Qwen-Image-Edit-2511 and Wan 2.2 are Apache 2.0. **BRIA RMBG-2.0** (and rembg's default model) is non-commercial; BiRefNet and BEN2 are MIT. **SAM 3.x** uses Meta's own gated SAM License.
3. **MusicGen weights are non-commercial**, even though the code is MIT.
4. **Stability Community License**: free commercial use under ~$1M revenue; above that you need an enterprise license.
5. **OpenRAIL-M** (SDXL-era LoRAs): commercial use allowed with use restrictions; read them.
6. **Aseprite is source-available, not open source.** LibreSprite, Pixelorama and PixiEditor are the true FOSS options.
7. **AGPL tools** (e.g. ixpix) are fine to *use*; be careful before embedding them in a product.
8. **Training data provenance**: ACE-Step and Stable Audio 3 both advertise licensed/royalty-free training data; most image LoRAs make no such claim. If provenance matters to your platform (Steam, publisher), keep records of which model produced which asset.
9. Platform AI-disclosure rules (e.g. Steam, itch.io tags) apply regardless of license; check current store policies.

---

## 10. Source quality and what I could *not* verify

- Much of the "2026 comparison" content is from vendor blogs and affiliate-style roundups (e.g. ai-game.dev promotes its own app; Cinevva and Spheron guides are commercial sites). I used them for tool lists and license summaries, but treated pricing, quality rankings and VRAM figures as indicative, not authoritative.
- Facts best-supported by primary sources: FLUX.2 klein licenses (BFL/GitHub), Stable Audio 3 (Stability AI announcement + arXiv 2605.17991), ACE-Step 1.5 (model card), proper-pixel-art (PyPI/GitHub), Hugging Face model cards.
- I did **not** independently benchmark any model's pixel-art quality. "Best" here means "most current, open, and commonly recommended," not tested by me.
- **Correction from an earlier draft:** I previously stated I could find no "FLUX 3 Klein" and implied your workflow had a naming error. That was wrong: FLUX 3 Image Klein exists (released 15 Oct 2026) and is now documented in §2.2 and §11.2.
- Most §11 entries are small community projects whose quality I did not test; several star/version/license details come from aggregator pages. Check licenses on the repo or model card before depending on any entry.
- I could not independently confirm the exact name of the SDXL "pixelate x8" VAE, the 0.25–0.35 denoise recommendation, or Qwen-Image-Edit's license for every version; check these on the model cards.
- Not covered in depth: LMMS/DAW-based workflows, Spine/DragonBones skeletal animation, Blender-to-sprite rendering, and Godot-native shader approaches to pixel snapping. Happy to dig into any of these.
- Community LoRAs and small GitHub pipelines change fast; star counts and release dates here are snapshots from early December 2026.

---

## 11. Component catalogue: libraries, packages, frameworks and where they fit

Everything below was found in this research. **License and version notes come from the cited pages; "unverified" means I did not confirm it.** Items are grouped by pipeline stage. Star counts are omitted because sources disagreed or were stale.

Legend for **Fit**: ★★★ = core to a modern pixel-sprite pipeline, ★★ = strong optional, ★ = niche/situational.

### 11.1 Runtime, orchestration and automation

| Component | What it is | License / status | Role in the pipeline | Fit |
|---|---|---|---|---|
| **ComfyUI** | Node-based diffusion runtime; native templates for Wan 2.2, Krea 2, LTX-2.5, HunyuanVideo 1.5, Qwen-Image(-Edit), FLUX, Stable Audio 3 | Open source; v0.4x line in late 2026 | Hosts every generation graph in this doc | ★★★ |
| **comfy-cli** | `pip install comfy-cli`; launch/run workflows headless, batch, CI, JSON output | GPL-3.0 (per Comfy-Org repo list) | Batch-generate assets, run in CI/scripts | ★★★ |
| **Comfy MCP / comfyui-mcp** (Comfy-Org `comfy-mcp`; community `artokun/comfyui-mcp`; PyPI `comfyui-mcp`) | MCP servers that let AI agents drive a local ComfyUI, run API-format workflows, manage models/nodes | Mixed; check each repo | Agent-driven asset pipelines (e.g. Claude Code → ComfyUI) | ★★ |
| **comfyui-skill CLI** | CLI to run registered workflows, batch jobs, uploads, history | Community | Repeatable production runs | ★ |
| **Comfy Python client SDK** | Python client for self-hosted ComfyUI and Comfy Cloud | MIT (per Comfy-Org repo list) | Script your own batch tools (the sprite repos below use ComfyUI's HTTP API directly) | ★★ |
| **Hugging Face Diffusers** | Python pipelines: `Flux2KleinPipeline`, `QwenImageEditPlusPipeline`, FLUX 3 on Diffusers, Wan 2.2 | Apache 2.0 (standard; not re-checked) | Scripted/server inference; LoRA training for Klein Base | ★★★ |
| **ComfyUI-GGUF** | GGUF-quantised model loading in ComfyUI | Community | Run Wan 14B / Qwen-Edit in less VRAM (used by pixel-video-sprites and Tidwell32) | ★★★ |
| **Nunchaku / SVDQuant** | INT4/FP4 quantised kernels; pre-quantised Qwen-Image-Edit-2511 variants | Apache 2.0 method; weights inherit base license | Faster/lighter Qwen-Edit in ComfyUI | ★★ |
| **WanGP** | Low-VRAM UI for Wan, LTX, Hunyuan video | Community | Alternative to ComfyUI for video on weak GPUs | ★ |
| **SGLang, stable-diffusion.cpp, mlx-video** | Alternative inference runtimes (Krea 2 via SGLang; Wan 2.2 via stable-diffusion.cpp and mlx-video on Mac) | Varies | Servers / Apple silicon | ★ |

### 11.2 Image generation and editing models (open weights)

| Model | Size / notes | License | Role |
|---|---|---|---|
| **FLUX 3 Image Klein** (Oct 2026) | 5.6B; T2I + editing + up to 10 reference images; INT8 ≈ 8 GB | FLUX Kommunity (US\$5M cap) | Newest compact generator/editor; multi-reference helps character consistency |
| **FLUX.2 [klein] 4B / 4B Base** | ~8 GB class; Base for LoRA training | Apache 2.0 | Safest fully-permissive generator for sprites |
| **FLUX.2 [klein] 9B, [dev]; FLUX.1 dev** | Higher quality | Non-commercial | Prototyping only |
| **Krea 2 Raw / Turbo** | 12.9B DiT, Turbo = 8 steps; Qwen3-VL-4B text encoder; ~16 GB at 8-bit | Krea 2 Community License | Used in the pixel-video-sprites chain; strong pixel LoRAs |
| **Z-Image Turbo** | 6B, 8 steps, <16 GB | Apache 2.0 (reported) | Fast, permissive generator; LoRA training in ai-toolkit |
| **Qwen-Image-Edit-2509 / 2511** | 20B-class editor; 2511 improves character consistency; Lightning 4-step LoRAs; Nunchaku/FP8/GGUF builds | Apache 2.0 | Pose transfer and view/pose redraws (pose-transfer route) |
| **Qwen-Image 2512** | Generator | Apache 2.0 (earlier releases) | Alt generator + pixel LoRA |
| **Qwen-Image 2.1** | Newer | **Research-only** | Avoid for shipping |
| **RD Flow 64** | 271M, native 64×64, own palette, alpha | Weights non-commercial; code MIT | Anchor sprites/props/tiles at 64 px |
| **SDXL 1.0 + Pixel Art XL / PixelArtRedmond** | Legacy, low VRAM | OpenRAIL-M | Fallback; also used for the "pixelate VAE" snap step in the Tidwell32 workflow |

### 11.3 Video models (for motion)

| Model | Notes | License |
|---|---|---|
| **Wan 2.2** (A14B I2V/T2V, TI2V-5B) | The default for sprite-motion pipelines: deepest ecosystem (LoRAs, VACE, GGUF, 4-step Lightning LoRAs); ~5 s clips; 5B fits ≈ 8 GB with offloading | Apache 2.0 |
| **LTX-2.5** (Aug 2026, 22B, native audio) | Needs ≈ 32 GB for best results | LTX-2.x Community; paid above US\$10M revenue |
| **HunyuanVideo 1.5** (8.3B) | ≈ 14 GB with offloading | Tencent Community License (excludes EU/UK/South Korea per one source) |
| **MiniMax H3, Kandinsky 6.0, Wan Animate 2** | Mentioned as newer open options; I did not evaluate them for sprites | Check each; Kandinsky 6.0 reported MIT |

### 11.4 Training and fine-tuning (custom pixel style or character LoRAs)

| Tool | Models covered (per sources) | License | Notes |
|---|---|---|---|
| **ostris/ai-toolkit** | FLUX.1/FLUX.2/klein, FLUX 3 (`arch: flux3`), Qwen-Image(-Edit-2509/2511), Z-Image, Krea 2, SDXL, Wan 2.1/2.2, LTX | MIT | Broadest model coverage; web UI + YAML; 24 GB+ comfortable for FLUX/Qwen LoRA, lower with quantisation/offload |
| **kohya-ss/musubi-tuner** | Wan 2.1/2.2, HunyuanVideo, FLUX.2, Qwen-Image(-Edit), Z-Image, Krea 2 | Open source | CLI trainer; also paired-data training for edit models |
| **OneTrainer** | SD-family, SDXL, FLUX, others | Open source | GUI with captioning and masking |
| **SimpleTuner, diffusion-pipe, Kohya GUI, DaSiWa TrainFlow** | Broad DiT/UNet coverage | Open source | Alternatives |
| **LoRA Dataset Coach, JoyCaption, Qwen3-VL captioners** | Dataset prep/captioning | Community | Prepare palette-consistent sprite datasets |

**Why train?** A pixel-style or character LoRA on a permissive base (klein 4B, Z-Image, Qwen-Image-Edit-2511) is the main way to get consistent sprites for a specific game. Rule from the sources: LoRAs are not portable across model families (a FLUX.1 LoRA does not work on FLUX.2); train on Raw/Base models where offered (Krea 2 Raw → Turbo, klein Base → distilled).

### 11.5 Pose, control and conditioning

| Component | Role | Notes |
|---|---|---|
| **comfyui_controlnet_aux** (Fannovel16) | 64 preprocessors: **DWPose/OpenPose** skeletons, depth (Depth Anything V2), normals, canny, lineart, tile, color palette, etc. | Can output OpenPose-format JSON per frame; DWPose can use ONNX/TorchScript for GPU speed. Use to make skeleton frames for Qwen-Edit pose transfer |
| **OpenPose Editor node** (port) | Hand-edit skeleton keyframes | For designed attack/special poses |
| **Qwen-Image-Edit built-in multi-image input** | Up to three input images (character + pose + background) | Community reports mixed results combining it with classic ControlNets; test before relying on it |

### 11.6 Background removal and segmentation

| Component | License | Notes |
|---|---|---|
| **BiRefNet** | MIT | Best-regarded fully open high-res matting; fine details |
| **BEN2** | MIT | Strong on hair/fine matting |
| **InSPyReNet** (ComfyUI-Inspyrenet-Rembg) | MIT | Fast batch node for video frames |
| **rembg** (Python/CLI, wraps ~18 models) | Code MIT; **default model bria-rmbg is CC BY-NC 4.0** | Always pick an MIT model explicitly |
| **ComfyUI-RMBG** (1038lab; v3.0.0 Jan 2026) | GPL-3.0 (per a fork's listing) | One node pack for RMBG-2.0, BEN/BEN2, BiRefNet, SAM/SAM2/SAM3, GroundingDINO, SDMatte, plus a flicker-free video-matting node (VRMBG) |
| **SAM 3 / 3.1** (Meta) | Meta SAM License, gated | Text-prompted segmentation/tracking; used for separating cosmetic layers in one pipeline |
| **BRIA RMBG-2.0** | Non-commercial | Avoid for shipped games without a license |

**Pixel-art tip:** because the next stage snaps to a grid and binarises alpha, small matting errors are less costly than for photos, but green/magenta key backgrounds (used by pixel-video-sprites) still beat white for frame consistency.

### 11.7 Pixelization, grid recovery and palette tools (the quality-critical stage)

| Component | License / version | What it does | Fit |
|---|---|---|---|
| **proper-pixel-art** (`ppa`, `ppa-web`) | PyPI releases through 1.5.x; Python API/CLI/web UI | Recovers the true grid by edge detection + mesh inference, quantises colours, can snap frame sequences to one shared grid/palette | ★★★ |
| **unfake** (Python + Rust; port of unfake.js by Eugeniy Smirnov) | MIT; v1.0.x | Scale detection (runs-based or edge-aware), Wu quantisation, dominant-colour / median / content-adaptive downscale, jaggy/morph cleanup, alpha binarisation, fixed-palette support, async API. Rust acceleration: ~0.7 s for a 1 MP image vs ~70 s pure Python (author's figures) | ★★★ |
| **PixelOE** (KohakuBlueleaf) | Apache 2.0; v1.0.0 (Sep 2026) | Contrast-aware outline expansion + contrast-based downsampling, modes `center/contrast/k-centroid/bicubic/nearest`; CLI, Python and **ComfyUI node** in the same repo; a Slang GPU backend; classical (no neural network), so deterministic | ★★★ |
| **ComfyUI-Krea2-Pixel-Art-Refiner** (envy-ai) | MIT | One node: OKLab palette selection + grid collapse by most-frequent colour per cell, batch and alpha aware, uses only PyTorch. Built for Krea 2 output at 1024² but usable on any image whose size is divisible by the target grid | ★★★ |
| **ComfyUI-PixelArt-Detector** (dimtoneff) | MIT; 6 nodes | Palette converter with Lospec palettes, palette loader, quantise methods (Image.quantize incl. MAXCOVERAGE, OpenCV k-means, grid pixelate); based on Astropulse's pixeldetector; last updated months ago | ★★ |
| **ixpix** | AGPL v3, browser | Convert AI pixel art to true pixel art + transparency | ★ |
| **Pillow, OpenCV, NumPy, kornia, scikit-learn-style k-means** | Standard | Foundation libraries (PixelOE depends on opencv-python, numpy, pillow, torch, kornia; unfake on OpenCV, Pillow, NumPy) | ★★★ |
| **Lospec palettes** | Community | Source of curated palettes for locking | ★★★ |

**Which to use when (my synthesis, not benchmarked):**
- *Output from an AI model that drew on an uneven fake grid (GPT-style, FLUX, Qwen):* `proper-pixel-art` or `unfake` first (they infer the grid).
- *Output where you control the grid (Krea 2 pixel LoRAs at 1024², SDXL ÷8):* the Krea2 refiner or a plain integer-factor nearest/dominant-colour downscale.
- *Photos/3D renders → pixel art:* PixelOE.
- *Frame sequences:* run the same tool with a **shared palette** (extract once from the anchor sprite) so frames don't drift in colour.

### 11.8 Pixel-native generators and style adapters

| Component | Notes |
|---|---|
| **RD Flow 64** + ComfyUI nodes | Native 64×64 with palette and alpha; non-commercial weights |
| **Krea 2 `k2-pixel32` / `k2-pixel64` LoRAs** (Envy) | Pixel-art LoRAs for Krea 2, designed for 1024×1024 and a grid-collapse post-process; used inside pixel-video-sprites |
| **FLUX.2-klein pixel LoRAs** (Limbicnation, adirik, artificialguybr 9B) | Sprite-oriented 4-step LoRAs |
| **Qwen-Image / Z-Image pixel LoRAs** | See §2.2 |
| **ComfyUI-FL-PixelGen** | Pixel-space diffusion nodes with LoRA training; experimental |

### 11.9 Sprite-animation pipelines (open code you can adapt)

| Project | Core method | Stack | Notes / caveats |
|---|---|---|---|
| **cueqzapper/pixel-video-sprites** (`pvs` CLI + Python API, MIT) | Sprite → key-colour canvas → **Wan 2.2 I2V A14B** (two-stage; speed-up LoRA only on the low-noise stage) → pick frames → **Krea 2 Turbo + k2-pixel img2img (denoise ≈0.4)** → grid refiner with one shared palette → aligned frames, spritesheet, GIF, JSON | ComfyUI ≥0.37, ComfyUI-GGUF, Krea2 refiner, numpy + Pillow | Reported 24 GB GPU; ≈2 min for 6 frames on an RTX 4090. Authors report trying **42 image-model approaches** (per-frame edits, skeletons, SD/SDXL ControlNet, FLUX.2 klein walk LoRA, whole sheets in one image) and found motion flickered; they credit the video model for stability. Limits: tuned for sprites ≤64 px (bigger works with settings), seed-dependent, small wobbles remain. Krea 2 license applies |
| **themessie/comfy-sprite-lab** | Qwen-Image design sheet + Wan 2.2 walk loops → lossless ÷8 downscale → pixel rules; `forge.py` for any animation with a shared palette; pixel fixes as text via `pxl`; exports strips, GIFs, anim JSON, TexturePacker sheet | ComfyUI | 48×64, 4-direction RPG walk |
| **zenith4eva/sprite-studio** | HTML/JS Video → Sheet; picks clean loop, aligns feet | Wan 2.2 (≈4 min for 49 frames on an RTX 5070) | Plain HTML/JS, no build |
| **mortiery/sprite-art-pipeline** | Concept art → Qwen-Image 2.1 stills → Wan 2.2 turns/walks → gait-cycle detection → RPG-Maker-style sheets | ComfyUI + Python | Note Qwen-Image 2.1 license |
| **mor-o/comfyui-2d-character-pipeline** | Image → Wan 2.2 I2V (GGUF + lightx2v) → BiRefNet sheet → SAM3 cosmetic layers | ComfyUI + drivers | Layered, tintable cosmetics |
| **Tidwell32/comfyui-sprite-generator** | Pose-transfer route (§4.1b) | Qwen-Image-Edit-2509 GGUF + Lightning + SDXL pixel LoRA/VAE | Single workflow JSON |
| **TawusGames tutorial** | Character → turnarounds → (3D model) → depth + pose ControlNet sprite sheets | Qwen-Image-Edit 2511, DWPose | Up to ~6 sprites per sheet on 16 GB |
| **unitycoder / blendi-remade sprite-sheet-creator** | Web app for side-scroller/iso sheets | Calls hosted APIs (fal.ai) | Open code, **not** open models |
| **Sprite Studio (Tauri/Svelte desktop)** | Local-first sprite library, 12-frame animations, 20 art directions | Needs an installed Codex/Cursor/Antigravity CLI | Not fully local-model |

### 11.10 Editing, finishing and export

| Component | License | Role |
|---|---|---|
| **Pixelorama** | Open source, built with Godot | Final cleanup, palette locking, onion-skin, tilemaps, sheet export; browser version |
| **LibreSprite** | GPL | Aseprite-style editing; older feature set |
| **PixiEditor** | Open source | Broader 2D editor with node-based/procedural features |
| **Aseprite** | Source-available (paid) | Industry standard; Lua scripting/extension ecosystem; commercial Retro Diffusion extension exists |
| **OpenPacker** (fork of free-tex-packer) | Open source | Atlas/spritesheet packing with trimming and exports for Pixi.js, Phaser, Godot, Cocos2d, CSS |
| **`pxl` text-based pixel format** (used by comfy-sprite-lab) | Project-specific | Fix single pixels "as code" |

### 11.11 Levels, tiles, textures and engines

| Component | Role |
|---|---|
| **Tiled** (TMX/JSON) and **LDtk** (+ `godot-ldtk-importer`) | Tilemaps and entity levels; both free/open |
| **Material Maker** | Procedural PBR/seamless textures; exports for Godot, Unity, Unreal |
| **Godot 4** (set project default texture filter to Nearest), **Phaser**, **Unity** (Point filter, no compression, PPU = sprite size) | Target engines: Godot and Phaser are open source; Unity is proprietary but is the target of the importer snippets in the sources |

### 11.12 Audio stack (summary; details in §7)

| Component | Role |
|---|---|
| **Jfxr, rFXGen, Bfxr/sfxr** | Deterministic retro SFX |
| **Stable Audio 3.0 Small SFX / Small / Medium** (Community License; ComfyUI day-0 support) | AI SFX and music, on-device-capable (459M-param Small models) |
| **ACE-Step 1.5 / XL** (MIT) | Full-song AI music with vocals, covers, repaint |
| **Furnace, hUGETracker, GoatTracker, BambooTracker, Arkos Tracker 2, Schism Tracker** | Authentic chiptune composition |
| **Kokoro 82M (Apache 2.0), Chatterbox, Qwen3-TTS** | Open TTS/voice |

---

## 12. Reference pipeline (Dec 2026) and checklist for comparing your workflow

### Suggested open-source stack (updated with the §11 components)

**Package map in one line:** ComfyUI (+ comfy-cli/MCP for automation) → klein 4B / FLUX 3 Klein / Krea 2 / Z-Image (+ pixel LoRA, trained with ai-toolkit or musubi-tuner) → BiRefNet or BEN2 (via ComfyUI-RMBG or rembg with an MIT model) → `proper-pixel-art` / `unfake` / PixelOE / Krea2 refiner (grid + palette) → Wan 2.2 or Qwen-Image-Edit-2511 + `comfyui_controlnet_aux` (motion) → Pixelorama/Aseprite (finish) → OpenPacker (atlas) → Godot/Unity/Phaser.


**Sprites and props**
1. ComfyUI + FLUX.2 klein 4B + a pixel LoRA (check licenses) → generate many candidates. For native 64×64 on a non-commercial project, RD Flow 64 is an alternative anchor generator.
2. Background removal (BiRefNet node) if transparency isn't clean.
3. `proper-pixel-art` → true grid + palette.
4. Pixelorama (or LibreSprite/Aseprite) → manual fixes, palette lock to a Lospec palette.

**Animation (pick per action, or combine)**
5a. Cycles (walk/idle/run): finished static sprite → Wan 2.2 I2V (via ComfyUI) → one of the sprite-pipeline repos (§4.1) → loop-pick, align, snap to one shared palette.
5b. Designed key poses (attacks, specials): anchor sprite + OpenPose/DWPose skeletons → Qwen-Image-Edit (§4.1b, e.g. Tidwell32 workflow) → background/shadow removal → `proper-pixel-art` (or SDXL pixel LoRA/VAE snap) → nearest-neighbour downscale.
5c. Finish in Pixelorama/LibreSprite: indexed palette, pivot alignment, loop check, export sheet.

**Backgrounds, tiles, textures**
6. Tiles/backgrounds: AI candidate + cleanup (§3) → assemble in Tiled or LDtk.
7. Textures/PBR: Material Maker.

**Audio**
8. SFX: Jfxr/rFXGen for retro style; Stable Audio 3 Small SFX for realistic/organic.
9. Music: ACE-Step 1.5 or Stable Audio 3 for AI; Furnace for authentic chiptune.
10. Voice: Kokoro for lightweight TTS.

### Checklist for your workflow
- [ ] Does it use a *current* base model (FLUX.2 klein / Qwen-Image / Z-Image) rather than SD 1.5/SDXL only?
- [ ] Are base-model **and** LoRA licenses compatible with your release plan?
- [ ] Is there a **true-pixel recovery** step (not just bilinear/nearest downscale)?
- [ ] Is the palette locked and shared across assets and animation frames?
- [ ] Is transparency verified (no fringe pixels)?
- [ ] Is animation handled per-action from one locked reference, with frame alignment?
- [ ] Are tiles checked for seam errors?
- [ ] Is music/SFX generation using a model with commercial-safe weights (not MusicGen)?
- [ ] Is engine import configured for point filtering?
- [ ] Do you keep a log of which model/seed/prompt produced each asset?
- [ ] Is every component's license checked against your revenue and release plan (RD Flow 64, FLUX.1 Dev, FLUX.2 klein 9B, FLUX 3 Klein, Krea 2, Qwen-Image 2.1)?
- [ ] If frames are pixelated individually, is one palette enforced afterwards to stop colour drift?
- [ ] Does the first frame match the last (loop continuity) and is the foot line stable?

---

## 13. Quality and performance guide

*These are reported figures from the sources, mostly vendor or community posts, not my benchmarks. Treat VRAM numbers as approximate and expect them to move with quantisation, resolution and ComfyUI version.*

### 13.1 What drives quality in this pipeline
1. **A single locked anchor sprite** (clean, correct view, key-colour or transparent background). Everything downstream copies it. Describe the character precisely; one team notes the re-draw model will "correct" an under-described character.
2. **True grid and shared palette** (§11.7). Run grid recovery and palette extraction once on the anchor, then reuse the same palette for every frame.
3. **Motion source.** Cycles (walk/idle/run/fly) → video model (Wan 2.2). Designed poses → pose-transfer with Qwen-Image-Edit-2511 or FLUX 3 Klein multi-reference. Often a mix.
4. **Frame stabilisation.** Foot-line/centre alignment and size lock before pixelating (pixel-video-sprites has `--stabilize pos|scale` for this).
5. **Loop selection.** Pick exactly one motion period; verify first/last frame continuity.
6. **Generate several seeds, keep the best.** Several repos say not every seed works.
7. **Human finish** in Pixelorama/Aseprite for orphan pixels and key frames.

### 13.2 Speed and VRAM levers (reported)
| Lever | Effect | Caution |
|---|---|---|
| **4-step Lightning / lightx2v LoRAs** (Qwen-Image-Edit, Wan 2.2) | Large speed-ups | The pixel-video-sprites authors found lightx2v on Wan's high-noise stage **dampens motion** (legs only shuffle); they leave it off that stage |
| **GGUF quantisation** (ComfyUI-GGUF) | Fits Wan A14B / Qwen-Edit on 16–24 GB cards | Small quality loss; Tidwell32 uses Q3_K_M |
| **FP8 / NVFP4** (FLUX.2 klein per BFL: FP8 up to 1.6× faster and ~40% less VRAM; NVFP4 up to 2.7× faster and ~55% less, on RTX 5080/5090) | Faster, lighter | Hardware-specific |
| **Nunchaku SVDQuant INT4/FP4** (Qwen-Image-Edit-2511 variants) | 2×–11× reference-edit speed-ups claimed by the repackager | Third-party repack; verify quality on sprites |
| **Distilled models** (klein 4-step, Z-Image Turbo 8-step, Krea 2 Turbo 8-step) | Seconds per image | Train LoRAs on Base/Raw, run on distilled |
| **Batching 6 frames per ComfyUI job** | pixel-video-sprites cut total time from ≈4.5 min to ≈2–3 min for 6–12 frames | Needs VRAM for the batch |
| **Smaller video resolution (384² for ≤64 px sprites)** | Faster Wan | Sprite must be nearest-upscaled onto a key-colour canvas |
| **Sage/Tea attention, offloading** (video models) | 1.5–2× in some cases | Setup complexity |

### 13.3 Hardware tiers (my synthesis from reported requirements)
| GPU memory | What is realistic |
|---|---|
| **2–8 GB** | RD Flow 64 (≈0.8 GB reported); klein 4B / FLUX 3 Klein INT8 / Z-Image FP8 stills; Wan 2.2 TI2V-5B with offloading (reported ≈8 GB, but one pixel pipeline found the 5B model redesigned the character and froze poses) |
| **12–16 GB** | Krea 2 Turbo (≈16 GB at 8-bit), Z-Image Turbo, Qwen-Edit GGUF/Nunchaku, Wan 2.2 A14B FP8 with offloading (estimate), LoRA training with quantisation/offload |
| **24 GB (RTX 3090/4090 class)** | Full pixel-video-sprites chain (Wan 2.2 A14B + Krea 2); LoRA training for FLUX/Qwen with offload; the reference hardware in most repos |
| **32 GB+ (RTX 5090)** | LTX-2.5 and larger batches; faster everything |
| **Mac** | RD Flow 64 MLX port; Wan 2.2 and LTX via mlx-video (estimates) |

### 13.4 Common pitfalls recorded in the sources
- Sorting frames as strings (`v_0, v_1, v_10 … v_2`) silently shuffles clips; sort numerically.
- White backgrounds with white characters lose limbs; use a key colour (green/magenta/blue).
- Frame-by-frame image-model generation flickers; video or strict reference conditioning is steadier.
- Shrinking video frames directly gives mush; re-draw at low denoise on a pixel LoRA, then collapse to the grid.
- Palette drift between frames if each frame is quantised independently.
- Per-frame img2img "pixelation" (SDXL LoRA + VAE) can alter identity if denoise is too high.

---

## 14. Key sources

- Black Forest Labs, FLUX.2 [klein] announcement and GitHub wiki (licenses: 4B Apache 2.0, 9B non-commercial)
- Hugging Face model cards: `Limbicnation/pixel-art-lora`, `artificialguybr/PIXELART-REDMOND-FLUXKLEIN9B`, `prithivMLmods/Qwen-Image-2512-Pixel-Art-LoRA`, `ethanzxv/Sharm-QwenImage2.1-PixelArt-V2-20261130`, `nerijs/pixel-art-xl`
- `proper-pixel-art` on PyPI and GitHub (KennethJAllen)
- DEV Community: "How to Tame Your AI Pixel Art"
- GitHub: `zenith4eva/sprite-studio`, `themessie/comfy-sprite-lab`, `mortiery/sprite-art-pipeline`, `cueqzapper/pixel-video-sprites`, `mor-o/comfyui-2d-character-pipeline`
- GitHub Blog: "Beyond the engine: 10 open source projects shaping how games actually get made" (Pixelorama, Material Maker, LDtk, Tiled)
- Lospec software directories (pixel art, chiptune); AlternativeTo listings (Aseprite/Pixelorama/Jfxr alternatives)
- Stability AI, "Meet Stable Audio 3.0" (20 May 2026); TechCrunch and eWEEK coverage; arXiv 2605.17991
- Black Forest Labs release notes and coverage of FLUX 3 Image Klein (VentureBeat, eesel, eugfa briefing, flux3klein.org FAQ); Wikipedia Flux article
- Krea 2: krea-ai/krea-2 GitHub, ComfyUI docs, ComfyUI-Wiki, `envy-ai/ComfyUI-Krea2-Pixel-Art-Refiner`, Civitai `Krea 2 Pixel Art`
- `cueqzapper/pixel-video-sprites` README (full text); `KohakuBlueleaf/PixelOE` (PyPI/GitHub releases); `unfake` on PyPI; `dimtoneff/ComfyUI-PixelArt-Detector`
- ComfyUI-RMBG (1038lab), rembg, BiRefNet/BEN2 comparisons (invideo, Bria, runflow); `Fannovel16/comfyui_controlnet_aux`
- Video model comparisons (fuser, thundercompute, builderai, vdf.ai, videodubber); Qwen-Image-Edit-2511 model card (Apache 2.0); Qwen-Image 2.1 license discussion
- Training tools: ostris ai-toolkit guides, TechTactician and andrewaltimit LoRA guides, musubi-tuner; Comfy-Org comfy-cli / comfy-mcp docs and org repo list; OpenPacker repo
- Retro Diffusion: `rd-flow-64` GitHub repo, Hugging Face model card/LICENSE.md, and technical report (Nov 2026)
- GitHub: `Tidwell32/comfyui-sprite-generator`; TawusGames ComfyUI sprite tutorial (itch.io); ComfyUI docs for Qwen-Image-Edit; Hugging Face/Reddit-style discussion on Qwen-Edit + OpenPose
- ACE-Step 1.5 GitHub / Hugging Face model card
- DataCamp, "Top 10 Open Source AI Audio Models in 2026"; Boppy AI and Cinevva roundups (secondary)
- ai-game.dev, "AI Sprite and Pixel Art Generator: What Works in 2026" (vendor blog; used for problem framing and cleanup checklist)
