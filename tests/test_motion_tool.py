"""The motion sheet tool (M4, issue #26).

`tools/motion_sheet.py` is the command-line caller for `sdga.motion`. These tests run the
command on fixture frames: they cover the tool's arguments, its report, and its exit codes, not
a live Wan run.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from tools import motion_sheet


def _frame(colour: tuple[int, int, int, int] = (255, 0, 0, 255), *, top: int = 2) -> Image.Image:
    """An 8x8 frame with a 4-row opaque band starting at `top`."""
    image = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    for y in range(top, top + 4):
        for x in range(8):
            image.putpixel((x, y), colour)
    return image


def _write_cycle(directory: Path) -> None:
    """Three frames: two distinct frames and a return to the first, so one period is 2."""
    first = _frame((255, 0, 0, 255), top=2)
    second = _frame((0, 0, 255, 255), top=4)
    for index, frame in enumerate([first, second, first], start=1):
        frame.save(directory / f"walk_{index}.png")


def test_a_directory_of_frames_becomes_a_sheet_and_a_report(tmp_path: Path, capsys):
    _write_cycle(tmp_path)
    out = tmp_path / "walk.png"
    report_path = tmp_path / "walk.json"

    code = motion_sheet.main(
        [
            "--frames",
            str(tmp_path),
            "--columns",
            "2",
            "--rows",
            "1",
            "--out",
            str(out),
            "--report",
            str(report_path),
        ]
    )

    assert code == 0
    sheet = Image.open(out)
    assert sheet.size == (16, 8)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["input_frames"] == 3  # the clip had three frames
    assert report["period"] == 2  # one loop is two frames
    assert report["frames"] == 2
    assert report["columns"] == 2
    assert report["rows"] == 1
    assert report["sheet"] == str(out)
    assert json.loads(capsys.readouterr().out) == report


def test_frame_files_can_be_named_one_by_one_in_reverse_order(tmp_path: Path):
    _write_cycle(tmp_path)
    out = tmp_path / "walk.png"
    listed = [str(tmp_path / f"walk_{index}.png") for index in (3, 1, 2)]

    code = motion_sheet.main(
        ["--frames", *listed, "--columns", "2", "--rows", "2", "--out", str(out)]
    )

    assert code == 0
    sheet = Image.open(out)
    assert sheet.size == (16, 16)  # 2 frames by number, not 3 by name


def test_a_missing_flag_returns_two(tmp_path: Path, capsys):
    code = motion_sheet.main(["--frames", str(tmp_path)])

    assert code == 2
    assert "--out" in capsys.readouterr().err


def test_a_frame_the_route_cannot_use_returns_three(tmp_path: Path, capsys):
    _frame().save(tmp_path / "walk.png")  # no number in the name

    code = motion_sheet.main(
        [
            "--frames",
            str(tmp_path),
            "--columns",
            "1",
            "--rows",
            "1",
            "--out",
            str(tmp_path / "o.png"),
        ]
    )

    assert code == 3
    assert "carries no frame number" in capsys.readouterr().err
    assert not (tmp_path / "o.png").exists()


def test_an_empty_directory_returns_three(tmp_path: Path, capsys):
    code = motion_sheet.main(
        [
            "--frames",
            str(tmp_path),
            "--columns",
            "1",
            "--rows",
            "1",
            "--out",
            str(tmp_path / "o.png"),
        ]
    )

    assert code == 3
    assert "no frames found" in capsys.readouterr().err


def test_a_clip_that_does_not_loop_returns_three(tmp_path: Path, capsys):
    _frame((255, 0, 0, 255)).save(tmp_path / "walk_1.png")
    _frame((0, 0, 255, 255)).save(tmp_path / "walk_2.png")

    code = motion_sheet.main(
        [
            "--frames",
            str(tmp_path),
            "--columns",
            "2",
            "--rows",
            "1",
            "--out",
            str(tmp_path / "o.png"),
        ]
    )

    assert code == 3
    assert "does not loop" in capsys.readouterr().err
