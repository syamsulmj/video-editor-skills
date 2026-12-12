"""Takes recorded by the teleprompter: WORK/takes/line-NN-take-KK.ext (line 0 is a take of the whole script)."""
from pathlib import Path
import re

EXTENSIONS = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}
_NAME = re.compile(r"line-(\d+)-take-(\d+)\.(?:mp4|mov|webm)")


def takes_dir(work: Path) -> Path:
    return Path(work) / "takes"


def name(line: int, take: int, extension: str) -> str:
    return f"line-{line:02d}-take-{take:02d}.{extension}"


def saved(work: Path) -> dict[int, list[tuple[int, Path]]]:
    """Every take in the work folder: {line: [(take, path), ...]}, both in number order."""
    found = {}
    folder = takes_dir(work)
    for path in folder.iterdir() if folder.is_dir() else []:
        match = _NAME.fullmatch(path.name)
        if match and path.is_file():
            found.setdefault(int(match[1]), []).append((int(match[2]), path))
    return {line: sorted(found[line]) for line in sorted(found)}
