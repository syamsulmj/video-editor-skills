# Install Video Editor for a user

Use these steps when someone asks you to install the skill from a repository link.

1. Confirm which operating system and local agent the user is running. Use the provided repository URL. Clone it once into a permanent user-owned location such as `~/video-editor-skills` or `%USERPROFILE%\video-editor-skills`. Reuse an existing checkout of that repository if present.
2. Explain that the installer adds FFmpeg, Python tools, and a speech model. Mention any prompt before it appears. Homebrew or Linux system packages can need the user's password. WinGet can show a Windows administrator prompt.
3. From the checkout, run `bash setup.sh` on macOS or Linux. On Windows run `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`. Run setup directly in a user-approved local environment with access to the user directories and downloads.
4. Verify the installer registered `video-editor` in `~/.claude/skills/video-editor` for Claude Code and `~/.agents/skills/video-editor` for Codex. If an older Codex client only checks `~/.codex/skills`, put the same link or copy there. Other agents can use the checkout's [AGENTS.md](AGENTS.md) and read the skill directly.
5. Run `ve doctor`. The command is in `~/.cache/video-editor/bin` unless `VE_CACHE` was set. You can use its full path if the folder is outside PATH. On Windows the wrapper is `ve.cmd`. Explain each reported fix and resolve it with the user. Rerun the check after repairs.
6. Finish in one line with the actual folder path. For the default, say “Drop your video in Videos → Edit Me and say ‘edit my video’.”

When a fresh agent session is needed for skill discovery, tell the user after setup succeeds. Headless Linux users can use a named inbox and shell access to its Finished folder.
