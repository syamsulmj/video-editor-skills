import json
import os
from pathlib import Path
import tempfile
import unittest

from tests.test_paths import SKILL  # noqa: F401  (puts the skill on the import path)
from ve import profile, tidy


class TidyTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="tidy ")))
        self.clip = self.root / "my clip.mov"
        self.clip.write_bytes(b"source")
        self.work = self.root / ".work" / "my clip-abc"
        (self.work / "explain" / "frames").mkdir(parents=True)
        (self.work / "source.json").write_text(json.dumps({"clip": str(self.clip)}))
        for name, size in {"captions.mov": 300, "composed.mp4": 50, "music.wav": 10, "music_synth.wav": 8,
                           "clicks.wav": 4, "cut.mov": 100, "audio.wav": 2, "qa_cards.jpg": 1,
                           "plan.json": 1, "transcript.json": 1, "transcript.md": 1, "chunks.json": 1}.items():
            (self.work / name).write_bytes(b"x" * size)
        (self.work / "explain" / "frames" / "00001.png").write_bytes(b"x" * 20)

    def names(self):
        return sorted(p.relative_to(self.work).as_posix() for p in self.work.rglob("*") if p.is_file())

    def test_after_render_drops_only_what_the_next_render_rebuilds(self):
        self.assertEqual(tidy.after_render(self.work), 372)
        self.assertEqual(self.names(), ["audio.wav", "chunks.json", "cut.mov", "explain/frames/00001.png", "plan.json",
                                        "qa_cards.jpg", "source.json", "transcript.json", "transcript.md"])

    def test_finished_keeps_only_the_plan_transcript_and_settings(self):
        freed, kept = tidy.finished(self.work)
        self.assertEqual((freed, kept), (495, None))
        self.assertEqual(self.names(), ["chunks.json", "plan.json", "source.json", "transcript.json", "transcript.md"])

    def test_finished_keeps_the_cut_when_the_source_clip_is_gone(self):
        self.clip.unlink()
        freed, kept = tidy.finished(self.work)
        self.assertEqual(freed, 0)
        self.assertIn("source clip is gone", kept)
        self.assertIn("cut.mov", self.names())

    def test_a_linked_file_is_unlinked_not_followed(self):
        outside = self.root / "keep me.mov"
        outside.write_bytes(b"precious")
        (self.work / "cut.mov").unlink()
        os.symlink(outside, self.work / "cut.mov")
        tidy.finished(self.work)
        self.assertEqual(outside.read_bytes(), b"precious")
        self.assertFalse((self.work / "cut.mov").is_symlink())

    def test_work_folders_are_the_ones_ve_claimed(self):
        (self.root / ".work" / "stray").mkdir()
        self.assertEqual(tidy.work_folders(self.root), [self.work])

    def test_tidy_after_render_is_on_by_default(self):
        self.assertIs(profile.DEFAULTS["tidy"], True)


    def test_render_tidies_when_the_profile_says_so(self):
        from ve import pipeline
        self.assertIn("Freed", pipeline._tidy_after_render(self.work, {"tidy": True}))
        self.assertFalse((self.work / "captions.mov").exists())
        (self.work / "captions.mov").write_bytes(b"x")
        self.assertIsNone(pipeline._tidy_after_render(self.work, {"tidy": False}))
        self.assertTrue((self.work / "captions.mov").exists())

    def test_ve_tidy_reports_each_folder(self):
        import contextlib
        import io
        from types import SimpleNamespace
        from ve import cli
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli._tidy_run(SimpleNamespace(work=[str(self.work)]))
        self.assertIn("my clip-abc: freed", out.getvalue())
        self.assertFalse((self.work / "cut.mov").exists())


if __name__ == "__main__":
    unittest.main()
