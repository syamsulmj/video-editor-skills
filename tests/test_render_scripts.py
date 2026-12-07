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

    def test_explain_frames_sit_under_the_captions(self):
        from PIL import Image

        frames = self.root / "explain" / "frames"
        frames.mkdir(parents=True)
        Image.new("RGB", (1080, 1920), (0, 200, 0)).save(frames / "00030.png")  # a cutaway frame comes as RGB
        self.write("scenes.json", {"scenes": []})
        image = self.render()
        r, g, b = image.getpixel((10, 10))
        self.assertTrue(g > 150 and r < 60 and b < 60, (r, g, b))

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


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class ComposeSplitTests(unittest.TestCase):
    def test_split_moves_the_speaker_into_the_top_half(self):
        from PIL import Image

        if not shutil.which("ffmpeg"):
            self.skipTest("needs FFmpeg")
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        ramp = Image.linear_gradient("L").resize((1080, 1920)).convert("RGB")
        ramp.save(root / "ramp.png")
        subprocess.run(["ffmpeg", "-v", "error", "-loop", "1", "-r", "30", "-i", str(root / "ramp.png"), "-f", "lavfi",
                        "-i", "sine=frequency=440:sample_rate=48000", "-t", "3", "-c:v", "libx264", "-pix_fmt",
                        "yuv420p", "-c:a", "pcm_s16le", "-shortest", str(root / "cut.mov")], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=black@0.0:s=1080x1920:r=30,format=rgba",
                        "-t", "3", "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le",
                        str(root / "captions.mov")], check=True)
        (root / "explain.json").write_text(json.dumps({"cues": [
            {"type": "list", "layout": "split", "t0": 1.0, "t1": 2.6, "crop_y": 600}]}), encoding="utf-8")
        subprocess.run([sys.executable, str(SKILL / "scripts/compose.py"), str(root), str(root / "out.mp4"),
                        "--no-music"], check=True, capture_output=True)

        def row(t):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(root / "out.mp4"), "-frames:v", "1",
                            str(root / "f.png")], check=True)
            with Image.open(root / "f.png") as frame:
                return frame.convert("L").getpixel((540, 100))

        before, during = row(0.5), row(1.8)
        self.assertLess(abs(before - 100 * 255 / 1920), 8)           # untouched: row 100 of the source
        self.assertLess(abs(during - 700 * 255 / 1920), 8)           # split: row 600 + 100 of the source
