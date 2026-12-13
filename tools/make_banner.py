"""Render the repository banner and social card from the project palette.

The banner is a committed asset, not a hosted image: both variants are generated
from the same palette as the documentation site, so a colour change is one edit
in this file plus one re-run. Text contrast is asserted before anything is
written; a palette tweak that fails WCAG 2.2 AA stops the build.

Usage (from the repository root)::

    python tools/make_banner.py

Outputs ``.github/assets/banner-dark.svg``, ``banner-light.svg`` and
``social-preview.svg``. The PNG social preview is rendered from the SVG by hand
(see ``DOCS_AUDIT.md``); GitHub does not accept SVG in Settings -> Social preview.
"""

from __future__ import annotations

import sys
from pathlib import Path

OUT = Path(".github/assets")

TITLE = "stable-diff-game-asset-generator"
TAGLINE = "Pixel art as a reproducible build output"
KICKER = "ASSET PIPELINE  /  COMFYUI  /  MIT"

# The site preset (aurora, amber hue) expressed as hex, because SVG renderers do
# not reliably parse oklch(). Values are checked for contrast below.
DARK = {
    "bg": "#0d1114",
    "fg": "#edf1f4",
    "muted": "#a8b6c1",
    "accent": "#f2a65a",
    "accent2": "#8ecae6",
    "line": "#27333c",
}
LIGHT = {
    "bg": "#fbfaf7",
    "fg": "#1b1f23",
    "muted": "#4e5b66",
    "accent": "#a8481c",
    "accent2": "#1f6f8b",
    "line": "#e0ded8",
}

# The 4x4 pixel mark from docs/assets/logo.svg. One letter per cell; the same
# palette on both surfaces keeps the banner and the favicon recognisably related.
PIXELS = [
    "wwrr",
    "ryyr",
    "rybr",
    "wrrw",
]
PIXEL_COLOURS = {
    "w": "#f2a65a",
    "r": "#e76f51",
    "y": "#f4d35e",
    "b": "#8ecae6",
}

SANS = "ui-sans-serif, system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"


def _linear(value: int) -> float:
    channel = value / 255
    return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4


def luminance(colour: str) -> float:
    """Relative luminance of a ``#rrggbb`` colour (WCAG 2.x definition)."""
    number = int(colour.lstrip("#"), 16)
    return (
        0.2126 * _linear((number >> 16) & 255)
        + 0.7152 * _linear((number >> 8) & 255)
        + 0.0722 * _linear(number & 255)
    )


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def assert_contrast(palette: dict[str, str], label: str) -> None:
    checks = (
        ("fg/bg", palette["fg"], palette["bg"], 4.5),
        ("muted/bg", palette["muted"], palette["bg"], 4.5),
        ("accent/bg", palette["accent"], palette["bg"], 3.0),
    )
    for name, ink, paper, minimum in checks:
        got = contrast(ink, paper)
        if got < minimum:
            raise SystemExit(f"{label}: {name} contrast {got:.2f} is below the required {minimum}")


