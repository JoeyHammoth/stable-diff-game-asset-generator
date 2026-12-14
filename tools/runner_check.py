#!/usr/bin/env python3
"""Check that a self-hosted GPU runner can run a live smoke, and record what it saw.

The live smoke needs three things a fake rehearsal cannot supply: a ComfyUI server that
answers, a build of it, and the exact filenames in its models tree. A missing one used to
surface after the project was prepared and the first graph was submitted, which wastes the
GPU time the step was dispatched for. This checker asks first and names the missing piece,
so `live.yml` fails in seconds with a reason instead of a timeout.

It is also where a live report's `environment` comes from (#29). Each value says whether the
server reported it or this run measured it, so a reader of the uploaded artifact can tell a
version string the server states from a round trip this script timed.

Run it by hand, with or without the environment `live_smoke.py` reads::

    python tools/runner_check.py --checkpoint sd_v1-5.safetensors --lora my_style.safetensors
    python tools/runner_check.py --json --write /tmp/environment.json

Exit codes follow the project's contract: 0 the runner is ready, 2 a flag or environment
value is missing, 3 the server is unreachable or does not have the configured files.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from sdga.backends.comfyui.client import ComfyUIClient
from sdga.backends.comfyui.probe import combo_options
from sdga.errors import BackendError

MIB = 1024 * 1024

# The four facts a live report needs about the machine, plus the probe's own timing. They are
# separate keys rather than one blob so a consumer can read a single field.
REQUIRED = (
    "comfyui_version",
    "pytorch_version",
    "python_version",
    "device",
    "vram_total_mib",
    "probe_seconds",
)
KINDS = ("reported", "measured")


class RunnerError(RuntimeError):
    """The runner cannot run this profile; the message names the piece that is missing."""


def _entry(value: Any, kind: str) -> dict[str, Any]:
    return {"value": value, "kind": kind}


def _first_device(system_stats: Mapping[str, Any]) -> Mapping[str, Any] | None:
    devices = system_stats.get("devices")
    if not isinstance(devices, list):
        return None
    for device in devices:
        if isinstance(device, Mapping):
            return device
    return None


def environment(system_stats: Mapping[str, Any], *, probe_seconds: float) -> dict[str, Any]:
    """The machine facts a live report carries, each tagged with where it came from."""
    system = system_stats.get("system")
    system = system if isinstance(system, Mapping) else {}
    device = _first_device(system_stats)
    if device is None:
        # A server with no device has nowhere to render, so a profile cannot be called ready
        # on it even though `/system_stats` answered.
        raise RunnerError("the server reports no device, so there is nothing to generate on")
    vram = device.get("vram_total")
    return {
        "comfyui_version": _entry(str(system.get("comfyui_version") or ""), "reported"),
        "pytorch_version": _entry(str(system.get("pytorch_version") or ""), "reported"),
        "python_version": _entry(str(system.get("python_version") or ""), "reported"),
        "device": _entry(str(device.get("name") or ""), "reported"),
        "vram_total_mib": _entry(int(vram) // MIB if isinstance(vram, int) else 0, "reported"),
        "probe_seconds": _entry(round(probe_seconds, 3), "measured"),
    }


def check_environment(environment: Mapping[str, Any]) -> None:
    """Refuse an environment a reader cannot trust: every entry says where it came from."""
    if not isinstance(environment, Mapping):
        raise RunnerError(f"environment must be a mapping, not {type(environment).__name__}")
    missing = [key for key in REQUIRED if key not in environment]
    if missing:
        raise RunnerError("environment is missing " + ", ".join(missing))
    for key in REQUIRED:
        entry = environment[key]
        if not isinstance(entry, Mapping) or "value" not in entry:
            raise RunnerError(f"environment.{key} must be an object with a value")
        kind = entry.get("kind")
        if kind not in KINDS:
            raise RunnerError(
                f"environment.{key} must say whether it was reported by the server or measured "
                f"here, not {kind!r}"
            )
        value = entry["value"]
        if key == "probe_seconds":
            if kind != "measured":
                raise RunnerError("environment.probe_seconds is this script's own timing")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
                raise RunnerError(
                    f"environment.probe_seconds must be a non-negative number, not {value!r}"
                )
            continue
        # A version or a device name is the server's statement about itself. Calling it
        # measured would put this script's word behind a number it cannot observe.
        if kind != "reported":
            raise RunnerError(
                f"environment.{key} is the server's own statement, so it is reported, not measured"
            )
        if value == "" or value is None:
            raise RunnerError(f"environment.{key} is empty; the server did not report it")


def missing_models(object_info: Mapping[str, Any], *, checkpoint: str, lora: str) -> list[str]:
    """The configured files the server does not list, each named with what it does list."""
    problems: list[str] = []
    for folder, node, key, wanted in (
        ("checkpoints", "CheckpointLoaderSimple", "ckpt_name", checkpoint),
        ("loras", "LoraLoader", "lora_name", lora),
    ):
        installed = combo_options(object_info, node, key)
        if wanted in installed:
            continue
        listed = ", ".join(installed) if installed else "none"
        problems.append(f"{folder}/{wanted} is not installed (the server lists {listed})")
    return problems


def probe(
    url: str,
    *,
    checkpoint: str,
    lora: str,
    client: ComfyUIClient | None = None,
) -> dict[str, Any]:
    """Ask the server what it is and what it has; return the environment for a report."""
    client = client or ComfyUIClient(url)
    started = time.monotonic()
    try:
        stats = client.system_stats()
        info = client.object_info()
    except BackendError as exc:
        raise RunnerError(f"{url} did not answer: {exc}") from None
    seconds = time.monotonic() - started
    found = environment(stats, probe_seconds=seconds)
    check_environment(found)
    problems = missing_models(info, checkpoint=checkpoint, lora=lora)
    if problems:
        raise RunnerError("; ".join(problems))
    return found


def render(environment: Mapping[str, Any], *, url: str = "") -> str:
    """A short human block: what answered, what it is, and how long it took."""
    lines = [f"runner ready{': ' + url if url else ''}"]
    for key in ("comfyui_version", "pytorch_version", "python_version", "device"):
        entry = environment[key]
        lines.append(f"  {key:<16} {entry['value']} ({entry['kind']})")
    vram = environment["vram_total_mib"]
    lines.append(f"  {'vram_total_mib':<16} {vram['value']} ({vram['kind']})")
    probe = environment["probe_seconds"]
    lines.append(f"  {'probe_seconds':<16} {probe['value']}s ({probe['kind']})")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=os.environ.get("SDGA_COMFY_URL", ""))
    parser.add_argument("--checkpoint", default=os.environ.get("SDGA_CKPT", ""))
    parser.add_argument("--lora", default=os.environ.get("SDGA_LORA", ""))
    parser.add_argument("--json", action="store_true", help="print the environment as JSON")
    parser.add_argument(
        "--write",
        type=Path,
        default=None,
        help="write the environment to this path, for a report or an artifact",
    )
    args = parser.parse_args(argv)

    absent = [
        flag
        for flag, value in (
            ("--url or SDGA_COMFY_URL", args.url),
            ("--checkpoint or SDGA_CKPT", args.checkpoint),
            ("--lora or SDGA_LORA", args.lora),
        )
        if not value
    ]
    if absent:
        print("missing " + ", ".join(absent), file=sys.stderr)
        print(
            "set them to the ComfyUI URL and the filenames installed in its models tree",
            file=sys.stderr,
        )
        return 2

    try:
        found = probe(args.url, checkpoint=args.checkpoint, lora=args.lora)
    except RunnerError as exc:
        print(f"runner is not ready: {exc}", file=sys.stderr)
        return 3

    if args.write is not None:
        args.write.parent.mkdir(parents=True, exist_ok=True)
        args.write.write_text(json.dumps(found, indent=2, sort_keys=True), encoding="utf-8")
    if args.json:
        print(json.dumps(found, indent=2, sort_keys=True))
    else:
        print(render(found, url=args.url))
        if args.write is not None:
            print(f"wrote {args.write}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
