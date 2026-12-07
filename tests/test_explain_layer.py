import os
from pathlib import Path
import tempfile
import unittest

from tests.test_paths import SKILL  # noqa: F401  (puts the skill on sys.path)
from ve import explain_layer as xl
from ve.plan import PlanError


def heard(text, start=0.0, step=0.5):
    """One word every `step` seconds, each lasting 0.4 s."""
    return [(round(start + i * step, 2), round(start + i * step + 0.4, 2), w) for i, w in enumerate(text.split())]


WORDS = heard("so we cut returns from forty seven to zero and here are two fixes first airflow then cooling "
              "that is all for today thanks for watching")


class TimeCuesTests(unittest.TestCase):
    def test_defaults_per_type(self):
        timed = xl.time_cues([{"type": "keyword", "at": "returns", "text": "Zero"}], WORDS)
        self.assertEqual((timed[0]["t0"], timed[0]["t1"], timed[0]["layout"]), (1.5, 3.0, "overlay"))
        stat = xl.time_cues([{"type": "stat", "at": "zero", "value": "0", "label": "returns"}], WORDS)[0]
        self.assertEqual((stat["t0"], stat["t1"]), (4.0, 6.5))

    def test_until_and_layout_override(self):
        cue = {"type": "keyword", "at": "returns", "until": "seven", "text": "Zero", "layout": "cutaway"}
        timed = xl.time_cues([cue], WORDS)[0]
        self.assertEqual((timed["t1"], timed["layout"]), (3.4, "cutaway"))

    def test_list_items_get_times_and_hold_after_the_last(self):
        cue = {"type": "list", "at": "two fixes", "title": "Repairs",
               "items": [{"text": "Fans", "at": "airflow"}, {"text": "Paste", "at": "cooling"}]}
        timed = xl.time_cues([cue], WORDS)[0]
        self.assertEqual(timed["layout"], "split")
        self.assertEqual([item["t"] for item in timed["items"]], [7.5, 8.5])
        self.assertEqual(timed["t1"], 10.0)
        self.assertNotIn("t", cue["items"][0])  # the plan itself is untouched

    def test_items_without_quotes_are_staggered(self):
        cue = {"type": "flow", "at": "here", "steps": [{"text": "Open"}, {"text": "Shut"}]}
        steps = xl.time_cues([cue], WORDS)[0]["steps"]
        self.assertEqual([step["t"] for step in steps], [5.0, 5.27])

    def test_overlap_trims_the_earlier_cue(self):
        cues = [{"type": "stat", "at": "returns", "value": "47", "label": "per month"},
                {"type": "keyword", "at": "seven", "text": "Zero"}]
        first, second = xl.time_cues(cues, WORDS)
        self.assertEqual(first["t1"], 2.95)
        self.assertEqual(second["t0"], 3.0)

    def test_text_layer_conflict_names_the_cue(self):
        cues = [{"type": "keyword", "at": "so", "text": "Hi"},
                {"type": "list", "at": "two fixes", "items": [{"text": "Fixes"}]}]
        with self.assertRaisesRegex(PlanError, r"explain 2 \(list\) repeats the words said at that moment: fixes\."):
            xl.time_cues(cues, WORDS)

    def test_caption_types_may_repeat(self):
        xl.time_cues([{"type": "keyword", "at": "airflow", "text": "Airflow"}], WORDS)


