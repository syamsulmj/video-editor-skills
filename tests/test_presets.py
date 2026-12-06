import unittest

from tests.test_paths import SKILL
from ve.presets import load_platform, zones_for


class PresetTests(unittest.TestCase):
    def test_all_three_platforms_load(self):
        for name in ("tiktok", "reels", "shorts"):
            preset = load_platform(name)
            self.assertEqual((preset["width"], preset["height"], preset["lufs"]), (1080, 1920, -14))

    def test_default_zones_keep_current_values(self):
        zones = zones_for(load_platform("tiktok"))
        self.assertEqual(zones.caption_y, 1200)
        self.assertEqual(zones.caption_low, 1497)
        self.assertGreaterEqual(zones.card_top, 220)

    def test_karaoke_default_1300(self):
        self.assertEqual(zones_for(load_platform("tiktok"), "karaoke").caption_y, 1300)

    def test_tight_bottom_moves_caption_up(self):
        preset = load_platform("tiktok")
        preset["safe"]["bottom"] = 0.40
        self.assertEqual(zones_for(preset).caption_y, 1152 - 48)

    def test_unknown_platform_lists_names(self):
        with self.assertRaisesRegex(KeyError, "tiktok.*reels.*shorts"):
            load_platform("unknown")

    def test_every_preset_has_source_and_checked_fields(self):
        for name in ("tiktok", "reels", "shorts"):
            self.assertTrue(load_platform(name)["source"].startswith("https://"))
            self.assertTrue(load_platform(name)["checked"])
