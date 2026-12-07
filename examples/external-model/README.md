# External-model example

This is a **wiring example**, not a second supported model. It shows the
`[style.external_model]` path: a primary model that a custom ComfyUI node loads itself,
rather than a filename in ComfyUI's `checkpoints` combo.

```bash
sdga doctor --project examples/external-model
sdga licenses --project examples/external-model
```

`doctor` reports the `model` check as **pass** — `example_base.safetensors` via
`ExampleExternalLoader`, with a note that the loader path is not a ComfyUI combo — and the
`licensing` check as **warn**, because the project is in prototype mode.

## What it demonstrates

- A project has exactly one primary model: `checkpoint` **or** `[style.external_model]`,
  never both. `doctor` checks the loader node, and the file only when `folder` is set.
- `[licensing]` resolves the external file under the `model` role instead of
  `checkpoint`, including through `[licensing.aliases]`.
- `sdga licenses` prints the same decision `publish` would write into a pack, so you can
  read the resolved facts and obligations before generating anything.
- `sdga licenses --pack <pack>` reads that block back out of a published pack, so it can be
  checked later without this project or its register.
- `[style.external_model]` enters the style hash only when it is used, so switching a
  project to a custom loader is a deliberate, visible change; existing checkpoint projects
  keep their plan and seeds.

## Replace the placeholders

The loader and filename are illustrative, and the vendored register row is a placeholder
with `model_use: prohibited` so it cannot be mistaken for a licence grant. To make this
real:

1. Install the node pack and find the node that loads the weights (for the case this
   feature was built for, `RDFlow64Loader`; see
   [the landscape review](../../docs/08-pipeline-landscape-2026.md)).
2. Put the installed filename in `[style.external_model].file`, and set `folder` only when
   the loader reads from a ComfyUI model folder such as `checkpoints`.
3. Copy the real row from [`../../model-register.yaml`](../../model-register.yaml) into
   this project's register, keep its `source` and `evidence`, and alias the filename to
   that component id.
4. Add a recipe for the loader: recipes refer to `${style.external_model.file}` rather
   than `${style.checkpoint}`. This example ships no recipe because an unrun graph would
   be a support claim, not a demonstration.

The real RD Flow 64 case is non-commercial: its `model` role resolves to a row with
`model_use: prohibited`, so a commercial policy refuses the pack and only `--prototype`
publishes a non-shippable one.
