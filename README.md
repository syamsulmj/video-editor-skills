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

**Using Claude or ChatGPT in a web browser?** A chat app in the browser cannot install software on your computer. Use the three steps below, or open Claude Code or Codex on your computer and paste the sentence above.

<details>
<summary>🧰 Install it yourself: three steps</summary>

1. **Download** this repository (green **Code** button, then **Download ZIP**) and unzip it. Or clone it with git.
2. **Open the installer.** On Mac, double-click [Install.command](Install.command). On Windows, double-click [Install.bat](Install.bat). On Linux, run `bash setup.sh` in the folder. It adds video tools and a speech model: allow about 1–2 GB and 5–10 minutes.
3. **Check it.** Open Claude Code or Codex in the folder and say "run ve doctor". It should end with "Everything is ready."

The installer checks your computer first. A strong computer gets everything. A small one (a basic laptop or a rented server with little memory) gets the **lite** setup: it works the same, just in smaller steps, and the AI voice stays off. No admin rights? It installs inside your own folder.

</details>

## 🎬 Your first edit in three steps

| 1. Drop it in | 2. Say what you want | 3. Pick up the finished video |
| --- | --- | --- |
| 📁 Put a clip in **Videos → Edit Me**. | 💬 Say **“edit my video”**. | ▶️ Open **Videos → Edit Me → Finished**. |

Try “Make this into a Reel”, “Keep the whole take and add captions”, or “Show the price when I say it”. You can also give your agent a clip's path.

## 📱 Make a promo without a camera

No footage? You can still get a promo for your shop, product or app. Tell your agent what you sell and give it your website. It collects your logo, colours and tagline, writes a short storyboard for you to approve, and builds a 30-second vertical video: a dark "problem" half, a bright "solution" half, moving captions word by word, sound effects and music. It also makes two or three different openings so you can see which one grabs you.

Try: “Make me a 30-second promo for my shop, I have no camera.” The first time, it may ask to add a small browser tool (about 300 MB). See the [promo playbook](docs/promo-playbook.md) for how it decides what to show.

## 🎙️ Record your voiceover

A real voice beats a computer voice, especially if you mix languages. Your phone is enough:

1. Your agent gives you a short script with a note on how to say each line.
2. Open **Voice Memos**, switch quality to **Lossless**, and read each line twice in a quiet, soft room.
3. Send the file to your computer and tell your agent where it is.

It picks the best take of each line, removes the dead air, fixes the sound and times the video to your voice. Full steps are in the [recording guide](docs/recording-guide.md).

## 🎞️ Pick a style

| Format | Good for | Example | Preview |
| --- | --- | --- | --- |
| Talking head | A story, tip, or explanation | [Talking-head example](skills/video-editor/examples/talking-head/plan.json) | <img src="docs/images/talking-head.jpg" width="90" alt="Talking head preview"> |
| Promo | A product demo, an offer or a price | [Promo example](skills/video-editor/examples/promo/plan.json) | <img src="docs/images/promo.jpg" width="90" alt="Promo preview"> |
| Explainer | Teaching to camera from a script, with explain cues | [Explainer example](skills/video-editor/examples/explainer/plan.json) | Cues show as cards for now |
| Listicle | Steps, tips or a recap | [Listicle example](skills/video-editor/examples/listicle/plan.json) | <img src="docs/images/listicle.jpg" width="90" alt="Listicle preview"> |
| Promo, no camera | A shop, product or app when you have no footage | [Motion-promo example](skills/video-editor/examples/motion-promo/plan.json) | Made from animated scenes |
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
