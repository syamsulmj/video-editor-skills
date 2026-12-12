# Script playbook

Use this to write a script for someone who will explain or teach something to the camera. The result is a `script.json` they can read from the teleprompter (`ve prompter`) and that `ve script match` turns into an edit after they record.

## Ask first

- What it's about, and the one thing a viewer should walk away with.
- Who it's for (beginners, shop owners, other developers…).
- The facts that must be in it: numbers, prices, names, steps, results.
- Language, platform and roughly how long.

**Use only facts, numbers and claims the person gave you. When a point needs a fact you don't have, ask for it or leave a `[fill in: …]` placeholder; never invent one.**

## Hooks

Write two or three, each a different pattern, and let them pick. The hook is the first line they say, so it has to land in the first 3 seconds.

| Pattern | Example |
| --- | --- |
| Question | "Why does your laptop sound like a jet engine?" |
| Bold claim | "Most laptop overheating is fixed in ten minutes." |
| You're doing it wrong | "Stop putting your laptop on a pillow." |
| Number-led | "Forty-seven repairs last month had the same cause." |
| Before and after | "It hit 95 degrees. Now it idles at 45." |

A hook promises something the video then delivers. Never promise results the person didn't claim.

## Structure

1. **Hook** (one line).
2. **The promise:** what they'll get from watching ("Here's the ten-minute fix").
3. **Two to four points**, one idea per line, in the order they happen.
4. **Payoff:** the result, or the one thing to remember.
5. **Call to action** only when they ask for one.

Keep lines short enough to read in one breath (under about 15 words). Write the way they talk, in their language, not the way they write.

## Length

`ve script check` estimates the duration at the language's reading pace (150 words a minute unless the language file says otherwise). For TikTok, Reels and Shorts, 30 to 60 seconds suits most explainers. See [platform sources](platform-sources.md) for the limits.

## Explain cues

Put a cue on the lines that need something shown. Its `at` quotes words in that same line, so the animation lands when they're said. Types and fields are in the [explainer format guide](../skills/video-editor/formats/explainer.md).

- Something new on screen every 4 to 6 seconds, one cue at a time.
- `keyword`, `stat` and `counter` stand in for the subtitle, so they can repeat the spoken words.
- `list`, `flow`, `compare`, `icons` and `image` sit beside the subtitles, so they must show *different* words from the line: say "clean the fan", show "Airflow". `ve script check` refuses a repeat.

## script.json

```json
{
  "version": 1, "format": "explainer", "language": "en", "platform": "tiktok",
  "hooks": {"a": "Why does your laptop sound like a jet engine?",
            "b": "Forty-seven repairs last month had the same cause."},
  "hook": "a",
  "lines": [
    {"say": "We cut overheating returns from forty-seven to zero.",
     "explain": {"type": "counter", "at": "forty-seven", "from": 47, "to": 0}},
    {"say": "Two fixes. Clean the fan, then replace the thermal paste.",
     "explain": {"type": "list", "at": "two fixes", "title": "The fix",
                 "items": [{"text": "Airflow", "at": "clean the fan"}, {"text": "Cooling", "at": "thermal paste"}]}}
  ]
}
```

Show the person the hooks and lines before they record. After they approve, offer the teleprompter.

## Recording it

`ve prompter script.json --record --work WORK` turns the teleprompter into a camera page: they read with the script scrolling next to the lens in one continuous take, or switch to one line per take and redo any line as often as they like. A browser opens the camera only on the computer running it or over HTTPS, so on a phone it needs an HTTPS tunnel. Then `ve takes join script.json --work WORK` makes one recording of all the takes, and `ve transcribe` and `ve script match` keep the best take of each line.
