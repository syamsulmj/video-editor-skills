"""Free disk space in work folders. The plan, transcript and settings always stay, so an edit can be redone."""
import json
from pathlib import Path
import shutil

RENDER_OUTPUTS = ("captions.mov", "composed.mp4", "music.wav", "music_synth.wav", "clicks.wav")  # every render rebuilds these
CUT_FILES = ("cut.mov", "cut_zoom.mov", "cut_grade.mov", "audio.wav")  # ve cut rebuilds these from the source clip
BUILD_DIRS = ("explain",)  # ve build redraws the animation frames


def _remove(path: Path) -> int:
    """Delete path and return the bytes freed. A link is removed itself; what it points at is never touched."""
    if path.is_symlink():
        path.unlink()
        return 0
    if path.is_dir():
        size = sum(p.stat().st_size for p in path.rglob("*") if p.is_file() and not p.is_symlink())
        shutil.rmtree(path)
        return size
    if path.is_file():
        size = path.stat().st_size
        path.unlink()
        return size
    return 0


def after_render(work: Path) -> int:
    """Drop what the next render rebuilds anyway; ve render still works straight after."""
    return sum(_remove(Path(work) / name) for name in RENDER_OUTPUTS)


def finished(work: Path) -> tuple[int, str | None]:
    """Keep only the plan, transcript and settings. Returns (bytes freed, why it was kept instead)."""
    work = Path(work)
    try:
        clip = json.loads((work / "source.json").read_text(encoding="utf-8")).get("clip")
    except (OSError, ValueError):
        clip = None
    if not clip or not Path(clip).is_file():
        return 0, "its source clip is gone, so the cut is the only copy of the edit"
    freed = after_render(work)
    freed += sum(_remove(work / name) for name in CUT_FILES + BUILD_DIRS)
    freed += sum(_remove(path) for path in sorted(work.glob("qa_*")))
    return freed, None


def work_folders(inbox: Path) -> list[Path]:
    """Work folders ve created under the drop folder (each has a source.json)."""
    root = Path(inbox).expanduser() / ".work"
    return sorted(p for p in root.iterdir() if (p / "source.json").is_file()) if root.is_dir() else []
