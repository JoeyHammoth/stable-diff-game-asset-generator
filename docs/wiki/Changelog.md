# Changelog

> Generated from [`CHANGELOG.md`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/CHANGELOG.md) by `tools/wiki_sync.py`. Edit the source, not this page.

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project aims to follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- A checked model and tool licence register (`model-register.yaml`) with generated documentation.
- A December 2026 pipeline landscape review, including primary-source corrections and a
  commercially aware selection guide.
- A modernization roadmap for model profiles, true grid recovery, video motion, and commercial
  audio.
- A MkDocs Material developer site deployed to GitHub Pages.
- Contribution, security, conduct, support, and citation files.
- Issue forms, pull-request template, CODEOWNERS, Dependabot, CodeQL, dependency review, and a
  tagged release workflow.
- Opt-in `[licensing]` enforcement in `doctor` and `publish`, with alias resolution, commercial
  caps, prototype packs marked non-shippable, and licence facts in `pack.json` and `LICENSES.md`.
- Native `grid_recover` postprocess op for non-integer fake-pixel grids, run metadata, and a
  `grid_consistency` gate for frame sequences.
- A checked-in FLUX.2 klein 4B live-smoke profile and a self-hosted GPU runner guide.
- A self-contained `examples/licensing/` policy example with alias resolution and no GPU dependency.
- A configurable licence-register freshness check, with a 90-day PR window and a monthly 120-day
  review workflow that maintains one owner-assigned issue without editing licence facts.
- A primary-source review of FLUX.2 klein 4B pixel-LoRA candidates, recording why no adapter is
  registered yet.
- A non-distilled FLUX.2 klein base 4B live-smoke profile for adapters trained on the base
  checkpoint, wired into `tools/live_smoke.py` and the `live-comfyui` workflow.
- `tools/register_review.py`, with deterministic tests for stale-register issue creation, reuse,
  reassignment, dry-run output, and missing-assignee failure.
- A 512x512 spritesheet profile for svntax's 4x4 adapter, with a text-to-sheet recipe, frame gates,
  and per-profile asset sets in the live smoke.
- A Tiled and LDtk handoff walkthrough covering parallax layers, pack import hints, and Material
  Maker for PBR and lit-2D textures.
- An OpenSSF Scorecard workflow, with every third-party action pinned to a commit SHA.
- `profile-report.json` as the live smoke's stable artifact name, with a `baseline` block that
  compares a live run's gates with the committed fake baseline and flags each row instead of
  failing on the difference.
- An `ace-step` bed backend behind the existing `/health` + `/generate` seam, and a `publish`
  refusal for a MusicGen pack unless it is a prototype.
- `src/sdga/motion.py`: numerical frame order, one loop period, foot-line stabilisation, and
  sheet assembly for video-sourced cycles, with tests that need no GPU.
- `tools/motion_sheet.py`, a command-line caller for the motion route. It reads numbered frames
  or a directory of them, writes a sheet PNG and a JSON report of the inferred period, foot
  line, grid, and sheet size, and returns 2 for a missing or invalid flag or 3 for a frame it
  cannot use. It needs no GPU.
- `tools/ace_step_server.py`, a reference shim that serves sdga's `/health` + `/generate` bed
  contract from an ACE-Step 1.5 API server (`acestep-api`). It submits an instrumental,
  fixed-seed WAV task, polls for the result, and returns the WAV without importing torch. It
  was tested against a stub upstream, not real weights.
- A boundary test for RD Flow 64: the register row, the commercial refusal, and the
  non-shippable prototype pack.
- `[style.external_model]` for primary models a custom node loads instead of a ComfyUI
  checkpoint, with `doctor` node checks, `model`-role licence resolution, and
  `${style.external_model.file}` in recipes.
- Optional `obligations` on register rows, rendered into the generated register page and copied
  into a pack's `LICENSES.md` and `pack.json` when the row is resolved.
- `sdga licenses [--prototype] [--json]`, which resolves the policy without a backend and prints
  each component's licence facts, warnings, and redistribution obligations.
- A self-contained `examples/external-model/` wiring example for `[style.external_model]`, with a
  placeholder register row and no GPU dependency.
- `sdga licenses --pack DIR`, which reads the licensing block a published pack recorded, so a pack
  can be checked without the register that produced it.
- `tools/live_smoke.py --fake`, which runs doctor, run, publish, validate, and adapt for a live
  profile on the fake backend, so a profile and the script itself can be rehearsed with no GPU.
  CI runs it for each shipped profile and uploads the reports, and the report shape is checked
  against a contract before it is written.
