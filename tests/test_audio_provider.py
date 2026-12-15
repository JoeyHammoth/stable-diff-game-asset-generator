"""The shipping audio provider (M5, issue #27).

ACE-Step 1.5 is the commercial-safe bed provider: MIT weights, the same `/health` +
`/generate` contract as the MusicGen client, and no torch import. These tests pin the client
and the refusal that keeps a non-commercial MusicGen bed out of a shipping pack.

The live half stays open: eight tracks from one leitmotif through a real ACE-Step service is
what closes #27, and that needs a GPU runner or a hosted account.
"""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from test_p4_bed import RATE, _BedServer, _project

from sdga.audio import (
    AceStepBackend,
    BedRequest,
    NoBedBackend,
    build_audio_backend,
    build_bed_backend,
    read_wav,
)
from sdga.backends import FakeBackend
from sdga.config import load_config
from sdga.errors import BackendError, SdgaError
from sdga.pack import publish
from sdga.pack.publish import refuse_noncommercial_bed
from sdga.pipeline import execute_run
from sdga.pipeline.run import execute_audio_job
from sdga.planning import build_plan
from sdga.specs import load_specs


@pytest.fixture
def bed_server():
    """The same stub service the MusicGen tests use: one contract, two providers."""
    _BedServer.payloads = []
    _BedServer.mode = "wav"
    _BedServer.native_rate = RATE
    server = ThreadingHTTPServer(("127.0.0.1", 0), _BedServer)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", _BedServer
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_ace_step_is_a_known_bed_backend():
    backend = build_bed_backend(
        "ace-step", url="http://127.0.0.1:9", sample_rate=RATE, timeout_s=1.0
    )

    assert isinstance(backend, AceStepBackend)
    assert backend.kind == "ace-step"
    # The name in a message is the provider's, so a missing service does not blame MusicGen.
    assert backend.service == "ACE-Step"


def test_the_ace_step_client_posts_the_bed_request(tmp_path: Path, bed_server):
    url, handler = bed_server
    backend = AceStepBackend(url=url, sample_rate=RATE)

    target = backend.generate(
        BedRequest(
            prompt="ambient bed, no lead",
            negative="lead melody",
            duration_s=1.0,
            seed=3,
            sample_rate=RATE,
        ),
        tmp_path / "bed.wav",
    )

    payload = handler.payloads[0]
    assert payload["prompt"] == "ambient bed, no lead"
    assert payload["negative_prompt"] == "lead melody"
    assert payload["seed"] == 3
    audio = read_wav(target)
    assert audio.sample_rate == RATE
    assert audio.duration_s == pytest.approx(1.0, abs=1e-3)


def test_a_missing_ace_step_service_names_its_own_provider():
    profile = AceStepBackend(url="http://127.0.0.1:9", sample_rate=RATE).probe()

    assert not profile.ok
    gap = profile.gaps[0]
    assert "ACE-Step" in gap.detail
    assert "ACE-Step" in (gap.remedy or "")


def test_the_config_accepts_an_ace_step_bed(tmp_path: Path):
    root = _project(tmp_path, "ace-step", "http://127.0.0.1:9")

    assert load_config(root).audio.bed == "ace-step"


def test_a_musicgen_bed_is_refused_for_a_shipping_pack(tmp_path: Path):
    config = load_config(_project(tmp_path, "musicgen", "http://127.0.0.1:9"))

    with pytest.raises(SdgaError, match="non-commercial"):
        refuse_noncommercial_bed(config, [{"kind": "music_track"}], prototype=False)

    # A prototype pack is the one way that output may leave the project.
    refuse_noncommercial_bed(config, [{"kind": "music_track"}], prototype=True)
    # No audio in the run means the bed was never used, so the pack is not refused for it.
    refuse_noncommercial_bed(config, [{"kind": "terrain_tile"}], prototype=False)


def test_publish_refuses_a_musicgen_pack_without_the_prototype_flag(tmp_path: Path, bed_server):
    url, _handler = bed_server
    root = _project(tmp_path, "musicgen", url)
    config = load_config(root)
    outcome = execute_run(config, FakeBackend(), emit=lambda _m: None)
    assert outcome.status == "complete"

    with pytest.raises(SdgaError, match="non-commercial"):
        publish(config, outcome.run_dir, allow_unreviewed=True)


def test_both_missing_bed_remedies_name_ace_step(tmp_path: Path):
    with pytest.raises(BackendError) as disabled:
        NoBedBackend(sample_rate=RATE).generate(
            BedRequest(prompt="p", negative="n", duration_s=1.0, seed=1, sample_rate=RATE),
            tmp_path / "bed.wav",
        )
    assert "ace-step" in (disabled.value.remedy or "")

    root = _project(tmp_path, "texture")
    config = load_config(root)
    specs = load_specs(config)
    request = build_plan(config, specs).requests[0]
    audio = build_audio_backend(
        config.audio.kind,
        sample_rate=config.audio.sample_rate,
        soundfont=config.audio.soundfont,
        root=config.root,
    )
    job = execute_audio_job(
        config, audio, None, request, specs[0], root / "runs" / "bed-missing"
    )
    assert job["status"] == "failed"
    assert "ace-step" in job["error"]["remedy"]
