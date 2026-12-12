"""Command-line entry point for the video editor."""
import argparse

_commands = {}


def register(name, add_args, run):
    _commands[name] = (add_args, run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ve", description="Local video editing tools")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name, (add_args, run) in _commands.items():
        subparser = subparsers.add_parser(name)
        add_args(subparser)
        subparser.set_defaults(run=run)
    args = parser.parse_args(argv)
    try:
        return args.run(args) or 0
    except (OSError, ValueError, RuntimeError) as exc:
        import sys
        print(exc, file=sys.stderr)
        return 1


def _profile_args(parser):
    subcommands = parser.add_subparsers(dest="action", required=True)
    subcommands.add_parser("show")
    subcommands.add_parser("path")
    setter = subcommands.add_parser("set")
    setter.add_argument("key")
    setter.add_argument("value")
    machine = subcommands.add_parser("machine", help="show or save this computer's profile (full or lite)")
    machine.add_argument("--save", action="store_true", help="store what was detected")
    machine.add_argument("--json", action="store_true")


def _profile_run(args):
    import json
    import sys

    from . import profile

    if args.action == "path":
        print(profile.path())
        return
    if args.action == "machine":
        from . import machine

        info = machine.current(profile.load()[0].get("machine", "auto"))
        if args.save:
            machine.save(info)
        print(json.dumps(info, indent=2) if args.json else machine.summary(info))
        return
    settings, problems = profile.load()
    for problem in problems:
        print(problem, file=sys.stderr)
    if args.action == "show":
        print(json.dumps({**settings, "needs_setup": profile.needs_setup()}, ensure_ascii=False, indent=2))
    else:
        try:
            print(profile.save(profile.set_value(settings, args.key, args.value)))
        except (ValueError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 1


register("profile", _profile_args, _profile_run)


def _wer_args(parser):
    parser.add_argument("reference")
    parser.add_argument("transcript")


def _wer_run(args):
    import json
    from pathlib import Path

    from .wer import wer

    reference = Path(args.reference).read_text(encoding="utf-8")
    data = json.loads(Path(args.transcript).read_text(encoding="utf-8"))
    hypothesis = " ".join(chunk["text"] for chunk in data["chunks"])
    print(f"{wer(reference, hypothesis):.1%}")


register("wer", _wer_args, _wer_run)


def _probe_args(parser):
    parser.add_argument("clip")


def _probe_run(args):
    import json

    from .probe import probe

    print(json.dumps(probe(args.clip), indent=2))


register("probe", _probe_args, _probe_run)


def _suggest_args(parser):
    parser.add_argument("transcript")
    parser.add_argument("--lang", default="auto")


def _suggest_run(args):
    import json
    from pathlib import Path

    from .lang import load_language, read_transcript, suggest_keep

    print(json.dumps(suggest_keep(read_transcript(Path(args.transcript)), load_language(args.lang))))


register("suggest-cuts", _suggest_args, _suggest_run)


def _doctor_args(parser):
    parser.add_argument("--json", action="store_true")


def _doctor_run(args):
    from dataclasses import asdict
    import json

    from .doctor import format_report, run_checks

    checks = run_checks()
    print(json.dumps([asdict(check) for check in checks], indent=2) if args.json else format_report(checks))
    return int(any(not check.ok for check in checks))


register("doctor", _doctor_args, _doctor_run)


def _register_pipeline():
    from functools import partial
    from . import pipeline

    for stage in ("transcribe", "cut", "build", "render", "edit"):
        register(stage, partial(pipeline.add_args, stage), partial(pipeline.execute, stage))


_register_pipeline()


def _inbox_run(args):
    import json
    from .inbox import inbox_dir, pending
    from .profile import load

    print(json.dumps([str(path) for path in pending(inbox_dir(load()[0]))], ensure_ascii=False))


def _export_args(parser):
    parser.add_argument("clip")


def _export_run(args):
    from pathlib import Path
    from .inbox import inbox_dir, next_export_path
    from .profile import load

    print(next_export_path(inbox_dir(load()[0]), Path(args.clip).stem))


def _trash_args(parser):
    parser.add_argument("path")


def _trash_run(args):
    import subprocess
    import sys
    from pathlib import Path
    from .inbox import trash
    from .paths import skill_dir, venv_python

    path = Path(args.path).expanduser().absolute()
    if path.parent.name.casefold() != "finished":
        raise ValueError("Choose an export from a Finished folder.")
    python = venv_python()
    if python.is_file() and Path(sys.executable).absolute() != python.absolute():
        return subprocess.call([str(python), str(skill_dir() / "ve.py"), "trash", str(path)])
    trash(path)


register("inbox", lambda parser: None, _inbox_run)
register("export-name", _export_args, _export_run)
register("trash", _trash_args, _trash_run)


def _tidy_args(parser):
    parser.add_argument("work", nargs="*", help="work folders (default: every one under the drop folder)")


def _tidy_run(args):
    from pathlib import Path
    from . import profile, tidy

    folders = [Path(w).expanduser() for w in args.work] or tidy.work_folders(Path(profile.load()[0]["inbox"]))
    total = 0
    for folder in folders:
        freed, kept = tidy.finished(folder)
        total += freed
        print(f"{folder.name}: kept, {kept}" if kept else f"{folder.name}: freed {freed / 1e6:.0f} MB")
    print(f"Freed {total / 1e6:.0f} MB in all. Plans and transcripts stay; to change an edit, run ve cut and ve build again.")


register("tidy", _tidy_args, _tidy_run)


def _fetch_args(parser):
    parser.add_argument("url", help="a link to one video (YouTube, TikTok, Instagram and most video sites)")
    parser.add_argument("--out", help="folder to save into (default: the drop folder)")


def _fetch_run(args):
    from pathlib import Path
    from . import machine
    from .fetch import fetch, max_height
    from .inbox import inbox_dir
    from .paths import find_tool
    from .profile import load

    folder = Path(args.out).expanduser() if args.out else inbox_dir(load()[0])
    (folder / ".work").mkdir(parents=True, exist_ok=True)
    print(fetch(args.url, folder, max_height(machine.settings()), ffmpeg=find_tool("ffmpeg")))


register("fetch", _fetch_args, _fetch_run)


def _models_args(parser):
    subcommands = parser.add_subparsers(dest="action", required=True)
    subcommands.add_parser("list")
    fetch = subcommands.add_parser("fetch")
    fetch.add_argument("name", nargs="?")


def _models_run(args):
    from .models import MODELS, choose_model, download_model
    from .profile import load

    selected = choose_model(load()[0], 0)
    if args.action == "list":
        for name, data in MODELS.items():
            used = " (selected)" if name == selected else ""
            print(f"{name} — approx. {data['approx_mb']} MB{used}")
    else:
        print(download_model(args.name or selected))


def _install_args(parser):
    parser.add_argument("--root", required=True)


def _install_run(args):
    from pathlib import Path
    from .install import install_local

    install_local(Path(args.root))


def _update_run(args):
    from .install import update

    update()


register("models", _models_args, _models_run)
register("install-local", _install_args, _install_run)
register("update", lambda parser: None, _update_run)


def _motion_args(parser):
    from .motion_cli import add_args
    add_args(parser)


def _motion_run(args):
    from .motion_cli import run
    return run(args)


register("motion", _motion_args, _motion_run)


def _voiceover_args(parser):
    from .voiceover_cli import add_args
    add_args(parser)


def _voiceover_run(args):
    from .voiceover_cli import run
    return run(args)


register("voiceover", _voiceover_args, _voiceover_run)


def _script_args(parser):
    subcommands = parser.add_subparsers(dest="action", required=True)
    check = subcommands.add_parser("check", help="validate a script and estimate its length")
    check.add_argument("script")
    match = subcommands.add_parser("match", help="turn a recording of the script into an edit plan")
    match.add_argument("script")
    match.add_argument("--work", required=True, help="the clip's work folder (after ve transcribe)")
    match.add_argument("--out", help="where to write the plan (default: WORK/plan.json)")


def _script_run(args):
    from pathlib import Path
    from . import script
    from .lang import load_language

    data = script.load_script(Path(args.script).expanduser())
    if args.action == "match":
        import json
        import sys
        from .lang import read_transcript

        work = Path(args.work).expanduser()
        result, warnings = script.match(data, read_transcript(work / "transcript.json"))
        for warning in warnings:
            print(warning, file=sys.stderr)
        out = Path(args.out).expanduser() if args.out else work / "plan.json"
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(out)
        return
    timing = script.estimate(data, script.wpm_for(load_language(data.get("language", "en"))))
    for number, (text, seconds) in enumerate(zip(script.spoken_lines(data), timing["lines"]), 1):
        words = text.split()
        print(f"{number}. {seconds} s  {' '.join(words[:8])}{' …' if len(words) > 8 else ''}")
    print(f"Total: {timing['total']} s")


register("script", _script_args, _script_run)


def _shoot_args(parser):
    parser.add_argument("url", help="a page of the product's website")
    parser.add_argument("--out", default=".", help="folder for the picture (default: here)")
    parser.add_argument("--full", action="store_true", help="the whole page, for a cue that scrolls")
    parser.add_argument("--links", action="store_true", help="also list the site's links, to pick more pages")


def _shoot_run(args):
    from pathlib import Path
    from . import shoot

    print(shoot.shoot(args.url, Path(args.out), full=args.full, links=args.links))


register("shoot", _shoot_args, _shoot_run)


def _prompter_args(parser):
    parser.add_argument("script", help="a script.json")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--lan", action="store_true", help="also open it to phones on the same Wi-Fi")
    parser.add_argument("--record", action="store_true", help="a page that records you with the camera while you read")
    parser.add_argument("--work", help="with --record: the work folder the takes are saved in")
    parser.add_argument("--ui", default="en", help="with --record: the language of the buttons, en (default) or ms")


def _prompter_run(args):
    from pathlib import Path
    from . import prompter, script

    path = Path(args.script).expanduser()
    script.load_script(path)  # refuse a broken script before opening anything
    if args.record and not args.work:
        raise ValueError("--record needs --work WORK, the folder the takes are saved in.")
    work = Path(args.work).expanduser() if args.record else None
    server = prompter.make_server(path, lan=args.lan, port=args.port, record=args.record, work=work, ui=args.ui)
    port = server.server_address[1]
    print(f"Teleprompter: http://127.0.0.1:{port}")
    if args.lan:
        address = prompter.lan_address()
        if address:
            print(f"On your phone (same Wi-Fi): http://{address}:{port}")
        print("Anyone on this network can open the script while this runs.")
    if args.record:
        print(f"Takes are saved in {work / 'takes'}")
        print("A phone only opens its camera over HTTPS. Record with this computer's camera, or open this through "
              "an HTTPS tunnel on your phone (anyone with the tunnel address can then send files here). "
              "Plain --lan http is for reading only.")
    print("Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


register("prompter", _prompter_args, _prompter_run)


def _takes_args(parser):
    subcommands = parser.add_subparsers(dest="action", required=True)
    join = subcommands.add_parser("join", help="join the teleprompter's takes into WORK/recording.mp4")
    join.add_argument("script")
    join.add_argument("--work", required=True, help="the work folder given to ve prompter --record")


def _takes_run(args):
    from pathlib import Path
    from . import script, takes

    data = script.load_script(Path(args.script).expanduser())
    out, report = takes.join(Path(args.work).expanduser(), script.spoken_lines(data))
    print("\n".join(report))
    print(out)


register("takes", _takes_args, _takes_run)