- A checked-in fake-backend gate baseline (`rehearsal-baseline.json`) per shipped profile, compared
  by the fake rehearsal so unintended recipe or threshold drift fails CI. The `baseline` profile's
  file lives in `examples/`, so the example project is drift-checked like the FLUX profiles.
- Drift failures now print the recorded and observed status and value for each gate that moved, and
  say how many further gates drifted, instead of only naming the assets and gates. The failed
  `profile-report.json` keeps the same changes as structured `drift` rows next to the error.
- The live smoke records how long each step took, in the report and in its summary line.
- The GPU-free CI job writes a per-profile rehearsal summary (result, step seconds, and any drift
  rows) to the workflow job page, rendered by `tools/rehearsal_summary.py` rather than a heredoc in
  the workflow, with tests for healthy, failed, drifted, and unreadable reports.
- `sdga.pack.latest_pack`, so "the newest published pack" is one rule in the code (`validate` and
  `adapt` also use it) instead of a `ls | tail -1` in CI and the docs.
- `sdga publish --json`, so CI names the pack a step just wrote by that command's own output
  instead of a `python -c` lookup of the newest one.
- The rehearsal summary names the ref, commit, and event, and links the run page where the uploaded
  `fake-rehearsal-reports` artifact lives; outside Actions the line is omitted rather than faked.
- `tools/rehearsal_summary.py --expect PROFILE`, which fails the summary step when an expected
  profile's report never arrived, so a rehearsal that silently stopped running cannot look green.
- `tools/rehearsal_summary.py --expect-profiles DIR`, which expects a report for every project under
  `DIR` (each subdirectory with an `sdga.toml`), so CI derives the expected profiles from the shipped
  `profiles/` tree instead of a hand-maintained list.
- `tools/live_smoke.py --fake --all`, which rehearses every shipped profile into its own
  `sdga-rehearsal-<profile>` directory, so `ci.yml` no longer lists the profiles and a profile added
  to the tool is rehearsed without editing the workflow. Every profile runs even if one fails, and
  the step fails if any did.
- `tools/live_smoke.py --fake --all` refuses to start when a directory under `profiles/` is
  missing from `PROFILE_NAMES`, which used to surface only in CI's summary step after every
  other profile had already run.
- A `slow` test that runs `--fake --all` for one profile end to end, so the batch entry point
  itself cannot rot while each profile's own smoke stays green.
- `tools/live_smoke.py --list` (and `--list --json`), which prints each profile's checkpoint,
  LoRA, assets, and rehearsal baseline without writing anything, and names a registry gap instead
  of raising a `KeyError` or `FileNotFoundError`. Baseline paths are repository-relative, so the
  block pasted into a log or an issue means the same thing on another checkout.
- `--list` refuses `--all`, `--profile`, and `--write-baseline` instead of printing the registry
  and exiting 0 as if it had done what they ask.
- CI prints `--list` at the start of the rehearsal step, so the checkpoint, LoRA, and baseline
  behind each profile's report are in the job log even when the rehearsal fails.
- `--list` also prints each profile's recipe files, so a renamed recipe is visible before a
  rehearsal fails to bind it, and a test runs it from another directory to prove the relative
  paths do not depend on the working directory.
- Every rehearsal report names the primary model and LoRAs the prepared project configured
  (`models`), and `check_report` refuses a report without them, so an uploaded artifact's gates
  can be traced to the weights behind them.
- The job-page rehearsal summary shows each profile's checkpoint and LoRAs next to its result,
  so a drifted gate is visible beside the weights that produced it without downloading the
  report, and the step echoes the same table into the job log.
- The summary step fails when a fake report names a checkpoint or LoRA other than the pair
  `PROFILE_MODELS` holds for its profile, so a registry row and a profile's `sdga.toml` cannot
  drift apart while CI stays green.
- The summary step fails when any report says `ok: false`, not only when one is missing, so
  a failed profile cannot leave a green page with a red row inside it.
- A successful report must list all five smoke steps, so a run that skipped one cannot pass
  `check_report` as a complete rehearsal.
- A recipe file the registry names but a profile directory does not ship is a registry problem,
  so `--all` and `--list` name it and exit 2 before a rehearsal starts instead of copying files
  until one turns out to be missing.
- `prepare_project` refuses a project whose config names a model other than the one it was told
  to install, so a substitution that stops matching cannot make every report describe the wrong
  weights.
