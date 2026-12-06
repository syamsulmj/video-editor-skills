"""Shared native-platform paths and executable/SVG discovery (no shell required)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ve.models import download_model
from ve.paths import cache_dir, find_tool, venv_python

CACHE = cache_dir()


def svg_to_png(path, height):
    # Preserve the existing Cairo rendering on macOS/Linux. Windows wheels bundle
    # resvg's native engine, so users need neither Cairo DLLs nor a Rust compiler.
    if sys.platform == "win32":
        import resvg_py
        return resvg_py.svg_to_bytes(svg_path=str(path), height=height)
    import cairosvg
    return cairosvg.svg2png(url=str(path), output_height=height)
