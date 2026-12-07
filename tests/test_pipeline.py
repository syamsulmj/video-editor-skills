import contextlib
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import pipeline, profile


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.work = self.enterContext(tempfile.TemporaryDirectory(prefix="édit work "))
        self.clip = "source vidéo.mp4"
        self.profile = profile.DEFAULTS.copy()
        self.info = {"has_audio": True, "fps": "30000/1001", "duration": 3, "orientation": "landscape"}
        self.plan = {"ranges": [(0, 1)], "format": "talking-head"}

    def commands(self, stage):
        return pipeline.plan_commands(self.clip, self.work, self.profile, self.info, self.plan, stage)

    def names(self, commands):
        return [Path(item[1]).stem for item in commands]

    def test_transcribe_skipped_for_silent_clip(self):
        self.info["has_audio"] = False
        self.assertEqual(self.commands("transcribe"), [])

    def test_cut_commands_order_and_fps(self):
        commands = self.commands("cut")
        self.assertEqual(self.names(commands), ["snap_cuts", "render_cut", "words_on_cut", "zoom", "grade"])
        self.assertIn("30000/1001", commands[0])

    def test_keep_mode_skips_snap_zoom_and_uses_single_segment(self):
        self.profile["cuts"] = "keep"
        self.assertEqual(self.names(self.commands("cut")), ["render_cut", "words_on_cut"])
        segment = json.loads(Path(self.work, "segments.json").read_text())[0]
        self.assertEqual((segment["sf"], segment["ef"]), (0, 90))

    def test_landscape_adds_reframe_flags(self):
        self.assertIn("--reframe", self.commands("cut")[1])

    def test_paths_with_spaces_and_accents_are_single_argv_items(self):
        self.assertEqual(self.commands("transcribe")[0][2:4], [self.clip, self.work])

    def test_render_uses_music_bed_only_when_profile_music_set(self):
        self.assertNotIn("music_bed", self.names(self.commands("render")))
        self.profile["music"] = "my music.wav"
        self.assertIn("music_bed", self.names(self.commands("render")))

    def test_render_without_plan_uses_the_plan_build_used(self):
        work = Path(self.work)
        plan_file = work / "my plan.json"
        plan_file.write_text(json.dumps({"version": 1, "format": "explainer", "music": "synth", "keep": [{"say": "hello"}]}))
        built = pipeline._plan_for("build", str(plan_file), work, dry=False)
        self.assertEqual(built["music"], "synth")
        recalled = pipeline._plan_for("render", None, work, dry=False)
        self.assertEqual((recalled["format"], recalled["music"]), ("explainer", "synth"))
        names = self.names(pipeline.plan_commands(self.clip, work, self.profile, self.info, recalled, "render"))
        self.assertIn("music_bed", names)
        compose = next(c for c in pipeline.plan_commands(self.clip, work, self.profile, self.info, recalled, "render")
                       if Path(c[1]).stem == "compose")
        self.assertIn("--denoise", compose)  # explainer format turns noise removal on

    def test_render_with_no_plan_anywhere_uses_profile_defaults(self):
        self.assertEqual(pipeline._plan_for("render", None, Path(self.work), dry=False), {})

    def build_explainer(self, cards="auto", plan_cards=None, renderer="Node.js is missing."):
        example = SKILL / "examples" / "explainer"
        work = Path(self.work)
        (work / "words_cut.json").write_text((example / "transcript_words.json").read_text(encoding="utf-8"), encoding="utf-8")
        plan = json.loads((example / "plan.json").read_text(encoding="utf-8"))
        if plan_cards is not None:
            plan["cards"] = plan_cards
        settings = {**self.profile, "language": "en", "cards": cards}
        (work / "segments.json").write_text(json.dumps([{"start": 0, "end": 20, "sf": 0, "ef": 600, "chunks": []}]))
        self.rendered, self.err = [], io.StringIO()
        with patch.object(pipeline, "run"), contextlib.redirect_stderr(self.err), \
                patch.object(pipeline, "_explain_renderer", return_value=renderer), \
                patch.object(pipeline, "_cut_fps", return_value=30.0), \
                patch.object(pipeline.explain_layer, "render_frames",
                             side_effect=lambda *a, **k: self.rendered.append(a)):
            pipeline._stage("build", self.clip, work, settings, self.info, plan)
        return [scene["type"] for scene in json.loads((work / "scenes.json").read_text(encoding="utf-8"))["scenes"]], \
            json.loads((work / "scenes.json").read_text(encoding="utf-8"))["scenes"]

    def test_build_turns_explain_cues_into_cards(self):
        types, scenes = self.build_explainer()
        self.assertEqual(types, ["pill", "checklist"])
        self.assertEqual(scenes[0]["text"], "0")
        self.assertEqual(len(scenes[1]["rows"]), 2)

    def test_build_keeps_glass_cards_with_cues(self):
        self.build_explainer(plan_cards="glass")
        scenes = json.loads((Path(self.work) / "scenes.json").read_text(encoding="utf-8"))
        self.assertEqual(scenes["cards"], "glass")
        self.assertEqual([scene["type"] for scene in scenes["scenes"]], ["pill", "checklist"])

    def test_build_without_renderer_says_how_to_get_animations(self):
        self.build_explainer()
        self.assertIn("ve motion setup", self.err.getvalue())
        self.assertFalse((Path(self.work) / "explain.json").exists())

    def test_build_with_renderer_draws_the_explain_layer(self):
        stale = Path(self.work) / "explain" / "frames"
        stale.mkdir(parents=True)
        (stale / "00001.png").write_bytes(b"old")
        types, _ = self.build_explainer(renderer="")
        self.assertEqual(types, [])  # no cards: the cues are animations now
        cues = json.loads((Path(self.work) / "explain.json").read_text(encoding="utf-8"))["cues"]
        self.assertEqual([(c["type"], c["layout"]) for c in cues], [("counter", "overlay"), ("list", "split")])
        self.assertIn("y", cues[0])
        self.assertEqual(cues[1]["crop_y"], 300)
        chunks = json.loads((Path(self.work) / "chunks.json").read_text(encoding="utf-8"))
        self.assertIn([cues[0]["t0"], cues[0]["t1"]], chunks["hide"])
        self.assertIn(880, chunks["ys"].values())
        self.assertEqual(len(self.rendered), 1)
        page, out, ranges, fps = self.rendered[0][:4]
        self.assertTrue(page.is_file())
        self.assertEqual((out, fps), (stale, 30.0))
        self.assertEqual(ranges[0][0], int(cues[0]["t0"] * 30))
        self.assertFalse((stale / "00001.png").exists())

    def test_build_without_cards_shows_no_cues(self):
        self.assertEqual(self.build_explainer(cards="none")[0], [])

    def test_dry_run_prints_without_executing(self):
        with patch.object(pipeline.subprocess, "run") as run, contextlib.redirect_stdout(io.StringIO()) as out:
            pipeline.run(self.commands("transcribe"), {}, dry_run=True)
        run.assert_not_called()
        self.assertIn("transcribe.py", out.getvalue())

    def test_run_stops_on_first_failure(self):
        with patch.object(pipeline.subprocess, "run", return_value=subprocess.CompletedProcess([], 5)) as run:
            with self.assertRaisesRegex(RuntimeError, "snap_cuts"):
                pipeline.run(self.commands("cut"), {})
        self.assertEqual(run.call_count, 1)

    def test_default_work_distinguishes_sources_with_same_stem(self):
        a = pipeline._default_work(self.profile, "/first/video.mp4")
        b = pipeline._default_work(self.profile, "/second/video.mp4")
        self.assertNotEqual(a, b)

    def test_work_claim_refuses_unrelated_media(self):
        path = Path(self.work)
        cut = path / "cut.mov"
        cut.write_bytes(b"an unrelated video")
        with self.assertRaisesRegex(ValueError, "cut.mov"):
            pipeline._claim_work(path, "/source/movie.mp4", self.info)
        self.assertEqual(cut.read_bytes(), b"an unrelated video")

    def test_work_claim_refuses_a_different_source(self):
        path = Path(self.work)
        pipeline._claim_work(path, "/source/first.mp4", self.info)
        with self.assertRaisesRegex(ValueError, "first.mp4"):
            pipeline._claim_work(path, "/source/second.mp4", self.info)
