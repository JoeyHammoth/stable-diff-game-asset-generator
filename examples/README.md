# Example project

A minimal project covering every image kind: six asset specs (one with four candidates), one
palette, the pinned recipes, and the reference images they bind.
It is what `tests/test_examples.py` uses to prove that `plan` stays byte-stable, and what
CI runs the documented `sdga plan --dry-run examples/` check against.

```
examples/
├── sdga.toml                  # project + style + backend + gates
├── assets/world.yaml          # terrain tile and its normal map
├── assets/char_ui.yaml        # sprite sheet (4 candidates) and UI button
├── assets/extras.yaml         # concept reference and UI icon
├── recipes/                   # pinned copies of ../../recipes
├── palettes/example16.png     # 16-colour placeholder, 8x2 swatch grid (replace it)
├── concepts/cleaned/          # style anchors
├── style/skeletons/           # pose reference (authored, not detector output)
├── style/wireframes/          # UI wireframe
├── licensing/                 # minimal policy + alias example (no GPU)
├── rehearsal-baseline.json    # fake-backend gate values for the smoke's drift check
└── plan.json                  # generated, committed on purpose: CI diffs it
```

Run it with no GPU and no ComfyUI:

```bash
sdga doctor --project examples
sdga plan   --project examples --dry-run
```

Regenerate `plan.json` after changing a spec, and commit it:

```bash
sdga plan --project examples
```

## Rehearsal baseline

`python tools/live_smoke.py --fake --profile baseline` runs doctor, run, publish, validate, and
adapt on this project with no server or weights, and compares the resulting gate values with
`rehearsal-baseline.json`. Those values describe fake pixels, so the file is a drift check on the
recipes and thresholds, not a quality baseline; CI runs the same comparison. If an intended
change moves a gate, re-record it with `--fake --write-baseline` and review the diff.

The palette is a `.png` swatch grid rather than a `.gpl`, so the example project covers the
image loader path (`read_palette`) as well as the text one; each opaque pixel is one colour,
in scan order. The backend is `fake`, so anything past `plan` waits for phase P1. The reference images are
procedural placeholders: they exist so path and hashing logic is exercised, not because they
are good art.

`examples/licensing/` is a separate, self-contained policy example. It has no assets or recipes
and runs entirely on the fake backend:

```bash
sdga doctor --project examples/licensing
```

See [its README](licensing/README.md) for the alias workflow, adapter guidance, and prototype
mode. The canonical licence inventory remains [`../model-register.yaml`](../model-register.yaml).

`examples/external-model/` is a second wiring example: the primary model is a file a custom node
loads rather than a checkpoint, and licensing resolves it under the `model` role.

```bash
sdga doctor   --project examples/external-model
sdga licenses --project examples/external-model
```

See [its README](external-model/README.md); the loader, filename, and register row there are
placeholders, not a support claim.
