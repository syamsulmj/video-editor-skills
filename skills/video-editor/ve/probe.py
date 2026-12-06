"""Read the displayed geometry and timing of a source clip."""
from fractions import Fraction
import json
import subprocess

from .paths import find_tool


def parse_probe(ffprobe_json: dict) -> dict:
    streams = ffprobe_json["streams"]
    video = next((stream for stream in streams if stream["codec_type"] == "video"
                  and not stream.get("disposition", {}).get("attached_pic")), None)
    if video is None:
        raise ValueError("The file has no video stream.")
    width, height = video["width"], video["height"]
    rotation = next(
        (item["rotation"] for item in video.get("side_data_list", []) if "rotation" in item),
        video.get("tags", {}).get("rotate", 0),
    )
    if round(float(rotation)) % 180 == 90:
        width, height = height, width
    orientation = "square" if abs(width - height) / max(width, height) < 0.05 else (
        "portrait" if height > width else "landscape"
    )
    fps = video.get("r_frame_rate") or "0/0"
    if fps in ("0/0", "0"):
        fps = video.get("avg_frame_rate") or "0/0"
    if fps == "0/0" or not Fraction(fps):
        raise ValueError("Could not determine the video frame rate.")
    duration = ffprobe_json.get("format", {}).get("duration")
    if duration in (None, "N/A"):
        duration = video.get("duration", 0)
    return {
        "width": width, "height": height, "fps": fps, "duration": float(duration),
        "has_audio": any(stream["codec_type"] == "audio" for stream in streams),
        "orientation": orientation,
    }


def probe(path: str) -> dict:
    result = subprocess.run(
        [find_tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
    )
    return parse_probe(json.loads(result.stdout))
