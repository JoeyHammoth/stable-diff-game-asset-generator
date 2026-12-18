# Pipeline stages

One pass of `sdga run` is eight stages. Each stage has one responsibility, a declared input and
output, and a failure behaviour. Stages 1–2 and 4–6 need no backend and no GPU.

**Canonical:** [Pipeline stages](https://joeyhammoth.github.io/stable-diff-game-asset-generator/04-pipeline-stages/) ·
[True grid recovery](https://joeyhammoth.github.io/stable-diff-game-asset-generator/12-grid-recovery/)

```mermaid
flowchart LR
  doctor["0 doctor"] --> plan["1 plan"] --> resolve["2 resolve"] --> submit["3 submit and collect"] --> post["4 postprocess"] --> gate["5 gate"] --> review["6 review"] --> publish["7 publish"] --> adapt["8 adapt"]
  submit -. resume .-> plan
```

## Stages at a glance

| Stage | In | Out | Needs backend? |
|---|---|---|---|
| 0 doctor | config, recipes | capability profile and `profile_hash` | yes |
| 1 plan | asset specs, palette, references | `[GenerationRequest]` and `plan.json` | no |
| 2 resolve | requests | cache hits and misses | no |
| 3 submit / collect | requests | raw artifacts and terminal job state | yes |
| 4 postprocess | raw artifact | postprocessed image or audio | no |
| 5 gate | artifact and spec | `[GateResult]` | no |
| 6 review | gated assets | recorded human decision | no |
| 7 publish | approved assets | immutable `packs/<pack_id>/` | no |
| 8 adapt | a pack | optional engine data, e.g. Godot JSON | no |

## Postprocess chains

Every op is a pure function with a fixture and golden output. Default chains per asset kind:

```yaml
concept:        [downscale_box, alpha_hard, despeckle, pad_to_grid]
terrain_tile:   [downscale_box, palette_snap, alpha_hard, pad_to_grid]
sprite_sheet:   [frame_grid, alpha_hard, alpha_trim, center_anchor, palette_snap, pad_to_grid]
ui_element:     [downscale_box, palette_snap, alpha_hard, ninepatch_mirror]
icon:           [downscale_box, palette_snap, alpha_hard, center_anchor]
normal_map:     [downscale_box, depth_to_normal, pad_to_grid]
```

`grid_recover` is the opt-in true recovery op for non-integer fake-pixel grids. It runs once on the
whole sheet, before `palette_snap`, so every frame shares one inferred grid and one palette.
`downscale_box` stays the fallback.

## Gate formulas

Gates never repair. An `error` rejects the job; a `warn` is recorded and does not block publishing.

| Gate | Check | Default |
|---|---|---|
| `dimensions_exact` | $w = w_{\text{spec}},\ h = h_{\text{spec}}$ (per cell for sheets) | error |
| `grid_divisible` | $w \bmod g = 0$ and $h \bmod g = 0$ | error |
| `frame_count` | $\lvert F \rvert = N_{\text{spec}}$ | error |
| `frames_aligned` | anchor y-coordinate within $\pm 1$ px across frames | error |
| `grid_consistency` | $\max_i s_i - \min_i s_i \le \tau_{\text{grid}}$ across frame scales | error |
| `palette_conformance` | $\mathrm{unique\_rgb} \subseteq P$ | error |
| `max_unique_colors` | $\lvert \mathrm{unique\_rgb} \rvert \le T$ | error |
| `alpha_required` | $\operatorname{mean}(\alpha = 0) > 0.05$ | error |
| `binary_alpha` | every $\alpha \in \{0, 255\}$ | error |
| `seamless_tile` | $\mathrm{edge\_diff} / \mathrm{interior\_diff} \le r$ | error, 1.5 |
| `symmetry_9patch` | $L + R < W$ and $T + B < H$; $I = \operatorname{mirror}(I)$ | error |
| `normal_map_valid` | mean encoded z $> 0.5$; $\lvert \lVert 2\,\mathbf{rgb} - \mathbf{1} \rVert - 1 \rvert < 0.05$ for >99% of pixels | error |
| `aa_suspect` | fraction of adjacent pairs with $0 < \Delta < 3$ above 0.15 | warn |
| `audio_peak` | $\lvert \text{peak\_dbfs} - t \rvert \le 0.5$ | error |
| `audio_loop_seam` | $\lvert x_{N-1} - x_0 \rvert \le 3 \cdot \operatorname{median}(\lvert \Delta x \rvert)$ | error |
| `audio_clip` | $\#\{\lvert x \rvert \ge 1.0\} = 0$ | error |
| `duration_exact` | $\lvert d - d_{\text{target}} \rvert \le \Delta t$ | error |
| `beat_alignment` | sample count within 1 of the bar length | error |

The seam check compares the wrap-around edge with interior edges:

$$
\mathrm{edge\_diff} = \operatorname{mean}\lvert I[:,0] - I[:,-1]\rvert + \operatorname{mean}\lvert I[0,:] - I[-1,:]\rvert
$$

and `interior_diff` is the same measure on randomly sampled interior adjacent lines.

The beat check compares the sample count $N$ with the declared bar length, where $f_s$ is the
sample rate:

$$
N \approx \frac{\text{bars} \cdot \text{beats} \cdot 60}{\text{bpm}} \cdot f_s
$$

## Audio loop length

The authored leitmotif melody is mixed with the model bed at a fixed gain; the melody is never
resampled. The track length must satisfy

$$
d = \frac{\text{bars} \cdot \text{beats\_per\_bar} \cdot 60}{\text{bpm}}
$$

and `loop_crossfade` shortens the file by the crossfade length, so the plan solves for
$L = \text{target} + \text{fade}$.

## Grid recovery

`grid_recover` finds grid lines per axis, fits the period with a least-squares slope over the edge
positions $e_i$,

$$
p = \frac{\sum_i (i - \bar{i})(e_i - \bar{e})}{\sum_i (i - \bar{i})^2}
$$

takes the origin modulo that period, and keeps the most frequent visible RGBA value per source
cell. Too few edges fall back to the target ratio.

## Resume and idempotency

A killed run keeps its job states in `run.json`; `--resume` re-plans, reuses cache hits, and checks
`/history/<prompt_id>` for in-flight jobs before re-submitting. Only raw artifacts are cached;
postprocess and gates re-run on every hit, so a threshold change never serves stale validation.
