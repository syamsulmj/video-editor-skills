"""Run the local edit stages and translate plans into render inputs."""
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

import shutil

from . import explain_layer, machine, profile
from .inbox import next_export_path
from .lang import load_language, load_user_glossary, read_transcript
from .layout import build_layout, write_layout
from .models import choose_model, model_file
from .paths import face_model_path, find_tool, skill_dir, venv_python
from .plan import build_chunks, build_scenes, load_plan, resolve_cuts
from .presets import load_platform, zones_for
from .probe import probe


def _write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _command(script, *arguments):
    python = venv_python()
    return [str(python if python.is_file() else sys.executable),
            str(skill_dir() / "scripts" / f"{script}.py"), *(str(arg) for arg in arguments)]


def _format(plan):
    if not plan or not plan.get("format"):
        return {}
    file = skill_dir() / "formats" / f"{plan['format']}.json"
    return _read_json(file) if file.is_file() else {}


def plan_commands(clip: str, work: str, profile: dict, probe_info: dict, plan: dict | None,
                  stage: str) -> list[list[str]]:
    plan = plan or {}
    work = str(work)
    config = _format(plan)
    fps = probe_info.get("fps", "30")
    language = plan.get("language", profile["language"])
    if stage == "transcribe":
        if not probe_info["has_audio"]:
            print("This clip has no audio track. Skipping transcription.")
            return []
        model = model_file(plan.get("model") or choose_model(profile, 0))
        return [_command("transcribe", clip, work, "--lang", language, "--model", model,
                         "--prompt", load_language(language)["prompt"])]
    if stage == "cut":
        commands = []
        keep = profile["cuts"] == "keep" or config.get("cut_mode") == "keep" or not probe_info["has_audio"]
        if keep:
            frames = max(1, round(probe_info["duration"] * Fraction(fps)))
            if not plan.get("dry_run"):
                _write_json(Path(work) / "segments.json", [{"start": 0, "end": probe_info["duration"],
                                                           "sf": 0, "ef": frames, "chunks": []}])
        else:
            ranges = ",".join(f"{start:.6f}-{end:.6f}" for start, end in plan.get("ranges", []))
            commands.append(_command("snap_cuts", work, fps, ranges))
        reframe = plan.get("reframe", "auto")
        cut = _command("render_cut", clip, work, "--reframe", reframe)
        if plan.get("face_cx") is not None:
            cut.extend(["--face-cx", str(plan["face_cx"])])
        commands.extend((cut, _command("words_on_cut", work, "--fps", fps)))
        if not keep and config.get("zoom", True):
            commands.append(_command("zoom", work, fps))
        if not keep and profile["grade"] and config.get("grade", True):
            commands.append(_command("grade", work, fps))
        return commands
    if stage == "build":
        return [_command("facesafe", work)]
    if stage == "render":
        output = plan.get("out", str(Path(work) / "final.mp4"))
        music = plan.get("music") or profile["music"]
        commands = [_command("overlay", work, "full", plan.get("frames", "<frames>"))]
        if music == "synth":  # no track to hand: a generated bed, ducked under the voice like any track
            commands.append(_command("music_bed", "synth", work))
        elif music and music != "none":
            path = Path(music).expanduser()
            if "://" in music:
                raise ValueError("Choose a local music file.")
            commands.append(_command("music_bed", path, work))
        mixed = Path(work) / "composed.mp4" if profile["sfx"] else output
        compose = _command("compose", work, mixed)
        if not music or music == "none":
            compose.append("--no-music")
        if plan.get("denoise", config.get("denoise", False)):
            compose.append("--denoise")
        commands.append(compose)
        if profile["sfx"]:
            commands.append(_command("clicks", work, mixed, output))
        return commands
    raise ValueError(f"Unknown pipeline stage {stage!r}.")


def run(commands, env=None, *, dry_run=False):
    for command in commands:
        if dry_run:
            print(subprocess.list2cmdline(command) if os.name == "nt" else shlex.join(command))
            continue
        completed = subprocess.run(command, env=env)
        if completed.returncode:
            raise RuntimeError(f"{Path(command[1]).name} failed (exit {completed.returncode}).")


def _default_work(settings, clip):
    identity = sha256(os.path.normcase(str(Path(clip).resolve())).encode("utf-8")).hexdigest()[:12]
    return Path(settings["inbox"]).expanduser() / ".work" / f"{Path(clip).stem}-{identity}"


def _claim_work(work, clip, info):
    marker = work / "source.json"
    if marker.exists():
        prior = _read_json(marker).get("clip")
        if prior != clip:
            raise ValueError(f"{work} belongs to {prior or 'another project'}. Choose a different work folder.")
        return
    for name in ("audio.wav", "cut.mov", "cut_zoom.mov", "cut_grade.mov", "captions.mov",
                 "music.wav", "composed.mp4", "clicks.wav"):
        if (work / name).exists() or (work / name).is_symlink():
            raise ValueError(f"{work} contains {name}. Choose an empty work folder.")
    with marker.open("x", encoding="utf-8") as file:
        json.dump({"clip": clip, "probe": info}, file, ensure_ascii=False, indent=2)


