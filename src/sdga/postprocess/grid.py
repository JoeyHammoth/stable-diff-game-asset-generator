"""True grid recovery for noisy pixel-style renders.

A diffusion render that "looks pixelated" usually has fake pixels that are not an integer
size (13.3 px, say). Nearest-neighbour downscaling cannot recover that grid; it samples the
wrong phase and produces a second generation of artefacts.

This module recovers the grid from edge periodicity, then takes the dominant colour in each
source cell. It is deliberately classical and deterministic: no model, download, GPU, or
optional package is required. The operation processes the whole sheet once, so every frame
shares the same inferred grid and the same project palette.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image

RGB = tuple[int, int, int]
RGBA = tuple[int, int, int, int]

# Adjacent pixels below this channel difference are not an edge. It is high enough to
# ignore compression/AA noise and low enough to see a muted palette step.
EDGE_THRESHOLD = 24
# A column/row is a grid line when this fraction of its pixels change. Grid lines span the
# image; a single sprite outline does not.
EDGE_COVERAGE = 0.20


@dataclass(frozen=True)
class GridInfo:
    scale_x: float
    scale_y: float
    origin_x: float
    origin_y: float
    source_size: tuple[int, int]
    target_size: tuple[int, int]
    source_cols: int
    source_rows: int
    method: str

    def to_dict(self) -> dict[str, object]:
        return {
            "scale_x": self.scale_x,
            "scale_y": self.scale_y,
            "origin_x": self.origin_x,
            "origin_y": self.origin_y,
            "source_size": list(self.source_size),
            "target_size": list(self.target_size),
            "source_cols": self.source_cols,
            "source_rows": self.source_rows,
            "method": self.method,
        }


def _channel_delta(left: Sequence[int], right: Sequence[int]) -> int:
    return max(abs(left[index] - right[index]) for index in range(min(len(left), len(right))))


def _edge_positions(image: Image.Image, axis: str) -> list[int]:
    raw = image.convert("RGBA").tobytes()
    width, height = image.size
    stride = width * 4
    positions: list[int] = []
    if axis == "x":
        threshold = max(2, int(height * EDGE_COVERAGE))
        for x in range(1, width):
            changed = 0
            for y in range(height):
                offset = y * stride + x * 4
                if (
                    _channel_delta(raw[offset - 4 : offset], raw[offset : offset + 4])
                    > EDGE_THRESHOLD
                ):
                    changed += 1
            if changed >= threshold:
                positions.append(x)
    else:
        threshold = max(2, int(width * EDGE_COVERAGE))
        for y in range(1, height):
            changed = 0
            for x in range(width):
                offset = y * stride + x * 4
                if (
                    _channel_delta(
                        raw[offset - stride : offset - stride + 4], raw[offset : offset + 4]
                    )
                    > EDGE_THRESHOLD
                ):
                    changed += 1
            if changed >= threshold:
                positions.append(y)

    # Anti-aliased edges can produce two adjacent columns. Collapse a run to its middle so
    # the period estimate is not fed a stream of 1 px "cells".
    merged: list[int] = []
    run: list[int] = []
    for position in positions:
        if run and position != run[-1] + 1:
            merged.append(round(sum(run) / len(run)))
            run = []
        run.append(position)
    if run:
        merged.append(round(sum(run) / len(run)))
    return merged


def _axis_info(
    positions: list[int], axis_size: int, target_extent: int
) -> tuple[float, float, int, str]:
    gaps = [
        right - left
        for left, right in zip(positions, positions[1:], strict=False)
        if 2 <= right - left <= axis_size / 2
    ]
    if len(gaps) >= 3:
        # Fit edge index -> position. A median gap misreads a 12.5 px period as 12 or 13,
        # which then quantises the source column count to 16 vs 15 and ruins the phase.
        # The least-squares slope keeps the fractional period.
        mean_x = (len(positions) - 1) / 2.0
        mean_y = sum(positions) / len(positions)
        denominator = sum((index - mean_x) ** 2 for index in range(len(positions)))
        slope = (
            sum((index - mean_x) * (position - mean_y) for index, position in enumerate(positions))
            / denominator
        )
        scale = max(1.0, slope)
        method = "edge-periodicity"
    else:
        scale = max(1.0, axis_size / max(1, target_extent))
        method = "target-ratio"

    # The first interior grid line is one cell after the true origin. Modulo the period
    # recovers a crop/pad offset without assuming the render starts on a cell boundary.
    first = positions[0] if positions else 0
    candidate = first - scale
    if candidate < 0:
        origin = 0.0
    else:
        origin = candidate % scale
    if abs(origin) < 0.5 or abs(origin - scale) < 0.5:
        origin = 0.0
    source_extent = max(1, round((axis_size - origin) / scale))
    return round(scale, 3), round(origin, 3), source_extent, method


def analyze_grid(image: Image.Image, target_size: tuple[int, int]) -> GridInfo:
    """Infer the fake-pixel grid without changing the image."""
    source = image.convert("RGBA")
    width, height = source.size
    x_positions = _edge_positions(source, "x")
    y_positions = _edge_positions(source, "y")
    scale_x, origin_x, source_cols, method_x = _axis_info(
        x_positions, width, max(1, target_size[0])
    )
    scale_y, origin_y, source_rows, method_y = _axis_info(
        y_positions, height, max(1, target_size[1])
    )
    method = method_x if method_x == method_y else f"{method_x}/{method_y}"
    return GridInfo(
        scale_x=scale_x,
        scale_y=scale_y,
        origin_x=origin_x,
        origin_y=origin_y,
        source_size=(width, height),
        target_size=target_size,
        source_cols=source_cols,
        source_rows=source_rows,
        method=method,
    )


def _dominant_cell(image: Image.Image, box: tuple[int, int, int, int]) -> RGBA:
    """Most frequent visible colour in a source cell; transparent when mostly empty."""
    left, top, right, bottom = box
    left = max(0, min(image.width, left))
    right = max(left + 1, min(image.width, right))
    top = max(0, min(image.height, top))
    bottom = max(top + 1, min(image.height, bottom))
    raw = image.crop((left, top, right, bottom)).tobytes()
    total = len(raw) // 4
    counts: dict[RGBA, int] = {}
    visible = 0
    for offset in range(0, len(raw), 4):
        pixel = (raw[offset], raw[offset + 1], raw[offset + 2], raw[offset + 3])
        if pixel[3] == 0:
            continue
        visible += 1
        counts[pixel] = counts.get(pixel, 0) + 1
    if visible == 0 or visible * 2 < total:
        return (0, 0, 0, 0)
    # Stable tie-break: frequency, then colour, so two machines agree.
    return min(counts, key=lambda pixel: (-counts[pixel], pixel))


def recover_grid(image: Image.Image, target_size: tuple[int, int]) -> Image.Image:
    """Snap a noisy render to `target_size` using one inferred grid and dominant cells."""
    source = image.convert("RGBA")
    if source.size == target_size:
        return source
    info = analyze_grid(source, target_size)
    target_w, target_h = target_size
    cells: list[RGBA] = []
    for y in range(target_h):
        y0 = round(info.origin_y + (y * info.source_rows / target_h) * info.scale_y)
        y1 = round(info.origin_y + ((y + 1) * info.source_rows / target_h) * info.scale_y)
        for x in range(target_w):
            x0 = round(info.origin_x + (x * info.source_cols / target_w) * info.scale_x)
            x1 = round(info.origin_x + ((x + 1) * info.source_cols / target_w) * info.scale_x)
            cells.append(_dominant_cell(source, (x0, y0, x1, y1)))
    result = Image.new("RGBA", target_size)
    result.putdata(cells)
    return result


__all__ = ["EDGE_COVERAGE", "EDGE_THRESHOLD", "GridInfo", "analyze_grid", "recover_grid"]
