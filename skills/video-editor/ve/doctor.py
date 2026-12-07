"""Check the local editor installation."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from . import machine, motion, profile
from .models import MODELS, choose_model, model_file
from .paths import cache_dir, face_model_path, find_tool, fonts_dir, skill_dir, venv_python


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""
    fix: str = ""


def setup_command() -> str:
    if os.name == "nt":
        return "powershell -ExecutionPolicy Bypass -File setup.ps1"
    return "bash setup.sh"


def inbox_path(settings):
    return Path(settings["inbox"]).expanduser()


def run_checks(runner=subprocess.run, which=shutil.which) -> list[Check]:
    results = []
    install = f"Run {setup_command()}."
    settings, warnings = profile.load()

    def check(name, action, fix=install):
        try:
            problem = action()
        except Exception as exc:
            problem = str(exc)
        results.append(Check(name, not problem, problem or "", fix if problem else ""))
        return not problem

    def tool(name):
        if which is shutil.which:
            return find_tool(name)
        return which(name)

    def execute(command):
        result = runner(command, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or f"{command[0]} exited with code {result.returncode}.")
        return result.stdout

    def encoders():
        ffmpeg = tool("ffmpeg")
        if not ffmpeg:
            return "FFmpeg is needed for this check."
        output = execute([ffmpeg, "-hide_banner", "-encoders"])
        missing = [codec for codec in ("libx264", "aac", "prores_ks") if not re.search(rf"\b{codec}\b", output)]
        return f"Missing encoders: {', '.join(missing)}." if missing else ""

    def model_present():
        name = choose_model(settings, 0)
        path = model_file(name)
        if not path.is_file() or path.stat().st_size < MODELS[name]["approx_mb"] * 500_000:
            return f"Missing or incomplete model: {path}."
        return ""

    def imports():
        python = venv_python()
        if not python.is_file():
            return "The editor environment is missing."
        execute([str(python), "-c", "import PIL, cv2, numpy, send2trash, yt_dlp"])
        return ""

    def fonts():
        required = [skill_dir() / "assets/fonts/Inter.ttf"]
        required.extend(fonts_dir() / file for file in
                        ("NunitoSans.ttf", "NunitoSans-Italic.ttf", "InstrumentSerif-Italic.ttf", "NotoColorEmoji.ttf"))
        missing = [path.name for path in required if not path.is_file()]
        return f"Missing fonts: {', '.join(missing)}." if missing else ""

    def render():
        ffmpeg = tool("ffmpeg")
        if not ffmpeg:
            return "FFmpeg is needed to render."
        cache_dir().mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache_dir(), prefix="doctor-") as directory:
            output = str(Path(directory) / "doctor.mp4")
            execute([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x284:rate=12",
                     "-t", "2", "-c:v", "libx264", "-threads", "1", output])
        return ""

    check("Python 3.11+", lambda: "" if sys.version_info >= (3, 11) else "Install Python 3.11 or later.")
    check("ffmpeg", lambda: "" if tool("ffmpeg") else "FFmpeg is missing.")
    check("FFmpeg encoders", encoders)
    check("ffprobe", lambda: "" if tool("ffprobe") else "ffprobe is missing.")
    check("whisper-cli", lambda: "" if tool("whisper-cli") else "whisper-cli is missing.")
    check("Whisper model", model_present)
    check("Editor Python", lambda: "" if venv_python().is_file() else "The editor environment is missing.")
    check("Python packages", imports)
    check("YuNet face model", lambda: "" if face_model_path().is_file() else "The face model is missing.")
    check("Fonts", fonts)
    check("Profile", lambda: " ".join(warnings), "Review your settings with ve profile show.")
    check("Drop folder", lambda: "" if inbox_path(settings).is_dir() and os.access(inbox_path(settings), os.W_OK)
          else f"Create a writable folder at {inbox_path(settings)}.")
    check("Test render", render)
    info = machine.settings()
    results.append(Check("Machine profile", True, machine.summary(info)))
    missing = motion.renderer_status()
    if not missing:
        results.append(Check("Browser renderer", True, "ready for promos without a camera"))
    elif info["profile"] == "full":
        results.append(Check("Browser renderer", False, missing, "Run ve motion setup."))
    else:
        results.append(Check("Browser renderer", True, f"optional, not installed ({missing[:-1]}). Run ve motion setup if you want promos without a camera."))
    return results


def format_report(checks: list[Check]) -> str:
    lines = [(f"OK  {check.name}" + (f": {check.detail}" if check.detail else "")) if check.ok else f"FIX {check.name}: {check.detail} -> {check.fix}"
             for check in checks]
    count = sum(not check.ok for check in checks)
    lines.append(f"{count} things need fixing." if count else "Everything is ready.")
    return "\n".join(lines)
