"""Remove burned-in white word captions (e.g. a CapCut/TikTok auto-caption already on the clip) from a fixed box:
mask thin bright strokes (white top-hat) + their shadow,
then cv2.inpaint, so the shirt/wall texture around the letters stays sharp (delogo leaves a blurred box).
Run with the video-editor Python environment.
Usage: dewm.py in.mp4 out.mov [--box x0,x1,y0,y1] [--fps 30]       -> cleaned ProRes copy
       dewm.py in.mp4 preview.png t1,t2,... [--box ...]           -> before/after strips"""
import os, subprocess, sys
from pathlib import Path

import cv2
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import find_tool

FF = find_tool("ffmpeg")

args = sys.argv[1:]
def opt(name, default):
    if name in args:
        k = args.index(name); v = args[k + 1]; del args[k:k + 2]; return v
    return default
X0, X1, Y0, Y1 = (int(v) for v in opt("--box", "370,710,1110,1190").split(","))  # box around the burned word
FPS = opt("--fps", "30")
src, dst = args[0], args[1]
W, H = 1080, 1920
K = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))


def clean(f):
    roi = f[Y0:Y1, X0:X1]
    g = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, K)
    m = ((th > 35) & (g > 175)).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((11, 11), np.uint8))
    f[Y0:Y1, X0:X1] = cv2.inpaint(roi, m, 6, cv2.INPAINT_NS)
    return f

if len(args) > 2:
    outs = []
    for t in args[2].split(","):
        raw = subprocess.run([FF, "-v", "error", "-ss", t, "-i", src, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        f = np.frombuffer(raw, np.uint8).reshape(H, W, 3).copy()
        ya, yb = max(0, Y0 - 70), min(H, Y1 + 70)
        a = f[ya:yb].copy(); b = clean(f)[ya:yb]
        outs.append(np.hstack([a, b]))
    ok, data = cv2.imencode(".png", cv2.cvtColor(np.vstack(outs), cv2.COLOR_RGB2BGR))
    if not ok:
        raise RuntimeError("Could not encode the dewm preview")
    Path(dst).write_bytes(data.tobytes())
    sys.exit()

dec = subprocess.Popen([FF, "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", FPS,
                        "-i", "-", "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "prores_ks", "-profile:v", "2",
                        "-c:a", "pcm_s16le", dst], stdin=subprocess.PIPE)
n = 0
while True:
    raw = dec.stdout.read(W * H * 3)
    if len(raw) < W * H * 3: break
    enc.stdin.write(clean(np.frombuffer(raw, np.uint8).reshape(H, W, 3).copy()).tobytes()); n += 1
enc.stdin.close(); enc.wait(); print(n, "frames")
