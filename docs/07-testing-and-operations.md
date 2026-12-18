# Testing and Operations

---

## 1. What is worth testing

The system has one external seam (`GenerationBackend`) and a large body of pure functions. That
shape dictates the strategy:

| Layer | How it is tested | Speed |
|---|---|---|
| Domain types, hashing | pure unit tests | ms |
| Planning (prompts, seeds, sizes) | unit + golden `plan.json` | ms |
| Postprocess ops | golden-file + property tests | ms |
| Gates | table-driven, one failing fixture per gate | ms |
| Recipe binder | unit tests over graph JSON | ms |
| Backend contract | **recorded** HTTP/WS fixtures, replayed | ms |
| ComfyUI adapter (live) | one smoke test, `@pytest.mark.gpu`, opt-in | minutes |
| End-to-end | `FakeBackend` → pack, determinism diff | seconds |

**Never tested:** whether the model produced *good art*. That is the review stage, and it is
human. Testing aesthetics automates the wrong thing.

---

## 2. Fixtures

Committed, tiny, and hand-made so a failure is unambiguous:

```
tests/fixtures/
├── images/
│   ├── tile_seamless_32.png        # passes seamless_tile (value ≈ 1.0)
│   ├── tile_non_seamless_32.png    # fails at ratio ≫ 1.5
│   ├── palette_exact_32.png        # only Endesga-32 colours
│   ├── palette_drift_32.png        # 3 off-palette colours → conformance fail
│   ├── walk_8f_32.png              # aligned feet, passes frames_aligned
│   ├── walk_8f_bob_32.png          # feet drift 3 px → fails
│   ├── walk_8f_empty_frame.png     # one transparent cell → error, not skip
│   ├── button_asym_64x16.png       # fails symmetry_9patch
│   ├── sphere_depth.png            # valid height field for depth_to_normal
│   └── depth_as_normal.png         # the source-guide bug → fails normal_map_valid
├── audio/
│   ├── loop_good_32s.wav           # tail/head already compatible
│   ├── loop_discontinuous.wav      # produces the source-guide swap-halves failure
│   └── clip_-0.1db.wav             # fails audio_clip
└── backend/
    ├── object_info.json            # recorded from ComfyUI 0.23.0
    ├── system_stats.json
    ├── history_success.json
    ├── history_multisave.json      # two SaveImage nodes → proves output_node selection
    └── prompt_400_node_errors.json
```

Three fixtures exist specifically to pin the gap-analysis findings: `walk_8f_bob`,
`depth_as_normal`, and `loop_discontinuous`. If someone "simplifies" the code back to the source
guide's approach, these fail.

---

## 3. The property tests that matter

Fast, high-value, and hard to fake:

1. **`palette_snap` is idempotent.** $\operatorname{snap}(\operatorname{snap}(x)) = \operatorname{snap}(x)$ for random images.
2. **`palette_snap` never invents a colour.** $\mathrm{unique}(\operatorname{snap}(x)) \subseteq P$.
3. **`plan` is byte-stable.** Two runs, identical input ⇒ identical `plan.json`.
4. **Seeds are independent.** Adding an unrelated asset does not change any existing seed.
5. **Style-hash scope.** Changing `[backend].max_concurrency` keeps the hash; changing one anchor
   changes it.
6. **Recipe binder is type-preserving.** A numeric slot yields a JSON number, not `"512"`.
7. **Pack is byte-identical on republish** (excluding `created`, `pack_id`).
8. **`frame_grid` round-trips.** Split then reassemble with no pixel change.
9. **`loop_crossfade` output length** equals $L - \text{fade}$, and the wrap delta is under the gate
   threshold for a compatible input.
10. **Gate determinism.** Same file + spec ⇒ same result, twice, no ordering dependence.

---

## 4. Contract tests for the ComfyUI adapter

Do not mock the client. Replay recorded traffic through a local HTTP server so the client's real
serialisation, URL building, and error mapping are exercised.

