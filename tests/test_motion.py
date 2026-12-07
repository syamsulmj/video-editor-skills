import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.test_paths import SKILL
from ve import glossary, motion

EXAMPLE = SKILL / "examples" / "motion-promo"


class TemplateTests(unittest.TestCase):
    def test_each_and_if_and_escape(self):
        text = "{{#each xs}}<i>{{.}}{{n}}</i>{{/each}}{{#if a}}A{{#if b}}B{{/if}}{{/if}}{{{raw}}}{{plain}}"
        out = motion.render_template(text, {"xs": ["1", {"n": "x"}], "a": 1, "b": 0, "raw": "<b>", "plain": "<b>"})
        self.assertEqual(out, "<i>1</i><i>x</i>A<b>&lt;b&gt;")

    def test_listed_items_get_stagger_and_position(self):
        items = motion._listed(["a", "b"], 100, 50, 0.1, 0.3)
        self.assertEqual([(i["@t"], i["@y"]) for i in items], [(0.1, 100), (0.4, 150)])


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.plan = motion.load_plan(EXAMPLE / "plan.json")
        self.brand = motion.load_brand(EXAMPLE / "brand.json")

    def test_example_validates_and_is_neutral(self):
        self.assertEqual(self.brand["name"], "Kedai Demo")
        for path in EXAMPLE.iterdir():
            self.assertNotIn("urus", path.read_text(encoding="utf-8").casefold())

    def test_bad_scene_type_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "plan.json"
            bad.write_text(json.dumps({"format": "motion-promo", "scenes": [{"type": "nope"}]}))
            with self.assertRaisesRegex(ValueError, "type must be one of"):
                motion.load_plan(bad)

    def test_hook_variants_swap_the_opening(self):
        swapped = motion.apply_hook(self.plan, "a")
        self.assertEqual(swapped["scenes"][0]["variant"], "question")
        self.assertEqual(len(swapped["scenes"]), len(self.plan["scenes"]))
        with self.assertRaises(ValueError):
            motion.apply_hook(self.plan, "zzz")

    def test_timeline_order_dark_then_bright_with_riser_and_boom(self):
        tl = motion.build_timeline(self.plan, self.brand)
        themes = [s["theme"] for s in tl["scenes"]]
        self.assertEqual(themes, sorted(themes, key=lambda t: t == "light"))
        kinds = {k for _, k, _ in tl["sfx"]}
        self.assertTrue({"riser", "boom", "pop", "buzz"} <= kinds)
        self.assertEqual(tl["scenes"][0]["t0"], 0)
        self.assertAlmostEqual(tl["scenes"][1]["t0"], tl["scenes"][0]["t1"])
        self.assertTrue(tl["shakes"])

    def test_captions_stress_and_glossary(self):
        tl = motion.build_timeline(self.plan, self.brand)
        words = [w for g in tl["caps"] for w in g["words"]]
        self.assertIn("Kedai", [w["w"] for w in words])
        self.assertTrue(any(w["hl"] for w in words))
        for a, b in zip(tl["caps"], tl["caps"][1:]):
            self.assertLessEqual(a["t1"], b["t0"] + 1e-6)

    def test_voice_timing_overrides_scene_times(self):
        with tempfile.TemporaryDirectory() as d:
            n = len(self.plan["scenes"])
            scenes = [{"start": i * 2.0, "end": i * 2.0 + 2.0} for i in range(n)]
            (Path(d) / "timing.json").write_text(json.dumps({"scenes": scenes}))
            tl = motion.build_timeline(self.plan, self.brand, Path(d))
        self.assertEqual(tl["scenes"][2]["t0"], 4.0)

    def test_page_has_real_spaces_hook_for_captions(self):
        page, _ = motion.build_page(self.plan, self.brand)
        self.assertIn("document.createTextNode(' ')", page)
        self.assertIn("setT", page)

    def test_chunk_ranges(self):
        self.assertEqual(motion.chunk_ranges(10, 4), [(0, 4), (4, 8), (8, 10)])
        self.assertEqual(motion.chunk_ranges(0, 4), [])


class GlossaryTests(unittest.TestCase):
    def test_merges_misheard_words_and_keeps_times(self):
        words = [{"w": "Try", "start": 0, "end": .2}, {"w": "kedai", "start": .3, "end": .5},
                 {"w": "deemo.", "start": .5, "end": .9}]
        out = glossary.apply_words(words, {"kedai deemo": "Kedai Demo"})
        self.assertEqual([w["w"] for w in out], ["Try", "Kedai Demo."])
        self.assertEqual((out[1]["start"], out[1]["end"]), (.3, .9))


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class MotionRenderTests(unittest.TestCase):
    def setUp(self):
        if not (shutil.which("node") and shutil.which("ffmpeg") and motion.playwright_ready()):
            self.skipTest("needs Node.js, FFmpeg and the browser renderer (ve motion setup)")

    def test_two_second_render_in_two_chunks(self):
        plan = motion.load_plan(EXAMPLE / "plan.json")
        plan["scenes"] = plan["scenes"][:1]
        plan["scenes"][0]["dur"] = 2.0
        brand = motion.load_brand(EXAMPLE / "brand.json")
        with tempfile.TemporaryDirectory() as d:
            video = motion.render_video(plan, brand, Path(d), Path(d) / "v.mp4", chunk=30, log=lambda *_: None)
            self.assertEqual(len(list(Path(d, "motion").glob("seg_*.mp4"))), 3)
            out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                           "stream=width,height,nb_frames", "-of", "csv=p=0", str(video)], text=True)
        self.assertTrue(out.startswith("1080,1920,"), out)
