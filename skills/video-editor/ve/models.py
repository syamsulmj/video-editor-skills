"""Whisper model selection and resumable downloads."""
from http.client import IncompleteRead
from pathlib import Path
import re
import shutil
import urllib.request

from .paths import cache_dir

_MODEL_ROOT = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/"
MODELS = {
    name: {"file": filename, "url": _MODEL_ROOT + filename, "approx_mb": size}
    for name, filename, size in (
        ("small", "ggml-small.bin", 488),
        ("small-q5", "ggml-small-q5_1.bin", 190),
        ("large-v3-turbo-q5_0", "ggml-large-v3-turbo-q5_0.bin", 574),
        ("large-v3", "ggml-large-v3.bin", 3100),
    )
}
_ALIASES = {"turbo-q5": "large-v3-turbo-q5_0"}


def _lookup(name: str) -> dict:
    try:
        return MODELS[_ALIASES.get(name, name)]
    except KeyError as exc:
        raise ValueError(f"Unknown Whisper model {name!r}. Choose from {', '.join(MODELS)}.") from exc


def model_file(name: str) -> Path:
    return cache_dir() / "models" / _lookup(name)["file"]


def choose_model(profile: dict, ram_gb: float) -> str:
    selection = profile["whisper_model"]
    if selection == "auto":
        return "large-v3-turbo-q5_0" if ram_gb >= 16 else "small"
    return _ALIASES.get(selection, selection)


def download_model(name: str | None = None, target: Path | None = None) -> str:
    if name is None:
        from .profile import load
        name = choose_model(load()[0], 0)
    model = _lookup(name)
    target = Path(target) if target is not None else model_file(name)
    if target.is_file() and target.stat().st_size:
        return str(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + ".part")
    print(f"Downloading Whisper {name} (approx. {model['approx_mb']} MB)...", flush=True)
    for attempt in range(1, 21):
        have = part.stat().st_size if part.is_file() else 0
        request = urllib.request.Request(model["url"], headers={"Range": f"bytes={have}-"} if have else {})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                append = have > 0 and response.status == 206
                remaining = int(response.headers.get("Content-Length", 0))
                expected = (have if append else 0) + remaining
                with part.open("ab" if append else "wb") as output:
                    shutil.copyfileobj(response, output, 1 << 20)
            size = part.stat().st_size
            if size and (not remaining or size == expected):
                break
        except (OSError, ValueError, IncompleteRead) as exc:
            if getattr(exc, "code", None) == 416:
                length = re.fullmatch(r"bytes \*/(\d+)", exc.headers.get("Content-Range", ""))
                if length and have == int(length[1]):
                    break
                part.unlink(missing_ok=True)
            print(f"Download interrupted ({exc}). Retrying {attempt}/20.", flush=True)
    else:
        raise RuntimeError("The model download failed. Check your connection and rerun setup.")
    part.replace(target)
    return str(target)