```python
def test_prompt_400_is_rejected_graph(replay_server):
    replay_server.queue("/prompt", status=400,
                        body=load("prompt_400_node_errors.json"))
    err = backend.submit(request)          # raises BackendError
    assert err.kind == "rejected_graph"
    assert "KSampler" in err.detail["node_errors"]
    assert not err.retryable
```

Six contract tests cover the whole external surface:

| Test | Pins |
|---|---|
| `submit` sends supplied `prompt_id` | idempotency / resume depends on it |
| 400 → `rejected_graph`, not retried | no infinite retry on a graph bug |
| binary WS frame then completion | the source guide's `json.loads` bug |
| `execution_error` → terminal `failed` | no hang |
| `history_multisave` picks declared node | not `images[0]` |
| socket disconnect → falls back to polling | WS is an optimisation |

`object_info.json` doubles as the capability-probe fixture. A test deletes a node from it and
asserts `doctor` names the missing node **and** the recipe that needs it.

---

## 5. CI

```
python -m pip install -e ".[dev]"
ruff check .                       # lint, src and tests
ruff format --check .              # formatting is checked, not just linted
mypy                               # src/sdga; sdga.model is strict (see pyproject)
python tools/model_register.py check --docs docs/09-model-register.md
pytest -m "not gpu"                # no network, no GPU, no torch; includes `slow`
sdga plan    --project examples && git diff --exit-code examples/plan.json
sdga run     --project examples --asset terrain/moss_stone
sdga publish --project examples --allow-unreviewed
sdga validate --project examples   # newest pack; no backend
python tools/gates.py p3           # the P3-P6 gates; one per phase
```

`.github/workflows/ci.yml` runs this list plus the P3–P6 end-to-end gates. The example project
selects the fake backend through `[backend] kind = "fake"` in its `sdga.toml`; there is
deliberately no `--backend` flag, because the backend is a project property rather than a
per-command one.

`.github/workflows/docs.yml` builds the MkDocs site in strict mode and deploys it to GitHub Pages
from `main`. A broken link or a stale generated register fails that job. `.github/workflows/codeql.yml`
analyses Python on pushes, pull requests, and a weekly schedule; `.github/workflows/dependency-review.yml`
fails a pull request that introduces a high-severity dependency; Dependabot proposes weekly pip and
GitHub Actions updates. `.github/workflows/release.yml` builds and checks a tagged sdist/wheel and
attaches it to the GitHub release.

Two properties make CI meaningful:

- **The environment has no ComfyUI and no torch.** Any accidental import of `comfy` fails here,
  which is how rule 1 in the architecture is enforced rather than merely stated.
- **The determinism step is a real diff**, not a hash print. If `plan.json` or a packed artifact
  changes, the build fails and shows what changed.

`.github/workflows/live.yml` is the other half: a nightly (and manually triggerable) job on a
`[self-hosted, gpu]` runner. `tools/live_smoke.py` builds a minimal two-asset project from the
example data, then runs `doctor`, `run`, `publish`, `validate`, and `adapt` against a ComfyUI
that is already listening. It reads three repository secrets — `SDGA_COMFY_URL`,
`SDGA_CKPT`, `SDGA_LORA` — and uploads the report, pack, and adapter output as an artifact. It
is the only place model or node drift is observed before a human hits it. Run the same path by
hand with:

```
SDGA_COMFY_URL=http://127.0.0.1:8188 SDGA_CKPT=sd_v1-5.safetensors \
SDGA_LORA=my_game_style.safetensors python tools/live_smoke.py --workdir /tmp/sdga-live-smoke
```

