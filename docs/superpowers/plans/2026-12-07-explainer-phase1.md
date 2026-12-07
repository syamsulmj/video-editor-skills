# Explainer Phase 1 Implementation Plan (script, teleprompter, script match, lite fallback)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A person can get a script with hooks and animation cues, read it from a local teleprompter, record it, and get an edited explainer video with subtitles and word-timed cards, on any machine including lite/VPS.

**Architecture:** `explain` cues are a new edit-plan field validated in `ve/explain.py`. `ve/script.py` loads and checks `script.json` and turns a recording into an edit plan, reusing the take picker from `ve/voiceover.py`. Until phase 2 adds the HTML animation layer, the build stage maps every `explain` cue onto an existing Pillow card. `ve/prompter.py` serves a read-only teleprompter page with the standard library.

**Tech Stack:** Python 3.11+ standard library (`http.server`, `json`, `unittest`), the existing `ve` package. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-07-talking-head-explainer-design.md`. This plan covers design steps 1, 2 and 3, plus the `formats/explainer.*` part of step 6, which the existing format tests require. Steps 4 and 5 (the HTML animation layer, `split` and `cutaway`) get their own plan.

**Run everything from:** `~/video-editor-skills`, with `PY=~/.cache/video-editor/venv/bin/python`. Single test module: `$PY -m unittest tests.test_<name> -v`. Full suite: `$PY -m unittest discover -s tests -t .` (today: `Ran 205 tests … OK (skipped=11)`).

## Global Constraints

- No new dependency. Teleprompter uses `http.server` only.
- Teleprompter binds `127.0.0.1` by default. `--lan` binds `0.0.0.0` and prints a warning that anyone on the network can read the script. The page is read-only (GET only).
- Reading pace default **150 words per minute**, read from a `"wpm"` key in `languages/<code>.json`, falling back to 150 when absent.
- Explain cue types and their required fields (exact):
  `keyword: text` · `counter: from, to` · `list: items` · `compare: before, after` · `flow: steps` · `stat: value, label` · `icons: items` · `image: src`. Every cue also requires `at` (a quote). Optional: `until` (quote), `layout` ∈ `overlay | split | cutaway`, `counter.unit`, `list.title`, `image.caption`.
- `list.items` and `flow.steps` are lists of `{"text": str, "at"?: quote}`; `icons.items` is a list of `{"icon": str, "label": str}`.
- `explain` is a new plan field **next to** `cards`; plans without it behave exactly as today.
- One text layer: `list`, `flow`, `compare`, `icons`, `image` must not show content words spoken in their own script line (same word rules as `motion_scenes.content_words`). `keyword`, `stat`, `counter` are exempt (subtitles hide under them).
- The script never invents facts; the playbook says so (copy rule in Task 2).
- Repo conventions: unittest, CHANGELOG entry under `## Unreleased`, SKILL.md stays short, no AI attribution in commits.

## Review Focus

1. **A script line that was never recorded** → `script match` still writes a plan from the other lines and prints `Not found in the recording: line N "…"`; if *no* line is found it raises `PlanError`. (Task 3 tests.)
2. **A line read twice where the second take is cleaner** → the plan keeps the second take, via `nth`. (Task 3 test with a retake fixture.)
3. **A cue whose `at` quote isn't in its own line** → `ve script check` refuses it naming the line, instead of failing later at build. (Task 2 test.)
4. **A non-English script** (Malay) whose language file has no `wpm` → duration falls back to 150 wpm, and matching uses `glossary.norm` like the voiceover flow. (Task 2 and 3 tests.)
5. **Teleprompter port already in use, or the script edited while it runs** → a one-line error from the CLI (OSError is already caught in `cli.main`), and a page reload shows the edited lines because the file is re-read per request. (Task 5 tests.)

---

### Task 1: `explain` cues in the edit plan, and the `explainer` format

