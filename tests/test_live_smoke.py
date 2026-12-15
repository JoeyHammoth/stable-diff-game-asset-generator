from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from sdga.backends.comfyui import load_recipes
from sdga.cli import make_backend
from sdga.config import load_config
from sdga.pack import publish
from sdga.pipeline import execute_run
from sdga.planning import build_plan, render_size
from sdga.specs import load_specs
from tools import live_smoke

REPO_ROOT = Path(__file__).resolve().parents[1]
PROFILES = REPO_ROOT / "profiles"
EXAMPLES = REPO_ROOT / "examples"


def test_prepare_project_uses_the_real_example_assets(tmp_path: Path):
    project = live_smoke.prepare_project(
        tmp_path / "work",
        url="http://gpu.example:8188",
        checkpoint="sd_v1-5.safetensors",
        lora="my_style.safetensors",
    )

    config = (project / "sdga.toml").read_text(encoding="utf-8")
    assert 'kind = "comfyui"' in config
    assert 'url = "http://gpu.example:8188"' in config
    assert 'checkpoint = "sd_v1-5.safetensors"' in config
    assert 'name = "my_style.safetensors"' in config
    assert (project / "assets" / "world.yaml").is_file()
    assert not (project / "assets" / "char_ui.yaml").exists()
    assert (project / "palettes" / "example16.png").is_file()
    assert (project / "concepts" / "cleaned" / "dungeon_floor.png").is_file()
    assert {path.name for path in (project / "recipes").iterdir()} == {
        "terrain_tile.yaml",
        "terrain_tile.graph.json",
        "normal_map.yaml",
        "normal_map.graph.json",
    }


def test_prepare_project_flux_profile_uses_grid_recovery(tmp_path: Path):
    project = live_smoke.prepare_project(
        tmp_path / "work",
        url="http://gpu.example:8188",
        checkpoint="flux2-klein-4b.safetensors",
        lora="my_pixel_lora.safetensors",
        profile="flux2-klein-4b",
    )

    config = (project / "sdga.toml").read_text(encoding="utf-8")
    assert 'checkpoint = "flux2-klein-4b.safetensors"' in config
    assert 'name = "my_pixel_lora.safetensors"' in config
    assert (project / "model-register.yaml").is_file()
    recipe = (project / "recipes" / "terrain_tile.yaml").read_text(encoding="utf-8")
    assert "grid_recover" in recipe
    assert "downscale_box" not in recipe


def test_prepare_project_base_flux_profile_uses_its_own_checkpoint(tmp_path: Path):
    project = live_smoke.prepare_project(
        tmp_path / "work",
        url="http://gpu.example:8188",
        checkpoint="flux2-klein-base-4b.safetensors",
        lora="my_base_pixel_lora.safetensors",
        profile="flux2-klein-base-4b",
    )

    config = (project / "sdga.toml").read_text(encoding="utf-8")
    assert 'checkpoint = "flux2-klein-base-4b.safetensors"' in config
    assert 'name = "my_base_pixel_lora.safetensors"' in config
    assert 'checkpoint = "flux2-klein-4b.safetensors"' not in config
    assert (project / "model-register.yaml").is_file()
    recipe = (project / "recipes" / "terrain_tile.yaml").read_text(encoding="utf-8")
    assert "grid_recover" in recipe


def test_prepare_project_sprites_profile_uses_512_and_one_sheet(tmp_path: Path):
    project = live_smoke.prepare_project(
        tmp_path / "work",
        url="http://gpu.example:8188",
        checkpoint="flux2-klein-base-4b.safetensors",
        lora="my_spritesheet_lora.safetensors",
        profile="flux2-klein-base-4b-sprites",
    )

    config = (project / "sdga.toml").read_text(encoding="utf-8")
    assert "generation_size = [512, 512]" in config
    assert 'name = "my_spritesheet_lora.safetensors"' in config
    assert {path.name for path in (project / "recipes").iterdir()} == {
        "sprite_sheet.yaml",
        "sprite_sheet.graph.json",
    }
    assets = (project / "assets" / "world.yaml").read_text(encoding="utf-8")
    assert "frames: 16" in assets
    assert "moss_stone" not in assets


def test_the_sprites_profile_plans_one_four_by_four_sheet(tmp_path: Path):
    # The GPU-free half of the review: the shipped profile must parse, bind its graph, and ask
    # the sampler for the adapter's training size. Only a live run can judge the pixels.
    project = tmp_path / "project"
    shutil.copytree(PROFILES / "flux2-klein-base-4b-sprites", project)
    (project / "palettes").mkdir()
    shutil.copy2(EXAMPLES / "palettes" / "example16.png", project / "palettes" / "example16.png")

    config = load_config(project)
    specs = load_specs(config)
    assert [spec.id for spec in specs] == ["char/hero_sheet"]
    sheet = specs[0]
    assert sheet.frames == 16
    assert sheet.layout == (4, 4)
    assert render_size(config.style, sheet) == (512, 512)

    recipes = load_recipes(config)
    assert recipes.for_kind(sheet.kind) is not None
    plan = build_plan(config, specs, recipes=recipes)
    assert [request.asset_id for request in plan.requests] == ["char/hero_sheet"]


