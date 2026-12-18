# Pipeline Stages

> One pass of `sdga run` is eight stages. Each stage has a single responsibility, a defined
> input and output, and a failure behaviour. Stages 1–2 and 4–6 need no backend and no GPU.

```mermaid
flowchart LR
  doctor["0 doctor"] --> plan["1 plan"] --> resolve["2 resolve"] --> submit["3 submit and collect"] --> post["4 postprocess"] --> gate["5 gate"] --> review["6 review"] --> publish["7 publish"] --> adapt["8 adapt"]
  submit -. resume .-> plan
```

---

## 0. doctor

**In:** config, recipes. **Out:** `BackendProfile` + a report. **Fails when:** a recipe requires a
node or model the backend does not have.

Runs `probe()`: `GET /object_info`, `GET /system_stats`. Produces:

- node presence per recipe (`object_info[cls]` exists)
- model presence per loader — combo inputs enumerate on-disk options, so
  `"sd_v1-5.safetensors" in object_info["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]`
- flagged nodes (`deprecated`, `experimental`)
- input-shape drift: every `${expr}` in the graph must resolve to a path that still exists in
  `object_info[cls].input.required` or `.optional`
- VRAM, ComfyUI version, torch version

Output is one table plus a `profile_hash`. `doctor` is also the first thing CI runs against a
recorded profile fixture, so a recipe that silently depends on a renamed node fails the build.

---

## 1. plan

**In:** `assets/*.yaml`, `sdga.toml`, palette, references. **Out:** `[GenerationRequest]`.

Steps, in this exact order (order matters for cache stability and prompt reproducibility):

1. **Load and validate specs.** Unknown keys error. Ids unique. `depends_on` acyclic. Every
   referenced file exists.
2. **Assemble prompts.** `", ".join(positive_anchors) + ", " + spec.prompt`. Anchors always
   precede the subject — that is the convention the LoRA was trained under. Negative is either
   the spec's full override or `", ".join(negative_anchors)`. Never string-concatenate a
   negative onto the default; override is all-or-nothing.
3. **Resolve size.** `size` is final pixels; the backend render size is
   `generation_size` for `concept`/`terrain_tile`/`ui_element`, and
   `cell * frames_scaling` for sheets. Assert $\text{final} \bmod \text{grid} = 0$.
4. **Derive the seed.** `derived`: `int.from_bytes(sha256(f"{asset_id}|{style_hash}|{candidate_index}").digest()[:4], "big")`.
   This makes the seed a pure function of identity, so adding an unrelated asset never changes
   an existing asset's output. `random` seeds are generated once and stored in `plan.json`.
5. **Resolve references by role.** Content-hash each file. De-duplicate identical bytes across
   assets so the same palette/pose uploads once.
6. **Bind the recipe.** Load recipe + graph, bind `${slots}`, validate node links, assert the
   `output_node` exists and is an output node.
7. **Compute `request_hash`.** Canonical JSON (sorted keys, no whitespace) over the body minus
   volatile fields.
8. **Write `plan.json`** (also printed by `--dry-run`).

`plan` is deterministic and side-effect-free: same inputs, byte-identical `plan.json`. That
property is what makes cache hits, regression diffs, and `--dry-run` review possible.

---

## 2. resolve (cache)

**In:** requests. **Out:** requests partitioned into `hits` (artifact already on disk) and
`misses`.

A hit requires **all** of:

- `request_hash` present in the cache index
- `profile_hash` equal to the current one
- the cached file's `sha256` still matches the index (catches hand-edited artifacts)

On a hit, copy (or hard-link) the raw artifact into the new run and mark `cached: true`. No
backend call. `--force` ignores the cache; `--no-cache` neither reads nor writes it.

Cache is a flat directory + a JSON index. It must be safe to delete at any time.

Only **raw** artifacts are cached; postprocess and gates re-run on every hit, so a changed
chain or threshold is re-evaluated instead of being served stale, and a hit is byte-identical to
a fresh generation. The index stores the file's `sha256`, so a hand-edited artifact is a miss.

---

## 3. submit / collect

**In:** requests. **Out:** raw artifacts + terminal status per job.

### Submission

```
POST /prompt  { "prompt": <bound graph>, "client_id": <stable per-process uuid>,
                "prompt_id": <request-derived uuid5> }
→ 200 { "prompt_id", "number", "node_errors" }
→ 400 { "error", "node_errors" }        ← graph bug; never retried
```

