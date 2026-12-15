"""Motion: numbered frames to one loopable sheet (M4, issue #26).

A video model answers with a clip, not with a sprite sheet. Between the two sit four
deterministic steps, and this module is those steps:

1. **Numerical frame order.** A clip written as `v_1 … v_10` sorts `v_10` before `v_2` as text,
   which silently reverses part of the animation. `order_frames` reads the number.
2. **One loop period.** A walk cycle from a video usually contains more than one cycle. The
   period is the first frame whose pixels agree with the first frame, so the sheet holds one
   cycle rather than one and a half.
3. **Foot-line stabilisation.** A generated clip drifts up and down. Each frame is shifted so
   its lowest opaque row matches the median, which is what keeps a character planted.
4. **One sheet.** Frames are pasted into a fixed grid, so the existing palette and frame gates
   apply unchanged.

Nothing here imports a model, a GPU library, or the network: the input is a list of images and
the output is one image plus a report of what was inferred. The Wan 2.2 recipe family that
produces those frames is the part that needs a live run, and it stays open on #26.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image

# `v_10.png` -> stem `v_`, index 10. A name with no number is refused rather than guessed at.
FRAME_NAME = re.compile(r"^(?P<stem>.*?)(?P<index>\d+)$")


class MotionError(ValueError):
    """The frames cannot be turned into a sheet; the message names the frame."""


def frame_index(path: Path) -> int:
    """The number a frame file is named after."""
    match = FRAME_NAME.match(Path(path).stem)
    if match is None:
        raise MotionError(
            f"{Path(path).name} carries no frame number; name frames <stem>_<n>, e.g. walk_1.png"
        )
    return int(match.group("index"))


def order_frames(paths: Sequence[Path]) -> list[Path]:
    """Frames in numerical order, so `v_10` follows `v_9` rather than `v_1`.

    The stem breaks a tie between two clips in one directory, and the name breaks a tie
    between two files with the same number, so the order is total and reproducible.
    """
    if not paths:
        raise MotionError("no frames to order")
    return sorted(paths, key=lambda path: (frame_index(path), Path(path).stem, Path(path).name))


def _rgba(image: Image.Image) -> Image.Image:
    return image.convert("RGBA")


def frame_difference(left: Image.Image, right: Image.Image) -> float:
    """Mean absolute difference per channel, in 0..1. Identical frames score 0."""
    first, second = _rgba(left), _rgba(right)
    if first.size != second.size:
        raise MotionError(
            f"frames differ in size: {first.size[0]}x{first.size[1]} vs "
            f"{second.size[0]}x{second.size[1]}"
        )
    a, b = first.tobytes(), second.tobytes()
    if not a:
        return 0.0
    return sum(abs(x - y) for x, y in zip(a, b, strict=True)) / (len(a) * 255.0)


def detect_period(frames: Sequence[Image.Image], *, tolerance: float = 0.02) -> int:
    """The frame count of one loop: the first frame that matches the first frame again.

    A clip that never returns to its start has no period, and a sheet cut from it would pop
    on every repeat, so that is an error rather than a guess. The whole clip is the last
    resort: a one-cycle clip is its own period.
    """
    if len(frames) < 2:
        raise MotionError("a loop needs at least two frames")
    for index in range(1, len(frames)):
        if frame_difference(frames[0], frames[index]) <= tolerance:
            return index
    raise MotionError(
        f"no frame within {len(frames)} returns to the first frame within {tolerance}; "
        "the clip does not loop, so a sheet cut from it would pop"
    )


def foot_line(image: Image.Image) -> int | None:
    """The lowest row with an opaque pixel, or None for a fully transparent frame."""
    alpha = _rgba(image).getchannel("A")
    width, height = alpha.size
    data = alpha.tobytes()
    for y in range(height - 1, -1, -1):
        if any(data[y * width : (y + 1) * width]):
            return y
    return None


def _median(values: Sequence[int]) -> int:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) // 2


def stabilise_feet(frames: Sequence[Image.Image]) -> tuple[list[Image.Image], int | None]:
    """Shift every frame so its foot line sits on the median, and return that line.

    A frame with no opaque pixel has no foot to place, so it is left alone: moving it would
    invent a position for a frame that draws nothing.
    """
    lines = [foot_line(frame) for frame in frames]
    present = [line for line in lines if line is not None]
    if not present:
        return list(frames), None
    target = _median(present)
    shifted: list[Image.Image] = []
    for frame, line in zip(frames, lines, strict=True):
        if line is None or line == target:
            shifted.append(frame)
            continue
        canvas = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        canvas.paste(_rgba(frame), (0, target - line))
        shifted.append(canvas)
    return shifted, target


def assemble_sheet(frames: Sequence[Image.Image], *, columns: int, rows: int) -> Image.Image:
    """Paste frames into a `columns x rows` grid, left to right, top to bottom.

    A sheet with room for more frames than it has is padded with transparent cells, so the
    grid the gates measure is the grid the recipe declared.
    """
    if not frames:
        raise MotionError("no frames to assemble")
    if columns < 1 or rows < 1:
        raise MotionError(f"a sheet needs at least one cell, not {columns}x{rows}")
    capacity = columns * rows
    if len(frames) > capacity:
        raise MotionError(
            f"{len(frames)} frame(s) do not fit a {columns}x{rows} sheet of {capacity} cell(s)"
        )
    width, height = frames[0].size
    for frame in frames:
        if frame.size != (width, height):
            raise MotionError(
                f"frames differ in size: {width}x{height} vs {frame.size[0]}x{frame.size[1]}"
            )
    sheet = Image.new("RGBA", (width * columns, height * rows), (0, 0, 0, 0))
    for index, frame in enumerate(frames):
        column, row = index % columns, index // columns
        sheet.paste(_rgba(frame), (column * width, row * height))
    return sheet


@dataclass(frozen=True)
class MotionResult:
    """What the steps inferred, so a run can record it instead of only producing a sheet."""

    frames: int
    period: int
    foot_line: int | None
    columns: int
    rows: int
    sheet: Image.Image = field(repr=False, compare=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "frames": self.frames,
            "period": self.period,
            "foot_line": self.foot_line,
            "columns": self.columns,
            "rows": self.rows,
            "sheet_size": list(self.sheet.size),
        }


def build_sheet(
    paths: Sequence[Path], *, columns: int, rows: int, tolerance: float = 0.02
) -> MotionResult:
    """The whole route: order, find one period, plant the feet, paste the sheet."""
    ordered = order_frames(paths)
    frames = [_rgba(Image.open(path)) for path in ordered]
    period = detect_period(frames, tolerance=tolerance)
    cycle = frames[:period]
    stabilised, line = stabilise_feet(cycle)
    sheet = assemble_sheet(stabilised, columns=columns, rows=rows)
    return MotionResult(
        frames=len(cycle),
        period=period,
        foot_line=line,
        columns=columns,
        rows=rows,
        sheet=sheet,
    )


__all__ = [
    "FRAME_NAME",
    "MotionError",
    "MotionResult",
    "assemble_sheet",
    "build_sheet",
    "detect_period",
    "foot_line",
    "frame_difference",
    "frame_index",
    "order_frames",
    "stabilise_feet",
]