- `--list` and `--all` compare each profile's own `sdga.toml` with its `PROFILE_MODELS` row,
  so a config that already names another model is named before a rehearsal copies it, and
  refuse a config that reads recipes from a directory other than `recipes/`, where a
  prepared project copies them.
- A successful report must time every step it ran, and `check_report` refuses a step with
  a missing or negative `seconds`, so the totals on the job page are sums of measured
  steps rather than placeholders.
- The rehearsal summary fails when a report's `profile` is not the one its
  `sdga-rehearsal-<profile>` directory names, so a moved report cannot leave the profile
  it belongs to looking missing or green, and when two reports claim the same profile,
  so a duplicate cannot stand in for one that never reported.
- A successful report must name only steps the smoke runs and each of them at most once,
  so an invented or repeated step cannot reach the job page.
- The rehearsal summary names a report that fails the `check_report` contract and leaves
  it out of the table instead of rendering a row whose totals cannot be trusted, and
  fails the step for a report sitting outside a `sdga-rehearsal-<profile>` directory,
  where nothing names the profile its row would claim.
- `--list` and `--all` name a `PROFILE_ASSETS` id the profile's `assets/world.yaml`
  does not declare, so a smoke cannot ask the pipeline for an asset the prepared
  project never loads, and an asset the file declares but the row never rehearses, so
  a registry row cannot quietly understate what a profile ships. `prepare_project`
  re-reads the world file it copied and refuses a project that no longer declares
  every asset the smoke is about to render.
- `tools/rehearsal_summary.py --json` prints the table's rows as data — profile,
  models, result, steps, total seconds, drift — so a job can assert a profile's step
  count and total time without parsing Markdown, and it carries the missing profiles
  and the problems that made the step red, keyed by kind, so a job can assert on a
  contract or misfiled report without scraping stderr.
- CI reads that `--json` document back and fails the job when a profile does not time
  all five smoke steps or totals zero seconds, so the machine half of the summary is
  checked, not only rendered on the job page.
- `--list` and `--all` name a profile with no checked-in `rehearsal-baseline.json`,
  because a fake rehearsal would run with nothing to compare its gates against.
- `--fake --all` and `prepare_project` now report a registered profile with no project directory
  or no `PROFILE_MODELS`/`PROFILE_ASSETS`/`PROFILE_RECIPES` row, the other half of the check that
  refuses an unregistered profile directory.
- A test that compares the docs/07 worked `gc` plan with `GcResult.render()`, so the documented
  sample cannot drift from the command's output.
- `tools/gates.py`, which holds the P3-P6 end-to-end gates (cache and resume, eight tracks from
  one leitmotif, the two byte-identical Godot adapters, retention and tamper detection) that used to
  be YAML and inline heredocs in `ci.yml`, so the same gates run locally with no GPU.
- `sdga adapt --json`, which names the pack it adapted and the files it wrote.
- `tools/gates.py --project DIR`, which points a gate at another project, typically a copy of
  `examples/`, so the P3-P6 checks can run without writing runs or packs into the checkout.
- `tests/test_gate_scripts.py`, a `slow` test that runs the P6 gate against a fresh copy of
  `examples/`, so the retention and tamper checks CI depends on cannot rot unnoticed.
- `--list` and `--all` name a `rehearsal-baseline.json` that records an asset the
  profile no longer rehearses, records nothing for one it does, or was recorded for
  another profile, so a fake rehearsal's comparison cannot describe a run nobody
  performs. Every shipped baseline is checked against its `PROFILE_ASSETS` row by a
  test as well.
- The rehearsal summary and its `--json` document are uploaded as the
  `rehearsal-summary` artifact beside the reports, so the timings and problem lists
  outlive the job log.
- `tools/rehearsal_summary.py --max-seconds SECONDS`, which names a profile whose
  rehearsal ran past a generous ceiling. It warns in the log, on the job page, and in
  the JSON `slow` list instead of failing the step, because a shared runner varies by
  seconds; CI passes 300.
- A generated light/dark README banner and social card (`tools/make_banner.py`), self-hosted
  documentation fonts, and a token-based theme for the MkDocs site in both colour schemes.
- Wiki sources in `docs/wiki/`, reviewed in the repository and published by
  `.github/workflows/wiki.yml`, with FAQ, troubleshooting, recipes and glossary pages that link the
  canonical documentation instead of copying it.
