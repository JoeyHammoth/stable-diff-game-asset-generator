#!/usr/bin/env python3
"""Licensed style-LoRA dataset validation, preparation, and training wrapper.

This module is deliberately torch-free. `sdga` never imports a trainer, and the GPU-free
CI job must be able to validate the dataset and produce the exact training command without
installing diffusers, accelerate, or kohya. Actual training is delegated to
`kohya-ss/sd-scripts`, which is installed only on the GPU runner.

The dataset manifest is the provenance record: every image carries a content hash, source,
caption, and the licence under which it may be used for training. A style LoRA trained on
unlicensed art is a distribution risk, so `rights_confirmed`, `permits_training`, and
`permits_derivatives` are hard requirements, not warnings.

See tools/lora/README.md for the operational runbook.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from PIL import Image, UnidentifiedImageError

SCHEMA = 1
MIN_TRAIN_IMAGES = 8
RECOMMENDED_TRAIN_IMAGES = 15
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp"})
_OPTIMIZERS = frozenset({"AdamW", "AdamW8bit", "Lion", "Prodigy"})

_TOP_KEYS = {
    "schema",
    "name",
    "trigger_token",
    "rights_confirmed",
    "license",
    "base_model",
    "training",
    "images",
    "eval_assets",
    "notes",
}
_LICENSE_KEYS = {"id", "url", "permits_training", "permits_derivatives", "attribution"}
_TRAINING_KEYS = {
    "rank",
    "alpha",
    "epochs",
    "save_every_n_epochs",
    "resolution",
    "batch_size",
    "repeats",
    "learning_rate",
    "text_encoder_learning_rate",
    "seed",
    "optimizer",
    "train_text_encoder",
}
_IMAGE_KEYS = {"file", "caption", "sha256", "source", "license", "split"}
_DEFAULT_EVAL_ASSETS = (
    "terrain/moss_stone",
    "concept/ranger_portrait",
    "ui/button_normal",
    "terrain/moss_stone_normal",
)


class LoraDatasetError(ValueError):
    """The manifest is not safe or complete enough to train from."""


@dataclass(frozen=True)
class LicenseInfo:
    id: str
    url: str
    attribution: str
    permits_training: bool
    permits_derivatives: bool


@dataclass(frozen=True)
class TrainingConfig:
    rank: int
    alpha: int
    epochs: int
    save_every_n_epochs: int
    resolution: int
    batch_size: int
    repeats: int
    learning_rate: float
    text_encoder_learning_rate: float
    seed: int
    optimizer: str
    train_text_encoder: bool


@dataclass(frozen=True)
class ImageItem:
    path: Path
    relative: str
    caption: str
    sha256: str
    source: str
    license_id: str
    split: str


@dataclass(frozen=True)
class Dataset:
    manifest: Path
    name: str
    trigger_token: str
    base_model: str
    license: LicenseInfo
    training: TrainingConfig
    images: tuple[ImageItem, ...]
    eval_assets: tuple[str, ...]


def _yaml(path: Path) -> dict[str, Any]:
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise LoraDatasetError(f"cannot read {path}: {exc}") from None
    if not isinstance(loaded, dict):
        raise LoraDatasetError(f"{path}: top level must be a mapping")
    return loaded


def _keys(table: dict[str, Any], allowed: set[str], where: str) -> None:
    unknown = sorted(set(table) - allowed)
    if unknown:
        raise LoraDatasetError(f"{where}: unknown key(s): {', '.join(unknown)}")


def _table(table: dict[str, Any], key: str, where: str) -> dict[str, Any]:
    value = table.get(key)
    if not isinstance(value, dict):
        raise LoraDatasetError(f"{where}.{key} must be a mapping")
    return value


def _str(
    table: dict[str, Any],
    key: str,
    where: str,
    *,
    required: bool = True,
    default: str = "",
) -> str:
    value = table.get(key, default)
    if not isinstance(value, str) or not value.strip():
        if required or key in table:
            raise LoraDatasetError(f"{where}.{key} must be a non-empty string")
        return default
    return value.strip()


def _bool(table: dict[str, Any], key: str, where: str, *, default: bool | None = None) -> bool:
    if key not in table:
        if default is None:
            raise LoraDatasetError(f"{where}.{key} is required")
        return default
    value = table[key]
    if not isinstance(value, bool):
        raise LoraDatasetError(f"{where}.{key} must be true or false")
    return value


def _int(
    table: dict[str, Any],
    key: str,
    where: str,
    *,
    minimum: int,
    maximum: int,
) -> int:
    value = table.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise LoraDatasetError(f"{where}.{key} must be an integer")
    if not minimum <= value <= maximum:
        raise LoraDatasetError(f"{where}.{key} must be between {minimum} and {maximum}")
    return value


def _number(
    table: dict[str, Any],
    key: str,
    where: str,
    *,
    default: float,
    minimum: float,
    maximum: float,
) -> float:
    value = table.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise LoraDatasetError(f"{where}.{key} must be a number")
    number = float(value)
    if not minimum <= number <= maximum:
        raise LoraDatasetError(f"{where}.{key} must be between {minimum} and {maximum}")
    return number


def _string_list(table: dict[str, Any], key: str, where: str) -> tuple[str, ...]:
    value = table.get(key)
    if value is None:
        return ()
    if not isinstance(value, list) or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        raise LoraDatasetError(f"{where}.{key} must be a list of non-empty strings")
    return tuple(item.strip() for item in value)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _relative_path(raw: str, where: str) -> str:
    path = Path(raw)
    if path.is_absolute() or ".." in path.parts:
        raise LoraDatasetError(f"{where}.file must stay inside the dataset directory")
    return path.as_posix()


def _validate_image(
    entry: dict[str, Any],
    *,
    manifest: Path,
    index: int,
    trigger_token: str,
    license_id: str,
    resolution: int,
) -> ImageItem:
    where = f"images[{index}]"
    _keys(entry, _IMAGE_KEYS, where)
    relative = _relative_path(_str(entry, "file", where), where)
    path = manifest.parent / relative
    if not path.is_file():
        raise LoraDatasetError(f"{where}.file does not exist: {relative}")
    if path.suffix.lower() not in _IMAGE_SUFFIXES:
        raise LoraDatasetError(f"{where}.file must be PNG, JPEG, or WebP")

    caption = _str(entry, "caption", where)
    if trigger_token.casefold() not in caption.casefold():
        raise LoraDatasetError(
            f"{where}.caption must contain the trigger token {trigger_token!r}; "
            "captions describe style and material, not one-off content"
        )
    source = _str(entry, "source", where)
    declared = _str(entry, "sha256", where)
    if not _SHA256.fullmatch(declared):
        raise LoraDatasetError(f"{where}.sha256 must be 64 lowercase hex characters")
    actual = _sha256(path)
    if actual != declared:
        raise LoraDatasetError(
            f"{where}.sha256 is {declared}, but {relative} hashes to {actual}; "
            "run `lora.py hash` after the final crop"
        )

    split = str(entry.get("split", "train"))
    if split not in {"train", "validation"}:
        raise LoraDatasetError(f"{where}.split must be 'train' or 'validation'")

    try:
        with Image.open(path) as image:
            image.load()
            width, height = image.size
    except (OSError, UnidentifiedImageError) as exc:
        raise LoraDatasetError(f"{where}.file is not a readable image: {exc}") from None
    if min(width, height) < resolution:
        raise LoraDatasetError(
            f"{where}.file is {width}x{height}; training at resolution {resolution} "
            f"needs at least {resolution} on the short side"
        )

    return ImageItem(
        path=path,
        relative=relative,
        caption=caption,
        sha256=actual,
        source=source,
        license_id=_str(entry, "license", where, required=False, default=license_id),
        split=split,
    )


def validate_dataset(path: str | Path) -> Dataset:
    """Validate a dataset manifest and resolve every image. Raises on the first defect."""
    manifest = Path(path).resolve()
    raw = _yaml(manifest)
    _keys(raw, _TOP_KEYS, "dataset")

    schema = raw.get("schema")
    if schema != SCHEMA:
        raise LoraDatasetError(f"dataset.schema must be {SCHEMA}")

    name = _str(raw, "name", "dataset")
    if not _SLUG.fullmatch(name):
        raise LoraDatasetError("dataset.name must be lowercase letters, digits, and hyphens")
    trigger_token = _str(raw, "trigger_token", "dataset")
    if "," in trigger_token or len(trigger_token) > 40:
        raise LoraDatasetError("dataset.trigger_token must be one token, at most 40 characters")

    if not _bool(raw, "rights_confirmed", "dataset"):
        raise LoraDatasetError(
            "dataset.rights_confirmed must be true; a human must confirm the rights before training"
        )

    license_table = _table(raw, "license", "dataset")
    _keys(license_table, _LICENSE_KEYS, "dataset.license")
    license_info = LicenseInfo(
        id=_str(license_table, "id", "dataset.license"),
        url=_str(license_table, "url", "dataset.license"),
        attribution=_str(license_table, "attribution", "dataset.license"),
        permits_training=_bool(license_table, "permits_training", "dataset.license", default=False),
        permits_derivatives=_bool(
            license_table, "permits_derivatives", "dataset.license", default=False
        ),
    )
    if not license_info.permits_training:
        raise LoraDatasetError("dataset.license.permits_training must be true")
    if not license_info.permits_derivatives:
        raise LoraDatasetError("dataset.license.permits_derivatives must be true")

    base_model = _str(raw, "base_model", "dataset")

    training_table = _table(raw, "training", "dataset")
    _keys(training_table, _TRAINING_KEYS, "dataset.training")
    training = TrainingConfig(
        rank=_int(training_table, "rank", "dataset.training", minimum=1, maximum=128),
        alpha=_int(training_table, "alpha", "dataset.training", minimum=1, maximum=128),
        epochs=_int(training_table, "epochs", "dataset.training", minimum=1, maximum=50),
        save_every_n_epochs=_int(
            training_table, "save_every_n_epochs", "dataset.training", minimum=1, maximum=50
        ),
        resolution=_int(
            training_table, "resolution", "dataset.training", minimum=256, maximum=1024
        ),
        batch_size=_int(training_table, "batch_size", "dataset.training", minimum=1, maximum=8),
        repeats=_int(training_table, "repeats", "dataset.training", minimum=1, maximum=100),
        learning_rate=_number(
            training_table,
            "learning_rate",
            "dataset.training",
            default=1e-4,
            minimum=1e-6,
            maximum=1e-2,
        ),
        text_encoder_learning_rate=_number(
            training_table,
            "text_encoder_learning_rate",
            "dataset.training",
            default=5e-5,
            minimum=1e-6,
            maximum=1e-2,
        ),
        seed=_int(training_table, "seed", "dataset.training", minimum=0, maximum=2**32 - 1),
        optimizer=_str(training_table, "optimizer", "dataset.training", default="AdamW"),
        train_text_encoder=_bool(
            training_table, "train_text_encoder", "dataset.training", default=False
        ),
    )
    if training.resolution % 8 != 0:
        raise LoraDatasetError("dataset.training.resolution must be a multiple of 8")
    if training.save_every_n_epochs > training.epochs:
        raise LoraDatasetError("dataset.training.save_every_n_epochs must be <= epochs")
    if training.optimizer not in _OPTIMIZERS:
        raise LoraDatasetError(
            f"dataset.training.optimizer must be one of {', '.join(sorted(_OPTIMIZERS))}"
        )

    raw_images = raw.get("images")
    if not isinstance(raw_images, list) or not raw_images:
        raise LoraDatasetError("dataset.images must be a non-empty list")
    images: list[ImageItem] = []
    seen: set[str] = set()
    for index, entry in enumerate(raw_images):
        if not isinstance(entry, dict):
            raise LoraDatasetError(f"images[{index}] must be a mapping")
        item = _validate_image(
            entry,
            manifest=manifest,
            index=index,
            trigger_token=trigger_token,
            license_id=license_info.id,
            resolution=training.resolution,
        )
        if item.sha256 in seen:
            raise LoraDatasetError(f"images[{index}] duplicates another image by content")
        seen.add(item.sha256)
        images.append(item)

    train_count = sum(1 for image in images if image.split == "train")
    if train_count < MIN_TRAIN_IMAGES:
        raise LoraDatasetError(
            f"dataset has {train_count} training image(s); at least {MIN_TRAIN_IMAGES} are required"
        )

    eval_assets = _string_list(raw, "eval_assets", "dataset") or _DEFAULT_EVAL_ASSETS
    return Dataset(
        manifest=manifest,
        name=name,
        trigger_token=trigger_token,
        base_model=base_model,
        license=license_info,
        training=training,
        images=tuple(images),
        eval_assets=eval_assets,
    )


def _prepare(dataset: Dataset, out: Path, *, force: bool) -> dict[str, Path]:
    if out.exists() and any(out.iterdir()):
        if not force:
            raise LoraDatasetError(f"{out} is not empty; pass --force to replace it")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    images_dir = out / "dataset"
    images_dir.mkdir()

    resolved_images: list[dict[str, str]] = []
    for index, item in enumerate(dataset.images, start=1):
        target = images_dir / f"{index:03d}_{item.path.stem}{item.path.suffix.lower()}"
        shutil.copy2(item.path, target)
        target.with_suffix(".txt").write_text(item.caption + "\n", encoding="utf-8")
        resolved_images.append(
            {
                "file": target.relative_to(out).as_posix(),
                "source": item.relative,
                "sha256": item.sha256,
                "license": item.license_id,
                "split": item.split,
            }
        )

    config = (
        "[general]\n"
        "shuffle_caption = false\n"
        'caption_extension = ".txt"\n'
        "keep_tokens = 1\n\n"
        "[[datasets]]\n"
        f"resolution = {dataset.training.resolution}\n"
        f"batch_size = {dataset.training.batch_size}\n"
        "enable_bucket = false\n\n"
        "  [[datasets.subsets]]\n"
        f"  image_dir = {json.dumps(images_dir.as_posix())}\n"
        f"  num_repeats = {dataset.training.repeats}\n"
        f"  class_tokens = {json.dumps(dataset.trigger_token)}\n"
    )
    (out / "dataset.toml").write_text(config, encoding="utf-8")
    resolved = {
        "schema": SCHEMA,
        "name": dataset.name,
        "trigger_token": dataset.trigger_token,
        "base_model": dataset.base_model,
        "license": {
            "id": dataset.license.id,
            "url": dataset.license.url,
            "attribution": dataset.license.attribution,
            "permits_training": dataset.license.permits_training,
            "permits_derivatives": dataset.license.permits_derivatives,
        },
        "training": {
            "rank": dataset.training.rank,
            "alpha": dataset.training.alpha,
            "epochs": dataset.training.epochs,
            "save_every_n_epochs": dataset.training.save_every_n_epochs,
            "resolution": dataset.training.resolution,
            "batch_size": dataset.training.batch_size,
            "repeats": dataset.training.repeats,
            "seed": dataset.training.seed,
            "optimizer": dataset.training.optimizer,
            "train_text_encoder": dataset.training.train_text_encoder,
        },
        "images": resolved_images,
    }
    (out / "dataset.resolved.json").write_text(
        json.dumps(resolved, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return {
        "out": out,
        "dataset": images_dir,
        "config": out / "dataset.toml",
        "resolved": out / "dataset.resolved.json",
    }


def prepare_dataset(dataset: Dataset, out: str | Path, *, force: bool = False) -> dict[str, Path]:
    """Write the trainer's image directory, captions, config, and resolved provenance."""
    return _prepare(dataset, Path(out), force=force)


