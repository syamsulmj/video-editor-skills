import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import motion, voiceover, voiceover_guide
from ve.cli import main

PLAN = motion.load_plan(SKILL / "examples" / "motion-promo" / "plan.json")


def words(text, start=0.0, step=0.3):
    return [{"w": w, "start": round(start + i * step, 3), "end": round(start + i * step + 0.25, 3)}
            for i, w in enumerate(text.split())]


class ScriptTests(unittest.TestCase):
    def test_script_has_lines_and_tone_notes(self):
        text = voiceover.write_script(PLAN, "en")
        self.assertIn("1. Still answering messages at midnight?", text)
        self.assertEqual(text.count("Tone:"), len(voiceover.lines_of(PLAN)))

    def test_malay_tone_notes(self):
        self.assertIn("laju", voiceover.write_script(PLAN, "ms"))

    def test_no_say_lines_is_an_error(self):
        with self.assertRaises(ValueError):
            voiceover.write_script({"scenes": [{"type": "hook"}]})

    def test_cli_writes_file(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["voiceover", "script", str(SKILL / "examples/motion-promo/plan.json"), "--work", d]), 0)
            self.assertTrue((Path(d) / "voiceover-script.md").is_file())


class TakeTests(unittest.TestCase):
    def test_two_takes_prefers_the_later_clean_one(self):
        heard = words("um so still answering messages at midnight okay still answering messages at midnight")
        takes = voiceover.find_takes("Still answering messages at midnight?", heard)
        self.assertEqual(len(takes), 2)
        self.assertEqual(voiceover.choose(takes)["first"], takes[1]["first"])

    def test_filler_inside_a_take_loses(self):
        heard = words("still answering um messages at midnight") + words("still answering messages at midnight", 5)
        takes = voiceover.find_takes("Still answering messages at midnight", heard)
        self.assertEqual(voiceover.choose(takes)["first"], 6)

    def test_manual_take_choice(self):
        heard = words("hello there friend") + words("hello there friend", 5)
        takes = voiceover.find_takes("hello there friend", heard)
        self.assertEqual(voiceover.choose(takes, 1)["first"], 0)
        with self.assertRaises(ValueError):
            voiceover.choose(takes, 3)

    def test_missing_line(self):
        self.assertEqual(voiceover.find_takes("completely different words", words("hello there friend")), [])

    def test_cuts_stay_inside_silences(self):
        heard = words("a b c d e")
        heard += [{"w": "f", "start": 5.0, "end": 5.2}]            # a long pause before f
        (start, end), = voiceover.plan_segments(heard, 1, 4, heard[0]["end"], heard[5]["start"] - 3.0)
        self.assertGreaterEqual(start, heard[0]["end"])
        self.assertLessEqual(end, heard[5]["start"])
        for w in heard[1:5]:
            self.assertTrue(start <= w["start"] and w["end"] <= end)

    def test_long_pause_inside_a_line_shrinks_to_a_breath(self):
        heard = words("one two") + words("three four", 4.0)
        pieces = voiceover.plan_segments(heard, 0, 3, 0.0, 9.0)
        self.assertEqual(len(pieces), 2)
        gap = pieces[1][0] - pieces[0][1]
        self.assertAlmostEqual(gap, 4.0 - heard[1]["end"] - voiceover.BREATH, places=2)

    def test_timing_covers_every_scene_in_order(self):
        scenes, total = voiceover.build_timing(PLAN, {0: {"length": 2.0, "words": []}})
        self.assertEqual(len(scenes), len(PLAN["scenes"]))
        for a, b in zip(scenes, scenes[1:]):
            self.assertAlmostEqual(a["end"], b["start"], places=3)
        self.assertAlmostEqual(scenes[0]["end"], 2.75, places=2)


class GuideTests(unittest.TestCase):
    def test_blocked_on_lite_with_clear_message(self):
        why = voiceover_guide.blocked({"ai_voice": "on"}, {"profile": "lite", "ai_voice_note": "Record your voice on your phone"})
        self.assertIn("phone", why)

    def test_off_by_default_even_on_full(self):
        self.assertIn("ve profile set ai_voice on", voiceover_guide.blocked({"ai_voice": "off"}, {"profile": "full"}))
        self.assertEqual(voiceover_guide.blocked({"ai_voice": "on"}, {"profile": "full"}), "")

    def test_phonetic_spelling_for_malay_only(self):
        self.assertEqual(voiceover_guide.prepare("customer WhatsApp", "ms"), "kastomer Wasap")
        self.assertEqual(voiceover_guide.prepare("customer", "en"), "customer")

    def test_reference_needs_consent(self):
        args = type("A", (), {"reference": "x.wav", "i_have_consent": False, "lang": None})()
        with patch.object(voiceover_guide.machine, "settings", return_value={"profile": "full"}), \
                patch.object(voiceover_guide.profile, "load", return_value=({"ai_voice": "on"}, [])), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(voiceover_guide.run(args, PLAN, {}, Path(".")), 1)
        self.assertIn("consent", out.getvalue())


try:
    import numpy
except ImportError:
    numpy = None


@unittest.skipIf(numpy is None, "needs NumPy")
class ImportTests(unittest.TestCase):
    def test_assemble_places_lines_and_shifts_words(self):
        sr = 8000
        audio = numpy.ones(sr * 20) * 0.1
        spoken = words("still answering messages at midnight", 1.0) + words("same questions every single day", 6.0)
        plan = {"scenes": [{"type": "hook", "say": "Still answering messages at midnight"},
                           {"type": "problem", "say": "Same questions, every single day."}]}
        track, timing, report = voiceover.import_recording(numpy, audio, sr, plan, spoken, {})
        self.assertEqual([r["chosen_take"] for r in report], [1, 1])
        first = timing["scenes"][0]
        self.assertAlmostEqual(first["words"][0]["start"], first["line_at"] + 0.12, places=2)
        self.assertGreaterEqual(len(track), int(sr * timing["scenes"][-1]["end"]))
        self.assertAlmostEqual(timing["scenes"][1]["start"], first["end"], places=3)
