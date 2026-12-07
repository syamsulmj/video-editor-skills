#!/usr/bin/env python3
"""Verbatim chunk-per-pause transcription of ONE clip with whisper.cpp (fillers and retakes kept).

Usage: transcribe.py <clip> <workdir> [--model PATH] [--lang CODE] [--prompt TEXT] [--workers N] [--batch SECONDS]

Splits the clip's audio at every pause >= 0.30 s, transcribes each chunk alone (so repeated phrases,
i.e. retakes, are never merged), and writes:
  <workdir>/audio.wav        16 kHz mono, used for every silence check later
  <workdir>/transcript.json  {"duration", "chunks": [{start, end, text, words: [{w, start, end}]}]}
  <workdir>/transcript.md    one line per chunk with [pause X.XXs] markers, for reading
"""
from platform_tools import find_tool
from ve.models import choose_model, model_file
from ve.profile import load
import argparse, json, math, os, re, struct, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor

PROMPT = "Umm, so, uh, let me think, like, hmm... Okay, uh, here's what I'm, like, you know, thinking."
GAP, TH, PAD = 0.30, 0.03, 0.15


def model_path(selection=None):
    if selection and selection.lower().endswith(".bin"):
        path = os.path.expanduser(selection)
    else:
        name = selection or choose_model(load()[0], 0)
        path = str(model_file(name))
    if not os.path.isfile(path):
        raise SystemExit(f"Whisper model is missing: {path}. Run ve doctor.")
    return path


def rms_series(path, win_s=0.01):
    w = wave.open(path); sr = w.getframerate(); n = w.getnframes(); raw = w.readframes(n)
    s = struct.unpack(f"<{n}h", raw); win = int(sr * win_s)
    r = [math.sqrt(sum(x * x for x in s[k:k + win]) / win) for k in range(0, n - win, win)]
    p = max(r, default=0) or 1
    return [x / p for x in r], raw, sr, n


def split(r, th, mingap):
    segs = []; k = 0; N = len(r)
    while k < N:
        while k < N and r[k] < th: k += 1
        if k >= N: break
        st = k
        while k < N:
            if r[k] < th:
                j = k
                while j < N and r[j] < th: j += 1
                if (j - k) * 0.01 >= mingap: break
                k = j
            else: k += 1
        segs.append((st / 100, k / 100)); k += 1
    return segs


def whisper_threads():
    """Fewer threads on the lite profile; 0 leaves whisper's own default."""
    try:
        from ve import machine
        info = machine.settings()
        return info["whisper_threads"] if info["profile"] == "lite" else 0
    except Exception:
        return 0


