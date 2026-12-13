# Glossary

The project uses these words exactly, in code, docs and commit messages. The full definitions,
core types and rejected alternatives are in the
[domain model](https://joeyhammoth.github.io/stable-diff-game-asset-generator/02-domain-model/).

| Term | Meaning in one line |
|---|---|
| **Project** | A directory with `sdga.toml`, `assets/` and optional `palettes/`; produces one or more packs |
| **Pack** | A published, immutable, engine-neutral directory of files plus a manifest — the only thing an engine consumes |
| **Asset** | One addressable art unit, e.g. `terrain/moss_stone`; owns one or more files and exactly one manifest entry |
| **Asset kind** | The closed category that decides recipe, postprocess chain, gates and engine hints (`terrain_tile`, `sprite_sheet`, …) |
| **Asset spec** | The human-authored YAML description of one asset: kind, id, prompt fragment, parameters, thresholds |
| **Style contract** | The content-hashed bundle of everything that must stay identical across a pack: palette, grid, models, anchors, seed policy |
| **Recipe** | A data template (graph JSON with `${slot}` markers) that turns a request into a backend graph |
| **Generation request** | A fully resolved, immutable, hashable instruction; its hash is the cache key |
| **Seed policy** | `fixed`, `derived` (default) or `random`; `derived` keeps re-runs stable |
| **Reference image** | An input image with an explicit role: style anchor, pose, wireframe, albedo, palette or mask |
| **Backend** | Anything that can satisfy a request: `comfyui` or `fake` today |
| **Capability profile** | What a backend reported at probe time: version, nodes, model files, VRAM, gaps |
| **Job** | One request plus its state, the unit of retry and resume |
| **Run** | One `sdga run`: a `run_id`, `run.json`, jobs and raw artifacts |
| **Artifact** | A backend output before post-processing; a published file is what reached the pack |
| **Gate** | A named deterministic check with a threshold, producing pass, fail or warn plus a value |
| **Review** | A recorded human decision: approved, rejected or superseded, with an optional note |
| **Variant** | One of N candidates for the same asset id; exactly one is promoted |
| **Adapter** | An optional translator from a pack to engine conventions; produces data only |
| **Leitmotif** | The authored melodic phrase plus transformations that derive the soundtrack — the music layer's style anchor |

## Words to avoid

"Do not say export/build/output folder" for a pack, "sprite" for a general asset, or "style config"
for the resolved, hashed style contract. The domain model lists the full set of rejected terms and
why.
