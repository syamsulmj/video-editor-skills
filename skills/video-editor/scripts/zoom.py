"""Punch-in on alternate cuts + a small ease-out push every 3 s. Usage: zoom.py <work> <fps>  (cut.mov -> cut_zoom.mov)"""
import json, os, subprocess, sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import find_tool

work, fps_s = sys.argv[1], sys.argv[2]
n_, d_ = (fps_s.split("/") + ["1"])[:2]; FPS = float(n_) / float(d_)
W, H = 1080, 1920
FF = find_tool("ffmpeg")
STEP, PUSH, RAMP, PUNCH = 3.0, 0.03, 0.5, 1.10
CX, CY = 540, 860  # zoom centre: upper body

bounds, rec = [], 0
for s in json.load(open(os.path.join(work, "segments.json"))):
    k = s["ef"] - s["sf"]; bounds.append((rec, rec + k)); rec += k


def ease_out(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3


def scale_at(f):
    for k, (a, b) in enumerate(bounds):
        if a <= f < b:
            t = (f - a) / FPS
            # the cut itself is the first move; after that push in a little every STEP seconds
            return (PUNCH if k % 2 else 1.0) + PUSH * sum(ease_out((t - j * STEP) / RAMP) for j in range(1, int(t // STEP) + 1))
    return 1.0


dec = subprocess.Popen([FF, "-v", "error", "-i", os.path.join(work, "cut.mov"), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       stdout=subprocess.PIPE)
enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", fps_s, "-i", "-",
                        "-i", os.path.join(work, "cut.mov"), "-map", "0:v", "-map", "1:a", "-c:a", "copy",
                        "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p",
                        os.path.join(work, "cut_zoom.mov")], stdin=subprocess.PIPE)
f = 0
while True:
    buf = dec.stdout.read(W * H * 3)
    if len(buf) < W * H * 3: break
    z = scale_at(f)
    if z > 1.0001:
        cw, ch = W / z, H / z
        x0 = min(max(CX - cw / 2, 0), W - cw); y0 = min(max(CY - ch / 2, 0), H - ch)
        buf = Image.frombytes("RGB", (W, H), buf).resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch)).tobytes()
    enc.stdin.write(buf); f += 1
enc.stdin.close(); enc.wait(); dec.wait()
print(f"{f} frames (expected {rec}) -> cut_zoom.mov")
