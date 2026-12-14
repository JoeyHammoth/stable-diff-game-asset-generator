from pathlib import Path

import pytest

from tools.readme_facts import (
    Facts,
    FactsError,
    render,
    render_badges,
    render_facts,
    replace_block,
    stale,
    update_index,
    update_readme,
)

FACTS = Facts(tests=42, python_min="3.11", version="0.1.0")

README_TEMPLATE = """# title

<!-- BADGES:START -->
old badge
<!-- BADGES:END -->

## What is verified today

<!-- FACTS:START -->
old facts
<!-- FACTS:END -->
"""

INDEX_TEMPLATE = """<li><!-- TESTS:START -->1<!-- TESTS:END --> GPU-free tests</li>

| row | <!-- TESTS:START -->1<!-- TESTS:END --> tests |
"""

PYPROJECT = '[project]\nversion = "0.1.0"\nrequires-python = ">=3.11"\n'


def _project(tmp_path: Path) -> Path:
    (tmp_path / "README.md").write_text(README_TEMPLATE, encoding="utf-8", newline="")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "index.md").write_text(INDEX_TEMPLATE, encoding="utf-8", newline="")
    (tmp_path / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8", newline="")
    return tmp_path


def test_badges_carry_the_python_floor_and_one_line_each() -> None:
    text = render_badges(FACTS)
    assert "python-3.11%2B" in text
    assert "actions/workflows/ci.yml/badge.svg" in text
    assert len(text.splitlines()) == 4


def test_facts_name_the_count_and_the_runner() -> None:
    text = render_facts(FACTS)
    assert "**42 tests**" in text
    assert "no GPU" in text


def test_update_readme_rewrites_both_blocks() -> None:
    updated = update_readme(README_TEMPLATE, FACTS)
    assert "old badge" not in updated
    assert "old facts" not in updated
    assert updated.count("<!-- BADGES:START -->") == 1
    assert updated.count("<!-- FACTS:START -->") == 1


def test_update_index_rewrites_every_inline_marker() -> None:
    updated = update_index(INDEX_TEMPLATE, FACTS)
    assert updated.count("<!-- TESTS:START -->42<!-- TESTS:END -->") == 2
    assert "<li>1</li>" not in updated


def test_a_missing_block_is_named_rather_than_skipped() -> None:
    with pytest.raises(FactsError, match="expected one"):
        update_readme("# no blocks here\n", FACTS)


def test_a_missing_inline_marker_is_named() -> None:
    with pytest.raises(FactsError, match="docs/index.md: no"):
        update_index("<li>485 tests</li>\n", FACTS)


def test_a_duplicated_block_is_an_error() -> None:
    doubled = README_TEMPLATE + README_TEMPLATE
    with pytest.raises(FactsError, match="found 2"):
        replace_block(doubled, "FACTS", "x", where="README.md")


def test_stale_names_each_file_and_render_clears_them(tmp_path: Path) -> None:
    root = _project(tmp_path)
    assert set(stale(root, FACTS)) == {Path("README.md"), Path("docs/index.md")}

    assert render(root, FACTS) == [Path("README.md"), Path("docs/index.md")]
    assert stale(root, FACTS) == {}
    assert "**42 tests**" in (root / "README.md").read_text(encoding="utf-8")
    assert "<!-- TESTS:START -->42<!-- TESTS:END -->" in (root / "docs" / "index.md").read_text(
        encoding="utf-8"
    )


def test_render_keeps_the_files_line_endings(tmp_path: Path) -> None:
    root = _project(tmp_path)
    assert render(root, FACTS)
    assert b"\r\n" not in (root / "README.md").read_bytes()
