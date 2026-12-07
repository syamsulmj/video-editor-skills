# Changelog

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
