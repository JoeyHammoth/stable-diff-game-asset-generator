#!/usr/bin/env python3
"""Reference ACE-Step 1.5 service for sdga's `[audio] bed = "ace-step"` contract (M5, issue #27).

ACE-Step 1.5 ships its own REST API server, and that server answers an asynchronous job flow
(`/release_task`, `/query_result`, `/v1/audio`), not the two small endpoints sdga calls. This
script is a shim between them. It holds no model and imports no torch:

    GET  /health   -> {"model": "ace-step-1-5", "sample_rate": 48000}
    POST /generate -> audio/wav bytes, given
         {"prompt", "negative_prompt", "duration_s", "sample_rate", "seed"}

Start ACE-Step first (its models download on the first run), then this shim:

    uv run acestep-api --host 127.0.0.1 --port 8001    # or: python acestep/api_server.py
    python tools/ace_step_server.py --url http://127.0.0.1:8001 --port 8765

Then point sdga at the shim: `[audio] bed = "ace-step"` and
`[audio] bed_url = "http://127.0.0.1:8765"` in sdga.toml.

The bed is a texture, not a tune: the request asks for an instrumental track (`lyrics` is
`[Instrumental]`), keeps `thinking` off so the language model adds no caption or lyrics, asks
for one WAV variation with a fixed seed, and appends the negative prompt to the caption as
"Avoid: ..." because ACE-Step has no negative prompt field.

This shim was tested against a stub ACE-Step server, not against real weights. Nothing here is
a report of a live run.
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

DEFAULT_URL = "http://127.0.0.1:8001"
DEFAULT_PORT = 8765
DEFAULT_RATE = 48000
DEFAULT_POLL_S = 1.0


class AceStepError(RuntimeError):
    """The shim could not get audio from ACE-Step; the message names what failed."""


class AceStepService:
    """The shim's half: maps one sdga bed request to one ACE-Step task and polls for it."""

    def __init__(
        self,
        url: str = DEFAULT_URL,
        *,
        sample_rate: int = DEFAULT_RATE,
        name: str = "ace-step-1-5",
        api_key: str = "",
        steps: int = 8,
        timeout_s: float = 900.0,
        poll_s: float = DEFAULT_POLL_S,
    ) -> None:
        self.base = url.rstrip("/")
        self.sample_rate = sample_rate
        self.name = name
        self.api_key = api_key
        self.steps = steps
        self.timeout_s = timeout_s
        self.poll_s = poll_s
        self._lock = threading.Lock()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _open(self, path: str, *, payload: dict[str, Any] | None = None) -> bytes:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.base + path,
            data=data,
            headers=self._headers(),
            method="GET" if data is None else "POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:300].decode("utf-8", "replace")
            raise AceStepError(
                f"ACE-Step returned HTTP {exc.code} for {path}: {detail or exc.reason}"
            ) from None
        except (urllib.error.URLError, OSError) as exc:
            raise AceStepError(f"ACE-Step at {self.base} did not answer {path}: {exc}") from None

    def _json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = self._open(path, payload=payload)
        try:
            answer = json.loads(body or b"{}")
        except json.JSONDecodeError:
            raise AceStepError(f"ACE-Step returned non-JSON for {path}") from None
        if not isinstance(answer, dict):
            raise AceStepError(
                f"ACE-Step returned {type(answer).__name__} for {path}, not an object"
            )
        code = answer.get("code")
        if code is not None and code != 200:
            raise AceStepError(f"ACE-Step answered code {code} for {path}: {answer.get('error')}")
        return answer

    def upstream_ok(self) -> bool:
        """True when ACE-Step's own /health answers; the shim's /health reports it."""
        request = urllib.request.Request(self.base + "/health", headers=self._headers())
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return 200 <= response.status < 300
        except (urllib.error.URLError, OSError, ValueError):
            return False

    def generate(self, prompt: str, negative: str, duration_s: float, seed: int) -> bytes:
        """One bed request in, WAV bytes out; nothing is cached between requests."""
        caption = prompt if not negative.strip() else f"{prompt}. Avoid: {negative.strip()}"
        with self._lock:
            accepted = self._json(
                "/release_task",
                {
                    "prompt": caption,
                    "lyrics": "[Instrumental]",
                    "thinking": False,
                    "task_type": "text2music",
                    "audio_duration": round(duration_s, 6),
                    "audio_format": "wav",
                    "batch_size": 1,
                    "use_random_seed": False,
                    "seed": seed,
                    "inference_steps": self.steps,
                },
            )
            data = accepted.get("data")
            task_id = data.get("task_id") if isinstance(data, dict) else None
            if not task_id:
                raise AceStepError(f"ACE-Step accepted no task: {accepted.get('data')!r}")
            return self._wait(str(task_id))

    def _wait(self, task_id: str) -> bytes:
        deadline = time.monotonic() + self.timeout_s
        while True:
            answer = self._json("/query_result", {"task_id_list": [task_id]})
            results = answer.get("data")
            item: dict[str, Any] | None = None
            if isinstance(results, list):
                for entry in results:
                    if isinstance(entry, dict) and str(entry.get("task_id")) == task_id:
                        item = entry
                        break
            if item is not None:
                status = item.get("status")
                if status == 2:
                    raise AceStepError(f"ACE-Step task {task_id} failed: {item.get('result')!r}")
                if status == 1:
                    return self._audio(item, task_id)
            if time.monotonic() >= deadline:
                raise AceStepError(
                    f"ACE-Step task {task_id} did not finish within {self.timeout_s}s"
                )
            time.sleep(self.poll_s)

    def _audio(self, item: dict[str, Any], task_id: str) -> bytes:
        raw = item.get("result")
        try:
            rows = json.loads(raw) if isinstance(raw, str) else raw
        except json.JSONDecodeError:
            raise AceStepError(
                f"ACE-Step returned unreadable result for {task_id}: {raw!r}"
            ) from None
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            raise AceStepError(f"ACE-Step returned no audio row for {task_id}: {raw!r}")
        file = str(rows[0].get("file") or "")
        if not file:
            raise AceStepError(f"ACE-Step returned no file URL for {task_id}")
        if file.startswith(self.base):
            path = file[len(self.base) :]
        elif file.startswith("http://") or file.startswith("https://"):
            parts = urllib.parse.urlsplit(file)
            path = parts.path + (f"?{parts.query}" if parts.query else "")
        else:
            path = file if file.startswith("/") else "/" + file
        body = self._open(path)
        if not body.startswith(b"RIFF"):
            raise AceStepError(f"ACE-Step file for {task_id} is not a WAV ({len(body)} bytes)")
        return body


