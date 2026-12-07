import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from tests.test_paths import SKILL
from ve import glossary, motion
from ve import motion_scenes as scenes_mod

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
        for path in EXAMPLE.rglob("*"):
            if path.is_file():
                self.assertNotIn("urus", path.read_text(encoding="utf-8").casefold(), path)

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

    def test_chunk_ranges(self):
        self.assertEqual(motion.chunk_ranges(10, 4), [(0, 4), (4, 8), (8, 10)])
        self.assertEqual(motion.chunk_ranges(0, 4), [])


class CaptionSpacingTests(unittest.TestCase):
    """Regression: a highlighted word was glued to the word before it ("Stillanswering")."""

    def test_gap_comes_from_margins_not_from_text_spaces(self):
        css = (SKILL / "motion" / "base.css").read_text(encoding="utf-8")
        rule = re.search(r"#caps \.w\{([^}]*)\}", css)[1]
        margin = re.search(r"margin:0 ([\d.]+)em", rule)
        self.assertIsNotNone(margin, rule)
        self.assertGreaterEqual(float(margin[1]), 0.2)           # each side, so the gap is at least 0.4 em
        self.assertIn("inline-block", rule)
        self.assertNotIn(".w.h{margin", css.replace(" ", ""))    # the highlighted word never loses its margin
        js = (SKILL / "motion" / "runtime.js").read_text(encoding="utf-8")
        self.assertNotIn("createTextNode", js)                    # words are spans, spacing is one rule

    def test_unspoken_words_take_no_room(self):
        js = (SKILL / "motion" / "runtime.js").read_text(encoding="utf-8")
        self.assertIn("display = 'none'", js)

    def test_highlight_bounce_is_small_enough_not_to_touch_neighbours(self):
        js = (SKILL / "motion" / "runtime.js").read_text(encoding="utf-8")
        bounce = float(re.search(r"w\.hl\) sc \*= 1 \+ ([\d.]+) \*", js)[1])
        self.assertLessEqual(bounce, 0.15)

    def test_caption_groups_fit_on_one_line(self):
        tl = motion.build_timeline(motion.load_plan(EXAMPLE / "plan.json"), motion.load_brand(EXAMPLE / "brand.json"))
        for g in tl["caps"]:
            self.assertLessEqual(len(" ".join(w["w"] for w in g["words"])), motion.MAX_LINE_CHARS + 1, g)


class OneTextLayerTests(unittest.TestCase):
    """One text layer per beat: captions or a headline, never both saying the same thing."""

    def scene(self, **kw):
        return {"type": "hook", "variant": "question", **kw}

    def test_conflict_is_found_ignoring_small_words_and_markup(self):
        c = scenes_mod.text_layer_conflict(self.scene(title="Still **answering** at midnight?", say="Still *answering* messages at midnight?"))
        self.assertEqual(c, {"still", "answering", "midnight"})

    def test_different_words_are_fine_and_one_layer_alone_is_fine(self):
        self.assertEqual(scenes_mod.text_layer_conflict(self.scene(title="Open late", say="We reply at night")), set())
        self.assertEqual(scenes_mod.text_layer_conflict(self.scene(title="Only a headline")), set())
        self.assertEqual(scenes_mod.text_layer_conflict(self.scene(say="Only captions")), set())

    def test_the_plan_loader_refuses_both(self):
        with tempfile.TemporaryDirectory() as d:
            plan = Path(d) / "plan.json"
            plan.write_text(json.dumps({"format": "motion-promo", "scenes": [
                self.scene(title="Still **answering** at midnight?", say="Still *answering* at midnight?")]}))
            with self.assertRaisesRegex(ValueError, "One text layer per beat"):
                motion.load_plan(plan)

    def test_example_scenes_never_repeat_themselves(self):
        plan = motion.load_plan(EXAMPLE / "plan.json")
        for scene in plan["scenes"] + list(plan["hooks"].values()):
            self.assertEqual(scenes_mod.text_layer_conflict(scene), set(), scene)

    def test_a_scene_with_captions_does_not_also_draw_the_same_headline(self):
        brand = motion.load_brand(EXAMPLE / "brand.json")
        plan = motion.load_plan(EXAMPLE / "plan.json")
        tl = motion.build_timeline(plan, brand)
        for scene, built in zip(plan["scenes"], tl["scenes"]):
            if scene.get("say"):
                self.assertNotIn('class="display"', built["html"].replace("display:none", ""), scene["type"])


