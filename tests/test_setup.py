import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SetupTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_setup_sh_syntax(self):
        for script in ("setup.sh", "Install.command"):
            subprocess.run(["bash", "-n", str(ROOT / script)], check=True)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_setup_sh_dry_run_lists_all_steps(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.check_output(["bash", str(ROOT / "setup.sh")], text=True,
                                             env={**os.environ, "VE_DRY_RUN": "1", "VE_CACHE": directory})
        for word in ("ffmpeg", "whisper", "venv", "models fetch", ".claude/skills/video-editor",
                     ".agents/skills/video-editor", "doctor"):
            self.assertIn(word, result)
        self.assertNotIn("ggml-large-v3.bin", result)

    def test_setup_sh_has_checked_no_root_fallback(self):
        script = (ROOT / "setup.sh").read_text(encoding="utf-8")
        for word in ("VE_NO_ROOT", "johnvansickle.com", "md5sum", "--without-pip", "get-pip.py", "pip install --quiet cmake"):
            self.assertIn(word, script.replace('-m pip install', 'pip install'))

    def test_setup_scripts_install_browser_renderer_by_profile(self):
        for name in ("setup.sh", "setup.ps1"):
            script = (ROOT / name).read_text(encoding="utf-8")
            for word in ("VE_MOTION", "motion", "setup", "profile", "machine", "full"):
                self.assertIn(word, script, name)

    def test_setup_ps1_has_same_steps(self):
        script = (ROOT / "setup.ps1").read_text(encoding="utf-8")
        for word in ("winget", "models", "fetch", ".agents\\skills", "VE_DRY_RUN", "doctor"):
            self.assertIn(word, script)

    def test_install_bat_calls_bypass(self):
        self.assertIn("-ExecutionPolicy Bypass", (ROOT / "Install.bat").read_text(encoding="utf-8"))

    @unittest.skipIf(os.name == "nt", "Unix executable bit")
    def test_install_command_is_executable(self):
        self.assertTrue((ROOT / "Install.command").stat().st_mode & 0o111)

    @unittest.skipUnless(shutil.which("pwsh"), "needs PowerShell")
    def test_pwsh_dry_run(self):
        output = subprocess.check_output(["pwsh", "-NoProfile", "-File", str(ROOT / "setup.ps1")],
                                         text=True, env={**os.environ, "VE_DRY_RUN": "1"})
        self.assertIn("DRY:", output)