def train_command(
    dataset: Dataset,
    prepared: dict[str, Path],
    *,
    sd_scripts: str | Path,
    base_model: str,
    execute: bool,
) -> list[str]:
    """Build the kohya/sd-scripts command without importing torch."""
    scripts = Path(sd_scripts)
    train_script = scripts / "train_network.py"
    if not train_script.is_file():
        raise LoraDatasetError(
            f"{train_script} is missing; point --sd-scripts at a kohya-ss/sd-scripts checkout"
        )
    accelerate = shutil.which("accelerate")
    if execute and accelerate is None:
        raise LoraDatasetError("accelerate is not on PATH; install sd-scripts on the GPU runner")
    accelerator = accelerate or "accelerate"
    out = prepared["out"]
    checkpoints = out / "checkpoints"
    logs = out / "logs"
    command = [
        accelerator,
        "launch",
        "--num_cpu_threads_per_process",
        "2",
        "--mixed_precision",
        "fp16",
        str(train_script),
        "--pretrained_model_name_or_path",
        base_model,
        "--dataset_config",
        str(prepared["config"]),
        "--output_dir",
        str(checkpoints),
        "--logging_dir",
        str(logs),
        "--output_name",
        dataset.name,
        "--network_module",
        "networks.lora",
        "--network_dim",
        str(dataset.training.rank),
        "--network_alpha",
        str(dataset.training.alpha),
        "--learning_rate",
        str(dataset.training.learning_rate),
        "--unet_lr",
        str(dataset.training.learning_rate),
        "--optimizer_type",
        dataset.training.optimizer,
        "--lr_scheduler",
        "cosine",
        "--max_train_epochs",
        str(dataset.training.epochs),
        "--save_every_n_epochs",
        str(dataset.training.save_every_n_epochs),
        "--save_last_n_epochs",
        str(dataset.training.epochs),
        "--save_precision",
        "fp16",
        "--mixed_precision",
        "fp16",
        "--resolution",
        str(dataset.training.resolution),
        "--train_batch_size",
        str(dataset.training.batch_size),
        "--gradient_checkpointing",
        "--cache_latents",
        "--seed",
        str(dataset.training.seed),
        "--max_data_loader_n_workers",
        "2",
    ]
    if dataset.training.train_text_encoder:
        command.extend(["--text_encoder_lr", str(dataset.training.text_encoder_learning_rate)])
    else:
        command.append("--network_train_unet_only")
    return command


