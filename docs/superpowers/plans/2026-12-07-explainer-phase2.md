# Explainer phase 2: the animated explain layer

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Explain cues render as HTML animations on a transparent layer over the footage, in the `overlay`, `split` and `cutaway` layouts, with the Pillow cards kept as the fallback when the browser renderer is missing.

**Architecture:** `ve/explain_layer.py` times each cue on the cut timeline, places it clear of the face, and builds one transparent page from per-type templates driven by the existing `runtime.js`. `render.mjs` gains an `alpha` mode that writes PNG frames only where a cue is visible. `overlay.py` composites those frames under the captions (so `captions.mov` and the `cardqa` stills both include them), and `compose.py` moves the speaker into the top half during `split` cues.

**Tech Stack:** Python 3 stdlib + Pillow, Playwright/Chromium via `motion/render.mjs`, FFmpeg filter expressions, unittest.

**Spec:** `docs/superpowers/specs/2026-12-07-talking-head-explainer-design.md` (sections 4, 5, 5a, 6, 7; steps 4 and 5 of its order of work).

## Global Constraints

- Rendering stays deterministic: every frame comes from `setT(t)`.
- Output stays 1080×1920. Pages are 540×960 CSS px at device scale 2, as in the motion engine.
- No new dependency. Without the renderer (`motion.renderer_status()` non-empty), cues fall back to `explain.to_cards` and every layout becomes the card placement.
- Subtitles hide while `keyword`, `stat` or `counter` is on screen; the other types keep them and must not repeat the words spoken during their span (`ve build` refuses and names the cue).
- Existing plans without `explain` render exactly as before.

## Rulings against the spec (made here, recorded for the owner)

- **No separate `explain.mov`.** `overlay.py` already writes one ProRes 4444 layer frame by frame; it composites the explain PNG under the captions instead. Stacking order (cut → explain → captions) is unchanged, one encode is saved, and `cardqa` stills show the animations with no extra code. Cost if wrong: a second layer file is easy to split out later.
- **Explain frames render during `ve build`**, after `facesafe`, because placement needs the face boxes and the build stills need the frames.

## Review Focus

1. Two cues whose spans overlap: the earlier one ends 0.05 s before the next starts (one cue at a time).
2. A clip with no face found: overlay cues use the default caption zone, and split crops use y 300.
3. A cue at the very start (t0 = 0) or ending after the last word: frame ranges are clamped to the cut length.
4. An `image` cue whose `src` is missing: `ve build` fails with the path in the message, before rendering.
5. A plan with `cards: "glass"` plus `explain`: the glass flag stays and the cues still render.

---

### Task 1: Timing, placement and the text-layer check

**Files:** Create `skills/video-editor/ve/explain_layer.py`; Test `tests/test_explain_layer.py`.

**Interfaces — Produces:**
- `HOLD = {"keyword": 1.5, "stat": 2.5, "counter": 2.5}`; other types hold 2.5 s, `list`/`flow` until 1.5 s after the last item.
- `DEFAULT_LAYOUT`: `keyword`/`counter`/`stat` → `overlay`; `list`/`flow`/`compare`/`icons`/`image` → `split`.
- `CAPTION_TYPES = ("keyword", "stat", "counter")`.
- `time_cues(cues, words) -> list[dict]`: copies each cue with `t0`, `t1`, `layout`, and `t` on each entry of `items`/`steps` (own `at`, else staggered `motion_scenes.STAGGER` from `t0`). Overlaps trimmed to `next.t0 - 0.05`. Raises `PlanError` for a text-layer conflict: `explain 2 (list) repeats the words said at that moment: clean, fan.`
- `place(timed, faces, caption_y) -> list[dict]`: `faces[i]` is `[top, chin]` in 1920-px space or `None`. Overlay cues of `CAPTION_TYPES` centre on `caption_y`, other overlay cues on `caption_y - 330`; either moves below the chin (`chin + 200`) or above the head (`max(330, top - 200)`) when its 300-px band touches the face. Split cues get `crop_y = clamp((top + chin) / 2 - 480, 0, 960)`, or 300 with no face.
- `caption_edits(timed, chunks, words) -> dict`: returns `chunks` with `hide` extended by caption-type spans and `ys` set to 880 for lines overlapping a split cue.
- `frame_ranges(timed, fps, total) -> list[tuple[int, int]]`: merged `[floor(t0*fps), ceil(t1*fps)+1)` clamped to `total`.
- `split_filters(timed, fps_expr="t") -> tuple[list[str], str]`: FFmpeg filter lines that take `[0:v]` and output the label returned (`"0:v"` and `[]` when there is no split cue). Per split cue: crop 1080×960 at `crop_y`, overlay at `y = crop_y*(1-F)` where `F = min(1-pow(1-clip((t-A)/0.3,0,1),3), 1-pow(1-clip((B-t)/0.3,0,1),2))`, `enable='between(t,A,B)'`, `eval=frame`.

