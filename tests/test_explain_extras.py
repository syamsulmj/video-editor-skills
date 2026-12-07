import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL  # noqa: F401
from ve import cli, explain, explain_layer as xl, pipeline, profile, shoot
from ve.plan import PlanError

CAMERA = '<!-- @license lucide-static - ISC -->\n<svg class="lucide lucide-camera" viewBox="0 0 24 24"><path d="M1 1"/></svg>\n'


def cue(kind, layout="split", **fields):
    return {"type": kind, "at": "x", "layout": layout, "t0": 2.0, "t1": 5.0, "y": 1200, "crop_y": 300, **fields}


class LucideTests(unittest.TestCase):
    def setUp(self):
        self.icons = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.icons / "camera.svg").write_text(CAMERA, encoding="utf-8")
        self.enterContext(patch.dict(os.environ, {"VE_LUCIDE_PATH": str(self.icons)}))

    def test_names_become_inline_svg(self):
        self.assertEqual(xl.icon_svg("camera"), '<svg class="lucide lucide-camera" viewBox="0 0 24 24"><path d="M1 1"/></svg>')
        self.assertIsNone(xl.icon_svg("📦"))
        self.assertIsNone(xl.icon_svg("../camera"))

    def test_unknown_name_is_refused(self):
        with self.assertRaisesRegex(PlanError, "explain 1: no Lucide icon named 'camra'"):
            xl.build_page([cue("icons", items=[{"icon": "camra", "label": "Snap", "t": 2.0}])], "#ff6a3d", Path("."))

    def test_icons_list_flow_and_keyword_show_glyphs(self):
        page = xl.build_page([
            cue("icons", items=[{"icon": "camera", "label": "Snap", "t": 2.0}, {"icon": "📦", "label": "Stock", "t": 2.2}]),
            cue("list", items=[{"text": "Plan", "icon": "camera", "t": 2.0}, {"text": "Go", "t": 2.5}]),
            cue("flow", steps=[{"text": "Plan", "icon": "camera", "t": 2.0}]),
            cue("keyword", "overlay", text="Snap it", icon="camera"),
        ], "#ff6a3d", Path("."))
        self.assertEqual(page.count('class="lucide lucide-camera"'), 4)
        self.assertIn("📦", page)
        self.assertIn("<i>2</i>", page)  # a row without an icon keeps its number

    def test_cards_fallback_drops_names(self):
        cards, _ = explain.to_cards([{"type": "icons", "at": "x", "items": [{"icon": "camera", "label": "Snap"}]}])
        self.assertEqual(cards[0]["items"][0]["icon"], "•")


class PhoneTests(unittest.TestCase):
    def test_phone_frame_scrolls_the_shot(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "home.png").write_bytes(b"png")
            page = xl.build_page([cue("image", src="home.png", frame="phone", scroll=True, caption="Plans")], "#ff6a3d", Path(d))
        self.assertIn('class="xphone"', page)
        self.assertIn('data-pan="0.55,2.2"', page)   # starts after the phone lands, ends before the cue does
        self.assertIn("Plans", page)

    def test_frame_must_be_phone(self):
        self.assertIn("image frame must be phone", " ".join(explain.validate_cue(
            {"type": "image", "at": "x", "src": "a.png", "frame": "laptop"}, "cue 1")))


class ShootTests(unittest.TestCase):
    def test_shoot_runs_the_renderer_with_a_phone_viewport(self):
        calls = []
        with tempfile.TemporaryDirectory() as d:
            out = shoot.shoot("https://example.com/stays", Path(d), full=True, run=calls.append)
        self.assertEqual(out.name, "example.com-stays.png")
        self.assertEqual(calls[0][:3], ["shoot", "https://example.com/stays", out])
        self.assertEqual(calls[0][3:], [390, 844, "full"])

    def test_only_web_links(self):
        with self.assertRaisesRegex(ValueError, "Give a web address"):
            shoot.shoot("file:///etc/passwd", Path("."), run=lambda args: None)

    def test_cli(self):
        with patch.object(shoot, "shoot", return_value=Path("/x/home.png")) as fake, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["shoot", "https://example.com", "--out", "/x"]), 0)
        self.assertEqual(fake.call_args.kwargs["full"], False)
        self.assertIn("/x/home.png", out.getvalue())


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.work = self.enterContext(tempfile.TemporaryDirectory())
        self.info = {"has_audio": True, "fps": "30", "duration": 3, "orientation": "portrait"}

    def commands(self, plan, **settings):
        return pipeline.plan_commands("clip.mp4", self.work, {**profile.DEFAULTS, **settings}, self.info, plan, "render")

    def test_explainer_cleans_the_voice(self):
        compose = [c for c in self.commands({"format": "explainer"}) if "compose.py" in c[1]][0]
        self.assertIn("--denoise", compose)
        compose = [c for c in self.commands({"format": "explainer", "denoise": False}) if "compose.py" in c[1]][0]
        self.assertNotIn("--denoise", compose)

    def test_plan_music_synth(self):
        commands = self.commands({"format": "explainer", "music": "synth"})
        bed = [c for c in commands if "music_bed.py" in c[1]][0]
        self.assertEqual(bed[2], "synth")
        self.assertNotIn("--no-music", [c for c in commands if "compose.py" in c[1]][0])


if __name__ == "__main__":
    unittest.main()