`prompt_id` is supplied by us, derived as `uuid5(NAMESPACE, request_hash)`. ComfyUI honours a
caller-supplied id (`prompt_id = json_data.get("prompt_id", uuid4())`), which gives us:

- **idempotency** — re-submitting after a crash reuses the same history entry
- **correlation** — a job is traceable across process restarts and log files
- **resume** — `sdga run --resume` re-reads run.json, and for any job in `submitting`/`running`
  asks `GET /history/<prompt_id>` first; if it completed, fetch instead of regenerating

### Progress

`GET /history/<prompt_id>` is polled at `poll_interval_s` as the source of truth. The WebSocket
(`/ws?clientId=…`) is used only for responsive progress and early error detection.

Events that must be handled:

| Event | Handling |
|---|---|
| `executing {node, prompt_id}` | update progress; `node == null` **and** matching prompt_id ⇒ terminal |
| `executed {node, output}` | note node outputs (partial results) |
| `execution_error {node_id, node_type, exception_message}` | terminal failure, recorded verbatim |
| `progress` | progress only |
| binary frame | **ignore** — these are preview JPEGs; a naive `json.loads(recv())` crashes here |
| disconnect | fall back to polling; never assume failure |

Polling-only operation must work with the WebSocket disabled. Treat the socket as an
optimisation, not a requirement.

### Collection

- Take the artifact from `history[prompt_id]["outputs"][output_node]["images"][0]` — the recipe
  declares which node, so batches and multiple savers cannot be confused.
- `GET /view?filename=&subfolder=&type=output` → write to `runs/<id>/raw/<asset-slug>.png`.
- Hash it, record dimensions, and verify it is a decodable image **before** post-processing.
- If the declared output node produced nothing, fail the job with `bad_output`.

### Ordering and concurrency

`max_concurrency` defaults to 1. With one GPU, submitting two jobs at once does not make either
faster and does make OOM more likely. Concurrency > 1 is supported (each job is independent) but
must be an explicit opt-in.

---

## 4. postprocess

**In:** raw artifact. **Out:** postprocessed artifact(s). Pure functions, declared as an ordered
chain per asset kind. Every op is independently testable with a fixture and a golden output.

| Op | Algorithm | Notes |
|---|---|---|
| `grid_recover` | fit edge periodicity per axis, recover the origin, take the dominant RGBA value per source cell | **Opt-in true recovery.** Handles non-integer fake pixels; one grid and palette for the whole sheet. See [True Grid Recovery](12-grid-recovery.md) |
| `downscale_box` | `Image.resize(target, BOX)` | **Default fallback.** Averages the render before snapping; assumes an integer target grid |
| `downscale_nearest` | `Image.resize(target, NEAREST)` | Only when the render is already grid-aligned and hard-edged |
| `palette_snap` | nearest palette colour in OKLab, per unique RGB, via LUT; alpha preserved; un-premultiply first if source is premultiplied | The colour lock. See §4.1 |
| `alpha_hard` | $\alpha' = 255$ if $\alpha \ge 128$, else $0$ | Pixel art has binary alpha; removes fringe |
| `alpha_trim` | crop to `alpha > 0` bbox | Before centring |
| `center_anchor` | translate so that the bbox's `(center_x, bottom)` lands on the cell's `(center_x, bottom - 1)`, or `center` mode | `feet` default for characters — see §4.2 |
| `frame_grid` | split by declared `layout.cols/rows`; assert $W_{\text{sheet}} = \text{cols} \cdot w_{\text{cell}}$ | Never infer cols from width |
| `ninepatch_mirror` | mirror left→right, top→bottom | Guarantees symmetry; compute and record margins |
| `tile_offset_blend` | roll by `(w/2, h/2)`, crossfade a `band` px seam with smoothstep | Seamless fallback without circular sampling |
| `tile_mirror` | 2×2 mirror | Always seamless, obviously symmetric; use only for organic textures |
| `depth_to_normal` | blur $\sigma = 1$ → Sobel gradients → $n = \operatorname{normalize}([-g_x s,\ -g_y s,\ 1])$ → $\mathbf{rgb} = 0.5n + 0.5$ | Depth ≠ normal. See §4.3 |
| `pad_to_grid` | pad/crop to a multiple of `grid`, anchored per kind | Prevents 31×32 assets |
| `despeckle` | remove isolated pixels whose 4-neighbours all differ, below `min_area` | Optional; off by default |
| `bg_remove` | flood-fill the most common border colour away from the edges, within `bg_tolerance` (24) | Optional authoring cleanup; off by default. It does not cut a background the prompt asked to make transparent |

