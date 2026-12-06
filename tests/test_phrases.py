import json
from pathlib import Path
import unittest

from tests.test_paths import SKILL
from ve.phrases import PhraseNotFound, count, find

FIXTURES = Path(__file__).with_name("fixtures")


def words(language="en"):
    return json.loads((FIXTURES / f"words_{language}.json").read_text(encoding="utf-8"))


class PhraseTests(unittest.TestCase):
    def test_find_basic_case_and_punctuation_insensitive(self):
        self.assertEqual(find(words(), "THE ROOM!").i0, 1)

    def test_find_nth_and_after(self):
        self.assertEqual(find(words(), "okay", nth=2).i0, 10)
        self.assertEqual(find(words(), "okay", after=1).i0, 10)

    def test_repeated_phrase_default_is_first_after_cursor(self):
        first = find(words(), "the room")
        self.assertEqual(count(words(), "the room"), 2)
        self.assertEqual(find(words(), "the room", after=first.end).i0, 11)

    def test_not_found_lists_three_closest(self):
        with self.assertRaises(PhraseNotFound) as result:
            find(words(), "the ro")
        self.assertIn('"the ro"', str(result.exception))
        self.assertEqual(len(result.exception.suggestions), 3)

    def test_unicode_phrase(self):
        self.assertEqual(find(words("ms"), "lepas tu").i0, 2)
        self.assertEqual(find(words("ms"), "kafé").i0, 6)

    def test_apostrophes_kept(self):
        self.assertEqual(find([(0, 1, "Don’t,")], "don't").i0, 0)

    def test_empty_phrase_raises_valueerror(self):
        with self.assertRaises(ValueError):
            find(words(), "?!")
