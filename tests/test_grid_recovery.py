from __future__ import annotations

from PIL import Image

from sdga.postprocess import OpContext, apply_chain
from sdga.postprocess.grid import analyze_grid, recover_grid
from sdga.validate import GateContext, grid_consistency

PALETTE = (
    (31, 34, 41),
    (45, 52, 60),
    (58, 99, 64),
    (74, 124, 74),
    (120, 164, 96),
    (198, 214, 163),
    (200, 72, 72),
    (240, 168, 72),
)


def _blocks(size: tuple[int, int]) -> Image.Image:
    width, height = size
    image = Image.new("RGBA", size)
    for y in range(height):
        for x in range(width):
            red, green, blue = PALETTE[(x * 3 + y * 5) % len(PALETTE)]
            image.putpixel((x, y), (red, green, blue, 255))
    return image


def _fake_render(blocks: Image.Image, scale: float) -> Image.Image:
    size = (round(blocks.width * scale), round(blocks.height * scale))
    return blocks.resize(size, Image.Resampling.NEAREST)


def test_non_integer_fake_scale_recovers_the_original_cells():
    original = _blocks((16, 16))
    render = _fake_render(original, 12.5)

    info = analyze_grid(render, (16, 16))
    recovered = recover_grid(render, (16, 16))

    assert abs(info.scale_x - 12.5) < 0.8
    assert abs(info.scale_y - 12.5) < 0.8
    assert info.source_cols == 16
    assert info.source_rows == 16
    assert recovered.tobytes() == original.convert("RGBA").tobytes()


def test_grid_recover_records_tool_scale_and_palette_hash():
    context = OpContext(size=(16, 16), palette=PALETTE, grid=16)
    recovered = apply_chain(_fake_render(_blocks((16, 16)), 12.5), ["grid_recover"], context)

    assert recovered.size == (16, 16)
    meta = context.grid_meta
    assert meta["tool"] == "sdga.grid_recover"
    assert meta["tool_version"]
    assert meta["palette_sha256"].startswith("sha256:")
    assert abs(float(meta["scale_x"]) - 12.5) < 0.8
    assert meta["source_cols"] == 16


def test_recovered_sequence_uses_one_palette_and_one_grid():
    first = _blocks((16, 16))
    second = _blocks((16, 16)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    sheet = Image.new("RGBA", (32, 16))
    sheet.paste(first, (0, 0))
    sheet.paste(second, (16, 0))
    render = _fake_render(sheet, 12.5)

    context = OpContext(size=(32, 16), palette=PALETTE, grid=16, frames=2, layout=(2, 1))
    out = apply_chain(render, ["grid_recover", "palette_snap"], context)

    assert out.size == (32, 16)
    visible = {
        pixel[:3]
        for pixel in (out.getpixel((x, y)) for y in range(16) for x in range(32))
        if pixel[3]
    }
    assert visible <= set(PALETTE)

    gate = grid_consistency(
        out,
        GateContext(
            size=(32, 16),
            frames=2,
            layout=(2, 1),
            palette=PALETTE,
            source=render,
        ),
    )
    assert gate.status == "pass", gate.to_dict()


def test_drifting_frame_scale_fails_the_grid_consistency_gate():
    first = _fake_render(_blocks((16, 16)), 12.5)
    second = _fake_render(_blocks((16, 16)), 10.0)
    # Put the two frames in a 2x1 source sheet; both cells are 200x200, but frame 1's
    # content has a different fake scale.
    source = Image.new("RGBA", (400, 200), (0, 0, 0, 0))
    source.paste(first, (0, 0))
    source.paste(second, (200, 0))

    result = grid_consistency(
        Image.new("RGBA", (32, 16)),
        GateContext(size=(32, 16), frames=2, layout=(2, 1), source=source),
    )
    assert result.status == "fail", result.to_dict()
    assert result.value["scale_spread"][0] > 0.5
