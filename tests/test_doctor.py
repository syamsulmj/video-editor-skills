import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import doctor
from ve.cli import main


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, VE_HOME=str(self.root), VE_CACHE=str(self.root)))
        self.enterContext(patch.object(doctor, "venv_python", return_value=self.touch("python")))
        self.enterContext(patch.object(doctor, "model_file", return_value=self.touch("whisper.bin", 300_000_000)))
        self.enterContext(patch.object(doctor, "face_model_path", return_value=self.touch("yunet.onnx")))
        self.enterContext(patch.object(doctor, "inbox_path", return_value=self.root))
        self.enterContext(patch.object(doctor.motion, "renderer_status", return_value=""))
        self.enterContext(patch.object(doctor, "fonts_dir", return_value=self.root))
        for font in ("NunitoSans.ttf", "NunitoSans-Italic.ttf", "InstrumentSerif-Italic.ttf", "NotoColorEmoji.ttf"):
            self.touch(font)

    def touch(self, name, length=1):
        path = self.root / name
        with path.open("wb") as file:
            file.truncate(length)
        return path

    def runner(self, command, **kwargs):
        return subprocess.CompletedProcess(command, 0, "libx264 aac prores_ks", "")

    def which(self, name):
        return name

    def test_all_ok_report(self):
        checks = doctor.run_checks(self.runner, self.which)
        self.assertTrue(all(check.ok for check in checks), doctor.format_report(checks))
        self.assertIn("Everything is ready", doctor.format_report(checks))

    def test_missing_ffmpeg_gives_fix_with_setup_command(self):
        report = doctor.format_report(doctor.run_checks(self.runner, lambda name: None))
        self.assertIn("FIX ffmpeg", report)
        self.assertIn("bash setup.sh" if os.name != "nt" else "setup.ps1", report)

    def test_missing_encoder_detected(self):
        run = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "aac prores_ks", "")
        report = doctor.format_report(doctor.run_checks(run, self.which))
        self.assertIn("libx264", report)

    def test_corrupt_profile_reported_not_raised(self):
        (self.root / "profile.json").write_text("{bad", encoding="utf-8")
        report = doctor.format_report(doctor.run_checks(self.runner, self.which))
        self.assertIn("I will use defaults", report)

    def test_windows_fix_text(self):
        with patch.object(doctor.os, "name", "nt"):
            self.assertIn("setup.ps1", doctor.setup_command())

    def test_json_output_is_valid(self):
        result = io.StringIO()
        with contextlib.redirect_stdout(result), patch.object(doctor, "run_checks", return_value=[]):
            self.assertEqual(main(["doctor", "--json"]), 0)
        self.assertEqual(json.loads(result.getvalue()), [])

    def test_exit_code_nonzero_when_any_fix(self):
        with contextlib.redirect_stdout(io.StringIO()), patch.object(
            doctor, "run_checks", return_value=[doctor.Check("ffmpeg", False, "missing", "setup")]
        ):
            self.assertEqual(main(["doctor"]), 1)


    def test_browser_renderer_is_required_on_full_and_optional_on_lite(self):
        for profile_name, ok in (("full", False), ("lite", True)):
            with self.subTest(profile_name), patch.object(doctor.motion, "renderer_status", return_value="Node.js is missing."), \
                    patch.object(doctor.machine, "settings", return_value={"profile": profile_name, "facts": doctor.machine.detect(False), "reasons": []}):
                checks = {c.name: c for c in doctor.run_checks(self.runner, self.which)}
                self.assertEqual(checks["Browser renderer"].ok, ok)