Chains per kind (defaults, overridable in spec):

```yaml
concept:        [downscale_box, alpha_hard, despeckle, pad_to_grid]
terrain_tile:   [downscale_box, palette_snap, alpha_hard, pad_to_grid]
sprite_sheet:   [frame_grid, alpha_hard, alpha_trim, center_anchor, palette_snap, pad_to_grid]
ui_element:     [downscale_box, palette_snap, alpha_hard, ninepatch_mirror]
icon:           [downscale_box, palette_snap, alpha_hard, center_anchor]
normal_map:     [downscale_box, depth_to_normal, pad_to_grid]
```

!!! note "2026 addendum: recovery is now a real op, not a filter choice"
    `downscale_box` is deterministic and remains the fallback, but it assumes the target grid and
    averages the source into it. `grid_recover` does the recovery: it fits a possibly non-integer
    period, recovers the origin, and takes one colour per cell before `palette_snap`. It is opt-in
    per recipe, records its inferred facts in `run.json`, and has a `grid_consistency` gate for
    frame sequences. See [True Grid Recovery](12-grid-recovery.md).

### 4.1 Palette snapping, precisely

1. Load the palette from `.gpl` or `.png`. Palettes are data files with a content hash; the hash
   goes into the manifest so a consumer can prove which palette was enforced.
2. Convert palette and image to OKLab (sRGB → linear → LMS → OKLab). Nearest-neighbour in OKLab
   matches perceived distance far better than RGB, and avoids the classic "dark green snaps to
   black" failure.
3. Build a LUT over the **unique** colours in the image (after downscale: typically < 600).
4. Write back, preserving alpha exactly. Do not composite against white — that creates halos on
   transparent edges.
5. Idempotent by construction: snapping a snapped image is a no-op. Assert this in a test.

The palette itself is chosen once, by hand: `sdga palette extract` samples an authored image into
a `.gpl`/`.png`, a human reviews it, and the result is committed. Extraction is **not** an op and
never runs per asset — a palette derived per image is the opposite of a lock, and would let each
asset drift onto its own colours.

### 4.2 Why `feet` anchoring, not bbox centring

The source guide centres each frame by its bounding-box midpoint. For a walk cycle that makes the
character *bob*: the bbox grows when legs are apart and shrinks when together, so the midpoint
moves even though the character did not. Anchoring `(center_x, bottom)` to a fixed line keeps the
ground contact stable. `center` remains available for icons and objects with no feet.

Guard: if the bbox is empty, the frame is all-transparent — that is an error, not a silent skip
(the source script `continue`s, producing a frame that silently holds the previous pose).

### 4.3 Depth → normal, precisely

A depth map is a height field; a normal map is its gradient, re-encoded. Skia/Godot 2D expect:

$$
\begin{aligned}
h &= \operatorname{blur}(\text{depth},\, \sigma = 1) \in [0, 1] \\
g_x &= \operatorname{sobel}_x(h), \qquad g_y = \operatorname{sobel}_y(h) \\
n &= \operatorname{normalize}\big([-g_x \cdot \text{strength},\ -g_y \cdot \text{strength},\ 1.0]\big) \\
\text{out} &= (n \cdot 0.5 + 0.5) \cdot 255
\end{aligned}
$$