- [ ] Write tests for each function (exact values above), run, see them fail.
- [ ] Implement; run `cd ~/video-editor-skills && ~/.cache/video-editor/venv/bin/python -m unittest tests.test_explain_layer -v` → all pass.
- [ ] Commit `Add explain cue timing, placement and split filters`.

### Task 2: Templates, page and alpha rendering

**Files:** Create `skills/video-editor/motion/explain.css`, `skills/video-editor/motion/explain/{keyword,stat,counter,list,flow,compare,icons,image}.html`; Modify `motion/runtime.js` (kinds `panel` and `cover`), `motion/render.mjs` (mode `alpha`), `ve/explain_layer.py`; Test `tests/test_explain_layer.py`.

**Interfaces — Produces:**
- `build_page(placed, accent, base_dir) -> str`: one transparent page; each cue a `<section class="sc" data-tr="none" data-t0 data-t1>` holding its layout wrapper (`.xo` at the cue's y, `.xsplit` bottom panel with `data-in="panel"`, `.xcut` full frame with `data-in="cover"`) and the type's content, every item with `data-out` 0.2 s before the cue ends (0.3 s for the panel). `image` resolves `src` against `base_dir` and raises `PlanError("explain N: image not found: PATH")`.
- `render_frames(page_path, out_dir, ranges, fps, chunk) -> None`: runs `render.mjs alpha PAGE OUT a-z,... FPS` per chunk of at most `chunk` frames; frames are `%05d.png`.
- `render.mjs alpha`: PNG screenshots with `omitBackground: true`.
- `runtime.js`: `panel` slides up 480 px (ease-out) and, after `data-out`, back down over 0.3 s; `cover` fades and settles from 1.04 scale.

- [ ] Page tests: every type renders; `data-t0`/`data-t1` match; split cue has the panel; counter carries `data-count`/`data-from`; missing image raises. Run, fail, implement, pass.
- [ ] Render test under `VE_RUN_RENDER_TESTS=1`: a keyword cue renders frame 15 with transparent corners and opaque pixels in the middle.
- [ ] Commit `Render explain cues as transparent HTML frames`.

### Task 3: Wire it into build, overlay and compose

**Files:** Modify `ve/pipeline.py`, `scripts/facesafe.py`, `scripts/overlay.py`, `scripts/compose.py`; Test `tests/test_pipeline.py`, `tests/test_render_scripts.py`.

- `pipeline.execute` records `plan["_dir"]` (the plan's folder) for image paths.
- Build: `time_cues` always runs (so the text-layer check also guards the card fallback). With the renderer ready: write `explain.json`, run the `facesafe` command (it now also writes `faces` per cue into `explain.json`), then `place`, `caption_edits`, `build_page`, `render_frames` into `WORK/explain/frames` (cleared first). Without it: today's card path plus the warning `The browser renderer isn't installed, so explain cues render as cards (ve motion setup adds the animations).`
- `overlay.py`: when `WORK/explain/frames/NNNNN.png` exists for frame `round(t*FPS)`, composite it first, under cards and captions.
- `compose.py`: prefix `split_filters(explain.json)` before the caption overlay.

- [ ] Tests: build with a stub renderer writes `explain.json`, hides captions for a keyword span, and calls the renderer with the merged ranges; build with no renderer keeps the cards and prints the warning; overlay composites a frame PNG; compose filter graph contains the crop and overlay for a split cue. Run, fail, implement, pass, then the whole suite.
- [ ] Commit `Composite the explain layer over the footage`.

### Task 4: Docs and a real render

- [ ] `formats/explainer.md` (layouts, cutaway rule, no "cards for now" line), SKILL.md one line on `ve motion setup` for animations, CHANGELOG entry.
- [ ] Real run: record a short synthetic clip with `ffmpeg` (testsrc + `say` voice), transcribe, cut, build with three cues (keyword overlay, list split, stat cutaway), render, look at stills.
- [ ] Full suite green; commit `Document the animated explain layer`.
