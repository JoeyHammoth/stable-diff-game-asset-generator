# True Grid Recovery

`downscale_box` averages a render into the target size. It is deterministic, but it assumes the
render is already an integer multiple of the target. A diffusion "pixel" is often 12.5 or 13.3
screen pixels, so a box or nearest downscale samples the wrong phase and creates a second
generation of artefacts.

`grid_recover` is the native replacement before `palette_snap`. It is one deterministic image
operation, not an external model or a required package, so the normal CI path stays GPU-free and
dependency-free.

## Use it

```yaml
# recipes/terrain_tile.yaml
postprocess:
  - grid_recover
  - palette_snap
  - alpha_hard
  - pad_to_grid
```

The op runs once on the whole sheet. Every frame therefore shares one inferred grid and one
project palette; it does not recover each frame independently and then disagree about scale.

Keep `downscale_box` as the fallback for renders that are already grid-aligned, or when a source
has no detectable grid. The op is opt-in per recipe; existing recipes are unchanged.

## How it works

1. **Find grid lines.** For every source column, count pixels that differ from their left
   neighbour by more than a small channel threshold. A column is an edge when enough of its rows
   change. Rows are measured the same way. This finds lines that span the image, not a single
   sprite outline.
2. **Fit the period.** Edge positions $e_i$ are fitted against their index $i$ with a least-squares
   slope:

   $$
   p = \frac{\sum_i (i - \bar{i})(e_i - \bar{e})}{\sum_i (i - \bar{i})^2}
   $$

   A median gap would round 12.5 to 12 or 13 and lose the phase; the slope keeps the fractional
   period. Adjacent anti-aliased columns are collapsed to their middle first.
3. **Find the origin.** The first interior line is one cell after the true origin. The offset
   $o = (e_0 - p) \bmod p$ is taken modulo the fitted period, so a small crop or pad is recovered
   without assuming pixel zero is a cell boundary.
4. **Choose one colour per cell.** Each target cell maps to its source rectangle. The most frequent
   visible RGBA value wins; a cell that is mostly transparent becomes transparent. The tie-break
   is deterministic (frequency, then colour).
5. **Snap.** The recovered image proceeds through the normal `palette_snap` and alpha ops, so the
   output still obeys the project's palette and gates.

If too few edges are found, the axis falls back to the target ratio. The information records that
fallback as `target-ratio`, so a run can distinguish a real inference from a default.

## What the run records

When the op runs, `run.json` gains:

```json
"postprocess_meta": {
  "grid_recover": {
    "scale_x": 12.5,
    "scale_y": 12.5,
    "origin_x": 0.0,
    "origin_y": 0.0,
    "source_size": [400, 200],
    "target_size": [32, 16],
    "source_cols": 32,
    "source_rows": 16,
    "method": "edge-periodicity",
    "tool": "sdga.grid_recover",
    "tool_version": "0.1.0",
    "palette_sha256": "sha256:..."
  }
}
```

The palette hash is over the project palette, so two runs can prove they used the same one. The
metadata is written before gates run, so a rejected asset still records what the op inferred.

## The consistency gate

`grid_consistency` is the independent check for frame sequences. It re-infers the scale from each
**raw** source frame, using the source layout, and fails when the spread
$\max_i s_i - \min_i s_i$ exceeds `gates.thresholds.grid_scale_tolerance` (default `0.5`). It does not trust the metadata written by
the op under test.

It is skipped for a single-frame asset, when the raw source is unavailable, or when fewer than two
frames have a detectable grid. Add it to a sprite-sheet recipe:

```yaml
gates:
  - dimensions_exact
  - grid_divisible
  - grid_consistency
  - palette_conformance
```

## Deterministic fixtures

`tests/test_grid_recovery.py` builds a 16×16 cell patch, upscales it by a non-integer `12.5`, and
checks that recovery returns the original cell bytes. It also checks that a two-frame sheet shares
one palette, that the op records its inferred facts, and that a frame whose fake scale drifts from
12.5 to 10 fails the gate. No network, GPU, or model is involved.

## Limits

- The heuristic expects grid-like structure with axis-aligned lines. A photo, a soft 3D render, or
  a sparse sprite with no full-width lines falls back to the target ratio and should use a
  different recipe.
- It recovers a grid and a flat colour per cell; it does not redraw outlines, remove halos, or
  invent detail lost inside a cell.
- It is not a replacement for a dedicated tool on every source. `proper-pixel-art`, `unfake`, and
  PixelOE remain valid external comparisons; none is required by this path.