class PlaceTests(unittest.TestCase):
    def cue(self, kind, layout):
        return {"type": kind, "layout": layout, "t0": 1.0, "t1": 2.0}

    def test_overlay_uses_caption_zone_when_clear(self):
        placed = xl.place([self.cue("keyword", "overlay"), self.cue("icons", "overlay")], [[200, 700], [200, 700]], 1200)
        self.assertEqual([p["y"] for p in placed], [1200, 870])

    def test_overlay_moves_below_the_chin_or_above_the_head(self):
        placed = xl.place([self.cue("keyword", "overlay")], [[900, 1150]], 1200)
        self.assertEqual(placed[0]["y"], 1350)
        high = xl.place([self.cue("keyword", "overlay")], [[1000, 1500]], 1200)
        self.assertEqual(high[0]["y"], 800)

    def test_no_face_keeps_defaults(self):
        placed = xl.place([self.cue("keyword", "overlay"), self.cue("list", "split")], [None, None], 1200)
        self.assertEqual((placed[0]["y"], placed[1]["crop_y"]), (1200, 300))

    def test_split_crop_centres_the_face(self):
        placed = xl.place([self.cue("list", "split"), self.cue("list", "split")], [[400, 700], [1600, 1900]], 1200)
        self.assertEqual([p["crop_y"] for p in placed], [70, 960])
        self.assertTrue(placed[1]["hide_captions"])

    def test_close_face_keeps_the_chin_above_the_subtitles(self):
        close, tall = xl.place([self.cue("list", "split"), self.cue("list", "split")], [[500, 1412], [600, 1600]], 1200)
        self.assertEqual((close["crop_y"], close.get("hide_captions")), (598, None))  # chin lands at 814
        self.assertEqual((tall["crop_y"], tall["hide_captions"]), (750, True))      # trims 15% at most, then hides


class CaptionEditTests(unittest.TestCase):
    def test_hide_and_split_lines(self):
        words = heard("one two three four five six")
        chunks = {"chunks": [[0, 1], [2, 3], [4, 5]], "hide": [[9.0, 9.5]], "ys": {"0": 1000}}
        timed = [{"type": "keyword", "layout": "overlay", "t0": 0.0, "t1": 0.9},
                 {"type": "list", "layout": "split", "t0": 1.0, "t1": 1.9}]
        edited = xl.caption_edits(timed, chunks, words)
        self.assertEqual(edited["hide"], [[9.0, 9.5], [0.0, 0.9]])
        self.assertEqual(edited["ys"], {"0": 1000, "1": 880})
        self.assertEqual(chunks["ys"], {"0": 1000})

    def test_split_without_room_hides_subtitles(self):
        words = heard("one two three four")
        chunks = {"chunks": [[0, 1], [2, 3]]}
        edited = xl.caption_edits([{"type": "list", "layout": "split", "t0": 1.0, "t1": 1.9, "hide_captions": True}],
                                  chunks, words)
        self.assertEqual((edited["hide"], edited["ys"]), ([[1.0, 1.9]], {}))

    def test_cutaway_moves_subtitles_below_the_content(self):
        words = heard("one two three four")
        chunks = {"chunks": [[0, 1], [2, 3]], "ys": {"0": 660, "1": 700}}
        edited = xl.caption_edits([{"type": "flow", "layout": "cutaway", "t0": 1.0, "t1": 1.9}], chunks, words)
        self.assertEqual(edited["ys"], {"0": 660, "1": xl.CUTAWAY_CAPTION_Y})
        self.assertEqual(xl.CUTAWAY_CAPTION_Y, 1480)

    def test_phone_caption_is_light_on_the_dark_cutaway(self):
        from ve.paths import skill_dir
        css = (skill_dir() / "motion" / "explain.css").read_text(encoding="utf-8")
        self.assertIn(".xcut~.xc .xcap{color:#fff}", css)


class FrameRangeTests(unittest.TestCase):
    def test_merged_and_clamped(self):
        timed = [{"t0": 0.0, "t1": 1.0}, {"t0": 1.02, "t1": 2.0}, {"t0": 9.5, "t1": 11.0}]
        self.assertEqual(xl.frame_ranges(timed, 30, 300), [(0, 61), (285, 300)])


class SplitFilterTests(unittest.TestCase):
    def test_no_split_is_a_pass_through(self):
        self.assertEqual(xl.split_filters([{"layout": "overlay", "t0": 1, "t1": 2}]), ([], "0:v"))

    def test_split_crops_and_eases(self):
        lines, out = xl.split_filters([{"layout": "split", "t0": 1.0, "t1": 3.0, "crop_y": 120},
                                       {"layout": "overlay", "t0": 4, "t1": 5}])
        self.assertEqual(out, "sp1")
        self.assertEqual(lines[0], "[0:v]split=2[sb0][sc0]")
        self.assertEqual(lines[1], "[sc0]crop=1080:960:0:120[sk0]")
        self.assertIn("[sb0][sk0]overlay=x=0:y='120*(1-min(1-pow(1-clip((t-1.0)/0.3,0,1),3),"
                      "1-pow(1-clip((3.0-t)/0.3,0,1),2)))':enable='between(t,1.0,3.0)':eval=frame[sp1]", lines[2])


