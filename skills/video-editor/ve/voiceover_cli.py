"""ve voiceover: script, import a phone recording, optional AI tone guide."""
import json
from pathlib import Path
import subprocess
import sys

from . import motion, voiceover
from .paths import find_tool, skill_dir


def add_args(parser):
    sub = parser.add_subparsers(dest="action", required=True)
    script = sub.add_parser("script", help="write the script with tone notes")
    script.add_argument("plan")
    script.add_argument("--work", required=True)
    script.add_argument("--lang", help="language of the tone notes (default: the plan's language)")
    imp = sub.add_parser("import", help="find the lines in a recording, pick takes, trim and time the scenes")
    imp.add_argument("file")
    imp.add_argument("--plan", required=True)
    imp.add_argument("--work", required=True)
    imp.add_argument("--brand")
    imp.add_argument("--lang")
    imp.add_argument("--take", action="append", default=[], metavar="LINE=N", help="use take N of script line LINE")
    guide = sub.add_parser("guide", help="optional AI voice to hear the tone (full profile only, off by default)")
    guide.add_argument("plan")
    guide.add_argument("--work", required=True)
    guide.add_argument("--brand")
    guide.add_argument("--lang")
    guide.add_argument("--reference", help="a voice sample to imitate. Only with the speaker's consent")
    guide.add_argument("--i-have-consent", action="store_true", help="the speaker agreed to their voice being imitated")


def _plan(args):
    plan = motion.load_plan(Path(args.plan))
    brand_path = Path(getattr(args, "brand", None) or Path(plan["_dir"]) / plan.get("brand", "brand.json"))
    brand = motion.load_brand(brand_path) if brand_path.is_file() else {"glossary": {}, "name": ""}
    return plan, brand


def _takes(items):
    wanted = {}
    for item in items:
        try:
            line, take = item.split("=")
            wanted[int(line)] = int(take)
        except ValueError:
            raise ValueError(f"--take needs LINE=N, for example --take 3=2 (got {item!r}).")
    return wanted


def run(args):
    work = Path(args.work).expanduser()
    plan, brand = _plan(args)
    work.mkdir(parents=True, exist_ok=True)
    if args.action == "script":
        text = voiceover.write_script(plan, args.lang or plan.get("language", "en"))
        out = work / "voiceover-script.md"
        out.write_text(text + "\n", encoding="utf-8")
        print(text)
        print(f"\nSaved to {out}")
    elif args.action == "import":
        return _import(args, plan, brand, work)
    else:
        return _guide(args, plan, brand, work)


def _import(args, plan, brand, work):
    from . import motion_audio
    np = motion_audio._np()
    folder = work / "voice"
    folder.mkdir(exist_ok=True)
    raw = folder / "raw.wav"
    subprocess.run([find_tool("ffmpeg"), "-y", "-v", "error", "-i", args.file, "-vn", "-ac", "1", "-ar", str(motion_audio.SR),
                    str(raw)], check=True)
    transcript = folder / "transcript.json"
    if not transcript.is_file():
        lang = args.lang or plan.get("language", "auto")
        subprocess.run([sys.executable, str(skill_dir() / "scripts" / "transcribe.py"), str(raw), str(folder), "--lang", lang],
                       check=True)
    chunks = json.loads(transcript.read_text(encoding="utf-8"))["chunks"]
    words = [w for c in chunks for w in c["words"]]
    audio = motion_audio.read_wav(np, raw)
    track, timing, report = voiceover.import_recording(np, audio, motion_audio.SR, plan, words,
                                                       brand.get("glossary", {}), _takes(args.take))
    motion_audio.write_wav(np, work / "voice.wav", track)
    (work / "timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")
    (work / "voice-lines.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in report:
        if r.get("missing"):
            print(f"Line {r['line']}: not found in the recording. Record it again: {r['text']}")
        else:
            note = " (weak match: listen to it)" if r["weak"] else ""
            print(f"Line {r['line']}: take {r['chosen_take']} of {r['takes_found']}{note}")
    print(f"Voice saved to {work / 'voice.wav'}. Scene times saved to {work / 'timing.json'}. Now run ve motion render.")
    return int(any(r.get("missing") for r in report))


def _guide(args, plan, brand, work):
    from . import voiceover_guide
    return voiceover_guide.run(args, plan, brand, work)
