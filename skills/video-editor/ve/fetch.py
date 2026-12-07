"""Download a clip from a web link into the drop folder with yt-dlp."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
from urllib.parse import urlparse
from uuid import uuid4


def max_height(machine_info: dict) -> int:
    """Lite machines stop at 1080p: the export is 1080x1920 anyway, and 4K costs memory and disk."""
    return 1080 if machine_info.get("profile") == "lite" else 2160


def format_selector(height: int) -> str:
    """H.264 first (QuickTime and Finder previews cannot play VP9 or AV1), then any pair under the cap, then anything."""
    return (f"bv*[height<={height}][vcodec^=avc1]+ba[ext=m4a]/"
            f"bv*[height<={height}]+ba/b[height<={height}]/b")


def _free_name(folder: Path, name: str) -> Path:
    path = folder / name
    stem, suffix, n = path.stem, path.suffix, 2
    while path.exists():
        path = folder / f"{stem} {n}{suffix}"
        n += 1
    return path


class _Quiet:
    """yt-dlp prints its own ERROR line before raising; the raised message is enough."""
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


def fetch(url: str, inbox: Path, height: int, ydl_class=None, ffmpeg: str | None = None) -> Path:
    """Download one video and return its path in the drop folder. Never overwrites an existing clip."""
    if urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc:
        raise ValueError(f"Give a web link that starts with http:// or https:// (got {url!r}).")
    if ydl_class is None:
        try:
            from yt_dlp import YoutubeDL as ydl_class
        except ImportError as exc:
            raise RuntimeError("Link downloads need yt-dlp. Please run ve doctor.") from exc
    # Download into a private folder: yt-dlp writes separate video and audio parts
    # before merging, and the drop folder must only ever show finished clips.
    work = inbox / ".work" / f"fetch-{uuid4().hex[:8]}"
    work.mkdir(parents=True)
    options = {
        "format": format_selector(height),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "paths": {"home": str(work), "temp": str(work)},
        "outtmpl": "%(title).80B [%(id)s].%(ext)s",
        "windowsfilenames": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "logger": _Quiet(),
    }
    if ffmpeg:
        options["ffmpeg_location"] = ffmpeg
    try:
        try:
            with ydl_class(options) as ydl:
                info = ydl.extract_info(url, download=True)
        except Exception as exc:  # yt-dlp raises its own DownloadError, which the CLI would not catch
            reason = str(exc).removeprefix("ERROR: ").strip() or type(exc).__name__
            raise RuntimeError(f"Could not download {url}: {reason}") from exc
        downloads = (info or {}).get("requested_downloads") or []
        if not downloads or not Path(downloads[0]["filepath"]).is_file():
            raise RuntimeError("The download finished without a video file.")
        source = Path(downloads[0]["filepath"])
        final = _free_name(inbox, source.name)
        shutil.move(str(source), str(final))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    record = {
        "url": url,
        "page": info.get("webpage_url", url),
        "title": info.get("title"),
        "uploader": info.get("uploader"),
        "id": info.get("id"),
        "duration": info.get("duration"),
        "license": info.get("license"),
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    final.with_suffix(".source.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return final
