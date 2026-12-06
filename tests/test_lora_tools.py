from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml
from PIL import Image

from tools.lora import lora


def _manifest(tmp_path: Path, *, count: int = 8) -> Path:
    root = tmp_path / "dataset"
    images = root / "images"
    images.mkdir(parents=True)
    entries = []
    for index in range(count):
        image = Image.new("RGB", (512, 512), (index * 20 % 256, 80, 120))
        path = images / f"{index + 1:02d}.png"
        image.save(path)
        entries.append(
            {
                "file": f"images/{path.name}",
                "caption": f"ExampleStyle, flat colours, crisp outlines, item {index + 1}",
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "source": "Owned commission",
                "split": "train",
            }
        )
    manifest = {
        "schema": 1,
        "name": "example-style",
        "trigger_token": "ExampleStyle",
        "rights_confirmed": True,
        "license": {
            "id": "CC-BY-4.0",
            "url": "https://creativecommons.org/licenses/by/4.0/",
            "permits_training": True,
            "permits_derivatives": True,
            "attribution": "Example Studio",
        },
        "base_model": "runwayml/stable-diffusion-v1-5",
        "training": {
            "rank": 8,
            "alpha": 4,
            "epochs": 10,
            "save_every_n_epochs": 5,
            "resolution": 512,
            "batch_size": 1,
            "repeats": 10,
            "learning_rate": 0.0001,
            "text_encoder_learning_rate": 0.00005,
            "seed": 1234,
            "optimizer": "AdamW",
            "train_text_encoder": False,
        },
        "images": entries,
        "eval_assets": ["terrain/moss_stone", "ui/button_normal"],
    }
    path = root / "dataset.yaml"
    path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    return path


def test_validate_dataset_resolves_hashes_and_licence(tmp_path: Path):
    dataset = lora.validate_dataset(_manifest(tmp_path))
    assert dataset.name == "example-style"
    assert len(dataset.images) == 8
    assert {image.split for image in dataset.images} == {"train"}
    assert dataset.training.rank == 8
    assert dataset.eval_assets == ("terrain/moss_stone", "ui/button_normal")


def test_validate_rejects_a_licence_that_does_not_allow_training(tmp_path: Path):
    path = _manifest(tmp_path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw["license"]["permits_training"] = False
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")

    with pytest.raises(lora.LoraDatasetError, match="permits_training"):
        lora.validate_dataset(path)


def test_validate_rejects_a_caption_without_the_trigger(tmp_path: Path):
    path = _manifest(tmp_path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw["images"][0]["caption"] = "flat colours, crisp outlines"
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")

    with pytest.raises(lora.LoraDatasetError, match="trigger token"):
        lora.validate_dataset(path)


def test_validate_rejects_a_changed_image(tmp_path: Path):
    path = _manifest(tmp_path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw["images"][0]["sha256"] = "0" * 64
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")

    with pytest.raises(lora.LoraDatasetError, match="hashes to"):
        lora.validate_dataset(path)


def test_prepare_writes_kohya_config_captions_and_provenance(tmp_path: Path):
    dataset = lora.validate_dataset(_manifest(tmp_path))
    target = tmp_path / "prepared"
    prepared = lora.prepare_dataset(dataset, target)

    assert (target / "dataset" / "001_01.png").is_file()
    assert (
        (target / "dataset" / "001_01.txt").read_text(encoding="utf-8").startswith("ExampleStyle")
    )
    config = prepared["config"].read_text(encoding="utf-8")
    assert "num_repeats = 10" in config
    assert 'class_tokens = "ExampleStyle"' in config
    resolved = json.loads(prepared["resolved"].read_text(encoding="utf-8"))
    assert resolved["license"]["permits_training"] is True
    assert len(resolved["images"]) == 8


def test_train_without_run_prints_the_accelerate_command(tmp_path: Path, capsys):
    dataset_path = _manifest(tmp_path)
    scripts = tmp_path / "sd-scripts"
    scripts.mkdir()
    (scripts / "train_network.py").write_text("# stub\n", encoding="utf-8")

    code = lora.main(
        [
            "train",
            "--dataset",
            str(dataset_path),
            "--out",
            str(tmp_path / "run"),
            "--sd-scripts",
            str(scripts),
        ]
    )

    assert code == 0
    output = capsys.readouterr().out
    assert "accelerate launch" in output
    assert "--network_dim 8" in output
    assert "--network_train_unet_only" in output
    assert "--save_every_n_epochs 5" in output