def _fake_sheet_project(tmp_path: Path) -> Path:
    """The shipped sprites profile, wired to the fake backend and given a palette."""
    project = tmp_path / "sheet"
    shutil.copytree(PROFILES / "flux2-klein-base-4b-sprites", project)
    (project / "palettes").mkdir()
    shutil.copy2(EXAMPLES / "palettes" / "example16.png", project / "palettes" / "example16.png")
    config_path = project / "sdga.toml"
    config_path.write_text(
        config_path.read_text(encoding="utf-8").replace('kind = "comfyui"', 'kind = "fake"'),
        encoding="utf-8",
    )
    return project


def test_the_sprites_profile_runs_the_whole_sheet_path_on_the_fake_backend(tmp_path: Path):
    # GPU-free proof of the shipped recipe: it binds, `frame_grid` cuts the 512 render into 4x4
    # cells, every gate judges the result, and the pack carries the clips. Only a live run can
    # judge the pixels, which is why issue #24 stays open.
    config = load_config(_fake_sheet_project(tmp_path))
    outcome = execute_run(config, make_backend(config))

    assert outcome.status == "complete"
    assert (outcome.accepted, outcome.rejected, outcome.failed) == (1, 0, 0)
    record = json.loads((outcome.run_dir / "run.json").read_text(encoding="utf-8"))
    job = record["jobs"][0]
    assert job["postprocess"] == [
        "frame_grid",
        "alpha_hard",
        "alpha_trim",
        "center_anchor",
        "palette_snap",
        "pad_to_grid",
    ]
    statuses = {gate["gate"]: gate["status"] for gate in job["gates"]}
    assert statuses["frame_count"] == "pass"
    assert statuses["frames_aligned"] == "pass"
    assert statuses["palette_conformance"] == "pass"
    assert statuses["binary_alpha"] == "pass"

    with Image.open(config.root / job["post"][0]["path"]) as opened:
        assert opened.size == (128, 128)

    result = publish(config, outcome.run_dir, allow_unreviewed=True)
    manifest = json.loads((result.path / "pack.json").read_text(encoding="utf-8"))
    sprite = manifest["assets"][0]["engine"]["sprite"]
    assert (sprite["cols"], sprite["rows"], sprite["frames"]) == (4, 4, 16)


def test_prepare_project_fake_mode_stays_off_the_network(tmp_path: Path):
    project = live_smoke.prepare_project(
        tmp_path / "work",
        url="http://127.0.0.1:8188",
        checkpoint="flux2-klein-base-4b.safetensors",
        lora="pixel_spritesheet.safetensors",
        profile="flux2-klein-base-4b-sprites",
        fake=True,
    )

    config = (project / "sdga.toml").read_text(encoding="utf-8")
    assert 'kind = "fake"' in config
    assert 'kind = "comfyui"' not in config


@pytest.mark.slow
# Five real CLI invocations: the point of the test, but not something the fast loop should pay.
def test_fake_mode_runs_the_whole_smoke_pipeline_without_a_gpu(tmp_path: Path):
    # The GPU-free half of the live smoke: the shipped profile's recipes bind, run, publish,
    # validate, and adapt here. Only judging the pixels needs the GPU (#24).
    code = live_smoke.main(
        [
            "--fake",
            "--workdir",
            str(tmp_path / "work"),
            "--profile",
            "flux2-klein-base-4b-sprites",
        ]
    )

    assert code == 0
    report = json.loads((tmp_path / "work" / "profile-report.json").read_text(encoding="utf-8"))
    assert report["fake"] is True
    assert report["schema"] == live_smoke.REPORT_SCHEMA
    live_smoke.check_report(report)
    # The report names the weights behind its gates, read from the prepared project.
    checkpoint, lora = live_smoke.PROFILE_MODELS["flux2-klein-base-4b-sprites"]
    assert report["models"] == {"checkpoint": checkpoint, "loras": [lora]}
    assert report["gates"]["char/hero_sheet"]["frame_count"]["status"] == "pass"
    # The run must agree with the checked-in fake baseline; CI relies on this comparison.
    live_smoke.compare_baseline("flux2-klein-base-4b-sprites", report["gates"])
    assert [step["step"] for step in report["steps"]] == [
        "doctor",
        "run",
        "publish",
        "validate",
        "adapt",
    ]
    assert all(step["seconds"] >= 0 for step in report["steps"]), report["steps"]


@pytest.mark.slow
# The other end of the contract: five real CLI invocations, then a failure that must still be
# readable from the uploaded report.
def test_a_drifted_rehearsal_fails_and_writes_the_drift_rows(tmp_path: Path, monkeypatch):
    baseline_dir = tmp_path / "profile"
    baseline_dir.mkdir()
    document = json.loads((EXAMPLES / live_smoke.BASELINE_NAME).read_text(encoding="utf-8"))
    document["assets"]["terrain/moss_stone"]["seamless_tile"]["value"] = 12.5
    (baseline_dir / live_smoke.BASELINE_NAME).write_text(json.dumps(document), encoding="utf-8")
    # Only the baseline file is redirected; the project still comes from examples/.
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: baseline_dir)

    code = live_smoke.main(["--fake", "--workdir", str(tmp_path / "work"), "--profile", "baseline"])

    assert code == 1
    report = json.loads((tmp_path / "work" / "profile-report.json").read_text(encoding="utf-8"))
    live_smoke.check_report(report)
    assert report["ok"] is False
    assert report["gates"]["terrain/moss_stone"]["seamless_tile"] == {
        "status": "pass",
        "value": 0.0,
    }
    assert report["drift"] == [
        {
            "asset": "terrain/moss_stone",
            "gate": "seamless_tile",
            "expected": {"status": "pass", "value": 12.5},
            "got": {"status": "pass", "value": 0.0},
        }
    ]
    assert "terrain/moss_stone/seamless_tile: expected pass 12.5, got pass 0.0" in report["error"]
    # It stopped at the comparison: the rest of the smoke never ran.
    assert [step["step"] for step in report["steps"]] == ["doctor", "run"]