- `tools/readme_facts.py`, which renders the README badge row and its verified-test block from
  `pyproject.toml` and a `pytest --collect-only` collection, and fails `check` when either file
  states a stale number. CI runs it, and the landing page states the same count from the same run.
- `tools/runner_check.py`, the live smoke's preflight: it asks `/system_stats` and `/object_info`
  before a GPU step starts and names a checkpoint or LoRA the runner does not have, so a dispatch
  fails in seconds instead of at the timeout. The same probe fills a live report's `environment`.
- A live report must record the ComfyUI, PyTorch and Python versions, device and VRAM the server
  states, each marked `reported`, beside the probe time the run measured; `check_report` refuses a
  live report without it and a fake report that claims one. Tests cover the shape with no GPU.
- `live.yml` runs that preflight before generation, and docs/13 documents the exit codes.
- Two decision records: `docs/16-audio-provider-decision.md` (#27, the commercial-safe audio
  provider) and `docs/17-rdflow64-boundary.md` (#32, keeping RD Flow 64 non-commercial).
- `AGENTS.md`, the short working guide for a coding agent: the commands CI runs, the layout, and
  which document each kind of change starts from.
- `tools/docs_links.py` and `.github/workflows/docs-lint.yml`, which resolve every relative link
  and `#anchor` in the README, the docs tree and the wiki sources without network access.
- Mermaid diagrams on the documentation site, drawn by a vendored Mermaid 11 runtime
  (`docs/assets/js/mermaid.min.js` and `mermaid-init.js`), so a diagram renders without a
  third-party request and redraws after a theme change or an instant navigation.
- The ASCII flow diagrams in `docs/` are now `mermaid` fences: the pipeline, the layer stack, the
  data flow, the runtime topology, the domain relationships, the eight stages, and the reference
  guide's node chain and music stack. Directory trees and day schedules stay as text.
- `DOCS_AUDIT.md`, recording the documentation inventory, the verified commands, and the preset and
  framework decisions behind the overhaul.
- `docs/19-distribution-and-packaging.md`, a primary-source review of registry distribution:
  PyPI as the recommended channel, the current wheel and release state, the missing starter
  project, Trusted Publishing setup, and why an npm wrapper is not recommended.
- A generated Changelog page on the documentation site and generated Changelog and Roadmap pages on
  the wiki, built from `CHANGELOG.md` and `docs/10-modernization-roadmap.md` by `tools/wiki_sync.py`,
  with a drift check in docs-lint and the wiki workflow.
- Self-hosted KaTeX rendering for LaTeX math on the documentation site (`docs/assets/katex/` and
  `docs/assets/js/math-init.js`), with the formulas in docs/04, docs/07 and docs/12 written as
  LaTeX; GitHub renders the same `$...$` math and Mermaid fences in the README and wiki.

### Changed

- The wiki pages are no longer pointer stubs: they carry the architecture, pipeline stages with
  gate formulas and Mermaid diagrams, operations, licensing, landscape and contributing content,
  and the sidebar links the Changelog and Roadmap.
- Money caps in Markdown are escaped (`US\$1M`) so enabling math cannot turn a currency range into
  an equation; `tools/model_register.py` escapes them when it renders docs/09.
- Docs and the example config that list `[audio] bed` choices now give all four values that
  `sdga.toml` accepts: `none`, `texture`, `ace-step`, and `musicgen`. `docs/16` no longer says
  the example uses MusicGen, and the open-ticket status table notes the #80 merge.
- `docs/04-pipeline-stages.md` lists the `bg_remove` op, the `grid_consistency` gate, and the
  `duration_exact` gate in its tables, and `docs/03-contracts-and-schemas.md` shows a failed
  job's `run.json` record with its `error` fields.
- A failed job's `error` record now keeps the error's `remedy` when it has one, and a test
  asserts that both missing-bed remedies name `ace-step`.
- `docs/10-modernization-roadmap.md` has a current status table for the four open tickets:
  what blocks each one, who must act, and the smallest next step.
- `docs/16-audio-provider-decision.md` has a one-session manual smoke test for the ACE-Step
  shim, from starting `acestep-api` to reading the audio gates in `run.json`.
- Docs that name the new tools now agree on file names, flags, and exit codes:
  `docs/18-motion-route.md` states all three exit codes and the report keys,
  `docs/04-pipeline-stages.md` states the shim's HTTP answers, and
  `docs/documentation-map.md` lists the motion route page.
- The README is rebuilt around a three-step quick start, a scannable feature table, a native
  Mermaid pipeline diagram and one alert; the stale test counts are replaced with the current 485.
- The docs site landing page is rebuilt with a hero, a real quick-start transcript, the pipeline
  diagram and entry points, and its navigation is grouped by reader need.
- The landing page's three buttons sit in an actions row with a gap between them, so "View on
  GitHub" no longer touches "Get started" on a wide or a narrow screen.
- Wiki pages that duplicated the reference were reduced to pointers to the canonical pages, and the
  stale CLI list on the pipeline page was corrected.
- README and docs now distinguish the verified SD 1.5 baseline from documented modernization
  candidates.
- MusicGen is explicitly marked as a prototype-only bed because its released weights are
  non-commercial.
- CI now checks the licence register and keeps the generated docs in sync.
- `doctor` reports licensing as skipped when no policy is configured, rather than claiming a
  licence check happened.
- Workflows pin actions by commit SHA, and `SECURITY.md` records why and how to review an update.
- Third-party actions are on their Node 24 releases (checkout v7, setup-python v7, upload-artifact
  v7, upload-pages-artifact v5, deploy-pages v5, dependency-review v5, codeql-action v4), which
  needs Actions Runner v2.327.1 or newer; GitHub-hosted runners meet that.
- Tests that spawn a real `sdga` process are marked `slow`, so the local loop can skip them; CI
  runs them, because the marker is a convenience rather than a coverage switch.
- An empty `style.trigger_token` is accepted, for adapters that are driven by a descriptive
  prompt rather than a trained token.
- The landscape and candidate review quote RD Flow 64's current model licence (which replaced the
  CC BY-NC 4.0 claim still shown on its card) and svntax's exact attribution notice.
