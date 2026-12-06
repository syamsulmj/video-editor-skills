from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.test_paths import SKILL
from ve.probe import parse_probe, probe
from ve.reframe import reframe_filter


def sample(**fields):
    return {"format": {"duration": "2.0"}, "streams": [
        {"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "30000/1001",
         "avg_frame_rate": "30/1", **fields}]}


class ProbeTests(unittest.TestCase):
    def test_parse_rotation_tag_swaps_dims(self):
        result = parse_probe(sample(tags={"rotate": "90"}))
        self.assertEqual((result["width"], result["height"], result["orientation"]), (1080, 1920, "portrait"))

    def test_parse_display_matrix_rotation(self):
        self.assertEqual(parse_probe(sample(side_data_list=[{"rotation": -90}]))["width"], 1080)

    def test_parse_fps_uses_r_frame_rate(self):
        self.assertEqual(parse_probe(sample())["fps"], "30000/1001")

    def test_parse_no_audio_stream_has_audio_false(self):
        self.assertFalse(parse_probe(sample())["has_audio"])

    def test_square_orientation(self):
        self.assertEqual(parse_probe(sample(width=1100))["orientation"], "square")

    def test_filter_portrait_exact_is_plain_scale(self):
        self.assertEqual(reframe_filter(1080, 1920), "scale=1080:1920:flags=lanczos")

    def test_filter_landscape_fill_centre(self):
        self.assertTrue(reframe_filter(1920, 1080).startswith("crop=608:1080:656:0"))

    def test_filter_fill_respects_face_and_clamps(self):
        self.assertIn(":0:0,", reframe_filter(1920, 1080, face_cx=0.05))
        self.assertIn(":1312:0,", reframe_filter(1920, 1080, face_cx=0.99))

    def test_filter_fit_contains_overlay(self):
        self.assertIn("overlay=", reframe_filter(1920, 1080, mode="fit"))


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class RenderCutTests(unittest.TestCase):
    def render(self, audio):
        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                self.skipTest(f"needs {tool}")
        with tempfile.TemporaryDirectory(prefix="reframe é ") as directory:
            work = Path(directory)
            clip = work / "source clip.mp4"
            command = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=1920x1080:rate=30"]
            if audio:
                command += ["-f", "lavfi", "-i", "sine=frequency=440"]
            subprocess.run([*command, "-t", "2", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-threads", "2", str(clip)], check=True)
            (work / "segments.json").write_text(json.dumps([{"sf": 0, "ef": 60}]), encoding="utf-8")
            output = subprocess.check_output([sys.executable, str(SKILL / "scripts/render_cut.py"),
                                              str(clip), str(work)], text=True)
            self.assertIn("60 frames", output)
            return probe(str(work / "cut.mov"))

    def test_render_cut_landscape_to_vertical(self):
        result = self.render(audio=True)
        self.assertEqual((result["width"], result["height"]), (1080, 1920))

    def test_render_cut_silent_clip(self):
        self.assertTrue(self.render(audio=False)["has_audio"])
