"""A stub ComfyUI server for the runner preflight.

`tools/runner_check.py` asks `/system_stats` and `/object_info`; these two bodies are the shape
it reads, served over loopback so the test needs no GPU, no ComfyUI and no network. A test can
serve a different answer to prove the checker names a missing model.
"""

from __future__ import annotations

import json
import socket
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

SYSTEM_STATS: dict[str, Any] = {
    "system": {
        "os": "posix",
        "comfyui_version": "0.3.40",
        "python_version": "3.12.7 (main, Oct 2026)",
        "pytorch_version": "2.8.0+cu128",
        "embedded_python": False,
    },
    "devices": [
        {
            "name": "cuda:0 NVIDIA GeForce RTX 4090 : cudaMallocAsync",
            "type": "cuda",
            "vram_total": 24 * 1024 * 1024 * 1024,
            "vram_free": 20 * 1024 * 1024 * 1024,
        }
    ],
}

OBJECT_INFO: dict[str, Any] = {
    "CheckpointLoaderSimple": {
        "input": {
            "required": {"ckpt_name": [["sd_v1-5.safetensors", "flux2-klein-4b.safetensors"]]}
        }
    },
    "LoraLoader": {
        "input": {
            "required": {"lora_name": [["example_style.safetensors", "pixel_lora.safetensors"]]}
        }
    },
    "KSampler": {"input": {"required": {}}},
}


def _handler(payloads: dict[str, bytes]) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the base class names it
            body = payloads.get(self.path)
            if body is None:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            """Keep the test output to the assertions."""

    return Handler


@contextmanager
def comfy(
    *,
    system_stats: dict[str, Any] | None = None,
    object_info: dict[str, Any] | None = None,
) -> Iterator[str]:
    """Serve the two probed endpoints on a loopback port; yield the base URL."""
    payloads = {
        "/system_stats": json.dumps(system_stats or SYSTEM_STATS).encode("utf-8"),
        "/object_info": json.dumps(object_info or OBJECT_INFO).encode("utf-8"),
    }
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(payloads))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        host, port = server.server_address[:2]
        yield f"http://{host}:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def closed_port() -> int:
    """A port nothing listens on, so a connection is refused instead of waited on."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])
