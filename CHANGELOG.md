# Changelog

## Unreleased

- Added a recording teleprompter, `ve prompter script.json --record --work WORK`: the front camera full screen with the script near the lens, one continuous take with the script scrolling at about 130 words a minute, or line-by-line takes, each take kept on the device until the computer confirms it, buttons in English, or Malay with `--ui ms`. Phones need HTTPS for the camera, and only the computer running it (or a tunnel on it) can save takes.
- The recording page can edit its own script: one line per row, saved back to `script.json` with a `script.json.bak` of the previous version. Unchanged lines keep their `explain` cue.
- Added `ve takes join`: joins every take, in line then take order, into one upright 1080x1920, 30 fps recording at about -14 LUFS, ready for `ve transcribe` and `ve script match`.
- Added the script-first explainer flow for talking to camera: the script playbook, `script.json` with alternative hooks and an explain cue per line, `ve script check` (validates, refuses a cue that repeats the spoken words, estimates the length at the language's reading pace) and `ve script match` (keeps the cleanest take of each line and writes the edit plan, naming any line it could not find).
- Added `ve prompter`: a local, read-only teleprompter page that shows the script one line at a time, with text size and mirror controls. Local only unless `--lan` is given.
- Added the `explainer` format and `explain` cues in edit plans (keyword, counter, list, compare, flow, stat, icons, image), animated in the browser renderer on a transparent layer under the subtitles, in three layouts: `overlay` (placed off the face), `split` (the speaker eases into the top half while the animation fills the bottom) and `cutaway` (full frame, voice and subtitles carry on). Subtitles hide under `keyword`, `stat` and `counter`, and `ve build` refuses any other cue that repeats the words said with it. Without the renderer, cues render as the nearest card.
- Saves disk space: every render deletes the files the next render rebuilds anyway (about 450 MB for a 40-second clip; `ve profile set tidy false` keeps them), and `ve tidy` empties finished work folders down to the plan, transcript and settings. It keeps a folder whose source clip is gone.
- Explain cues show the real product: `ve shoot URL` saves a web page as a phone sees it (`--links` lists the site's other pages, `--full` keeps the whole page), and `image` cues can frame the shot in a phone (`"frame": "phone"`) that scrolls long pages (`"scroll": true`).
- Explain cue icons are Lucide icons, named like `camera` or `map-pin`, and `keyword`, `list` and `flow` take an optional `icon`. `ve motion setup` installs the set.
- Cleaner sound: the `explainer` format removes steady background noise from the voice (`"denoise"` in the plan), and `"music": "synth"` generates a music bed when there is no track.
- Fixed: `ve render` ignored the plan, so plan music and noise removal never applied. It now uses the plan `ve build` last used, or `--plan`.
- Fixed: in a cutaway, subtitles move below the content instead of keeping their face-avoiding spot, and the phone caption is white on the dark background.
- Fixed: `ve shoot` no longer hangs on pages that keep loading (maps, feeds).
- Added `ve fetch URL`: downloads one video from a link (YouTube, TikTok, Instagram and most video sites, via yt-dlp) into the drop folder as an MP4, with a `.source.json` record of the source. Capped at 1080p on `lite` and 2160p on `full`. Setup installs yt-dlp and `ve doctor` checks for it.
- Promo scenes rebuilt for a punchier result: the hook starts mid-flood over a photo, notification banners stack without overlapping, the 3D phone shows its chat as it appears, new product-photo scenes (payment card that flips to Paid, booking confirmation), a dark-to-bright switch with a glow build, a logo slam with a bass hit and hat tip, a corner lockup and a big return on the end card.
- Captions: one fixed gap between every word (fixes a highlighted word sticking to the one before), a bounce that cannot reach the neighbours, groups that fit on one line.
- `ve motion check` refuses a scene whose headline and captions repeat each other, and warns about stretches with nothing new on screen.
- Added regression tests for caption spacing, the one-text-layer rule, banner overlap and a filled phone.

## 0.2.0 - 2026-12-07 profiles, promos without a camera, voiceovers

- Added machine profiles: `ve profile machine` checks the computer and picks `full` or `lite` (override with `ve profile set machine`). Setup and `ve doctor` show it. On `lite`, renders run in small pieces, speech uses fewer threads and the AI voice stays off.
- Added promos without a camera: `ve motion` builds animated scenes from a plan and a brand file, draws them frame by frame in a headless browser, and mixes captions, sound effects, music and a -14 LUFS master. Includes alternative openings (`ve motion hooks`), stills, and a neutral example brand.
- Added a browser renderer as an optional install (`ve motion setup`): automatic on `full`, offered on `lite`, with a `ve doctor` check.
- Added the voiceover flow: `ve voiceover script` (tone notes per line), `ve voiceover import` (finds lines in a phone recording, picks the cleaner take, trims dead air, times the scenes) and an optional AI tone guide (`ve voiceover guide`, full profile only, off by default). Captions use the brand glossary for spelling.
- Added the promo playbook and the recording guide.
- Rewrote INSTALL.md as four steps for any agent, and added the browser-chat limitation and a three-step manual install to the README.


## 0.1.0 - 2026-12-06 initial public version

- Added the local video editor and four editing presets for vertical social clips.
- Added quote-based edit plans, captions, cards and source-preserving versioned exports.
- Added setup and diagnostics for macOS, Windows and Linux.