def _command_validate(args: argparse.Namespace) -> int:
    dataset = validate_dataset(args.dataset)
    train = sum(1 for image in dataset.images if image.split == "train")
    validation = len(dataset.images) - train
    print(f"dataset: {dataset.name}")
    print(f"trigger: {dataset.trigger_token}")
    print(f"license: {dataset.license.id} ({dataset.license.attribution})")
    print(f"images: {train} train, {validation} validation")
    if train < RECOMMENDED_TRAIN_IMAGES:
        print(
            f"note: {RECOMMENDED_TRAIN_IMAGES}-30 images is the recommended style dataset; "
            f"{train} is enough to start but easier to overfit"
        )
    print(
        f"training: rank {dataset.training.rank}, alpha {dataset.training.alpha}, "
        f"{dataset.training.epochs} epochs, checkpoint every "
        f"{dataset.training.save_every_n_epochs}"
    )
    print("ok")
    return 0


def _command_hash(args: argparse.Namespace) -> int:
    manifest = Path(args.dataset).resolve()
    raw = _yaml(manifest)
    images = raw.get("images")
    if not isinstance(images, list):
        raise LoraDatasetError("dataset.images must be a list")
    hashes: dict[str, str] = {}
    for index, entry in enumerate(images):
        if not isinstance(entry, dict):
            raise LoraDatasetError(f"images[{index}] must be a mapping")
        relative = _relative_path(_str(entry, "file", f"images[{index}]"), f"images[{index}]")
        path = manifest.parent / relative
        if not path.is_file():
            raise LoraDatasetError(f"images[{index}].file does not exist: {relative}")
        hashes[relative] = _sha256(path)
    if args.json:
        print(json.dumps(hashes, indent=2, sort_keys=True))
    else:
        for relative, digest in hashes.items():
            print(f"{relative}  {digest}")
    return 0