def _report(**overrides: object) -> dict[str, object]:
    report: dict[str, object] = {
        "schema": live_smoke.REPORT_SCHEMA,
        "ok": True,
        "fake": True,
        "profile": "baseline",
        "project": "project",
        "models": {"checkpoint": "sd_v1-5.safetensors", "loras": ["example_style.safetensors"]},
        "steps": [{"step": step, "ok": True, "seconds": 0.1} for step in live_smoke.SMOKE_STEPS],
    }
    report.update(overrides)
    return report


def test_the_report_contract_names_what_a_consumer_needs():
    live_smoke.check_report(_report())

    with pytest.raises(live_smoke.SmokeError, match="missing profile"):
        broken = _report()
        del broken["profile"]
        live_smoke.check_report(broken)


def test_a_successful_report_must_list_its_steps():
    report = _report()
    del report["steps"]

    with pytest.raises(live_smoke.SmokeError, match="steps"):
        live_smoke.check_report(report)


def test_a_successful_report_must_list_every_smoke_step():
    report = _report()
    report["steps"] = [{"step": "doctor", "ok": True}]

    with pytest.raises(live_smoke.SmokeError, match="missing run, publish, validate, adapt"):
        live_smoke.check_report(report)


def test_a_successful_report_cannot_invent_or_repeat_a_step():
    # A name the pipeline does not run is unplaceable for a reader, and a step listed twice
    # would be counted twice in the total the summary adds up.
    invented = _report()
    invented["steps"] = [*invented["steps"], {"step": "benchmark", "ok": True, "seconds": 0.1}]
    with pytest.raises(live_smoke.SmokeError, match="does not run: benchmark"):
        live_smoke.check_report(invented)

    repeated = _report()
    repeated["steps"] = [*repeated["steps"], {"step": "run", "ok": True, "seconds": 0.1}]
    with pytest.raises(live_smoke.SmokeError, match="each step once; repeated run"):
        live_smoke.check_report(repeated)


def test_a_successful_report_must_time_every_step():
    untimed = _report(steps=[{"step": step, "ok": True} for step in live_smoke.SMOKE_STEPS])
    with pytest.raises(live_smoke.SmokeError, match="must record its seconds as a number"):
        live_smoke.check_report(untimed)

    report = _report()
    report["steps"][2]["seconds"] = -1.0
    with pytest.raises(live_smoke.SmokeError, match="non-negative"):
        live_smoke.check_report(report)


def _environment() -> dict[str, object]:
    from tests._comfy_stub import SYSTEM_STATS
    from tools import runner_check

    return runner_check.environment(SYSTEM_STATS, probe_seconds=0.2)


def test_a_live_report_must_record_the_machine_it_ran_on():
    # Without it, two runs cannot be compared and neither can be repeated (#29).
    with pytest.raises(live_smoke.SmokeError, match="must record the environment"):
        live_smoke.check_report(_report(fake=False))


def test_a_live_report_accepts_a_labelled_environment():
    live_smoke.check_report(_report(fake=False, environment=_environment()))


def test_a_fake_report_must_not_claim_a_server_environment():
    with pytest.raises(live_smoke.SmokeError, match="must not carry a server environment"):
        live_smoke.check_report(_report(environment=_environment()))


def test_a_live_report_refuses_an_environment_that_hides_its_source():
    unlabelled = {**_environment(), "device": {"value": "cuda:0"}}
    with pytest.raises(live_smoke.SmokeError, match="report environment is not usable"):
        live_smoke.check_report(_report(fake=False, environment=unlabelled))


def _baseline_block(**overrides: object) -> dict[str, object]:
    block: dict[str, object] = {
        "path": "examples/rehearsal-baseline.json",
        "present": True,
        "rows": [
            {
                "asset": "a",
                "gate": "g",
                "expected": {"status": "pass", "value": 1},
                "got": {"status": "pass", "value": 1},
                "match": True,
            }
        ],
        "matched": 1,
        "changed": 0,
    }
    block.update(overrides)
    return block


def test_a_live_report_carries_the_baseline_comparison():
    # A live run cannot fail on drift, so the block is how a reviewer sees what moved (#29).
    live_smoke.check_report(
        _report(fake=False, environment=_environment(), baseline=_baseline_block())
    )


def test_a_fake_report_does_not_carry_a_comparison_block():
    # The fake backend is deterministic, so it fails on a difference instead of reporting one.
    with pytest.raises(live_smoke.SmokeError, match="fails on drift"):
        live_smoke.check_report(_report(baseline=_baseline_block()))


