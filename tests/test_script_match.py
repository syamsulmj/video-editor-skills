import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tests.test_paths import SKILL
from ve import cli, plan, script
from ve.plan import PlanError

SCRIPT = {
    "version": 1, "format": "explainer", "language": "en", "platform": "tiktok",
    "hooks": {"a": "Why does your laptop sound like a jet engine?"},
    "hook": "a",
    "lines": [
        {"say": "We cut returns from forty-seven to zero.",
         "explain": {"type": "counter", "at": "forty-seven", "from": 47, "to": 0}},
        {"say": "Clean the fan and replace the paste.",
         "explain": {"type": "keyword", "at": "the fan", "text": "Airflow"}},
    ],
}
HOOK = "Why does your laptop sound like a jet engine?"
LINE1 = "We cut returns from forty-seven to zero."
LINE2 = "Clean the fan and replace the paste."


def heard(*sentences, gap=0.6):
    """Word tuples as Whisper gives them, one sentence after another."""
    t, words = 0.0, []
    for sentence in sentences:
        for w in sentence.split():
            words.append((round(t, 2), round(t + 0.25, 2), w))
            t += 0.3
        t += gap
    return words


class ScriptMatchTests(unittest.TestCase):
    def test_clean_read_keeps_every_line_in_order(self):
        words = heard(HOOK, LINE1, LINE2)
        result, warnings = script.match(SCRIPT, words)
        self.assertEqual(warnings, [])
        self.assertEqual(len(result["keep"]), 3)
        self.assertEqual(result["keep"][0], {"from": "Why does your", "to": "a jet engine?"})
        ranges, _ = plan.resolve_cuts(result, words)
        self.assertEqual(len(ranges), 3)
        self.assertEqual([cue["type"] for cue in result["explain"]], ["counter", "keyword"])
        self.assertEqual(plan.validate(result), [])

    def test_retake_keeps_the_cleaner_one(self):
        flubbed = "We cut returns from forty-seven um uh to zero."
        words = heard(HOOK, flubbed, LINE1, LINE2)
        result, warnings = script.match(SCRIPT, words)
        self.assertEqual(warnings, [])
        self.assertEqual(result["keep"][1]["nth"], 2)
        ranges, _ = plan.resolve_cuts(result, words)
        second_take_start = words[len(HOOK.split()) + len(flubbed.split())][0]
        self.assertEqual(ranges[1][0], second_take_start)

    def test_missing_line_warns_and_continues(self):
        words = heard(HOOK, LINE2)
        result, warnings = script.match(SCRIPT, words)
        self.assertEqual(len(result["keep"]), 2)
        self.assertEqual(len(warnings), 1)
        self.assertTrue(warnings[0].startswith('Not found in the recording: line 2 "We cut returns'))
        self.assertEqual([cue["type"] for cue in result["explain"]], ["keyword"])

    def test_nothing_found_raises(self):
        with self.assertRaisesRegex(PlanError, "None of the script was found in the recording."):
            script.match(SCRIPT, heard("Completely unrelated chatter about the weekend market prices."))

    def test_whisper_wording_is_quoted(self):
        data = {**SCRIPT, "lines": [{"say": "we cut replies from forty seven to zero"}]}
        words = heard(HOOK, "we cut replies from 47 to zero")
        result, warnings = script.match(data, words)
        self.assertEqual(warnings, [])
        self.assertEqual(result["keep"][1], {"from": "we cut replies", "to": "47 to zero"})

    def test_cue_quotes_use_the_heard_words(self):
        data = {**SCRIPT, "lines": [
            {"say": "We cut returns from forty seven to zero.",
             "explain": {"type": "counter", "at": "forty seven", "until": "zero", "from": 47, "to": 0}},
            {"say": "Two fixes: clean the fan and replace the paste.",
             "explain": {"type": "list", "at": "two fixes", "title": "The fix",
                         "items": [{"text": "Airflow", "at": "clean the fan"}, {"text": "Cooling", "at": "the paste"}]}}]}
        words = heard(HOOK, "We cut returns from 47 to zero.", "2 fixes: clean the fan and replace the paste.")
        result, warnings = script.match(data, words)
        self.assertEqual(warnings, [])
        counter, listed = result["explain"]
        self.assertEqual((counter["at"], counter["until"]), ("47", "zero."))
        self.assertEqual(listed["at"], "2 fixes:")
        self.assertEqual([item["at"] for item in listed["items"]], ["clean the fan", "the paste."])
        self.assertEqual(data["lines"][0]["explain"]["at"], "forty seven")  # the script itself is untouched
        from ve import explain
        cards, _ = explain.to_cards(result["explain"])
        plan.build_scenes(cards, None, words)  # every quote resolves against what was heard

    def test_short_line_uses_say(self):
        data = {**SCRIPT, "lines": [{"say": "Let's go."}]}
        result, _ = script.match(data, heard(HOOK, "Let's go."))
        self.assertEqual(result["keep"][1], {"say": "Let's go."})

    def test_cli_match_writes_plan(self):
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            words = heard(HOOK, LINE1, LINE2)
            (work / "transcript.json").write_text(json.dumps({"duration": words[-1][1], "chunks": [
                {"words": [{"w": w, "start": s, "end": e} for s, e, w in words]}]}), encoding="utf-8")
            path = work / "script.json"
            path.write_text(json.dumps(SCRIPT), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["script", "match", str(path), "--work", str(work)]), 0)
            self.assertEqual(len(plan.load_plan(work / "plan.json")["keep"]), 3)


if __name__ == "__main__":
    unittest.main()
