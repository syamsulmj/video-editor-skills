"""Product shots: a phone-sized screenshot of a web page, for explain cues that show the real product."""
from pathlib import Path
import re
from urllib.parse import urlparse

PHONE = (390, 844)  # CSS pixels; saved at 2x


def shot_name(url: str) -> str:
    parts = urlparse(url)
    slug = re.sub(r"[^A-Za-z0-9.]+", "-", f"{parts.netloc}{parts.path}").strip("-") or "page"
    return f"{slug}.png"


def shoot(url: str, out_dir: Path, full: bool = False, links: bool = False, run=None) -> Path:
    """Save URL as it looks on a phone. `full` keeps the whole page (for a scrolling cue), not just the first screen."""
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("Give a web address that starts with http:// or https://.")
    out_dir = Path(out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / shot_name(url)
    if run is None:
        from . import motion
        run = lambda args: print(motion._run(motion.renderer(*args)).stdout, end="")
    args = ["shoot", url, out, *PHONE, "full" if full else "screen"]
    run(args + ["links"] if links else args)
    return out