def _explain_renderer() -> str:
    """Empty when the browser renderer can draw explain animations, otherwise what is missing."""
    from .motion import renderer_status
    return renderer_status()


def _cut_fps(work) -> float:
    return float(Fraction(probe(str(Path(work) / "cut.mov")).get("fps", "30")))


NO_RENDERER = ("The browser renderer isn't installed, so explain cues render as cards "
               "(ve motion setup adds the animations).")


def _draw_explain(work, timed, words, caption_y, settings, plan):
    """After facesafe: place each cue clear of the face, adjust the subtitles, and render the frames."""
    data = _read_json(work / "explain.json")
    faces = data.get("faces") or [None] * len(timed)
    placed = explain_layer.place(timed, faces, caption_y)
    chunks = _read_json(work / "chunks.json")
    _write_json(work / "chunks.json", explain_layer.caption_edits(placed, chunks, words))
    _write_json(work / "explain.json", {"cues": placed, "faces": faces})
    page = work / "explain" / "explain.html"
    page.write_text(explain_layer.build_page(placed, settings["accent"], Path(plan.get("_dir", work))), encoding="utf-8")
    fps = _cut_fps(work)
    total = sum(segment["ef"] - segment["sf"] for segment in _read_json(work / "segments.json"))
    frames = work / "explain" / "frames"
    explain_layer.render_frames(page, frames, explain_layer.frame_ranges(placed, fps, total), fps,
                                machine.settings()["chunk_frames"])


def _export(settings, clip):
    return next_export_path(Path(settings["inbox"]).expanduser(), Path(clip).stem)


def _stage(stage, clip, work, settings, info, plan, *, dry=False, out=None):
    config = {**plan, "dry_run": dry}
    env = {**os.environ, "FPS": info.get("fps", "30")}
    if stage == "transcribe":
        commands = plan_commands(clip, work, settings, info, config, stage)
        if not commands and not dry:
            _write_json(work / "transcript.json", {"duration": info["duration"], "chunks": []})
            (work / "transcript.md").write_text("This clip has no audio track.\n", encoding="utf-8")
        run(commands, env, dry_run=dry)
    elif stage == "cut":
        transcript = work / "transcript.json"
        if not dry:
            if not transcript.exists() and not info["has_audio"]:
                _write_json(transcript, {"duration": info["duration"], "chunks": []})
            words = read_transcript(transcript)
            keep = settings["cuts"] == "keep" or _format(plan).get("cut_mode") == "keep"
            if info["has_audio"] and not keep and words:
                config["ranges"], warnings = resolve_cuts(plan, words)
                for warning in warnings:
                    print(warning, file=sys.stderr)
                audio = work / "audio.wav"
                if not audio.is_file():
                    subprocess.run([find_tool("ffmpeg"), "-y", "-v", "error", "-i", clip, "-vn",
                                    "-ac", "1", "-ar", "16000", str(audio)], check=True)
            elif not words or keep:
                settings = {**settings, "cuts": "keep"}
            if info["orientation"] != "portrait" and face_model_path().is_file():
                sample = subprocess.check_output(_command("facesafe", "--face-cx-only", clip), text=True).strip()
                if sample:
                    config["face_cx"] = float(sample)
        commands = plan_commands(clip, work, settings, info, config, stage)
        for command in commands:
            run([command], env, dry_run=dry)
            if not dry:
                for script, filename in (("zoom.py", "cut_zoom.mov"), ("grade.py", "cut_grade.mov")):
                    if Path(command[1]).name == script:
                        (work / filename).replace(work / "cut.mov")
        if not dry:
            mapped = _read_json(work / "words_cut.json")
            _write_json(work / "words_cut.json", sorted(mapped, key=lambda word: word[0]))
    elif stage == "build":
        if not dry:
            words = _read_json(work / "words_cut.json")
            caption_preference = settings["caption_style"]
            if caption_preference == profile.DEFAULTS["caption_style"]:
                caption_preference = _format(plan).get("caption_style", caption_preference)
            style = plan.get("captions", {}).get("style", caption_preference)
            language = load_language(plan.get("language", settings["language"]))
            captions = {**plan.get("captions", {}), "style": style}
            captions["fix"] = {**language["glossary"], **load_user_glossary(), **captions.get("fix", {})}
            _write_json(work / "chunks.json", build_chunks(words, captions, language))
            cards = [] if settings["cards"] == "none" else plan.get("cards", [])
            glass = cards == "glass"
            shutil.rmtree(work / "explain", ignore_errors=True)  # frames from an earlier build must not linger
            (work / "explain.json").unlink(missing_ok=True)
            timed = None
            if settings["cards"] != "none" and plan.get("explain"):
                timed = explain_layer.time_cues(plan["explain"], words)  # the text-layer check runs either way
                if _explain_renderer():
                    print(NO_RENDERER, file=sys.stderr)
                    from .explain import to_cards
                    cue_cards, warnings = to_cards(plan["explain"])
                    cards = ([] if glass else list(cards)) + cue_cards
                    for warning in warnings:
                        print(warning, file=sys.stderr)
                    timed = None
                else:
                    (work / "explain").mkdir()
                    _write_json(work / "explain.json", {"cues": timed})
            hook = plan.get("hook") if settings["hook"] != "never" else None
            scenes = build_scenes(cards, hook, words)
            if settings["cards"] == "glass" or glass:
                scenes["cards"] = "glass"
            _write_json(work / "scenes.json", scenes)
            platform = load_platform(plan.get("platform", settings["platform"]))
            layout = build_layout(zones_for(platform, style), settings["accent"],
                                  settings["caption_font"], style, skill_dir() / "assets/fonts")
            write_layout(work, layout)
        run(plan_commands(clip, work, settings, info, config, stage), env, dry_run=dry)
        if not dry and timed:
            _draw_explain(work, timed, words, layout["caption_y"], settings, plan)
    else:
        config["explicit_output"] = out is not None
        out = Path(out).expanduser() if out else _export(settings, clip)
        if dry:
            config["out"] = str(out)
            run(plan_commands(clip, work, settings, info, config, stage), env, dry_run=True)
            return
        config["frames"] = sum(segment["ef"] - segment["sf"] for segment in _read_json(work / "segments.json"))
        out.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                with out.open("xb"):
                    pass
                break
            except FileExistsError:
                if config.get("explicit_output"):
                    raise
                out = _export(settings, clip)
        try:
            with tempfile.TemporaryDirectory(dir=out.parent, prefix=".ve-render-") as directory:
                temporary = Path(directory) / "final.mp4"
                config["out"] = str(temporary)
                run(plan_commands(clip, work, settings, info, config, stage), env)
                temporary.replace(out)
        except BaseException:
            out.unlink(missing_ok=True)
            raise
        print(out)
        note = _tidy_after_render(work, settings)
        if note:
            print(note)


