from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools import rehearsal_summary
from tools.live_smoke import SMOKE_STEPS


def _report(root: Path, name: str = "sdga-rehearsal-baseline", **fields: object) -> Path:
    directory = root / name
    directory.mkdir(parents=True)
    report = {
        "schema": 1,
        "ok": True,
        "fake": True,
        "profile": "baseline",
        "project": "project",
        "models": {"checkpoint": "sd_v1-5.safetensors", "loras": ["example_style.safetensors"]},
        # The summary only renders a report that passes `check_report`, so the helper writes a
        # contract-shaped one: every smoke step, the doctor's time keeping the total at 1.2s.
        "steps": [
            {"step": step, "seconds": 1.25 if step == "doctor" else 0.0} for step in SMOKE_STEPS
        ],
        **fields,
    }
    if not report["fake"]:
        # A live report carries the machine it ran on, so a fixture that claims one must too.
        report["environment"] = {
            "comfyui_version": {"value": "0.3.40", "kind": "reported"},
            "pytorch_version": {"value": "2.8.0+cu128", "kind": "reported"},
            "python_version": {"value": "3.12.7", "kind": "reported"},
            "device": {"value": "cuda:0 RTX 4090", "kind": "reported"},
            "vram_total_mib": {"value": 24576, "kind": "reported"},
            "probe_seconds": {"value": 0.2, "kind": "measured"},
        }
    path = directory / "profile-report.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def test_the_summary_tables_a_healthy_rehearsal(tmp_path: Path):
    text = rehearsal_summary.summarize([_report(tmp_path)])

    assert (
        "| baseline | `sd_v1-5.safetensors` + `example_style.safetensors` | ok | 5 | 1.2s |" in text
    )
    assert "### baseline steps" in text
    assert "| doctor | 1.25 |" in text


def test_a_failed_rehearsal_names_its_error_in_the_row(tmp_path: Path):
    path = _report(tmp_path, ok=False, error="command failed (1) after 4.0s: sdga validate")

    text = rehearsal_summary.summarize([path])

    assert (
        "| baseline | `sd_v1-5.safetensors` + `example_style.safetensors` "
        "| failed: command failed (1) after 4.0s: sdga validate | 5 | 1.2s |" in text
    )


def test_drift_rows_become_one_bullet_each(tmp_path: Path):
    path = _report(
        tmp_path,
        ok=False,
        error="drifted",
        drift=[
            {
                "asset": "terrain/moss_stone",
                "gate": "seamless_tile",
                "expected": "pass",
                "got": "fail",
            }
        ],
    )

    text = rehearsal_summary.summarize([path])

    assert "- drift `terrain/moss_stone/seamless_tile`: expected pass, got fail" in text


def test_a_pipe_or_a_newline_cannot_break_the_table(tmp_path: Path):
    path = _report(tmp_path, ok=False, error="a | b\nc")

    text = rehearsal_summary.summarize([path])

    assert r"failed: a \| b c" in text


def test_no_reports_says_so(tmp_path: Path):
    assert "No rehearsal report was written." in rehearsal_summary.summarize([])


def test_an_unreadable_report_is_named_and_the_rest_still_render(tmp_path: Path):
    broken_dir = tmp_path / "sdga-rehearsal-broken"
    broken_dir.mkdir()
    broken = broken_dir / "profile-report.json"
    broken.write_text("{not json", encoding="utf-8")
    healthy = _report(tmp_path)

    text = rehearsal_summary.summarize([broken, healthy])

    assert "could not be read" in text
    assert (
        "| baseline | `sd_v1-5.safetensors` + `example_style.safetensors` | ok | 5 | 1.2s |" in text
    )


def test_patterns_are_expanded_and_deduplicated(tmp_path: Path):
    first = _report(tmp_path)
    _report(tmp_path, name="sdga-rehearsal-other", profile="flux2-klein-4b")

    paths = rehearsal_summary.report_paths(
        [str(tmp_path / "sdga-rehearsal-*" / "profile-report.json"), str(first), "*.nothing"]
    )

    assert [path.parent.name for path in paths] == [
        "sdga-rehearsal-baseline",
        "sdga-rehearsal-other",
    ]