def workers():
    # Each whisper-cli loads the ~3.5 GB model; three at once gets OOM-killed on 8 GB Linux/Windows PCs.
    try:
        if os.name == "nt":
            import ctypes
            class M(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("m", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "abcdefg"]
            m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); ram = m.a
        else:
            ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except Exception: return 1
    return max(1, min(3, int(ram / 2**30 // 6)))


def transcribe(model, wav, offset, lang="auto", prompt=""):
    command = [find_tool("whisper-cli"), "-m", model, "-f", wav, "-np", "-l", lang]
    threads = whisper_threads()
    if threads:
        command += ["-t", str(threads)]
    if prompt:
        command += ["--prompt", prompt]
    command += ["-ml", "1", "-sow", "-oj", "-of", wav[:-4]]
    saved = wav[:-4] + ".json"
    try:
        # A finished chunk keeps its result, so an interrupted run resumes where it stopped.
        if not (os.path.isfile(saved) and os.path.getmtime(saved) >= os.path.getmtime(wav)):
            subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "")[-1500:]
        if exc.returncode == 10:
            detail += "\nWhisper may be out of memory. Retry with --workers 1."
        if detail:
            print(detail, file=sys.stderr)
        raise
    try: segs = json.load(open(wav[:-4] + ".json", encoding="utf-8"))["transcription"]
    except Exception: return "", []
    words = []
    for s in segs:
        t = s["text"].strip()
        if not t or "[BLANK_AUDIO]" in t or t.startswith("[") or t.startswith("("): continue
        words.append({"w": t, "start": round(offset + s["offsets"]["from"] / 1000, 2),
                      "end": round(offset + s["offsets"]["to"] / 1000, 2)})
    return re.sub(r"\s+", " ", " ".join(w["w"] for w in words)).strip(), words


BATCH_GAP = 0.6


def plan_batches(lengths, limit, gap=BATCH_GAP):
    """Group consecutive chunk indexes so each group fits one whisper window (limit seconds)."""
    groups, current, used = [], [], 0.0
    for i, n in enumerate(lengths):
        need = n + (gap if current else 0)
        if current and used + need > limit:
            groups.append(current); current, used = [], 0.0; need = n
        current.append(i); used += need
    if current: groups.append(current)
    return groups


def split_batch_words(words, slots, gap=BATCH_GAP):
    """Give each word of a batch back to its own chunk. slots = [(start_in_batch, length, chunk_offset)]."""
    out = [[] for _ in slots]
    for w in words:
        mid = (w["start"] + w["end"]) / 2
        k = 0
        for j, (start, length, _) in enumerate(slots):
            if mid >= start - gap / 2: k = j
        start, length, offset = slots[k]
        a = min(max(w["start"] - start, 0), length); b = min(max(w["end"] - start, 0), length)
        out[k].append({"w": w["w"], "start": round(offset + a, 2), "end": round(offset + max(b, a), 2)})
    return out


def transcribe_batched(model, cdir, raw, sr, jobs, spans, limit, lang, prompt):
    """One whisper call per group of chunks (CPU-only machines pay a full 30 s window per call)."""
    outs = [None] * len(jobs)
    for n, group in enumerate(plan_batches([e - s for s, e in spans], limit)):
        pcm, slots, t = b"", [], 0.0
        for i in group:
            s2, e2 = spans[i]
            if pcm: pcm += b"\0\0" * int(BATCH_GAP * sr); t += BATCH_GAP
            part = raw[int(s2 * sr) * 2:int(e2 * sr) * 2]
            slots.append((t, len(part) / 2 / sr, s2)); pcm += part; t += len(part) / 2 / sr
        p = os.path.join(cdir, f"b{n:03d}.wav")
        if not (os.path.isfile(p) and os.path.getsize(p) == len(pcm) + 44):
            o = wave.open(p, "wb"); o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
            o.writeframes(pcm); o.close()
        _, words = transcribe(model, p, 0, lang, prompt)
        for i, ws in zip(group, split_batch_words(words, slots)):
            outs[i] = (re.sub(r"\s+", " ", " ".join(w["w"] for w in ws)).strip(), ws)
    return outs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip")
    parser.add_argument("work")
    parser.add_argument("--model")
    parser.add_argument("--lang", default="auto")
    parser.add_argument("--prompt")
    parser.add_argument("--workers", type=int)
    parser.add_argument("--batch", type=float, help="seconds of speech per whisper call; 0 = one call per pause "
                        "(default 0 on macOS, 25 elsewhere, because CPU-only machines are slow per call)")
    args = parser.parse_args()
    if args.workers is not None and args.workers < 1:
        parser.error("--workers must be a positive integer")
    clip, work = args.clip, args.work
    prompts = {"en": PROMPT, "ms": "Okay, so, uh, yang ni, lepas tu, guys, kita ada, okay."}
    prompt = args.prompt if args.prompt is not None else prompts.get(args.lang, "")
    model = model_path(args.model)
    cdir = os.path.join(work, ".chunks"); os.makedirs(cdir, exist_ok=True)
    wav = os.path.join(work, "audio.wav")
    subprocess.run([find_tool("ffmpeg"), "-y", "-v", "error", "-i", clip, "-vn", "-ac", "1", "-ar", "16000", wav], check=True)
    r, raw, sr, total = rms_series(wav); dur = total / sr
    segs = split(r, TH, GAP); jobs = []
    for i, (s, e) in enumerate(segs):
        s2 = max(0, s - PAD); e2 = min(dur, e + PAD); p = os.path.join(cdir, f"{i:03d}.wav")
        data = raw[int(s2 * sr) * 2:int(e2 * sr) * 2]
        if not (os.path.isfile(p) and os.path.getsize(p) == len(data) + 44):  # keep unchanged chunks (and their results)
            o = wave.open(p, "wb"); o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
            o.writeframes(data); o.close()
        jobs.append((p, s2))
    limit = args.batch if args.batch is not None else (0 if sys.platform == "darwin" else 25)
    if limit > 0:
        spans = [(max(0, s - PAD), min(dur, e + PAD)) for s, e in segs]
        outs = transcribe_batched(model, cdir, raw, sr, jobs, spans, limit, args.lang, prompt)
    else:
        with ThreadPoolExecutor(args.workers or workers()) as ex:
            outs = list(ex.map(lambda j: transcribe(model, *j, args.lang, prompt), jobs))
    chunks = []
    for (s, e), (text, words) in zip(segs, outs):
        flag = "prompt-echo?" if text and prompt and text.lower().strip(" .") in prompt.lower() else None
        if not text: flag = "no words (breath/noise?)"
        chunks.append({"start": round(s, 2), "end": round(e, 2), "text": text, "words": words, **({"flag": flag} if flag else {})})
    json.dump({"duration": round(dur, 3), "chunks": chunks}, open(os.path.join(work, "transcript.json"), "w", encoding="utf-8"), indent=1)
    md = [f"# Transcript: {os.path.basename(clip)} ({dur:.2f}s)", "",
          "One line per chunk (split at pauses >= 0.30 s). Fillers and retakes kept.", ""]
    if segs: md.append(f"[pause {segs[0][0]:.2f}s at head]")
    prev = None
    for i, c in enumerate(chunks):
        if prev is not None: md.append(f"[pause {c['start'] - prev:.2f}s]")
        note = f"  <!-- {c['flag']} -->" if c.get("flag") else ""
        md.append(f"c{i:02d} [{c['start']:.2f}-{c['end']:.2f}] {c['text'] or '(sound, no words)'}{note}")
        prev = c["end"]
    if segs: md.append(f"[pause {dur - segs[-1][1]:.2f}s at tail]")
    open(os.path.join(work, "transcript.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(f"{len(chunks)} chunks, {dur:.1f}s -> {os.path.join(work, 'transcript.md')}", file=sys.stderr)


if __name__ == "__main__":
    main()
