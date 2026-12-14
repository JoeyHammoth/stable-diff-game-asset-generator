#!/usr/bin/env python3
"""Render the README blocks that go stale, and fail when one is out of date.

A hand-typed test count is correct on the commit that adds it and wrong on the
next one. This script owns every place the README and the site landing page
state the size of the suite, and it owns the badge row beside them, so a new
test means one ``render`` rather than a search across two files.

Facts, and where each comes from:

* test count -- ``pytest --collect-only -q -m "not gpu"``, the same selection
  CI runs, so the number cannot include a test the runner never executes;
* Python floor and version -- ``pyproject.toml``.

The markers below are the contract. ``render`` rewrites what sits between them;
``check`` compares the files with what ``render`` would write and names each
stale file. A missing or duplicated marker is an error, because a block that
was deleted on purpose and a block that drifted look the same otherwise.

Usage (from the repository root)::

    python tools/readme_facts.py render
    python tools/readme_facts.py check
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = Path("README.md")
INDEX = Path("docs/index.md")
PYPROJECT = Path("pyproject.toml")

REPO = "JoeyHammoth/stable-diff-game-asset-generator"
SITE = "https://joeyhammoth.github.io/stable-diff-game-asset-generator/"

BADGES = "BADGES"
FACTS = "FACTS"
TESTS = "TESTS"

# `-p no:cacheprovider` keeps the collection from writing .pytest_cache into a
# checkout that only wanted a number.
COLLECT = ("pytest", "-m", "not gpu", "--collect-only", "-q", "-p", "no:cacheprovider")
COLLECTED_RE = re.compile(r"^(\d+)(?:/(\d+))? tests? collected", re.MULTILINE)
INLINE_RE = re.compile(
    r"<!-- TESTS:START -->.*?<!-- TESTS:END -->",
    re.DOTALL,
)


class FactsError(ValueError):
    """A fact that cannot be read, or a file without its markers."""


@dataclass(frozen=True)
class Facts:
    tests: int
    python_min: str
    version: str


def collect_tests(root: Path = ROOT) -> int:
    """Count the tests ``pytest -m "not gpu"`` would run, without running one."""
    result = subprocess.run(
        [sys.executable, "-m", *COLLECT],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if result.returncode != 0:
        raise FactsError(f"pytest collection failed:\n{result.stdout}{result.stderr}")
    match = COLLECTED_RE.search(result.stdout)
    if match is None:
        raise FactsError("pytest printed no collection summary; cannot read a test count")
    # "485/486 tests collected (1 deselected)" also reports the deselected
    # total; the selected count is the one the reader cares about.
    return int(match.group(1))


def _project_value(text: str, key: str) -> str:
    match = re.search(rf'^{re.escape(key)}\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if match is None:
        raise FactsError(f"pyproject.toml has no {key!r} in [project]")
    return match.group(1)


def read_facts(root: Path = ROOT, *, tests: int | None = None) -> Facts:
    """Read the project facts, collecting the test count unless one is given."""
    text = (root / PYPROJECT).read_text(encoding="utf-8")
    requires = _project_value(text, "requires-python")
    floor = re.search(r"(\d+)\.(\d+)", requires)
    if floor is None:
        raise FactsError(f"requires-python {requires!r} has no major.minor version")
    return Facts(
        tests=collect_tests(root) if tests is None else tests,
        python_min=f"{floor.group(1)}.{floor.group(2)}",
        version=_project_value(text, "version"),
    )


def render_badges(facts: Facts) -> str:
    # shields.io wants `+` escaped as %2B.
    quoted = f"{facts.python_min}%2B"
    ci = f"https://github.com/{REPO}/actions/workflows/ci.yml"
    style = "style=flat-square&labelColor=0d1114"
    return "\n".join(
        (
            f"[![CI]({ci}/badge.svg)]({ci})",
            f"[![Docs](https://img.shields.io/badge/docs-online-a8481c?{style})]({SITE})",
            f"[![Licence](https://img.shields.io/badge/licence-MIT-a8481c?{style})](LICENSE)",
            f"[![Python](https://img.shields.io/badge/python-{quoted}-a8481c?{style})]"
            "(pyproject.toml)",
        )
    )


def render_facts(facts: Facts) -> str:
    return (
        f"The GPU-free suite is **{facts.tests} tests**. CI runs every one of them on each pull\n"
        "request, on a runner with no GPU, no ComfyUI and no torch."
    )


def _block_re(name: str) -> re.Pattern[str]:
    return re.compile(
        rf"<!-- {name}:START -->.*?<!-- {name}:END -->",
        re.DOTALL,
    )


def replace_block(text: str, name: str, body: str, *, where: str) -> str:
    """Replace exactly one START/END block, or explain why it cannot be done."""
    pattern = _block_re(name)
    found = len(pattern.findall(text))
    if found != 1:
        raise FactsError(f"{where}: expected one <!-- {name}:START --> block, found {found}")
    return pattern.sub(
        f"<!-- {name}:START -->\n{body}\n<!-- {name}:END -->",
        text,
    )


def replace_inline(text: str, value: int, *, where: str) -> str:
    """Replace every inline TESTS marker pair; a page may state the count twice."""
    if not INLINE_RE.search(text):
        raise FactsError(f"{where}: no <!-- TESTS:START --> marker")
    return INLINE_RE.sub(f"<!-- TESTS:START -->{value}<!-- TESTS:END -->", text)


def update_readme(text: str, facts: Facts) -> str:
    # Messages use the POSIX form so a Windows run reads like the docs and CI.
    text = replace_block(text, BADGES, render_badges(facts), where=README.as_posix())
    return replace_block(text, FACTS, render_facts(facts), where=README.as_posix())


def update_index(text: str, facts: Facts) -> str:
    return replace_inline(text, facts.tests, where=INDEX.as_posix())


FILES = {
    README: update_readme,
    INDEX: update_index,
}


def stale(root: Path = ROOT, facts: Facts | None = None) -> dict[Path, str]:
    """Return the files that differ from their rendered form, with the expected text."""
    known = read_facts(root) if facts is None else facts
    problems: dict[Path, str] = {}
    for relative, update in FILES.items():
        path = root / relative
        current = path.read_text(encoding="utf-8")
        expected = update(current, known)
        if expected != current:
            problems[relative] = expected
    return problems


def render(root: Path = ROOT, facts: Facts | None = None) -> list[Path]:
    """Rewrite every stale file and return the paths that changed."""
    known = read_facts(root) if facts is None else facts
    written: list[Path] = []
    for relative, expected in stale(root, known).items():
        # newline="" keeps the file's existing line endings: the checkout is LF
        # and a rewrite must not turn the whole README into a diff.
        path = root / relative
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(expected)
        written.append(relative)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "command",
        choices=("render", "check"),
        help="render: rewrite the blocks. check: fail when one is stale.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT,
        help="repository root (default: the checkout this script lives in)",
    )
    args = parser.parse_args(argv)

    try:
        if args.command == "render":
            written = render(args.root)
            for path in written:
                print(f"updated {path}")
            if not written:
                print("already current")
            return 0
        problems = stale(args.root)
    except FactsError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    if problems:
        for path in problems:
            print(
                f"{path}: stale; run `python tools/readme_facts.py render`",
                file=sys.stderr,
            )
        return 1
    print(f"{len(FILES)} generated blocks match the code")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
