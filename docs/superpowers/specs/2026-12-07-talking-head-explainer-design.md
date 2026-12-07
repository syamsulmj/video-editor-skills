# Talking-to-camera explainers: script, teleprompter, animated explanations

Status: draft for approval · 2026-12-07

## Why

The first of three audiences the skill is being shaped for: people who talk to the camera to explain something. What keeps a viewer watching is a strong opening, subtitles, and animations that show what the speaker is explaining. Most people get stuck before recording: they don't know what to say or how to open. So the skill should write the script and its hook, help them read it to the camera, and then animate the explanation from that script.

The other two audiences (a business POV, such as a laptop repair shop, and software promos in the style of Slack's ads) are separate projects. This one should leave behind pieces they can reuse, above all the animation library.

## What the person experiences

1. **Script.** They describe the topic, who it's for and any facts that must be in it. Claude writes a script with two or three alternative hooks, an estimated duration, and an animation cue on the lines that need one. They pick a hook and change lines as they like.
2. **Teleprompter (offered, never automatic).** Claude suggests it and asks first. If they say yes, `ve prompter` opens a local page that shows the script one line at a time, like a news anchor's prompter. Big text, advanced with space, arrows or a click, plus adjustable size and a mirror mode. They can open it on a laptop, or on a phone propped under the lens.
3. **Record.** They read it, flub lines, redo them, and drop the clip in Edit Me.
4. **Edit.** The skill transcribes the clip, finds each script line, keeps the cleanest take, cuts the rest, and adds subtitles plus the animations on the right words.
5. **Free talk works too.** With no script, Claude reads the transcript, proposes the animations in one list (or picks them itself, depending on the user's "ask before choosing cuts" setting), and the same render runs.

## Goals

- Script-first flow with hooks, cues and a duration estimate, in the user's language.
- A teleprompter that runs locally, offered with permission.
- Animations timed to the spoken word, over or beside the speaker, as polished as the motion promos.
- One animation library shared with motion promos, so later projects reuse it.
- Free-talk clips get the same animations from the transcript.
- Lite machines and VPSes still produce a good video.

## Non-goals (this project)

- Business POV and software-promo formats (next projects).
- AI avatars, AI-generated video, auto-posting.
- A teleprompter that follows your voice as you read (a later version). A teleprompter reachable from a VPS (a later version; for now it's for the machine you record on).
- Promising virality. The script uses known hook patterns, but it never claims results.

## Anti-goals (fails even if it technically works)

- The same words shown twice at once. The existing one-text-layer rule applies across the subtitle and explainer layers (see 5a).
- An animation covering the speaker's face.
- A script that invents facts, numbers or claims the user didn't give. Unknown facts become a question to the user, or a placeholder they must fill.
- A teleprompter that starts without asking, or that is reachable from other devices without the user turning that on.

## Constraints

- Runs on the existing install: Python venv, FFmpeg, whisper.cpp, and the optional browser renderer (Playwright + Chromium). No new heavy dependency.
- Rendering stays deterministic (frame by frame through `setT(t)`), so a plan renders the same everywhere.
- Lite profile: renders in chunks sized to memory, and the browser renderer stays optional.
- macOS, Linux and Windows parity (setup.sh and setup.ps1).
- Repo style: unittest tests per module, CHANGELOG entry, SKILL.md stays short, and details live in format and playbook guides.

## Approaches considered

| | Approach | Trade-off | |
| --- | --- | --- | --- |
| A | Grow the Pillow cards in `scripts/cards.py` with new types | Light and runs anywhere, but every animation is hand-drawn Python and stays basic. Promos keep a separate animation system. | |
| **B** | **One shared HTML animation layer**: the browser engine renders explainer animations on a transparent background, which become a ProRes 4444 layer composited over the cut | One library for all three audiences, promo-level polish. Needs the browser renderer (about 300 MB, optional on lite), and alpha frames are slower to render. | **Chosen** |
| C | Render the whole video in the browser, footage included | Browsers aren't frame-accurate with video, so lip sync drifts. Dropped. | |

Chosen by the owner: **B**, because the polish matters and the library pays off across all three audiences. Lite fallback: without the renderer, cues fall back to the existing Pillow cards.

## Design

### 1. Script (`script.json` and a script playbook)

- New guide `docs/script-playbook.md`: hook patterns (question, bold claim, "you're doing X wrong", number-led, before/after), structure (hook within the first 3 seconds, the promise, 2 to 4 points, the payoff, an optional call to action), length per platform, and a reading pace of about 150 words a minute (configurable per language) for the duration estimate. It also covers the facts-only rule and when to ask for facts.
- New file format `script.json`, written by Claude:
  ```json
  {"version": 1, "format": "explainer", "language": "en", "platform": "tiktok",
   "hooks": {"a": "You're answering the same 47 questions every night.",
             "b": "What if your shop replied while you slept?"},
   "hook": "a",
   "lines": [
     {"say": "Here is how we cut replies from forty-seven to zero.",
      "explain": {"type": "counter", "from": 47, "to": 0, "at": "forty-seven"}},
     {"say": "Three things made the difference."}
   ]}
  ```
  `explain` cues use the same shape as plan cues (below), with `at` quoting words in that line.
- `ve script check script.json` validates it, prints the estimated duration per line and in total, and runs the one-text-layer check on the cues.

### 2. Teleprompter (`ve prompter`)

- `ve prompter script.json [--port N] [--lan]` serves one self-contained HTML page with Python's standard library HTTP server. No new dependency. It prints the URL and stays running until Ctrl+C.
- It binds to `127.0.0.1` by default. `--lan` binds to the local network so a phone on the same Wi-Fi can open it, prints that address, and warns that anyone on the network can read the script. The page is read-only.
- Page: the chosen hook first, then one line at a time, with the next line dimmed below it. Space, the arrows, a click or a tap move between lines. Text size and mirror controls are included, and a progress bar shows the line number and the time left. Cue markers aren't shown to the reader.
- SKILL.md tells Claude to **offer** it after the script is approved and to start it only on a yes.

### 3. From recording to edit plan

- **Scripted:** transcribe as today. For each script line, `voiceover.find_takes` and `choose` (already used by `ve voiceover import`) find the takes and keep the cleanest one. That produces the `keep` ranges and moves each line's `explain` cue into the edit plan, quoting the words of the chosen take. Lines that were never recorded are reported, not silently dropped. The step is `ve script match script.json --work WORK`, which writes or updates `plan.json`.
- **Free talk:** Claude writes `explain` cues straight into `plan.json` from the transcript, following the explainer guide. The rules are the same.
- New plan field `explain` (a list), next to the existing `cards`:
  `{"type": ..., "at": "quote", "until": "quote"?, "layout": "overlay"|"split"|"cutaway", ...type fields}`

### 4. Animation library (shared HTML templates)

The first set of types, each an HTML/CSS template in the motion engine driven by `setT(t)`:

| type | fields | shows |
| --- | --- | --- |
| `keyword` | `text` | a big word or short phrase landing with emphasis |
| `counter` | `from`, `to`, `unit`? | a number counting up or down |
| `list` | `title`?, `items` (each may have its own `at`) | points appearing one by one as they're said |
| `compare` | `before`, `after` | before and after, side by side or crossed out |
| `flow` | `steps` (each may have `at`) | A → B → C building up |
| `stat` | `value`, `label` | a figure with what it means |
| `icons` | `items`: `[{"icon": "📦", "label": "Stock"}]` | a grid of things |
| `image` | `src` (user's file), `caption`? | a screenshot or photo the user supplies |

Templates read brand colours and fonts from `brand.json` when one exists, and use a neutral palette otherwise. Motion promos can use the same templates as scene content.

### 5. Layouts

- `overlay`: the animation sits in a band clear of the face. Use the existing YuNet face boxes (`facesafe`) to choose the top or the lower band. Subtitles keep their own zone.
- `split`: the speaker moves into the top half (scaled and cropped around the face) while the animation fills the bottom half. Switching in and out takes a short ease.
- `cutaway`: the animation fills the frame for a moment while the speaker's voice continues. Subtitles stay.
- Default: Claude picks per cue, following the explainer guide. Short cues (a keyword, a counter) use `overlay`, multi-item cues (list, flow, compare) use `split`, and `cutaway` is used sparingly, at most one per 20 seconds.

### 5a. One text layer at a time

The motion engine refuses a scene whose headline repeats its captions (`motion_scenes.text_layer_conflict`). For explainers:

- `keyword`, `stat` and `counter` **are** the caption for their moment. While one is on screen, subtitles hide for its span, using the existing `hide` ranges in `chunks.json` that cards already use.
- `list`, `flow`, `compare`, `icons` and `image` keep the subtitles. Their text must not repeat the words spoken during their span (the same check as `text_layer_conflict`, ignoring small words). `ve script check` and `ve build` refuse a conflict and name the cue.
- In `split`, subtitles sit at the bottom of the speaker's half. In `cutaway`, they stay in their usual zone above the animation.

### 6. Rendering and compositing

- Times come from `words_cut.json` (cut-timeline seconds), the same source the cards use.
- A new overlay page builder in the motion engine places cues at their own start and end times on one transparent 1080×1920 canvas. This is unlike promo scenes, which follow one another full-frame.
- `render.mjs` gets an alpha mode: PNG with `omitBackground: true`. Frames with no cue visible aren't rendered; they're a transparent gap.
- The frames encode to `explain.mov` (ProRes 4444 with alpha), as `captions.mov` does. `compose.py` stacks the cut (with the split geometry applied), then `explain.mov`, then `captions.mov`.
- QA: `ve build` stills include the explainer layer, so Claude looks at them before rendering, as it does with cards now.

### 7. Lite fallback

Without the browser renderer, each `explain` cue maps to the nearest Pillow card (`keyword`/`stat` → `headline` or `pill`, `list`/`flow` → `checklist`, `compare` → `strike`, `counter` → `pill` with the end value). Cues without an equivalent are skipped with a warning, and the layouts fall back to `overlay`. The video still has subtitles and basic pop-ups. `ve doctor` already reports the renderer as optional on lite.

### 8. New format guide

`formats/explainer.md` and `formats/explainer.json`: `cut_mode` word, a spoken hook, the subtitle caption style, `explain` cues enabled, plus layout rules and pacing (something new on screen at least every 4 to 6 seconds, without crowding). `talking-head` stays for plain story clips. Claude picks `explainer` when there's a script, or when the free-talk transcript is teaching or explaining.

## Calls made in this design (mine, for the owner to check)

- Subtitles hide while a `keyword`, `stat` or `counter` is on screen, and stay for the other types (5a).
- Only the chosen hook is shown in the teleprompter and recorded. Recording alternative hooks for A/B versions can come later.
- A cue with no `until` holds for a per-type default (about 1.5 s for `keyword`, 2.5 s for `stat` and `counter`, and until 1.5 s after the last item for `list` and `flow`), like cards' 2.5 s today.
- Animations reuse the format's existing sound-effect density (the pops and whooshes `clicks.py` adds now), with no new sound design.
- Output stays vertical 1080×1920, as everywhere else in the skill.

- The teleprompter binds to localhost by default, and phone access needs `--lan` with a warning.
- Reading pace is 150 words a minute by default, adjustable per language in the language files.
- Layout defaults per cue type, as above.
- `explain` is a new plan field next to `cards`, not a replacement. Existing plans keep working.
- The first animation set is the eight types above. More come with the POV and software-promo projects.
- Script `explain` cues are written by Claude, so the user sees and can change them before recording.

## Left to the builder

- Exact HTML/CSS and motion of each template, within the existing motion style (`motion/base.css`, `runtime.js`).
- How `split` geometry is applied in FFmpeg (time-switched filter expressions or segment-wise), as long as switches ease and the face stays framed.
- Chunking and skip logic for alpha frames on lite.
- Teleprompter page styling.
- Test fixtures: a recorded-take fixture for `script match`, and render tests at small sizes like the existing two-second render test.

## Suggested order of work (each step ships on its own)

1. `script.json` + `ve script check` + the script playbook (useful alone: people get scripts).
2. `ve prompter` (useful alone).
3. `explain` cues → Pillow fallback mapping + `ve script match` (a full explainer video on lite, end to end).
4. Alpha rendering + the overlay page builder + the `overlay` layout + the first templates (`keyword`, `counter`, `list`).
5. The remaining templates + the `split` and `cutaway` layouts.
6. `formats/explainer.*`, SKILL.md wiring, CHANGELOG.
