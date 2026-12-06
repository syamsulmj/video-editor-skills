"""Pixel checks against the reference overlay composition."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.test_paths import SKILL

GOLDEN = Path(__file__).with_name("fixtures") / "render" / "golden_cardqa.jpg"


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class OverlayTests(unittest.TestCase):
    def setUp(self):
        if not shutil.which("ffmpeg") or importlib.util.find_spec("PIL") is None:
            self.skipTest("needs FFmpeg and Pillow")
        cache = Path(os.environ.get("VE_CACHE", "~/.cache/video-editor")).expanduser()
        for name in ("NunitoSans.ttf", "InstrumentSerif-Italic.ttf", "NotoColorEmoji.ttf"):
            if not (cache / "fonts" / name).is_file():
                self.skipTest(f"needs {name}")
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=#343758:s=1080x1920:r=12",
                        "-t", "1.5", "-c:v", "libx264", "-threads", "2", str(self.root / "cut.mov")], check=True)
        self.write("words_cut.json", [[.2, .6, "Room"], [.6, 1.4, "details"]])
        self.write("chunks.json", {"chunks": [[0, 1]], "key": [0], "style": "subtitle"})
        self.write("scenes.json", {"scenes": [
            {"type": "headline", "t0": 0, "t1": 1.4, "lines": [[{"text": "Room", "color": "orange"}]]},
            {"type": "tiles", "t0": 0, "t1": 1.4, "y": 430, "title": "Features",
             "items": [{"icon": "🛏️", "name": "Bed", "t": .2}]},
        ]})

    def write(self, name, data):
        (self.root / name).write_text(json.dumps(data), encoding="utf-8")

    def render(self, script=None):
        from PIL import Image

        subprocess.run([sys.executable, str(script or SKILL / "scripts/overlay.py"), str(self.root),
                        "cardqa", "1.0"], check=True)
        with Image.open(self.root / "qa_cards.jpg") as image:
            return image.copy()

    def test_overlay_qa_default_layout_golden(self):
        from PIL import Image, ImageChops

        baseline = os.environ.get("VE_XP_BASELINE")
        if baseline:
            self.render(Path(baseline) / "overlay.py")
            GOLDEN.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.root / "qa_cards.jpg", GOLDEN)
        if not GOLDEN.is_file():
            self.skipTest("golden picture has not been captured")
        with Image.open(GOLDEN) as expected:
            self.assertIsNone(ImageChops.difference(expected, self.render()).getbbox())

    def test_layout_accent_changes_frame(self):
        from PIL import ImageChops

        before = self.render()
        self.write("layout.json", {"accent": "#0066FF"})
        after = self.render()
        self.assertIsNotNone(ImageChops.difference(before, after).getbbox())

    @unittest.skipUnless(os.environ.get("VE_DOC_IMAGES") == "1" or os.environ.get("VE_XP_BASELINE"), "README stills are opt-in")
    def test_capture_format_examples(self):
        from ve.plan import build_chunks, build_scenes

        destination = SKILL.parents[1] / "docs/images"
        for fmt in ("talking-head", "promo", "listicle", "room-tour"):
            with self.subTest(format=fmt):
                example = SKILL / "examples" / fmt
                plan = json.loads((example / "plan.json").read_text(encoding="utf-8"))
                words = json.loads((example / "transcript_words.json").read_text(encoding="utf-8"))
                scenes = build_scenes(plan["cards"], plan.get("hook"), words)
                start = 0 if plan.get("hook") else scenes["scenes"][0]["t0"]
                self.write("words_cut.json", words)
                self.write("chunks.json", build_chunks(words, plan["captions"], {}))
                self.write("scenes.json", scenes)
                # Loop the source so a late spoken phrase can be captured without changing its timing.
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                                "color=c=#343758:s=1080x1920:r=12", "-t", "13",
                                "-c:v", "libx264", "-threads", "2", str(self.root / "cut.mov")], check=True)
                subprocess.run([sys.executable, str(SKILL / "scripts/overlay.py"), str(self.root),
                                "cardqa", str(start + .9)], check=True)
                from PIL import Image

                with Image.open(self.root / "qa_cards.jpg") as image:
                    image.crop((0, 0, 360, 640)).resize((225, 400)).save(destination / f"{fmt}.jpg", quality=88)
