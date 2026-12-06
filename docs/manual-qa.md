# Release checks on real machines

Run on macOS and Windows, then repeat the command-line flow on a headless Linux VPS.

- Install in a fresh user account through the one-line prompt. Repeat using the platform's manual installer.
- Restart Claude Code and Codex and confirm they find the skill. Record the discovered path. On older Codex clients, check the documented fallback if needed. Test the Claude Code desktop workflow as well.
- Run `ve doctor` through the user's agent. Confirm the native dependencies, downloaded models and test render.
- Edit a 30-second phone portrait clip, a landscape clip, a rotated portrait file and a silent clip, including a filename with spaces and accented characters.
- Confirm the export size, frame count, readable captions, audio and revision naming. Check the drop-folder and Trash behavior without a desktop on Linux.
- Run the [Malay accuracy check](whisper-malay-check.md) for small, turbo and large-v3 where the machine can accommodate them.
- Compare the published clips in the destination apps to check their interface margins.