def test_a_comparison_block_must_count_the_rows_it_lists():
    block = _baseline_block(matched=2, changed=0)

    with pytest.raises(live_smoke.SmokeError, match="lists 1 gate"):
        live_smoke.check_report(_report(fake=False, environment=_environment(), baseline=block))


def test_a_comparison_block_must_flag_every_row():
    block = _baseline_block(rows=[{"asset": "a", "gate": "g", "expected": None, "got": None}])

    with pytest.raises(live_smoke.SmokeError, match="must say whether it matched"):
        live_smoke.check_report(_report(fake=False, environment=_environment(), baseline=block))


def test_the_comparison_names_every_gate_and_which_moved(tmp_path: Path, monkeypatch):
    (tmp_path / live_smoke.BASELINE_NAME).write_text(
        json.dumps(
            {
                "schema": 1,
                "backend": "fake",
                "profile": "test",
                "assets": {
                    "a": {
                        "g": {"status": "pass", "value": 1},
                        "h": {"status": "pass", "value": 2},
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: tmp_path)

    comparison = live_smoke.baseline_comparison(
        "test",
        {
            "a": {
                "g": {"status": "pass", "value": 1},
                "h": {"status": "pass", "value": 3},
            }
        },
    )

    assert [(row["gate"], row["match"]) for row in comparison["rows"]] == [
        ("g", True),
        ("h", False),
    ]
    assert (comparison["matched"], comparison["changed"]) == (1, 1)
    assert comparison["path"] == (tmp_path / live_smoke.BASELINE_NAME).as_posix()


def test_a_comparison_without_a_baseline_file_lists_no_rows(tmp_path: Path, monkeypatch):
    # A profile with no committed baseline has nothing to compare, and inventing rows would
    # report every gate as changed.
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: tmp_path)

    comparison = live_smoke.baseline_comparison(
        "test", {"a": {"g": {"status": "pass", "value": 1}}}
    )

    assert comparison["present"] is False
    assert comparison["rows"] == []
    assert (comparison["matched"], comparison["changed"]) == (0, 0)


def test_a_failed_report_must_carry_its_error():
    with pytest.raises(live_smoke.SmokeError, match="error"):
        live_smoke.check_report(_report(ok=False, steps=None))


def test_gate_drift_names_the_asset_the_gate_and_both_values(tmp_path: Path, monkeypatch):
    (tmp_path / live_smoke.BASELINE_NAME).write_text(
        json.dumps(
            {
                "schema": 1,
                "backend": "fake",
                "profile": "test",
                "assets": {"a": {"g": {"status": "pass", "value": 1}}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: tmp_path)

    with pytest.raises(live_smoke.SmokeError) as caught:
        live_smoke.compare_baseline("test", {"a": {"g": {"status": "fail", "value": 2}}})

    message = str(caught.value)
    assert "a/g: expected pass 1, got fail 2" in message
    assert "--fake --write-baseline" in message


def test_drift_rows_carry_the_expected_and_observed_gate(tmp_path: Path, monkeypatch):
    (tmp_path / live_smoke.BASELINE_NAME).write_text(
        json.dumps(
            {
                "schema": 1,
                "backend": "fake",
                "profile": "test",
                "assets": {"a": {"g": {"status": "pass", "value": 1}}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: tmp_path)

    assert live_smoke.baseline_drift("test", {"a": {"g": {"status": "pass", "value": 1}}}) == []
    assert live_smoke.baseline_drift("test", {"a": {"g": {"status": "fail", "value": 2}}}) == [
        {
            "asset": "a",
            "gate": "g",
            "expected": {"status": "pass", "value": 1},
            "got": {"status": "fail", "value": 2},
        }
    ]


def test_a_failed_rehearsal_report_keeps_the_drift_rows(tmp_path: Path, monkeypatch):
    drift = [
        {
            "asset": "a",
            "gate": "g",
            "expected": {"status": "pass", "value": 1},
            "got": {"status": "fail", "value": 2},
        }
    ]
    partial = _report(
        ok=False,
        steps=[{"step": "doctor", "ok": True, "seconds": 0.1}],
        gates={"a": {"g": {"status": "fail", "value": 2}}},
        drift=drift,
    )

    def fake_run(  # type: ignore[no-untyped-def]
        project, *, workdir, profile, fake, check_baseline, environment
    ):
        # A rehearsal has no server to name, which is what `environment` being None means.
        assert environment is None
        raise live_smoke.SmokeError("gate drift against baseline", report=partial)

    monkeypatch.setattr(live_smoke, "run_smoke", fake_run)
    code = live_smoke.main(["--fake", "--workdir", str(tmp_path / "work")])

    assert code == 1
    report = json.loads((tmp_path / "work" / "profile-report.json").read_text(encoding="utf-8"))
    live_smoke.check_report(report)
    assert report["drift"] == drift
    assert report["gates"]["a"]["g"]["value"] == 2
    assert "gate drift" in report["error"]


def test_a_baseline_recorded_for_a_missing_gate_says_absent(tmp_path: Path, monkeypatch):
    (tmp_path / live_smoke.BASELINE_NAME).write_text(
        json.dumps(
            {
                "schema": 1,
                "backend": "fake",
                "profile": "test",
                "assets": {"a": {"g": {"status": "pass", "value": 1}}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: tmp_path)

    with pytest.raises(live_smoke.SmokeError, match="a/g: expected pass 1, got absent"):
        live_smoke.compare_baseline("test", {"a": {}})


def test_every_profile_commits_a_baseline_for_the_assets_its_smoke_runs():
    # The rehearsal compares against these files, so a new profile without one would silently
    # skip the drift check instead of failing.
    for profile in live_smoke.PROFILE_NAMES:
        path = live_smoke.profile_dir(profile) / live_smoke.BASELINE_NAME
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document["profile"] == profile, path
        assert document["backend"] == "fake", path
        assert sorted(document["assets"]) == sorted(live_smoke.PROFILE_ASSETS[profile]), path
        statuses = {
            gate["status"] for gates in document["assets"].values() for gate in gates.values()
        }
        # A gate may be `skipped` on the fake backend; recording a `fail` would mean the baseline
        # blesses a rejection.
        assert "fail" not in statuses, path
        assert all(document["assets"].values()), path


def test_write_baseline_is_refused_without_the_fake_flag():
    with pytest.raises(SystemExit) as caught:
        live_smoke.main(["--write-baseline", "--workdir", "unused"])

    assert caught.value.code == 2


def test_prepare_project_refuses_to_overwrite_by_default(tmp_path: Path):
    workdir = tmp_path / "work"
    live_smoke.prepare_project(
        workdir,
        url="http://gpu.example:8188",
        checkpoint="sd_v1-5.safetensors",
        lora="my_style.safetensors",
    )

    try:
        live_smoke.prepare_project(
            workdir,
            url="http://gpu.example:8188",
            checkpoint="sd_v1-5.safetensors",
            lora="my_style.safetensors",
        )
    except live_smoke.SmokeError as exc:
        assert "already exists" in str(exc)
    else:
        raise AssertionError("prepare_project overwrote an existing project")


def test_all_rehearses_every_profile_into_its_own_workdir(tmp_path: Path, capsys):
    code = live_smoke.main(["--fake", "--all", "--dry-run", "--workdir", str(tmp_path)])

    assert code == 0
    out = capsys.readouterr().out
    for profile in live_smoke.PROFILE_NAMES:
        workdir = tmp_path / f"sdga-rehearsal-{profile}"
        assert f"== {profile} -> {workdir}" in out
        assert (workdir / "project" / "sdga.toml").is_file()


def test_all_runs_every_profile_and_reports_each_failure(tmp_path: Path, capsys):
    calls: list[list[str]] = []

    def runner(argv: list[str]) -> int:
        calls.append(argv)
        return 1 if "flux2-klein-4b" in argv else 0

    code = live_smoke.rehearse_all(tmp_path, runner=runner)

    assert code == 1
    assert [argv[argv.index("--profile") + 1] for argv in calls] == list(live_smoke.PROFILE_NAMES)
    assert all("--fake" in argv and "--workdir" in argv for argv in calls)
    assert "rehearsal failed for: flux2-klein-4b" in capsys.readouterr().err


def test_all_refuses_a_profile_directory_missing_from_profile_names(
    tmp_path: Path, monkeypatch, capsys
):
    # `--all` iterates PROFILE_NAMES, so a directory the tuple does not list would be rehearsed by
    # nobody. Naming it up front beats finding out from the summary after every other profile ran.
    root = tmp_path / "profiles"
    for name in (*live_smoke.PROFILE_NAMES, "mystery"):
        if name == "baseline":
            continue
        (root / name).mkdir(parents=True)
        (root / name / "sdga.toml").write_text("", encoding="utf-8")
    monkeypatch.setattr(live_smoke, "PROFILES", root)

    code = live_smoke.main(["--fake", "--all", "--dry-run", "--workdir", str(tmp_path / "work")])

    assert code == 2
    err = capsys.readouterr().err
    assert "mystery: profile directory has no PROFILE_NAMES entry" in err
    # It stopped before rehearsing anything, including the profiles it does know.
    assert not (tmp_path / "work" / "sdga-rehearsal-baseline").exists()


@pytest.mark.slow
# The `--all` entry point end to end for one profile: prepare, five CLI steps, report on disk.
def test_all_rehearsal_runs_a_profile_through_every_step(tmp_path: Path):
    workdir = tmp_path / "rehearsal"

    assert live_smoke.rehearse_all(workdir, profiles=("baseline",)) == 0

    rehearsal = workdir / "sdga-rehearsal-baseline"
    report = json.loads((rehearsal / "profile-report.json").read_text(encoding="utf-8"))
    live_smoke.check_report(report)
    assert report["ok"] is True
    assert report["profile"] == "baseline"
    assert [step["step"] for step in report["steps"]] == [
        "doctor",
        "run",
        "publish",
        "validate",
        "adapt",
    ]
    assert (rehearsal / "godot").is_dir()


def test_the_shipped_tree_agrees_with_the_registry():
    # Both directions of the check are empty on a healthy checkout, so a real disagreement stands
    # out instead of hiding among known ones.
    assert live_smoke.registry_problems() == []


def test_all_refuses_a_registered_profile_with_no_project_directory(
    tmp_path: Path, monkeypatch, capsys
):
    # A directory without an sdga.toml is not a project, so prepare_project would fail deep in the
    # copy with a FileNotFoundError. The guard names the profile before anything starts.
    root = tmp_path / "profiles"
    for name in live_smoke.PROFILE_NAMES:
        if name == "baseline":
            continue
        (root / name).mkdir(parents=True)
    monkeypatch.setattr(live_smoke, "PROFILES", root)

    code = live_smoke.main(["--fake", "--all", "--dry-run", "--workdir", str(tmp_path / "work")])

    assert code == 2
    assert "flux2-klein-4b: no project directory at" in capsys.readouterr().err


def test_prepare_project_names_a_missing_registry_row(tmp_path: Path, monkeypatch):
    models = dict(live_smoke.PROFILE_MODELS)
    models.pop("flux2-klein-4b")
    monkeypatch.setattr(live_smoke, "PROFILE_MODELS", models)

    with pytest.raises(live_smoke.SmokeError, match="is incomplete: missing from PROFILE_MODELS"):
        live_smoke.prepare_project(
            tmp_path / "work",
            url="http://127.0.0.1:8188",
            checkpoint="flux2-klein-4b.safetensors",
            lora="flux2_pixel_art.safetensors",
            profile="flux2-klein-4b",
        )


def test_list_prints_every_profile_and_writes_nothing(tmp_path: Path, capsys):
    code = live_smoke.main(["--list", "--workdir", str(tmp_path)])

    assert code == 0
    out = capsys.readouterr().out
    for profile in live_smoke.PROFILE_NAMES:
        checkpoint, lora = live_smoke.PROFILE_MODELS[profile]
        assert profile in out
        assert checkpoint in out
        assert lora in out
        for recipe in live_smoke.PROFILE_RECIPES[profile]:
            assert recipe in out
    # Repository-relative, so the block pasted into an issue reads the same on another checkout.
    assert "baseline:   examples/rehearsal-baseline.json (present)" in out
    # `--list` is a read-out: it must not create the workdir or a project.
    assert list(tmp_path.iterdir()) == []


def test_list_json_is_the_same_registry_as_data(capsys):
    code = live_smoke.main(["--list", "--json"])

    assert code == 0
    rows = json.loads(capsys.readouterr().out)
    assert [row["profile"] for row in rows] == list(live_smoke.PROFILE_NAMES)
    assert all(row["baseline_present"] for row in rows), rows
    assert rows[0]["assets"] == list(live_smoke.PROFILE_ASSETS["baseline"])
    assert rows[0]["recipes"] == list(live_smoke.PROFILE_RECIPES["baseline"])
    assert all(not Path(row["baseline"]).is_absolute() for row in rows), rows


def test_list_names_a_profile_with_no_rehearsal_baseline(monkeypatch, capsys):
    # A fake rehearsal compares its gates with this file; with the file gone the
    # `(missing)` note beside a green row would be the only trace of a check that
    # never ran.
    monkeypatch.setattr(live_smoke, "BASELINE_NAME", "no-such-baseline.json")

    assert live_smoke.main(["--list"]) == 2

    err = capsys.readouterr().err
    assert "baseline: no-such-baseline.json is missing" in err
    assert "has no gates to compare" in err


def test_prepare_project_does_not_need_a_rehearsal_baseline(tmp_path: Path, monkeypatch):
    # A live smoke runs no drift check, so a missing baseline is a registry gap rather
    # than a reason a live run cannot start.
    monkeypatch.setattr(live_smoke, "BASELINE_NAME", "no-such-baseline.json")

    project = live_smoke.prepare_project(
        tmp_path / "work",
        url="http://gpu.example:8188",
        checkpoint="sd_v1-5.safetensors",
        lora="my_style.safetensors",
    )

    assert (project / "sdga.toml").is_file()


def test_every_shipped_baseline_still_describes_its_smoke():
    # The drift check reads these files gate by gate, so a baseline that outlived the assets
    # it was recorded for would compare against a run nobody performs.
    for profile in live_smoke.PROFILE_NAMES:
        assert live_smoke.baseline_gaps(profile) == [], profile


def test_baseline_gaps_names_a_dropped_asset_and_a_missing_recording(tmp_path: Path):
    (tmp_path / "sdga.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / live_smoke.BASELINE_NAME).write_text(
        json.dumps(
            {
                "schema": 1,
                "backend": "fake",
                "profile": "baseline",
                "assets": {
                    "terrain/moss_stone": {"seamless_tile": {"status": "pass", "value": 0.0}},
                    "terrain/old_tile": {"seamless_tile": {"status": "pass", "value": 1.0}},
                },
            }
        ),
        encoding="utf-8",
    )

    gaps = live_smoke.baseline_gaps("baseline", tmp_path)

    assert (
        "rehearsal-baseline.json records terrain/old_tile, which the smoke no longer runs" in gaps
    )
    assert "rehearsal-baseline.json records nothing for terrain/moss_stone_normal" in gaps
    assert not any("records terrain/moss_stone," in gap for gap in gaps)


def test_baseline_gaps_names_a_baseline_recorded_for_another_profile(tmp_path: Path):
    (tmp_path / "sdga.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / live_smoke.BASELINE_NAME).write_text(
        json.dumps(
            {
                "schema": 1,
                "backend": "fake",
                "profile": "flux2-klein-4b",
                "assets": {"terrain/moss_stone": {}, "terrain/moss_stone_normal": {}},
            }
        ),
        encoding="utf-8",
    )

    gaps = live_smoke.baseline_gaps("baseline", tmp_path)

    assert "rehearsal-baseline.json records profile 'flux2-klein-4b', not 'baseline'" in gaps


def test_baseline_gaps_names_a_baseline_it_cannot_read(tmp_path: Path):
    (tmp_path / "sdga.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / live_smoke.BASELINE_NAME).write_text("{not json", encoding="utf-8")

    gaps = live_smoke.baseline_gaps("baseline", tmp_path)

    assert len(gaps) == 1, gaps
    assert gaps[0].startswith("rehearsal-baseline.json could not be read: ")


def test_list_names_a_registry_gap_instead_of_raising(monkeypatch, capsys):
    models = {name: value for name, value in live_smoke.PROFILE_MODELS.items()}
    models.pop("flux2-klein-base-4b-sprites")
    monkeypatch.setattr(live_smoke, "PROFILE_MODELS", models)

    code = live_smoke.main(["--list"])

    assert code == 2
    err = capsys.readouterr().err
    assert "flux2-klein-base-4b-sprites: missing from PROFILE_MODELS" in err


def test_prepare_project_refuses_a_config_that_names_another_model(tmp_path: Path, monkeypatch):
    # The substitutions are the only thing that puts the real filenames into a prepared project;
    # one that stopped matching would make every gate describe a model the smoke never loaded.
    monkeypatch.setattr(
        live_smoke,
        "project_models",
        lambda project: {"checkpoint": "someone-else.safetensors", "loras": ["other.safetensors"]},
    )

    with pytest.raises(live_smoke.SmokeError, match="someone-else.safetensors"):
        live_smoke.prepare_project(
            tmp_path / "work",
            url="http://127.0.0.1:8188",
            checkpoint="sd_v1-5.safetensors",
            lora="my_style.safetensors",
        )


def test_list_names_a_profile_config_that_names_another_model(monkeypatch, capsys):
    # `prepare_project` substitutes the registry pair into this file, so a config that
    # already names something else would make the row describe weights no smoke loads.
    real = live_smoke._config_models

    def wrong(project: Path) -> dict[str, object]:
        if Path(project).name == "flux2-klein-4b":
            return {
                "checkpoint": "flux2-klein-base-4b.safetensors",
                "loras": ["pixel_spritesheet.safetensors"],
            }
        return real(project)

    monkeypatch.setattr(live_smoke, "_config_models", wrong)

    assert live_smoke.main(["--list"]) == 2

    err = capsys.readouterr().err
    assert "flux2-klein-4b: sdga.toml names 'flux2-klein-base-4b.safetensors'" in err
    assert "'flux2-klein-4b.safetensors'" in err


def test_list_names_a_profile_that_reads_recipes_from_another_directory(monkeypatch, capsys):
    # prepare_project copies the registry's recipes into `recipes/`, so a profile whose
    # config reads somewhere else would bind none of them and fail at plan time.
    real = live_smoke._config_recipes_dir

    def elsewhere(project: Path) -> str:
        if Path(project).name == "flux2-klein-base-4b-sprites":
            return "pipeline"
        return real(project)

    monkeypatch.setattr(live_smoke, "_config_recipes_dir", elsewhere)

    assert live_smoke.main(["--list"]) == 2

    err = capsys.readouterr().err
    assert "flux2-klein-base-4b-sprites: sdga.toml reads recipes from 'pipeline'" in err
    assert "copies them to 'recipes'" in err


def test_list_names_a_profile_config_it_cannot_read(monkeypatch, capsys):
    def broken(project: Path) -> dict[str, object]:
        raise OSError("permission denied")

    monkeypatch.setattr(live_smoke, "_config_models", broken)

    assert live_smoke.main(["--list"]) == 2

    assert "sdga.toml could not be read" in capsys.readouterr().err


def test_list_names_a_recipe_the_profile_directory_does_not_ship(monkeypatch, capsys):
    recipes = {name: tuple(value) for name, value in live_smoke.PROFILE_RECIPES.items()}
    recipes["baseline"] = (*recipes["baseline"], "renamed_tile.yaml")
    monkeypatch.setattr(live_smoke, "PROFILE_RECIPES", recipes)

    assert live_smoke.main(["--list"]) == 2

    assert "baseline: recipes/renamed_tile.yaml is missing" in capsys.readouterr().err


def test_list_names_a_recipe_graph_the_profile_directory_does_not_ship(monkeypatch, capsys):
    # A graph is copied alongside its yaml, so a row naming one the directory lacks would
    # fail at the run step, after the project already exists.
    recipes = {name: tuple(value) for name, value in live_smoke.PROFILE_RECIPES.items()}
    recipes["flux2-klein-base-4b-sprites"] = (
        *recipes["flux2-klein-base-4b-sprites"],
        "sheet.graph.json",
    )
    monkeypatch.setattr(live_smoke, "PROFILE_RECIPES", recipes)

    assert live_smoke.main(["--list"]) == 2

    assert "recipes/sheet.graph.json is missing" in capsys.readouterr().err


def test_list_names_an_asset_the_profile_world_file_does_not_declare(monkeypatch, capsys):
    # `prepare_project` copies `assets/world.yaml` whole, so an id only the registry names
    # would send the smoke after an asset the prepared project never loads.
    assets = {name: tuple(value) for name, value in live_smoke.PROFILE_ASSETS.items()}
    assets["flux2-klein-4b"] = (*assets["flux2-klein-4b"], "terrain/lava_flow")
    monkeypatch.setattr(live_smoke, "PROFILE_ASSETS", assets)

    assert live_smoke.main(["--list"]) == 2

    err = capsys.readouterr().err
    assert "flux2-klein-4b: assets/world.yaml does not declare terrain/lava_flow" in err


def test_list_names_a_world_file_it_cannot_read(monkeypatch, capsys):
    def broken(project: Path) -> list[str]:
        raise OSError("permission denied")

    monkeypatch.setattr(live_smoke, "_config_assets", broken)

    assert live_smoke.main(["--list"]) == 2

    assert "assets/world.yaml could not be read" in capsys.readouterr().err


def test_list_names_a_world_asset_the_smoke_never_rehearses(monkeypatch, capsys):
    # The row is what `--list` prints as the profile's smoke, so an asset the world file
    # ships but the row leaves out would be prepared and never rendered.
    assets = {name: tuple(value) for name, value in live_smoke.PROFILE_ASSETS.items()}
    assets["baseline"] = ("terrain/moss_stone",)
    monkeypatch.setattr(live_smoke, "PROFILE_ASSETS", assets)

    assert live_smoke.main(["--list"]) == 2

    assert (
        "baseline: assets/world.yaml declares terrain/moss_stone_normal, "
        "which PROFILE_ASSETS never rehearses" in capsys.readouterr().err
    )


def test_prepare_project_refuses_a_copied_world_file_without_the_asset(tmp_path: Path, monkeypatch):
    # The run asks for the ids in `PROFILE_ASSETS`, and the copy is the only thing that puts
    # the world file into the project, so the check is made on the file the steps read.
    real = live_smoke._config_assets

    def blind_to_the_copy(directory: Path) -> list[str]:
        return [] if Path(directory).name == "project" else real(directory)

    monkeypatch.setattr(live_smoke, "_config_assets", blind_to_the_copy)

    with pytest.raises(live_smoke.SmokeError, match="does not declare terrain/moss_stone"):
        live_smoke.prepare_project(
            tmp_path / "work",
            url="http://127.0.0.1:8188",
            checkpoint="sd_v1-5.safetensors",
            lora="my_style.safetensors",
        )


def test_all_names_a_missing_recipe_before_rehearsing_anything(tmp_path: Path, monkeypatch, capsys):
    recipes = {name: tuple(value) for name, value in live_smoke.PROFILE_RECIPES.items()}
    recipes["flux2-klein-4b"] = (*recipes["flux2-klein-4b"], "renamed_tile.yaml")
    monkeypatch.setattr(live_smoke, "PROFILE_RECIPES", recipes)

    assert live_smoke.main(["--all", "--fake", "--workdir", str(tmp_path)]) == 2

    assert "renamed_tile.yaml" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_a_report_must_name_the_models_the_run_used():
    report = _report()
    del report["models"]

    with pytest.raises(live_smoke.SmokeError, match="missing models"):
        live_smoke.check_report(report)

    with pytest.raises(live_smoke.SmokeError, match="checkpoint"):
        live_smoke.check_report(_report(models={"checkpoint": "", "loras": []}))

    with pytest.raises(live_smoke.SmokeError, match="loras"):
        live_smoke.check_report(_report(models={"checkpoint": "sd_v1-5.safetensors", "loras": "x"}))


def test_list_is_the_same_registry_from_another_directory(tmp_path: Path, monkeypatch, capsys):
    # The paths are relative to the checkout, not to wherever the command was started, so a
    # block pasted from a log means the same thing on the next machine.
    monkeypatch.chdir(tmp_path)

    assert live_smoke.main(["--list"]) == 0

    out = capsys.readouterr().out
    assert "baseline:   examples/rehearsal-baseline.json (present)" in out
    assert live_smoke.REPO_ROOT.as_posix() not in out


@pytest.mark.parametrize(
    ("argv", "flag"),
    [
        (["--list", "--all"], "--all"),
        (["--list", "--profile", "flux2-klein-4b"], "--profile"),
        (["--list", "--write-baseline"], "--write-baseline"),
    ],
)
def test_list_refuses_a_flag_that_would_make_it_act(argv: list[str], flag: str, capsys):
    # Otherwise the read-out prints the registry and exits 0, leaving the caller to believe it
    # selected a profile, rehearsed every one, or recorded a baseline.
    with pytest.raises(SystemExit) as caught:
        live_smoke.main(argv)

    assert caught.value.code == 2
    assert f"--list writes nothing; drop {flag}" in capsys.readouterr().err


def test_a_redirected_profile_keeps_its_full_path(tmp_path: Path, monkeypatch):
    # A directory outside the checkout has no place in the repository, so a relative path would
    # name a file that does not exist there.
    monkeypatch.setattr(live_smoke, "profile_dir", lambda profile: tmp_path / "elsewhere")

    shown = live_smoke.display_path(tmp_path / "elsewhere" / live_smoke.BASELINE_NAME)

    assert Path(shown).is_absolute()
    assert shown.endswith(f"elsewhere/{live_smoke.BASELINE_NAME}")
