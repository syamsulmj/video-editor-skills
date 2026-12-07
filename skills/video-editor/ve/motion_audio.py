"""Sound for the camera-free promo: SFX layer, a synthetic music bed, ducking and the final -14 LUFS mix."""
import json
from pathlib import Path
import subprocess

from .paths import find_tool

SR = 48000
DUCK = 0.316          # music is about 10 dB lower while someone speaks
SFX_UNDER_SPEECH = 0.5


def _np():
    try:
        import numpy
        return numpy
    except ImportError as exc:
        raise RuntimeError("NumPy is needed for sound. Run the setup script again.") from exc


def sfx_library(np):
    rng = np.random.default_rng(11)
    t = lambda d: np.arange(int(SR * d)) / SR

    def whoosh(d=0.34):
        x = t(d); n = len(x)
        noise = rng.uniform(-1, 1, n)
        k = max(2, int(SR / (300 + 3200 * (np.arange(n) / n) ** 1.5).mean() / 2))
        band = noise - np.convolve(noise, np.ones(k) / k, mode="same")
        y = band * np.sin(np.pi * np.arange(n) / n) ** 2
        return 0.42 * y / (abs(y).max() or 1)

    def pop():
        x = t(0.09); ph = np.cumsum(2 * np.pi * (300 + 800 * np.exp(-x * 60)) / SR)
        return 0.55 * np.sin(ph) * np.exp(-x * 42) * np.minimum(1, np.arange(len(x)) / 48)

    def tick():
        x = t(0.02); return 0.35 * rng.uniform(-1, 1, len(x)) * np.exp(-x * 350)

    def buzz():
        x = t(0.22); gate = ((x < 0.09) | ((x > 0.12) & (x < 0.21))).astype(float)
        s = np.sin(2 * np.pi * 170 * x) + 0.5 * np.sin(2 * np.pi * 340 * x) + 0.25 * np.sin(2 * np.pi * 510 * x)
        return 0.38 * s * gate * np.minimum(1, np.minimum(x, 0.21 - x) / 0.005 + 0.0).clip(0, 1)

    def ding():
        x = t(0.75)
        s = np.sin(2 * np.pi * 1568 * x) + 0.5 * np.sin(2 * np.pi * 2352 * x) + 0.25 * np.sin(2 * np.pi * 3136 * x)
        return 0.24 * s * np.exp(-x * 6.5) * np.minimum(1, np.arange(len(x)) / 96)

    def boom():
        x = t(1.1); ph = np.cumsum(2 * np.pi * (42 + 90 * np.exp(-x * 14)) / SR)
        y = 0.9 * np.sin(ph) * np.exp(-x * 3.2) + 0.35 * rng.uniform(-1, 1, len(x)) * np.exp(-x * 30)
        return y * np.minimum(1, np.arange(len(x)) / 40)

    def riser(d=1.5):
        x = t(d); u = x / d; ph = np.cumsum(2 * np.pi * (180 + 2400 * u * u) / SR)
        noise = rng.uniform(-1, 1, len(x)); k = 12
        smooth = np.convolve(noise, np.ones(k) / k, mode="same")
        return (0.18 * np.sin(ph) + 0.35 * smooth) * (0.12 + 0.88 * u * u) * 0.9

    return {"whoosh": (whoosh(), -0.12), "pop": (pop(), 0), "tick": (tick(), 0), "buzz": (buzz(), 0),
            "ding": (ding(), 0), "boom": (boom(), 0), "riser": (riser(), 0)}


def speech_intervals(np, voice, floor_db=33, merge=0.35, minimum=0.15):
    """Where the voice is speaking, from a 10 ms energy envelope."""
    hop = SR // 100
    n = len(voice) // hop
    energy = 10 * np.log10((voice[:n * hop].reshape(n, hop) ** 2).mean(axis=1) * 1e9 + 1)
    on = energy > energy.max() - floor_db
    spans, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        elif not v and start is not None:
            spans.append([start / 100, i / 100]); start = None
    if start is not None:
        spans.append([start / 100, n / 100])
    merged = []
    for a, b in spans:
        if merged and a - merged[-1][1] < merge:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [(a, b) for a, b in merged if b - a > minimum]


def speech_gain(np, n, spans, floor=DUCK):
    """Per-sample music gain: ramp down just before speech, hold, ramp back up after."""
    g = np.ones(n)
    for a, b in spans:
        i0, i1 = int(max(0, a - 0.12) * SR), int(a * SR)
        j0, j1 = int(b * SR), int(min(n / SR, b + 0.4) * SR)
        g[i0:i1] = np.minimum(g[i0:i1], np.linspace(1, floor, max(1, i1 - i0)))
        g[i1:j0] = np.minimum(g[i1:j0], floor)
        g[j0:j1] = np.minimum(g[j0:j1], np.linspace(floor, 1, max(1, j1 - j0)))
    return g


