import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import fetch, inbox


class FakeYDL:
    """Stands in for yt_dlp.YoutubeDL: records the options and writes the merged file plus a leftover part."""
    seen = {}

    def __init__(self, options):
        FakeYDL.seen = options

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=True):
        folder = Path(FakeYDL.seen["paths"]["home"])
        final = folder / "Laptop repair POV [abc123].mp4"
        final.write_bytes(b"video")
        (folder / "Laptop repair POV [abc123].f137.mp4").write_bytes(b"part")
        return {"id": "abc123", "title": "Laptop repair POV", "uploader": "A Shop",
                "webpage_url": url, "duration": 42, "license": None,
                "requested_downloads": [{"filepath": str(final)}]}


class FetchTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.inbox = inbox.inbox_dir({"inbox": str(root / "Edit Me")})

    def test_lite_caps_at_1080_and_full_at_2160(self):
        self.assertEqual(fetch.max_height({"profile": "lite"}), 1080)
        self.assertEqual(fetch.max_height({"profile": "full"}), 2160)

    def test_format_prefers_mp4_under_the_cap(self):
        selector = fetch.format_selector(1080)
        self.assertIn("height<=1080", selector)
        # H.264 first: QuickTime and Finder previews cannot play VP9 or AV1.
        self.assertTrue(selector.startswith("bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/"))
        self.assertTrue(selector.endswith("/b"))

    def test_rejects_anything_but_a_web_link(self):
        for bad in ("file:///etc/passwd", "ftp://x/y.mp4", "not a link", ""):
            with self.assertRaises(ValueError):
                fetch.fetch(bad, self.inbox, 1080, ydl_class=FakeYDL)

    def test_download_lands_in_the_inbox_with_its_source(self):
        url = "https://www.youtube.com/watch?v=abc123"
        path = fetch.fetch(url, self.inbox, 1080, ydl_class=FakeYDL)
        self.assertEqual(path, self.inbox / "Laptop repair POV [abc123].mp4")
        self.assertEqual(inbox.pending(self.inbox), [path])
        source = json.loads(path.with_suffix(".source.json").read_text(encoding="utf-8"))
        self.assertEqual(source["url"], url)
        self.assertEqual(source["uploader"], "A Shop")

    def test_partial_files_never_reach_the_inbox(self):
        fetch.fetch("https://example.com/v", self.inbox, 1080, ydl_class=FakeYDL)
        self.assertFalse(list(self.inbox.glob("*.f137.mp4")))
        self.assertFalse(list((self.inbox / ".work").glob("fetch-*")))

    def test_single_video_merged_to_mp4_with_the_cap(self):
        fetch.fetch("https://example.com/v", self.inbox, 720, ydl_class=FakeYDL)
        self.assertTrue(FakeYDL.seen["noplaylist"])
        self.assertEqual(FakeYDL.seen["merge_output_format"], "mp4")
        self.assertIn("height<=720", FakeYDL.seen["format"])

    def test_existing_file_is_not_overwritten(self):
        (self.inbox / "Laptop repair POV [abc123].mp4").write_bytes(b"mine")
        path = fetch.fetch("https://example.com/v", self.inbox, 1080, ydl_class=FakeYDL)
        self.assertEqual(path.name, "Laptop repair POV [abc123] 2.mp4")
        self.assertEqual((self.inbox / "Laptop repair POV [abc123].mp4").read_bytes(), b"mine")

    def test_a_failed_download_is_one_clear_error_and_leaves_nothing(self):
        class Unavailable(FakeYDL):
            def extract_info(self, url, download=True):
                raise Exception("ERROR: [youtube] xyz: This video is unavailable")
        with self.assertRaisesRegex(RuntimeError, r"^Could not download https://example.com/v: \[youtube\] xyz: This video is unavailable$"):
            fetch.fetch("https://example.com/v", self.inbox, 1080, ydl_class=Unavailable)
        self.assertFalse(list((self.inbox / ".work").glob("fetch-*")))

    def test_missing_package_points_to_setup(self):
        with patch.dict("sys.modules", {"yt_dlp": None}):
            with self.assertRaisesRegex(RuntimeError, "ve doctor"):
                fetch.fetch("https://example.com/v", self.inbox, 1080)


if __name__ == "__main__":
    unittest.main()