class FloodAndPhoneTests(unittest.TestCase):
    def setUp(self):
        self.plan = motion.load_plan(EXAMPLE / "plan.json")
        self.brand = motion.load_brand(EXAMPLE / "brand.json")
        self.tl = motion.build_timeline(self.plan, self.brand)

    def test_banner_step_is_taller_than_a_banner(self):
        css = (SKILL / "motion" / "base.css").read_text(encoding="utf-8")
        height = int(re.search(r"\.banner\{[^}]*height:(\d+)px", css)[1])
        html_ = self.tl["scenes"][0]["html"]
        step = int(re.search(r'data-step="(\d+)"', html_)[1])
        self.assertGreaterEqual(step, height + 6)

    def test_flood_is_already_running_on_the_first_frame(self):
        html_ = self.tl["scenes"][0]["html"]
        ats = [float(x) for x in re.findall(r'class="banner" data-in="stack" data-at="(-?[\d.]+)"', html_)]
        self.assertLess(ats[0], 0)
        self.assertGreater(len([a for a in ats if a <= 0.05]), 2)
        gaps = {round(b - a, 2) for a, b in zip(ats, ats[1:])}
        self.assertEqual(gaps, {motion.STAGGER})

    def test_phone_has_messages_when_it_appears(self):
        phone = next(s for s, p in zip(self.tl["scenes"], self.plan["scenes"]) if p.get("variant") == "phone")
        ready = re.findall(r'class="msg [^"]*" data-in="cut" data-at="0"', phone["html"])
        self.assertGreaterEqual(len(ready), 2)
        self.assertIn('data-in="pop" data-at="0.05"', phone["html"])   # the phone itself pops in at once

    def test_pacing_has_no_quiet_stretch(self):
        self.assertEqual(self.tl["warnings"], [])

    def test_quiet_gaps(self):
        self.assertEqual(motion.quiet_gaps([0.5, 1.0], 0, 4.0, 2.2), [(1.0, 4.0)])
        self.assertEqual(motion.quiet_gaps([0.5, 1.5, 3.0], 0, 4.0, 2.2), [])

    def test_product_cards_use_photos(self):
        pay = next(s for s, p in zip(self.tl["scenes"], self.plan["scenes"]) if p.get("variant") == "pay")
        self.assertIn("<img", pay["html"])
        self.assertIn("data-flip", pay["html"])

    def test_missing_picture_is_an_error(self):
        plan = json.loads(json.dumps(self.plan))
        plan["scenes"][0]["photo"] = "media/nope.jpg"
        with self.assertRaisesRegex(ValueError, "Missing image"):
            motion.build_timeline(plan, self.brand)


