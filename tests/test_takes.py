import contextlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from tests.test_paths import SKILL
from tests.test_prompter import SCRIPT
from ve import cli, takes
from ve.paths import find_tool


def have_ffmpeg() -> bool:
    try:
        find_tool("ffmpeg"), find_tool("ffprobe")
    except FileNotFoundError:
        return False
    return True


def ffmpeg(*args):
    return subprocess.run([find_tool("ffmpeg"), "-y", "-v", "error", *args], capture_output=True, check=True)


def streams(path):
    result = subprocess.run([find_tool("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-count_frames",
                             "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def pixel(path, at: float, x: int, y: int) -> tuple:
    return tuple(ffmpeg("-ss", str(at), "-i", str(path), "-frames:v", "1", "-vf", f"crop=2:2:{x}:{y}",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-").stdout[:3])


@unittest.skipUnless(have_ffmpeg(), "ffmpeg is not installed")
class JoinTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.work = self.root / "work"
        (self.work / "takes").mkdir(parents=True)
        self.script = self.root / "script.json"
        self.script.write_text(json.dumps(SCRIPT), encoding="utf-8")

    def make(self, name, seconds, size="360x640", rate=25, audio=True, video=None, volume="-30dB"):
        args = ["-f", "lavfi", "-i", video or f"testsrc=size={size}:rate={rate}:duration={seconds}"]
        if audio:
            args += ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=44100:duration={seconds}",
                     "-af", f"volume={volume}", "-c:a", "aac"]
        path = self.work / "takes" / name
        ffmpeg(*args, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path))
        return path

    def join(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = cli.main(["takes", "join", str(self.script), "--work", str(self.work)])
        return code, out.getvalue(), err.getvalue()

    def rotated(self):
        """A landscape file, red on the left and blue on the right, that says "turn me upright"."""
        flat = self.make("flat.mp4", 2, video="color=red:s=640x360:r=30:d=2,drawbox=x=320:w=320:h=360:color=blue:t=fill")
        path = self.work / "takes" / "line-02-take-01.mp4"
        ffmpeg("-display_rotation", "90", "-i", str(flat), "-c", "copy", str(path))
        flat.unlink()
        return path

    def test_joins_every_take_in_order_as_portrait_30_fps(self):
        self.make("line-01-take-02.mp4", 3)
        self.make("line-01-take-01.mp4", 2)
        self.rotated()
        code, out, err = self.join()
        self.assertEqual(code, 0, err)
        joined = self.work / "recording.mp4"
        info = streams(joined)
        self.assertEqual(sorted(s["codec_type"] for s in info["streams"]), ["audio", "video"])
        video = next(s for s in info["streams"] if s["codec_type"] == "video")
        audio = next(s for s in info["streams"] if s["codec_type"] == "audio")
        self.assertEqual((video["width"], video["height"], video["r_frame_rate"], video["codec_name"]),
                         (1080, 1920, "30/1", "h264"))
        self.assertEqual((audio["codec_name"], audio["sample_rate"]), ("aac", "48000"))
        total = 2 + 3 + 2 + 2 * 0.3
        self.assertAlmostEqual(float(info["format"]["duration"]), total, delta=0.15)
        self.assertAlmostEqual(int(video["nb_read_frames"]) / 30, total, delta=0.1)
        self.assertAlmostEqual(float(audio["duration"]), float(video["duration"]), delta=0.08)
        self.assertLess(out.index("line-01-take-01"), out.index("line-01-take-02"))
        self.assertLess(out.index("line-01-take-02"), out.index("line-02-take-01"))
        self.assertIn("No take of line 3", out)
        # the rotated take stands upright: the two colours are now above each other
        top, bottom = pixel(joined, total - 1, 540, 300), pixel(joined, total - 1, 540, 1600)
        self.assertEqual(sorted([top.index(max(top)), bottom.index(max(bottom))]), [0, 2], (top, bottom))
        self.assertEqual(pixel(joined, total - 1, 100, 300), top)

    def test_voice_is_brought_to_about_minus_14_lufs(self):
        self.make("line-01-take-01.mp4", 6, volume="-25dB")
        self.assertEqual(self.join()[0], 0)
        report = subprocess.run([find_tool("ffmpeg"), "-i", str(self.work / "recording.mp4"), "-vn", "-af", "ebur128",
                                 "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
        self.assertAlmostEqual(float(re.findall(r"I:\s+(-?[\d.]+) LUFS", report)[-1]), -14, delta=1.5)

    def test_takes_without_sound_and_silent_takes_join(self):
        self.make("line-01-take-01.mp4", 1, audio=False)
        self.make("line-02-take-01.mp4", 1, volume="0")
        code, _, err = self.join()
        self.assertEqual(code, 0, err)
        self.assertEqual(len(streams(self.work / "recording.mp4")["streams"]), 2)

    def test_whole_takes_come_first_and_extra_lines_are_left_out(self):
        self.make("line-01-take-01.mp4", 1)
        self.make("line-00-take-01.mp4", 1)
        self.make("line-09-take-01.mp4", 1)
        code, out, err = self.join()
        self.assertEqual(code, 0, err)
        self.assertLess(out.index("line-00-take-01"), out.index("line-01-take-01"))
        self.assertIn("Left out line-09-take-01.mp4", out)
        self.assertNotIn("No take of line", out)  # the whole-script take may hold them
        self.assertAlmostEqual(float(streams(self.work / "recording.mp4")["format"]["duration"]), 2.3, delta=0.15)

    def test_a_broken_take_keeps_the_last_recording(self):
        (self.work / "takes" / "line-01-take-01.mp4").write_bytes(b"not a video")
        (self.work / "recording.mp4").write_bytes(b"earlier")
        code, _, err = self.join()
        self.assertEqual(code, 1)
        self.assertIn("line-01-take-01.mp4", err)
        self.assertEqual((self.work / "recording.mp4").read_bytes(), b"earlier")

    def test_no_takes(self):
        code, _, err = self.join()
        self.assertEqual(code, 1)
        self.assertIn("No takes", err)
