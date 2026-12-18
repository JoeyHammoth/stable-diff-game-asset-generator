#!/usr/bin/env python3
"""Build the wiki's live Changelog and Roadmap pages from their single sources.

The wiki is published from ``docs/wiki/`` to a separate repository, so a copy of
``CHANGELOG.md`` or the roadmap would go stale unless something regenerates it.
This tool is that something:

* ``Changelog.md`` is rendered from ``CHANGELOG.md``.
* ``Roadmap.md`` is rendered from ``docs/10-modernization-roadmap.md``, with
  relative documentation links rewritten to the published site so they work on
  GitHub's wiki.

Run it after editing either source::

    python tools/wiki_sync.py            # refresh docs/wiki/Changelog.md and Roadmap.md
    python tools/wiki_sync.py --check    # fail when a checked-in copy is stale
    python tools/wiki_sync.py --stage DIR  # write the full wiki tree for publishing
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://joeyhammoth.github.io/stable-diff-game-asset-generator"
REPO = "https://github.com/JoeyHammoth/stable-diff-game-asset-generator"
BOARD = "https://github.com/users/JoeyHammoth/projects/15"
WIKI_DIR = "docs/wiki"

LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
SKIP_PREFIXES = ("#", "http://", "https://", "mailto:", "tel:", "data:")


def _site_url(root: Path, source_rel: str, target: str) -> str:
    """Turn a relative ``*.md`` link into its GitHub Pages URL."""
    if target.startswith(SKIP_PREFIXES):
        return target
    path_part, _, fragment = target.partition("#")
    if not path_part.endswith(".md"):
        return target
    source = root / source_rel
    resolved = (source.parent / path_part).resolve()
    docs_root = (root / "docs").resolve()
    try:
        relative = resolved.relative_to(docs_root)
    except ValueError:
        return target
    page = relative.with_suffix("").as_posix()
    url = f"{SITE}/{page}/"
    if fragment:
        url += f"#{fragment}"
    return url


def rewrite_links(text: str, source_rel: str, root: Path = ROOT) -> str:
    def replace(match: re.Match[str]) -> str:
        return f"]({_site_url(root, source_rel, match.group(1))})"

    return LINK_RE.sub(replace, text)


def _with_note(text: str, note: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[0].startswith("# "):
        return "\n".join([lines[0], "", note, *lines[1:]])
    return f"{note}\n\n{text}"


def expected_pages(root: Path = ROOT) -> dict[str, str]:
    """Return the generated wiki pages, keyed by file name."""
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    changelog = rewrite_links(changelog, "CHANGELOG.md", root)
    changelog = _with_note(
        changelog,
        f"> Generated from [`CHANGELOG.md`]({REPO}/blob/main/CHANGELOG.md) by "
        "`tools/wiki_sync.py`. Edit the source, not this page.",
    )

    roadmap = (root / "docs/10-modernization-roadmap.md").read_text(encoding="utf-8")
    roadmap = rewrite_links(roadmap, "docs/10-modernization-roadmap.md", root)
    roadmap = _with_note(
        roadmap,
        f"> Generated from [`docs/10-modernization-roadmap.md`]"
        f"({REPO}/blob/main/docs/10-modernization-roadmap.md) by `tools/wiki_sync.py`. "
        f"The live state is on the [project board]({BOARD}) and [open issues]({REPO}/issues).",
    )
    return {"Changelog.md": changelog, "Roadmap.md": roadmap}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write LF bytes so a Windows checkout and a Linux runner compare equal.
    path.write_bytes(text.replace("\r\n", "\n").encode("utf-8"))


def write(root: Path = ROOT) -> list[Path]:
    """Write the generated pages into docs/wiki/."""
    written: list[Path] = []
    for name, text in expected_pages(root).items():
        path = root / WIKI_DIR / name
        _write(path, text)
        written.append(path)
    return written


def check(root: Path = ROOT) -> list[str]:
    """Return one message per missing or stale generated wiki page."""
    found: list[str] = []
    for name, expected in expected_pages(root).items():
        path = root / WIKI_DIR / name
        if not path.is_file():
            found.append(f"{WIKI_DIR}/{name} is missing; run python tools/wiki_sync.py")
            continue
        current = path.read_text(encoding="utf-8")
        if current.replace("\r\n", "\n") != expected:
            found.append(f"{WIKI_DIR}/{name} is stale; run python tools/wiki_sync.py")
    return found


def stage(root: Path = ROOT, out: Path = ROOT / "build/wiki") -> list[Path]:
    """Write the whole wiki tree to ``out`` for the publish workflow."""
    out.mkdir(parents=True, exist_ok=True)
    expected = expected_pages(root)
    written: list[Path] = []
    for name, text in expected.items():
        path = out / name
        _write(path, text)
        written.append(path)
    wiki_dir = root / WIKI_DIR
    for source in sorted(wiki_dir.glob("*.md")):
        if source.name == "README.md" or source.name in expected:
            continue
        target = out / source.name
        shutil.copyfile(source, target)
        written.append(target)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="fail when a generated page is stale")
    group.add_argument("--stage", type=Path, metavar="DIR", help="write the wiki tree to DIR")
    args = parser.parse_args(argv)

    if args.check:
        found = check()
        if found:
            print("\n".join(found), file=sys.stderr)
            return 1
        print("generated wiki pages are current")
        return 0
    if args.stage is not None:
        written = stage(out=args.stage)
        print(f"staged {len(written)} wiki page(s) in {args.stage}")
        return 0
    written = write()
    print(f"wrote {len(written)} generated wiki page(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