class Handler(BaseHTTPRequestHandler):
    service: AceStepService

    def _send(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, message: str) -> None:
        self._send(status, "application/json", json.dumps({"error": message}).encode())

    def do_GET(self) -> None:  # noqa: N802 - http.server names the verb this way
        if self.path != "/health":
            self.send_error(404)
            return
        if not self.service.upstream_ok():
            # A shim that says "ok" while ACE-Step is down would move the failure to a later
            # stage and blame the wrong service.
            self._error(503, f"ACE-Step is not answering at {self.service.base}")
            return
        body = json.dumps(
            {"model": self.service.name, "sample_rate": self.service.sample_rate}
        ).encode()
        self._send(200, "application/json", body)

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/generate":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
            duration_s = float(payload["duration_s"])
            seed = int(payload.get("seed") or 0)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            self._error(400, str(exc))
            return
        if duration_s <= 0 or duration_s > 60:
            self._error(400, "duration_s outside 0..60")
            return
        requested_rate = payload.get("sample_rate")
        if requested_rate is not None and int(requested_rate) != self.service.sample_rate:
            self._error(
                409,
                f"ACE-Step writes at {self.service.sample_rate} Hz, request asked for "
                f"{requested_rate} Hz",
            )
            return

        try:
            body = self.service.generate(
                prompt=str(
                    payload.get("prompt") or "instrumental ambient game bed, no lead melody"
                ),
                negative=str(payload.get("negative_prompt") or "lead melody, vocals"),
                duration_s=duration_s,
                seed=seed,
            )
        except AceStepError as exc:
            self._error(502, str(exc))
            return
        self._send(200, "audio/wav", body)

    def log_message(self, *args: object) -> None:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default=os.environ.get("SDGA_ACESTEP_URL", DEFAULT_URL))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--sample-rate", type=int, default=DEFAULT_RATE)
    parser.add_argument("--model", default="ace-step-1-5")
    parser.add_argument("--api-key", default=os.environ.get("ACESTEP_API_KEY", ""))
    parser.add_argument("--steps", type=int, default=8)
    parser.add_argument("--timeout", type=float, default=900.0)
    args = parser.parse_args(argv)

    service = AceStepService(
        args.url,
        sample_rate=args.sample_rate,
        name=args.model,
        api_key=args.api_key,
        steps=args.steps,
        timeout_s=args.timeout,
    )
    Handler.service = service
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"listening on http://{args.host}:{args.port}", flush=True)
    print(f"shim for ACE-Step at {service.base}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        # Ctrl-C is how this shim stops; closing the socket below is the only cleanup.
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
