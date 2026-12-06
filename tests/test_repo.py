from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class Repo(unittest.TestCase):
    def test_layout(self):
        for path in ("LICENSE", "NOTICE.md", "skills/video-editor/scripts",
                     "skills/video-editor/examples/room-tour", "docs/BASE.md"):
            self.assertTrue((ROOT / path).exists(), path)

    def test_license_is_mit_and_notice_credits_both(self):
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))
        notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("claude-shorts", notice)
        self.assertIn("khai-editor", notice)
