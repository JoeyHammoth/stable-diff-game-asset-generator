#!/usr/bin/env python3
"""Check that the documentation links resolve inside the repository.

``mkdocs build --strict`` fails on a page missing from the nav and on an
unresolved *page* link, but it never sees the wiki (published outside the docs
build) and it does not check ``README.md``. A relative link to a renamed file, or
an anchor that lost its heading, therefore survives every green build.

This checker reads the Markdown that ships, resolves each relative link, and
checks that a ``#anchor`` exists in its target. External URLs are skipped: a
network check turns a deterministic build into a flaky one, and a dead external
link is a review question, not a build failure.

Usage (from the repository root)::

    python tools/docs_links.py
    python tools/docs_links.py --check-external-log
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

# Community files at the root, the docs tree, and the wiki sources. Anything
# else is generated, vendored, or not Markdown a reader follows.
SOURCES = ("README.md", "CONTRIBUTING.md", "SUPPORT.md", "SECURITY.md", "CHANGELOG.md")
SOURCE_GLOBS = ("docs/**/*.md", "docs/wiki/*.md", ".github/*.md")

FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)*\1")
LINK_RE = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
HTML_ID_RE = re.compile(r"""(?:id|name)=["']([^"']+)["']""")
HTML_TAG_RE = re.compile(r"<[^>]+>")
SCHEMES = ("http://", "https://", "mailto:", "tel:", "data:", "ftp://", "//")


@dataclass(frozen=True)
class Link:
    source: Path
    line: int
    target: str


def markdown_files(root: Path = ROOT) -> list[Path]:
    files = [root / name for name in SOURCES if (root / name).is_file()]
    for pattern in SOURCE_GLOBS:
        files.extend(sorted(root.glob(pattern)))
    # de-duplicate while keeping a stable order, so the report reads the same
    # on every run and two globs overlapping cannot double a file's links.
    seen: dict[Path, None] = {}
    for path in files:
        seen.setdefault(path, None)
    return list(seen)


def strip_code(text: str) -> str:
    """Blank fenced blocks and inline spans, keeping line numbers intact."""
    out: list[str] = []
    inside = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            inside = not inside
            out.append("")
            continue
        out.append("" if inside else INLINE_CODE_RE.sub("", line))
    return "\n".join(out)


def links_in(path: Path, text: str) -> list[Link]:
    found: list[Link] = []
    for number, line in enumerate(strip_code(text).splitlines(), start=1):
        for match in LINK_RE.finditer(line):
            found.append(Link(source=path, line=number, target=match.group(1)))
    return found


def slug(heading: str) -> str:
    """GitHub-style anchor: lowercase, drop punctuation, spaces become hyphens."""
    text = HTML_TAG_RE.sub("", heading).strip()
    text = INLINE_CODE_RE.sub(lambda match: match.group(0).strip("`"), text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    # GitHub turns each space into one hyphen, so "Setup & Nodes" becomes
    # "setup--nodes" once the ampersand is dropped. Collapsing the run instead
    # would silently disagree with the anchors a reader clicks.
    return re.sub(r"\s", "-", text.strip())


def anchors(path: Path) -> set[str]:
    """Every anchor a reader can land on: heading slugs plus explicit ids."""
    text = strip_code(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for line in text.splitlines():
        heading = HEADING_RE.match(line)
        if heading is not None:
            found.add(slug(heading.group(2).rstrip("#")))
        found.update(HTML_ID_RE.findall(line))
    return found


def _target_file(path: Path) -> Path | None:
    """Resolve a link target to a file, allowing a directory to mean its index."""
    if path.exists() and path.is_dir():
        for name in ("index.md", "README.md"):
            candidate = path / name
            if candidate.is_file():
                return candidate
        return None
    if path.is_file():
        return path
    # MkDocs serves `page/` from `page.md`; accept the extensionless form when
    # the file it means is unambiguous.
    if path.suffix == "" and path.with_suffix(".md").is_file():
        return path.with_suffix(".md")
    return None


def problems(root: Path = ROOT) -> list[str]:
    """Return one message per broken link, in file order."""
    found: list[str] = []
    for source in markdown_files(root):
        text = source.read_text(encoding="utf-8")
        for link in links_in(source, text):
            target = link.target
            where = f"{source.relative_to(root).as_posix()}:{link.line}"
            if target.startswith(SCHEMES):
                continue
            path_part, _, fragment = target.partition("#")
            path_part = unquote(path_part)
            if not path_part:
                # Same-page anchor.
                if fragment and fragment not in anchors(source):
                    found.append(f"{where}: no heading for #{fragment} in this page")
                continue
            resolved = (source.parent / path_part).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                found.append(f"{where}: {target} points outside the repository")
                continue
            target_file = _target_file(resolved)
            if target_file is None:
                found.append(f"{where}: {target} does not exist")
                continue
            if fragment and target_file.suffix == ".md":
                if fragment not in anchors(target_file):
                    found.append(f"{where}: {target} has no heading for #{fragment}")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="repository root (default: the checkout this script lives in)",
    )
    args = parser.parse_args(argv)

    files = markdown_files(args.root)
    total = sum(len(links_in(path, path.read_text(encoding="utf-8"))) for path in files)
    found = problems(args.root)
    if found:
        print("\n".join(found), file=sys.stderr)
        print(f"{len(found)} broken link(s)", file=sys.stderr)
        return 1
        print(f"{len(files)} files, {total} links, all resolve")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
