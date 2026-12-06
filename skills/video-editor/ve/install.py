"""Install skill discovery entries and a local command wrapper."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess

from .inbox import inbox_dir
from .paths import cache_dir, venv_python
from .profile import load


def install_local(root: Path) -> None:
    root = root.resolve()
    source = root / "skills" / "video-editor"
    if not (source / "SKILL.md").is_file():
        raise ValueError(f"The skill was not found in {root}.")
    for relative in (".claude/skills", ".agents/skills"):
        target = Path.home() / relative / "video-editor"
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.resolve() == source.resolve():
            continue
        if os.name == "nt":
            marker = target / ".ve-source"
            if target.exists() and (not marker.is_file() or marker.read_text(encoding="utf-8").strip() != str(root)):
                raise FileExistsError(f"An unrelated skill already exists at {target}.")
            shutil.copytree(source, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
            marker.write_text(str(root) + "\n", encoding="utf-8")
        elif target.exists() or target.is_symlink():
            raise FileExistsError(f"An unrelated skill already exists at {target}.")
        else:
            target.symlink_to(source, target_is_directory=True)
    binary = cache_dir() / "bin"
    binary.mkdir(parents=True, exist_ok=True)
    python, entry = venv_python(), source / "ve.py"
    if os.name == "nt":
        wrapper = f'@echo off\n"{python}" "{entry}" %*\n'
        (binary / "ve.cmd").write_text(wrapper, encoding="utf-8")
    else:
        wrapper = binary / "ve"
        wrapper.write_text(f"#!/bin/sh\nexec {shlex.quote(str(python))} {shlex.quote(str(entry))} \"$@\"\n", encoding="utf-8")
        wrapper.chmod(0o755)
    (cache_dir() / "source.txt").write_text(str(root) + "\n", encoding="utf-8")
    print(f"Drop folder: {inbox_dir(load()[0])}")
    print(f"Editor commands: {binary}")


def update():
    pointer = cache_dir() / "source.txt"
    root = Path(pointer.read_text(encoding="utf-8").strip())
    subprocess.run(["git", "-C", str(root), "pull", "--ff-only"], check=True)
    install_local(root)
