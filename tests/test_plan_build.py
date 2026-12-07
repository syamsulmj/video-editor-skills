import json
import unittest

from tests.test_phrases import FIXTURES, words
from ve.plan import PlanError, build_chunks, build_scenes


class BuildTests(unittest.TestCase):
    def test_chunks_cover_every_word_once(self):
        transcript = words()
        result = build_chunks(transcript, {}, {})
        self.assertEqual(sum(result["chunks"], []), list(range(len(transcript))))

    def test_chunks_split_on_punctuation_and_gap(self):
        transcript = [(0, .2, "Yes,"), (.25, .4, "the"), (1, 1.2, "room")]
        self.assertEqual(build_chunks(transcript, {}, {})["chunks"], [[0], [1], [2]])

    def test_key_and_ital_indices(self):
        result = build_chunks(words(), {"key": ["the room"], "emphasis": ["bright"]}, {})
        self.assertEqual(result["key"], [1, 2, 11, 12])
        self.assertEqual(result["ital"], [4])

    def test_fix_applies_to_matching_word_only(self):
        self.assertEqual(build_chunks(words("ms"), {"fix": {"katil": "KATIL"}}, {})["fix"], {"1": "KATIL"})

    def test_skip_fillers_from_language(self):
        self.assertEqual(build_chunks(words(), {}, {"fillers": ["okay", "the room"]})["skip"], [0, 10])

    def test_scenes_tiles_times(self):
        cards = json.loads((FIXTURES / "plan_cards.json").read_text(encoding="utf-8"))
        expected = json.loads((FIXTURES / "expected_scenes.json").read_text(encoding="utf-8"))
        transcript = json.loads((FIXTURES / "words_cut_en.json").read_text(encoding="utf-8"))
        self.assertEqual(build_scenes(cards, None, transcript), expected)

    def test_strike_translation(self):
        card = {"type": "strike", "at": "the bed", "from": {"text": "Small", "at": "the bed", "strike_at": "is big"},
                "to": {"text": "Big", "at": "is big"}}
        result = build_scenes([card], None, words())["scenes"][0]
        self.assertEqual(result["from"]["strike_t"], 2.4)

    def test_hook_markup_to_segments(self):
        hook = {"text": ["Hotel **deal**", "*today*"], "until": "is bright"}
        result = build_scenes([], hook, words())["scenes"][0]
        self.assertEqual(result["lines"][0][-1], {"text": "deal", "style": "sans", "color": "orange"})
        self.assertEqual(result["lines"][1][0]["style"], "serif")
        self.assertEqual(result["t1"], 1.45)

    def test_headline_card_takes_plain_text_lines(self):
        card = {"type": "headline", "at": "the room", "lines": ["The **room**", "is *bright*"]}
        lines = build_scenes([card], None, words())["scenes"][0]["lines"]
        self.assertEqual(lines[0][-1], {"text": "room", "style": "sans", "color": "orange"})
        self.assertEqual(lines[1][-1]["style"], "serif")

    def test_scene_without_until_gets_hold(self):
        result = build_scenes([{"type": "pill", "text": "Room", "at": "the room"}], None, words())
        self.assertEqual(result["scenes"][0]["t1"], 2.8)

    def test_missing_phrase_in_card_raises_planerror_with_suggestions(self):
        with self.assertRaisesRegex(PlanError, "the ro.*closest"):
            build_scenes([{"type": "pill", "text": "Room", "at": "the ro"}], None, words())
