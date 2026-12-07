# Install Video Editor for a user

Use these steps when someone asks you to install the skill from a repository link.

**Can you run commands on their computer?** If you are a chat app in a browser (claude.ai or ChatGPT in the browser), you cannot install software. Say so plainly, do not pretend, and send the user to the three-step manual guide in the [README](README.md) ("Install it yourself: three steps"). Everything below is for agents that can run commands (Claude Code, Codex, a local agent).

## Step 1: Get the files and check the machine

Clone the repository once into a permanent user-owned folder such as `~/video-editor-skills` or `%USERPROFILE%\video-editor-skills`. Reuse an existing checkout. Then check the machine with the Python that is already there (nothing needs installing for this):

- macOS or Linux: `python3 skills/video-editor/ve.py profile machine`
- Windows: `py -3 skills\video-editor\ve.py profile machine`

It prints one line, for example `lite profile: linux server, 6 cores, 5 GB RAM, no GPU, no admin access`.

| Profile | When | What it means |
| --- | --- | --- |
| `full` | 12 GB or more of memory, or an Apple Silicon Mac with 8 GB or more | Everything, including the optional AI guide voice |
| `lite` | Less memory, or a server with no graphics chip | Edits and promos work. Renders run in small pieces, speech uses fewer threads, the AI voice stays off (record a voice on a phone instead) |

The user can override the pick: `ve profile set machine full` or `lite`.

## Step 2: Run the installer

Tell the user what it adds: FFmpeg, Python tools and a speech model (about 1 to 2 GB, 5 to 10 minutes). Mention any prompt before it appears.

- macOS or Linux: `bash setup.sh`
- Windows: `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`

**No sudo?** Nothing to decide: on Linux the script tries `sudo` and falls back by itself to an install inside `~/.cache/video-editor` (a checksum-checked static FFmpeg, a Python environment, cmake from pip). It still needs `git`, `gcc`, `g++`, `make` and `curl` on the machine, and `libcairo2` for vector images; if one is missing it says which. Force this path with `VE_NO_ROOT=1`.

**Promos without a camera** need a browser renderer (Node.js 18 or newer, then about 300 MB). Setup installs it by itself on `full` and offers it on `lite`. Set `VE_MOTION=1` to force it or `VE_MOTION=0` to skip it. Add it later with `ve motion setup`.

Homebrew or Linux system packages can ask for a password, and WinGet can show an administrator prompt.

## Step 3: Make `ve doctor` green

Run `ve doctor` (it is in `~/.cache/video-editor/bin`; on Windows the wrapper is `ve.cmd`). Explain each fix it reports, resolve it with the user, and rerun until it says "Everything is ready." Also check the skill was registered in `~/.claude/skills/video-editor` and `~/.agents/skills/video-editor`. Older Codex clients may need the same link in `~/.codex/skills`. Other agents can read [AGENTS.md](AGENTS.md).

## Step 4: One-minute demo

Prove it works with something the user can see:

```
ve motion stills skills/video-editor/examples/motion-promo/plan.json --work ~/ve-demo
```

This draws a few frames of a made-up shop promo in about ten seconds. Show the user the pictures in `~/ve-demo/motion/stills`. (If the browser renderer is not installed on a `lite` machine, skip this and use their own clip instead.)

Finish in one line with the actual folder: "Drop your video in Videos → Edit Me and say 'edit my video'. No video? Tell me about your product and I will make a promo."

When a fresh agent session is needed for skill discovery, tell the user after setup succeeds. Headless Linux users can use a named inbox and shell access to its Finished folder.
