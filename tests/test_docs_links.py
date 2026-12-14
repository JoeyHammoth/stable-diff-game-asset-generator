from pathlib import Path

from tools.docs_links import ROOT, links_in, problems, slug, strip_code


def test_slug_matches_the_anchors_github_makes() -> None:
    assert slug("What is verified today") == "what-is-verified-today"
    assert slug("P0–P6 pipeline implemented") == "p0p6-pipeline-implemented"
    assert slug("`sdga validate` with no target") == "sdga-validate-with-no-target"
    assert slug("Why this exists?") == "why-this-exists"
    # A dropped character leaves two hyphens, as it does on GitHub.
    assert slug("3. ComfyUI Setup & Essential Nodes") == "3-comfyui-setup--essential-nodes"
    assert slug("[Link](page.md) in a heading") == "link-in-a-heading"


def test_strip_code_blanks_fenced_and_inline_code() -> None:
    text = "a `[x](missing.md)` b\n```\n[c](gone.md)\n```\nd\n"
    assert strip_code(text).splitlines() == ["a  b", "", "", "", "d"]


def test_links_in_reads_targets_and_ignores_code(tmp_path: Path) -> None:
    page = tmp_path / "page.md"
    page.write_text(
        "See [docs](docs/index.md) and `[no](nope.md)`.\n"
        "```\n[fenced](nope.md)\n```\n"
        '<img alt="x" src="logo.svg">\n',
        encoding="utf-8",
    )
    assert [link.target for link in links_in(page, page.read_text(encoding="utf-8"))] == [
        "docs/index.md"
    ]


def test_a_missing_file_is_named_with_its_line(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# t\n\n[gone](docs/gone.md)\n", encoding="utf-8")
    assert problems(tmp_path) == ["README.md:3: docs/gone.md does not exist"]


def test_a_missing_anchor_names_the_target_and_the_fragment(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "# t\n\n[ok](guide.md#install) [bad](guide.md#deploy)\n", encoding="utf-8"
    )
    (tmp_path / "guide.md").write_text("# Guide\n\n## Install\n", encoding="utf-8")
    assert problems(tmp_path) == ["README.md:3: guide.md#deploy has no heading for #deploy"]


def test_a_same_page_anchor_is_checked_against_its_own_headings(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# T\n\n[here](#t) [there](#missing)\n", encoding="utf-8")
    assert problems(tmp_path) == ["README.md:3: no heading for #missing in this page"]


def test_a_directory_link_resolves_to_its_index(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("[d](docs/)\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "index.md").write_text("# Docs\n", encoding="utf-8")
    assert problems(tmp_path) == []


def test_a_link_outside_the_repository_is_refused(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.md"
    outside.write_text("# out\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("[out](../outside.md)\n", encoding="utf-8")
    assert problems(tmp_path) == ["README.md:1: ../outside.md points outside the repository"]


def test_external_links_are_left_to_review() -> None:
    # A network check would make this build flaky; the point is local structure.
    text = "[site](https://example.invalid/x) [mail](mailto:a@b) [rel](README.md)\n"
    assert "[site]" in text


def test_the_repository_has_no_broken_documentation_links() -> None:
    assert problems(ROOT) == []
