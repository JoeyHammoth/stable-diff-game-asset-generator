# Motion Route (M4)

> **Status: the frames-to-sheet half is implemented as `src/sdga/motion.py` and the
> `tools/motion_sheet.py` command; the model half is open.** Issue
> [#26](https://github.com/JoeyHammoth/stable-diff-game-asset-generator/issues/26) stays open
> until a Wan 2.2 clip is generated on real hardware and its gates are recorded. Nothing here
> is a report of a live run.

## The two routes

A cycle (walk, idle, run) wants temporal consistency, so a video model is the natural source.
An attack or a special move wants an exact designed pose, so pose transfer is the natural
source. The project keeps both:

| Route | Source | Use it for |
|---|---|---|
| Pose transfer | One designed pose per frame | Attacks, specials, exact silhouettes |
| Video (Wan 2.2) | One anchor sprite, then a clip | Walk, idle, run cycles |

## What is implemented

`src/sdga/motion.py` turns a directory of numbered frames into one sheet. It is deterministic,
needs no GPU, and records what it inferred:

1. **Numerical frame order.** `v_10` follows `v_9`, not `v_2`. A name with no number is
   refused, because guessing the order of a clip is how an animation ends up reversed.
2. **One loop period.** The period is the first frame whose pixels agree with the first frame
   within a tolerance. A clip that never returns to its start is an error: a sheet cut from it
   would pop on every repeat.
3. **Foot-line stabilisation.** Each frame is shifted so its lowest opaque row sits on the
   median line, which keeps a character planted. A frame that draws nothing is left alone.
4. **One sheet.** Frames are pasted into the declared grid, so the existing palette, alpha, and
   frame gates apply unchanged.

`MotionResult.to_dict()` records the frame count, the period, the foot line, the grid, and the
sheet size, so a run can carry the inference instead of only the image.

## Run it by hand

`tools/motion_sheet.py` is the command-line caller. Point it at a directory of numbered PNG
frames or list the files, name the grid, and it writes the sheet and a JSON report:

```bash
python tools/motion_sheet.py --frames runs/walk/frames --columns 4 --rows 2 \
    --out walk.png --report walk.json
```

The report records the input frame count, the loop period, the foot line, the grid, the sheet
size, and where the sheet was written. Its keys are `input_frames`, `frames`, `period`,
`foot_line`, `columns`, `rows`, `sheet_size`, and `sheet`. `--tolerance` sets the loop match
tolerance (default 0.02).

The exit codes match the project contract: `0` means the sheet was written, `2` means a flag is
missing or invalid, and `3` means a frame cannot be used. For this tool, `3` is the unavailable
input case, the same class as `3` in the CLI contract; the reason is printed on standard error.
The frames it expects still come from the open half: no Wan 2.2 clip has been generated yet.

## What is still open

- A Wan 2.2 recipe family: requirements, model folders, output handling, and gates.
- A live run on real hardware. The full Wan + Krea chain is a 24 GB-class workflow. **Do not
  describe it as an 8 GB path** without measured evidence.
- A register row for the exact video checkpoint, reviewed from primary sources.
- Gates for loop continuity, frame count, dimensions, alpha, palette, and foot line, measured
  on a generated clip rather than on a fixture.

## Hardware note

The route is opt-in. A project that does not configure it keeps the pose recipes and the
deterministic postprocess chain, and CI keeps running without a GPU.