def music_bed(np, scenes, dur):
    """A simple bed: tense in the dark half, a groove in the bright half, a calm outro; silence before the end card."""
    n = int(SR * dur)
    bed = np.zeros(n)
    beat, bar = 0.6, 2.4
    chords = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    roots = [110.0, 87.31, 130.81, 98.0]

    def put(t0, y, gain):
        o = int(t0 * SR)
        if 0 <= o < n:
            y = y[:n - o]; bed[o:o + len(y)] += y * gain

    def tone(f, d, dec=3.0, harm=(1, 0.3)):
        x = np.arange(int(SR * d)) / SR
        return sum(h * np.sin(2 * np.pi * f * (k + 1) * x) for k, h in enumerate(harm)) * np.minimum(1, x / 0.01) * np.exp(-x * dec)

    def pad(f, d):
        x = np.arange(int(SR * d)) / SR
        env = np.minimum(1, x / 0.6) * np.minimum(1, (d - x) / 0.6).clip(0, 1)
        return sum(np.sin(2 * np.pi * f * m * x + p) for m, p in ((1, 0), (1.003, 1), (0.997, 2))) / 3 * env

    xk = np.arange(int(SR * 0.22)) / SR
    kick = np.sin(np.cumsum(2 * np.pi * (48 + 110 * np.exp(-xk * 30)) / SR)) * np.exp(-xk * 14)
    hat = np.random.default_rng(3).uniform(-1, 1, int(SR * 0.04)) * np.exp(-np.arange(int(SR * 0.04)) / SR * 110)
    for s in scenes:
        kind = "tense" if s["theme"] == "dark" else ("outro" if s["type"] == "endcard" else "groove")
        t, bi = s["t0"], 0
        while t < s["t1"] - 0.01:
            ci, c, d = bi % 4, chords[bi % 4], min(bar, s["t1"] - t)
            if kind == "tense":
                put(t, tone(roots[ci], d, 0.7, (1, 0.4)), 0.10)
                for k in range(8): put(t + k * beat / 2, hat, 0.10 if k % 2 else 0.16)
                for k in range(4): put(t + k * beat, kick, 0.16)
            else:
                for f in c: put(t, pad(f, d + 0.3), 0.045)
                for k in ((0, 2) if kind == "groove" else (0,)): put(t + k * beat, kick, 0.30 if kind == "groove" else 0.22)
                arp = [c[0], c[1], c[2], c[1]]
                for k in range(8 if kind == "groove" else 4):
                    put(t + k * (beat / 2 if kind == "groove" else beat), tone(arp[k % 4] * 2, 0.35, 7, (1, 0.25)), 0.07)
                put(t, tone(roots[ci], d, 0.8, (1, 0.2)), 0.12)
            t += bar; bi += 1
    end = [s for s in scenes if s["type"] == "endcard"]
    if end:  # drop to silence just before the end card
        a = int((end[0]["t0"] - 0.7) * SR); b = int(end[0]["t0"] * SR)
        if 0 < a < n:  # a shortened render (a hook) can stop before the fade starts
            bed[a:b] *= np.linspace(1, 0, b - a)[:n - a]
    x = np.arange(n) / SR
    bed *= np.minimum(1, x / 0.1) * np.minimum(1, (dur - x) / 1.6).clip(0, 1)
    return bed / (abs(bed).max() or 1) * 0.55


def write_wav(np, path, stereo):
    import wave
    data = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(data.shape[1] if data.ndim > 1 else 1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(data.tobytes())


def read_wav(np, path):
    import wave
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
    return data


def _loudnorm(ffmpeg, src, dst, target, peak):
    probe = subprocess.run([ffmpeg, "-hide_banner", "-i", str(src), "-af", f"loudnorm=I={target}:TP={peak}:LRA=11:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True).stderr
    d = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
    flt = (f"loudnorm=I={target}:TP={peak}:LRA=11:measured_I={d['input_i']}:measured_TP={d['input_tp']}:"
           f"measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true")
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(src), "-af", flt, "-ar", str(SR), str(dst)], check=True)


def voice_chain(ffmpeg, src, dst, dur):
    """80 Hz high-pass, light denoise, light compression, then voice at -16 LUFS."""
    pre = Path(dst).with_suffix(".pre.wav")
    flt = (f"highpass=f=80,afftdn=nr=10:nf=-45:tn=0,acompressor=threshold=0.09:ratio=2.5:attack=8:release=140:makeup=2,"
           f"apad=whole_dur={dur:.3f},atrim=0:{dur:.3f}")
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(src), "-af", flt, "-ar", str(SR), "-ac", "1", str(pre)], check=True)
    _loudnorm(ffmpeg, pre, dst, -16, -3)
    pre.unlink(missing_ok=True)


def mix(timeline: dict, work: Path, voice: Path | None = None, music: str = "synth") -> Path:
    """Write work/motion/audio.wav: voice + ducked music + SFX at -14 LUFS, peak under -1 dBTP after encoding."""
    np = _np()
    ffmpeg = find_tool("ffmpeg")
    folder = Path(work) / "motion"
    dur = timeline["dur"]
    n = int(SR * dur)
    spans, vo = [], None
    if voice:
        chained = folder / "voice.wav"
        voice_chain(ffmpeg, voice, chained, dur)
        vo = read_wav(np, chained)[:n]
        vo = np.pad(vo, (0, n - len(vo)))
        spans = speech_intervals(np, vo)
    lib = sfx_library(np)
    sfx = np.zeros(n)
    for t, kind, gain in timeline["sfx"]:
        if kind not in lib:
            continue
        y, off = lib[kind]
        o = int(max(0, t + off) * SR)
        g = gain * (SFX_UNDER_SPEECH if kind in ("pop", "tick", "buzz", "whoosh") and any(a - 0.05 <= t <= b + 0.05 for a, b in spans) else 1.0)
        y = y[:max(0, n - o)]
        sfx[o:o + len(y)] += y * g
    bed = np.zeros(n)
    if music == "synth":
        bed = music_bed(np, timeline["scenes"], dur) * speech_gain(np, n, spans)
    mono = bed * 0.6 + sfx * 0.9
    stereo = np.stack([mono, mono], axis=1)
    if vo is not None:
        stereo = stereo + vo[:, None]
    pre, final = folder / "mix_pre.wav", folder / "audio.wav"
    write_wav(np, pre, stereo * 0.7)
    _loudnorm(ffmpeg, pre, final, -14, -2.0)
    pre.unlink(missing_ok=True)
    return final
