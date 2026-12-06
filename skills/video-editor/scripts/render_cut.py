#!/usr/bin/env python3
"""Render frame-aligned source ranges to a vertical H.264 cut with PCM audio."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess

from platform_tools import find_tool
from ve.probe import probe
from ve.reframe import reframe_filter


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip")
    parser.add_argument("work", type=Path)
    parser.add_argument("--reframe", choices=("auto", "fill", "fit"), default="auto")
    parser.add_argument("--face-cx", type=float)
    args = parser.parse_args()

    segments = json.loads((args.work / "segments.json").read_text(encoding="utf-8"))
    info = probe(args.clip)
    frame_rate = info["fps"]
    fps = Fraction(frame_rate)
    inputs = ["-i", args.clip]
    audio = "0:a:0"
    if not info["has_audio"]:
        inputs += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        audio = "1:a:0"

    parts = []
    pairs = []
    for index, segment in enumerate(segments):
        first, last = segment["sf"], segment["ef"]
        start, end = float(first / fps), float(last / fps)
        parts.extend((
            f"[0:v:0]fps={frame_rate},trim=start_frame={first}:end_frame={last},setpts=PTS-STARTPTS[v{index}]",
            f"[{audio}]atrim=start={start:.6f}:end={end:.6f},asetpts=PTS-STARTPTS[a{index}]",
        ))
        pairs.append(f"[v{index}][a{index}]")
    parts.append("".join(pairs) + f"concat=n={len(pairs)}:v=1:a=1[cv][ca]")
    reframe = reframe_filter(info["width"], info["height"], mode=args.reframe, face_cx=args.face_cx)
    parts.append(f"[cv]{reframe},format=yuv420p,setsar=1[ov]")

    output = args.work / "cut.mov"
    subprocess.run([
        find_tool("ffmpeg"), "-y", "-v", "error", *inputs, "-filter_complex_threads", "2",
        "-filter_complex", ";".join(parts), "-map", "[ov]", "-map", "[ca]", "-r", frame_rate,
        "-c:v", "libx264", "-threads", "2", "-crf", "12", "-preset", "fast",
        "-c:a", "pcm_s16le", "-ar", "48000", str(output),
    ], check=True)
    frames = int(subprocess.check_output([
        find_tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets",
        "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(output),
    ], text=True, encoding="utf-8"))
    expected = sum(s["ef"] - s["sf"] for s in segments)
    print(f"{output}: {frames} frames (expected {expected}) at {frame_rate}")
    if frames != expected:
        raise SystemExit("frame count mismatch")


if __name__ == "__main__":
    main()
