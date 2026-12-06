from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, VE_HOME=directory))
        self.path = Path(directory) / "profile.json"

    def test_defaults_when_missing(self):
        self.assertEqual(profile.load(), (profile.DEFAULTS, []))

    def test_roundtrip_unicode(self):
        updated = profile.set_value(profile.DEFAULTS, "inbox", "~/Videos/Édit Me")
        profile.save(updated)
        self.assertEqual(profile.load(), (updated, []))

    def test_corrupt_file_falls_back_and_reports(self):
        self.path.write_text("{not json", encoding="utf-8")
        settings, problems = profile.load()
        self.assertEqual(settings, profile.DEFAULTS)
        self.assertIn("profile.json", problems[0])

    def test_unknown_key_ignored_but_reported(self):
        self.path.write_text('{"extra": 1}', encoding="utf-8")
        settings, problems = profile.load()
        self.assertNotIn("extra", settings)
        self.assertIn("extra", problems[0])

    def test_set_validates_enum(self):
        with self.assertRaisesRegex(ValueError, "tiktok"):
            profile.set_value(profile.DEFAULTS, "platform", "myspace")

    def test_set_accent_requires_hex(self):
        with self.assertRaisesRegex(ValueError, "#RRGGBB"):
            profile.set_value(profile.DEFAULTS, "accent", "red")

    def test_needs_setup_true_then_false_after_save(self):
        self.assertTrue(profile.needs_setup())
        profile.save(profile.DEFAULTS)
        self.assertFalse(profile.needs_setup())
