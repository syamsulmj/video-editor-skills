# Explaining or teaching to camera

Use this when the person explains or teaches something on camera, from a script (see the [script playbook](../../../docs/script-playbook.md)) or talking freely.

## Opening

Lead with the hook line. With a script, it is the hook they chose. When they talked freely, use the strongest complete line that makes a viewer want the answer.

## Cuts and pacing

Cut fillers, retakes and long pauses. With a script, `ve script match` already kept the cleanest take of each line.
Put something new on screen every 4 to 6 seconds (a cue, a punch-in), without crowding: one cue at a time.

## Explain cues

Write cues in the plan's `explain` list. Each has `type`, `at` (a quote that starts it) and optionally `until` and `layout`.

| type | fields | use for |
| --- | --- | --- |
| `keyword` | `text` | the one word or phrase that matters |
| `counter` | `from`, `to`, `unit`? | a number going up or down |
| `list` | `title`?, `items`: `[{"text", "at"?}]` | points that build up as they are said |
| `compare` | `before`, `after` | before and after |
| `flow` | `steps`: `[{"text", "at"?}]` | A → B → C |
| `stat` | `value`, `label` | a figure and what it means |
| `icons` | `items`: `[{"icon", "label"}]` | a set of things |
| `image` | `src` (a path next to the plan), `caption`? | a screenshot or photo the person gives you |

- Layout: `keyword`, `counter` and `stat` default to `overlay` (a card in the subtitle zone, moved off the face). The other types default to `split` (the speaker slides into the top half, the animation fills the bottom, subtitles sit under the speaker). `cutaway` fills the whole frame while the voice and subtitles carry on: use it at most once every 20 seconds.
- A cue lasts until its `until` quote, or about 1.5 s (`keyword`), 2.5 s (`stat`, `counter`, `compare`, `icons`, `image`), or 1.5 s after the last item (`list`, `flow`). The next cue cuts it short.
- One text layer: subtitles hide under `keyword`, `stat` and `counter`, because the cue is the caption then. The other types keep subtitles, so their text must not repeat the words spoken at that moment. Say "clean the fan" and show "Airflow", not "Clean the fan".
- Ground every number and claim in what the person said or gave you.
- The animations need the browser renderer (`ve motion setup`). Without it, `ve build` says so and renders the nearest card instead: `keyword` and `stat` become headlines, `counter` a pill, `list` and `flow` checklists, `compare` a strike, `icons` tiles; `image` is skipped. Layouts then fall back to the card placement.

## Review

- Keep cuts outside spoken words.
- Check the build stills (`overlay.py WORK cardqa` at a moment inside each cue): no cue covers the face, and nothing on screen says the same words twice. The stills show the animations over the unmoved footage; the split move happens in the render.
- Skip a call-to-action card unless the user asks for one.
