"""The ACE-Step shim (M5, issue #27).

`tools/ace_step_server.py` translates sdga's two-endpoint bed contract into ACE-Step's own job
flow. These tests run it against a stub ACE-Step server: the mapping is cheap to check without
weights, and it keeps the shim honest when the real server is not available.
"""

from __future__ import annotations

import contextlib
import io
import json
import socket
import threading
import urllib.error
import urllib.request
import wave
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_p4_bed import RATE

from sdga.audio import AceStepBackend, BedRequest, read_wav
from tools import ace_step_server
from tools.ace_step_server import AceStepError, AceStepService

STUB_RATE = 48000


def _wav_seconds(seconds: float, rate: int = STUB_RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(b"\x00\x00" * int(round(seconds * rate)))
    return buffer.getvalue()


class _AceStub(BaseHTTPRequestHandler):
    """The shapes ACE-Step 1.5 documents for /health, /release_task, /query_result, /v1/audio."""

    posted: list[dict[str, Any]] = []
    auth: list[str] = []
    mode = "ok"
    duration = 1.0

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, body: Any, status: int = 200) -> None:
        self._send(status, "application/json", json.dumps(body).encode())

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._json(
                {
                    "data": {"status": "ok", "service": "ACE-Step API", "version": "1.0"},
                    "code": 200,
                    "error": None,
                }
            )
            return
        if self.path.startswith("/v1/audio"):
            self._send(200, "audio/wav", _wav_seconds(self.duration))
            return
        self.send_error(404)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/release_task":
            type(self).posted.append(payload)
            type(self).auth.append(self.headers.get("Authorization") or "")
            type(self).duration = float(payload.get("audio_duration") or 1.0)
            self._json(
                {
                    "data": {
                        "task_id": f"task-{len(type(self).posted)}",
                        "status": "queued",
                        "queue_position": 1,
                    },
                    "code": 200,
                    "error": None,
                }
            )
            return
        if self.path == "/query_result":
            task_id = str(payload["task_id_list"][0])
            mode = type(self).mode
            if mode == "fail":
                row = {"task_id": task_id, "status": 2, "result": "[]"}
            elif mode == "slow":
                row = {"task_id": task_id, "status": 0, "result": "[]"}
            else:
                file_url = "/v1/audio?path=%2Ftmp%2Fbed.wav"
                row = {
                    "task_id": task_id,
                    "status": 1,
                    "result": json.dumps([{"file": file_url, "status": 1}]),
                }
            self._json({"data": [row], "code": 200, "error": None})
            return
        self.send_error(404)

    def log_message(self, *args: object) -> None:
        pass


@contextlib.contextmanager
def _serve(
    handler: type[BaseHTTPRequestHandler], service: AceStepService | None = None
) -> Iterator[str]:
    if service is not None:
        ace_step_server.Handler.service = service
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@contextlib.contextmanager
def _stack() -> Iterator[tuple[str, str]]:
    """A stub ACE-Step server and a shim pointed at it; yields (stub_url, shim_url)."""
    with _serve(_AceStub) as stub_url:
        service = AceStepService(stub_url, sample_rate=STUB_RATE, poll_s=0.01)
        with _serve(ace_step_server.Handler, service) as shim_url:
            yield stub_url, shim_url


def _closed_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


@pytest.fixture(autouse=True)
def _reset_stub() -> None:
    _AceStub.posted = []
    _AceStub.auth = []
    _AceStub.mode = "ok"
    _AceStub.duration = 1.0


def test_health_reports_the_model_and_the_rate() -> None:
    with _stack() as (_stub, shim):
        with urllib.request.urlopen(f"{shim}/health", timeout=5) as response:
            health = json.loads(response.read())

    assert health == {"model": "ace-step-1-5", "sample_rate": STUB_RATE}


def test_a_down_upstream_makes_health_refuse() -> None:
    service = AceStepService(_closed_url(), poll_s=0.01)
    with _serve(ace_step_server.Handler, service) as shim:
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(f"{shim}/health", timeout=5)

    assert caught.value.code == 503
    assert "ACE-Step" in caught.value.read().decode()


def test_generate_asks_for_one_fixed_seed_instrumental_wav_task() -> None:
    with _serve(_AceStub) as stub_url:
        service = AceStepService(stub_url, poll_s=0.01, api_key="secret")
        body = service.generate("ambient bed, no lead", "lead melody", 0.5, 3)

    assert body.startswith(b"RIFF")
    assert len(_AceStub.posted) == 1
    payload = _AceStub.posted[0]
    assert payload["prompt"] == "ambient bed, no lead. Avoid: lead melody"
    assert payload["lyrics"] == "[Instrumental]"
    assert payload["thinking"] is False
    assert payload["audio_format"] == "wav"
    assert payload["batch_size"] == 1
    assert payload["use_random_seed"] is False
    assert payload["seed"] == 3
    assert payload["audio_duration"] == pytest.approx(0.5)
    assert payload["task_type"] == "text2music"
    assert _AceStub.auth == ["Bearer secret"]


def test_a_failed_task_is_named() -> None:
    with _serve(_AceStub) as stub_url:
        _AceStub.mode = "fail"
        service = AceStepService(stub_url, poll_s=0.01)

        with pytest.raises(AceStepError, match="failed"):
            service.generate("p", "n", 0.5, 1)


def test_a_task_that_never_finishes_times_out() -> None:
    with _serve(_AceStub) as stub_url:
        _AceStub.mode = "slow"
        service = AceStepService(stub_url, poll_s=0.01, timeout_s=0.05)

        with pytest.raises(AceStepError, match="did not finish"):
            service.generate("p", "n", 0.5, 1)


def test_the_sdga_client_reaches_the_shim_end_to_end(tmp_path: Path) -> None:
    with _stack() as (_stub, shim):
        backend = AceStepBackend(url=shim, sample_rate=RATE)
        assert backend.probe().ok
        target = backend.generate(
            BedRequest(
                prompt="ambient bed, no lead",
                negative="lead melody",
                duration_s=0.5,
                seed=3,
                sample_rate=RATE,
            ),
            tmp_path / "bed.wav",
        )

    audio = read_wav(target)
    assert audio.sample_rate == RATE
    assert audio.duration_s == pytest.approx(0.5, abs=1e-3)


def test_a_wrong_sample_rate_is_refused_by_the_shim() -> None:
    with _stack() as (_stub, shim):
        request = urllib.request.Request(
            f"{shim}/generate",
            data=json.dumps(
                {
                    "prompt": "p",
                    "negative_prompt": "n",
                    "duration_s": 0.5,
                    "sample_rate": RATE,
                    "seed": 1,
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)

    assert caught.value.code == 409
    assert _AceStub.posted == []