`--fake` runs the same five steps on the fake backend, using the profile's placeholder
filenames: no server, no weights, no GPU. Use it to rehearse a profile and the script itself
before spending GPU time. It proves the recipes bind and every post-generation step works; it
cannot judge pixels, so it never substitutes for the live run. CI runs it for every shipped
profile and uploads the reports as `fake-rehearsal-reports`, and `profile-report.json` is shape-checked
before it is written. Each fake run also compares its gate values with the profile's
`rehearsal-baseline.json` — the `baseline` profile keeps its file in `examples/` — so an
unintended recipe or threshold change fails CI instead of quietly producing different numbers.
The drift message names each gate that moved with its recorded and observed value, so a threshold
change is judged from the failure rather than by diffing JSON by hand. A failed rehearsal keeps
those changes in `profile-report.json` as `drift` rows (`asset`, `gate`, `expected`, `got`) next to the
error, and every step records its elapsed seconds, so the uploaded artifact says both where the
time went and why the run failed. The job page gets the same facts as a per-profile summary table,
so a slow or drifted rehearsal is visible without downloading the artifact, and the step echoes
the same table into the job log, so the console and the page agree. That table is rendered
by `tools/rehearsal_summary.py`, which is tested against healthy, failed, drifted, and unreadable
reports, so a failed rehearsal is still explained rather than silently skipped, and `--expect` fails the
step when a profile's report never arrived. `--fake --all` covers every profile in
`PROFILE_NAMES` and refuses to start when the tree and the registry disagree in either direction:
a profile directory with no entry, or an entry with no project directory or no
`PROFILE_MODELS`/`PROFILE_ASSETS`/`PROFILE_RECIPES` row. `--list` prints that registry — each
profile's checkpoint, LoRA, assets, recipes, and baseline — and writes nothing; `--list --json` is the same
rows as data, and both name a disagreement instead of raising. Baseline paths are
repository-relative, so the block pasted into a log or an issue still means something on another
checkout, and `--list` refuses `--all`, `--profile`, or `--write-baseline` rather than printing
the registry as if it had done what they ask. CI runs `--list` at the start of the rehearsal
step, so the checkpoint, LoRA, and baseline behind each profile's report are in the job log even
when the rehearsal itself fails. Inside Actions it also names the
ref, commit, and event, and links the run page where the uploaded `fake-rehearsal-reports`
artifact lives. Every report names the primary model and LoRAs the prepared project configured
(`models`), and `check_report` refuses one that omits them, so a gate value in the uploaded
artifact can be traced to the weights that produced it, and the summary table on the job page
shows the same pair per profile. The summary step fails when a fake report names a checkpoint
or LoRA other than the pair `PROFILE_MODELS` holds for that profile, so a registry row and the
profile's `sdga.toml` cannot drift apart while the page stays green; a live report is exempt,
because it names the files installed on that machine. A recipe file `PROFILE_RECIPES` names —
including the `.graph.json` beside each `.yaml` — but the profile directory does not ship is a
registry problem like a missing row, so `--all` and `--list` name it and exit 2 before any
rehearsal starts, and `prepare_project` refuses a project whose config names a model other than
the one it was told to install, so a
substitution that stops matching cannot leave every gate describing the wrong weights.
`--list` compares each profile's own `sdga.toml` with its `PROFILE_MODELS` row for the same
reason: that file is where `prepare_project` finds the names it substitutes, so a config
that already names another model is a registry problem. The summary step is red when any
report says `ok: false`, not only when one is missing or names other weights, so a failed
profile cannot leave a green page with a red row inside it, and a successful report must
list all five smoke steps before `check_report` accepts it, each with a non-negative
`seconds` value, so the totals on the page are sums of measured steps rather than
placeholders. A report whose `profile` is not the one its `sdga-rehearsal-<profile>`
directory names fails the summary too: the table, the missing-profile check, and the
weights all key off one uploaded tree, so a moved report would leave the profile it
belongs to looking present. `--list` and `--all` also name a profile whose `sdga.toml`
reads recipes from any directory other than `recipes/`, because that is where a
prepared project copies them and a config pointing elsewhere would bind none. A
successful report also names only steps the smoke runs, each at most once, so an
invented or repeated step cannot reach the page, and the summary step is red when two
reports claim the same profile: `--expect` is satisfied by any report naming it, so a
duplicate could otherwise hide a profile that never reported. A report that fails
the contract `check_report` enforces (a missing step, an untimed one, no `models`)
is named and left out of the table instead of rendered, and a report outside a
`sdga-rehearsal-<profile>` directory fails the step too, because no directory there
names the profile its row would claim. `--list` and `--all` also name a
`PROFILE_ASSETS` id the profile's `assets/world.yaml` does not declare, since that
file is what a prepared project loads, and an asset the file declares but the row
never rehearses, so the block `--list` prints stays the whole story of what a profile
carries. `prepare_project` re-reads the world file it copied and refuses a project
that no longer declares every asset the smoke is about to render. A profile with no
checked-in `rehearsal-baseline.json` is named the same way: `--all` would rehearse it
with nothing to compare, so the block `--list` prints shows the file as missing and
the command exits 2 instead of presenting a baseline that is not there. The summary
also takes `--json`, which prints the same rows as data — profile, models, result,
steps, total seconds, drift — plus the missing profiles and the problems that made
the step red, keyed by kind (a report that breaks the contract, sits outside a
rehearsal directory, names other weights, is misfiled or duplicated, or says it
failed), so a job can assert a step count, a total, or a failure without parsing the
Markdown. CI writes that document and fails the job when a profile does not time all
five steps or totals zero seconds, so the machine half of the summary is checked as
well as rendered. That document and the Markdown table are uploaded as the
`rehearsal-summary` artifact, so the timings and problem lists outlive the job log.
Both summary invocations pass `--max-seconds 300`: a profile whose rehearsal runs past
that ceiling is named in the log and as a bullet on the job page, but the step stays
green, because a shared runner varies by seconds and a red job over a timing wobble
teaches people to ignore red. A checked-in `rehearsal-baseline.json` that records an
asset the profile no longer rehearses, records nothing for one it does, or was
recorded for another profile is a registry problem like a missing baseline: `--list`
and `--all` name it and exit 2, because the drift check it drives would compare
against gates nobody measured. Every shipped baseline is covered by a test that reads
it against its `PROFILE_ASSETS` row, so that comparison cannot rot into a check of a
run the profile stopped performing.

