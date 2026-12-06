"""Opt-in smoke test against a real ComfyUI with real model files.

Skipped unless the environment names a server and the model filenames installed on it.
CI has neither a GPU nor weights, so this is the nightly hook from
docs/07-testing-and-operations.md §5, not part of the default run.

    SDGA_COMFY_URL=http://127.0.0.1:8188 \\
    SDGA_CKPT=sd_v1-5.safetensors \\
    SDGA_LORA=my_game_style.safetensors \\
    SDGA_ASSETS=terrain/moss_stone,concept/ranger_portrait,ui/button_normal \\
    SDGA_ARTIFACT_DIR=eval/my-style \\
    pytest tests/test_live_comfyui.py -m gpu
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
from _project import LIVE_ASSETS, TOML, make_project

from sdga.cli import make_backend
from sdga.config import load_config
from sdga.pipeline import execute_run

pytestmark = pytest.mark.gpu

DEFAULT_ASSETS = "terrain/moss_stone"


def _requested_assets() -> list[str]:
    raw = os.environ.get("SDGA_ASSETS", DEFAULT_ASSETS)
    return [part.strip() for part in raw.split(",") if part.strip()]


def _copy_artifacts(run_dir: Path, target: Path, *, assets: list[str], lora: str) -> None:
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    shutil.copy2(run_dir / "run.json", target / "run.json")
    shutil.copy2(run_dir / "review.html", target / "review.html")
    shutil.copytree(run_dir / "post", target / "post")
    record = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    payload = {
        "schema": 1,
        "assets": assets,
        "lora": lora,
        "status": record.get("status"),
        "accepted": sum(1 for job in record.get("jobs", []) if job.get("status") == "accepted"),
        "superseded": sum(1 for job in record.get("jobs", []) if job.get("status") == "superseded"),
        "failed": sum(1 for job in record.get("jobs", []) if job.get("status") == "failed"),
    }
    (target / "eval.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def test_live_comfyui_generates_gated_assets(tmp_path: Path):
    url = os.environ.get("SDGA_COMFY_URL")
    checkpoint = os.environ.get("SDGA_CKPT")
    lora = os.environ.get("SDGA_LORA")

    if not url:
        pytest.skip("set SDGA_COMFY_URL to run against a live ComfyUI")
    if not checkpoint or not lora:
        pytest.skip("set SDGA_CKPT and SDGA_LORA to the model filenames installed there")

    toml = (
        TOML.replace('kind = "fake"', f'kind = "comfyui"\nurl = "{url}"')
        .replace('checkpoint = "sd_v1-5.safetensors"', f'checkpoint = "{checkpoint}"')
        .replace('name = "testgame_style.safetensors"', f'name = "{lora}"')
    )
    make_project(
        tmp_path,
        toml=toml,
        assets={"assets/default.yaml": LIVE_ASSETS},
    )
    config = load_config(tmp_path)
    assets = _requested_assets()

    outcome = execute_run(config, make_backend(config), assets=assets)

    assert outcome.status == "complete", (outcome.rejected, outcome.failed)
    record = (outcome.run_dir / "run.json").read_text(encoding="utf-8")
    assert '"status": "accepted"' in record
    if "terrain/moss_stone" in assets:
        assert '"gate": "seamless_tile",\n        "status": "pass"' in record

    artifact_dir = os.environ.get("SDGA_ARTIFACT_DIR")
    if artifact_dir:
        _copy_artifacts(outcome.run_dir, Path(artifact_dir), assets=assets, lora=lora)
