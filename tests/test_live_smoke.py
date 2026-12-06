from __future__ import annotations

import shutil
from pathlib import Path

from sdga.backends.comfyui import load_recipes
from sdga.config import load_config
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