`slow` marks tests that spawn a real `sdga` process, including the fake end-to-end smoke. The
marker shortens the local loop (`pytest -m "not slow and not gpu"`); CI runs those tests too.

### 5.1 Style-LoRA training

The licensed-dataset track lives in [`tools/lora/`](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/tree/main/tools/lora). It is deliberately
torch-free until `train` runs:

```
python tools/lora/lora.py validate --dataset my_style.yaml
python tools/lora/lora.py prepare  --dataset my_style.yaml --out lora-output/my-style
python tools/lora/lora.py train    --dataset my_style.yaml --out lora-output/my-style \
  --sd-scripts /opt/sd-scripts --run
```

The validator requires `rights_confirmed`, a training-and-derivatives licence, at least eight
hashed images, captions carrying the trigger token, and training images at least as large as the
chosen resolution. Training uses kohya's rank-8/alpha-4 recipe and checkpoints epochs 5 and 10.
`.github/workflows/lora-training.yml` is manual; it runs on a `[self-hosted, gpu, lora]` runner
and evaluates every checkpoint through `tests/test_live_comfyui.py` with the unseen assets from
the manifest. It needs the `SDGA_COMFY_URL` and `SDGA_CKPT` secrets and the
`SDGA_COMFY_LORA_DIR` and `SDGA_SD_SCRIPTS` repository variables. Gates decide shippability;
a human still compares epoch 5 and epoch 10 contact sheets for style and overfitting.

---

## 6. Operating the thing

### 6.1 Runbook

| Symptom | Diagnosis | Action |
|---|---|---|
| `doctor` says unreachable | ComfyUI not started, or bound to `127.0.0.1` on another host | Start it, or use `--listen` and the LAN URL |
| `missing_capability: <node>` | Custom node pack absent or renamed | Install the pack, or update the recipe's `requires` |
| `missing_capability: <model>` | File absent from the loader's folder | `doctor` prints which folder (checkpoints vs loras) |
| `rejected_graph` | Our bug, usually a renamed input | The 400 body is in `run.json`; fix the recipe |
| Repeated `execution_error` on one asset | Prompt/model interaction, or VRAM | Try fewer candidates / lower size; check VRAM in profile |
| Gate `palette_conformance` fails | `palette_snap` skipped, or a non-sRGB source | Check the chain order in the spec |
| Gate `seamless_tile` fails | Generated without circular padding and no tile op | Add `tile_offset_blend` or fix the recipe |
| Asset "missing" from a pack | Unapproved, rejected, or failed job | `sdga status` and the gate reasons in `run.json` |
| Second run regenerates everything | Style contract changed (expected) or cache deleted | Compare `contract_hash` in the two runs |

