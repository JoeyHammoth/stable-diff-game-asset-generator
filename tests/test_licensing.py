from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from _project import TOML, make_project

from sdga import doctor
from sdga.backends import FakeBackend
from sdga.backends.comfyui import load_recipes
from sdga.canonical import hash_file
from sdga.cli import main, make_backend
from sdga.config import load_config
from sdga.errors import EXIT_FAILURE, SdgaError
from sdga.licensing import evaluate
from sdga.pack import publish
from sdga.pipeline import execute_run, verify_pack

REPO_ROOT = Path(__file__).resolve().parents[1]

REGISTER = """\
schema: 1
updated: "2026-12-06"
components:
  - id: sd-1-5
    name: Stable Diffusion 1.5
    category: image
    license: CreativeML OpenRAIL-M
    model_use: allowed
    output_use: allowed
    training_use: restricted
    revenue_cap_usd: null
    source: https://huggingface.co/runwayml/stable-diffusion-v1-5
    evidence: primary
    status: legacy
    notes: Test base.
  - id: mit-lora
    name: MIT pixel LoRA
    category: tool
    license: Apache-2.0
    model_use: allowed
    output_use: allowed
    training_use: allowed
    revenue_cap_usd: null
    source: https://example.com/mit-lora
    evidence: primary
    status: recommended
    notes: Test adapter.
    obligations:
      - Ship this notice when the weights are redistributed.
  - id: flux-9b
    name: FLUX.2 klein 9B
    category: image
    license: FLUX Non-Commercial License
    model_use: prohibited
    output_use: prohibited
    training_use: prohibited
    revenue_cap_usd: null
    source: https://example.com/flux-9b
    evidence: primary
    status: benchmark
    notes: Test prohibited base.
  - id: krea-2
    name: Krea 2
    category: image
    license: Krea 2 Community License
    model_use: capped
    output_use: capped
    training_use: restricted
    revenue_cap_usd: 1000000
    source: https://example.com/krea-2
    evidence: primary
    status: conditional
    notes: Test cap.
"""


def _project(
    tmp_path: Path,
    *,
    base: str = "sd-1-5",
    adapter: str = "mit-lora",
    mode: str = "commercial",
    revenue: int = 0,
) -> Path:
    policy = f"""\
[licensing]
register = "register.yaml"
mode = "{mode}"
revenue_usd = {revenue}

[licensing.aliases]
"sd_v1-5.safetensors" = "{base}"
"testgame_style.safetensors" = "{adapter}"

"""
    root = make_project(tmp_path, toml=TOML.replace("[backend]", policy + "[backend]"))
    (root / "register.yaml").write_text(REGISTER, encoding="utf-8")
    return root


def _rd_flow_project(tmp_path: Path, *, mode: str = "commercial") -> Path:
    """A project whose only model is the shipped register's RD Flow 64 row.

    The starter TOML carries a LoRA, so its block is dropped rather than aliased to a
    component that is not in the real register.
    """
    lines = TOML.splitlines()
    start = lines.index("[[style.loras]]")
    end = start
    while end < len(lines) and lines[end].strip():
        end += 1
    del lines[start : end + 1]

    policy = (
        "[licensing]\n"
        'register = "register.yaml"\n'
        f'mode = "{mode}"\n'
        "revenue_usd = 0\n\n"
        "[licensing.aliases]\n"
        '"rd-flow-64.safetensors" = "rd-flow-64"\n\n'
    )
    toml = (
        "\n".join(lines)
        .replace('checkpoint = "sd_v1-5.safetensors"', 'checkpoint = "rd-flow-64.safetensors"')
        .replace("[backend]", policy + "[backend]")
    )
    root = make_project(tmp_path, toml=toml)
    shutil.copy2(REPO_ROOT / "model-register.yaml", root / "register.yaml")
    return root


def _check(report, name: str):
    return next(check for check in report.checks if check.name == name)


def test_doctor_reports_skipped_when_no_policy_is_configured(tmp_path: Path):
    config = load_config(make_project(tmp_path))
    check = _check(doctor.run(config, FakeBackend()), "licensing")
    assert check.status == "skipped"
    assert "not configured" in check.detail


def test_prototype_flag_without_a_policy_is_refused(tmp_path: Path):
    config = load_config(make_project(tmp_path))
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    with pytest.raises(SdgaError, match="requires a \\[licensing\\] policy"):
        publish(config, outcome.run_dir, allow_unreviewed=True, prototype=True)


