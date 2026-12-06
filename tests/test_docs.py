from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DocsTests(unittest.TestCase):
    def test_readme_has_install_prompt_and_both_installers(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for term in ("install this skill for me", "Install.command", "Install.bat", "ve doctor"):
            self.assertIn(term, readme)

    def test_agents_md_points_to_skill(self):
        for name in ("AGENTS.md", "CLAUDE.md"):
            document = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("skills/video-editor/SKILL.md", document)
            self.assertIn("INSTALL.md", document)

    def test_no_personal_leaks_outside_allowed_places(self):
        for path in self.text_files():
            relative = path.relative_to(ROOT).as_posix()
            if relative in ("NOTICE.md", "README.md", "THIRD_PARTY.md") or relative.startswith(
                ("docs/", "tests/", "skills/video-editor/formats/room-tour", "skills/video-editor/examples/room-tour/")
            ):
                continue
            text = path.read_text(encoding="utf-8")
            for personal in ("AI Video Editor", "Avenir", "osascript", "/System/Library", "enquirykhai", "Desktop/AI"):
                self.assertNotIn(personal, text, relative)

    def test_no_ai_attribution_strings(self):
        for path in self.text_files():
            if path == Path(__file__):
                continue
            for attribution in ("Co-Authored-By", "Generated with"):
                self.assertNotIn(attribution, path.read_text(encoding="utf-8"), str(path))

    def test_every_relative_link_in_readme_exists(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)]+)\)", text) + re.findall(r'src="([^"]+)"', text)
        for link in links:
            if "://" not in link and not link.startswith("#"):
                self.assertTrue((ROOT / link.split("#")[0]).exists(), link)

    def text_files(self):
        yield from (path for path in ROOT.iterdir()
                    if path.is_file() and path.suffix in {".md", ".sh", ".ps1", ".bat", ".command"})
        for folder in ("skills", "docs", "tests"):
            yield from (path for path in (ROOT / folder).rglob("*")
                        if path.is_file() and path.suffix in {".md", ".py", ".json", ".txt"})
