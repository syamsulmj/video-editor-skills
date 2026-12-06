import json
import re
import unittest

from tests.test_paths import SKILL
from ve import cli, plan


class FormatTests(unittest.TestCase):
    def test_each_format_has_json_and_md_and_valid_keys(self):
        for name in plan.FORMATS:
            path = SKILL / "formats" / name
            data = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
            self.assertEqual(data["name"], name)
            self.assertTrue({"summary", "cut_mode", "hook", "caption_style", "cards", "zoom", "sfx_density", "grade"} <= data.keys())
            self.assertTrue(path.with_suffix(".md").is_file())

    def test_format_cards_are_known_types(self):
        for name in plan.FORMATS:
            data = json.loads((SKILL / "formats" / f"{name}.json").read_text(encoding="utf-8"))
            self.assertTrue(set(data["cards"]) <= plan.CARD_REQUIRED.keys())

    def test_each_example_plan_validates(self):
        for name in plan.FORMATS:
            plan.load_plan(SKILL / "examples" / name / "plan.json")

    def test_each_example_plan_resolves(self):
        for name in plan.FORMATS:
            directory = SKILL / "examples" / name
            data = plan.load_plan(directory / "plan.json")
            words = json.loads((directory / "transcript_words.json").read_text(encoding="utf-8"))
            self.assertTrue(plan.resolve_cuts(data, words)[0])
            self.assertEqual(sum(plan.build_chunks(words, data["captions"], {})["chunks"], []), list(range(len(words))))
            plan.build_scenes(data["cards"], data.get("hook"), words)

    def test_skill_md_frontmatter(self):
        _, front, body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---", 2)
        self.assertIn("name: video-editor", front)
        description = re.search(r"^description: (.+)$", front, re.M)[1]
        self.assertLessEqual(len(description), 1000)
        self.assertLessEqual(len(body.splitlines()), 200)

    def test_skill_md_mentions_every_ve_command_used(self):
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(set(re.findall(r"`ve ([a-z-]+)", body)) <= cli._commands.keys())
