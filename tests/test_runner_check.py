import json
from pathlib import Path

import pytest

from tests._comfy_stub import SYSTEM_STATS, closed_port, comfy
from tools import runner_check

CHECKPOINT = "sd_v1-5.safetensors"
LORA = "example_style.safetensors"


def _environment(**overrides: object) -> dict[str, object]:
    found = runner_check.environment(SYSTEM_STATS, probe_seconds=0.25)
    found.update(overrides)
    return found


def test_a_ready_server_reports_versions_and_a_timed_probe():
    with comfy() as url:
        found = runner_check.probe(url, checkpoint=CHECKPOINT, lora=LORA)

    assert found["comfyui_version"] == {"value": "0.3.40", "kind": "reported"}
    assert found["pytorch_version"]["value"].startswith("2.8.0")
    assert found["device"]["value"].startswith("cuda:0")
    assert found["vram_total_mib"] == {"value": 24576, "kind": "reported"}
    assert found["probe_seconds"]["kind"] == "measured"
    assert found["probe_seconds"]["value"] >= 0
    runner_check.check_environment(found)


def test_a_missing_checkpoint_is_named_with_what_the_server_lists():
    with comfy() as url:
        with pytest.raises(
            runner_check.RunnerError,
            match=r"checkpoints/missing\.safetensors is not installed .*sd_v1-5\.safetensors",
        ):
            runner_check.probe(url, checkpoint="missing.safetensors", lora=LORA)


def test_a_missing_lora_is_named_separately():
    with comfy() as url:
        with pytest.raises(runner_check.RunnerError, match=r"loras/nope\.safetensors"):
            runner_check.probe(url, checkpoint=CHECKPOINT, lora="nope.safetensors")


def test_an_unreachable_server_names_the_url_and_not_a_traceback():
    url = f"http://127.0.0.1:{closed_port()}"
    with pytest.raises(runner_check.RunnerError, match="did not answer"):
        runner_check.probe(url, checkpoint=CHECKPOINT, lora=LORA)


def test_a_server_with_no_device_cannot_be_ready():
    with comfy(system_stats={"system": {}, "devices": []}) as url:
        with pytest.raises(runner_check.RunnerError, match="no device"):
            runner_check.probe(url, checkpoint=CHECKPOINT, lora=LORA)


def test_a_version_cannot_be_labelled_measured():
    # The server states its own version; this script cannot observe it.
    with pytest.raises(runner_check.RunnerError, match="reported, not measured"):
        runner_check.check_environment(
            _environment(pytorch_version={"value": "2.8.0", "kind": "measured"})
        )


def test_an_environment_missing_a_fact_is_refused():
    found = _environment()
    del found["device"]
    with pytest.raises(runner_check.RunnerError, match="missing device"):
        runner_check.check_environment(found)


def test_an_empty_value_is_refused():
    with pytest.raises(runner_check.RunnerError, match="is empty"):
        runner_check.check_environment(
            _environment(comfyui_version={"value": "", "kind": "reported"})
        )


def test_a_probe_time_must_be_a_non_negative_measurement():
    with pytest.raises(runner_check.RunnerError, match="non-negative"):
        runner_check.check_environment(
            _environment(probe_seconds={"value": -1, "kind": "measured"})
        )


def test_an_unknown_kind_is_refused():
    with pytest.raises(runner_check.RunnerError, match="reported by the server or measured"):
        runner_check.check_environment(_environment(device={"value": "cuda:0", "kind": "guess"}))


def test_the_cli_needs_the_three_values(monkeypatch, capsys):
    for name in ("SDGA_COMFY_URL", "SDGA_CKPT", "SDGA_LORA"):
        monkeypatch.delenv(name, raising=False)
    assert runner_check.main([]) == 2
    assert "SDGA_COMFY_URL" in capsys.readouterr().err


def test_the_cli_writes_the_environment_for_an_artifact(tmp_path: Path, capsys):
    target = tmp_path / "environment.json"
    with comfy() as url:
        code = runner_check.main(
            [
                "--url",
                url,
                "--checkpoint",
                CHECKPOINT,
                "--lora",
                LORA,
                "--write",
                str(target),
            ]
        )

    assert code == 0
    assert "runner ready" in capsys.readouterr().out
    written = json.loads(target.read_text(encoding="utf-8"))
    assert written["device"]["kind"] == "reported"
    runner_check.check_environment(written)


def test_the_cli_exits_3_when_the_runner_is_not_ready():
    url = f"http://127.0.0.1:{closed_port()}"
    code = runner_check.main(["--url", url, "--checkpoint", CHECKPOINT, "--lora", LORA, "--json"])
    assert code == 3
