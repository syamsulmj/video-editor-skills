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
| `image` | `src`, `caption`? | a screenshot or photo the person gives you |

- Layout: `keyword`, `counter` and `stat` go in an `overlay`. `list`, `flow` and `compare` go `split`. Use `cutaway` at most once every 20 seconds.
- One text layer: subtitles hide under `keyword`, `stat` and `counter`, because the cue is the caption then. The other types keep subtitles, so their text must not repeat the words spoken at that moment. Say "clean the fan" and show "Airflow", not "Clean the fan".
- Ground every number and claim in what the person said or gave you.
- For now, cues render as cards: `keyword` and `stat` become headlines, `counter` a pill, `list` and `flow` checklists, `compare` a strike, `icons` tiles. `image` waits for the animation layer.

## Review

- Keep cuts outside spoken words.
- Check the build stills: no cue covers the face, and nothing on screen says the same words twice.
- Skip a call-to-action card unless the user asks for one.
