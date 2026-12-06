"""Clean, bright, neutral-warm grade, white balance measured per clip.
Usage: grade.py <work> <fps>                     (cut.mov -> cut_grade.mov)
       grade.py <work> preview t1,t2,...         (-> grade_prev.jpg: before on top, after below)

White balance: the near-white, low-saturation pixels (walls, marble, tiles) of 12 frames are averaged and the
channel gains pull them to neutral (clamped to +-12%). Then a brightening curve that lifts skin tones and
never pulls the low mids down (an S-curve made the user's skin look dark: "skin tone saya nampak hitam"), keeps
blacks and whites (no crush, no clip), +5% saturation and a faint midtone warmth that leaves the whites white.
The mids get extra lift when the clip's median brightness is low. Prints the numbers it chose.
"""
import os, subprocess, sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from editor_platform import find_tool

work, arg = sys.argv[1], sys.argv[2]
FF = find_tool("ffmpeg")
FP = find_tool("ffprobe")
src = os.path.join(work, "cut.mov")
dur = float(subprocess.run([FP, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                           capture_output=True, text=True).stdout.strip())


def frame(t, w=108, h=192):
    raw = subprocess.run([FF, "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", "-vf", f"scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return Image.frombytes("RGB", (w, h), raw)


whites, lumas = [], []
for k in range(12):
    px = frame(dur * (k + 0.5) / 12).tobytes()
    for r, g, b in zip(px[0::3], px[1::3], px[2::3]):
        y = 0.2126 * r + 0.7152 * g + 0.0722 * b
        lumas.append(y)
        if y > 150 and max(r, g, b) < 250 and max(r, g, b) - min(r, g, b) < 40:
            whites.append((r, g, b))
if len(whites) > 200:
    m = [sum(p[c] for p in whites) / len(whites) for c in range(3)]
    avg = sum(m) / 3
    gains = [min(1.12, max(0.88, avg / x)) for x in m]
else:  # no white surface to read: leave the balance alone
    gains = [1.0, 1.0, 1.0]
lumas.sort()
med = lumas[len(lumas) // 2] / 255
lift = min(0.06, max(0.0, (0.52 - med) * 0.5))  # darker clip -> more lift, a bright one gets none
mid = 0.5 + lift
curve = (f"0/0 0.06/0.055 0.25/{0.265 + lift * 0.8:.3f} 0.4/{0.43 + lift:.3f} 0.5/{0.53 + lift:.3f} "
         f"0.75/{0.785 + lift * 0.5:.3f} 0.88/0.915 1/1")  # skin (low mids) lifted, never pulled down; whites brighter
vf = (f"colorchannelmixer=rr={gains[0]:.4f}:gg={gains[1]:.4f}:bb={gains[2]:.4f},"
      f"curves=master='{curve}',eq=saturation=1.05,colorbalance=rm=0.01:bm=-0.01:rh=0:bh=0")
print(f"white pixels {len(whites)}, gains R{gains[0]:.3f} G{gains[1]:.3f} B{gains[2]:.3f}, median {med:.2f}, mid lift {lift:.3f}")

if arg == "preview":
    ts = [float(x) for x in sys.argv[3].split(",")]
    ins, parts = [], []
    for i, t in enumerate(ts):
        ins += ["-ss", f"{t:.3f}", "-i", src]
        parts.append(f"[{i}:v]scale=360:640,split[b{i}][g{i}];[g{i}]{vf}[a{i}]")
    n = len(ts)
    parts.append("".join(f"[b{i}]" for i in range(n)) + f"hstack=inputs={n}[top]" if n > 1 else "[b0]null[top]")
    parts.append("".join(f"[a{i}]" for i in range(n)) + f"hstack=inputs={n}[bot]" if n > 1 else "[a0]null[bot]")
    parts.append("[top][bot]vstack[out]")
    subprocess.run([FF, "-v", "error", "-y"] + ins + ["-filter_complex", ";".join(parts), "-map", "[out]",
                    "-frames:v", "1", os.path.join(work, "grade_prev.jpg")], check=True)
    print(os.path.join(work, "grade_prev.jpg"))
else:
    subprocess.run([FF, "-v", "error", "-y", "-i", src, "-vf", vf, "-c:a", "copy", "-c:v", "libx264", "-crf", "12",
                    "-preset", "fast", "-pix_fmt", "yuv420p", "-r", arg, os.path.join(work, "cut_grade.mov")], check=True)
    print("-> cut_grade.mov")