class BrandLayerTests(unittest.TestCase):
    def test_reveal_slam_lockup_hide_and_end_card(self):
        plan = motion.load_plan(EXAMPLE / "plan.json")
        brand = motion.load_brand(EXAMPLE / "brand.json")
        tl = motion.build_timeline(plan, brand)
        reveal = next(s for s in tl["scenes"] if s["type"] == "reveal")
        end = next(s for s in tl["scenes"] if s["type"] == "endcard")
        relief = next(s for s in tl["scenes"] if s["type"] == "relief")
        b = tl["brand"]
        self.assertEqual(b["reveal"], reveal["t0"])
        self.assertEqual(b["end"], end["t0"])
        self.assertEqual(b["hides"], [[relief["t0"], relief["t1"]]])
        self.assertGreater(b["dock"], b["reveal"])
        self.assertEqual(len(b["tips"]), 2)
        booms = [t for t, kind, _ in tl["sfx"] if kind == "boom"]
        self.assertIn(reveal["t0"], booms)
        self.assertIn(end["t0"], booms)
        self.assertEqual(tl["build"], [round(reveal["t0"] - 1.3, 3), reveal["t0"]])

    def test_dark_to_bright_switch_flashes_and_a_riser_comes_first(self):
        plan = motion.load_plan(EXAMPLE / "plan.json")
        tl = motion.build_timeline(plan, motion.load_brand(EXAMPLE / "brand.json"))
        reveal = next(s for s in tl["scenes"] if s["type"] == "reveal")
        self.assertTrue(any(abs(f[0] - reveal["t0"]) < 1e-6 for f in tl["flashes"]))
        self.assertTrue(any(kind == "riser" and t < reveal["t0"] for t, kind, _ in tl["sfx"]))
        self.assertEqual(tl["scenes"][reveal["i"] - 1]["theme"], "dark")
        self.assertEqual(reveal["theme"], "light")

    def test_consecutive_scenes_share_one_photo_push(self):
        plan = motion.load_plan(EXAMPLE / "plan.json")
        brand = motion.load_brand(EXAMPLE / "brand.json")
        tl = motion.build_timeline(plan, brand)
        first, second = tl["scenes"][0], tl["scenes"][1]
        a = re.search(r'data-g0="([\d.]+)" data-g1="([\d.]+)"', first["html"])
        b = re.search(r'data-g0="([\d.]+)" data-g1="([\d.]+)"', second["html"])
        self.assertEqual(a.groups(), b.groups())
        self.assertEqual(float(b[2]), second["t1"])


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


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class MotionBrowserTests(unittest.TestCase):
    """Measures the real page: spacing between caption words and overlap between notification banners."""

    @classmethod
    def setUpClass(cls):
        if not (shutil.which("node") and motion.playwright_ready()):
            raise unittest.SkipTest("needs Node.js and the browser renderer (ve motion setup)")
        cls.work = tempfile.mkdtemp()
        plan = motion.load_plan(EXAMPLE / "plan.json")
        brand = motion.load_brand(EXAMPLE / "brand.json")
        cls.page, cls.tl = motion.write_page(plan, brand, Path(cls.work))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work, ignore_errors=True)

    def probe(self, times, sel):
        script = Path(__file__).parent / "fixtures" / "probe_motion.mjs"
        out = subprocess.check_output(["node", str(script), str(self.page), json.dumps({"times": times, "sel": sel})],
                                      text=True, env={**os.environ})
        return json.loads(out)

    def test_words_never_touch_and_gaps_are_even(self):
        settled, bounce, names = [], [], []
        for g in self.tl["caps"]:
            if len(g["words"]) < 2:
                continue
            settled.append(round(min(g["t1"] - 0.05, g["words"][-1]["t"] + 0.35), 3))
            for w in g["words"]:
                if w["hl"]:
                    bounce.append(round(w["t"] + 0.11, 3)); names.append(w["w"])
        for t, boxes in zip(settled, self.probe(settled, "#caps .w")):
            gaps = [b["l"] - a["r"] for a, b in zip(boxes, boxes[1:]) if abs(a["t"] - b["t"]) < 4]
            self.assertTrue(gaps, t)
            for gap, a in zip(gaps, boxes):
                self.assertGreaterEqual(gap, 0.4 * a["fs"] - 2.5, f"t={t} {a['text']!r}")
            self.assertLess(max(gaps) - min(gaps), 3.5, f"t={t}")
        for t, boxes in zip(bounce, self.probe(bounce, "#caps .w")):
            for a, b in zip(boxes, boxes[1:]):
                if abs(a["t"] - b["t"]) < 4:
                    self.assertGreater(b["l"] - a["r"], 2, f"t={t} {a['text']!r} {b['text']!r} touch while bouncing")

    def test_notification_banners_never_overlap(self):
        times = [round(0.1 + i * 0.13, 2) for i in range(36)]
        for t, boxes in zip(times, self.probe(times, ".banner")):
            boxes = sorted(boxes, key=lambda b: b["t"])
            for a, b in zip(boxes, boxes[1:]):
                self.assertLessEqual(a["b"], b["t"] + 1, f"banners overlap at t={t}")

    def test_the_phone_is_filled_the_moment_it_shows(self):
        phone = next(s for s in self.tl["scenes"] if "ph3" in s["html"])
        boxes = self.probe([round(phone["t0"] + 0.5, 2)], ".msg")[0]
        self.assertGreaterEqual(len(boxes), 2)


class MusicBedTests(unittest.TestCase):
    def test_bed_cut_short_before_the_end_card(self):
        # Hook renders stop after the opening scene but keep every scene in the timeline.
        from ve import motion_audio
        np = motion_audio._np()
        scenes = [{"type": "hook", "theme": "dark", "t0": 0.0, "t1": 5.0},
                  {"type": "endcard", "theme": "bright", "t0": 27.1, "t1": 31.8}]
        bed = motion_audio.music_bed(np, scenes, 5.0)
        self.assertEqual(len(bed), int(motion_audio.SR * 5.0))
