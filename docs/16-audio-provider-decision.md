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