- The landscape documents RD Flow 64's ComfyUI node contract (`RDFlow64Loader`, `RDFlow64Generate`)
  and why it is an external node path rather than a profile.
- A test asserts that the shipped register refuses RD Flow 64 for a commercial pack and allows only
  a non-shippable prototype.
- `validate` re-renders a pack's licensing section from `pack.json` and fails the `licenses` gate
  when `LICENSES.md` disagrees, even if `MANIFEST.sha256` was rewritten.

### Fixed

- The bed remedies from `NoBedBackend.generate` and the pipeline's missing-bed error now name
  `ace-step`, so they match the four bed kinds that `sdga.toml` accepts.
- Commands that default to the latest run now pick the record written last instead of the largest
  run id, so a resumed run is not shadowed by a newer run that finished earlier.
- `tools/live_smoke.py` asks `sdga.pack.latest_pack` for the newest pack, so that rule exists once.
- `sdga validate` with no target checks the newest published pack, the same default `publish` and
  `adapt` use, instead of requiring a path; the pack written last wins, not the id that sorts last.
- Dependabot groups major GitHub Actions bumps into one pull request as well as minor and patch
  ones, so a runtime refresh is reviewed as the set of pins it moves.
- `ci.yml` calls `python tools/gates.py p3|p4|p5|p6` instead of carrying each gate's shell and
  inline Python, so a developer runs exactly what the runner runs.
- The P6 gate publishes its own run and asks retention with `--keep-runs 0`, so its protection
  assertion no longer depends on an earlier gate having published or on which of two runs written
  in the same second sorts first.
- `gc` lists every run it keeps (`within --keep-runs N`) instead of only the ones it spares, and
  puts that list in its own `kept` array, so `protected` always means retention would otherwise have
  deleted the directory. `gc --json` gains the `kept` key.
- The retained reference guide's tables of contents no longer link to sections 15 and 16, which
  were never written, and its headings no longer drop an `&` or an em dash mid-anchor, so every
  link resolves on GitHub and on the site instead of in one of the two.
- Retention orders runs and packs by the record written last (`run.json`, `pack.json`) and then
  by name, the same rule `run --resume latest`, `validate`, and `adapt` use, so a resumed run or a
  republished pack counts as the newest instead of as its old id.

## [0.1.0] - 2026-11-16

### Added

- P0–P6 pipeline: planning, fake and ComfyUI backends, deterministic postprocess, gates, review,
  caching, resume, retries, concurrency, publishing, integrity validation, retention, audio, and
  the optional Godot adapter.
- GPU-free CI plus opt-in live ComfyUI and style-LoRA training workflows.
- The original domain guide and the architecture, domain, contract, pipeline, gap-analysis,
  implementation, and operations documents.