### 6.2 Disk growth

`runs/` grows by the full raw output of every generation and is never pruned automatically.
Retention is a deliberate command:

```
sdga gc --keep-runs 20 --keep-packs all --dry-run
```

Raw artifacts of *published* assets are kept forever (they are the audit trail). A run named by
any readable `pack.json` is therefore protected even with `--keep-runs 0`; an interrupted run
(`status: running`), run or pack directories with no record, and a pack whose `pack.json`
cannot be parsed are protected too. The dry run separates the two: runs the keep count retains
are listed as `kept` (`within --keep-runs N`), so `protected` always means "would have been
deleted". Runs and packs are ordered by the record written last (`run.json`, `pack.json`) and
then by name, the rule `run --resume latest`, `validate`, and `adapt` use; run ids differ by a
random suffix within a second, so name order is only a tie-break. The latter two are only removed
when the operator opts in explicitly: `--prune-stale`
for run or pack directories without a record, and `--force-unreadable` for packs whose provenance
cannot be read. Raw artifacts of rejected and
superseded candidates are the first to go. Cache is always safe to delete. `--json` makes the
plan diffable in CI; deletion is refused at the first filesystem error rather than continuing
over a half-removed directory.

A worked plan makes the three lists concrete. With four runs on disk — the newest, one named by a
published pack, one still `running`, and one older than the count — and `--keep-runs 1`:

```
$ sdga gc --keep-runs 1 --keep-packs all --dry-run
would delete runs/20261205T140000-ef56 (12.4 MiB)
dry run: nothing deleted; would free 12.4 MiB
protected runs/20261204T120000-9a0b (interrupted; resumable)
protected runs/20261206T090000-cd34 (published by pack-20261206T091500)
kept runs/20261207T101500-ab12 (within --keep-runs 1)
```

The four runs appear once each — one `kept` by the count, two `protected` for reasons retention can
verify, one target — and `--json` reports the same groups as `kept`, `protected`, and `targets`.
Names are alphabetical within a list; `run.json`'s record time, not the name, decides which run the
count treats as newest. `--keep-packs all` makes every pack ineligible, and packs retained by a
count are counted in `kept_packs` rather than listed one by one. `tests/test_p6.py` compares this
block with `GcResult.render()`, so the sample cannot drift from the command.

### 6.3 Upgrading models or ComfyUI

Changing a checkpoint, LoRA, node pack, or ComfyUI version changes `profile_hash`, which
invalidates the cache by design. The safe sequence:

1. `sdga doctor` → record the new profile.
2. `sdga run --asset <one representative asset of each kind> --no-cache` into a scratch pack.
3. Diff the gates: a *passing* asset whose gate values move materially is a style drift signal
   even if it still passes.
4. Run `sdga validate` on the previous pack to confirm the old one still verifies.
5. Only then run the full pack with the new profile. Never regenerate a shipped pack in place —
   publish a new `pack_id`.

### 6.4 Secrets and network

The generator itself has none. The backend URL is the only network endpoint; it is configurable
and defaults to loopback. No telemetry, no model downloads at runtime (models are ComfyUI's
responsibility). A pack contains art, hashes, and prompts — treat prompts as public when choosing
what to generate. The opt-in workflows read repository secrets and variables for the live server
and model filenames; they are not available to the generator process on a laptop.

---

## 7. Observability

- **`run.json` is the log.** Structured, complete, and replayable. Console output is a summary of
  it, never the source of truth.
- **Progress** is one line per job: `[3/40] terrain/moss_stone … running (12s, step 14/25)`.
- **A failed gate prints the measurement**, not just the name: `seamless_tile 4.31 > 1.5`.
- **Exit codes are contract** (see [03-contracts-and-schemas.md §8](03-contracts-and-schemas.md)):
  scripts distinguish "art rejected" (1) from "backend down" (3).