ACTIONS_ENV = {
    "GITHUB_SERVER_URL": "https://github.com",
    "GITHUB_REPOSITORY": "JoeyHammoth/stable-diff-game-asset-generator",
    "GITHUB_RUN_ID": "1234",
    "GITHUB_SHA": "0123456789abcdef",
    "GITHUB_REF_NAME": "main",
    "GITHUB_EVENT_NAME": "push",
}


def test_the_summary_links_the_run_that_wrote_the_reports(tmp_path: Path):
    text = rehearsal_summary.summarize([_report(tmp_path)], env=ACTIONS_ENV)

    assert "`0123456` on `main`" in text
    assert "push" in text
    assert (
        "[run 1234](https://github.com/JoeyHammoth/stable-diff-game-asset-generator"
        "/actions/runs/1234)" in text
    )
    assert "artifact `fake-rehearsal-reports`" in text


def test_outside_actions_there_is_no_context_line(tmp_path: Path):
    text = rehearsal_summary.summarize([_report(tmp_path)], env={})

    assert text.startswith("## Fake rehearsals\n\n| Profile")


def test_a_run_with_no_reports_still_links_the_run():
    text = rehearsal_summary.summarize([], env=ACTIONS_ENV)

    assert "/actions/runs/1234" in text
    assert "No rehearsal report was written." in text


def test_a_failed_report_fails_the_step_and_names_the_profile(tmp_path: Path, capsys):
    _report(tmp_path, ok=False, error="command failed (1) after 4.0s: sdga validate")

    code = rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")])

    assert code == 1
    captured = capsys.readouterr()
    assert "| failed: command failed (1)" in captured.out
    assert "report says the rehearsal failed: baseline" in captured.err


def test_a_report_filed_under_another_profile_fails_the_step(tmp_path: Path, capsys):
    # CI keys the table, the missing-profile check, and the weights off one tree of
    # `sdga-rehearsal-<profile>` directories, so a mislabeled report is a red step.
    _report(tmp_path, name="sdga-rehearsal-flux2-klein-4b", profile="baseline")

    code = rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")])

    assert code == 1
    err = capsys.readouterr().err
    assert "report is filed under another profile" in err
    assert "holds the report for `baseline`, not `flux2-klein-4b`" in err


def test_a_report_in_its_own_directory_is_not_misfiled(tmp_path: Path, capsys):
    _report(tmp_path)

    assert rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")]) == 0
    assert "filed under" not in capsys.readouterr().err


def test_two_reports_claiming_one_profile_fail_the_step(tmp_path: Path, capsys):
    # `--expect` is satisfied by any report naming the profile, so a duplicate could hide
    # a profile that never reported while the table showed the same row twice. The second
    # run arrived elsewhere, so only the claimed profile makes the two the same.
    first = _report(tmp_path)
    second = _report(tmp_path / "archive")

    code = rehearsal_summary.main([str(first), str(second)])

    assert code == 1
    err = capsys.readouterr().err
    assert "more than one report claims a profile" in err
    assert "`baseline` is claimed by 2 reports" in err


def test_a_missing_profile_fails_the_step_and_is_named(tmp_path: Path, capsys):
    _report(tmp_path)
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    code = rehearsal_summary.main([pattern, "--expect", "baseline", "--expect", "flux2-klein-4b"])

    assert code == 1
    out = capsys.readouterr().out
    assert "Missing rehearsal reports for `flux2-klein-4b`." in out


def test_every_expected_profile_present_exits_zero(tmp_path: Path, capsys):
    _report(tmp_path)
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    assert rehearsal_summary.main([pattern, "--expect", "baseline"]) == 0
    assert "Missing" not in capsys.readouterr().out


def test_profile_names_lists_only_project_directories(tmp_path: Path):
    for name in ("b", "a"):
        (tmp_path / "profiles" / name).mkdir(parents=True)
        (tmp_path / "profiles" / name / "sdga.toml").write_text("[project]\n", encoding="utf-8")
    (tmp_path / "profiles" / "not-a-project").mkdir()

    assert rehearsal_summary.profile_names(tmp_path / "profiles") == ["a", "b"]
    assert rehearsal_summary.profile_names(tmp_path / "missing") == []


