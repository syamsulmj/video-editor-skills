"""Sound effects on the cards' key moments, three kinds only. Usage: clicks.py <work> <in.mp4> <out.mp4>

Reads <work>/scenes.json. "whoosh" when a white card enters (headline, tiles, checklist, cta), "pop" when a small
thing appears (pill, tile, checklist row, headline pill), "ding" on a confirm (tiles tick, CTA button). Headline words
fading in stay silent: one sound on every word was too busy, and one sound type everywhere was too samey.
Writes <work>/clicks.json (the events) and <work>/clicks.wav, mixes them under the voice, video stream copied.
"""
import json, math, os, random, struct, subprocess, sys, wave
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import find_tool

work, src, out = sys.argv[1:4]
FF = find_tool("ffmpeg")
FP = find_tool("ffprobe")
SR, GAP = 48000, 0.15

ev = []
for s in json.load(open(os.path.join(work, "scenes.json"), encoding="utf-8"))["scenes"]:
    k = s["type"]
    if k == "hook":
        ev.append((max(0.0, s.get("t0", 0.0)) + 0.16, "whoosh"))  # whoosh lands in the first frames, not before the video
        if s.get("pill"): ev.append((s["pill"]["t"], "pop"))
    elif k == "headline":
        ev.append((s["t0"], "whoosh"))
        if s.get("pill"): ev.append((s["pill"]["t"], "pop"))
    elif k == "pill":
        ev.append((s["t0"], "pop"))
    elif k == "strike":
        ev += [(s["from"]["t"], "whoosh"), (s["from"]["strike_t"], "pop"), (s["to"]["t"], "ding")]
    elif k == "tiles":
        ev.append((s["t0"], "whoosh")); ev += [(i["t"], "pop") for i in s["items"]]
        if s.get("tick_t") is not None: ev.append((s["tick_t"], "ding"))
    elif k == "bars":
        ev.append((s["t0"], "whoosh")); ev += [(r["fill_t"], "pop") for r in s["rows"]]
    elif k == "checklist":
        ev.append((s["t0"], "whoosh")); ev += [(r["t"], "pop") for r in s["rows"]]
    elif k == "cta":
        ev.append((s["t0"], "whoosh"))
        if s.get("button_t") is not None: ev.append((s["button_t"], "ding"))

# one sound per moment; whoosh beats ding beats pop at the same time
rank = {"whoosh": 0, "ding": 1, "pop": 2}
keep = []
for t, kind in sorted(ev, key=lambda e: (e[0], rank[e[1]])):
    if keep and t - keep[-1][0] < GAP: continue
    keep.append((round(t, 3), kind))
json.dump(keep, open(os.path.join(work, "clicks.json"), "w"))
random.seed(7)


def whoosh():
    # noise through a state-variable band-pass whose centre sweeps 400 -> 3600 Hz, sin^2 envelope, 0.32 s
    n = int(SR * 0.32); y = []; lp = bp = 0.0
    for i in range(n):
        f = 2 * math.sin(math.pi * (400 + 3200 * (i / n) ** 1.5) / SR)
        hp = (random.random() * 2 - 1) - lp - 0.6 * bp; bp += f * hp; lp += f * bp
        y.append(bp * math.sin(math.pi * i / n) ** 2)
    m = max(abs(v) for v in y); return [0.35 * v / m for v in y]


def pop():
    # sine dropping ~1000 -> 300 Hz in a few ms, 1 ms attack
    n = int(SR * 0.09); ph = 0.0; y = []
    for i in range(n):
        t = i / SR; ph += 2 * math.pi * (300 + 700 * math.exp(-t * 60)) / SR
        y.append(0.55 * math.sin(ph) * math.exp(-t * 45) * min(1, i / 48))
    return y


def ding():
    # G6 bell with two partials, 0.7 s ring
    n = int(SR * 0.7)
    return [0.22 * (math.sin(2 * math.pi * 1568 * i / SR) + 0.5 * math.sin(2 * math.pi * 2352 * i / SR)
                    + 0.25 * math.sin(2 * math.pi * 3136 * i / SR)) * math.exp(-i / SR * 7) * min(1, i / 96) for i in range(n)]


SND = {"whoosh": (whoosh(), -0.16), "pop": (pop(), 0.0), "ding": (ding(), 0.0)}  # whoosh peaks on the card's entry
dur = float(subprocess.check_output([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]))
buf = [0.0] * int(SR * (dur + 1))
for t, kind in keep:
    s, off = SND[kind]; o = max(0, int((t + off) * SR))
    for i, a in enumerate(s):
        if o + i < len(buf): buf[o + i] += a
w = wave.open(os.path.join(work, "clicks.wav"), "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32767)) for x in buf)); w.close()

# sfx ~ -11 dBFS peak under a -14 LUFS voice; limiter keeps true peak at -1 dB
subprocess.run([FF, "-v", "error", "-y", "-i", src, "-i", os.path.join(work, "clicks.wav"), "-filter_complex",
                "[1:a]volume=0.5,aformat=channel_layouts=stereo[c];[0:a][c]amix=inputs=2:normalize=0:duration=first,"
                "alimiter=limit=0.89:level=false[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
                "-b:a", "192k", "-movflags", "+faststart", out], check=True)
print(f"{len(keep)} sounds {dict(Counter(k for _, k in keep))} -> {out}")