**Files:**
- Create: `skills/video-editor/ve/explain.py`
- Modify: `skills/video-editor/ve/plan.py` (`FORMATS`, `validate`)
- Create: `skills/video-editor/formats/explainer.json`, `skills/video-editor/formats/explainer.md`
- Create: `skills/video-editor/examples/explainer/plan.json`, `skills/video-editor/examples/explainer/transcript_words.json`
- Test: `tests/test_explain.py`

**Interfaces:**
- Produces: `explain.TYPES: dict[str, list[str]]` (type → required fields, from Global Constraints), `explain.LAYOUTS = ("overlay", "split", "cutaway")`, `explain.validate_cue(cue: dict, label: str) -> list[str]`, `explain.to_cards(cues: list[dict]) -> tuple[list[dict], list[str]]` (Task 4 uses it), `explain.shown_text(cue: dict) -> str` (Task 2 uses it).
- `plan.FORMATS` gains `"explainer"`; `plan.validate` reports `explain` errors.

- [ ] **Step 1: Write the failing tests** in `tests/test_explain.py`:
  - `test_valid_cue_has_no_errors`: `validate_cue({"type": "counter", "at": "forty-seven", "from": 47, "to": 0}, "cue 1") == []`.
  - `test_unknown_type_and_missing_fields`: unknown `type` → one error containing `Unknown explain type`; `{"type": "compare", "at": "x", "before": "a"}` → error containing `missing after`; a cue without `at` → error containing `needs an at quote`.
  - `test_bad_layout`: `layout: "pip"` → error containing `layout must be one of overlay, split, cutaway`.
  - `test_plan_validates_explain`: `plan.validate({...minimal valid plan..., "explain": [{"type": "keyword"}]})` contains an error mentioning `explain 1`; and `"explain": "x"` → `explain must be a list.`
  - `test_shown_text`: `shown_text({"type": "list", "title": "Fixes", "items": [{"text": "Clean fan"}, {"text": "New paste"}]}) == "Fixes Clean fan New paste"`; for `icons` it joins labels; for `compare` before + after; for `image` the caption or `""`.
  - `test_to_cards_mapping` (exact expected cards):
    - `keyword {"text": "Zero"}` → `{"type": "headline", "at": q, "lines": ["Zero"]}`
    - `stat {"value": "3x", "label": "faster"}` → `{"type": "headline", "at": q, "lines": ["**3x**", "faster"]}`
    - `counter {"from": 47, "to": 0, "unit": " unread"}` → `{"type": "pill", "at": q, "text": "0 unread"}`
    - `list {"title": "Fixes", "items": [{"text": "Clean fan", "at": "fan"}]}` → `{"type": "checklist", "at": q, "title": "Fixes", "rows": [{"icon": "1", "name": "Clean fan", "at": "fan"}]}` (no title → `""`)
    - `flow {"steps": [...]}` → same shape as list, title `""`
    - `compare {"before": "RM 90", "after": "RM 60"}` → `{"type": "strike", "at": q, "from": "RM 90", "to": "RM 60"}`
    - `icons {"items": [{"icon": "📦", "label": "Stock"}]}` → `{"type": "tiles", "at": q, "title": "", "items": [{"icon": "📦", "name": "Stock"}]}`
    - `until` is copied when present; `layout` is dropped.
    - `image` → no card, and warning `image cue at "q" needs the animation renderer; skipped.`
