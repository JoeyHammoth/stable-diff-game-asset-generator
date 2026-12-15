"""Motion: numbered frames to one loopable sheet (M4, issue #26).

The Wan 2.2 recipe family needs a live run. These tests cover the half that does not: the
frame order, the single loop period, the foot line, and the sheet.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from sdga.motion import (
    MotionError,
    assemble_sheet,
    build_sheet,
    detect_period,
    foot_line,
    frame_difference,
    frame_index,
    order_frames,
    stabilise_feet,
)


def _frame(colour: tuple[int, int, int, int] = (255, 0, 0, 255), *, top: int = 2) -> Image.Image:
    """An 8x8 frame with a 4-row opaque band starting at `top`."""
    image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    for y in range(top, top + 4):
        for x in range(8):
            image.putpixel((x, y), colour)
    return image


def test_frames_are_ordered_by_their_number_not_their_name():
    paths = [Path("v_10.png"), Path("v_2.png"), Path("v_1.png")]

    assert [path.name for path in order_frames(paths)] == ["v_1.png", "v_2.png", "v_10.png"]


def test_a_frame_without_a_number_is_refused():
    with pytest.raises(MotionError, match="carries no frame number"):
        frame_index(Path("walk.png"))


def test_identical_frames_score_zero_and_different_frames_do_not():
    assert frame_difference(_frame(), _frame()) == 0.0
    assert frame_difference(_frame(), _frame((0, 0, 255, 255))) > 0.2


def test_frames_of_different_sizes_are_refused():
    with pytest.raises(MotionError, match="differ in size"):
        frame_difference(_frame(), Image.new("RGBA", (4, 4)))


def test_the_period_is_the_first_frame_that_matches_the_first():
    first, second, third = _frame(), _frame((0, 0, 255, 255)), _frame((0, 255, 0, 255))

    assert detect_period([first, second, third, first, second]) == 3


def test_a_clip_that_never_returns_to_its_first_frame_is_refused():
    # A sheet cut from a clip that does not loop pops on every repeat, so this is an error.
    frames = [_frame((index * 80, 0, 0, 255)) for index in range(4)]

    with pytest.raises(MotionError, match="does not loop"):
        detect_period(frames)


def test_the_foot_line_is_the_lowest_opaque_row():
    assert foot_line(_frame(top=2)) == 5
    assert foot_line(Image.new("RGBA", (8, 8), (0, 0, 0, 0))) is None


def test_stabilise_feet_plants_every_frame_on_the_median_line():
    frames = [_frame(top=2), _frame(top=4)]

    shifted, line = stabilise_feet(frames)

    assert line == 6
    assert [foot_line(frame) for frame in shifted] == [6, 6]


def test_a_frame_that_draws_nothing_is_left_alone():
    blank = Image.new("RGBA", (8, 8), (0, 0, 0, 0))

    shifted, line = stabilise_feet([_frame(top=2), blank])

    assert line == 5
    assert foot_line(shifted[1]) is None


def test_the_sheet_is_a_grid_of_the_declared_shape():
    sheet = assemble_sheet([_frame() for _ in range(4)], columns=2, rows=2)

    assert sheet.size == (16, 16)


def test_a_sheet_with_too_few_cells_is_refused():
    with pytest.raises(MotionError, match="do not fit"):
        assemble_sheet([_frame() for _ in range(5)], columns=2, rows=2)


def test_build_sheet_keeps_one_cycle_and_reports_what_it_inferred(tmp_path: Path):
    first, second = _frame(top=2), _frame((0, 0, 255, 255), top=4)
    for index, frame in enumerate([first, second, first], start=1):
        frame.save(tmp_path / f"walk_{index}.png")

    result = build_sheet(sorted(tmp_path.glob("walk_*.png")), columns=2, rows=2)

    # The clip holds one cycle of two frames, so the sheet holds two frames, not three.
    assert result.frames == 2
    assert result.period == 2
    assert result.sheet.size == (16, 16)
    assert result.to_dict()["sheet_size"] == [16, 16]
