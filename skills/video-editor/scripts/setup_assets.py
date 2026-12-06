"""Download the small, shared render assets once."""
import os
import shutil
import tempfile
from urllib.parse import quote
from urllib.request import urlopen

from editor_platform import FONTS, MODEL

GOOGLE_FONTS = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
ASSETS = {
    FONTS / "NunitoSans.ttf": GOOGLE_FONTS + "nunitosans/" + quote("NunitoSans[YTLC,opsz,wdth,wght].ttf"),
    FONTS / "NunitoSans-Italic.ttf": GOOGLE_FONTS + "nunitosans/" + quote("NunitoSans-Italic[YTLC,opsz,wdth,wght].ttf"),
    FONTS / "InstrumentSerif-Italic.ttf": GOOGLE_FONTS + "instrumentserif/InstrumentSerif-Italic.ttf",
    FONTS / "NotoColorEmoji.ttf": "https://raw.githubusercontent.com/googlefonts/noto-emoji/v2.047/fonts/NotoColorEmoji.ttf",
    MODEL: "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/" + MODEL.name,
}


def download(path, url):
    if path.is_file() and path.stat().st_size:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {path.name}...", flush=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream, urlopen(url, timeout=90) as response:
            shutil.copyfileobj(response, stream)
        if not os.path.getsize(temporary):
            raise OSError(f"Empty download from {url}")
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


if __name__ == "__main__":
    for path, url in ASSETS.items():
        download(path, url)
