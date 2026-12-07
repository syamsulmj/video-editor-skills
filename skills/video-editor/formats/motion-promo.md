# Promo without a camera

Use this when the user has no footage: a product, a shop or an app to promote, plus a brand (logo, colours, a line, a web address). It makes a vertical video of animated scenes, word-by-word captions and sound. It uses `ve motion`, not the cut pipeline. Read the [promo playbook](../../../docs/promo-playbook.md) first.

## Steps

1. Run `ve doctor`. The "Browser renderer" check must pass. If not, run `ve motion setup`. On the lite profile, ask before installing it (about 300 MB).
2. Collect the brand: logo, colours, fonts, tagline and web address. Write `brand.json` (copy [the example](../examples/motion-promo/brand.json)). Put brand names in its `glossary`.
3. Write `plan.json` from [the example](../examples/motion-promo/plan.json): hook, problem, reveal, features, relief, end card. Add `hooks` for two or three alternative openings.
4. `ve motion check PLAN --work WORK`, then `ve motion stills PLAN --work WORK` and look at the pictures.
5. Optional voice: `ve voiceover script`, then `ve voiceover import` (see the recording guide).
6. `ve motion render PLAN --work WORK --out FILE`, and `ve motion hooks PLAN --work WORK` for the alternative openings.

## Scenes

| type | variants | fields |
| --- | --- | --- |
| `hook` | `flood` (a stack of notification banners over a photo, a clock and an unread counter), `question` (a big unread count) | `photo`, `messages`, `clock`, `count`, `unread_label` |
| `problem` | | `photo`, `clocks` (small time chips that swap), `lines` (customer bubbles) |
| `reveal` | | `tagline` (the logo slams in with a bass hit and a hat tip, then docks top left) |
| `feature` | `phone` (a glossy 3D phone, chat already filled when it appears), `cards` (floating glass cards), `pay` (product photo, payment card that flips to Paid), `confirm` (time slots, a confirmation card) | `chat`, `chips`, `cards`, `product`, `slots`, `heading` |
| `relief` | | `photo` (the logo steps aside) |
| `endcard` | | `cta` (the logo returns large; tagline and address come from the brand) |

Every scene takes `dur` (seconds), `say` (the spoken line, `*word*` marks the stressed word), `theme` and `caption_y`. Dark scenes come first, bright scenes after the reveal. Pictures (`photo`, `img`) are files next to the plan; a missing file stops `ve motion check`.

Chat items are `{"from": "them"|"us", "text": ...}` or `{"from": "us", "card": {"img", "name", "price"}}`. The first two are on screen when the phone appears (`prefill`), the rest arrive one by one, replies after a typing indicator.

## One text layer per beat

A beat shows captions (`say`) or a headline (`title`, `sub`), never both saying the same thing. `ve motion check` refuses a scene whose headline and captions share content words. Chat bubbles, cards and prices are part of the picture and do not count. Captions have one fixed gap between words (a margin, not a text space), so a highlighted word can never stick to its neighbour.

## Pacing

`ve motion check` warns when a scene goes more than 2.2 seconds without a new thing appearing (a banner, a card, a caption word). Notification banners come every 0.27 s and push the older ones down, so they never overlap.

## Rules

- UI (chats, cards, phones) is always live text. Photos are only for feelings and products.
- Captions are written from the brand glossary, never from the speech engine's spelling.
- Keep claims true to the product. Mark dramatised numbers in your notes.
