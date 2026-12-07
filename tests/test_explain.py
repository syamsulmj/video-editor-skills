import unittest

from tests.test_paths import SKILL
from ve import explain, plan

BASE = {"version": 1, "format": "explainer", "keep": [{"say": "hello"}]}


class ExplainCueTests(unittest.TestCase):
    def test_valid_cue_has_no_errors(self):
        self.assertEqual(explain.validate_cue({"type": "counter", "at": "forty-seven", "from": 47, "to": 0}, "cue 1"), [])

    def test_unknown_type_and_missing_fields(self):
        errors = explain.validate_cue({"type": "spin", "at": "x"}, "cue 1")
        self.assertEqual(len(errors), 1)
        self.assertIn("Unknown explain type", errors[0])
        self.assertIn("missing after", " ".join(explain.validate_cue({"type": "compare", "at": "x", "before": "a"}, "cue 1")))
        self.assertIn("needs an at quote", " ".join(explain.validate_cue({"type": "keyword", "text": "Zero"}, "cue 1")))

    def test_bad_layout(self):
        errors = explain.validate_cue({"type": "keyword", "at": "x", "text": "Zero", "layout": "pip"}, "cue 1")
        self.assertIn("layout must be one of overlay, split, cutaway", " ".join(errors))

    def test_plan_validates_explain(self):
        self.assertIn("explain 1", " ".join(plan.validate({**BASE, "explain": [{"type": "keyword"}]})))
        self.assertIn("explain must be a list.", plan.validate({**BASE, "explain": "x"}))
        self.assertEqual(plan.validate({**BASE, "explain": [{"type": "keyword", "at": "hello", "text": "Hi"}]}), [])

    def test_shown_text(self):
        self.assertEqual(explain.shown_text({"type": "list", "title": "Fixes",
                                             "items": [{"text": "Clean fan"}, {"text": "New paste"}]}),
                         "Fixes Clean fan New paste")
        self.assertEqual(explain.shown_text({"type": "icons", "items": [{"icon": "📦", "label": "Stock"},
                                                                        {"icon": "🔧", "label": "Repairs"}]}),
                         "Stock Repairs")
        self.assertEqual(explain.shown_text({"type": "compare", "before": "RM 90", "after": "RM 60"}), "RM 90 RM 60")
        self.assertEqual(explain.shown_text({"type": "image", "src": "a.png"}), "")
        self.assertEqual(explain.shown_text({"type": "image", "src": "a.png", "caption": "Before"}), "Before")

    def test_to_cards_mapping(self):
        q = "the quote"
        cues = [
            {"type": "keyword", "at": q, "text": "Zero", "layout": "overlay"},
            {"type": "stat", "at": q, "value": "3x", "label": "faster", "until": "end"},
            {"type": "counter", "at": q, "from": 47, "to": 0, "unit": " unread"},
            {"type": "list", "at": q, "title": "Fixes", "items": [{"text": "Clean fan", "at": "fan"}]},
            {"type": "flow", "at": q, "steps": [{"text": "Open"}, {"text": "Fix"}]},
            {"type": "compare", "at": q, "before": "RM 90", "after": "RM 60"},
            {"type": "icons", "at": q, "items": [{"icon": "📦", "label": "Stock"}]},
            {"type": "image", "at": q, "src": "shot.png"},
        ]
        cards, warnings = explain.to_cards(cues)
        self.assertEqual(cards, [
            {"type": "headline", "at": q, "lines": ["Zero"]},
            {"type": "headline", "at": q, "lines": ["**3x**", "faster"], "until": "end"},
            {"type": "pill", "at": q, "text": "0 unread"},
            {"type": "checklist", "at": q, "title": "Fixes", "rows": [{"icon": "1", "name": "Clean fan", "at": "fan"}]},
            {"type": "checklist", "at": q, "title": "", "rows": [{"icon": "1", "name": "Open"}, {"icon": "2", "name": "Fix"}]},
            {"type": "strike", "at": q, "from": "RM 90", "to": "RM 60"},
            {"type": "tiles", "at": q, "title": "", "items": [{"icon": "📦", "name": "Stock"}]},
        ])
        self.assertEqual(warnings, ['image cue at "the quote" needs the animation renderer; skipped.'])


if __name__ == "__main__":
    unittest.main()
