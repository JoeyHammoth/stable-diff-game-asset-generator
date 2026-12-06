# Licensing policy example

This is a **self-contained wiring example**, not a second production register. It has no
assets, recipes, adapters, GPU, or ComfyUI dependency. It exists so the licensing table and
alias workflow can be run and inspected directly.

```bash
sdga doctor --project examples/licensing
```

Expected result: `doctor` reports `licensing` as **pass** with one component, `sd-1-5`, and
`shippable=yes`.

## What it demonstrates

- `[licensing]` is project-relative and opt-in.
- `[licensing.aliases]` maps the installed filename `sd_v1-5.safetensors` to the register id
  `sd-1-5`.
- The local `model-register.yaml` vendors only the row this project needs, so it cannot point
  outside the project root. The canonical inventory is
  [`../../model-register.yaml`](../../model-register.yaml).
- The fake backend is sufficient: the policy is evaluated before generation, and a refusal
  happens before a pack is written.

## Adding an adapter

A real project with a LoRA must do both of these, in this order:

1. Add the adapter's actual row to its register, with the exact source URL and evidence level.
2. Map the installed filename to that row in `[licensing.aliases]`.

```toml
[[style.loras]]
name = "my_pixel_lora.safetensors"

[licensing.aliases]
"sd_v1-5.safetensors" = "sd-1-5"
"my_pixel_lora.safetensors" = "my-pixel-lora"
```

If the adapter is missing from the register or the alias table, `doctor` fails with the
project-relative register path and the alias remedy. It does not guess. A permissive adapter
does not make a restricted base commercial.

## Prototype mode

Set `mode = "prototype"` (or pass `--prototype`) to allow restricted weights for a render that
must not ship. `doctor` warns, and `publish` records `"shippable": false` in `pack.json`.
`--prototype` still requires a `[licensing]` policy; it does not disable resolution.

See [Licensing Enforcement](../../docs/11-licensing-enforcement.md) for the full policy and
[the register freshness policy](../../docs/11-licensing-enforcement.md#register-freshness) for
keeping the rows current.
