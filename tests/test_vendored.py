"""Offline regression checks for native paths, downloads and subprocess arguments."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/video-editor/scripts'
sys.path.insert(0, str(SCRIPTS))
import platform_tools as pt
from ve import paths


class NativeTests(unittest.TestCase):
    def test_windows_venv_and_private_exe_without_path_refresh(self):
        with tempfile.TemporaryDirectory(prefix='shorts space é ') as td:
            cache = Path(td)
            (cache / 'bin').mkdir()
            exe = cache / 'bin' / 'whisper-cli.exe'
            exe.touch(); exe.chmod(0o755)
            with patch.object(paths, 'cache_dir', return_value=cache), patch.object(paths.os, 'name', 'nt'), patch.object(paths.shutil, 'which', return_value=None):
                self.assertEqual(pt.venv_python(), cache / 'venv' / 'Scripts' / 'python.exe')
                self.assertEqual(pt.find_tool('whisper-cli'), str(exe))

    def test_missing_tool_is_actionable(self):
        with tempfile.TemporaryDirectory() as td, patch.object(paths, 'cache_dir', return_value=Path(td)), patch.object(paths.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(FileNotFoundError, 'setup.ps1'):
                pt.find_tool('absent')

    def test_windows_svg_dispatch_never_imports_cairo(self):
        class Renderer:
            @staticmethod
            def svg_to_bytes(**kw):
                return kw
        with patch.object(pt.sys, 'platform', 'win32'), patch.dict(sys.modules, {'resvg_py': Renderer}):
            self.assertEqual(pt.svg_to_png('C:/Users/Name/logo.svg', 42), {'svg_path': 'C:/Users/Name/logo.svg', 'height': 42})

    def test_transcribe_accepts_lang_flag(self):
        import transcribe
        source = Path(transcribe.__file__).read_text(encoding="utf-8")
        for flag in ("--lang", "--prompt", "--workers"):
            self.assertIn(flag, source)

    def test_no_youtube_dependency(self):
        for path in SCRIPTS.glob("*.py"):
            self.assertNotIn("yt_dlp", path.read_text(encoding="utf-8"), path.name)

    def test_whisper_failure_does_not_become_empty_transcript(self):
        import transcribe
        with patch.object(transcribe, 'find_tool', return_value='whisper-cli.exe'), patch.object(transcribe.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'whisper')):
            with self.assertRaises(subprocess.CalledProcessError):
                transcribe.transcribe('model.bin', 'clip.wav', 0)

    def test_finished_chunk_is_not_transcribed_again(self):
        import tempfile, json, transcribe
        with tempfile.TemporaryDirectory() as directory:
            wav = Path(directory) / "000.wav"
            wav.write_bytes(b"RIFF")
            wav.with_suffix(".json").write_text(json.dumps({"transcription": [
                {"text": " hello", "offsets": {"from": 0, "to": 400}}]}), encoding="utf-8")
            with patch.object(transcribe, 'find_tool', return_value='whisper-cli'), \
                    patch.object(transcribe.subprocess, 'run') as run:
                text, words = transcribe.transcribe('model.bin', str(wav), 2)
            run.assert_not_called()
            self.assertEqual((text, words[0]["start"]), ("hello", 2.0))

    def test_chunks_are_grouped_into_whisper_windows(self):
        import transcribe
        self.assertEqual(transcribe.plan_batches([10, 10, 3, 12, 30, 2], 25),
                         [[0, 1, 2], [3], [4], [5]])
        self.assertEqual(transcribe.plan_batches([], 25), [])

    def test_batch_words_return_to_their_own_chunk(self):
        import transcribe
        slots = [(0.0, 2.0, 10.0), (2.6, 1.0, 40.0)]
        words = [{"w": "a", "start": 0.1, "end": 0.5}, {"w": "b", "start": 1.5, "end": 2.2},
                 {"w": "c", "start": 2.7, "end": 3.0}]
        first, second = transcribe.split_batch_words(words, slots)
        self.assertEqual([w["w"] for w in first], ["a", "b"])
        self.assertEqual(first[1]["end"], 12.0)
        self.assertEqual((second[0]["w"], second[0]["start"]), ("c", 40.1))


if __name__ == '__main__':
    unittest.main()
