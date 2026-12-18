from pathlib import Path

from tools.wiki_sync import ROOT, check, rewrite_links, stage, write


def test_generated_wiki_pages_are_current() -> None:
    assert check(ROOT) == []


def test_rewrite_links_maps_docs_pages_to_the_site() -> None:
    text = (
        "[grid](12-grid-recovery.md#how-it-works) "
        "[site](https://example.invalid/x) "
        "[anchor](#local) "
        "[same](12-grid-recovery.md)"
    )
    rewritten = rewrite_links(text, "docs/10-modernization-roadmap.md", ROOT)
    base = "https://joeyhammoth.github.io/stable-diff-game-asset-generator"
    assert f"[grid]({base}/12-grid-recovery/#how-it-works)" in rewritten
    assert f"[same]({base}/12-grid-recovery/)" in rewritten
    assert "[site](https://example.invalid/x)" in rewritten
    assert "[anchor](#local)" in rewritten


def test_check_reports_a_stale_generated_page(tmp_path: Path) -> None:
    (tmp_path / "docs" / "wiki").mkdir(parents=True)
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\nfirst\n", encoding="utf-8")
    (tmp_path / "docs" / "10-modernization-roadmap.md").write_text(
        "# Roadmap\n\nSee [grid](12-grid-recovery.md).\n", encoding="utf-8"
    )
    write(tmp_path)
    assert check(tmp_path) == []

    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\nsecond\n", encoding="utf-8")
    assert check(tmp_path) == ["docs/wiki/Changelog.md is stale; run python tools/wiki_sync.py"]


def test_stage_copies_wiki_pages_and_refreshes_generated_ones(tmp_path: Path) -> None:
    wiki = tmp_path / "docs" / "wiki"
    wiki.mkdir(parents=True)
    (wiki / "Home.md").write_text("# Home\n", encoding="utf-8")
    (wiki / "README.md").write_text("# source notes\n", encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\nfresh\n", encoding="utf-8")
    (tmp_path / "docs" / "10-modernization-roadmap.md").write_text(
        "# Roadmap\n\nSee [grid](12-grid-recovery.md).\n", encoding="utf-8"
    )
    out = tmp_path / "staged"
    staged = stage(tmp_path, out)

    names = {path.name for path in staged}
    assert names == {"Home.md", "Changelog.md", "Roadmap.md"}
    assert not (out / "README.md").exists()
    assert "fresh" in (out / "Changelog.md").read_text(encoding="utf-8")
    roadmap = (out / "Roadmap.md").read_text(encoding="utf-8")
    expected = "https://joeyhammoth.github.io/stable-diff-game-asset-generator/12-grid-recovery/"
    assert expected in roadmap