def test_commercial_project_with_allowed_base_and_adapter_passes(tmp_path: Path):
    config = load_config(_project(tmp_path))
    report = evaluate(config)
    assert report.mode == "commercial"
    assert report.shippable is True
    assert [item.component.id for item in report.components] == ["sd-1-5", "mit-lora"]
    assert _check(doctor.run(config, FakeBackend()), "licensing").status == "pass"


def test_prohibited_base_fails_doctor_and_publish(tmp_path: Path):
    root = _project(tmp_path, base="flux-9b")
    config = load_config(root)

    check = _check(doctor.run(config, FakeBackend()), "licensing")
    assert check.status == "fail"
    assert "commercial pack refused" in check.detail

    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    with pytest.raises(SdgaError, match="commercial pack refused"):
        publish(config, outcome.run_dir, allow_unreviewed=True)


def test_prototype_mode_allows_restricted_weights_and_marks_pack_non_shippable(tmp_path: Path):
    root = _project(tmp_path, base="flux-9b", mode="prototype")
    config = load_config(root)

    check = _check(doctor.run(config, FakeBackend()), "licensing")
    assert check.status == "warn"
    assert "shippable=no" in check.detail

    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)
    manifest = json.loads((result.path / "pack.json").read_text(encoding="utf-8"))
    assert manifest["shippable"] is False
    assert manifest["licensing"]["mode"] == "prototype"
    assert "non-shippable" in (result.path / "LICENSES.md").read_text(encoding="utf-8")


def test_capped_model_above_revenue_fails_and_below_passes(tmp_path: Path):
    above = load_config(_project(tmp_path / "above", base="krea-2", revenue=1_500_000))
    assert _check(doctor.run(above, FakeBackend()), "licensing").status == "fail"

    below = load_config(_project(tmp_path / "below", base="krea-2", revenue=500_000))
    assert _check(doctor.run(below, FakeBackend()), "licensing").status == "pass"


def test_the_shipped_register_refuses_rd_flow_64_for_a_commercial_pack(tmp_path: Path):
    # The real register, not a fixture: RD Flow 64 is the anchor model the roadmap keeps as
    # non-commercial, and its row must stop a shipping pack before any publish does.
    config = load_config(_rd_flow_project(tmp_path))

    with pytest.raises(SdgaError, match="commercial pack refused"):
        evaluate(config)

    report = evaluate(config, mode="prototype")
    assert report.shippable is False
    assert report.mode == "prototype"
    assert [item.component.id for item in report.components] == ["rd-flow-64"]
    assert any("non-shippable" in warning for warning in report.warnings)


def test_unknown_filename_names_the_register_and_alias_remedy(tmp_path: Path):
    root = _project(tmp_path)
    toml = (root / "sdga.toml").read_text(encoding="utf-8")
    (root / "sdga.toml").write_text(
        toml.replace(
            "[licensing.aliases]\n", '[licensing.aliases]\n"unused" = "sd-1-5"\n', 1
        ).replace('"testgame_style.safetensors" = "mit-lora"\n', ""),
        encoding="utf-8",
    )
    config = load_config(root)
    check = _check(doctor.run(config, FakeBackend()), "licensing")

    assert check.status == "fail"
    assert "not in the licence register" in check.detail
    assert "register.yaml" in (check.remedy or "")
    assert "aliases" in (check.remedy or "")


def test_pack_records_licence_facts_in_pack_json_and_licenses_md(tmp_path: Path):
    config = load_config(_project(tmp_path))
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)

    manifest = json.loads((result.path / "pack.json").read_text(encoding="utf-8"))
    assert manifest["shippable"] is True
    assert manifest["licensing"]["register"] == "register.yaml"
    assert {item["id"] for item in manifest["licensing"]["components"]} == {
        "sd-1-5",
        "mit-lora",
    }

    licenses = (result.path / "LICENSES.md").read_text(encoding="utf-8")
    assert "## Licensing decision" in licenses
    assert "Stable Diffusion 1.5" in licenses
    assert "MIT pixel LoRA" in licenses
    assert "CreativeML OpenRAIL-M" in licenses
    assert "primary" in licenses
    assert "https://example.com/mit-lora" in licenses
    assert "Ship this notice when the weights are redistributed." in licenses
    assert manifest["licensing"]["components"][1]["obligations"] == [
        "Ship this notice when the weights are redistributed."
    ]


