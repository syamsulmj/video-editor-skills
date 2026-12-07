"""User directories and native executables."""
import os
from pathlib import Path
import shutil
import sys

_MAC_TOOL_DIRS = (Path('/opt/homebrew/bin'), Path('/usr/local/bin'))


def config_dir() -> Path:
    return Path(os.environ.get("VE_HOME", "~/.config/video-editor")).expanduser()


def cache_dir() -> Path:
    return Path(os.environ.get("VE_CACHE", "~/.cache/video-editor")).expanduser()


def venv_python() -> Path:
    relative = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return cache_dir().joinpath("venv", *relative)


def find_tool(name: str) -> str:
    candidates = (f"{name}.exe", name) if os.name == "nt" and not name.endswith(".exe") else (name,)
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    directories = (cache_dir() / "bin",)
    if sys.platform == "darwin":
        directories += _MAC_TOOL_DIRS
    for directory in directories:
        for candidate in candidates:
            local = directory / candidate
            if local.is_file() and os.access(local, os.X_OK):
                return str(local)
    raise FileNotFoundError(
        f"{name} is not installed yet. Run the setup script: bash setup.sh (macOS/Linux) or setup.ps1 (Windows)."
    )


def skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def fonts_dir() -> Path:
    return cache_dir() / "fonts"


def face_model_path() -> Path:
    return cache_dir() / "models" / "face_detection_yunet_2023mar.onnx"
