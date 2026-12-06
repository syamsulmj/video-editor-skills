import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve.lang import load_language, load_user_glossary, suggest_keep


class LanguageTests(unittest.TestCase):
    def test_unknown_language_is_neutral(self):
        self.assertEqual(load_language("auto"), {"code": "auto", "fillers": [], "prompt": "",
                                                  "glossary": {}, "recommended_model": None})

    def test_ms_has_fillers_and_prompt(self):
        preset = load_language("ms")
        self.assertIn("lepas tu", preset["fillers"])
        self.assertIn("lepas tu", preset["prompt"])

    def test_user_glossary_parsing(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, VE_HOME=root):
            Path(root, "glossary.txt").write_text("# note\nbad\nkati => katil\n", encoding="utf-8")
            self.assertEqual(load_user_glossary(), {"kati": "katil"})

    def test_suggest_keep_drops_filler_and_splits_on_gap(self):
        words = [(0, .2, "um"), (.3, .5, "hello"), (1., 1.2, "again")]
        self.assertEqual(suggest_keep(words, load_language("en")), [(.3, .5), (1., 1.2)])

    def test_suggest_keep_empty_words(self):
        self.assertEqual(suggest_keep([], load_language("en")), [])

    def test_language_files_valid_json_with_required_keys(self):
        for code in ("en", "ms"):
            data = json.loads((SKILL / "languages" / f"{code}.json").read_text(encoding="utf-8"))
            self.assertEqual(data["code"], code)
            self.assertTrue({"code", "name", "fillers", "prompt", "glossary", "recommended_model"} <= data.keys())