- [ ] **Step 2: Run** `$PY -m unittest tests.test_explain -v` → FAIL (`No module named 've.explain'`).
- [ ] **Step 3: Implement `ve/explain.py`** with the interfaces above, and in `plan.py`: add `"explainer"` to `FORMATS`; in `validate`, if `"explain"` present it must be a list, and each cue's errors come from `explain.validate_cue(cue, f"explain {i}")`.
- [ ] **Step 4: Add the format and its example.**
  - `formats/explainer.json`: `{"name": "explainer", "summary": "Explaining or teaching to camera, with animations", "cut_mode": "word", "hook": "spoken", "caption_style": "subtitle", "cards": ["headline", "pill", "checklist", "strike", "tiles"], "zoom": true, "sfx_density": "low", "grade": true}`
  - `formats/explainer.md`: same section headings as `talking-head.md` (Opening, Cuts and pacing, Captions and cards), plus "Explain cues": use the cue types above; something new on screen every 4 to 6 seconds without crowding; layout defaults (keyword/counter/stat → overlay, list/flow/compare → split, cutaway at most once per 20 s); one text layer rule; on lite or before phase 2 cues render as cards.
  - `examples/explainer/`: a ~20-word `transcript_words.json` (`[[start, end, "word"], …]`, same shape as `examples/talking-head/`) of a short laptop-repair explanation that contains "forty-seven" and a list of two fixes; `plan.json` with `format: explainer`, one `keep`, `captions: {"key": []}`, `cards: []`, and an `explain` list with one `counter` and one `list`.
- [ ] **Step 5: Run** `$PY -m unittest tests.test_explain tests.test_formats -v` → PASS (test_formats now iterates `explainer` too).
- [ ] **Step 6: Commit** `git add -A skills/video-editor/ve/explain.py skills/video-editor/ve/plan.py skills/video-editor/formats/explainer.* skills/video-editor/examples/explainer tests/test_explain.py && git commit -m "Add explain cues to edit plans and the explainer format"`

### Task 2: `script.json`, `ve script check`, and the script playbook

**Files:**
- Create: `skills/video-editor/ve/script.py`
- Modify: `skills/video-editor/ve/cli.py` (register `script`), `skills/video-editor/languages/en.json` and `ms.json` (add `"wpm": 150`)
- Create: `docs/script-playbook.md`
- Test: `tests/test_script.py`

