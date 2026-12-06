# Tiled and LDtk Handoff

> This is a **walkthrough**, not a checked-in integration. Neither Tiled nor LDtk is embedded,
> imported, or run in CI, and the pipeline never writes an editor file. The pipeline-side facts
> below (what a pack contains, its hints, the seam gate) are asserted by the code and tests; the
> editor steps are instructions you follow in your own editor.

A published pack is engine-neutral on purpose. This page covers the three handoffs that need
decisions outside the generator: assembling tiles in Tiled, importing a single-image tileset in
LDtk, and authoring the maps the pipeline does not derive.

## What the pack gives you

```text
packs/<pack_id>/
├── assets/
│   ├── terrain/moss_stone.png          one file per asset, not an atlas
│   ├── terrain/moss_stone_normal.png
│   └── char/hero_sheet.png
├── pack.json
├── LICENSES.md
└── MANIFEST.sha256
```

`pack.json` carries what an importer needs without knowing the producer:

| Field | Use |
|---|---|
| `assets[].files[].width/height` | the real pixel size of each PNG |
| `assets[].kind` | `terrain_tile`, `sprite_sheet`, `ui_element`, … |
| `assets[].engine.tile` | `{size, seamless}` for a tile: `seamless` is true only when the `seamless_tile` gate passed |
| `assets[].engine.sprite` | `{frame_size, cols, rows, frames, animations}` for a sheet |
| `assets[].engine.normal` | `{space: "tangent", flip_g}` for a normal map |
| `style.grid`, `style.palette` | the pixel grid and the palette hash the art was snapped to |

`engine` is **advisory** — a consumer may ignore it. Nothing in the pack names Tiled, LDtk, or
Godot, and an asset's kind is the only statement about how it is meant to be used.

## Assemble a tileset in Tiled

1. Publish a pack and note a tile's size: `python -c "import json; ...` or read
   `assets[].engine.tile.size` in `pack.json`. The example project's terrain tile is 32×32.
2. **Map → New Map**, orthogonal, tile size 32×32.
3. **Tileset → New Tileset**, point it at the pack directory, and tick **Collection of Images**.
   Add the pack's `assets/terrain/*.png`. A collection tileset keeps each PNG as its own tile,
   which matches the pack's one-file-per-asset layout and needs no packing step.
4. Paint a rectangle of the tile. Because `engine.tile.seamless` is true, repeating the same tile
   should not show a seam. If it does, the asset failed a gate after publishing — re-run
   `sdga validate` on the pack rather than editing the PNG by hand.
5. If a downstream exporter needs a single-image tileset, compose the PNGs into one atlas at the
   pack's tile size with zero margin and zero spacing. Keep `pack.json` as the source of truth for
   which file became which tile id; the atlas is a build artefact, not a second manifest.

Tiled stores the tileset reference in a `.tsx` next to the map. That file is yours; the pack stays
read-only so a later pack release can be diffed against it.

## Import a tileset in LDtk

LDtk tilesets are single-image, so a one-file-per-tile pack needs one composition step:

1. Compose the tiles you need into one image on a grid of `engine.tile.size`, no margin, no
   spacing. A row of terrain variants is enough; you do not need every asset in one image.
2. **New project**, set the default grid size to 32×32, then add a tileset and import that image.
3. Set the tileset's tile grid size to 32×32. If the image was composed with padding, set
   LDtk's padding/spacing fields to the same numbers; mismatched padding is the usual cause of a
   one-pixel offset on every tile.
4. Paint an `IntGrid` or tiles layer. Level size is unrelated to the pack: the pack only fixes the
   tile size.

LDtk will not read `pack.json`. Keep a small mapping of tile id → asset id in your project, and use
`pack.json` when you need to trace a tile back to its `run_id`, seed, and recipe.

## Parallax layers are separate assets, one palette

Parallax is a property of the scene, not of a tile, so the pipeline has no parallax feature. The
workable pattern is one `terrain_tile` asset per layer, generated in the same project so they share
one palette and one style contract:

