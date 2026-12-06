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
from pathlib import Path
from typing import Any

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


class SmokeError(RuntimeError):
    """A step failed; the message is the useful part, not a traceback."""


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def prepare_project(
    workdir: Path,
    *,
    url: str,
    checkpoint: str,
    lora: str,
    profile: str = "baseline",
    force: bool = False,
) -> Path:
    """Create the smallest project that still exercises real generation and validation."""
    if profile not in PROFILE_NAMES:
        raise SmokeError(f"unknown profile {profile!r}; choose one of {', '.join(PROFILE_NAMES)}")
    workdir = Path(workdir)
    project = workdir / "project"
    if project.exists():
        if not force:
            raise SmokeError(f"{project} already exists; pass --force or use a new --workdir")
        shutil.rmtree(project)
    project.mkdir(parents=True)

    source = EXAMPLES if profile == "baseline" else PROFILES / profile
    old_checkpoint, old_lora = PROFILE_MODELS[profile]
    _copy(source / "sdga.toml", project / "sdga.toml")
    _copy(source / "assets" / "world.yaml", project / "assets" / "world.yaml")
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
    if profile == "baseline":
        substitutions.insert(0, ('kind = "fake"', 'kind = "comfyui"'))
    for old, new in substitutions:
        if old not in text:
            raise SmokeError(f"{source.name}/sdga.toml no longer contains {old!r}")
        # Replace every occurrence: filenames can also appear in [licensing.aliases].
        text = text.replace(old, new)
    if 'kind = "comfyui"' not in text:
        raise SmokeError(f"{source.name}/sdga.toml is not a comfyui profile")
    config_path.write_text(text, encoding="utf-8")
    return project


def _run(command: list[str], *, cwd: Path) -> str:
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
    return result.stdout


def _newest_pack(project: Path) -> Path:
    packs = sorted(
        (path.parent for path in (project / "packs").glob("*/pack.json")),
        key=lambda path: path.stat().st_mtime_ns,
    )
    if not packs:
        raise SmokeError(f"no published pack under {project / 'packs'}")
    return packs[-1]


def run_smoke(project: Path, *, workdir: Path, profile: str = "baseline") -> dict[str, Any]:
    """Run the real path and return the report written next to the workdir."""
    sdga = [sys.executable, "-m", "sdga"]
    assets = PROFILE_ASSETS[profile]
    report: dict[str, Any] = {
        "schema": 1,
        "ok": False,
        "profile": profile,
        "project": str(project),
        "workdir": str(workdir),
        "assets": list(assets),
        "steps": [],
    }

    doctor = _run([*sdga, "doctor", "--project", str(project), "--json"], cwd=REPO_ROOT)
    report["doctor"] = json.loads(doctor)
    report["steps"].append({"step": "doctor", "ok": True})

    asset_args = [part for asset in assets for part in ("--asset", asset)]
    _run([*sdga, "run", "--project", str(project), *asset_args], cwd=REPO_ROOT)
    report["steps"].append({"step": "run", "ok": True})

    _run([*sdga, "publish", "--project", str(project), "--allow-unreviewed"], cwd=REPO_ROOT)
    pack = _newest_pack(project)
    report["pack"] = str(pack)
    report["steps"].append({"step": "publish", "ok": True})

    _run([*sdga, "validate", "--project", str(project), str(pack)], cwd=REPO_ROOT)
    report["steps"].append({"step": "validate", "ok": True})

    adapt_dir = workdir / "godot"
    _run(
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
    report["steps"].append({"step": "adapt", "ok": True})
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
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--profile",
        choices=PROFILE_NAMES,
        default="baseline",
        help="project profile to run (default: baseline)",
    )
    args = parser.parse_args(argv)

    missing = [
        name for name in ("SDGA_COMFY_URL", "SDGA_CKPT", "SDGA_LORA") if not os.environ.get(name)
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

    workdir = (
        Path(args.workdir)
        if args.workdir is not None
        else Path(tempfile.mkdtemp(prefix="sdga-live-smoke-"))
    )
    workdir.mkdir(parents=True, exist_ok=True)
    project = prepare_project(
        workdir,
        url=os.environ["SDGA_COMFY_URL"],
        checkpoint=os.environ["SDGA_CKPT"],
        lora=os.environ["SDGA_LORA"],
        profile=args.profile,
        force=args.force,
    )
    print(f"prepared {project}", flush=True)

    if args.dry_run:
        print("dry run: would run doctor, run, publish, validate, and adapt", flush=True)
        return 0

    report_path = workdir / "report.json"
    try:
        report = run_smoke(project, workdir=workdir, profile=args.profile)
    except SmokeError as exc:
        report = {
            "schema": 1,
            "ok": False,
            "error": str(exc),
            "profile": args.profile,
            "project": str(project),
        }
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        print(f"live smoke failed: {exc}", file=sys.stderr)
        print(f"wrote {report_path}", file=sys.stderr)
        return 1

    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"live smoke: ok ({len(report['steps'])} steps, profile {args.profile})")
        print(f"pack: {report['pack']}")
        print(f"wrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