def test_a_shipped_profile_without_a_report_fails_the_step(tmp_path: Path, capsys):
    _report(tmp_path)
    (tmp_path / "profiles" / "flux2-klein-4b").mkdir(parents=True)
    (tmp_path / "profiles" / "flux2-klein-4b" / "sdga.toml").write_text(
        "[project]\n", encoding="utf-8"
    )
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    code = rehearsal_summary.main([pattern, "--expect-profiles", str(tmp_path / "profiles")])

    assert code == 1
    assert "Missing rehearsal reports for `flux2-klein-4b`." in capsys.readouterr().out


def test_expect_and_expect_profiles_do_not_double_count(tmp_path: Path, capsys):
    _report(tmp_path)
    (tmp_path / "profiles" / "baseline").mkdir(parents=True)
    (tmp_path / "profiles" / "baseline" / "sdga.toml").write_text("[project]\n", encoding="utf-8")
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    code = rehearsal_summary.main(
        [pattern, "--expect", "baseline", "--expect-profiles", str(tmp_path / "profiles")]
    )

    assert code == 0
    assert "Missing" not in capsys.readouterr().out


def test_the_cli_writes_the_summary_to_stdout(tmp_path: Path, capsys):
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    assert rehearsal_summary.main([pattern]) == 0
    assert "No rehearsal report was written." in capsys.readouterr().out


