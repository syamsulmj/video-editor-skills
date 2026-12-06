from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_paths import SKILL
from ve import models
from ve.wer import wer


class ModelTests(unittest.TestCase):
    def test_model_download_resumes_and_is_rerunnable(self):
        data = b'0123456789'
        calls = []
        class Resp:
            def __init__(self, body, status): self.body, self.status = body, status; self.headers = {'Content-Length': str(len(body))}
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self, n=-1):
                out, self.body = self.body, b''
                return out
        def urlopen(req, timeout=None):
            rng = req.get_header('Range')
            calls.append(rng)
            if not rng:  # first try drops halfway
                Path(str(target) + '.part').write_bytes(data[:4])
                raise OSError('connection reset')
            start = int(rng.split('=')[1].rstrip('-'))
            return Resp(data[start:], 206)
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / 'model.bin'
            with patch.object(models.urllib.request, 'urlopen', side_effect=urlopen):
                models.download_model('small', target); models.download_model('small', target)
            self.assertEqual(target.read_bytes(), data)
            self.assertEqual(calls, [None, 'bytes=4-'])
            self.assertFalse(target.with_suffix('.bin.part').exists())

    def test_registry_has_four_models_and_https_urls(self):
        self.assertEqual(set(models.MODELS), {"small", "small-q5", "large-v3-turbo-q5_0", "large-v3"})
        for model in models.MODELS.values():
            self.assertTrue(model["url"].startswith("https://"))
            self.assertTrue(model["url"].endswith(model["file"]))

    def test_choose_model_auto_by_ram(self):
        profile = {"whisper_model": "auto"}
        self.assertEqual(models.choose_model(profile, 8), "small")
        self.assertEqual(models.choose_model(profile, 16), "large-v3-turbo-q5_0")

    def test_wer_zero_identical(self):
        self.assertEqual(wer("hello there", "hello there"), 0)

    def test_wer_one_substitution_in_four_words(self):
        self.assertEqual(wer("I like this room", "I love this room"), 0.25)

    def test_wer_ignores_case_and_punctuation(self):
        self.assertEqual(wer("HELLO, there!", "hello there"), 0)

    def test_wer_malay_accents_and_unicode(self):
        self.assertEqual(wer("Ini kafé. Élok!", "ini kafé élok"), 0)