def placed(kind, layout="overlay", **fields):
    cue = {"type": kind, "at": "x", "layout": layout, "t0": 2.0, "t1": 4.0, "y": 1200, "crop_y": 300, **fields}
    return cue


class PageTests(unittest.TestCase):
    def page(self, cues, base="."):
        return xl.build_page(cues, "#ff6a3d", Path(base))

    def test_every_type_renders_in_a_timed_section(self):
        cues = [placed("keyword", text="Zero"),
                placed("stat", value="3x", label="faster"),
                placed("counter", **{"from": 47, "to": 0, "unit": " left"}),
                placed("list", "split", title="Fixes", items=[{"text": "Fans", "t": 2.0}, {"text": "Paste", "t": 2.6}]),
                placed("flow", "split", steps=[{"text": "Open", "t": 2.0}, {"text": "Shut", "t": 2.5}]),
                placed("compare", "cutaway", before="RM 90", after="RM 60"),
                placed("icons", "split", items=[{"icon": "📦", "label": "Stock", "t": 2.0}])]
        page = self.page(cues)
        self.assertEqual(page.count('<section class="sc" data-tr="none" data-t0="2.0" data-t1="4.0">'), 7)
        for text in ("Zero", "3x", "faster", "Fixes", "Paste", "Shut", "RM 60", "📦"):
            self.assertIn(text, page)
        self.assertIn('data-count="0" data-from="47" data-dec="0" data-suffix=" left"', page)
        self.assertIn('class="xsplit" data-in="panel"', page)
        self.assertIn('class="xcut" data-in="cover"', page)
        self.assertIn('class="xc" style="top:600.0px"', page)   # overlay at y 1200 of 1920
        self.assertIn("--accent:#ff6a3d", page)
        self.assertIn("setT", page)

    def test_item_times_are_relative_to_the_cue(self):
        page = self.page([placed("list", "split", items=[{"text": "Fans", "t": 2.0}, {"text": "Paste", "t": 2.6}])])
        self.assertIn('data-at="0.15"', page)   # the split panel lands first
        self.assertIn('data-at="0.75"', page)  # 0.6 s after the cue starts, plus the lead

    def test_image_resolves_and_checks_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "shot.png").write_bytes(b"png")
            page = self.page([placed("image", src="shot.png", caption="Before")], d)
            self.assertIn((Path(d) / "shot.png").resolve().as_uri(), page)
            with self.assertRaisesRegex(PlanError, "explain 1: image not found: .*gone.png"):
                self.page([placed("image", src="gone.png")], d)


@unittest.skipUnless(os.environ.get("VE_RUN_RENDER_TESTS") == "1", "enable render tests under the shared lock")
class AlphaRenderTests(unittest.TestCase):
    def test_keyword_frame_is_transparent_around_the_card(self):
        from PIL import Image
        from ve import motion
        if motion.renderer_status():
            self.skipTest("needs Node.js and the browser renderer (ve motion setup)")
        with tempfile.TemporaryDirectory() as d:
            page = Path(d) / "explain.html"
            page.write_text(xl.build_page([placed("keyword", text="Zero", t0=0.0, t1=1.5)], "#ff6a3d", Path(d)),
                            encoding="utf-8")
            xl.render_frames(page, Path(d), [(14, 16)], 30, 40)
            frame = Image.open(Path(d) / "00015.png")
            self.assertEqual(frame.size, (1080, 1920))
            self.assertEqual(frame.getpixel((10, 10))[3], 0)
            self.assertEqual(frame.getpixel((540, 1200))[3], 255)


class RenderFramesTests(unittest.TestCase):
    def test_ranges_split_into_chunks(self):
        calls = []
        xl.render_frames(Path("p.html"), Path("out"), [(0, 50), (100, 120)], 30, 40, run=calls.append)
        self.assertEqual([c[-2] for c in calls], ["0-40", "40-50,100-120"])
        self.assertEqual(calls[0][:2], ["alpha", Path("p.html")])


if __name__ == "__main__":
    unittest.main()
