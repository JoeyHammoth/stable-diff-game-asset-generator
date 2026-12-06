from pathlib import Path

import pytest

from tools.model_register import (
    RegisterError,
    check,
    load_register,
    render_markdown,
)

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "model-register.yaml"
DOCS = ROOT / "docs" / "09-model-register.md"


def test_project_register_and_generated_docs_are_in_sync() -> None:
    updated, components = check(REGISTER, DOCS)
    assert updated == "2026-12-06"
    assert len(components) >= 20
    assert components == tuple(
        sorted(
            components,
            key=lambda item: (
                item.category,
                {
                    "recommended": 0,
                    "conditional": 1,
                    "legacy": 2,
                    "benchmark": 3,
                    "avoid": 4,
                }[item.status],
                item.name.lower(),
            ),
        )
    )


def test_render_is_stable() -> None:
    updated, components = load_register(REGISTER)
    first = render_markdown(updated, components)
    second = render_markdown(updated, components)
    assert first == second
    assert "RD Flow 64" in first
    assert "US$1,000,000" in first
    assert "not legal advice" in first


def test_capped_licence_requires_a_positive_cap(tmp_path: Path) -> None:
    path = tmp_path / "register.yaml"
    path.write_text(
        """
schema: 1
updated: "2026-12-06"
components:
  - id: capped-model
    name: Capped model
    category: image
    license: Community
    model_use: capped
    output_use: capped
    training_use: restricted
    revenue_cap_usd: null
    source: https://example.com/licence
    evidence: primary
    status: conditional
    notes: Missing cap must fail.
""",
        encoding="utf-8",
    )
    with pytest.raises(RegisterError, match="revenue_cap_usd"):
        load_register(path)


def test_duplicate_ids_fail(tmp_path: Path) -> None:
    path = tmp_path / "register.yaml"
    path.write_text(
        """
schema: 1
updated: "2026-12-06"
components:
  - &row
    id: repeated
    name: Model
    category: image
    license: MIT
    model_use: allowed
    output_use: allowed
    training_use: allowed
    revenue_cap_usd: null
    source: https://example.com
    evidence: primary
    status: recommended
    notes: One.
  - <<: *row
    notes: Two.
""",
        encoding="utf-8",
    )
    with pytest.raises(RegisterError, match="duplicate id"):
        load_register(path)
