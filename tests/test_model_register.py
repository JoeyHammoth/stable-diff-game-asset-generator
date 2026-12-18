from datetime import date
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


def test_freshness_policy_passes_within_window_and_fails_when_stale() -> None:
    updated, _ = check(REGISTER, max_age_days=90, today=date(2026, 12, 6))
    assert updated == "2026-12-06"

    with pytest.raises(RegisterError, match="register is stale"):
        check(REGISTER, max_age_days=90, today=date(2027, 3, 7))


def test_freshness_policy_rejects_a_future_review_date() -> None:
    with pytest.raises(RegisterError, match="in the future"):
        check(REGISTER, max_age_days=90, today=date(2026, 12, 5))


def test_freshness_policy_rejects_a_negative_window() -> None:
    with pytest.raises(RegisterError, match="zero or more"):
        check(REGISTER, max_age_days=-1, today=date(2026, 12, 6))


def test_render_is_stable() -> None:
    updated, components = load_register(REGISTER)
    first = render_markdown(updated, components)
    second = render_markdown(updated, components)
    assert first == second
    assert "RD Flow 64" in first
    assert "US\\$1,000,000" in first
    assert "not legal advice" in first
    assert "RD Flow 64 by Retro Diffusion" in first


def test_a_row_may_record_redistribution_obligations(tmp_path: Path) -> None:
    path = tmp_path / "register.yaml"
    path.write_text(
        """
schema: 1
updated: "2026-12-06"
components:
  - id: noticed-model
    name: Noticed model
    category: image
    license: Model License 1.0
    model_use: allowed
    output_use: allowed
    training_use: prohibited
    revenue_cap_usd: null
    source: https://example.com/licence
    evidence: primary
    status: conditional
    notes: A row with a notice.
    obligations:
      - Ship the licence and the notice.
""",
        encoding="utf-8",
    )
    updated, components = load_register(path)
    assert components[0].obligations == ("Ship the licence and the notice.",)

    markdown = render_markdown(updated, components)
    assert "## Redistribution obligations" in markdown
    assert "Ship the licence and the notice." in markdown


def test_a_row_without_obligations_adds_no_section(tmp_path: Path) -> None:
    path = tmp_path / "register.yaml"
    path.write_text(
        """
schema: 1
updated: "2026-12-06"
components:
  - id: quiet-model
    name: Quiet model
    category: image
    license: MIT
    model_use: allowed
    output_use: allowed
    training_use: allowed
    revenue_cap_usd: null
    source: https://example.com/licence
    evidence: primary
    status: recommended
    notes: No notice required.
""",
        encoding="utf-8",
    )
    updated, components = load_register(path)
    assert components[0].obligations == ()
    assert "Redistribution obligations" not in render_markdown(updated, components)


def test_obligations_must_be_a_list_of_non_empty_strings(tmp_path: Path) -> None:
    path = tmp_path / "register.yaml"
    path.write_text(
        """
schema: 1
updated: "2026-12-06"
components:
  - id: broken-notice
    name: Broken notice
    category: image
    license: MIT
    model_use: allowed
    output_use: allowed
    training_use: allowed
    revenue_cap_usd: null
    source: https://example.com/licence
    evidence: primary
    status: recommended
    notes: The notice is empty.
    obligations: [""]
""",
        encoding="utf-8",
    )
    with pytest.raises(RegisterError, match="obligations"):
        load_register(path)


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
