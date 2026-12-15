# Audio Provider Decision (M5)

> **Status: proposed, client implemented.** Issue
> [#27](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/27) stays open
> until a provider is run against a real server and its gates are recorded. Nothing here is a
> report of a live run.
>
> The GPU-free half is in place: `[audio] bed = "ace-step"` builds an `AceStepBackend` that
> follows the same `/health` + `/generate` contract as the MusicGen client and never imports
> torch, and `sdga publish` refuses a MusicGen pack unless it is a prototype. The tests are in
> `tests/test_audio_provider.py`. `tools/ace_step_server.py` is the reference shim that serves
> that contract from an ACE-Step 1.5 API server (`acestep-api`), also without importing torch.
> The shim was tested against a stub upstream, not real weights.

## The problem

The shipping example still reaches for MusicGen, whose released weights are
CC-BY-NC-4.0. The
[register](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/blob/main/model-register.yaml)
marks that row `prohibited` for model,
output and training use, so a pack built on it cannot ship. The offline synth exists and is
adequate for SFX and for the authored leitmotif, which means the choice is narrower than "replace
the audio stack": it is "which model may supply the texture behind a tune we already wrote".

## The candidates

Both rows are already in `model-register.yaml` with primary-source evidence; this page does not
re-derive their terms.

| | ACE-Step 1.5 | Stable Audio 3 (Small, Small-SFX) |
|---|---|---|
| Licence | MIT | Stability AI Community License |
| Model use | allowed | capped at US$1M annual revenue |
| Output use | allowed | capped at US$1M annual revenue |
| Training use | allowed | restricted |
| Register status | recommended | recommended |
| Fits | full-song beds, covers, repaint, reference audio | short beds and on-device SFX |

## Proposed decision

1. **ACE-Step 1.5 is the provider for a shipped music bed.** No revenue cap and no output
   restriction is the cheapest thing to explain in a pack's `LICENSES.md`.
2. **The authored leitmotif stays the tune.** The model supplies texture and harmony under it at
   fixed gain, the same rule the MusicGen prototype already follows. A bed that invents a second
   melody fails review even if it sounds good.
3. **The offline synth stays the default and the CI path.** It needs no server, no weights and no
   GPU, so a gate regression is never hidden behind a model.
4. **MusicGen stays prototype-only.** Removing its row would erase the reason the project moved;
   keeping it `prohibited` is what makes the refusal testable.
5. **Stable Audio 3 Small-SFX is the fallback for sound effects**, and only for that. If the
   project ever needs model-generated SFX, the cap belongs in the pack's licence notes.

## What the decision changes

- One provider client behind the existing audio seam, following the `/health` + `/generate`
  boundary, with no `torch` import (the same rule as the image backend). The reference shim is
  `tools/ace_step_server.py`: it turns the ACE-Step 1.5 API server's job flow into that
  contract.
- A checked-in audio profile under `profiles/`, whose recipes name the provider and the checkpoint.
- The pack's `LICENSES.md` gains the resolved row: licence name, cap, and obligations.
- A fake rehearsal baseline, so the profile's gates are compared in CI with no GPU.

## How the decision is accepted

- [x] A provider client follows the boundary and never imports `torch`.
- [x] `bed = "musicgen"` is refused for a shipping pack unless `--prototype` is set.
- [ ] ACE-Step 1.5 is selected, and the exact checkpoint and licence URL are registered.
- [ ] The authored leitmotif is mixed at fixed gain under the generated bed.
- [ ] `beat_alignment` and `audio_loop_seam` pass on generated beds, not only on the synth.
- [ ] A fake rehearsal records the profile's gate values as its baseline.

## Check the shim by hand

This is the one-session check for issue #27 on a machine with a GPU. It needs ACE-Step 1.5
installed with its API server, Python 3.11 or newer for the shim, and a project with at least
one `music_track` asset (for example `examples/`). It has not been run against real weights
yet: the shim tests use a stub ACE-Step server.

1. Start the ACE-Step API server. The first start downloads the model weights.

   ```bash
   uv run acestep-api --host 127.0.0.1 --port 8001    # or: python acestep/api_server.py
   ```

2. Start the shim in a second terminal. Keep both terminals open. `--url` is the ACE-Step
   address; `--port` defaults to 8765. Add `--api-key` (or set `ACESTEP_API_KEY`) when the
   server needs a bearer token. Use `--sample-rate` only when ACE-Step does not write at
   48 kHz.

   ```bash
   python tools/ace_step_server.py --url http://127.0.0.1:8001 --port 8765
   ```

3. Check that the shim sees ACE-Step.

   ```bash
   curl http://127.0.0.1:8765/health
   ```

   The answer is `{"model": "ace-step-1-5", "sample_rate": 48000}` (or the rate passed to
   `--sample-rate`). A `503` answer means ACE-Step is not reachable at `--url`; fix that
   before you go on.

4. Ask the shim for one bed without sdga.

   ```bash
   curl -X POST http://127.0.0.1:8765/generate \
       -H "Content-Type: application/json" \
       -d '{"prompt": "soft ambient game bed, no lead melody", "negative_prompt": "lead melody, vocals", "duration_s": 8, "sample_rate": 48000, "seed": 1}' \
       --output bed.wav
   ```

   `bed.wav` must be a WAV file of about 8 seconds. A `409` answer means the `sample_rate` in
   the request differs from the rate in `/health`. A `502` answer names what ACE-Step failed
   on.

5. Point a project at the shim. In its `sdga.toml`, keep `[audio] kind = "synth"` and its
   `sample_rate`, and change only the bed.

   ```toml
   [audio]
   bed = "ace-step"
   bed_url = "http://127.0.0.1:8765"
   ```

6. Check that `sdga doctor` sees the bed.

   ```bash
   sdga doctor --project <dir>
   ```

   The `audio:bed` row must pass, name `ace-step ace-step-1-5`, and leave no
   `audio:bed:service` row.

7. Generate the music assets with no cache. Use `<dir>` where the eight `music/*` ids from
   `examples/assets/audio.yaml` exist, or the `music_track` ids of your own project.

   ```bash
   sdga run --project <dir> --no-cache \
       --asset music/title --asset music/town --asset music/forest --asset music/snow \
       --asset music/desert --asset music/swamp --asset music/cave --asset music/combat
   ```

8. Read the gates in the newest `runs/<id>/run.json`. For each `music/*` job, the `gates` list
   must hold `beat_alignment`, `audio_loop_seam`, `audio_peak`, and `audio_clip`, each with
   `"status": "pass"`. The job's `bed.kind` must be `"ace-step"`. The melody stays at the
   project `sample_rate`; only the bed is resampled from ACE-Step's rate.

Attach the run id, the gate rows, and the pack to issue #27. Record the ACE-Step version, the
checkpoint name, and the command that answered.

## What would reverse it

- A live run where the generated bed does not hold the authored loop period after processing.
- The project's annual revenue crossing US$1M while Stable Audio 3 is the only provider that
  fits a requirement. That is a re-decision, not a silent switch of provider.
- ACE-Step shipping a checkpoint whose terms differ from the repository licence. The register
  names the weights, not the project.

## Open questions for the owner

1. Music only, or music and SFX from one provider?
2. May a generated bed add harmony the leitmotif does not contain, or is the bed a texture layer
   only?
3. Are vocals ever acceptable in a pack, and does the licence record that?