def _command_prepare(args: argparse.Namespace) -> int:
    dataset = validate_dataset(args.dataset)
    prepared = prepare_dataset(dataset, args.out, force=args.force)
    print(f"prepared {prepared['dataset']}")
    print(f"wrote {prepared['config']}")
    print(f"wrote {prepared['resolved']}")
    return 0


def _command_train(args: argparse.Namespace) -> int:
    dataset = validate_dataset(args.dataset)
    prepared = prepare_dataset(dataset, args.out, force=args.force)
    base_model = args.base_model or dataset.base_model
    command = train_command(
        dataset,
        prepared,
        sd_scripts=args.sd_scripts,
        base_model=base_model,
        execute=args.run,
    )
    print("command:")
    print(shlex.join(command))
    if not args.run:
        print("dry run: pass --run to start training on this machine")
        return 0
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        print(f"training failed with exit code {result.returncode}", file=sys.stderr)
        return result.returncode
    checkpoints = sorted((prepared["out"] / "checkpoints").glob("*.safetensors"))
    print(f"checkpoints: {len(checkpoints)}")
    for checkpoint in checkpoints:
        print(f"  {checkpoint}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    validate_cmd = sub.add_parser("validate", help="check licensing, hashes, captions and sizes")
    validate_cmd.add_argument("--dataset", required=True, help="dataset manifest YAML")
    validate_cmd.set_defaults(func=_command_validate)

    hash_cmd = sub.add_parser("hash", help="print the sha256 of every image in the manifest")
    hash_cmd.add_argument("--dataset", required=True, help="dataset manifest YAML")
    hash_cmd.add_argument("--json", action="store_true")
    hash_cmd.set_defaults(func=_command_hash)

    prepare_cmd = sub.add_parser("prepare", help="write the kohya dataset dir and config")
    prepare_cmd.add_argument("--dataset", required=True, help="dataset manifest YAML")
    prepare_cmd.add_argument("--out", required=True, type=Path, help="output run directory")
    prepare_cmd.add_argument("--force", action="store_true", help="replace a non-empty output dir")
    prepare_cmd.set_defaults(func=_command_prepare)

    train_cmd = sub.add_parser("train", help="prepare, then run kohya through accelerate")
    train_cmd.add_argument("--dataset", required=True, help="dataset manifest YAML")
    train_cmd.add_argument("--out", required=True, type=Path, help="output run directory")
    train_cmd.add_argument(
        "--sd-scripts",
        default=os.environ.get("SDGA_SD_SCRIPTS", ""),
        help="path to kohya-ss/sd-scripts (or SDGA_SD_SCRIPTS)",
    )
    train_cmd.add_argument("--base-model", default="", help="override dataset.base_model")
    train_cmd.add_argument("--force", action="store_true", help="replace a non-empty output dir")
    train_cmd.add_argument(
        "--run", action="store_true", help="actually execute; without this, print the command"
    )
    train_cmd.set_defaults(func=_command_train)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except LoraDatasetError as exc:
        print(f"dataset error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"file error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