def _rehash_manifest(pack: Path) -> None:
    lines = [
        f"{hash_file(path).split(':', 1)[1]}  {path.relative_to(pack).as_posix()}"
        for path in sorted(pack.rglob("*"))
        if path.is_file() and path.name != "MANIFEST.sha256"
    ]
    (pack / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_licenses_command_prints_the_decision_and_obligations(tmp_path: Path, capsys):
    root = _project(tmp_path)

    assert main(["licenses", "--project", str(root)]) == 0
    out = capsys.readouterr().out
    assert "CreativeML OpenRAIL-M" in out
    assert "Ship this notice when the weights are redistributed." in out
    assert "shippable: yes" in out

    assert main(["licenses", "--project", str(root), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "commercial"
    assert [item["role"] for item in payload["components"]] == ["checkpoint", "lora:1"]
    assert payload["components"][1]["obligations"] == [
        "Ship this notice when the weights are redistributed."
    ]

    assert main(["licenses", "--project", str(root), "--prototype"]) == 0
    assert "shippable: no" in capsys.readouterr().out


def test_licenses_reads_a_published_pack_without_the_project_register(tmp_path: Path, capsys):
    # --pack is a read-out of what the pack recorded: a recipient has the pack, not the
    # author's register, and must still be able to see why it is non-shippable.
    root = _project(tmp_path, base="flux-9b", mode="prototype")
    config = load_config(root)
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)
    (root / "register.yaml").unlink()

    relative = result.path.relative_to(root).as_posix()
    assert main(["licenses", "--project", str(root), "--pack", relative]) == 0
    out = capsys.readouterr().out
    assert "FLUX Non-Commercial License" in out
    assert "shippable: no" in out

    assert main(["licenses", "--project", str(root), "--pack", relative, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "prototype"
    assert [item["id"] for item in payload["components"]] == ["flux-9b", "mit-lora"]


def test_licenses_refuses_to_combine_pack_with_prototype(tmp_path: Path, capsys):
    root = _project(tmp_path)
    config = load_config(root)
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)

    code = main(["licenses", "--project", str(root), "--pack", str(result.path), "--prototype"])

    assert code == 2
    assert "cannot be combined with --pack" in capsys.readouterr().err


def test_licenses_says_so_when_a_pack_records_no_licensing_block(tmp_path: Path, capsys):
    config = load_config(make_project(tmp_path))
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)

    code = main(["licenses", "--project", str(tmp_path), "--pack", str(result.path)])

    assert code == EXIT_FAILURE
    assert "records no licensing block" in capsys.readouterr().err


def test_validate_compares_licenses_md_with_pack_json(tmp_path: Path):
    # A manifest rewrite hides a byte edit, but it cannot make the prose agree with a
    # changed licensing block: the licensing section is re-rendered from pack.json.
    root = _project(tmp_path, base="flux-9b", mode="prototype")
    config = load_config(root)
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)
    recipes = load_recipes(config)

    ok, rows = verify_pack(config, result.path, recipes)
    assert ok, rows

    manifest = json.loads((result.path / "pack.json").read_text(encoding="utf-8"))
    manifest["shippable"] = True
    manifest["licensing"]["shippable"] = True
    (result.path / "pack.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _rehash_manifest(result.path)

    ok, rows = verify_pack(config, result.path, recipes)
    assert not ok
    assert any(row["gate"] == "licenses" for row in rows), rows


def test_validate_reports_a_malformed_licensing_block_instead_of_crashing(tmp_path: Path):
    config = load_config(_project(tmp_path))
    outcome = execute_run(config, make_backend(config), assets=["terrain/moss_stone"])
    result = publish(config, outcome.run_dir, allow_unreviewed=True)
    manifest = json.loads((result.path / "pack.json").read_text(encoding="utf-8"))
    manifest["licensing"] = "not a mapping"
    (result.path / "pack.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    _rehash_manifest(result.path)

    ok, rows = verify_pack(config, result.path, load_recipes(config))

    assert not ok
    assert any(
        row["gate"] == "licenses" and "invalid" in (row.get("detail") or "") for row in rows
    ), rows


def test_an_external_loader_resolves_the_model_component(tmp_path: Path):
    root = _project(tmp_path)
    toml = (root / "sdga.toml").read_text(encoding="utf-8")
    toml = (
        toml.replace('checkpoint = "sd_v1-5.safetensors"\n', "")
        .replace('"sd_v1-5.safetensors" = "sd-1-5"\n', '"custom_base.safetensors" = "sd-1-5"\n')
        .replace(
            "[backend]",
            "[style.external_model]\n"
            'node = "RDFlow64Loader"\n'
            'file = "custom_base.safetensors"\n\n'
            "[backend]",
        )
    )
    (root / "sdga.toml").write_text(toml, encoding="utf-8")

    report = evaluate(load_config(root))
    assert [item.role for item in report.components] == ["model", "lora:1"]
    assert [item.component.id for item in report.components] == ["sd-1-5", "mit-lora"]
