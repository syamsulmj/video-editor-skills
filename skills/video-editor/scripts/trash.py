"""Move explicitly named exports to the OS Trash or Recycle Bin."""
from argparse import ArgumentParser
from pathlib import Path
import shutil
import sys
import tempfile

from send2trash import send2trash


def move_to_trash(path):
    try:
        send2trash(str(path))
        return "Trash"
    except OSError:
        if not sys.platform.startswith("linux") or not path.is_file():
            raise

    # An unavailable freedesktop trash must never turn a revision into a permanent delete.
    project = path.parent.parent if path.parent.name == "exports" else path.parent
    fallback = project / "_trash"
    fallback.mkdir(exist_ok=True)
    try:
        with (fallback / path.name).open("xb"):
            pass
        destination = fallback / path.name
    except FileExistsError:
        destination = Path(tempfile.mkdtemp(dir=fallback)) / path.name
    shutil.move(str(path), str(destination))
    return str(destination)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    paths = [path.absolute() for path in parser.parse_args().paths]
    for path in paths:
        if not path.is_file():
            parser.error(f"Expected an existing file: {path}")
    for path in paths:
        destination = move_to_trash(path)
        print(f"Moved {path} to {destination}")
