#!/usr/bin/env python3
"""The P3-P6 end-to-end gates, as one script CI and a developer can both run.

They used to live in `ci.yml` as shell plus inline Python heredocs: the assertions could not be
rerun locally and could not be reviewed next to the code they protect. Each gate drives the real
`sdga` CLI against `examples/` on the fake backend and asserts the claim its phase makes, so
`python tools/gates.py p4` is the same gate the runner executes, on the same project, with no GPU
and no ComfyUI.

Run one gate:

    python tools/gates.py p3
    python tools/gates.py p5 --workdir /tmp/sdga-gates

Point `--project` at a copy of `examples/` to run a gate without writing `runs/` or `packs/` into
the checkout, which is how `tests/test_gate_scripts.py` exercises P6.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from sdga.canonical import hash_file

REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = REPO_ROOT / "examples"

MUSIC_ASSETS = (
    "music/cave",
    "music/combat",
    "music/desert",
    "music/forest",
    "music/snow",
    "music/swamp",
    "music/title",
    "music/town",
)

GODOT_DOCUMENTS = (
    "audio_buses.json",
    "godot_import.json",
    "ninepatch.json",
    "sprite_frames.json",
)


class GateError(RuntimeError):
    """A command the gate depends on failed; its output is in the message."""


def sdga(*args: str, project: Path = EXAMPLES) -> str:
    """Run the CLI against `project` (the example project by default); return its stdout."""
    command = [sys.executable, "-m", "sdga", *args, "--project", str(project)]
    result = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise GateError(
            f"sdga {' '.join(args)} exited {result.returncode}\n{result.stdout}{result.stderr}"
        )
    return result.stdout


def _expect(fragment: str, output: str) -> None:
    assert fragment in output, f"expected {fragment!r} in the sdga output:\n{output}"


def _run_record(project: Path = EXAMPLES) -> dict[str, Any]:
    """The record written last, which is the run this gate just completed."""
    runs = max(
        (project / "runs").glob("*/run.json"),
        key=lambda path: (path.stat().st_mtime_ns, path.parent.name),
    )
    return json.loads(runs.read_text(encoding="utf-8"))


def _same_tree(first: Path, second: Path) -> None:
    """Two adapter runs must write the same files with the same bytes."""

    def files(root: Path) -> dict[str, bytes]:
        return {
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in sorted(root.rglob("*"))
            if path.is_file()
        }

    left = files(first)
    right = files(second)
    assert set(left) == set(right), (
        f"adapter wrote {sorted(set(left) ^ set(right))} in only one run"
    )
    for name, data in left.items():
        assert data == right[name], f"{name} differs between two adapter runs"


def _pytest(*args: str) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "pytest", *args, "-q"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise GateError(f"pytest {' '.join(args)} exited {result.returncode}\n{result.stdout}")


def p3(workdir: Path, project: Path = EXAMPLES) -> None:
    """Nothing changed means nothing regenerated, including after a resume."""
    sdga("run", "--asset", "terrain/moss_stone", project=project)
    second = sdga("run", "--asset", "terrain/moss_stone", project=project)
    _expect("cache: 1 hit(s), 0 generated", second)
    resumed = sdga("run", "--asset", "terrain/moss_stone", "--resume", "latest", project=project)
    _expect("cache: 1 hit(s), 0 generated", resumed)
    # A resume that begins from a killed process is a project test, not a CLI arrangement.
    _pytest("tests/test_p3.py", "-k", "killed_run or corrupt_cache")


def p4(workdir: Path, project: Path = EXAMPLES) -> None:
    """Eight tracks derived from one authored phrase all pass the audio gates."""
    args = ["run"]
    for asset in MUSIC_ASSETS:
        args += ["--asset", asset]
    _expect("8 accepted, 0 rejected", sdga(*args, project=project))

    jobs = [job for job in _run_record(project)["jobs"] if job["kind"] == "music_track"]
    assert len(jobs) == 8, f"expected 8 music jobs, got {len(jobs)}"
    for job in jobs:
        gates = {gate["gate"]: gate["status"] for gate in job["gates"]}
        assert gates["beat_alignment"] == "pass", (job["asset_id"], gates)
        assert gates["audio_loop_seam"] == "pass", (job["asset_id"], gates)
        # examples/ uses bed = "texture": the offline bed path is the gate for the mix, not a
        # feature only exercised on a developer machine.
        assert job["bed"]["kind"] == "texture", (job["asset_id"], job.get("bed"))
        # The loop point is the solved bar length; the file is quantised to whole samples, so
        # allow one sample of rounding rather than demanding equality.
        assert abs(job["loop"]["end_s"] - job["post"][0]["duration_s"]) <= 1e-3


def p5(workdir: Path, project: Path = EXAMPLES) -> None:
    """A full run, a published pack, and two adapter runs that must be byte-identical."""
    _expect("16 accepted, 0 rejected", sdga("run", project=project))
    sdga("publish", "--allow-unreviewed", project=project)
    sdga("validate", project=project)

    first = workdir / "godot-a"
    second = workdir / "godot-b"
    for target in (first, second):
        shutil.rmtree(target, ignore_errors=True)
    sdga("adapt", "--out", str(first), "--fps", "8", project=project)
    sdga("adapt", "--out", str(second), "--fps", "8", project=project)
    _same_tree(first, second)

    def read(name: str) -> Any:
        return json.loads((first / name).read_text(encoding="utf-8"))

    manifest = read("manifest.json")
    assert sorted(manifest["files"]) == sorted(GODOT_DOCUMENTS), manifest["files"]
    for name, digest in manifest["files"].items():
        assert digest == hash_file(first / name), name
    hints = read("godot_import.json")
    sprites = read("sprite_frames.json")
    buses = read("audio_buses.json")
    ninepatch = read("ninepatch.json")
    assert hints["files"]["assets/terrain/moss_stone.png"]["filter"] is False
    assert hints["files"]["assets/terrain/moss_stone.png"]["mipmaps"] is False
    assert hints["files"]["assets/char/ranger_walk.png"]["compression"] == "lossless"
    sprite = sprites["sprites"]["char/ranger_walk"]
    assert sprite["frames"] > 1, sprite
    assert len(sprite["frame_size"]) == 2
    covered = [index for clip in sprite["animations"].values() for index in clip["frames"]]
    assert sorted(covered) == list(range(sprite["frames"])), sprite["animations"]
    pack = json.loads(
        (project / "packs" / manifest["pack_id"] / "pack.json").read_text(encoding="utf-8")
    )
    ui = next(asset for asset in pack["assets"] if asset["kind"] == "ui_element")
    assert ninepatch["assets"]["ui/button_normal"]["margins"] == {
        "left": ui["engine"]["ui"]["margins"][0],
        "top": ui["engine"]["ui"]["margins"][1],
        "right": ui["engine"]["ui"]["margins"][2],
        "bottom": ui["engine"]["ui"]["margins"][3],
    }, ninepatch
    walk = sprites["sprites"]["char/ranger_walk"]["animations"]["walk"]
    assert walk["frames"] == list(range(8))
    assert walk["speed"] == 10.0, walk
    assert walk["loop"] is True, walk
    assert ui["engine"]["ui"]["mirror"] is True, ui
    assert buses["assets"]["music/title"]["bus"] == "Music"
    assert buses["assets"]["sfx/pickup"]["bus"] == "SFX"
    assert hints["files"]["assets/music/title.wav"]["loop_end_frame"] > 0
    assert hints["files"]["assets/sfx/pickup.wav"]["loop_mode"] == 0


def p6(workdir: Path, project: Path = EXAMPLES) -> None:
    """Retention protects a published run, and a byte edit that passes the art gates fails."""
    # Run and publish here instead of leaning on an earlier gate's pack, then add one unpublished
    # run. `--keep-runs 0` puts every run up for deletion, so the assertion does not depend on
    # which of two runs written in the same second sorts first.
    sdga("run", "--asset", "terrain/moss_stone", project=project)
    published = json.loads(sdga("publish", "--allow-unreviewed", "--json", project=project))
    sdga("run", "--asset", "terrain/moss_stone", project=project)

    retention = ["gc", "--keep-runs", "0", "--keep-packs", "all", "--dry-run", "--json"]
    report = json.loads(sdga(*retention, project=project))
    assert report["schema"] == 1
    assert report["dry_run"] is True
    assert report["deleted"] == []
    reasons = {target["reason"] for target in report["protected"]}
    assert f"published by {published['pack_id']}" in reasons, reasons
    assert report["targets"], "an unpublished run must be a target"
    assert all(target["path"] for target in report["targets"])
    assert all(target["path"] for target in report["protected"])

    # Tamper with the pack this gate wrote, named by publish's own output rather than by a guess
    # at which directory sorts or was touched last. `path` is project-relative.
    tampered = workdir / "tampered-pack"
    shutil.rmtree(tampered, ignore_errors=True)
    shutil.copytree(project / published["path"], tampered)
    with (tampered / "assets" / "terrain" / "moss_stone.png").open("ab") as handle:
        handle.write(b"tampered")

    result = subprocess.run(
        [sys.executable, "-m", "sdga", "validate", "--project", str(project), str(tampered)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0, "validate accepted a tampered pack"


GATES: dict[str, Callable[[Path, Path], None]] = {"p3": p3, "p4": p4, "p5": p5, "p6": p6}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run one of the P3-P6 end-to-end gates.")
    parser.add_argument("gate", choices=sorted(GATES), help="which gate to run")
    parser.add_argument(
        "--workdir",
        default=None,
        metavar="DIR",
        help="scratch directory for adapter and tamper output (default: a fresh temp directory)",
    )
    parser.add_argument(
        "--project",
        default=str(EXAMPLES),
        metavar="DIR",
        help="the project to run against (default: the checked-in examples/)",
    )
    args = parser.parse_args(argv)

    workdir = Path(args.workdir) if args.workdir else Path(tempfile.mkdtemp(prefix="sdga-gate-"))
    workdir.mkdir(parents=True, exist_ok=True)
    project = Path(args.project).resolve()
    GATES[args.gate](workdir, project)
    print(f"{args.gate} gate: ok ({project})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
