# Promo playbook

For a promo made without a camera (`ve motion`). Follow it in order. The numbers are defaults that tested well: not too fast, not too slow, and still readable with a lot of motion.

## 1. The punchy checklist

**Hook (first 3 seconds)**
- The most interesting moment first. No logo, no slow build. The brand appears at the end.
- A shock line or a direct question. If there is a voice, its first line must match the first picture within about a second.
- Make 2 or 3 hooks and test them (`hooks` in the plan, then `ve motion hooks`). Prefer the realistic one over the clever one.

**Pacing**
- A new visual beat every 1 to 2 seconds. Mix quick beats with one hold on the key line.
- End each beat early, on the upswing. Hide cuts behind motion (a punch-in, a whip, a flash).
- No dead air in the voice. Keep breaths of about a quarter of a second.

**Captions**
- Word by word, one to three words at a time, in time with the voice. The stressed word is brighter and bounces once.
- One text layer per beat: captions or a headline, never both saying the same thing. The check refuses it.
- One fixed gap between words, also next to the highlighted word. The tool does this with a margin on every word.
- High contrast. Keep them out of the bottom 15% and the top 200 px, where the apps put their buttons.
- Spell brand names from the glossary, never from the speech engine.

**Motion**
- Entrances overshoot or spring. Exits are fast. Never linear.
- Live text for everything the viewer reads: chats, cards, phones, prices.
- Nothing empty: a phone shows its chat the moment it appears, a card shows its photo and price, and the hook is already running on the first frame.
- Notifications stack and push each other down. They never sit on top of one another.

**Sound**
- Denoise the voice. Duck the music about 10 dB under speech and keep sound effects quieter under speech.
- One sound for every visual event: whoosh on cuts, pop on bubbles, ding on success, a riser into the reveal, a bass hit on the logo.
- Drop the music to silence for a moment before the end card.
- Final mix at -14 LUFS with the peak under -1 dBTP. `ve motion render` does this for you.

## 2. Structure: dark to bright

| Part | Look | Scenes | About |
| --- | --- | --- | --- |
| Problem | dark, tense | `hook`, `problem` | 7 to 8 s |
| Turn | white flash and a riser | `reveal` | 3 s |
| Solution | bright, brand colours | `feature` (one to three), `relief` | 10 to 12 s |
| Close | bright, calm | `endcard` | 4 s |

A whole promo is 25 to 35 seconds. The problem half says what the viewer already feels. The solution half shows the product doing the work, using real examples from the product's own pages.

## 3. Storyboard format

Write a storyboard before rendering and show it to the owner. One block per scene:

```
Scene 3: reveal (7.5-10.5 s)
Shown: logo drops in with a hat tip, then the name
Text: "Meet Kedai Demo."
Voice: bright, a short pause before the name
Sound: riser into a white flash, bass hit on the logo
Facts used: tagline from the website (date)
```

Add a "Facts used" list at the top with where each claim came from, and a "Not claimed" list (savings, uptime, "replaces staff"). Mark dramatised numbers such as an unread count.

## 4. End card rules

- Logo, tagline, one clear call to action ("Try it free"), and the web address in a pill.
- The address is the only thing to read last. Nothing else moves after it appears.
- If possible, end by echoing the opening line so the video loops.

## 5. Generated photos, used safely

- Photos are for feelings and products (a tired owner, a finished cake). Never for screens or interface.
- One image per request, at the final size, saved untouched. Check each one for stray text, fake logos and odd hands. Regenerate instead of editing.
- Generated text is garbled, so every phone, chat and card is live text in the scene.
- Put the picture behind a dark shade so captions stay readable (`photo` on `problem` and `relief`).
- Say in your notes which pictures were generated.

## 6. Brand kit

Collect it from the user's website or repository, not from memory:

- Logo (SVG if possible). If you only have a tiny icon, trace a clean SVG from it faithfully. Invent nothing.
- Colours: dark background, light background, accent, text. Fonts. Tagline. Web address.
- A glossary of names and how they must be spelled.

Put them in `brand.json` (see the example). Never reuse another brand's name, logo or colours.

## 7. Voice

A real voice beats a computer voice, especially when mixing languages. See the [recording guide](recording-guide.md). The AI guide voice (`ve voiceover guide`) is for hearing the tone only: off by default, full profile only, and never a copied voice without consent.