Encoding a depth map as a normal texture (what the source guide's workflow does) makes every
pixel point almost straight at the camera — lighting will look flat and wrong. `flip_g` is exposed
because Godot's 2D normal convention differs from the OpenGL convention used by most generators;
verify once with a `normal_sphere` fixture and then trust the flag.

---

## 5. gate

**In:** postprocessed artifact + spec. **Out:** `[GateResult]`. Deterministic; no backend.

| Gate | Check | Default |
|---|---|---|
| `dimensions_exact` | $w = w_{\text{spec}},\ h = h_{\text{spec}}$ (per cell for sheets) | error |
| `grid_divisible` | $w \bmod g = 0$ and $h \bmod g = 0$ | error |
| `frame_count` | $\lvert F \rvert = N_{\text{spec}}$; sheet dims match `layout` | error |
| `frames_aligned` | anchor y-coordinate within $\pm 1$ px across frames | error |
| `grid_consistency` | every frame re-infers the same fake-pixel scale; spread $\max_i s_i - \min_i s_i \le \tau_{\text{grid}}$. Skips when the raw source is missing, the asset is a single frame, or fewer than two frames show a grid | error |
| `palette_conformance` | $\mathrm{unique\_rgb} \subseteq P$; value = count | error |
| `max_unique_colors` | $\lvert \mathrm{unique\_rgb} \rvert \le T$ | error |
| `alpha_required` | alpha channel exists; $\operatorname{mean}(\alpha = 0) > 0.05$ | error |
| `binary_alpha` | every $\alpha \in \{0, 255\}$ (after `alpha_hard`) | error |
| `seamless_tile` | $\mathrm{edge\_diff} / \mathrm{interior\_diff} \le r$. $\mathrm{edge\_diff} = \operatorname{mean}\lvert I[:,0]-I[:,-1]\rvert + \operatorname{mean}\lvert I[0,:]-I[-1,:]\rvert$; $\mathrm{interior\_diff}$ = same measure on randomly sampled interior adjacent lines | error, 1.5 |
| `symmetry_9patch` | margins declared and $L + R < W$, $T + B < H$; $I = \operatorname{mirror}(I)$ bitwise unless `ninepatch.mirror: false` | error |
| `normal_map_valid` | mean encoded z > 0.5; $\lvert \lVert 2\,\mathbf{rgb} - \mathbf{1} \rVert - 1 \rvert < 0.05$ for >99% of pixels; no zero pixels | error |
| `aa_suspect` | fraction of pixel pairs with $0 < \Delta < 3$ (near-identical neighbours indicating anti-aliasing) above 0.15 | warn |
| `audio_peak` | $\lvert \text{peak\_dbfs} - t \rvert \le 0.5$ | error |
| `audio_loop_seam` | $\lvert x_{N-1} - x_0 \rvert \le 3 \cdot \operatorname{median}(\lvert \Delta x \rvert)$; the wrap-window level drop is reported as `level_drop_db` but does not fail, because a rest at the seam and a fade-out are identical by level | error |
| `audio_clip` | $\#\{\lvert x \rvert \ge 1.0\} = 0$ | error |
| `duration_exact` | $d$ within $\Delta t = \text{duration\_tolerance\_ms}$ of $d_{\text{target}}$, which is `duration_s` (SFX) or `music.target_s` (music track); skipped when none is declared | error |
| `beat_alignment` | $N$ within 1 sample of $\frac{\text{bars} \cdot \text{beats} \cdot 60}{\text{bpm}} \cdot f_s$ | error |

Gates never repair. If `palette_conformance` fails it means `palette_snap` was skipped or a
non-sRGB profile slipped through — fix the chain, not the gate.

`warn` results are recorded and do not block publishing. `error` results mark the job `rejected`
and exclude the asset from the pack.

---

## 6. review

**In:** gated assets. **Out:** `approved | rejected | superseded` per asset.

Machine gates cannot judge "does this look like the character". Review is the human gate:

- `sdga review` writes to `run.json` (append-only history of decisions, not a mutable field)
- a `review.html` contact sheet is generated per run, with reference and result side by side
- `require_review = true` means unpublished-but-approved-nothing is the default state — publishing
  is an explicit act

For agent-driven workflows, review is where a human clicks; everything before it is automatable.

---

## 7. publish

**In:** approved assets from one or more runs. **Out:** `packs/<pack_id>/`.

1. Refuse if two assets share an id.
2. Copy files to `assets/<namespace>/<name>[_role].<ext>`. Roles: `albedo`, `normal`, `mask`,
   `loop`, `melody`.
3. Write `pack.json` with sorted assets, computed checks, provenance.
4. Write `MANIFEST.sha256` and `LICENSES.md` (palette + model + font licenses).
5. Packs are immutable: `publish` always creates a new `pack_id` from `id_template`.

Publishing is the only operation that produces something an engine reads. Nothing else in the
pipeline writes outside `runs/` and `.sdga/`.

---

## 8. adapt (optional)

`sdga adapt --engine godot --pack <pack>` reads a pack and writes engine data to
`adapters/<pack_id>/godot/` (or `--out DIR`):

- `godot_import.json` — per file import settings: `filter=false`, `mipmaps=false`, lossless
  compression for pixel kinds and VRAM compression for concepts; WAV files get `loop_mode`,
  loop points in seconds and frames, and the music loop is forward-only.
- `ninepatch.json` — `NinePatchRect` margins as `left`, `top`, `right`, `bottom`. The pack
  measures each edge independently; older packs that stored `[horizontal, vertical]` are
  expanded by applying each value to both sides.
- `sprite_frames.json` — an `AnimatedSprite2D` `SpriteFrames` descriptor: frame size, grid, and
  one animation per authored clip. A clip is `{start, count}` or
  `{start, count, fps, loop, ping_pong}`; ping-pong appends the reverse sequence without
  repeating either endpoint, and a clip without `fps` inherits `--fps` (default 8). A sheet
  without clips gets a single `default` animation over every frame.
- `audio_buses.json` — the bus from `engine.audio.bus` for each audio asset, the buses used, and
  each track's loop in seconds.
- `manifest.json` — a sha256 of every artifact above, so two runs can be diffed byte-for-byte.

It does **not** write `.tscn`/`.tres` files, does not require Godot, and is off unless invoked;
the output is deterministic JSON. `examples/godot/` contains an optional runtime consumer; it
is not part of the generator or its CI gate. A malformed `engine` hint is an error with a
remedy, never a guessed default: an adapter that silently omits a margins block ships a subtly
broken UI.

An asymmetric frame is opt-in: `ninepatch: {mirror: false}` removes `ninepatch_mirror` from the
chain for that asset, and `symmetry_9patch` then grades only the margin geometry. The default
stays mirrored, because mirroring is what makes an arbitrary frame stretch safely.

---

## 9. Resume, retries, and idempotency

| Situation | Behaviour |
|---|---|
| Process killed mid-run | `run.json` retains job states; `--resume` re-plans, reuses cache hits, and for in-flight jobs checks `/history/<prompt_id>` before re-submitting |
| Backend down at start | Fail before submitting anything (stage 0) |
| Backend dies mid-run | Jobs in `running` become `timeout`; retried per `retry.attempts` |
| OOM | One retry with concurrency forced to 1, then `failed` with a printed remedy |
| Repeat invocation, nothing changed | All hits; no backend calls; pack is byte-identical |
| Same asset, different candidate count | Different seeds for indices ≥ old count; earlier candidates are cache hits |

Byte-identical republish is a testable property and a CI check: run the fake backend twice, diff
the two `pack.json` files with `created`/`pack_id` excluded.

---

## 10. The audio path

Same eight stages, different backend and ops. MIDI input accepts both PPQ and SMPTE header
timing (SMPTE ticks are converted through seconds at the file tempo), and WAV input accepts
unsigned 8-bit and signed 16-bit PCM. Output is always 16-bit PCM at the project rate.
Two sub-pipelines:

**SFX (one-shot)**

```
plan: prompt + duration + sample rate
→ backend: audiogen ← optional, local model
→ postprocess: trim_silence, loudness_normalize(-3 dBFS), fade_edges(5 ms)
→ gates: audio_peak, audio_clip, duration_exact
```

**Music (leitmotif-derived)**

```
1. leitmotif/*.mid  ── transform ──► per-track MIDI (scale, tempo, fragment, transpose)
2. MIDI ── synth or fluidsynth ──► melody WAV  (deterministic, no AI)
3. track prompt ── bed backend ──► backing texture  (texture | ace-step | musicgen; never a lead)
4. melody WAV + bed ── mix at bed_gain_db ──► full track   ← authored melody is sample-exact
5. loop_crossfade to bar-aligned length
6. gates: beat_alignment, audio_loop_seam, audio_peak, audio_clip
```

Step 4 is the important deviation from the source guide: the melody is **mixed in**, not
conditioned for. If the bed's rate differs, only the bed is resampled before the mix. See [05-gap-analysis.md](05-gap-analysis.md#f-music-pipeline-specifically). This is what makes "one
leitmotif across every track" a guarantee instead of a hope.

A bed is a texture, not a second tune: its request carries the track prompt with a negative
prompt that forbids a lead melody, it is fitted to the same `render_s` as the melody, and it is
mixed at a fixed gain. `[audio] bed` chooses where it comes from:

- `none` — the melody alone. The default, and a real choice rather than a gap.
- `texture` — offline and deterministic (sustained chord voices and a filtered noise wash).
  This is what runs in CI, so the bed path is gated without a GPU or a model.
- `ace-step` — a local ACE-Step 1.5 service over HTTP, with the same contract as `musicgen`.
  Its weights are MIT, so a pack built on it may ship; this is the provider proposed in
  [Audio provider decision](16-audio-provider-decision.md).
- `musicgen` — a local MusicGen service over HTTP. Its released weights are non-commercial, so
  `sdga publish` refuses a pack that used this bed unless it is a `--prototype` pack. The
  pipeline never imports torch, so the model lives behind a service; the contract is
  deliberately small:

  ```
  GET  {bed_url}/health   -> {"model": "...", "sample_rate": 32000}
  POST {bed_url}/generate -> WAV bytes (audio/wav), given
       {"prompt", "negative_prompt", "duration_s", "sample_rate", "seed"}
  ```

  A missing service or a non-WAV response is a named failure, never a silent fall-through to a
  melody-only track. The service is asked for its native `sample_rate`; a returned bed at a
  different rate is resampled to `[audio] sample_rate` with a band-limited windowed-sinc kernel,
  so a 32 kHz model works in a 44.1 kHz project. The melody is never resampled.

  `tools/musicgen_server.py` is the reference implementation of that contract (torch and the
  weights are installed separately; `sdga` itself never imports them):

  ```
  python -m venv .venv-musicgen
  .venv-musicgen/Scripts/activate        # or: source .venv-musicgen/bin/activate
  pip install torch --index-url https://download.pytorch.org/whl/cu126   # CPU: plain torch
  pip install transformers numpy
  python tools/musicgen_server.py --model facebook/musicgen-small --port 8765
  ```

  It asks MusicGen for $\lceil 50 \cdot \text{duration\_s} \rceil + 2$ tokens and lets the pipeline cut the excess,
  so a short render is never padded with silence at the loop seam. Stock MusicGen has no
  negative conditioning, so the server folds the negative prompt into the text as `Avoid: ...`;
  the authored melody is mixed in afterwards regardless, so the leitmotif is still guaranteed.

  For the commercial provider, `tools/ace_step_server.py` is the reference shim. ACE-Step 1.5
  runs its own API server (`uv run acestep-api`, port 8001) with an asynchronous job flow, so
  the shim translates sdga's two endpoints into that flow and imports no torch:

  ```
  uv run acestep-api --host 127.0.0.1 --port 8001      # or: python acestep/api_server.py
  python tools/ace_step_server.py --url http://127.0.0.1:8001 --port 8765
  ```

  It asks for an instrumental track (`lyrics` set to `[Instrumental]`), one WAV variation with a
  fixed seed, and keeps `thinking` off so no lyrics or caption are added. `/health` answers
  `{"model": "ace-step-1-5", "sample_rate": 48000}` by default and `503` when ACE-Step is not
  reachable; `--sample-rate` changes the reported rate. `/generate` answers `400` for an invalid
  request, `409` when the requested `sample_rate` differs from that rate, and `502` when
  ACE-Step fails. The shim was tested against a stub ACE-Step server, not real weights; the
  one-session manual check is in
  [Audio provider decision](16-audio-provider-decision.md#check-the-shim-by-hand).

!!! warning "MusicGen is a prototype backend"
    The MusicGen code is MIT, but the released weights are CC-BY-NC-4.0. A bed generated by this
    backend must not ship in a commercial game. ACE-Step 1.5 (MIT) has a client and a reference
    shim; Stable Audio 3 below its Community Licence threshold has no client yet.
    See [the model register](09-model-register.md) and [licensing](licensing.md).

The bed is the cached raw artifact, because it is the model-produced half. On a hit the
deterministic melody is re-rendered and re-mixed with the cached bed, so a change to the mix or
the postprocess is re-evaluated rather than served from cache.

Loop length must satisfy

$$
d = \frac{\text{bars} \cdot \text{beats\_per\_bar} \cdot 60}{\text{bpm}}
$$

and the loop op shortens the file by the crossfade length, so the plan must solve for
$L = \text{target} + \text{fade}$.

---

## 11. Determinism, honestly

What is guaranteed:

- `plan.json` is byte-identical for identical inputs.
- Postprocess and gates are deterministic across machines.
- Same seed + same graph + same model files + same backend version ⇒ same output **on the same
  GPU and driver**. Across hardware, sampler kernels differ and outputs drift.
- Cache keys include `profile_hash`, so a driver/model change invalidates rather than silently
  mixing.

Do not claim more than this. `run.json` records the profile precisely so that "reproducible" is
always qualified by "on this profile".
