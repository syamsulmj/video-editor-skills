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
| `hook` | `flood` (notification banners), `question` | `title`, `sub`, `messages`, `clock`, `count` |
| `problem` | | `lines`, `title`, `photo` |
| `reveal` | | `title`, `tagline` (logo and name come from the brand) |
| `feature` | `phone` (chat), `cards` | `title`, `chat` or `cards` |
| `relief` | | `title`, `sub`, `photo` |
| `endcard` | | `cta` (logo, tagline and address come from the brand) |

Every scene takes `dur` (seconds), `say` (the spoken line, `*word*` marks the stressed word) and `theme`. `**word**` in a title is shown in the brand colour. Dark scenes come first, bright scenes after the reveal.

## Rules

- UI (chats, cards, phones) is always live text. Photos are only for feelings and products.
- Captions are written from the brand glossary, never from the speech engine's spelling.
- Keep claims true to the product. Mark dramatised numbers in your notes.
