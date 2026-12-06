import json
import tempfile
import unittest
from pathlib import Path

from tests.test_phrases import FIXTURES, words
from ve.plan import PlanError, load_plan, resolve_cuts, validate


def fixture():
    return json.loads((FIXTURES / "plan_basic.json").read_text(encoding="utf-8"))


class PlanTests(unittest.TestCase):
    def test_resolve_simple_sequential(self):
        ranges, _ = resolve_cuts(fixture(), words())
        self.assertEqual(ranges, [(0.3, 1.45), (4.2, 5.05)])

    def test_moved_hook_first_does_not_advance_cursor(self):
        plan = {**fixture(), "keep": [{"say": "a nice desk", "moved": True}, {"say": "is bright"}]}
        self.assertEqual(resolve_cuts(plan, words())[0], [(4.2, 5.05), (0.9, 1.45)])

    def test_overlap_rejected(self):
        plan = {**fixture(), "keep": [{"say": "the room is bright"}, {"say": "room is", "moved": True}]}
        with self.assertRaisesRegex(PlanError, "overlap"):
            resolve_cuts(plan, words())

    def test_repeat_warning_and_first_after_cursor(self):
        plan = {**fixture(), "keep": [{"say": "okay"}, {"say": "okay"}]}
        ranges, messages = resolve_cuts(plan, words())
        self.assertEqual(ranges, [(0, .25), (3, 3.25)])
        self.assertTrue(all("occurs 2 times" in message for message in messages))
        self.assertEqual(len(messages), 2)

    def test_missing_quote_error_names_it(self):
        with self.assertRaisesRegex(PlanError, "bad quote.*closest"):
            resolve_cuts({**fixture(), "keep": [{"say": "bad quote"}]}, words())

    def test_validate_reports_unknown_card_type_and_missing_keys(self):
        messages = validate({**fixture(), "cards": [{"type": "bogus"}, {"type": "tiles"}]})
        self.assertIn("bogus", " ".join(messages))
        self.assertIn("items", " ".join(messages))

    def test_validate_unknown_format(self):
        self.assertIn("bogus", " ".join(validate({**fixture(), "format": "bogus"})))

    def test_load_plan_syntax_error_has_line_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text('{"version": 1,', encoding="utf-8")
            with self.assertRaisesRegex(PlanError, "line 1"):
                load_plan(path)

    def test_validate_accepts_basic_fixture(self):
        self.assertEqual(validate(fixture()), [])
