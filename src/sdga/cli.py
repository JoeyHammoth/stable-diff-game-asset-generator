"""Command line surface (docs/03-contracts-and-schemas.md §8).

Exit codes are contract and are produced only by `SdgaError.exit_code`:
0 success · 1 gate/review failure · 2 usage · 3 backend unavailable · 4 schema or config.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__, doctor, licensing
from .adapters import adapt
from .audio import AudioBackend, BedBackend, build_audio_backend, build_bed_backend
from .backends import DEFAULT_NODES, FakeBackend, GenerationBackend
from .backends.comfyui import ComfyUIBackend, load_recipes
from .config import Config, load_config
from .errors import (
    EXIT_BACKEND,
    EXIT_FAILURE,
    EXIT_OK,
    SdgaError,
    UsageError,
)
from .model import AssetKind
from .pack import latest_pack, publish
from .palettes import extract_palette, write_palette
from .pipeline import collect, execute_run, run_dir_for, runs_root, verify_pack, verify_run
from .planning import build_plan
from .retention import KeepPacks, collect_garbage
from .review import record_review
from .specs import load_specs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sdga",
        description=(
            "Engine-neutral game asset generation. Resolves declarative asset specs into "
            "generation requests, drives a remote ComfyUI, and publishes asset packs. "
            "Never imports ComfyUI; never needs a game engine."
        ),
    )
    parser.add_argument("--version", action="version", version=f"sdga {__version__}")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--project",
        metavar="DIR",
        default=".",
        help="project directory containing sdga.toml (default: current directory)",
    )

    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    doctor_cmd = sub.add_parser(
        "doctor", parents=[common], help="probe the backend and report what is missing"
    )
    doctor_cmd.add_argument("--json", action="store_true", help="emit the report as JSON")
    doctor_cmd.add_argument(
        "--prototype",
        action="store_true",
        help="permit restricted weights for a non-shippable prototype pack",
    )
    doctor_cmd.set_defaults(func=cmd_doctor)

    plan_cmd = sub.add_parser(
        "plan", parents=[common], help="resolve asset specs into generation requests"
    )
    plan_cmd.add_argument(
        "--asset",
        action="append",
        default=[],
        metavar="ID",
        help="plan only this asset id (repeatable)",
    )
    plan_cmd.add_argument(
        "--dry-run",
        action="store_true",
        help="also print the first resolved request, with its bound graph",
    )
    plan_cmd.add_argument(
        "--out", metavar="PATH", help="write plan.json here (default: <project>/plan.json)"
    )
    plan_cmd.set_defaults(func=cmd_plan)

    run_cmd = sub.add_parser("run", parents=[common], help="generate, postprocess, and gate assets")
    run_cmd.add_argument(
        "--asset",
        action="append",
        default=[],
        metavar="ID",
        help="run only this asset id (repeatable)",
    )
    run_cmd.add_argument(
        "--dry-run", action="store_true", help="print bound graphs without generating"
    )
    run_cmd.add_argument(
        "--resume",
        nargs="?",
        const="latest",
        default=None,
        metavar="RUN_ID",
        help="continue an interrupted run (default: the newest run) instead of starting one",
    )
    run_cmd.add_argument(
        "--force", action="store_true", help="ignore the cache and regenerate everything"
    )
    run_cmd.add_argument("--no-cache", action="store_true", help="neither read nor write the cache")
    run_cmd.set_defaults(func=cmd_run)

    publish_cmd = sub.add_parser(
        "publish", parents=[common], help="write packs/<pack_id>/ from a run"
    )
    publish_cmd.add_argument("--run", dest="run_id", default=None, help="run id (default: latest)")
    publish_cmd.add_argument(
        "--allow-unreviewed",
        action="store_true",
        help="publish accepted assets without review decisions (review lands in P3)",
    )
    publish_cmd.add_argument(
        "--prototype",
        action="store_true",
        help="publish restricted weights as a non-shippable prototype",
    )
    publish_cmd.add_argument(
        "--json",
        action="store_true",
        help="emit the pack id, path, and assets as JSON",
    )
    publish_cmd.set_defaults(func=cmd_publish)

    licenses_cmd = sub.add_parser(
        "licenses",
        parents=[common],
        help="print the licensing decision and any redistribution obligations",
    )
    licenses_cmd.add_argument(
        "--prototype",
        action="store_true",
        help="evaluate as a non-shippable prototype instead of the configured mode",
    )
    licenses_cmd.add_argument(
        "--pack",
        default=None,
        metavar="DIR",
        help="read the licensing block a published pack recorded instead of the project policy",
    )
    licenses_cmd.add_argument("--json", action="store_true", help="emit the report as JSON")
    licenses_cmd.set_defaults(func=cmd_licenses)

    validate_cmd = sub.add_parser(
        "validate", parents=[common], help="re-run gates over a pack or run; no backend needed"
    )
    validate_cmd.add_argument(
        "target",
        nargs="?",
        default=None,
        help="path to a pack directory (default: the newest published pack)",
    )
    validate_cmd.add_argument("--run", dest="run_id", default=None, help="validate a run instead")
    validate_cmd.add_argument("--json", action="store_true", help="emit rows as JSON")
    validate_cmd.set_defaults(func=cmd_validate)

    status_cmd = sub.add_parser(
        "status", parents=[common], help="show the backend queue and where the latest run got to"
    )
    status_cmd.add_argument("--run", dest="run_id", default=None, help="run id (default: latest)")
    status_cmd.add_argument("--json", action="store_true", help="emit the report as JSON")
    status_cmd.set_defaults(func=cmd_status)

    review_cmd = sub.add_parser(
        "review", parents=[common], help="approve or reject a run's assets; writes review.html"
    )
    review_cmd.add_argument("--run", dest="run_id", default=None, help="run id (default: latest)")
    review_cmd.add_argument(
        "--asset",
        action="append",
        default=[],
        metavar="ID",
        help="asset id to decide (repeatable; default: every accepted asset)",
    )
    decision = review_cmd.add_mutually_exclusive_group(required=True)
    decision.add_argument("--approve", action="store_true", help="accept these assets")
    decision.add_argument("--reject", action="store_true", help="reject these assets")
    review_cmd.add_argument("--note", default=None, help="why, for the record")
    review_cmd.set_defaults(func=cmd_review)

    adapt_cmd = sub.add_parser(
        "adapt", parents=[common], help="emit engine data from a published pack (no engine needed)"
    )
    adapt_cmd.add_argument(
        "--engine", default="godot", choices=["godot"], help="engine to adapt for (default: godot)"
    )
    adapt_cmd.add_argument(
        "--pack",
        default=None,
        metavar="DIR",
        help="pack directory (default: the newest under [project] packs_dir)",
    )
    adapt_cmd.add_argument(
        "--out",
        default=None,
        metavar="DIR",
        help="output directory (default: <root>/adapters/<pack_id>/godot)",
    )
    adapt_cmd.add_argument(
        "--fps",
        type=int,
        default=8,
        metavar="N",
        help="animation clock written into SpriteFrames (default: 8)",
    )
    adapt_cmd.add_argument(
        "--json", action="store_true", help="emit the pack id, path, and written files as JSON"
    )
    adapt_cmd.set_defaults(func=cmd_adapt)

    gc_cmd = sub.add_parser(
        "gc",
        parents=[common],
        help="prune old runs and packs; published runs are never deleted",
    )
    gc_cmd.add_argument(
        "--keep-runs",
        type=_non_negative,
        default=20,
        metavar="N",
        help="keep the newest N runs, even before protection (default: 20)",
    )
    gc_cmd.add_argument(
        "--keep-packs",
        type=_keep_packs,
        default="all",
        metavar="N|all",
        help="keep the newest N packs, or all (default: all)",
    )
    gc_cmd.add_argument(
        "--dry-run", action="store_true", help="print what would be deleted without deleting"
    )
    gc_cmd.add_argument(
        "--prune-stale",
        action="store_true",
        help="delete run/pack directories with no record (otherwise protected)",
    )
    gc_cmd.add_argument(
        "--force-unreadable",
        action="store_true",
        help="delete packs whose pack.json cannot be parsed (otherwise protected)",
    )
    gc_cmd.add_argument("--json", action="store_true", help="emit the plan as JSON")
    gc_cmd.set_defaults(func=cmd_gc)

    palette_cmd = sub.add_parser("palette", help="author the project palette (a one-time step)")
    palette_sub = palette_cmd.add_subparsers(
        dest="palette_command", required=True, metavar="COMMAND"
    )
    extract_cmd = palette_sub.add_parser(
        "extract",
        parents=[common],
        help="sample an authored image into the project's palette file",
    )
    extract_cmd.add_argument("image", metavar="IMAGE", help="concept or reference image to sample")
    extract_cmd.add_argument(
        "--colors",
        type=int,
        default=None,
        metavar="N",
        help="how many colours to sample (default: [style] palette_colors)",
    )
    extract_cmd.add_argument(
        "--out",
        metavar="PATH",
        help="write here, .gpl or .png (default: [style] palette)",
    )
    extract_cmd.add_argument(
        "--force",
        action="store_true",
        help="overwrite an existing palette file (changes every seed)",
    )
    extract_cmd.set_defaults(func=cmd_palette_extract)

    return parser


def _non_negative(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("must be an integer") from None
    if value < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return value


def _keep_packs(text: str) -> KeepPacks:
    if text == "all":
        return "all"
    return _non_negative(text)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or EXIT_OK)
    except SdgaError as exc:
        print(str(exc), file=sys.stderr)
        return exc.exit_code


def make_backend(config: Config) -> GenerationBackend:
    if config.backend.kind == "fake":
        # The fake has no uploads: references are hashed at plan time and never sent.
        # The fake reports the models the style actually asks for, so doctor is telling
        # the truth about this project rather than about a hardcoded fixture.
        style = config.style
        models: dict[str, tuple[str, ...]] = {
            "checkpoints": (style.checkpoint,) if style.checkpoint else (),
            "loras": tuple(lora.name for lora in style.loras),
        }
        nodes = DEFAULT_NODES
        if style.external_model is not None:
            # The loader node is part of this project's contract, so the fake reports it;
            # otherwise doctor would fail on a node the project deliberately chose.
            if style.external_model.folder:
                models[style.external_model.folder] = (style.external_model.file,)
            nodes = DEFAULT_NODES | {style.external_model.node}
        return FakeBackend(models=models, nodes=frozenset(nodes))
    # The project root lets the adapter upload references by content address (T17).
    return ComfyUIBackend(config.backend, project_root=config.root)


def make_audio_backend(config: Config) -> AudioBackend:
    return build_audio_backend(
        config.audio.kind,
        sample_rate=config.audio.sample_rate,
        soundfont=config.audio.soundfont,
        root=config.root,
    )


def make_bed_backend(config: Config) -> BedBackend:
    return build_bed_backend(
        config.audio.bed,
        url=config.audio.bed_url,
        sample_rate=config.audio.sample_rate,
        timeout_s=config.audio.bed_timeout_s,
    )


def project_needs_audio(config: Config) -> bool:
    try:
        specs = load_specs(config)
    except SdgaError:
        return False
    return any(spec.kind in {AssetKind.SFX, AssetKind.MUSIC_TRACK} for spec in specs)


def cmd_doctor(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    backend = make_backend(config)
    recipes = load_recipes(config)
    needs_audio = project_needs_audio(config)
    audio = make_audio_backend(config) if needs_audio else None
    bed = make_bed_backend(config) if needs_audio else None
    report = doctor.run(
        config,
        backend,
        recipes.requirements(config.style),
        audio=audio,
        bed=bed,
        license_mode="prototype" if args.prototype else None,
    )
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(report.render())
    return EXIT_OK if report.ok else EXIT_BACKEND


def cmd_plan(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    specs = load_specs(config)
    plan = build_plan(config, specs, assets=args.asset or None, recipes=load_recipes(config))

    target = Path(args.out) if args.out else config.plan_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(plan.to_json(), encoding="utf-8")

    print(f"planned {len(plan.requests)} request(s) | style {plan.style_hash}")
    for request in plan.requests:
        print(
            f"  {request.asset_id:<30} {request.kind.value:<13} "
            f"seed {request.seed:<11} final {_target(request):<9} "
            f"render {_dims(request.size):<9} {_how(request)}"
        )
    print(f"wrote {_display(target, config.root)}")

    if args.dry_run and plan.requests:
        print()
        print("first resolved request (graph bound from its recipe):")
        print(json.dumps(plan.requests[0].to_dict(), indent=2, sort_keys=True))
    return EXIT_OK


def cmd_run(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    backend = make_backend(config)
    outcome = execute_run(
        config,
        backend,
        audio=make_audio_backend(config),
        bed=make_bed_backend(config),
        assets=args.asset or None,
        dry_run=args.dry_run,
        resume=args.resume,
        force=args.force,
        use_cache=not args.no_cache,
    )
    if args.dry_run:
        return EXIT_OK

    print(
        f"run {outcome.run_id}: {outcome.status} "
        f"({outcome.accepted} accepted, {outcome.rejected} rejected, "
        f"{outcome.failed} failed, {outcome.superseded} superseded)"
    )
    print(f"cache: {outcome.cached} hit(s), {outcome.generated} generated")
    print(f"wrote {_display(outcome.run_dir / 'run.json', config.root)}")
    print(f"review sheet: {_display(outcome.run_dir / 'review.html', config.root)}")
    if outcome.status != "complete":
        print(f"resume with: sdga run --project {args.project} --resume {outcome.run_id}")
    return EXIT_OK if outcome.status == "complete" else EXIT_FAILURE


def cmd_publish(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    run_dir = run_dir_for(config, args.run_id)
    result = publish(
        config,
        run_dir,
        allow_unreviewed=args.allow_unreviewed,
        prototype=args.prototype,
    )
    if args.json:
        # A script needs the pack this command wrote, not a later guess at the newest one. The
        # path is project-relative, like the human output, and absolute paths stay out of it.
        print(
            json.dumps(
                {
                    "schema": 1,
                    "pack_id": result.pack_id,
                    "path": _display(result.path, config.root),
                    "assets": list(result.asset_ids),
                    "prototype": bool(args.prototype),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return EXIT_OK
    print(f"published {result.pack_id} with {len(result.asset_ids)} asset(s)")
    print(f"wrote {_display(result.path, config.root)}")
    if args.prototype:
        print("prototype pack: marked non-shippable")
    return EXIT_OK


def cmd_licenses(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    if args.pack is not None:
        if args.prototype:
            raise UsageError(
                "--prototype evaluates the project policy, so it cannot be combined with --pack",
                remedy="read the pack as published, or drop --pack to evaluate the project",
            )
        # A pack is a record: it is read as published, never re-evaluated against today's
        # register, so a recipient can check the facts without the author's policy files.
        report = licensing.read_pack_report(config.root, args.pack)
    else:
        report = licensing.evaluate(config, mode="prototype" if args.prototype else None)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
        return EXIT_OK

    _print_license_report(report)
    return EXIT_OK


def _print_license_report(report: licensing.LicenseReport) -> None:
    headers = ("ROLE", "INSTALLED FILE", "COMPONENT", "LICENCE", "OUTPUT", "EVIDENCE")
    rows = [
        (
            item.role,
            item.requested,
            f"{item.component.name} ({item.component.id})",
            item.component.license,
            item.component.output_use,
            item.component.evidence,
        )
        for item in report.components
    ]
    widths = [max(len(row[index]) for row in (headers, *rows)) for index in range(len(headers))]
    for row in (headers, *rows):
        print("  ".join(cell.ljust(widths[index]) for index, cell in enumerate(row)).rstrip())

    print()
    print(
        f"mode: {report.mode} | revenue: US${report.revenue_usd:,} | "
        f"shippable: {'yes' if report.shippable else 'no'}"
    )
    obligations = [
        (item, obligation)
        for item in report.components
        for obligation in item.component.obligations
    ]
    if obligations:
        print("obligations (when the model or a derivative is redistributed):")
        for item, obligation in obligations:
            print(f"  - {item.component.name}: {obligation}")
    else:
        print("obligations: none recorded for these components")
    for warning in report.warnings:
        print(f"warning: {warning}")


def cmd_validate(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    recipes = load_recipes(config)

    if args.run_id:
        ok, rows = verify_run(config, run_dir_for(config, args.run_id), recipes)
    else:
        # No target means the pack published last, the default `publish` and `adapt` also use:
        # naming a target stays supported, but nobody has to build `ls | tail -1` to find it.
        target = latest_pack(config) if args.target is None else Path(args.target)
        if not target.is_absolute() and not target.exists():
            target = config.root / target
        run_as_id = runs_root(config) / target.name
        if (target / "run.json").is_file():
            ok, rows = verify_run(config, target, recipes)
        elif (run_as_id / "run.json").is_file():
            ok, rows = verify_run(config, run_as_id, recipes)
        else:
            # A pack dir; verify_pack raises if this is neither, which is the honest error.
            ok, rows = verify_pack(config, target, recipes)

    if args.json:
        payload = {
            "schema": 1,
            "ok": ok,
            "failures": sum(1 for row in rows if row.get("status") == "fail"),
            "rows": rows,
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        print(f"{'ASSET':<30} {'GATE':<22} {'STATUS':<7} VALUE")
        for row in rows:
            print(f"{row['asset_id']:<30} {row['gate']:<22} {row['status']:<7} {row.get('value')}")
        print("ok" if ok else "FAILED")
    return EXIT_OK if ok else EXIT_FAILURE


def cmd_status(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    report = collect(config, make_backend(config), run_id=args.run_id)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, sort_keys=True))
    else:
        print(report.render())
    return EXIT_OK


def cmd_review(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    run_dir = run_dir_for(config, args.run_id)
    decision = "approved" if args.approve else "rejected"

    targets = list(args.asset)
    if not targets:
        record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
        targets = sorted(
            {
                str(job["asset_id"])
                for job in record.get("jobs", [])
                if job.get("status") == "accepted"
            }
        )
        if not targets:
            raise UsageError(
                "this run has no accepted assets to review",
                remedy="fix the failing gates, then run again",
            )

    for asset_id in targets:
        record_review(config, run_dir, asset_id, decision, note=args.note)
        print(f"{asset_id}: {decision}")
    print(f"wrote {_display(run_dir / 'review.html', config.root)}")
    return EXIT_OK


def cmd_gc(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    result = collect_garbage(
        config,
        keep_runs=args.keep_runs,
        keep_packs=args.keep_packs,
        dry_run=args.dry_run,
        prune_stale=args.prune_stale,
        force_unreadable=args.force_unreadable,
    )
    if args.json:
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    else:
        print(result.render())
    return EXIT_OK


def cmd_adapt(args: argparse.Namespace) -> int:
    config = load_config(args.project)
    result = adapt(
        config,
        pack=args.pack,
        out=args.out,
        engine=args.engine,
        fps=args.fps,
    )
    if args.json:
        print(
            json.dumps(
                {
                    "schema": 1,
                    "engine": result.engine,
                    "pack_id": result.pack_id,
                    "path": _display(result.path, config.root),
                    "files": list(result.files),
                },
                indent=2,
                sort_keys=True,
            )
        )
        return EXIT_OK
    print(f"adapted {result.pack_id} for {result.engine}: {len(result.files)} file(s)")
    print(f"wrote {_display(result.path, config.root)}")
    return EXIT_OK


def cmd_palette_extract(args: argparse.Namespace) -> int:
    config = load_config(args.project)

    source = Path(args.image)
    if not source.is_absolute() and not source.exists():
        source = config.root / args.image
    if not source.is_file():
        raise UsageError(
            f"no image at {args.image}",
            remedy="pass a path to a concept or reference image, e.g. concepts/cleaned/floor.png",
        )

    wanted = args.colors if args.colors is not None else config.style.palette.colors
    if not 1 <= wanted <= 256:
        raise UsageError(f"--colors must be between 1 and 256, got {wanted}")

    target = Path(args.out) if args.out else config.root / config.style.palette.path
    if target.exists() and not args.force:
        raise UsageError(
            f"{_display(target, config.root)} already exists",
            remedy="pass --force to replace it; every seed is derived from the palette bytes",
        )

    colours = extract_palette(source, wanted)
    write_palette(target, colours, name=target.stem, source=source.name)

    print(f"extracted {len(colours)} colour(s) from {source.name}")
    print(f"wrote {_display(target, config.root)}")
    declared = config.style.palette.colors
    if len(colours) != declared:
        print(
            f"note: [style] palette_colors is {declared}; set it to {len(colours)}, "
            f"or re-run with --colors {declared}"
        )
    print("review the palette, then run `sdga plan` and commit plan.json: seeds change")
    return EXIT_OK


def _dims(size: tuple[int, int] | None) -> str:
    return "n/a" if size is None else f"{size[0]}x{size[1]}"


def _target(request: object) -> str:
    """What the asset resolves to: pixels for images, seconds for audio."""
    params = getattr(request, "params", {}) or {}
    music = params.get("music") or {}
    if music:
        return f"{float(music.get('target_s') or 0.0):.2f}s"
    if "duration_s" in params:
        return f"{float(params['duration_s']):.2f}s"
    return _dims(getattr(request, "final_size", None))


def _how(request: object) -> str:
    recipe = getattr(request, "recipe", None)
    if recipe:
        return str(recipe)
    kind = getattr(request, "kind", None)
    if getattr(kind, "value", "") in {"sfx", "music_track"}:
        music = (getattr(request, "params", {}) or {}).get("music") or {}
        if music:
            return f"{music.get('bars')} bars @ {music.get('bpm')} bpm"
        return "procedural " + str(getattr(kind, "value", ""))
    return "no recipe"


def _display(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


__all__ = ["build_parser", "main", "make_audio_backend", "make_backend"]
