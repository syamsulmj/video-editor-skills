# Edit plan

The plan uses the words in the transcript to mark cuts and times. Copy exact quotes, including enough words to distinguish repeated lines. Case and surrounding punctuation can differ.

```json
{
  "version": 1,
  "format": "talking-head",
  "platform": "tiktok",
  "language": "en",
  "keep": [{"from": "I left the house", "to": "ten minutes earlier"}],
  "captions": {"key": ["ten minutes"], "emphasis": [], "fix": {}},
  "cards": [{"type": "pill", "text": "10 minutes", "at": "ten minutes"}]
}
```

- Use `say` to keep one quote or `from` and `to` for a longer stretch. Add `nth` to choose a particular occurrence after the previous range. Put `"moved": true` on an entry that moves forward without advancing the source cursor.
- Add a `hook` with a `text` array and an `until` quote when the user wants opening text. Wrap bold words in double asterisks and italic words in single asterisks.
- Caption `key` and `emphasis` are quote arrays. Caption `fix` maps heard words to their intended spelling.
- Card `at` starts the card. `until` ends it after the quoted phrase. A card with no end quote holds for 2.5 seconds. Nested items can have their own `at`, `tick_at`, `fill_at` or `strike_at`.
- Plans for silent footage still have a `keep` entry. The silent pipeline retains the full clip. Leave quote-timed cards and hooks empty.

## Card types

Every card has `type` and `at` (a quote that starts it). `until` is an optional quote that ends it.

| type | other fields | use for |
| --- | --- | --- |
| `pill` | `text` | a price, number or short label |
| `headline` | `lines`: a list of text lines; `**bold**` is accent-coloured, `*italic*` is serif | a key idea |
| `tiles` | `title`, `items`: `[{"icon": "🛏️", "name": "Katil king", "at": "quote"}]` | features or amenities |
| `checklist` | `title`, `rows`: `[{"icon": "1", "name": "Step", "at": "quote"}]` | steps or tips |
| `bars` | `title`, `rows` | compared amounts |
| `strike` | `from`, `to` | an old price crossed out |
| `cta` | `name` | a call to action, only when asked for |

The examples folders show working plans for each format.

See each format's `examples/` folder for a plan and matching transcript.
