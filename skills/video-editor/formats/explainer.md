# Explaining or teaching to camera

Use this when the person explains or teaches something on camera, from a script (see the [script playbook](../../../docs/script-playbook.md)) or talking freely.

## Opening

Lead with the hook line. With a script, it is the hook they chose. When they talked freely, use the strongest complete line that makes a viewer want the answer.

## Cuts and pacing

Cut fillers, retakes and long pauses. With a script, `ve script match` already kept the cleanest take of each line.
Speech recognition tidies stumbles away, so a retake can look like one clean sentence in the transcript. Listen where a line repeats and keep the last full take (`"nth": 2` picks the second match of a quote).
Put something new on screen every 3 to 4 seconds (a cue, a punch-in), without crowding: one cue at a time. Mix the layouts so the frame keeps changing.

## Explain cues

Write cues in the plan's `explain` list. Each has `type`, `at` (a quote that starts it) and optionally `until` and `layout`.

| type | fields | use for |
| --- | --- | --- |
| `keyword` | `text`, `icon`? | the one word or phrase that matters |
| `counter` | `from`, `to`, `unit`? | a number going up or down |
| `list` | `title`?, `items`: `[{"text", "icon"?, "at"?}]` | points that build up as they are said |
| `compare` | `before`, `after` | before and after |
| `flow` | `steps`: `[{"text", "icon"?, "at"?}]` | A → B → C |
| `stat` | `value`, `label` | a figure and what it means |
| `icons` | `items`: `[{"icon", "label"}]` | a set of things |
| `image` | `src` (a path next to the plan), `caption`?, `frame`? (`"phone"`), `scroll`? | a screenshot or photo: the real product |

- Icons are [Lucide](https://lucide.dev/icons) names such as `camera`, `map-pin` or `share-2`, drawn in the accent colour. `ve build` stops on a name Lucide does not have. An emoji also works, but Lucide keeps every video in one clean style.
- Layout: `keyword`, `counter` and `stat` default to `overlay` (a card in the subtitle zone, moved off the face). The other types default to `split` (the speaker slides into the top half, the animation fills the bottom, subtitles sit under the speaker). `cutaway` fills the whole frame while the voice and subtitles carry on: use it at most once every 20 seconds. In a cutaway the subtitles move below the content.
- A cue lasts until its `until` quote, or about 1.5 s (`keyword`), 2.5 s (`stat`, `counter`, `compare`, `icons`, `image`), or 1.5 s after the last item (`list`, `flow`). The next cue cuts it short.
- One text layer: subtitles hide under `keyword`, `stat` and `counter`, because the cue is the caption then. The other types keep subtitles, so their text must not repeat the words spoken at that moment. Say "clean the fan" and show "Airflow", not "Clean the fan".
- Ground every number and claim in what the person said or gave you.
- The animations need the browser renderer (`ve motion setup`). Without it, `ve build` says so and renders the nearest card instead: `keyword` and `stat` become headlines, `counter` a pill, `list` and `flow` checklists, `compare` a strike, `icons` tiles; `image` is skipped. Layouts then fall back to the card placement.

## Showing the real product

When the video explains a product, website or app, ask the owner once whether to show the real thing. If they say yes:

1. `ve shoot https://their-site.com --out shots --links` saves the page as a phone sees it and lists the site's other pages. Shoot the ones that match what they say (`--full` keeps a whole long page, for a cue with `"scroll": true`).
2. Look at every shot. Skip pages behind a sign-in, and ask before showing other people's faces, names or posts.
3. Show a shot with an `image` cue, `"frame": "phone"`, on the line that introduces the product. `cutaway` gives the biggest phone.

## Sound

- The format removes steady background noise (fans, hum, room tone) from the voice. Set `"denoise": false` in the plan to keep the room as it is.
- Music is the profile's track, or the plan's `"music"`: a local file, `"synth"` for a generated bed when they have no track, or `"none"`. It is ducked well under the voice.
- `ve render` uses the plan `ve build` last used, so these settings carry through without passing the plan again.

## Review

- Keep cuts outside spoken words.
- Check the build stills (`overlay.py WORK cardqa` at a moment inside each cue): no cue covers the face, and nothing on screen says the same words twice. The stills show the animations over the unmoved footage; the split move happens in the render.
- Skip a call-to-action card unless the user asks for one.
