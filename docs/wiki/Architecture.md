# Architecture

`sdga` puts a hard seam around each external system: **ComfyUI**, the **Stable Diffusion model
stack**, and **Godot**. ComfyUI is reached only over HTTP/WebSocket. Godot is a consumer of a
published pack, never a dependency. Nothing in `src/sdga/` imports ComfyUI, torch or an engine.

**Canonical:** [Architecture](https://joeyhammoth.github.io/stable-diff-game-asset-generator/01-architecture/) ·
[Contracts and schemas](https://joeyhammoth.github.io/stable-diff-game-asset-generator/03-contracts-and-schemas/) ·
[Domain model](https://joeyhammoth.github.io/stable-diff-game-asset-generator/02-domain-model/)

## Hard rules

1. **No ComfyUI import.** CI runs without ComfyUI installed, so an accidental `import comfy` fails.
2. **No engine dependency.** No Godot binary, no `.tscn` authoring, no GDScript execution.
3. **No machine-specific paths.** Every path resolves from a project root or config.
4. **No unverifiable dependency.** A recipe declares the nodes and model files it needs; `doctor`
   checks them with `/object_info` and `/system_stats` before submission.
5. **No untracked generation.** Every published file has a manifest entry with provenance.

## Layering

```mermaid
flowchart TB
  cli["cli / api<br/>sdga plan, run, validate, publish, doctor"] --> pipeline["pipeline<br/>orchestration, job state, retries"]
  pipeline --> planning["planning<br/>AssetSpec to GenerationRequest"]
  planning --> model["model<br/>pure domain types, no I/O"]
  pipeline --> pure["postprocess and validate<br/>pure transforms and checks"]
  pure --> model
  pipeline --> backends["backends<br/>comfyui over HTTP/WS, fake from fixtures"]
  backends --> comfyui["ComfyUI plus models<br/>any host, pinned by capability"]
  backends --> engine["Godot or any engine<br/>files only"]
```

Dependency direction is strictly downward. `postprocess` and `validate` never import `backends`,
and `model` imports nothing from the project.

## The single seam

`GenerationBackend` is the one interface a test double implements: `probe`, `submit`, `poll`,
`cancel`, `fetch`, `lookup` and `queue`. `lookup` makes resume honest after a crash: a job that
already finished on the server is fetched instead of generated twice. Two adapters implement the
seam: `ComfyUIBackend` and `FakeBackend`.

Everything else — prompt assembly, palette snapping, downscaling, centring, seam checks, loop
padding, manifests — is a pure function over files or arrays and is tested directly.

## Data flow

```mermaid
flowchart LR
  inputs["assets/*.yaml<br/>sdga.toml<br/>palette files"] --> plan["plan()"]
  plan --> request["GenerationRequest"]
  request --> submit["backend.submit"]
  submit --> raw["raw artifact"]
  raw --> post["postprocess ops<br/>ordered per asset kind"]
  post --> validate["validate"]
  validate --> manifest["PackManifest<br/>packs/ID/"]
  request --> record["RunRecord<br/>runs/ID/"]
  validate --> record
```

Three artifacts on disk, each with one owner:

| Artifact | Owner | Immutable? | Purpose |
|---|---|---|---|
| `runs/<run_id>/run.json` | pipeline | yes | Provenance: request, style hash, seed, backend profile, recipe hash, gate results |
| `runs/<run_id>/raw/*` | backend | yes | Exactly what the backend returned, untouched |
| `packs/<pack_id>/` | pack | yes (new id per publish) | What an engine consumes: files and `pack.json` |

`run.json` is the unit of reproducibility. `pack.json` is the unit of consumption.
