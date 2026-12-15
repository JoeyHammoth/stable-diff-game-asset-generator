"""The RD Flow 64 boundary (M10, issue #32).

The profile waits on a node graph and a GPU run, so it is not checked in yet. What can be
checked without either is the rule the boundary depends on: a project that names a checkpoint
whose register row forbids model use is refused unless it is a prototype pack.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from _project import REPO_ROOT, TOML, make_project

from sdga import licensing
from sdga.config import load_config

REGISTER = REPO_ROOT / "model-register.yaml"


def _without_lora(toml: str) -> str:
    """Drop the `[[style.loras]]` table: the register has no adapter row to alias it to."""
    kept: list[str] = []
    skipping = False
    for line in toml.splitlines():
        if line.startswith("[[style.loras]]"):
            skipping = True
            continue
        if skipping and line.startswith("["):
            skipping = False
        if not skipping:
            kept.append(line)
    return "\n".join(kept)


def _project(tmp_path: Path, *, mode: str) -> Path:
    toml = _without_lora(
        TOML.replace('checkpoint = "sd_v1-5.safetensors"', 'checkpoint = "rd-flow-64.safetensors"')
    )
    toml += (
        "\n[licensing]\n"
        'register = "model-register.yaml"\n'
        f'mode = "{mode}"\n'
        "revenue_usd = 0\n"
        "\n[licensing.aliases]\n"
        '"rd-flow-64.safetensors" = "rd-flow-64"\n'
    )
    root = make_project(tmp_path, toml=toml)
    shutil.copyfile(REGISTER, root / "model-register.yaml")
    return root


def test_the_register_records_the_rd_flow_64_boundary():
    _updated, components = licensing.load_register(REGISTER)
    row = {component.id: component for component in components}["rd-flow-64"]

    # The weights are non-commercial while the output may be sold: that split is the whole
    # reason the boundary exists.
    assert row.model_use == "prohibited"
    assert row.output_use == "allowed"
    assert row.training_use == "prohibited"
    assert row.revenue_cap_usd is None


def test_a_commercial_pack_is_refused_for_the_rd_flow_64_checkpoint(tmp_path: Path):
    config = load_config(_project(tmp_path, mode="commercial"))

    with pytest.raises(licensing.LicenseError, match="commercial pack refused"):
        licensing.evaluate(config)


def test_a_prototype_pack_is_allowed_and_marked_non_shippable(tmp_path: Path):
    config = load_config(_project(tmp_path, mode="prototype"))

    report = licensing.evaluate(config)

    assert report.shippable is False
    assert any("non-shippable" in warning for warning in report.warnings)
