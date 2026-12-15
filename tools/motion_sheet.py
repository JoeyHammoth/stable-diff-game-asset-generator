#!/usr/bin/env python3
"""Turn a folder of numbered frames into one loopable sprite sheet (M4, issue #26).

A Wan 2.2 clip answers with frames, not with a sheet. This tool is the deterministic half of
the motion route (`sdga.motion`): numerical frame order, one loop period, foot-line
stabilisation, and one sheet. It needs no GPU and no model.

    python tools/motion_sheet.py --frames runs/walk/frames --columns 4 --rows 2 --out walk.png
    python tools/motion_sheet.py --frames walk_1.png walk_2.png --columns 2 --rows 1 \
        --out walk.png --report walk.json --tolerance 0.03

A `--frames` directory gives every `*.png` file directly inside it (one level, no recursion).
Frames must be named `<stem>_<n>.png` so the number sets the order: `v_10` follows `v_9`. Exit
codes follow the project's contract: 0 the sheet was written, 2 a flag is missing or invalid,
3 a frame cannot be used and the message names it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sdga.motion import MotionError, build_sheet, order_frames


def collect(paths: list[str], *, pattern: str = "*.png") -> list[Path]:
    """Every frame named by the arguments, in the order the route will read them."""
    found: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            found.extend(path.glob(pattern))
        elif path.is_file():
            found.append(path)
        else:
            raise MotionError(f"{raw} does not exist")
    if not found:
        raise MotionError(
            f"no frames found; a directory needs at least one file matching {pattern!r}"
        )
    return order_frames(found)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--frames", nargs="+", default=[], help="frame files, or a directory")
    parser.add_argument("--columns", type=int, default=0, help="sheet columns, at least 1")
    parser.add_argument("--rows", type=int, default=0, help="sheet rows, at least 1")
    parser.add_argument("--out", type=Path, default=None, help="where to write the sheet PNG")
    parser.add_argument("--report", type=Path, default=None, help="also write the JSON report here")
    parser.add_argument("--tolerance", type=float, default=0.02, help="loop match tolerance, 0..1")
    args = parser.parse_args(argv)

    problems: list[str] = []
    if not args.frames:
        problems.append("--frames")
    if args.out is None:
        problems.append("--out")
    if args.columns < 1:
        problems.append("--columns (at least 1)")
    if args.rows < 1:
        problems.append("--rows (at least 1)")
    if args.tolerance < 0:
        problems.append("--tolerance (0 or more)")
    if problems:
        print("missing or invalid: " + ", ".join(problems), file=sys.stderr)
        return 2

    try:
        ordered = collect(args.frames)
        result = build_sheet(
            ordered, columns=args.columns, rows=args.rows, tolerance=args.tolerance
        )
    except (MotionError, OSError) as exc:
        print(f"cannot build the sheet: {exc}", file=sys.stderr)
        return 3

    args.out.parent.mkdir(parents=True, exist_ok=True)
    result.sheet.save(args.out)
    report = {**result.to_dict(), "input_frames": len(ordered), "sheet": str(args.out)}
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
