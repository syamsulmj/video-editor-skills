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


if __name__ == "__main__":
    unittest.main()
