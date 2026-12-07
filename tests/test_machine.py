import contextlib
import io
import os
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL  # noqa: F401  (puts the skill on sys.path)
from ve import machine
from ve.cli import main


def facts(**kw):
    base = {"os": "linux", "arch": "x86_64", "cores": 6, "ram_gb": 5.0, "apple_silicon": False, "gpu": False,
            "free_disk_gb": 50, "root": False, "display": False, "vps": True, "server": True}
    return {**base, **kw}


class DecideTests(unittest.TestCase):
    def test_small_vps_is_lite(self):
        plan = machine.decide(facts())
        self.assertEqual(plan["profile"], "lite")
        self.assertFalse(plan["ai_voice"])
        self.assertIn("phone", plan["ai_voice_note"])
        self.assertTrue(plan["no_root"])
        self.assertEqual(plan["chunk_frames"], 150)
        self.assertEqual(plan["whisper_threads"], 3)

    def test_big_desktop_is_full(self):
        plan = machine.decide(facts(ram_gb=16, server=False, display=True, vps=False, root=True, gpu=True))
        self.assertEqual((plan["profile"], plan["ai_voice"], plan["no_root"]), ("full", True, False))

    def test_big_server_without_gpu_is_lite(self):
        self.assertEqual(machine.decide(facts(ram_gb=32))["profile"], "lite")

    def test_apple_silicon_8gb_is_full_but_intel_mac_8gb_is_lite(self):
        mac = facts(os="mac", server=False, display=True, vps=False, ram_gb=8)
        self.assertEqual(machine.decide({**mac, "apple_silicon": True, "gpu": True})["profile"], "full")
        self.assertEqual(machine.decide(mac)["profile"], "lite")

    def test_override(self):
        plan = machine.decide(facts(), "full")
        self.assertEqual(plan["profile"], "full")
        self.assertIn("overrides", " ".join(plan["reasons"]))

    def test_chunks_scale_with_ram(self):
        sizes = [machine.decide(facts(ram_gb=r))["chunk_frames"] for r in (2, 5, 10)]
        self.assertEqual(sizes, sorted(sizes))


class CommandTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, VE_HOME=directory, VE_CACHE=directory))

    def test_save_and_settings_roundtrip(self):
        with patch.object(machine, "detect", return_value=facts()), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["profile", "machine", "--save"]), 0)
        self.assertIn("lite profile", out.getvalue())
        self.assertEqual(machine.settings()["profile"], "lite")

    def test_user_override_applies(self):
        with patch.object(machine, "detect", return_value=facts()), contextlib.redirect_stdout(io.StringIO()):
            main(["profile", "machine", "--save"])
            main(["profile", "set", "machine", "full"])
        self.assertEqual(machine.settings()["profile"], "full")

    def test_detect_runs_here(self):
        found = machine.detect()
        self.assertGreaterEqual(found["cores"], 1)
        self.assertIn("ram_gb", found)