def _tidy_after_render(work: Path, settings: dict) -> str | None:
    """With the export safe, drop the files the next render rebuilds anyway (profile setting tidy)."""
    from . import tidy

    if not settings.get("tidy", True):
        return None
    freed = tidy.after_render(work)
    return f"Freed {freed / 1e6:.0f} MB of render files. When the edit is final, ve tidy frees the rest." if freed else None


def add_args(stage, parser):
    if stage != "build":
        parser.add_argument("clip")
    if stage in ("cut", "build", "edit"):
        parser.add_argument("--plan", required=True)
    if stage == "render":
        parser.add_argument("--plan", help="defaults to the plan ve build last used in this work folder")
    if stage in ("render", "edit"):
        parser.add_argument("--out")
    if stage == "transcribe":
        parser.add_argument("--lang")
        parser.add_argument("--model")
    parser.add_argument("--work")
    parser.add_argument("--dry-run", action="store_true")


USED_PLAN = "plan.used.json"  # the plan cut/build last ran with, so a plain `ve render` keeps its music and denoise


def _plan_for(stage: str, plan_path: str | None, work: Path, dry: bool) -> dict:
    """The plan for this stage: the one given, else (for render) the one build last used, else none."""
    saved = Path(work) / USED_PLAN
    if plan_path:
        plan = load_plan(plan_path)
        plan["_dir"] = str(Path(plan_path).expanduser().resolve().parent)  # explain images sit next to the plan
        if not dry and stage in ("cut", "build", "edit"):
            Path(work).mkdir(parents=True, exist_ok=True)
            saved.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        return plan
    if stage == "render" and saved.is_file():
        return json.loads(saved.read_text(encoding="utf-8"))
    return {}


def execute(stage, args):
    settings, warnings = profile.load()
    for warning in warnings:
        print(warning, file=sys.stderr)
    clip = str(Path(args.clip).expanduser().resolve()) if hasattr(args, "clip") else None
    work = Path(args.work).expanduser() if args.work else (
        _default_work(settings, clip) if clip else Path(args.plan).resolve().parent
    )
    plan = _plan_for(stage, getattr(args, "plan", None), work, args.dry_run)
    if stage == "transcribe":
        if args.lang:
            plan["language"] = args.lang
        if args.model:
            plan["model"] = args.model
    info = probe(clip) if clip else {}
    if not args.dry_run:
        work.mkdir(parents=True, exist_ok=True)
        if clip:
            if work.resolve() == Path(clip).parent:
                raise ValueError("Use a separate work folder to protect source files.")
            _claim_work(work, clip, info)
    for step in ("cut", "build", "render") if stage == "edit" else (stage,):
        _stage(step, clip, work, settings, info, plan, dry=args.dry_run, out=getattr(args, "out", None))
