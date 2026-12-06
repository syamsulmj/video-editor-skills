"""Run the installed Linux media pipeline with a deterministic transcript."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.test_paths import SKILL


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class SmokeTest(unittest.TestCase):
    def test_landscape_video_edit_and_revision(self):
        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                self.skipTest(f"needs {tool}")
        for package in ("PIL", "cv2"):
            if importlib.util.find_spec(package) is None:
                self.skipTest(f"needs {package}")
        cache = Path(os.environ.get("VE_CACHE", "~/.cache/video-editor")).expanduser()
        if not (cache / "models/face_detection_yunet_2023mar.onnx").is_file():
            self.skipTest("needs installed YuNet assets")
        with tempfile.TemporaryDirectory(prefix="video editor test é ") as directory:
            root = Path(directory)
            inbox = root / "Edit Me"
            inbox.mkdir()
            clip = inbox / "Demo clip.mp4"
            work = root / "Work space"
            work.mkdir()
            reference = root / "plan.json"

            def call(*cmd):
                return subprocess.check_output(cmd, encoding="utf-8", stderr=subprocess.STDOUT)

            settings = root / "settings"
            settings.mkdir()
            (settings / "profile.json").write_text(json.dumps({
                "inbox": str(inbox), "sfx": False, "grade": False
            }), encoding="utf-8")
            env = {**os.environ, "VE_HOME": str(settings)}

            def ve(*args):
                result = subprocess.run([sys.executable, str(SKILL / "ve.py"), *map(str, args)],
                                        env=env, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            call("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=12",
                 "-f", "lavfi", "-i", "sine=frequency=400:sample_rate=48000",
                 "-t", "6", "-c:v", "libx264", "-threads", "2", str(clip))
            transcript = [
                {"w": word, "start": start, "end": end}
                for word, start, end in (("A", 0, .3), ("simple", .3, 1.2), ("demo", 1.2, 2.3),
                                         ("in", 2.3, 3.3), ("portrait", 3.3, 4.5), ("today.", 4.5, 6.0))
            ]
            (work / "transcript.json").write_text(json.dumps({"duration": 6, "chunks": [{"words": transcript}]}),
                                                  encoding="utf-8")
            reference.write_text(json.dumps({
                "version": 1, "format": "talking-head", "keep": [{"from": "A simple demo", "to": "portrait today"}],
                "captions": {"key": ["portrait"]},
                "cards": [{"type": "pill", "at": "simple demo", "text": "Portrait demo"}],
            }), encoding="utf-8")
            ve("cut", clip, "--plan", reference, "--work", work)
            ve("build", "--plan", reference, "--work", work)
            ve("render", clip, "--work", work)
            output = inbox / "Finished" / "Demo clip - final.mp4"
            data = json.loads(call("ffprobe", "-v", "error", "-show_streams", "-of", "json", str(output)))
            streams = {stream["codec_type"]: stream for stream in data["streams"]}
            self.assertIn("audio", streams)
            video = streams["video"]
            self.assertEqual((video["width"], video["height"], video["codec_name"]), (1080, 1920, "h264"))
            words = json.loads((work / "words_cut.json").read_text(encoding="utf-8"))
            self.assertLessEqual(abs(int(video["nb_frames"]) - round(words[-1][1] * 12)), 1)
            analysis = call("ffmpeg", "-hide_banner", "-nostats", "-i", str(output), "-af", "ebur128", "-f", "null", "-")
            integrated = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", analysis)[-1])
            self.assertAlmostEqual(integrated, -14, delta=1.5)
            original = hashlib.sha256(output.read_bytes()).digest()
            ve("render", clip, "--work", work)
            self.assertTrue((output.parent / "Demo clip - final v2.mp4").is_file())
            self.assertEqual(hashlib.sha256(output.read_bytes()).digest(), original)
            if os.environ.get("VE_DOC_IMAGES") == "1":
                images = SKILL.parents[1] / "docs/images"
                for source, name in ((clip, "demo-before.jpg"), (output, "demo-after.jpg")):
                    call("ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", str(source),
                         "-frames:v", "1", "-vf", "scale=-2:480", str(images / name))