**Interfaces:**
- Consumes: `explain.validate_cue`, `explain.shown_text`, `plan.PlanError`, `motion_scenes.content_words`, `lang.load_language`.
- Produces: `script.wpm_for(language: dict) -> int` (the `wpm` key or `DEFAULT_WPM`), `script.load_script(path: Path) -> dict` (raises `PlanError` listing every problem), `script.validate(script: dict) -> list[str]`, `script.spoken_lines(script: dict) -> list[str]` (chosen hook text first, then each line's `say`, `*` markup removed), `script.estimate(script: dict, wpm: int = 150) -> dict` returning `{"lines": [seconds per spoken line, 1 decimal], "total": seconds 1 decimal}` where seconds = words / wpm × 60, `script.DEFAULT_WPM = 150`.
- `script.json` shape (exact): `version` (1), `format` (`"explainer"`), `language`, `platform`, `hooks` (non-empty object of id → text), `hook` (a key of `hooks`), `lines` (non-empty list of `{"say": str, "explain"?: cue}`).

- [ ] **Step 1: Write the failing tests** in `tests/test_script.py` (write fixtures to a temp dir):
  - `test_valid_script_loads` with the example from the spec (two hooks, two lines, one counter cue).
  - `test_hook_must_name_a_hook`: `hook: "c"` → error containing `hook must be one of a, b`.
  - `test_cue_quote_must_be_in_its_line`: cue `at: "ninety"` on a line that doesn't say it → error `line 1: explain at quote "ninety" is not in this line.` (quote check uses `phrases.normalise` on both sides; item/step `at` quotes are checked the same way).
  - `test_one_text_layer`: a `list` cue whose item text "Clean the fan" sits on a line that says "first we clean the fan" → error containing `line 1: the list cue repeats` and `clean`, `fan`; the same text in a `keyword` cue → no error.
  - `test_estimate`: 150 wpm, lines of 15 and 30 words plus a 10-word hook → `{"lines": [4.0, 6.0, 12.0], "total": 22.0}`.
  - `test_language_without_wpm_falls_back`: with a language dict lacking `wpm`, the CLI path uses 150 (call `script.wpm_for({"code": "ms"}) == 150` — add `script.wpm_for(language: dict) -> int`).
  - `test_cli_check`: `cli.main(["script", "check", path])` returns 0 and prints `Total: 22.0 s`; on an invalid file returns 1.
- [ ] **Step 2: Run** `$PY -m unittest tests.test_script -v` → FAIL (`No module named 've.script'`).
- [ ] **Step 3: Implement** `ve/script.py` and register `script` in `cli.py` with subcommands `check FILE` (prints `N. <seconds> s  <first 8 words>` per spoken line and `Total: <s> s`) and `match` (Task 3). Add `"wpm": 150` to both language files.
- [ ] **Step 4: Write `docs/script-playbook.md`**: hook patterns (question, bold claim, "you're doing X wrong", number-led, before/after) with one example each; structure (hook within 3 seconds, the promise, 2–4 points, payoff, optional call to action only when asked); lengths per platform (TikTok/Reels/Shorts: 30–60 s typical, up to the platform limits in `docs/platform-sources.md`); duration from `ve script check`; this rule verbatim: **"Use only facts, numbers and claims the person gave you. When a point needs a fact you don't have, ask for it or leave a `[fill in: …]` placeholder; never invent one."**; how to write cues (types and the one-text-layer rule); write in the user's language.
- [ ] **Step 5: Run** `$PY -m unittest tests.test_script -v` → PASS.
- [ ] **Step 6: Commit** `git add skills/video-editor/ve/script.py skills/video-editor/ve/cli.py skills/video-editor/languages docs/script-playbook.md tests/test_script.py && git commit -m "Add script.json, ve script check and the script playbook"`

### Task 3: `ve script match`: from a recording to an edit plan

**Files:**
- Modify: `skills/video-editor/ve/script.py`, `skills/video-editor/ve/cli.py`
- Test: `tests/test_script_match.py`

**Interfaces:**
- Consumes: `voiceover.find_takes(line_text, words: list[dict{"w","start","end"}])`, `voiceover.choose(takes)`, `phrases.find(words, quote, after, nth)`, `lang.read_transcript(path) -> list[(start, end, word)]`.
- Produces: `script.match(script: dict, words: list[tuple[float, float, str]]) -> tuple[dict, list[str]]` returning (edit plan, warnings). `ve script match FILE --work WORK [--out PATH]` reads `WORK/transcript.json`, writes the plan to `--out` or `WORK/plan.json`, prints each warning to stderr and the plan path to stdout.

Algorithm the tests pin (not left to the implementer):
1. Convert words to dicts for `find_takes`. Walk `spoken_lines(script)` in order with a cursor (seconds, starting at 0.0).
2. For each line take `choose(find_takes(text, words))` among takes whose `start >= cursor`; none → warning `Not found in the recording: line N "<first 8 words>"` and continue.
3. Quote what Whisper **heard**, not the script: if the take has ≤ 3 words, `{"say": heard}`; else `{"from": first 3 heard words, "to": last 3 heard words}`. Set `nth` = the k for which `phrases.find(words, from_quote, cursor, k)` first starts at the take's first word; omit `nth` when k is 1. Advance the cursor to the take's end.
4. Copy each found line's `explain` cue into `plan["explain"]` in order (cues of missing lines are dropped with the line).
5. Plan: `{"version": 1, "format": "explainer", "platform": script["platform"], "language": script["language"], "keep": [...], "captions": {"key": []}, "cards": [], "explain": [...]}`. No `keep` entries at all → raise `PlanError("None of the script was found in the recording.")`.

- [ ] **Step 1: Write the failing tests** in `tests/test_script_match.py` with hand-built word lists:
  - `test_clean_read_keeps_every_line_in_order`: hook + 2 lines read once → 3 keep entries, `plan.resolve_cuts(plan, words)` succeeds, `explain` has the line's cue.
  - `test_retake_keeps_the_cleaner_one`: line 1 read with "um" in the middle, then read cleanly → keep entry has `"nth": 2` and `resolve_cuts` range starts at the second take's start time.
  - `test_missing_line_warns_and_continues`: line 2 never said → 2 keep entries, one warning starting `Not found in the recording: line 3`, line 2's cue absent.
  - `test_nothing_found_raises`: unrelated words → `PlanError`.
  - `test_whisper_wording_is_quoted`: script line "we cut replies from forty seven to zero", words heard "we cut replies from 47 to zero" → the line is found (`find_takes` scores it 0.81 today) and the entry is `{"from": "we cut replies", "to": "47 to zero"}`, quoting the heard `47`.
  - `test_cli_match_writes_plan`: temp work dir with `transcript.json` (`{"duration": d, "chunks": [{"words": [{"w","start","end"}, …]}]}`) → `cli.main(["script", "match", script_path, "--work", work])` returns 0 and `work/plan.json` loads with `plan.load_plan`.
- [ ] **Step 2: Run** `$PY -m unittest tests.test_script_match -v` → FAIL (`module 've.script' has no attribute 'match'`).
- [ ] **Step 3: Implement** `script.match` and the `match` subcommand per the algorithm above.
- [ ] **Step 4: Run** `$PY -m unittest tests.test_script_match tests.test_script -v` → PASS.
- [ ] **Step 5: Commit** `git add skills/video-editor/ve/script.py skills/video-editor/ve/cli.py tests/test_script_match.py && git commit -m "Add ve script match: keep the best take of each script line"`

### Task 4: Lite fallback: explain cues become cards at build time

**Files:**
- Modify: `skills/video-editor/ve/pipeline.py` (build stage, where `cards = … plan.get("cards", [])`)
- Test: `tests/test_pipeline.py` (add a test next to the existing build-stage tests)

**Interfaces:**
- Consumes: `explain.to_cards(cues)`.
- Behaviour: in the build stage, unless `settings["cards"] == "none"`, cards become `plan cards + to_cards(plan explain)[0]`, sorted by nothing extra (`build_scenes` already sorts by `t0`); each warning is printed to stderr. Phase 2 will route cues to the HTML layer when the renderer is installed; until then this mapping always applies.

- [ ] **Step 1: Write the failing test** `test_build_turns_explain_cues_into_cards`: run the build stage on the `examples/explainer` plan with its words as `words_cut.json` (follow how existing pipeline tests set up a work dir and stub the `facesafe` command) and assert `scenes.json` contains a `pill` with text `"0"` (the example counter goes 47 → 0 with no unit) and a `checklist` with two rows; with `cards: "none"` in settings, neither appears.
- [ ] **Step 2: Run** `$PY -m unittest tests.test_pipeline -v` → the new test FAILS.
- [ ] **Step 3: Implement** the merge in `pipeline._stage` build branch.
- [ ] **Step 4: Run** `$PY -m unittest tests.test_pipeline tests.test_formats -v` → PASS.
- [ ] **Step 5: Commit** `git add skills/video-editor/ve/pipeline.py tests/test_pipeline.py && git commit -m "Render explain cues as cards until the animation layer lands"`

### Task 5: `ve prompter`: the teleprompter

**Files:**
- Create: `skills/video-editor/ve/prompter.py`
- Modify: `skills/video-editor/ve/cli.py` (register `prompter`)
- Test: `tests/test_prompter.py`

**Interfaces:**
- Consumes: `script.load_script`, `script.spoken_lines`.
- Produces: `prompter.page_html() -> str` (static page; fetches `/lines` and renders), `prompter.make_server(script_path: Path, lan: bool = False, port: int = 8765) -> http.server.ThreadingHTTPServer`, `prompter.lan_address() -> str | None` (the machine's LAN IP via a UDP socket "connect" to `192.0.2.1`, no packet sent; `None` on failure).
- Routes: `GET /` → the page; `GET /lines` → `{"lines": spoken_lines(load_script(path))}` re-read on every request; any other method → 405; unknown path → 404. A script that fails to load returns 500 with the `PlanError` text so the page can show it.
- Page behaviour (builder styles it): one line large and centred, the next line dimmed below; Space, →, ↓, click or tap = next; ←, ↑ = previous; `+`/`-` text size; `m` mirror; progress `line N of M`; cue fields never shown (they never reach `/lines`).
- CLI: `ve prompter FILE [--port 8765] [--lan]`. Prints `Teleprompter: http://127.0.0.1:<port>` (and with `--lan`, `On your phone (same Wi-Fi): http://<lan_address>:<port>` plus `Anyone on this network can open the script while this runs.`), then `Press Ctrl+C to stop.`, then serves until interrupted (Ctrl+C exits 0).

- [ ] **Step 1: Write the failing tests** in `tests/test_prompter.py` (server on `port=0`, `serve_forever` in a daemon thread, `urllib.request`):
  - `test_default_binds_localhost_only`: `make_server(path, port=0).server_address[0] == "127.0.0.1"`; `lan=True` → `"0.0.0.0"`.
  - `test_lines_endpoint_has_hook_then_lines_and_no_cues`: response lines == `spoken_lines(script)`; response body does not contain `"counter"`.
  - `test_edit_shows_on_next_request`: rewrite the script file's line 1; next `/lines` returns the new text.
  - `test_read_only`: `POST /lines` → HTTP 405.
  - `test_page_served`: `GET /` → 200, `text/html`, contains `fetch('/lines')`.
  - `test_port_in_use_is_one_line_error`: bind a socket on a port, then `cli.main(["prompter", path, "--port", str(port)])` returns 1 (no traceback; `cli.main` already prints OSError text).
- [ ] **Step 2: Run** `$PY -m unittest tests.test_prompter -v` → FAIL (`No module named 've.prompter'`).
- [ ] **Step 3: Implement** `ve/prompter.py` and the CLI command.
- [ ] **Step 4: Run** `$PY -m unittest tests.test_prompter -v` → PASS. Then manually: `~/.cache/video-editor/bin/ve prompter skills/video-editor/examples/explainer/script.json` (add this example script in this step, the spec's two-hook example adapted to the laptop-repair transcript) and open the URL in the browser pane; confirm Space advances and mirror works. Ctrl+C stops it.
- [ ] **Step 5: Commit** `git add skills/video-editor/ve/prompter.py skills/video-editor/ve/cli.py skills/video-editor/examples/explainer/script.json tests/test_prompter.py && git commit -m "Add ve prompter: a local teleprompter for scripts"`

### Task 6: Wire it into the skill

**Files:**
- Modify: `skills/video-editor/SKILL.md`, `CHANGELOG.md`, `README.md` (format list, if it enumerates formats)
- Test: `tests/test_docs.py`

- [ ] **Step 1: Write the failing test** in `tests/test_docs.py`: SKILL.md links `docs/script-playbook.md` and `formats/explainer.md`, and mentions `ve prompter` and `ve script match`.
- [ ] **Step 2: Run** `$PY -m unittest tests.test_docs -v` → FAIL.
- [ ] **Step 3: Add a SKILL.md section "Write a script first"** (keep it under ~10 lines): when the person wants to explain or teach on camera and has no script, follow the playbook, write `script.json`, run `ve script check`, show the hooks and lines for approval; then **offer** the teleprompter and start `ve prompter` only if they say yes (mention `--lan` for a phone, with the warning); after they record, `ve transcribe` then `ve script match`, then the normal cut/build/render. Free talk: pick `explainer` when the transcript is teaching, write `explain` cues per `formats/explainer.md`. Add the CHANGELOG entry under `## Unreleased` describing `ve script check/match`, `ve prompter`, the explainer format and that cues render as cards for now.
- [ ] **Step 4: Run** the full suite `$PY -m unittest discover -s tests -t .` → `OK`, with the test count higher than 205 and no new skips.
- [ ] **Step 5: Commit** `git add skills/video-editor/SKILL.md CHANGELOG.md README.md tests/test_docs.py && git commit -m "Document the script-first explainer flow in the skill"`
