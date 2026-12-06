from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import inbox


class InboxTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.root = inbox.inbox_dir({"inbox": str(root / "Édit Me")})

    def test_pending_excludes_finished_and_hidden(self):
        for name in (".hidden.mov", "done.mp4", "loading.mp4.part", "pending.MOV"):
            (self.root / name).touch()
        (self.root / "Finished" / "done - final v2.mp4").touch()
        self.assertEqual([p.name for p in inbox.pending(self.root)], ["pending.MOV"])

    def test_next_export_never_overwrites(self):
        for version in ("", " v2"):
            (self.root / "Finished" / f"a - final{version}.mp4").touch()
        self.assertEqual(inbox.next_export_path(self.root, "a").name, "a - final v3.mp4")

    def test_name_with_spaces_and_accents(self):
        self.assertEqual(inbox.next_export_path(self.root, "Bilik Hotel é 1").name, "Bilik Hotel é 1 - final.mp4")

    def test_stem_already_final_is_stripped(self):
        self.assertEqual(inbox.next_export_path(self.root, "a - final").name, "a - final.mp4")

    def test_case_insensitive_collision(self):
        (self.root / "Finished" / "A - FINAL.MP4").touch()
        self.assertEqual(inbox.next_export_path(self.root, "a").name, "a - final v2.mp4")

    def test_inbox_created_with_subfolders(self):
        for dir in ("Finished", ".work"):
            self.assertTrue((self.root / dir).is_dir())

    def test_trash_requires_send2trash(self):
        with patch.dict("sys.modules", {"send2trash": None}):
            with self.assertRaisesRegex(RuntimeError, "ve doctor"):
                inbox.trash(self.root / "Finished" / "movie.mp4")
