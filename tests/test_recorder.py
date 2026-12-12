import json
from pathlib import Path
import re
import tempfile
import threading
import unittest
import urllib.request

from tests.test_paths import SKILL
from tests.test_prompter import SCRIPT
from ve import prompter, recorder_page


class RecorderCase(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.root / "script.json"
        self.write(SCRIPT)

    def write(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def serve(self, **options):
        server = prompter.make_server(self.path, port=0, **options)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def get(self, url):
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.read().decode("utf-8")


class PageTests(RecorderCase):
    def test_malay_labels_for_a_malay_script(self):
        page = recorder_page.page_html("ms")
        for label in ("Rakam", "Lagi", "Seterusnya", "Siap", "Jeda", "Sambung", "Laju", "Saiz"):
            self.assertIn(f'"{label}"', page)
        self.assertIn('<html lang="ms">', page)

    def test_other_languages_fall_back_to_english(self):
        page = recorder_page.page_html("ta")
        self.assertIn('"Record"', page)
        self.assertNotIn('"Rakam"', page)

    def test_no_em_dash_and_no_external_urls(self):
        for language in ("en", "ms"):
            page = recorder_page.page_html(language)
            self.assertNotIn("—", page)
            self.assertNotRegex(page, re.compile(r"(https?:)?//[A-Za-z0-9-]+\.[A-Za-z]"))

    def test_record_flag_serves_the_recorder_in_the_script_language(self):
        self.write({**SCRIPT, "language": "ms"})
        base = self.serve(record=True)
        page = self.get(base + "/")
        self.assertIn('"Rakam"', page)
        self.assertEqual(self.get(base + "/?lines=lines&upload=x"), page)

    def test_recorder_only_with_the_flag(self):
        page = self.get(self.serve() + "/")
        self.assertNotIn("MediaRecorder", page)
