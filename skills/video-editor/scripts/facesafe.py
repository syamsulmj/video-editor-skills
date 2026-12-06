"""Caption safe zone: move any caption line that would sit on the speaker's face to just under the chin.
Usage: facesafe.py <work>      (reads cut.mov, words_cut.json, chunks.json; writes "ys" into chunks.json)

For each caption line it reads its start, middle and end frame (half size, all in one ffmpeg pass), finds
the face with YuNet, and moves an overlapping caption to just below the lowest chin seen. A chin too low for that (caption would pass y 1560, where TikTok's own text starts) puts the
line above the head instead. Lines with no face (back turned, close-ups of things) keep the default y.
"""
import json, os, subprocess, sys
from pathlib import Path
from statistics import median
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import find_tool
from faces import FaceDetector
from layout import load as load_layout

def face_centre(clip):
    from ve.probe import probe

    info = probe(clip)
    detector = FaceDetector()
    width = max(2, round(info["width"] * 480 / max(info["width"], info["height"])))
    height = max(2, round(info["height"] * 480 / max(info["width"], info["height"])))
    centres = []
    for i in range(12):
        time = info["duration"] * (i + .5) / 12
        raw = subprocess.check_output([
            find_tool("ffmpeg"), "-v", "error", "-ss", str(time), "-i", clip,
            "-frames:v", "1", "-vf", f"scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ])
        if len(raw) == width * height * 3:
            box = detector.largest(Image.frombytes("RGB", (width, height), raw))
            if box:
                centres.append((box[2] + box[3]) / (2 * width))
    if centres:
        print(median(centres))


if sys.argv[1] == "--face-cx-only":
    face_centre(sys.argv[2])
    sys.exit(0)


work = sys.argv[1]
FF = find_tool("ffmpeg")
words = json.load(open(os.path.join(work, "words_cut.json"), encoding="utf-8"))
cfg = json.load(open(os.path.join(work, "chunks.json"), encoding="utf-8"))
L = load_layout(work)
CY = cfg.get("y", L["caption_y"] if Path(work, "layout.json").is_file() else 1300 if cfg.get("style") == "karaoke" else 1200)
BAND, LOW, MARGIN = 46, L["caption_low"], 64  # half caption height, lowest allowed centre, chin -> caption centre

FP = find_tool("ffprobe")
src = os.path.join(work, "cut.mov")
n_, d_ = (subprocess.run([FP, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", src],
                         capture_output=True, text=True, check=True).stdout.strip().split("/") + ["1"])[:2]
fps = float(n_) / float(d_)
SCALE = 2  # frames are read at half size (540x960): one decode pass instead of a seek per frame
want = {}
for k, ids in enumerate(cfg["chunks"]):
    a, b = words[ids[0]][0], words[ids[-1]][1]
    for t in (a + 0.05, (a + b) / 2, max(a + 0.05, b - 0.05)):
        want.setdefault(int(round(t * fps)), set()).add(k)
# One decode pass avoids an ffmpeg select expression with hundreds of frame numbers.
faces = [[] for _ in cfg["chunks"]]
if want:
    detector = FaceDetector()
    frame_count = max(want) + 1
    command = [FF, "-v", "error", "-i", src, "-vf", "scale=540:960",
               "-frames:v", str(frame_count), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as dec:
        try:
            for n in range(frame_count):
                buf = dec.stdout.read(540 * 960 * 3)
                if len(buf) < 540 * 960 * 3:
                    break
                if n in want:
                    box = detector.largest(Image.frombytes("RGB", (540, 960), buf))
                    if box is not None:
                        for k in want[n]:
                            faces[k].append((box[0] * SCALE, box[1] * SCALE))
            if dec.wait():
                raise subprocess.CalledProcessError(dec.returncode, command)
        finally:
            if dec.poll() is None:
                dec.kill()
ys, moved = {}, []
for k, boxes in enumerate(faces):
    if not boxes: continue
    top, chin = min(b[0] for b in boxes), max(b[1] for b in boxes)
    if CY + BAND < top - 10 or CY - BAND > chin: continue  # caption clear of the face already
    y = int(chin + MARGIN)
    if y > LOW: y = int(max(300, top - MARGIN))  # face too low: put it above the head
    ys[str(k)] = y; moved.append(k)
cfg["ys"] = ys
json.dump(cfg, open(os.path.join(work, "chunks.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"{len(moved)} of {len(cfg['chunks'])} lines moved off the face: " + ", ".join(f"{k}->{ys[str(k)]}" for k in moved))
