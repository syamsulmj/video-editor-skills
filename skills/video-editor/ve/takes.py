"""Takes recorded by the teleprompter: WORK/takes/line-NN-take-KK.ext (line 0 is a take of the whole script)."""
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile

from .paths import find_tool

EXTENSIONS = {"video/mp4": "mp4", "video/quicktime": "mov", "video/webm": "webm"}
GAP, FPS = 0.3, 30
LOUDNESS = "loudnorm=I=-14:TP=-1.5:LRA=11"
PICTURE = f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps={FPS},format=yuv420p"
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


def _run(take: Path, *command: str) -> subprocess.CompletedProcess:
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        reason = "\n".join(result.stderr.strip().splitlines()[-3:])
        raise RuntimeError(f"Could not read {take.name}:\n{reason}")
    return result


def _has_audio(take: Path) -> bool:
    result = _run(take, find_tool("ffprobe"), "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                  "-of", "csv=p=0", str(take))
    return bool(result.stdout.strip())


def _loudness(take: Path) -> str:
    """The second-pass loudnorm filter for this take, or nothing for a silent one."""
    log = _run(take, find_tool("ffmpeg"), "-hide_banner", "-i", str(take), "-vn", "-af",
               f"{LOUDNESS}:print_format=json", "-f", "null", "-").stderr
    measured = json.loads(log[log.rindex("{"):log.rindex("}") + 1])
    keys = {"measured_I": "input_i", "measured_TP": "input_tp", "measured_LRA": "input_lra",
            "measured_thresh": "input_thresh", "offset": "target_offset"}
    if not all(math.isfinite(float(measured[value])) for value in keys.values()):
        return ""
    return LOUDNESS + "".join(f":{key}={measured[value]}" for key, value in keys.items()) + ","


def _part(take: Path, out: Path, gap: float) -> None:
    """One take as 1080x1920 at 30 fps with 48 kHz sound exactly as long as the picture, then `gap` of quiet.
    ffmpeg turns the picture upright from the rotation the phone recorded."""
    picture = out.with_suffix(".mp4")
    _run(take, find_tool("ffmpeg"), "-y", "-v", "error", "-i", str(take), "-map", "0:v:0", "-vf",
         f"{PICTURE},tpad=stop_mode=clone:stop_duration={gap}", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         str(picture))
    frames = _run(take, find_tool("ffprobe"), "-v", "error", "-count_packets", "-select_streams", "v:0",
                  "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(picture)).stdout
    samples = int(frames.strip().strip(",")) * (48000 // FPS)
    command = [find_tool("ffmpeg"), "-y", "-v", "error", "-i", str(picture)]
    if _has_audio(take):
        command += ["-i", str(take)]
        sound = f"[1:a:0]{_loudness(take)}aresample=48000:async=1:first_pts=0,"
    else:
        command += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        sound = "[1:a]"
    graph = f"{sound}aformat=channel_layouts=stereo,apad=whole_len={samples},atrim=end_sample={samples}[a]"
    _run(take, *command, "-filter_complex", graph, "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "pcm_s16le",
         str(out))
    picture.unlink()


def join(work: Path, line_texts: list[str]) -> tuple[Path, list[str]]:
    """Every take of every line, in line then take order, as WORK/recording.mp4. Returns it with a report."""
    found = saved(work)
    chosen = [path for line, entries in found.items() if line <= len(line_texts) for _, path in entries]
    if not chosen:
        raise ValueError(f"No takes in {takes_dir(work)}. Record with ve prompter script.json --record --work {work}")
    report = [f"Joined {path.name}" for path in chosen]
    report += [f"Left out {path.name}: the script has {len(line_texts)} lines."
               for line, entries in found.items() if line > len(line_texts) for _, path in entries]
    if 0 not in found:
        report += [f'No take of line {number} "{text}"'
                   for number, text in enumerate(line_texts, 1) if number not in found]
    elif any(0 < line <= len(line_texts) for line in found):
        report.append("There are takes of the whole script and of single lines. ve script match reads forwards, so "
                      "after picking a single-line take it can miss later lines; check what it reports.")
    out = Path(work) / "recording.mp4"
    with tempfile.TemporaryDirectory(dir=work, prefix=".join-") as temporary:
        folder = Path(temporary)
        parts = []
        for number, take in enumerate(chosen, 1):
            parts.append(f"part-{number:03d}.mov")
            _part(take, folder / parts[-1], GAP if number < len(chosen) else 0)
        (folder / "parts.txt").write_text("".join(f"file '{part}'\n" for part in parts), encoding="utf-8")
        _run(out, find_tool("ffmpeg"), "-y", "-v", "error", "-f", "concat", "-i", str(folder / "parts.txt"),
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(folder / "joined.mp4"))
        os.replace(folder / "joined.mp4", out)
    return out, report
