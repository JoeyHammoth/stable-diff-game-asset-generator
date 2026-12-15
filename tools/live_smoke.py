#!/usr/bin/env python3
"""End-to-end smoke against a real ComfyUI server.

The GPU-free CI job proves the *contract*. This script proves the other half: a real
server, real weights, real node names, and a published pack that validates after the
backend is no longer needed.

Each profile runs the assets its installed adapter can actually produce: the terrain profiles
run a terrain tile and its derived normal map, and the spritesheet profile runs one 4x4 sheet.
Every recipe needs only the checkpoint and the style LoRA, which keeps the job runnable on a
small GPU while still exercising generation, postprocess, gates, publish, manifest
verification, and the Godot adapter.

Required environment:

    SDGA_COMFY_URL   e.g. http://127.0.0.1:8188
    SDGA_CKPT        checkpoint filename installed in ComfyUI
    SDGA_LORA        style LoRA filename installed in ComfyUI

Run it by hand:

    SDGA_COMFY_URL=http://127.0.0.1:8188 \
    SDGA_CKPT=sd_v1-5.safetensors \
    SDGA_LORA=my_style.safetensors \
    python tools/live_smoke.py --workdir /tmp/sdga-live-smoke

`--profile flux2-klein-4b`, `--profile flux2-klein-base-4b`, and
`--profile flux2-klein-base-4b-sprites` swap the baseline project for a checked-in FLUX.2
profile. All of them still need `SDGA_CKPT` and `SDGA_LORA`; the profile only supplies
placeholder filenames.

`--dry-run` prepares the project without contacting ComfyUI.

`--fake` keeps the profile's recipes and assets but runs the same doctor → run → publish →
validate → adapt path on the fake backend. It rehearses the smoke itself and a profile's graph
binding on any machine, and it cannot judge pixels: only the live run does that. A fake run also
compares its gate values with the profile's checked-in `rehearsal-baseline.json` (the `baseline`
profile keeps its file in `examples/`), so a recipe or threshold change that nobody intended fails
instead of passing quietly. The report times every step, and a drift failure records the changed
gates as `drift` rows next to the error. It also names the primary model and LoRAs the prepared
project configured, so a gate value can be traced to the weights that produced it.

`--fake --all` rehearses every shipped profile in one command, each into
`<workdir>/sdga-rehearsal-<profile>`, which is the layout CI's artifact and summary expect. It
refuses to start when `profiles/` and the registry tables disagree in either direction: a profile
directory with no `PROFILE_NAMES` entry, or an entry with no project directory or no
`PROFILE_MODELS`/`PROFILE_ASSETS`/`PROFILE_RECIPES` row. A listed profile with a missing row used to
fail later with a `KeyError` or `FileNotFoundError`; now the disagreement is named before anything
starts.

`--list` prints that registry instead of running anything: each profile's checkpoint, LoRA,
assets, recipes, and rehearsal baseline, with any disagreement named first. It writes nothing,
needs no server, and `--list --json` is the same rows as data. Baseline paths are
repository-relative, so the block pasted into a log or an issue means the same thing on another
checkout, and a flag that would make the command act (`--all`, `--profile`, `--write-baseline`)
is refused rather than quietly ignored. A recipe file the registry names but the profile
directory does not ship is a registry problem, so `--list` and `--all` both name it and
exit 2 instead of rehearsing a profile whose copy would fail. The same check covers the
profile's own `sdga.toml`: it must name the checkpoint and LoRA its `PROFILE_MODELS` row
holds, because `prepare_project` can only substitute the names it finds there, and it
must read its recipes from `recipes/`, the directory a prepared project copies them into.
`PROFILE_ASSETS` is checked against the profile's `assets/world.yaml` in both
directions for the same reason: that file is what a prepared project loads, so an
asset id the registry lists but the file does not declare names nothing, while an
asset the file declares but the row never rehearses would be shipped and never
rendered. `prepare_project` re-reads the file it copied, so a project that lost an
asset on the way is refused before the first step. A profile with no checked-in
`rehearsal-baseline.json` is named too: `--all` would rehearse it with nothing to
compare its gates against. A baseline that still records an asset the profile no
longer rehearses, records nothing for one it does, or carries another profile's
name is named for the same reason: the drift check it drives would compare
against gates nobody measured.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from sdga.config import load_config
from sdga.errors import SdgaError
from sdga.pack import latest_pack

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = REPO_ROOT / "examples"
PROFILES = REPO_ROOT / "profiles"
PROFILE_NAMES = (
    "baseline",
    "flux2-klein-4b",
    "flux2-klein-base-4b",
    "flux2-klein-base-4b-sprites",
)
# The placeholder filenames each profile ships with. prepare_project substitutes the real
# ones, so the pair is selected per profile rather than assuming a single FLUX checkpoint.
PROFILE_MODELS = {
    "baseline": ("sd_v1-5.safetensors", "example_style.safetensors"),
    "flux2-klein-4b": ("flux2-klein-4b.safetensors", "flux2_pixel_art.safetensors"),
    "flux2-klein-base-4b": (
        "flux2-klein-base-4b.safetensors",
        "flux2_pixel_art.safetensors",
    ),
    "flux2-klein-base-4b-sprites": (
        "flux2-klein-base-4b.safetensors",
        "pixel_spritesheet.safetensors",
    ),
}

TERRAIN_ASSETS = ("terrain/moss_stone", "terrain/moss_stone_normal")
SHEET_ASSETS = ("char/hero_sheet",)
TERRAIN_RECIPES = (
    "terrain_tile.yaml",
    "terrain_tile.graph.json",
    "normal_map.yaml",
    "normal_map.graph.json",
)
SHEET_RECIPES = ("sprite_sheet.yaml", "sprite_sheet.graph.json")
# A smoke runs what its adapter can actually produce: a terrain LoRA has no reason to render a
# 4x4 spritesheet, and a spritesheet LoRA cannot make a seamless tile.
PROFILE_ASSETS = {
    "baseline": TERRAIN_ASSETS,
    "flux2-klein-4b": TERRAIN_ASSETS,
    "flux2-klein-base-4b": TERRAIN_ASSETS,
    "flux2-klein-base-4b-sprites": SHEET_ASSETS,
}
PROFILE_RECIPES = {
    "baseline": TERRAIN_RECIPES,
    "flux2-klein-4b": TERRAIN_RECIPES,
    "flux2-klein-base-4b": TERRAIN_RECIPES,
    "flux2-klein-base-4b-sprites": SHEET_RECIPES,
}
REFERENCES = ("concepts/cleaned/dungeon_floor.png", "palettes/example16.png")


BASELINE_NAME = "rehearsal-baseline.json"
# The artifact a reviewer reads, and the name CI's globs and `rehearsal_summary.py` look for.
REPORT_NAME = "profile-report.json"
REPORT_SCHEMA = 1
# The keys every consumer reads. `steps` exists only on success, and a failed report must carry
# the error that stopped it, so nobody has to guess what a partial report means.
REPORT_KEYS = ("schema", "ok", "fake", "profile", "project", "models")
# Every step a successful smoke claims to run. A report missing one describes a
# different run than the pipeline performs, so it is refused rather than counted.
SMOKE_STEPS = ("doctor", "run", "publish", "validate", "adapt")


try:
    from tools.runner_check import RunnerError, check_environment, probe
# `python tools/live_smoke.py` puts `tools/` on sys.path, not the repository root, so the
# package import can fail where the module import cannot. Both name the same file.
except ImportError:  # pragma: no cover - which one wins depends on how the script is called
    from runner_check import RunnerError, check_environment, probe  # type: ignore[no-redef]


class SmokeError(RuntimeError):
    """A step failed; the message is the useful part, not a traceback."""

    def __init__(self, message: str, *, report: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        # A failure after the run step has gate values worth keeping, so carry the partial
        # report to the writer instead of replacing it with the error alone.
        self.report = report


def check_report(report: Mapping[str, Any]) -> None:
    """Refuse to write a report a consumer cannot read: the shape is a contract (#29)."""
    missing = [key for key in REPORT_KEYS if key not in report]
    if missing:
        raise SmokeError(f"report is missing {', '.join(missing)}")
    if report["schema"] != REPORT_SCHEMA:
        raise SmokeError(f"report schema {report['schema']!r} is not {REPORT_SCHEMA}")
    models = report["models"]
    if not isinstance(models, Mapping) or not models.get("checkpoint"):
        raise SmokeError("report models must name the checkpoint the run used")
    if not isinstance(models.get("loras"), list):
        raise SmokeError("report models.loras must be a list")
    if report["ok"]:
        steps = report.get("steps")
        if not isinstance(steps, list):
            raise SmokeError("a successful report must list the steps it ran")
        # A step has to name itself before any check below can talk about it, so the
        # names are read once here rather than guarded at every use.
        names: list[str] = []
        for step in steps:
            if not isinstance(step, Mapping) or not isinstance(step.get("step"), str):
                raise SmokeError("every step in a successful report must name the step it timed")
            names.append(step["step"])
        # A name the pipeline does not run is not a step a reader can place, and a step
        # listed twice would be counted twice in the total the summary prints.
        unknown = list(dict.fromkeys(name for name in names if name not in SMOKE_STEPS))
        if unknown:
            raise SmokeError(
                "a successful report names steps the smoke does not run: " + ", ".join(unknown)
            )
        repeated = [name for name in SMOKE_STEPS if names.count(name) > 1]
        if repeated:
            raise SmokeError(
                "a successful report must time each step once; repeated " + ", ".join(repeated)
            )
        skipped = [name for name in SMOKE_STEPS if name not in names]
        if skipped:
            raise SmokeError(
                "a successful report must list every smoke step; missing " + ", ".join(skipped)
            )
        # A step without a measured time is not a step the summary can add up, so the
        # report that claims success has to time each one it ran.
        for step in steps:
            seconds = step.get("seconds")
            if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
                raise SmokeError(
                    f"step {step['step']!r} must record its seconds as a number, not {seconds!r}"
                )
            if seconds < 0:
                raise SmokeError(
                    f"step {step['step']!r} must record a non-negative time, not {seconds}s"
                )
    # A live result without the machine that produced it cannot be compared with another
    # run or reproduced later, and a rehearsal has no such machine to name (#29).
    environment = report.get("environment")
    if report["fake"]:
        if environment is not None:
            raise SmokeError("a fake report must not carry a server environment")
    elif report["ok"]:
        if environment is None:
            raise SmokeError("a live report must record the environment the run saw")
        try:
            check_environment(environment)
        except RunnerError as exc:
            raise SmokeError(f"report environment is not usable: {exc}") from None
    # A live run compares its gates with the committed fake baseline instead of failing on
    # drift, because real pixels legitimately differ. The block is what makes the difference
    # visible in the uploaded artifact, so a block that cannot be read is refused (#29).
    comparison = report.get("baseline")
    if comparison is not None:
        if report["fake"]:
            raise SmokeError("a fake report fails on drift; it does not carry a comparison block")
        if not isinstance(comparison, Mapping):
            raise SmokeError("report baseline must be an object")
        if not isinstance(comparison.get("path"), str) or not comparison["path"]:
            raise SmokeError("report baseline must name the file it compared against")
        rows = comparison.get("rows")
        if not isinstance(rows, list):
            raise SmokeError("report baseline.rows must be a list")
        matched, changed = comparison.get("matched"), comparison.get("changed")
        for name, value in (("matched", matched), ("changed", changed)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise SmokeError(f"report baseline.{name} must be a count, not {value!r}")
        if matched + changed != len(rows):
            raise SmokeError(
                f"report baseline counts {matched} matched and {changed} changed, "
                f"but lists {len(rows)} gate(s)"
            )
        for row in rows:
            if not isinstance(row, Mapping) or not row.get("asset") or not row.get("gate"):
                raise SmokeError("every baseline row must name its asset and gate")
            if not isinstance(row.get("match"), bool):
                raise SmokeError(
                    f"baseline row {row['asset']}/{row['gate']} must say whether it matched"
                )
        if changed != sum(1 for row in rows if not row["match"]):
            raise SmokeError("report baseline.changed must count the rows that did not match")
    if not report["ok"] and not report.get("error"):
        raise SmokeError("a failed report must carry the error that stopped it")


def _write_report(path: Path, report: dict[str, Any]) -> None:
    check_report(report)
    path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")


def profile_dir(profile: str) -> Path:
    """Where a profile's checked-in files live."""
    return EXAMPLES if profile == "baseline" else PROFILES / profile


def _shipped_profiles(root: Path) -> list[str]:
    """Every project directory under `root`: a shipped profile carries an `sdga.toml`."""
    if not root.is_dir():
        return []
    return sorted(path.name for path in root.iterdir() if (path / "sdga.toml").is_file())


def unregistered_profiles(root: Path | None = None) -> list[str]:
    """Shipped profile directories with no entry in `PROFILE_NAMES`.

    `--all` iterates `PROFILE_NAMES`, so a directory the tuple does not list is rehearsed by
    nobody. Left alone, that only surfaces in the summary step, after every other profile
    has already spent its time.
    """
    return [name for name in _shipped_profiles(root or PROFILES) if name not in PROFILE_NAMES]


def _profile_gaps(profile: str, directory: Path | None = None) -> list[str]:
    """Where a profile's project directory and the registry tables disagree.

    `prepare_project` passes the directory it copies from, so a caller that redirects
    `profile_dir` to another baseline does not fail this check on a file it never reads.
    """
    gaps: list[str] = []
    if directory is None:
        directory = profile_dir(profile)
    if not (directory / "sdga.toml").is_file():
        gaps.append(f"no project directory at {directory.as_posix()}")
    tables = (
        ("PROFILE_MODELS", PROFILE_MODELS),
        ("PROFILE_ASSETS", PROFILE_ASSETS),
        ("PROFILE_RECIPES", PROFILE_RECIPES),
    )
    gaps.extend(f"missing from {name}" for name, table in tables if profile not in table)
    # A row without the file it names only fails later, when `prepare_project` copies the
    # recipes one at a time; naming it here fails the step before any rehearsal starts.
    gaps.extend(
        f"recipes/{recipe} is missing from the profile directory"
        for recipe in PROFILE_RECIPES.get(profile, ())
        if not (directory / "recipes" / recipe).is_file()
    )
    # `prepare_project` copies `assets/world.yaml` whole and the smoke renders the ids in
    # `PROFILE_ASSETS`, so an id only the registry names sends the run after an asset the
    # prepared project never loads. Naming it here fails before anything is copied.
    world = directory / "assets" / "world.yaml"
    if not world.is_file():
        gaps.append("assets/world.yaml is missing from the profile directory")
    else:
        try:
            declared = _config_assets(directory)
        except (OSError, yaml.YAMLError) as exc:
            gaps.append(f"assets/world.yaml could not be read: {exc}")
        else:
            gaps.extend(
                f"assets/world.yaml does not declare {asset}"
                for asset in PROFILE_ASSETS.get(profile, ())
                if asset not in declared
            )
            # The other direction: the row is what `--list` prints as the profile's smoke,
            # so an asset the file ships but the row leaves out would be prepared and never
            # rendered, and the row would understate what the profile carries.
            gaps.extend(
                f"assets/world.yaml declares {asset}, which PROFILE_ASSETS never rehearses"
                for asset in declared
                if asset not in PROFILE_ASSETS.get(profile, ())
            )
    if (directory / "sdga.toml").is_file():
        # `prepare_project` substitutes the registry pair into this file, so a config
        # that already names something else would make every gate describe other
        # weights. Reading it here names that drift before anything is copied. The same
        # read says where the project will look for recipes: `prepare_project` copies
        # them into `recipes/`, so a config that reads another directory binds none.
        expected = PROFILE_MODELS.get(profile)
        try:
            shipped = _config_models(directory) if expected is not None else None
            recipes_dir = _config_recipes_dir(directory)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            gaps.append(f"sdga.toml could not be read: {exc}")
        else:
            if expected is not None and shipped != {
                "checkpoint": expected[0],
                "loras": [expected[1]],
            }:
                assert shipped is not None
                gaps.append(
                    f"sdga.toml names {shipped['checkpoint']!r} with LoRAs "
                    f"{shipped['loras']!r}, not {expected[0]!r} with {[expected[1]]!r}"
                )
            if recipes_dir != "recipes":
                gaps.append(
                    f"sdga.toml reads recipes from {recipes_dir!r}, but a rehearsal "
                    "copies them to 'recipes'"
                )
    return gaps


def baseline_gaps(profile: str, directory: Path | None = None) -> list[str]:
    """Where a profile's fake baseline is missing or no longer describes its smoke.

    `--all` runs each profile's fake rehearsal to catch gate drift, and `--list` prints
    the baseline that check reads. With the file gone, both claims are false while the
    block still reads as a green registry, so the gap is named where the registry is
    read. A baseline that records an asset the profile dropped, records nothing for one
    it runs, or carries another profile's name is the same kind of gap: the drift check
    it drives would compare against gates nobody measured, and report a change in a run
    that never happens. This is kept out of `_profile_gaps` because a live smoke needs no
    baseline.
    """
    directory = profile_dir(profile) if directory is None else directory
    path = directory / BASELINE_NAME
    if not (directory / "sdga.toml").is_file():
        return []
    if not path.is_file():
        return [f"{BASELINE_NAME} is missing, so a fake rehearsal has no gates to compare"]
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"{BASELINE_NAME} could not be read: {exc}"]
    if not isinstance(document, Mapping):
        return [f"{BASELINE_NAME} is not a baseline object"]
    gaps: list[str] = []
    if document.get("schema") != 1:
        gaps.append(f"{BASELINE_NAME} is schema {document.get('schema')!r}, not 1")
    recorded = document.get("profile")
    if recorded != profile:
        gaps.append(f"{BASELINE_NAME} records profile {recorded!r}, not {profile!r}")
    recorded_assets = document.get("assets")
    if not isinstance(recorded_assets, Mapping):
        return [*gaps, f"{BASELINE_NAME} records no assets to compare"]
    expected = PROFILE_ASSETS.get(profile, ())
    gaps.extend(
        f"{BASELINE_NAME} records {asset}, which the smoke no longer runs"
        for asset in sorted(set(recorded_assets) - set(expected))
    )
    gaps.extend(
        f"{BASELINE_NAME} records nothing for {asset}"
        for asset in expected
        if asset not in recorded_assets
    )
    return gaps


def registry_problems(root: Path | None = None) -> list[str]:
    """Every disagreement between `profiles/` and the registry tables, one line each.

    Both directions matter: an unlisted directory would be rehearsed by nobody, while a listed
    profile with no directory or no table row fails several steps later with a `KeyError` or
    `FileNotFoundError`. A recipe row whose file the directory does not ship is the same
    kind of gap, and a cheap one to find before a rehearsal copies anything, as is a
    config that already names another model than the row does or reads its recipes
    from another directory. A profile with no rehearsal baseline is the same kind of
    gap, because the fake rehearsal it claims would have nothing to compare against,
    and so is a baseline that records another profile or an asset the smoke no
    longer runs.
    `--all` and `--list` name the disagreement before starting.
    """
    listed = [
        f"{name}: profile directory has no PROFILE_NAMES entry"
        for name in unregistered_profiles(root)
    ]
    return listed + [
        f"{profile}: {gap}"
        for profile in PROFILE_NAMES
        for gap in (*_profile_gaps(profile), *baseline_gaps(profile))
    ]


def display_path(path: Path) -> str:
    """A path as a reader elsewhere should see it: repository-relative when it is in the tree.

    `--list` output goes into CI logs and issue comments, where an absolute path from one
    machine says nothing about the file's place in the repository. A redirected profile
    directory lives outside the tree and keeps its full path.
    """
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def profile_rows() -> list[dict[str, Any]]:
    """One row per registered profile: the models, assets, and baseline a rehearsal uses."""
    rows: list[dict[str, Any]] = []
    for name in PROFILE_NAMES:
        baseline = profile_dir(name) / BASELINE_NAME
        checkpoint, lora = PROFILE_MODELS[name]
        rows.append(
            {
                "profile": name,
                "checkpoint": checkpoint,
                "lora": lora,
                "assets": list(PROFILE_ASSETS[name]),
                "recipes": list(PROFILE_RECIPES[name]),
                "baseline": display_path(baseline),
                "baseline_present": baseline.is_file(),
            }
        )
    return rows


def print_profiles(rows: Sequence[Mapping[str, Any]]) -> None:
    """The registry as a human reads it: one block per profile, no table to squint at."""
    for row in rows:
        state = "present" if row["baseline_present"] else "missing"
        print(row["profile"])
        print(f"  checkpoint: {row['checkpoint']}")
        print(f"  lora:       {row['lora']}")
        print(f"  assets:     {', '.join(row['assets'])}")
        print(f"  recipes:    {', '.join(row['recipes'])}")
        print(f"  baseline:   {row['baseline']} ({state})")


def _print_registry_problems(problems: Sequence[str]) -> None:
    print("profile registry problems:", file=sys.stderr)
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    print(
        "keep profiles/, PROFILE_NAMES, PROFILE_MODELS, PROFILE_ASSETS, and PROFILE_RECIPES in "
        "step, then run --list again",
        file=sys.stderr,
    )


def gate_snapshot(run_record: Mapping[str, Any]) -> dict[str, Any]:
    """The gates a run measured, in a shape that diffs cleanly across machines.

    Floats are rounded because a platform may differ in the last bits of a division; the value
    being compared is a gate measurement, not a hash.
    """
    assets: dict[str, Any] = {}
    for job in run_record.get("jobs", []):
        if job.get("status") != "accepted":
            continue
        gates: dict[str, Any] = {}
        for gate in job.get("gates", []):
            value = gate.get("value")
            if isinstance(value, float):
                value = round(value, 3)
            gates[str(gate["gate"])] = {"status": gate["status"], "value": value}
        assets[str(job["asset_id"])] = dict(sorted(gates.items()))
    return dict(sorted(assets.items()))


def _newest_run_record(project: Path) -> dict[str, Any]:
    runs = sorted((project / "runs").glob("*/run.json"), key=lambda path: path.stat().st_mtime_ns)
    if not runs:
        raise SmokeError(f"no run.json under {project / 'runs'}")
    return json.loads(runs[-1].read_text(encoding="utf-8"))


def write_baseline(profile: str, assets: Mapping[str, Any]) -> Path:
    """Record the fake backend's gate values for a profile, for the next rehearsal to compare."""
    path = profile_dir(profile) / BASELINE_NAME
    document = {"schema": 1, "backend": "fake", "profile": profile, "assets": assets}
    path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _gate_line(entry: Mapping[str, Any] | None) -> str:
    """One side of a drift report: what the gate said and measured."""
    if entry is None:
        return "absent"
    return f"{entry.get('status')} {json.dumps(entry.get('value'), sort_keys=True)}"


def baseline_comparison(profile: str, assets: Mapping[str, Any]) -> dict[str, Any]:
    """Every gate a run measured, next to the value the committed fake baseline recorded.

    A fake rehearsal fails on a difference, because the fake backend is deterministic. A live
    run cannot: real pixels move a measurement. So the live report carries the same rows with a
    `match` flag, and a reviewer reads which gates moved instead of diffing two files by hand.
    """
    path = profile_dir(profile) / BASELINE_NAME
    present = path.is_file()
    if not present:
        # No committed baseline means nothing to compare. Listing every measured gate as
        # changed would report a difference nobody recorded.
        return {
            "path": display_path(path),
            "present": False,
            "rows": [],
            "matched": 0,
            "changed": 0,
        }
    expected = json.loads(path.read_text(encoding="utf-8")).get("assets", {})
    rows = [
        {
            "asset": asset,
            "gate": gate,
            "expected": expected.get(asset, {}).get(gate),
            "got": assets.get(asset, {}).get(gate),
            "match": expected.get(asset, {}).get(gate) == assets.get(asset, {}).get(gate),
        }
        for asset in sorted(set(expected) | set(assets))
        for gate in sorted(set(expected.get(asset, {})) | set(assets.get(asset, {})))
    ]
    changed = sum(1 for row in rows if not row["match"])
    return {
        "path": display_path(path),
        "present": present,
        "rows": rows,
        "matched": len(rows) - changed,
        "changed": changed,
    }


def baseline_drift(profile: str, assets: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The gates that disagree with the committed fake baseline, one row per change."""
    return [
        {
            "asset": row["asset"],
            "gate": row["gate"],
            "expected": row["expected"],
            "got": row["got"],
        }
        for row in baseline_comparison(profile, assets)["rows"]
        if not row["match"]
    ]


def _drift_message(profile: str, drift: list[Mapping[str, Any]]) -> str:
    """The one-line failure: what moved and how, from the structured rows."""
    path = profile_dir(profile) / BASELINE_NAME
    # A bare list of names says work happened; the two values say what to review, so a threshold
    # change is judged from the failure rather than by re-running and diffing JSON by hand.
    detail = "; ".join(
        f"{row['asset']}/{row['gate']}: expected {_gate_line(row['expected'])},"
        f" got {_gate_line(row['got'])}"
        for row in drift[:5]
    )
    if len(drift) > 5:
        detail += f"; and {len(drift) - 5} more"
    return (
        f"gate drift against {path.as_posix()}: {detail}"
        " (re-record with --fake --write-baseline only when the change is intended)"
    )


def compare_baseline(profile: str, assets: Mapping[str, Any]) -> None:
    """Fail on gate drift from the committed fake baseline, naming what moved and how."""
    drift = baseline_drift(profile, assets)
    if drift:
        raise SmokeError(_drift_message(profile, drift))


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def _config_models(directory: Path) -> dict[str, Any]:
    """The checkpoint and LoRAs a profile's `sdga.toml` names, as the file spells them.

    `load_config` opens the palette and other relative files, which a profile directory
    does not ship (a prepared project copies them in), so a check of a profile reads its
    table alone rather than failing on a file the rehearsal supplies later.
    """
    with (directory / "sdga.toml").open("rb") as handle:
        document = tomllib.load(handle)
    style = document.get("style") or {}
    external = style.get("external_model") or {}
    loras = [lora for lora in style.get("loras") or [] if isinstance(lora, Mapping)]
    return {
        "checkpoint": style.get("checkpoint") or external.get("file") or "",
        "loras": [lora.get("name") for lora in loras],
    }


def _config_recipes_dir(directory: Path) -> str:
    """Where a profile's `sdga.toml` says its recipes live, spelled as the file does.

    `prepare_project` copies `PROFILE_RECIPES` into `recipes/` in the prepared project,
    so a profile that reads another directory would bind nothing there and fail at plan
    time, after the copy.
    """
    with (directory / "sdga.toml").open("rb") as handle:
        document = tomllib.load(handle)
    project = document.get("project") or {}
    return str(project.get("recipes_dir") or "recipes")


def _config_assets(directory: Path) -> list[str]:
    """The asset ids a profile's `assets/world.yaml` declares, in file order.

    `PROFILE_ASSETS` is what the smoke renders and what `--list` prints, so the two have to
    name the same assets: `prepare_project` copies this file unchanged, and a run that asks
    for an id the file does not declare renders nothing for it.
    """
    document = yaml.safe_load((directory / "assets" / "world.yaml").read_text(encoding="utf-8"))
    assets = (document or {}).get("assets") or []
    return [str(asset["id"]) for asset in assets if isinstance(asset, Mapping) and asset.get("id")]


def project_models(project: Path) -> dict[str, Any]:
    """The models the prepared project's config names: what a run will actually load.

    Read from the project rather than from the caller's arguments, so a report describes the
    config `sdga run` read, including a custom-node model that replaces a checkpoint.
    """
    style = load_config(project).style
    external = style.external_model
    primary = style.checkpoint or (external.file if external is not None else "")
    return {"checkpoint": primary, "loras": [lora.name for lora in style.loras]}


def prepare_project(
    workdir: Path,
    *,
    url: str,
    checkpoint: str,
    lora: str,
    profile: str = "baseline",
    force: bool = False,
    fake: bool = False,
) -> Path:
    """Create the smallest project that still exercises real generation and validation."""
    if profile not in PROFILE_NAMES:
        raise SmokeError(f"unknown profile {profile!r}; choose one of {', '.join(PROFILE_NAMES)}")
    source = EXAMPLES if profile == "baseline" else PROFILES / profile
    gaps = _profile_gaps(profile, source)
    if gaps:
        raise SmokeError(f"profile {profile!r} is incomplete: " + "; ".join(gaps))
    workdir = Path(workdir)
    project = workdir / "project"
    if project.exists():
        if not force:
            raise SmokeError(f"{project} already exists; pass --force or use a new --workdir")
        shutil.rmtree(project)
    project.mkdir(parents=True)

    old_checkpoint, old_lora = PROFILE_MODELS[profile]
    _copy(source / "sdga.toml", project / "sdga.toml")
    _copy(source / "assets" / "world.yaml", project / "assets" / "world.yaml")
    # The copy is the only thing that puts the world file into the project, and the run asks
    # for the ids in `PROFILE_ASSETS`, so the check is made on the copy the steps will read
    # rather than only on the file it came from.
    copied = _config_assets(project)
    unrendered = [asset for asset in PROFILE_ASSETS[profile] if asset not in copied]
    if unrendered:
        raise SmokeError(
            "prepared project's assets/world.yaml does not declare " + ", ".join(unrendered)
        )
    for relative in REFERENCES:
        _copy(EXAMPLES / relative, project / relative)
    for name in PROFILE_RECIPES[profile]:
        _copy(source / "recipes" / name, project / "recipes" / name)
    if profile != "baseline":
        # Keep the commented policy usable when a project enables it. The root register is
        # the single source of truth; the profile never carries a machine-local copy.
        _copy(REPO_ROOT / "model-register.yaml", project / "model-register.yaml")

    config_path = project / "sdga.toml"
    text = config_path.read_text(encoding="utf-8")
    ws_url = url.replace("https://", "wss://").replace("http://", "ws://").rstrip("/") + "/ws"
    substitutions = [
        ('url = "http://127.0.0.1:8188"', f'url = "{url}"'),
        ('ws_url = "ws://127.0.0.1:8188/ws"', f'ws_url = "{ws_url}"'),
        (f'"{old_checkpoint}"', f'"{checkpoint}"'),
        (f'"{old_lora}"', f'"{lora}"'),
    ]
    if fake and profile != "baseline":
        # A rehearsal keeps the profile's recipes and assets and drops the server, so the same
        # five steps run here. The baseline is fake already; a profile has to be flipped.
        substitutions.append(('kind = "comfyui"', 'kind = "fake"'))
    elif not fake and profile == "baseline":
        substitutions.insert(0, ('kind = "fake"', 'kind = "comfyui"'))
    for old, new in substitutions:
        if old not in text:
            raise SmokeError(f"{source.name}/sdga.toml no longer contains {old!r}")
        # Replace every occurrence: filenames can also appear in [licensing.aliases].
        text = text.replace(old, new)
    backend_kind = "fake" if fake else "comfyui"
    if f'kind = "{backend_kind}"' not in text:
        raise SmokeError(f"{source.name}/sdga.toml is not a {backend_kind} profile")
    config_path.write_text(text, encoding="utf-8")
    # The substitutions are the only thing that puts the real filenames in the project. A
    # config that still names another model would make every gate describe other weights.
    installed = project_models(project)
    if installed != {"checkpoint": checkpoint, "loras": [lora]}:
        raise SmokeError(
            f"{source.name}/sdga.toml names {installed['checkpoint']!r} with LoRAs "
            f"{installed['loras']!r}, not {checkpoint!r} with {[lora]!r}: a substitution "
            "no longer matches the profile"
        )
    return project


def _run(command: list[str], *, cwd: Path) -> tuple[str, float]:
    """Run one step and return its stdout with how long it took."""
    started = time.monotonic()
    print("+ " + " ".join(command), flush=True)
    result = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )
    elapsed = round(time.monotonic() - started, 1)
    if result.stdout.strip():
        print(result.stdout.rstrip(), flush=True)
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr.rstrip(), file=sys.stderr, flush=True)
        raise SmokeError(f"command failed ({result.returncode}) after {elapsed}s: {command}")
    print(f"  ok in {elapsed}s", flush=True)
    return result.stdout, elapsed


def _newest_pack(project: Path) -> Path:
    """The pack the smoke just published, by the rule `sdga validate` and `adapt` use."""
    try:
        return latest_pack(load_config(project))
    except SdgaError as exc:
        raise SmokeError(f"no published pack under {project / 'packs'}") from exc


def run_smoke(
    project: Path,
    *,
    workdir: Path,
    profile: str = "baseline",
    fake: bool = False,
    check_baseline: bool = True,
    environment: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the smoke path and return the report written next to the workdir."""
    sdga = [sys.executable, "-m", "sdga"]
    assets = PROFILE_ASSETS[profile]
    report: dict[str, Any] = {
        "schema": REPORT_SCHEMA,
        "ok": False,
        "fake": fake,
        "profile": profile,
        "project": str(project),
        "workdir": str(workdir),
        "models": project_models(project),
        "assets": list(assets),
        "steps": [],
    }
    if environment is not None:
        report["environment"] = dict(environment)

    doctor, seconds = _run([*sdga, "doctor", "--project", str(project), "--json"], cwd=REPO_ROOT)
    report["doctor"] = json.loads(doctor)
    report["steps"].append({"step": "doctor", "ok": True, "seconds": seconds})

    asset_args = [part for asset in assets for part in ("--asset", asset)]
    _, seconds = _run([*sdga, "run", "--project", str(project), *asset_args], cwd=REPO_ROOT)
    report["steps"].append({"step": "run", "ok": True, "seconds": seconds})
    report["gates"] = gate_snapshot(_newest_run_record(project))
    if not fake:
        # A live run keeps the comparison instead of failing on it: the artifact is how a
        # reviewer sees which gates moved against the fake baseline (#29).
        report["baseline"] = baseline_comparison(profile, report["gates"])
    if fake and check_baseline:
        drift = baseline_drift(profile, report["gates"])
        if drift:
            # Keep the rows in the report so the uploaded artifact explains the failure.
            report["drift"] = drift
            raise SmokeError(_drift_message(profile, drift), report=report)

    _, seconds = _run(
        [*sdga, "publish", "--project", str(project), "--allow-unreviewed"], cwd=REPO_ROOT
    )
    pack = _newest_pack(project)
    report["pack"] = str(pack)
    report["steps"].append({"step": "publish", "ok": True, "seconds": seconds})

    _, seconds = _run([*sdga, "validate", "--project", str(project), str(pack)], cwd=REPO_ROOT)
    report["steps"].append({"step": "validate", "ok": True, "seconds": seconds})

    adapt_dir = workdir / "godot"
    _, seconds = _run(
        [
            *sdga,
            "adapt",
            "--project",
            str(project),
            "--pack",
            str(pack),
            "--out",
            str(adapt_dir),
        ],
        cwd=REPO_ROOT,
    )
    report["adapt"] = str(adapt_dir)
    report["steps"].append({"step": "adapt", "ok": True, "seconds": seconds})
    report["ok"] = True
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--workdir",
        type=Path,
        default=None,
        help="keep the generated project and pack here (default: a new temp directory)",
    )
    parser.add_argument("--force", action="store_true", help="replace an existing project dir")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="prepare the project and print the commands without running them",
    )
    parser.add_argument(
        "--fake",
        action="store_true",
        help="run every step on the fake backend: no server, weights, or GPU",
    )
    parser.add_argument(
        "--write-baseline",
        action="store_true",
        help="record this fake run's gate values as the profile's rehearsal baseline",
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--all",
        action="store_true",
        help="rehearse every shipped profile under --workdir, one sdga-rehearsal-<profile> each",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="print each profile's checkpoint, LoRA, assets, recipes, and baseline; write nothing",
    )
    parser.add_argument(
        "--profile",
        choices=PROFILE_NAMES,
        default=None,
        help="project profile to run (default: baseline)",
    )
    args = parser.parse_args(argv)
    if args.list:
        # A read-out has nothing to rehearse, select, or record. Printing the registry and
        # exiting 0 anyway would leave the caller believing the flag did something.
        for flag, given in (
            ("--all", args.all),
            ("--profile", args.profile is not None),
            ("--write-baseline", args.write_baseline),
        ):
            if given:
                parser.error(f"--list writes nothing; drop {flag}")
        problems = registry_problems()
        if problems:
            _print_registry_problems(problems)
            return 2
        rows = profile_rows()
        if args.json:
            print(json.dumps(rows, indent=2, sort_keys=True))
        else:
            print_profiles(rows)
        return 0
    if args.write_baseline and not args.fake:
        parser.error("--write-baseline records fake-backend values; pass --fake as well")
    if args.profile is None:
        args.profile = "baseline"
    if args.all:
        if not args.fake:
            parser.error("--all runs the fake rehearsal; pass --fake as well")
        if args.write_baseline:
            parser.error("--write-baseline records one profile; run it per profile instead")
        problems = registry_problems()
        if problems:
            _print_registry_problems(problems)
            return 2
        root = args.workdir or Path(tempfile.mkdtemp(prefix="sdga-rehearsal-"))
        root.mkdir(parents=True, exist_ok=True)
        return rehearse_all(root, dry_run=args.dry_run)

    if args.fake:
        # A rehearsal needs no server: the profile's placeholder filenames are enough, and an
        # explicit environment still wins so a caller can pin its own names.
        url = os.environ.get("SDGA_COMFY_URL") or "http://127.0.0.1:8188"
        checkpoint = os.environ.get("SDGA_CKPT") or PROFILE_MODELS[args.profile][0]
        lora = os.environ.get("SDGA_LORA") or PROFILE_MODELS[args.profile][1]
    else:
        missing = [
            name
            for name in ("SDGA_COMFY_URL", "SDGA_CKPT", "SDGA_LORA")
            if not os.environ.get(name)
        ]
        if missing:
            print(
                "missing environment: " + ", ".join(missing),
                file=sys.stderr,
            )
            print(
                "set them to the ComfyUI URL and the filenames installed in its models tree",
                file=sys.stderr,
            )
            return 2
        url = os.environ["SDGA_COMFY_URL"]
        checkpoint = os.environ["SDGA_CKPT"]
        lora = os.environ["SDGA_LORA"]

    # Ask the runner before preparing anything: a server that is down, or lacks the
    # configured file, makes every step below fail for a reason this can name in seconds.
    environment: dict[str, Any] | None = None
    if not args.fake:
        try:
            environment = probe(url, checkpoint=checkpoint, lora=lora)
        except RunnerError as exc:
            print(f"runner is not ready: {exc}", file=sys.stderr)
            return 3

    workdir = (
        Path(args.workdir)
        if args.workdir is not None
        else Path(tempfile.mkdtemp(prefix="sdga-live-smoke-"))
    )
    workdir.mkdir(parents=True, exist_ok=True)
    project = prepare_project(
        workdir,
        url=url,
        checkpoint=checkpoint,
        lora=lora,
        profile=args.profile,
        force=args.force,
        fake=args.fake,
    )
    print(f"prepared {project}", flush=True)

    if args.dry_run:
        print("dry run: would run doctor, run, publish, validate, and adapt", flush=True)
        return 0

    report_path = workdir / REPORT_NAME
    try:
        report = run_smoke(
            project,
            workdir=workdir,
            profile=args.profile,
            fake=args.fake,
            check_baseline=not args.write_baseline,
            environment=environment,
        )
    except SmokeError as exc:
        report = dict(
            exc.report
            or {
                "schema": REPORT_SCHEMA,
                "fake": args.fake,
                "profile": args.profile,
                "project": str(project),
                "models": project_models(project),
                "steps": [],
            }
        )
        # A failure after the probe still describes a real machine, so keep it: the
        # uploaded artifact is how a failed live run is diagnosed.
        if environment is not None:
            report["environment"] = environment
        report["ok"] = False
        report["error"] = str(exc)
        _write_report(report_path, report)
        print(f"live smoke failed: {exc}", file=sys.stderr)
        print(f"wrote {report_path}", file=sys.stderr)
        return 1

    _write_report(report_path, report)
    if args.write_baseline:
        print(f"wrote {write_baseline(args.profile, report['gates'])}", flush=True)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        label = "fake rehearsal" if args.fake else "live smoke"
        seconds = round(sum(step["seconds"] for step in report["steps"]), 1)
        print(f"{label}: ok ({len(report['steps'])} steps in {seconds}s, profile {args.profile})")
        comparison = report.get("baseline")
        if comparison is not None:
            print(
                f"baseline: {comparison['matched']} gate(s) match, "
                f"{comparison['changed']} changed ({comparison['path']})"
            )
        print(f"pack: {report['pack']}")
        print(f"wrote {report_path}")
    return 0


def rehearse_all(
    root: Path,
    *,
    profiles: Sequence[str] = PROFILE_NAMES,
    dry_run: bool = False,
    runner: Callable[[list[str]], int] | None = None,
) -> int:
    """Run the fake rehearsal for every profile, one workdir each.

    Each profile gets `<root>/sdga-rehearsal-<profile>`, the layout CI's artifact glob and
    `tools/rehearsal_summary.py` expect. Every profile runs even after one fails, so a single broken
    profile cannot hide the rest; the exit status is 1 if any of them failed.
    """
    run = runner or main
    failed: list[str] = []
    for profile in profiles:
        workdir = root / f"sdga-rehearsal-{profile}"
        print(f"== {profile} -> {workdir}", flush=True)
        # Each profile owns its directory, so a repeat rehearsal replaces the previous one.
        argv = ["--fake", "--profile", profile, "--workdir", str(workdir), "--force"]
        if dry_run:
            argv.append("--dry-run")
        if run(argv) != 0:
            failed.append(profile)
    if failed:
        print(f"rehearsal failed for: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
