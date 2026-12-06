"""Word-level cut plan: snap each keep range to the quietest frame near its edges (walk-and-talk clips rarely
pause, so fillers and retakes have to be cut between words, not at silences).

Usage: snap_cuts.py <work> <fps> "s-e,s-e,..."   (source seconds, from transcript.json word times)
Writes <work>/segments.json for claude-shorts' render_cut.py / words_on_cut.py and prints each edge's level
(fraction of peak; under ~0.15 is fine, higher means the cut lands in speech: move the edge a word).
"""
import json, math, os, struct, sys, wave

work, fps_s, spec = sys.argv[1], sys.argv[2], sys.argv[3]
n_, d_ = (fps_s.split("/") + ["1"])[:2]; fps = float(n_) / float(d_)
w = wave.open(os.path.join(work, "audio.wav")); sr = w.getframerate(); n = w.getnframes()
s = struct.unpack(f"<{n}h", w.readframes(n)); win = int(sr * 0.02)


def rms(t):
    k = int(t * sr); seg = s[max(0, k - win // 2):k + win // 2]
    return math.sqrt(sum(x * x for x in seg) / max(1, len(seg)))


peak = max((rms(i / 100) for i in range(0, int(n / sr * 100), 5)), default=0) or 1


def snap(lo, hi, target):
    last = round(n / sr * fps)
    lo_frame = min(last, max(0, round(lo * fps)))
    hi_frame = min(last, max(lo_frame, round(hi * fps)))
    best = min(range(lo_frame, hi_frame + 1), key=lambda f: (rms(f / fps), abs(f - target)))
    return best, rms(best / fps) / peak


out, worst = [], 0
for r in spec.split(","):
    a, b = (float(x) for x in r.split("-"))
    sf, la = snap(a - 0.14, a + 0.02, a * fps); ef, lb = snap(b - 0.02, b + 0.14, b * fps)
    out.append({"start": round(sf / fps, 4), "end": round(ef / fps, 4), "sf": sf, "ef": ef, "chunks": []})
    flag = "  <- loud" if max(la, lb) > 0.15 else ""
    worst = max(worst, la, lb)
    print(f"{a:6.2f}->{sf / fps:6.2f} ({la:.2f})   {b:6.2f}->{ef / fps:6.2f} ({lb:.2f}){flag}")
json.dump(out, open(os.path.join(work, "segments.json"), "w"), indent=1)
tot = sum(x["ef"] - x["sf"] for x in out)
print(f"{len(out)} pieces -> {tot / fps:.1f}s, loudest edge {worst:.2f}")