def test_json_is_the_table_as_data(tmp_path: Path, capsys):
    _report(tmp_path)

    assert (
        rehearsal_summary.main(
            ["--json", str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")]
        )
        == 0
    )

    out = capsys.readouterr().out
    document = json.loads(out)
    assert "| Profile |" not in out
    row = document["reports"][0]
    assert row["profile"] == "baseline"
    assert row["ok"] is True
    assert [step["step"] for step in row["steps"]] == list(SMOKE_STEPS)
    assert row["seconds"] == 1.2
    assert row["models"]["checkpoint"] == "sd_v1-5.safetensors"
    assert document["missing"] == []


def test_json_names_a_missing_profile_and_fails_the_step(tmp_path: Path, capsys):
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    assert rehearsal_summary.main(["--json", "--expect", "baseline", pattern]) == 1

    document = json.loads(capsys.readouterr().out)
    assert document == {
        "schema": 1,
        "reports": [],
        "missing": ["baseline"],
        "problems": {
            "contract": [],
            "outside": [],
            "models": [],
            "misfiled": [],
            "duplicated": [],
            "failed": [],
        },
        "slow": [],
    }


def test_the_summary_names_the_weights_behind_the_gates(tmp_path: Path):
    path = _report(
        tmp_path,
        models={
            "checkpoint": "flux2-klein-4b.safetensors",
            "loras": ["a.safetensors", "b.safetensors"],
        },
    )

    text = rehearsal_summary.summarize([path])

    assert "| Profile | Models | Result | Steps | Time |" in text
    assert "| `flux2-klein-4b.safetensors` + `a.safetensors`, `b.safetensors` | ok |" in text


def test_a_report_without_models_breaks_the_contract_and_fails_the_step(tmp_path: Path, capsys):
    # A row that says nothing about the weights behind its gates is not one a reviewer can
    # judge, so the report is named and left out of the table instead of rendered.
    _report(tmp_path, models=None)
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    assert rehearsal_summary.main([pattern]) == 1

    captured = capsys.readouterr()
    assert "breaks the report contract" in captured.err
    assert "must name the checkpoint" in captured.err
    assert "| Profile |" not in captured.out


def test_a_report_that_skips_a_step_fails_the_step_and_stays_out_of_the_table(
    tmp_path: Path, capsys
):
    path = _report(tmp_path)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["steps"] = [{"step": "doctor", "seconds": 0.1}]
    path.write_text(json.dumps(document), encoding="utf-8")

    assert rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")]) == 1

    captured = capsys.readouterr()
    assert "missing run, publish, validate, adapt" in captured.err
    assert "| baseline |" not in captured.out


def test_a_report_outside_a_rehearsal_directory_fails_the_step(tmp_path: Path, capsys):
    # CI uploads one tree of `sdga-rehearsal-<profile>` directories; a report filed anywhere
    # else claims a profile no directory names, so nothing checks the claim.
    _report(tmp_path, name="artifacts")

    assert rehearsal_summary.main([str(tmp_path / "artifacts" / "profile-report.json")]) == 1

    err = capsys.readouterr().err
    assert "report sits outside a rehearsal directory" in err
    assert "is not inside a `sdga-rehearsal-<profile>` directory" in err


def test_a_pipe_in_a_model_name_cannot_break_the_table(tmp_path: Path):
    path = _report(tmp_path, models={"checkpoint": "a|b", "loras": []})

    assert r"`a\|b`" in rehearsal_summary.summarize([path])


def test_a_fake_report_that_names_another_model_fails_the_step(tmp_path: Path, capsys):
    _report(
        tmp_path,
        fake=True,
        models={"checkpoint": "flux2-klein-4b.safetensors", "loras": ["pixel.safetensors"]},
    )

    code = rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")])

    assert code == 1
    assert "pixel.safetensors" in capsys.readouterr().err


def test_a_fake_report_that_matches_its_registry_row_passes(tmp_path: Path, capsys):
    _report(tmp_path, fake=True)

    assert rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")]) == 0
    assert "registry" not in capsys.readouterr().err


def test_a_live_report_is_not_held_to_the_registry_placeholders(tmp_path: Path, capsys):
    _report(
        tmp_path,
        fake=False,
        models={"checkpoint": "installed.safetensors", "loras": ["mine.safetensors"]},
    )

    assert rehearsal_summary.main([str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")]) == 0
    assert "registry" not in capsys.readouterr().err


def test_json_carries_the_contract_problems_that_kept_a_row_out(tmp_path: Path, capsys):
    # A row that fails `check_report` reaches neither the table nor the data, so the JSON
    # document has to say why it is missing or a job sees an empty run and no reason.
    _report(tmp_path, models=None)
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    assert rehearsal_summary.main(["--json", pattern]) == 1

    document = json.loads(capsys.readouterr().out)
    assert document["reports"] == []
    assert any("must name the checkpoint" in line for line in document["problems"]["contract"]), (
        document["problems"]
    )


def test_a_profile_over_the_budget_is_named_but_the_step_stays_green(tmp_path: Path, capsys):
    # A shared runner moves by seconds, so a timing ceiling warns: a red job over a wobble
    # would teach people to ignore red.
    _report(tmp_path)

    code = rehearsal_summary.main(
        [str(tmp_path / "sdga-rehearsal-*" / "profile-report.json"), "--max-seconds", "1"]
    )

    assert code == 0
    err = capsys.readouterr().err
    assert "rehearsal is slow: `baseline` took 1.2s, over the 1s budget" in err


def test_a_profile_under_the_budget_is_not_named(tmp_path: Path, capsys):
    _report(tmp_path)

    code = rehearsal_summary.main(
        [str(tmp_path / "sdga-rehearsal-*" / "profile-report.json"), "--max-seconds", "30"]
    )

    assert code == 0
    assert "slow" not in capsys.readouterr().err


def test_the_job_page_names_a_slow_profile(tmp_path: Path):
    text = rehearsal_summary.summarize([_report(tmp_path)], max_seconds=1)

    assert "- `baseline` took 1.2s, over the 1s budget" in text


def test_json_carries_the_slow_profiles_it_warns_about(tmp_path: Path, capsys):
    _report(tmp_path)

    code = rehearsal_summary.main(
        ["--json", str(tmp_path / "sdga-rehearsal-*" / "profile-report.json"), "--max-seconds", "1"]
    )

    assert code == 0
    document = json.loads(capsys.readouterr().out)
    assert document["slow"] == ["`baseline` took 1.2s, over the 1s budget"]
    # A warning, not a problem: the step is green.
    assert document["problems"]["failed"] == []


@pytest.mark.parametrize("value", ["0", "-1"])
def test_a_non_positive_budget_is_refused(value: str):
    with pytest.raises(SystemExit) as caught:
        rehearsal_summary.main(["--max-seconds", value])

    assert caught.value.code == 2


def test_json_keeps_the_drift_rows_the_table_shows(tmp_path: Path, capsys):
    drift = [
        {
            "asset": "terrain/moss_stone",
            "gate": "seamless_tile",
            "expected": "pass",
            "got": "fail",
        }
    ]
    _report(tmp_path, ok=False, error="drifted", drift=drift)
    pattern = str(tmp_path / "sdga-rehearsal-*" / "profile-report.json")

    assert rehearsal_summary.main(["--json", pattern]) == 1

    document = json.loads(capsys.readouterr().out)
    assert document["reports"][0]["drift"] == drift
    assert document["problems"]["failed"] == ["baseline"]
