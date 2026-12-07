import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tests.test_paths import SKILL
from ve import cli, script
from ve.plan import PlanError


def words(n, word="word"):
    return " ".join([word] * n)


EXAMPLE = {
    "version": 1, "format": "explainer", "language": "en", "platform": "tiktok",
    "hooks": {"a": "You're answering the same 47 questions every night.",
              "b": "What if your shop replied while you slept?"},
    "hook": "a",
    "lines": [
        {"say": "Here is how we cut replies from forty-seven to zero.",
         "explain": {"type": "counter", "from": 47, "to": 0, "at": "forty-seven"}},
        {"say": "Three things made the difference."},
    ],
}


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def write(self, data):
        path = self.dir / "script.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_valid_script_loads(self):
        loaded = script.load_script(self.write(EXAMPLE))
        self.assertEqual(script.spoken_lines(loaded), [
            "You're answering the same 47 questions every night.",
            "Here is how we cut replies from forty-seven to zero.",
            "Three things made the difference.",
        ])

    def test_hook_must_name_a_hook(self):
        with self.assertRaisesRegex(PlanError, "hook must be one of a, b"):
            script.load_script(self.write({**EXAMPLE, "hook": "c"}))

    def test_cue_quote_must_be_in_its_line(self):
        bad = {**EXAMPLE, "lines": [{"say": "We cut replies to zero.",
                                     "explain": {"type": "counter", "from": 47, "to": 0, "at": "ninety"}}]}
        self.assertIn('line 1: explain at quote "ninety" is not in this line.', script.validate(bad))

    def test_item_quotes_are_checked_too(self):
        bad = {**EXAMPLE, "lines": [{"say": "Two fixes: clean the fan and new paste.",
                                     "explain": {"type": "list", "at": "two fixes",
                                                 "items": [{"text": "Airflow", "at": "the vents"}]}}]}
        self.assertIn('line 1: explain at quote "the vents" is not in this line.', script.validate(bad))

    def test_one_text_layer(self):
        listed = {**EXAMPLE, "lines": [{"say": "First we clean the fan.",
                                        "explain": {"type": "list", "at": "first",
                                                    "items": [{"text": "Clean the fan"}]}}]}
        errors = " ".join(script.validate(listed))
        self.assertIn("line 1: the list cue repeats", errors)
        self.assertIn("clean", errors)
        self.assertIn("fan", errors)
        keyword = {**EXAMPLE, "lines": [{"say": "First we clean the fan.",
                                         "explain": {"type": "keyword", "at": "clean the fan", "text": "Clean the fan"}}]}
        self.assertEqual(script.validate(keyword), [])

    def test_estimate(self):
        data = {**EXAMPLE, "hooks": {"a": words(10)}, "lines": [{"say": words(15)}, {"say": words(30)}]}
        self.assertEqual(script.estimate(data, 150), {"lines": [4.0, 6.0, 12.0], "total": 22.0})

    def test_language_without_wpm_falls_back(self):
        self.assertEqual(script.wpm_for({"code": "ms"}), 150)
        self.assertEqual(script.wpm_for({"code": "xx", "wpm": 120}), 120)

    def test_language_files_set_a_pace(self):
        for code in ("en", "ms"):
            data = json.loads((SKILL / "languages" / f"{code}.json").read_text(encoding="utf-8"))
            self.assertEqual(data["wpm"], 150)

    def test_cli_check(self):
        data = {**EXAMPLE, "hooks": {"a": words(10)}, "lines": [{"say": words(15)}, {"say": words(30)}]}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["script", "check", str(self.write(data))]), 0)
        self.assertIn("Total: 22.0 s", out.getvalue())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["script", "check", str(self.write({**EXAMPLE, "hook": "z"}))]), 1)


if __name__ == "__main__":
    unittest.main()