```yaml
assets:
  - id: bg/sky_far
    kind: terrain_tile
    prompt: >-
      seamless tileable night sky with sparse stars, deep blue and violet,
      flat, no gradients
    size: [128, 32]
    gates: { seamless_tile: error }

  - id: bg/hills_mid
    kind: terrain_tile
    prompt: >-
      seamless tileable silhouette of distant hills, dark teal, flat, no gradients
    size: [128, 32]
    gates: { seamless_tile: error }

  - id: bg/forest_near
    kind: terrain_tile
    prompt: >-
      seamless tileable dark forest edge, near-black green, flat, no gradients
    size: [128, 64]
    gates: { seamless_tile: error }
```

Three rules make the layers read as one scene:

- **One palette.** All three assets resolve `style.palette`, so a colour shift between layers is a
  gate failure (`palette_conformance`) rather than a taste call. Generating a layer in another
  project with another palette is the most common way parallax looks wrong.
- **One seam check per layer.** `gates: { seamless_tile: error }` runs `seam_ratio` on that layer's
  own image and fails above `seam_edge_ratio` (1.5 by default). A layer that scrolls on its own
  needs its own check; a global check on a composed background would not catch one bad band.
- **Grid-multiple sizes.** `size` must be a multiple of `style.grid` (32), so 128×32 and 128×64 are
  valid and 100×30 is not. A wide, short tile is how a scrolling band is expressed; there is no
  separate "background" kind.

In the editor, put each layer on its own map layer and set the layer's parallax factor (Tiled:
**Parallax Factor** in the layer properties; LDtk: the layer's parallax fields). The pack does not
record a parallax factor — only your scene knows the camera and the intended depth.

## Material Maker and the maps the pipeline does not derive

The pipeline already derives a normal map from an albedo tile without another tool: a `normal_map`
asset with `depends_on` on the tile renders a height read and runs `depth_to_normal`, then grades
it with `normal_map_valid` (unit vectors, mostly facing the camera). `params.height_strength`
controls the relief. That is the **AI-base + derived-map hybrid**: generate the colour once, derive
the height deterministically, and keep the two linked in `pack.json`. Palette snapping is
deliberately absent from the normal-map recipe, because a normal map is vector data, not palette
art.

For maps the pipeline does not derive — roughness, metallic, ambient occlusion, emission — use
**Material Maker** (MIT, Godot-based node tool). A workable path:

1. Import the pack's albedo tile and its normal map into a Material Maker graph.
2. Drive roughness/AO from the albedo's luminance or from a painted mask, not from another
   generation: a second sampler will not align with the first tile's pixels.
3. Export PNGs at the tile size with no palette snapping, then add them to the pack as files of
   their own (or a separate pack) with the same `run_id` recorded.

Material Maker is an authoring tool, not part of the generation path, so it is not in
`model-register.yaml` and no binary of it belongs in CI.

## What the pipeline deliberately does not emit

- No `.tmx`, `.tsx`, `.ldtk`, `.tres`, or engine scene. Those formats carry editor version and
  project settings that a generator cannot keep true.
- No atlas. The pack is one PNG per asset so a diff of two pack releases shows one changed tile.
- No parallax metadata. Layer depth is a scene decision.
- No engine binary in CI. The Godot adapter is data-only: `sdga adapt` writes JSON
  (`sprite_frames.json`, `ninepatch.json`, `audio_buses.json`, `godot_import.json`) and the sample
  in `examples/godot/` turns it into engine objects at runtime.

## Troubleshooting

| Symptom | Likely cause | Check |
|---|---|---|
| Visible seam every tile | the tile was edited after publishing, or the gate was waived | `sdga validate <pack>` |
| Colours shift between parallax layers | layers generated with different palettes or style contracts | compare `style.palette.sha256` in each run's `pack.json` |
| Every tile offset by some pixels in LDtk | padding/spacing in the composed image does not match the tileset fields | recompose with zero margin and spacing |
| Sheet frames play at the wrong speed | clip `fps` was omitted and the consumer's default differs | read `engine.sprite.animations` in `pack.json` |
| Normal map looks flat or blue-black | normal map was palette-snapped or re-encoded as sRGB | `space` and `flip_g` in `engine.normal`; re-run the recipe |

## See also

- [Contracts and schemas](03-contracts-and-schemas.md) — the exact `pack.json` fields.
- [Pipeline stages](04-pipeline-stages.md) — where the seam gate and `depth_to_normal` run.
- [Getting started](getting-started.md) — publishing a pack to point the editor at.
