from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1] / "skills/video-editor"
sys.path.insert(0, str(SKILL))
from ve import paths
from ve.cli import main


class PathsTests(unittest.TestCase):
    def test_env_overrides(self):
        with tempfile.TemporaryDirectory() as root:
            with patch.dict(os.environ, VE_HOME=root, VE_CACHE=root):
                self.assertEqual(paths.config_dir(), Path(root))
                self.assertEqual(paths.cache_dir(), Path(root))

    def test_windows_venv_path(self):
        cache = Path("/cache")
        with patch.object(paths, "cache_dir", return_value=cache), patch.object(paths.os, "name", "nt"):
            self.assertEqual(paths.venv_python(), cache / "venv" / "Scripts" / "python.exe")

    def test_missing_tool_message_points_to_setup(self):
        with self.assertRaisesRegex(FileNotFoundError, "not installed yet.*setup"):
            paths.find_tool("video-editor-test-nonexistent-tool")

    def test_path_with_spaces_and_accents(self):
        with tempfile.TemporaryDirectory(prefix="caché é dir ") as root:
            binary = Path(root) / "bin" / ("test-cli.exe" if os.name == "nt" else "test-cli")
            binary.parent.mkdir()
            binary.touch(mode=0o755)
            with patch.dict(os.environ, VE_CACHE=root):
                self.assertEqual(paths.find_tool("test-cli"), str(binary))

    def test_shim_exports(self):
        with patch.object(sys, "path", [str(SKILL / "scripts"), *sys.path]):
            import platform_tools
        self.assertIs(platform_tools.find_tool, paths.find_tool)

    def test_cli_help_exits_zero(self):
        with self.assertRaises(SystemExit) as result:
            main(["--help"])
        self.assertEqual(result.exception.code, 0)

    def test_macos_tool_visible_to_gui_without_homebrew_on_path(self):
        with tempfile.TemporaryDirectory() as root:
            binary = Path(root, "ffmpeg")
            binary.touch(mode=0o755)
            with patch.object(paths.sys, "platform", "darwin"), patch.object(
                paths, "_MAC_TOOL_DIRS", (Path(root),)
            ), patch.object(paths.shutil, "which", return_value=None):
                self.assertEqual(paths.find_tool("ffmpeg"), str(binary))
