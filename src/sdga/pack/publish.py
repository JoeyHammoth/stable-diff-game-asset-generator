"""Pack publishing (docs/03-contracts-and-schemas.md §6, docs/04 §7).

A pack is the only thing an engine consumes, and it is immutable: republishing produces a
new `pack_id` rather than mutating an old directory. Every file in it carries provenance
back to a `run.json` job, which is what makes a bad batch a one-line revert instead of an
archaeology project.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import licensing
from ..canonical import hash_file
from ..config import Config
from ..errors import SdgaError
from ..model import SCHEMA

AUDIO_KINDS = frozenset({"sfx", "music_track"})


def refuse_noncommercial_bed(
    config: Config, jobs: Sequence[Mapping[str, Any]], *, prototype: bool
) -> None:
    """A MusicGen bed cannot ship: its released weights are non-commercial (docs/16).

    The check reads the run's accepted jobs as well as the config, so a project that configures
    a MusicGen bed but publishes no audio is not refused for a bed it never used. A prototype
    pack is the only way that output may leave the project, and `--prototype` already requires
    a `[licensing]` policy, so the refusal cannot be bypassed by omitting one.
    """
    if prototype or config.audio.bed != "musicgen":
        return
    if not any(job.get("kind") in AUDIO_KINDS for job in jobs):
        return
    raise SdgaError(
        "the project's bed is MusicGen, whose released weights are non-commercial",
        remedy=(
            "set [audio] bed = 'ace-step' or 'texture'; a prototype pack needs a [licensing] "
            "policy and --prototype"
        ),
    )


@dataclass(frozen=True)
class PackResult:
    pack_id: str
    path: Path
    asset_ids: tuple[str, ...]


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_run(run_dir: Path) -> dict[str, Any]:
    path = run_dir / "run.json"
    if not path.is_file():
        raise SdgaError(
            f"no run.json in {run_dir}",
            remedy="pass --run <run_id>, or run `sdga run` first",
        )
    parsed = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(parsed, dict):
        raise SdgaError(f"{path} is not a JSON object", remedy="re-run the asset")
    return parsed


def _packs_dir(config: Config) -> Path:
    return config.root / config.project.packs_dir


def latest_pack(config: Config) -> Path:
    """The pack published last.

    Ordered by `pack.json` mtime rather than by pack id, for the same reason runs are: the id is
    built from a free-form `[pack] id_template`, so only the default `{date}-{seq}` template is
    correctly sorted by name. The name breaks a tie between two packs written in the same tick.
    """
    directory = _packs_dir(config)
    candidates = (
        [path for path in directory.glob("*") if (path / "pack.json").is_file()]
        if directory.is_dir()
        else []
    )
    if not candidates:
        raise SdgaError(
            "no published packs yet",
            remedy="run `sdga publish`, or pass a pack directory",
        )
    return max(candidates, key=lambda path: ((path / "pack.json").stat().st_mtime_ns, path.name))


def next_pack_id(config: Config, *, today: str | None = None) -> str:
    """`{project}-{date}-{seq}`, with the sequence chosen past anything already on disk."""
    date = today or datetime.now(UTC).strftime("%Y-%m-%d")
    template = config.pack.id_template
    directory = _packs_dir(config)
    directory.mkdir(parents=True, exist_ok=True)

    sequence = 1
    while True:
        candidate = template.format(project=config.project.name, date=date, seq=f"{sequence:02d}")
        if not (directory / candidate).exists():
            return candidate
        sequence += 1


def _engine_hints(
    job: Mapping[str, Any], files: Sequence[Mapping[str, Any]], checks: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Advisory facts an engine needs, derived from the run rather than guessed."""
    hints: dict[str, Any] = {}
    if not files:
        return hints
    width = files[0].get("width")
    height = files[0].get("height")
    kind = job.get("kind")
    seamless = any(
        check.get("gate") == "seamless_tile" and check.get("status") == "pass" for check in checks
    )
    if kind == "terrain_tile" and width and height:
        hints["tile"] = {"size": [width, height], "seamless": seamless}

    frames = int(job.get("frames") or 1)
    layout = job.get("layout") or [1, 1]
    if kind == "sprite_sheet" and width and height and frames > 1 and layout[0] and layout[1]:
        hints["sprite"] = {
            "frame_size": [width // layout[0], height // layout[1]],
            "cols": layout[0],
            "rows": layout[1],
            "frames": frames,
        }
        clips = job.get("animations")
        if clips:
            hints["sprite"]["animations"] = list(clips)

    ui_job = job.get("ui") or {}
    margins = ui_job.get("margins")
    if kind in {"ui_element", "icon"} and margins:
        # The gate already proved left + right < width and top + bottom < height.
        hints["ui"] = {
            "margins": list(margins),
            "ninepatch": True,
            "mirror": bool(ui_job.get("mirror", True)),
        }

    if kind == "normal_map":
        hints["normal"] = {
            "space": "tangent",
            "flip_g": bool((job.get("params") or {}).get("flip_g", False)),
        }

    loop = job.get("loop") or {}
    if kind == "music_track" and loop:
        # The loop points are what an engine loops on; they come from the solved plan, not
        # from the file's duration, so a truncated file cannot claim a longer loop.
        hints["music"] = {
            "bpm": loop.get("bpm"),
            "bars": loop.get("bars"),
            "beats_per_bar": loop.get("beats_per_bar"),
            "loop": {
                "start_s": loop.get("start_s", 0.0),
                "end_s": loop.get("end_s"),
                "crossfade_s": loop.get("crossfade_s", 0.0),
            },
        }
        bed = job.get("bed")
        if bed:
            hints["music"]["bed"] = {"kind": bed.get("kind"), "gain_db": bed.get("gain_db")}
        # The adapter maps this to a Godot bus; the pack stays engine-neutral.
        hints["audio"] = {"bus": "Music", "sample_rate": files[0].get("sample_rate")}
    if kind == "sfx" and files and files[0].get("duration_s"):
        hints["sfx"] = {"duration_s": files[0]["duration_s"], "one_shot": True}
        hints["audio"] = {"bus": "SFX", "sample_rate": files[0].get("sample_rate")}
    return hints


def publish(
    config: Config,
    run_dir: Path,
    *,
    allow_unreviewed: bool = False,
    prototype: bool = False,
) -> PackResult:
    license_report = None
    if config.licensing is None and prototype:
        raise licensing.LicenseError(
            "--prototype requires a [licensing] policy",
            remedy=(
                "configure [licensing] in sdga.toml so the pack can record its non-shippable status"
            ),
        )
    if config.licensing is not None:
        license_report = licensing.evaluate(config, mode="prototype" if prototype else None)
    run = _read_run(run_dir)
    # A review rejection is a decision, not a warning: the asset stays out of the pack even
    # when publishing is otherwise overridden.
    accepted = [
        job
        for job in run.get("jobs", [])
        if job.get("status") == "accepted" and (job.get("review") or {}).get("status") != "rejected"
    ]
    if not accepted:
        raise SdgaError(
            f"run {run.get('run_id')} has no accepted jobs",
            remedy="fix the failing assets, then run again",
        )
    refuse_noncommercial_bed(config, accepted, prototype=prototype)

    if config.pack.require_review and not allow_unreviewed:
        unapproved = [
            job for job in accepted if (job.get("review") or {}).get("status") != "approved"
        ]
        if unapproved:
            raise SdgaError(
                f"{len(unapproved)} accepted asset(s) have no review decision",
                remedy=(
                    "review them with `sdga review --approve --asset ID`, or publish with "
                    "--allow-unreviewed, which records the override in pack.json"
                ),
            )

    pack_id = next_pack_id(config)
    pack_dir = _packs_dir(config) / pack_id
    pack_dir.mkdir(parents=True, exist_ok=False)

    assets: list[dict[str, Any]] = []
    for job in sorted(accepted, key=lambda entry: entry["asset_id"]):
        asset_id = job["asset_id"]
        post = (job.get("post") or [None])[0]
        if not post:
            raise SdgaError(
                f"{asset_id}: accepted job has no postprocessed file",
                remedy="re-run the asset; the run directory is incomplete",
            )
        source = config.root / post["path"]
        if not source.is_file():
            raise SdgaError(
                f"{asset_id}: missing artifact {post['path']}",
                remedy="the run directory has been modified; re-run the asset",
            )
        audio = job.get("kind") in AUDIO_KINDS
        suffix = ".wav" if audio else ".png"
        target_rel = f"assets/{asset_id}{suffix}"
        target = pack_dir / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

        checks = job.get("gates", [])
        if audio:
            files = [
                {
                    "path": target_rel,
                    "role": "audio",
                    "sha256": hash_file(target),
                    "format": "wav",
                    "sample_rate": post.get("sample_rate"),
                    "channels": post.get("channels"),
                    "duration_s": post.get("duration_s"),
                    "peak_dbfs": post.get("peak_dbfs"),
                    "bytes": target.stat().st_size,
                }
            ]
        else:
            files = [
                {
                    "path": target_rel,
                    "role": "albedo",
                    "sha256": hash_file(target),
                    "width": post.get("width"),
                    "height": post.get("height"),
                    "format": "png",
                    "bytes": target.stat().st_size,
                }
            ]
        engine = _engine_hints(job, files, checks)
        entry: dict[str, Any] = {
            "id": asset_id,
            "kind": job.get("kind"),
            "files": files,
            "checks": checks,
            "provenance": {
                "run_id": run.get("run_id"),
                "request_hash": job.get("request_hash"),
                "seed": job.get("seed"),
                "recipe": job.get("recipe"),
                "created": run.get("finished"),
            },
        }
        if engine:
            entry["engine"] = engine
        assets.append(entry)

    style = run.get("style", {})
    manifest = {
        "schema": SCHEMA,
        "pack_id": pack_id,
        "created": _utc_now(),
        "style": {
            "name": style.get("name"),
            "contract_hash": style.get("contract_hash"),
            "grid": style.get("grid"),
            "palette": style.get("palette"),
        },
        "generator": {
            "tool": run.get("tool", {}).get("name"),
            "version": run.get("tool", {}).get("version"),
            "backend": run.get("profile", {}).get("kind"),
            "profile_hash": run.get("profile", {}).get("profile_hash"),
        },
        "assets": assets,
    }
    if license_report is not None:
        # Additive: existing consumers can ignore it, while a shipping check can refuse a
        # pack whose policy says non-shippable without parsing LICENSES.md.
        manifest["licensing"] = license_report.to_dict()
        manifest["shippable"] = license_report.shippable
    if config.pack.require_review and allow_unreviewed:
        manifest["review_override"] = "published without review (see docs/06 phase P3)"
    (pack_dir / "pack.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # LICENSES.md is part of the pack, so it must exist before the manifest hashes the tree.
    # Writing the manifest first produced a pack that could not validate against itself.
    _write_licenses(pack_dir, config, run, license_report)
    _write_manifest(pack_dir)
    return PackResult(pack_id=pack_id, path=pack_dir, asset_ids=tuple(a["id"] for a in assets))


def _write_manifest(pack_dir: Path) -> None:
    lines = []
    for path in sorted(pack_dir.rglob("*")):
        if not path.is_file() or path.name == "MANIFEST.sha256":
            continue
        digest = hash_file(path).split(":", 1)[1]
        lines.append(f"{digest}  {path.relative_to(pack_dir).as_posix()}")
    (pack_dir / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_licenses(
    pack_dir: Path,
    config: Config,
    run: Mapping[str, Any],
    report: licensing.LicenseReport | None = None,
) -> None:
    style = config.style
    palette = style.palette
    lines = [
        "# Licences and provenance",
        "",
        f"Pack produced by sdga {run.get('tool', {}).get('version')} from run {run.get('run_id')}.",
        "",
    ]
    if report is not None:
        lines.extend(licensing.render_section(report))
    lines.extend(
        [
            "## Palette",
            f"- `{palette.path}` ({palette.colors} colours, {palette.sha256})",
            "- Record the palette's own licence before distributing this pack.",
            "",
            "## Model files",
        ]
    )
    external = style.external_model
    if external is not None:
        lines.append(f"- model: `{external.file}` loaded by `{external.node}`")
    else:
        lines.append(f"- checkpoint: `{style.checkpoint}`")
    lines.extend(f"- lora: `{lora.name}` ({lora.strength_model:g})" for lora in style.loras)
    audio = run.get("audio") or {}
    if audio:
        version = audio.get("version") or ""
        lines.append(
            f"- audio backend: `{audio.get('kind')}` {version} @ {audio.get('sample_rate')} Hz"
        )
        bed = audio.get("bed") or {}
        if bed:
            bed_version = bed.get("version") or ""
            lines.append(f"- bed: `{bed.get('kind')}` {bed_version}".rstrip())
    lines.extend(
        [
            "",
            "Model weights are not distributed with this pack, and their licences are not",
            "granted by it. Check each model's terms before shipping.",
            "",
            "## Generated content",
        ]
    )
    lines.append("- Every file above was generated by the run named at the top of this file.")
    (pack_dir / "LICENSES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


__all__ = ["PackResult", "next_pack_id", "publish"]
