"""ve motion: make a promo without a camera."""
import json
from pathlib import Path
import subprocess

from . import motion
from .paths import find_tool


def add_args(parser):
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("setup", help="install the browser renderer (Playwright and Chromium)")
    for name, text in (("check", "check the plan and brand"), ("stills", "draw single frames"),
                       ("render", "render the whole promo with sound"), ("hooks", "render each alternative opening")):
        p = sub.add_parser(name, help=text)
        p.add_argument("plan")
        p.add_argument("--work", required=True)
        p.add_argument("--brand")
        p.add_argument("--hook", help="use an alternative opening from the plan")
        p.add_argument("--voice", help="a voice recording to mix in (defaults to WORK/voice.wav if present)")
        if name == "stills":
            p.add_argument("--at", default="0.5,2,4,8,12,16,20,24")
        if name in ("render", "hooks"):
            p.add_argument("--out")
            p.add_argument("--chunk", type=int, help="frames per browser run (default: sized to your memory)")


def _load(args):
    plan = motion.apply_hook(motion.load_plan(Path(args.plan)), getattr(args, "hook", None))
    brand_path = Path(args.brand) if args.brand else Path(plan["_dir"]) / plan.get("brand", "brand.json")
    brand = motion.load_brand(brand_path)
    plan["_brand_dir"] = str(brand_path.parent)
    return plan, brand


def _mux(video, audio, out, ffmpeg):
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)], check=True)


def _voice(args, work):
    if args.voice:
        return Path(args.voice)
    candidate = Path(work) / "voice.wav"
    return candidate if candidate.is_file() else None


def _one(plan, brand, work, args, out, upto=None):
    from . import motion_audio
    video = motion.render_video(plan, brand, work, work / "motion" / "video.mp4", args.chunk, upto)
    timeline = json.loads((work / "motion" / "timeline.json").read_text(encoding="utf-8"))
    if upto:
        timeline["sfx"] = [e for e in timeline["sfx"] if e[0] < upto]
        timeline["dur"] = upto
    audio = motion_audio.mix(timeline, work, None if upto else _voice(args, work), plan.get("music", "synth"))
    _mux(video, audio, out, find_tool("ffmpeg"))
    print(out)


def run(args):
    if args.action == "setup":
        return motion.render_setup()
    work = Path(args.work).expanduser()
    plan, brand = _load(args)
    if args.action == "check":
        timeline = motion.build_timeline(plan, brand, work)
        print(f"OK: {len(timeline['scenes'])} scenes, {timeline['dur']} s, {len(timeline['caps'])} caption groups, "
              f"{len(timeline['sfx'])} sound effects.")
        for warning in timeline["warnings"]:
            print("Warning:", warning)
    elif args.action == "stills":
        for path in motion.render_stills(plan, brand, work, [float(x) for x in args.at.split(",")]):
            print(path)
    elif args.action == "render":
        out = Path(args.out).expanduser() if args.out else work / "promo.mp4"
        _one(plan, brand, work, args, out)
    else:
        for name in plan.get("hooks", {}):
            variant = motion.apply_hook(plan, name)
            folder = work / f"hook-{name}"
            out = Path(args.out).expanduser() if args.out else work / f"hook-{name}.mp4"
            _one(variant, brand, folder, args, out.with_name(f"{out.stem}-{name}.mp4") if args.out else out,
                 upto=variant["scenes"][0].get("dur", 4.0))
