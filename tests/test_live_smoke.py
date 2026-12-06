from __future__ import annotations

from pathlib import Path

from tools import live_smoke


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
