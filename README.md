# Video Editor

> “Can you install this skill for me? https://github.com/syamsulmj/video-editor-skills”

Turn a clip you recorded into a vertical video ready to share.

- Trim long pauses, filler words and repeated takes.
- Add readable captions and put the best line first.
- Show prices, steps or features as they come up.
- Keep your original and save each finished version separately.

| Before · landscape source | After · portrait with captions |
| --- | --- |
| <img src="docs/images/demo-before.jpg" height="180" alt="Landscape source from the test edit"> | <img src="docs/images/demo-after.jpg" height="180" alt="Portrait export with captions and a title pill"> |

The stills come from the same sample edit. Its test pattern makes the crop easy to see.

## 🛠️ Install in one step

Paste the sentence at the top into **Claude Code**, **Codex**, or a local agent that can run commands on your computer. The agent can read the [installation guide](INSTALL.md) and set things up on macOS, Windows, or Linux.

<details>
<summary>Install it yourself</summary>

Download or clone the repository. Open [Install.command](Install.command) on Mac or [Install.bat](Install.bat) on Windows. On Linux, run `bash setup.sh` from the checkout. The installer adds video tools and downloads a local speech model. Allow roughly 1–2 GB and 5–10 minutes, depending on your connection and which tools you already have.

</details>

## 🎬 Your first edit in three steps

| 1. Drop it in | 2. Say what you want | 3. Pick up the finished video |
| --- | --- | --- |
| 📁 Put a clip in **Videos → Edit Me**. | 💬 Say **“edit my video”**. | ▶️ Open **Videos → Edit Me → Finished**. |

Try “Make this into a Reel”, “Keep the whole take and add captions”, or “Show the price when I say it”. You can also give your agent a clip's path.

## 🎞️ Pick a style

| Format | Good for | Example | Preview |
| --- | --- | --- | --- |
| Talking head | A story, tip, or explanation | [Talking-head example](skills/video-editor/examples/talking-head/plan.json) | <img src="docs/images/talking-head.jpg" width="90" alt="Talking head preview"> |
| Promo | A product demo, an offer or a price | [Promo example](skills/video-editor/examples/promo/plan.json) | <img src="docs/images/promo.jpg" width="90" alt="Promo preview"> |
| Listicle | Steps, tips or a recap | [Listicle example](skills/video-editor/examples/listicle/plan.json) | <img src="docs/images/listicle.jpg" width="90" alt="Listicle preview"> |
| Room tour | Walking through a room and pointing out features | [Malay room-tour example](skills/video-editor/examples/room-tour/plan.json) | <img src="docs/images/room-tour.jpg" width="90" alt="Room tour preview"> |

## 🎨 Make it yours

Set your language, destination app and accent colour the first time. You can change them anytime. Ask your agent to keep every take or check with you before picking an opening. Exports fit TikTok, Reels and YouTube Shorts in portrait. The editor can work from portrait, square or landscape footage. English and Malay have editing hints, and Whisper can transcribe other languages.

## 🧰 Help

**Something failed?** Ask your agent to run `ve doctor` and share the report when opening an issue.

**Where does my footage go?** Editing and transcription happen on your computer. Setup downloads tools, fonts and models. Use music from a local file you have permission to use.

**Can I attach a video to a chat app?** This release supports local agents on your computer. Chat app editing is planned for later.

<details>
<summary>Updates and technical notes</summary>

Run `ve update` to pull a fast-forward update and refresh the installed skill. See the [manual QA checklist](docs/manual-qa.md) and the [platform references](docs/platform-sources.md).

</details>

## 🙌 Credits

The room-tour preset and original workflow come from [khai-editor](https://github.com/enquirykhai-blip/khai-editor), used with the author's permission. The editor includes code from [claude-shorts](https://github.com/Ansub/claude-shorts) by Ansub Khan, under MIT.

[MIT license](LICENSE) · [Third-party credits](THIRD_PARTY.md)
