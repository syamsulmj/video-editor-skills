---
name: video-editor
description: Edit a local video into a vertical social clip. Use when asked to edit my video, make a reel/tiktok/short, caption this, cut the filler, make a promo with no camera, record a voiceover, or run /video-editor.
---

# Video editor

Use the installed `ve` command. If it is outside PATH, run the skill's `ve.py` with Python 3.11 or newer. Ask the user only when a decision is required.

## Set up once

Run `ve doctor`. Summarize any fixes in one sentence, ask once before running a repair, then rerun the check. Run `ve profile show`. If `needs_setup` is true, ask about the language, destination platform, caption accent colour, and whether to ask before choosing hooks and cuts. Save the answers with `ve profile set KEY VALUE`. Reply in the user's language unless their reply-language preference says otherwise.

## Explaining to camera? Write the script first

When the user wants to explain or teach something on camera and has no script yet, follow the [script playbook](../../docs/script-playbook.md): ask for the facts, write `script.json` with two or three hooks and an explain cue on the lines that need one, run `ve script check`, and show the hooks, lines and length for approval. Never invent facts.
Then offer the teleprompter and start it only if they say yes: `ve prompter script.json` (add `--lan` to read it on a phone on the same Wi-Fi, and say that anyone on the network can open it while it runs). Stop it with Ctrl+C when they are done.
When they will record with the same device that shows the script (an iPhone's Camera app pauses a floating teleprompter), offer the recording page instead: `ve prompter script.json --record --work WORK`. It shows the front camera full screen with the script near the lens, records one continuous take while the script scrolls at about 130 words a minute (or line by line, one tap away), keeps each take on the device until the computer has saved it in `WORK/takes`. Its buttons are English even for a Malay script; add `--ui ms` for Malay buttons. They can also edit the script on the page: the Edit button shows one line per row (the first is the opening hook), and Save rewrites `script.json`, keeping the previous version as `script.json.bak`. A changed line loses its `explain` cue, so read the script again before matching and add back any cue it still needs. Say this before they try a phone: a browser only opens the camera over HTTPS or on this computer itself. So record with the laptop's camera, or open the page on the phone through an HTTPS tunnel, and say that anyone with the tunnel address can read the script and send files while it runs; plain `--lan` http is for reading only. Keep the address and port the same until the page shows nothing left to send. The page can also be hosted on another HTTPS server: see [hosting the recorder](RECORDER.md).
When they tap Done, run `ve takes join script.json --work WORK` to put every take into `WORK/recording.mp4` (upright, 1080x1920, 30 fps, about -14 LUFS), then `ve transcribe WORK/recording.mp4 --work WORK` and `ve script match` as below. To redo single lines, they switch to line mode. A single-line retake added after a whole-script take can make `ve script match` miss the lines that followed it, so read its warnings.
After they record, run `ve transcribe`, then `ve script match script.json --work WORK` to keep the best take of each line and write `plan.json`. Tell them about any line it could not find. Continue with cut, build and render below, using the [explainer guide](formats/explainer.md).
If they talked freely instead, pick `explainer` when they are teaching or explaining, and write the `explain` cues yourself. When the video explains a product, site or app, ask the owner once whether to show the real product; if yes, take phone shots with `ve shoot URL --links` and show them with `image` cues (see the [explainer guide](formats/explainer.md)).
The cues animate only with the browser renderer: if `ve build` says it isn't installed, offer `ve motion setup` (about 300 MB) before falling back to cards.

## Find the clip and select a format

Run `ve inbox` or use the clip the user provided. If they give a link, run `ve fetch URL`: it saves the video to the drop folder with a `.source.json` record of where it came from. Download only the user's own videos or ones they have the rights to edit. Run `ve probe CLIP` and make a contact sheet with `scripts/frame_sheet.py`. Look at the stills. Pick and name the closest preset. Ask only when two formats are equally plausible. Read that preset's guide in `formats/`.

## Listen and plan

Use a single work folder for this clip. Run `ve transcribe CLIP --work WORK` and read its transcript. Use the language glossary and the user's corrections. For a silent clip, retain the footage and plan text only where requested. Check the user's hook and cut preferences. When set to ask, group those choices into one message.

Write `plan.json` using the [plan guide](PLAN.md). Lead with the strongest usable line. Cut fillers, false starts, retakes and dead pauses when the chosen edit calls for it. Keep cuts outside spoken words. A snap warning marked loud deserves a listen and a revised boundary. Keep claims grounded in the recording. Use an opening text hook only when allowed. Add a call-to-action card only when requested.

## Check and deliver

Run `ve cut CLIP --plan PLAN --work WORK` and inspect stills from the cut. Run `ve build --plan PLAN --work WORK`; inspect card and caption stills with `scripts/overlay.py` in `cardqa` and `qa` modes. Keep captions clear of the speaker and platform controls. Run `ve render CLIP --work WORK`. Verify the frame count, portrait size, audio and the final stills. Tell the user where the finished file is and briefly list the edit choices.

Use `ve export-name CLIP` to preview the next export path. For revisions, rerun the stages the change affects. Preserve originals. If the user asks to discard an older export after the new version passes, use `ve trash PATH`.
Each render already deletes its own large leftovers. When the user is happy with the result, run `ve tidy WORK` to free the rest of the work folder (the cut and animation frames, often hundreds of MB). It keeps the plan and transcript, so a later change needs only `ve cut` and `ve build` again. Run `ve tidy` with no folder to tidy every finished edit. A folder whose source clip is gone is kept, since its cut is then the only copy. `ve profile set tidy false` turns off the automatic cleanup.

## No camera? Make a promo

If the user has no footage and wants a promo for a product, shop or app, follow the [promo playbook](../../docs/promo-playbook.md) and the [motion-promo guide](formats/motion-promo.md). Run `ve profile machine` first: on a lite profile, ask before running `ve motion setup`, and use `ve voiceover script` and a phone recording instead of an AI voice (see the [recording guide](../../docs/recording-guide.md)). Render with `ve motion render`.
