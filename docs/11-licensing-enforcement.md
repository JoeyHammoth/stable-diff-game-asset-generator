# Licensing Enforcement

> The register is the inventory. This page describes the opt-in runtime policy that makes the
> inventory block a pack. It is not legal advice; the licence text and your own counsel win.

The register at [`model-register.yaml`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml)
records what each component permits. Before this policy existed, `doctor` could only inspect
files and runtime capabilities; a project could configure a non-commercial checkpoint and still
produce a pack. The policy closes that gap without making the register mandatory for every
existing project.

## Configure a policy

Add a `[licensing]` table to a project's `sdga.toml`:

```toml
[licensing]
register = "model-register.yaml"  # project-relative
mode = "commercial"               # commercial | prototype
revenue_usd = 0                   # trailing annual revenue, whole US dollars

[licensing.aliases]
# installed filename -> component id
"sd_v1-5.safetensors" = "sd-1-5"
"my_pixel_lora.safetensors" = "my-pixel-lora"
```

`register` is required and must stay inside the project. `mode` defaults to `commercial` and
`revenue_usd` defaults to `0`. Unknown keys are errors, as elsewhere in the config.

If the table is absent, `doctor` reports the licensing check as **skipped**, not passed. That is
deliberate: an unconfigured project has no enforced policy, and reporting otherwise would hide the
gap.

## How a filename resolves

The configured checkpoint and every LoRA are resolved in this order:

1. An exact key in `[licensing.aliases]`, whose value must be a component id in the register.
2. An exact match on component id or component name.
3. A normalised match (case, punctuation, and extension ignored) when exactly one component
   matches.
4. Otherwise the check fails. The remedy names the project-relative register and the alias table;
   the tool does not guess.

The alias table is the normal path for installed ComfyUI filenames, which rarely match register
ids. Add the adapter itself to the register if it is not there; a permissive filename does not
create a licence fact.

## Commercial mode

A component is acceptable only when **both** its model use and its output use are `allowed`, or
when both are within a declared `revenue_cap_usd`.

- `prohibited`, `research_only`, and `source_available` model use fail.
- A cap is inclusive: revenue equal to the cap passes, revenue above it fails.
- The failure names the component, licence, cap, and declared revenue.
- A LoRA cannot launder a restricted base: every component must pass independently.

## Prototype mode

`mode = "prototype"` permits restricted weights so a prototype can render, but the resulting pack
is always marked **non-shippable**. `doctor` reports a warning rather than a pass, `LICENSES.md`
says so, and `pack.json` records `"shippable": false`.

Use `--prototype` on `doctor` or `publish` to override the configured mode for one command. The
policy still resolves every component and still refuses an unknown filename; prototype mode is not
a way to bypass the register.

## Read it back

`sdga licenses` resolves the same policy without generating or publishing anything, and prints
the role, installed file, component, licence, output use, and evidence for each component, plus
every recorded obligation:

```bash
sdga licenses --project examples/licensing
sdga licenses --project examples/external-model --json
```

`--prototype` evaluates the policy as a non-shippable prototype. The command is a read-out, not
an override: in commercial mode a prohibited or over-cap component still exits `4`. `--json`
emits the same object `pack.json` stores under `licensing`, so a release script can gate on it
before a run.

`--pack DIR` reads the block a published pack recorded instead of resolving the project policy.
It needs no register, so a pack's recipient can see the facts that decided `shippable` without
the author's files:

```bash
sdga licenses --pack packs/example-2026-12-07-01
```

A pack published without a `[licensing]` policy records no block, and this says so rather than
printing an empty table. `--pack` and `--prototype` are mutually exclusive: prototype mode
evaluates a project, while a pack is read exactly as published.

## What is recorded

`publish` evaluates the policy before it creates a pack. A refusal writes no pack. A successful
pack adds:

```json
"licensing": {
  "register": "model-register.yaml",
  "mode": "commercial",
  "revenue_usd": 0,
  "shippable": true,
  "components": [
    {
      "role": "checkpoint",
      "requested": "sd_v1-5.safetensors",
      "id": "sd-1-5",
      "license": "CreativeML OpenRAIL-M",
      "model_use": "allowed",
      "output_use": "allowed",
      "revenue_cap_usd": null,
      "source": "https://huggingface.co/runwayml/stable-diffusion-v1-5",
      "evidence": "primary",
      "status": "legacy",
      "obligations": []
    }
  ],
  "warnings": []
}
```

The `role` is `checkpoint` for a `[style.checkpoint]` project, `model` when
`[style.external_model]` names a file a custom node loads, and `lora:N` for each adapter.

The same facts appear in a **Licensing decision** table in `LICENSES.md`: role, installed file,
component name, register id, licence, cap, output use, evidence, and source. Rows whose register
entry carries `obligations` also get those notices listed below the table, because a pack may be
one redistribution away from needing them. The pack still does not distribute weights, and the
policy does not grant rights the licence withholds. `sdga validate` re-renders that section from
`pack.json` and fails the `licenses` gate when the shipped `LICENSES.md` and the recorded JSON
disagree, including after a rewrite of `MANIFEST.sha256`.

Warnings are recorded but do not fail a shippable commercial pack: `evidence` other than `primary`,
and register status `benchmark` or `avoid`, are prompts to re-read the licence. A prohibited or
over-cap component is a failure, not a warning.

## Register freshness

The policy can only enforce what the register records. To keep the records from silently aging,
`tools/model_register.py check` accepts a review window:

```bash
python tools/model_register.py check --max-age-days 90 --docs docs/09-model-register.md
```

It fails when `updated` is older than the window, when the review date is in the future, or when
the generated page is out of sync. Pull requests use **90 days**. The
[`register-freshness` workflow](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/.github/workflows/register-freshness.yml)
runs monthly with a **120-day** window through `python -m tools.register_review`; when the check fails it
opens or updates one **Licence register review (stale)** issue, assigned to the repository owner,
instead of touching the register. An older issue that lost its assignee is re-assigned on the next
failure. The create/reuse/assignment paths have deterministic tests with a fake `gh` runner.

The review issue is a checklist, not an automatic licence update:

- re-read every row's primary source for caps, output rights, and training bans;
- keep or change the source URL and evidence level deliberately;
- update `updated` only after the review;
- regenerate `docs/09-model-register.md` and run the same check.

No workflow commits a licence change without a human. The scheduled job cannot know whether a
new term is acceptable for your product; it can only keep an unreviewed register from looking
fresh.

## Tests and limits

The deterministic tests cover allowed, prohibited, capped-above, capped-below, unknown, prototype,
and pack-output cases. They use a fixture register and do not download weights. Separate tests
cover stale-register issue creation, reuse, reassignment, dry-run, and a missing assignee without
calling GitHub.

The policy reads the fields in the register; it does not verify that a licence page still says what
the register recorded. The freshness check forces a periodic human review, but it cannot decide
whether new terms are acceptable. The policy also cannot see training-data rights, platform
disclosure rules, or obligations that are not represented in the register schema. Those remain
human checks.