def escape(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def fit_size(text: str, width: int, cap: int, floor: int = 24) -> int:
    """Largest size at which the title fits in ``width`` (rough advance width)."""
    estimate = int(width / (len(text) * 0.56))
    return max(floor, min(cap, estimate))


def pixel_mark(x: int, y: int, cell: int, frame: str) -> str:
    cells = []
    for row, line in enumerate(PIXELS):
        for column, key in enumerate(line.rstrip()):
            if key == ".":
                continue
            cells.append(
                f'<rect x="{x + column * cell}" y="{y + row * cell}" '
                f'width="{cell}" height="{cell}" '
                f'fill="{PIXEL_COLOURS[key]}"/>'
            )
    size = cell * len(PIXELS[0])
    return (
        f'<g role="presentation">'
        f'<rect x="{x - cell}" y="{y - cell}" width="{size + cell * 2}" '
        f'height="{size + cell * 2}" fill="none" stroke="{frame}" '
        f'stroke-opacity=".55"/>' + "".join(cells) + "</g>"
    )


def banner(scheme: str, width: int = 1280, height: int = 320) -> str:
    palette = DARK if scheme == "dark" else LIGHT
    assert_contrast(palette, scheme)

    works = pixel_mark(int(width * 0.775), height // 2 - 62, 30, palette["line"])
    title = fit_size(TITLE, int(width * 0.62), 46)
    tagline_size = 22
    kicker_size = 13
    x = 72

    glow = ""
    if scheme == "dark":
        glow = (
            f'<radialGradient id="glow" cx="82%" cy="40%" r="42%">'
            f'<stop offset="0" stop-color="{palette["accent"]}" stop-opacity=".20"/>'
            f'<stop offset="1" stop-color="{palette["accent"]}" stop-opacity="0"/>'
            f"</radialGradient>"
            f'<rect width="{width}" height="{height}" fill="url(#glow)"/>'
        )

    grid = (
        f'<g stroke="{palette["line"]}" stroke-width="1" stroke-opacity=".5">'
        + "".join(f'<path d="M{column} 0V{height}"/>' for column in range(0, width, 64))
        + "</g>"
    )

    footer = "PYTHON 3.11+  /  NO GPU NEEDED TO TEST  /  ENGINE-NEUTRAL PACKS"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"',
        f' viewBox="0 0 {width} {height}" role="img"',
        f' aria-label="{escape(TITLE)}: {escape(TAGLINE)}">',
        f'<rect width="{width}" height="{height}" fill="{palette["bg"]}"/>',
        grid,
        glow,
        works,
        f'<rect x="{x}" y="{height // 2 - 96}" width="56" height="4"',
        f' fill="{palette["accent"]}"/>',
        f'<text x="{x}" y="{height // 2 - 68}" font-family="{MONO}"',
        f' font-size="{kicker_size}" letter-spacing="2.4"',
        f' fill="{palette["muted"]}">{escape(KICKER)}</text>',
        f'<text x="{x}" y="{height // 2 + 20}" font-family="{SANS}"',
        f' font-size="{title}" font-weight="700" letter-spacing="-1.2"',
        f' fill="{palette["fg"]}">{escape(TITLE)}</text>',
        f'<text x="{x}" y="{height // 2 + 62}" font-family="{SANS}"',
        f' font-size="{tagline_size}" fill="{palette["muted"]}">',
        f"{escape(TAGLINE)}</text>",
        f'<path d="M{x} {height - 44}H{width - x}" stroke="{palette["line"]}"',
        ' stroke-width="1"/>',
        f'<text x="{x}" y="{height - 22}" font-family="{MONO}"',
        ' font-size="12" letter-spacing="1.4"',
        f' fill="{palette["muted"]}">{footer}</text>',
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


def social(scheme: str, width: int = 1280, height: int = 640) -> str:
    palette = DARK if scheme == "dark" else LIGHT
    assert_contrast(palette, scheme)

    works = pixel_mark(width - 420, 132, 54, palette["line"])
    title = fit_size(TITLE, width - 240, 62, floor=34)
    tagline_size = 26

    glow = ""
    if scheme == "dark":
        glow = (
            f'<radialGradient id="glow" cx="80%" cy="26%" r="46%">'
            f'<stop offset="0" stop-color="{palette["accent"]}" stop-opacity=".22"/>'
            f'<stop offset="1" stop-color="{palette["accent"]}" stop-opacity="0"/>'
            f"</radialGradient>"
            f'<rect width="{width}" height="{height}" fill="url(#glow)"/>'
        )

    grid = (
        f'<g stroke="{palette["line"]}" stroke-width="1" stroke-opacity=".45">'
        + "".join(f'<path d="M{column} 0V{height}"/>' for column in range(0, width, 80))
        + "</g>"
    )

    footer = "PYTHON 3.11+  /  COMFYUI OVER HTTP  /  ENGINE-NEUTRAL PACKS"
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"',
        f' viewBox="0 0 {width} {height}" role="img"',
        f' aria-label="{escape(TITLE)}: {escape(TAGLINE)}">',
        f'<rect width="{width}" height="{height}" fill="{palette["bg"]}"/>',
        grid,
        glow,
        works,
        '<rect x="96" y="196" width="64" height="4"',
        f' fill="{palette["accent"]}"/>',
        f'<text x="96" y="238" font-family="{MONO}" font-size="14"',
        ' letter-spacing="2.6"',
        f' fill="{palette["muted"]}">{escape(KICKER)}</text>',
        f'<text x="96" y="330" font-family="{SANS}" font-size="{title}"',
        ' font-weight="700" letter-spacing="-1.6"',
        f' fill="{palette["fg"]}">{escape(TITLE)}</text>',
        f'<text x="96" y="384" font-family="{SANS}"',
        f' font-size="{tagline_size}" fill="{palette["muted"]}">',
        f"{escape(TAGLINE)}</text>",
        f'<path d="M96 486H{width - 96}" stroke="{palette["line"]}"',
        ' stroke-width="1"/>',
        f'<text x="96" y="524" font-family="{MONO}" font-size="13"',
        ' letter-spacing="1.6"',
        f' fill="{palette["muted"]}">{footer}</text>',
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


FONT_CANDIDATES = {
    "bold": (
        "C:/Windows/Fonts/segoeuib.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ),
    "regular": (
        "C:/Windows/Fonts/segoeui.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ),
    "mono": (
        "C:/Windows/Fonts/consola.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/System/Library/Fonts/Supplemental/Andale Mono.ttf",
    ),
}


def _font(kind: str, size: int):
    from PIL import ImageFont

    for candidate in FONT_CANDIDATES[kind]:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    raise FileNotFoundError(f"no usable {kind} font found")


def render_png(path: Path, width: int = 1280, height: int = 640) -> None:
    """Render the social card as PNG.

    GitHub accepts only PNG/JPEG/GIF for the social preview, so this mirrors the
    SVG composition with Pillow. It is a convenience for regenerating the
    committed file; a machine without the listed fonts can still write the SVGs.
    """
    from PIL import Image, ImageDraw, ImageFilter

    palette = DARK
    assert_contrast(palette, "dark")
    image = Image.new("RGB", (width, height), palette["bg"])

    # Faint vertical grid, then a soft accent glow behind the mark.
    grid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    grid_draw = ImageDraw.Draw(grid)
    for column in range(0, width, 80):
        grid_draw.line([(column, 0), (column, height)], fill=(*_rgb(palette["line"]), 115), width=1)
    image = Image.alpha_composite(image.convert("RGBA"), grid)

    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse([880, -140, 1560, 480], fill=(*_rgb(palette["accent"]), 46))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    image = Image.alpha_composite(image, glow)

    draw = ImageDraw.Draw(image)
    cell = 54
    mark_x, mark_y = width - 420, 132
    size = cell * len(PIXELS[0])
    draw.rectangle(
        [mark_x - cell, mark_y - cell, mark_x + size + cell, mark_y + size + cell],
        outline=_rgb(palette["line"]),
        width=1,
    )
    for row, line in enumerate(PIXELS):
        for column, key in enumerate(line.rstrip()):
            draw.rectangle(
                [
                    mark_x + column * cell,
                    mark_y + row * cell,
                    mark_x + (column + 1) * cell - 1,
                    mark_y + (row + 1) * cell - 1,
                ],
                fill=_rgb(PIXEL_COLOURS[key]),
            )

    title_size = fit_size(TITLE, width - 240, 62, floor=34)
    draw.rectangle([96, 196, 160, 200], fill=_rgb(palette["accent"]))
    draw.text((96, 218), KICKER, font=_font("mono", 14), fill=_rgb(palette["muted"]))
    draw.text((96, 278), TITLE, font=_font("bold", title_size), fill=_rgb(palette["fg"]))
    draw.text((96, 358), TAGLINE, font=_font("regular", 26), fill=_rgb(palette["muted"]))
    draw.line([(96, 486), (width - 96, 486)], fill=_rgb(palette["line"]), width=1)
    draw.text(
        (96, 506),
        "PYTHON 3.11+  /  COMFYUI OVER HTTP  /  ENGINE-NEUTRAL PACKS",
        font=_font("mono", 13),
        fill=_rgb(palette["muted"]),
    )

    image.convert("RGB").save(path, optimize=True)


def _rgb(colour: str) -> tuple[int, int, int]:
    number = int(colour.lstrip("#"), 16)
    return ((number >> 16) & 255, (number >> 8) & 255, number & 255)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        "banner-dark.svg": banner("dark"),
        "banner-light.svg": banner("light"),
        "social-preview.svg": social("dark"),
    }
    for name, svg in files.items():
        path = OUT / name
        path.write_text(svg, encoding="utf-8", newline="\n")
        size = len(path.read_bytes())
        if size > 40_000:
            print(f"{path}: {size} bytes (above the 40 KB banner budget)", file=sys.stderr)
            return 1
        print(f"wrote {path} ({size} bytes)")

    png = OUT / "social-preview.png"
    try:
        render_png(png)
    except (ImportError, FileNotFoundError) as error:
        print(f"skipped {png}: {error}", file=sys.stderr)
        return 0
    size = png.stat().st_size
    if size > 1_000_000:
        print(f"{png}: {size} bytes (GitHub's limit is 1 MB)", file=sys.stderr)
        return 1
    print(f"wrote {png} ({size} bytes)")
    print("Upload social-preview.png in Settings -> Social preview.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
