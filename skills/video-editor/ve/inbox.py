"""Manage the drop folder and choose an unused export name."""
import os
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")
_FINAL = re.compile(r" - final(?: v\d+)?$", re.IGNORECASE)


def inbox_dir(profile: dict) -> Path:
    root = Path(profile["inbox"]).expanduser()
    for name in ("Finished", ".work"):
        (root / name).mkdir(parents=True, exist_ok=True)
    return root


def _base(stem):
    return _FINAL.sub("", stem)


def pending(inbox: Path) -> list[Path]:
    finished = inbox / "Finished"
    exported = {_base(path.stem).casefold() for path in finished.iterdir()
                if path.is_file() and path.suffix.casefold() == ".mp4" and _FINAL.search(path.stem)} if finished.is_dir() else set()
    media = [path for path in inbox.iterdir()
             if path.is_file() and not path.name.startswith(".") and path.suffix.casefold() in VIDEO_EXT
             and _base(path.stem).casefold() not in exported]
    return sorted(media, key=lambda path: (path.stat().st_mtime_ns, path.name.casefold()))


def next_export_path(inbox: Path, stem: str) -> Path:
    finished = inbox / "Finished"
    existing = {path.name.casefold() for path in finished.iterdir()} if finished.is_dir() else set()
    base = f"{_base(stem)} - final"
    path = finished / f"{base}.mp4"
    version = 2
    while path.name.casefold() in existing:
        path = finished / f"{base} v{version}.mp4"
        version += 1
    return path


def trash(path: Path) -> None:
    try:
        from send2trash import send2trash
    except ImportError as exc:
        raise RuntimeError("Trash support is missing. Please run ve doctor.") from exc
    path = Path(path).absolute()
    headless = sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if not headless:
        try:
            send2trash(str(path))
            return
        except OSError:
            if not sys.platform.startswith("linux"):
                raise
    root = path.parent.parent if path.parent.name.casefold() == "finished" else path.parent
    folder = root / ".trash"
    folder.mkdir(exist_ok=True)
    destination = folder / f"{path.stem}-{uuid4().hex[:8]}{path.suffix}"
    shutil.move(str(path), str(destination))
