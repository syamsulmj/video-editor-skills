from pathlib import Path
import sys
import tempfile
import unittest

from tests.test_paths import SKILL
from ve.layout import build_layout, write_layout
from ve.presets import load_platform, zones_for

sys.path.insert(0, str(SKILL / "scripts"))
from layout import DEFAULT, load


class LayoutTests(unittest.TestCase):
    def test_default_layout_equals_legacy_values(self):
        with tempfile.TemporaryDirectory() as work:
            self.assertEqual(load(work), DEFAULT)
        self.assertEqual(DEFAULT["caption_low"], 1560)

    def test_layout_overrides_merge(self):
        with tempfile.TemporaryDirectory() as work:
            Path(work, "layout.json").write_text('{"accent":"#0066FF"}', encoding="utf-8")
            self.assertEqual(load(work), {**DEFAULT, "accent": "#0066FF"})

    def test_write_and_load_roundtrip_unicode_path(self):
        with tempfile.TemporaryDirectory(prefix="édit ") as work:
            write_layout(work, {**DEFAULT, "caption_font": "Édit.ttf"})
            self.assertEqual(load(work)["caption_font"], "Édit.ttf")

    def test_build_layout_from_zones_and_profile(self):
        zones = zones_for(load_platform("tiktok"), "karaoke")
        layout = build_layout(zones, "#003399", "Inter", "karaoke", SKILL / "assets/fonts")
        self.assertEqual(layout["caption_y"], 1300)
        self.assertEqual(layout["caption_low"], zones.caption_low)
        self.assertEqual(layout["accent"], "#003399")
        self.assertTrue(Path(layout["caption_font"]).is_absolute())
