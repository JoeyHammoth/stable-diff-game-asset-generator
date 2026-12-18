# FAQ

Short answers to questions that do not need a reference page. Canonical detail is linked, not
copied.

### Do I need a GPU or a ComfyUI install?

Only for live generation. The default test suite and the example project use a deterministic fake
backend, so `sdga run --project examples` works on any CPU-only machine. The live smoke and LoRA
training are opt-in workflows that need a self-hosted GPU runner and real model files.

See [Getting started](https://joeyhammoth.github.io/stable-diff-game-asset-generator/getting-started/).

### Which models are supported?

**SD 1.5 + a pixel-art LoRA** is the verified baseline. FLUX.2 klein 4B, RD Flow 64, Wan 2.2,
Qwen-Image-Edit and the modern audio models are documented candidates. A model is supported only
when its recipe, gate results and live evaluation are recorded; a row in a table is a lead.

See [the 2026 landscape](https://joeyhammoth.github.io/stable-diff-game-asset-generator/08-pipeline-landscape-2026/).

### Can I ship the output commercially?

It depends on the model and adapter licences, not on this project's MIT licence. Some bases are
non-commercial even when a LoRA on top is permissive, and some have revenue caps. Read the
[licensing guide](https://joeyhammoth.github.io/stable-diff-game-asset-generator/licensing/) and
check both the base and the adapter in the
[model register](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml).

### Do I need Godot?

No. A pack is `pack.json`, files, `MANIFEST.sha256` and `LICENSES.md`. The Godot adapter is an
optional consumer that emits data only, and no engine binary is used by the generator or its CI.

### Does it work on Windows?

Yes — it is a Python package. Use `.venv\Scripts\activate` instead of `. .venv/bin/activate`; the
commands themselves are the same. CI runs on Linux, so a Windows-only failure is a bug worth
reporting with the exact command.

### Why did my second run regenerate everything?

The style contract changed. Palette, grid, checkpoint, LoRA, prompts and seed policy are hashed
into one contract; editing any of them invalidates cached results by design. An unrelated asset
edit does not. Compare `contract_hash` in two `run.json` files to confirm.

### Can I use my own ComfyUI workflow?

Yes. A recipe is a graph JSON in ComfyUI's API format with `${slot}` markers, a `requires` block
and a declared output node. It is data, never imported code, so adding a workflow does not add a
Python code path. See
[contracts and schemas](https://joeyhammoth.github.io/stable-diff-game-asset-generator/03-contracts-and-schemas/).

### Where should I ask a question or report a bug?

Bugs and feature requests go to the
[issue tracker](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues). Usage
questions go to [SUPPORT.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/SUPPORT.md).
Security reports follow
[SECURITY.md](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/SECURITY.md)
and never a public issue.

### Where can I see what changed and what comes next?

The [Changelog](Changelog) page is generated from `CHANGELOG.md` on each wiki sync, and the
[Roadmap](Roadmap) page is generated from the modernization roadmap. The
[project board](https://github.com/users/JoeyHammoth/projects/15) and
[issues](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues) hold the live
state of the open work.

### Why is the README not the full manual?

The README is the front door: what it is, a three-step start, and links. The
[docs site](https://joeyhammoth.github.io/stable-diff-game-asset-generator/) is versioned with the
code and is canonical; this wiki holds the community pages.
