import contextlib
import http.client
import io
import json
from pathlib import Path
import re
import socket
import tempfile
import threading
import unittest
from unittest import mock
import urllib.error
import urllib.request

from tests.test_paths import SKILL
from tests.test_prompter import SCRIPT
from ve import cli, prompter, recorder_page, script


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
    def test_malay_labels(self):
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

    def test_buttons_are_english_for_a_malay_script(self):
        self.write({**SCRIPT, "language": "ms"})
        base = self.serve(record=True)
        page = self.get(base + "/")
        for label in ("Record", "Done"):
            self.assertIn(f'"{label}"', page)
        self.assertNotIn('"Rakam"', page)
        self.assertEqual(self.get(base + "/?lines=lines&upload=x"), page)

    def test_ui_option_gives_malay_buttons(self):
        page = self.get(self.serve(record=True, ui="ms") + "/")
        for label in ("Rakam", "Siap"):
            self.assertIn(f'"{label}"', page)

    def test_opens_on_one_continuous_scrolling_take(self):
        page = self.get(self.serve(record=True) + "/")
        config = json.loads(re.search(r"const CONFIG = (.*);", page).group(1))
        self.assertEqual(config["mode"], "whole")
        self.assertIn('max="220" step="5" value="130"', page)

    def test_recorder_only_with_the_flag(self):
        page = self.get(self.serve() + "/")
        self.assertNotIn("MediaRecorder", page)


class ServerTests(RecorderCase):
    def setUp(self):
        super().setUp()
        self.work = self.root / "work"
        self.base = self.serve(record=True, work=self.work)

    def post(self, path, data=b"video", kind="video/mp4"):
        headers = {"Content-Type": kind} if kind else {}
        request = urllib.request.Request(self.base + path, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, response.read().decode("utf-8")
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode("utf-8")

    def saved(self):
        takes = self.work / "takes"
        return sorted(p.name for p in takes.iterdir()) if takes.is_dir() else []

    def test_take_is_saved_under_a_name_the_server_picks(self):
        status, body = self.post("/take?line=2&take=1", b"abc", "video/mp4;codecs=avc1,mp4a")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True, "name": "line-02-take-01.mp4", "take": 1})
        self.assertEqual((self.work / "takes" / "line-02-take-01.mp4").read_bytes(), b"abc")
        self.post("/take?line=1&take=3", kind="video/quicktime")
        self.post("/take?line=0&take=1", kind="video/webm")  # line 0 is a whole-script take
        self.assertEqual(self.saved(), ["line-00-take-01.webm", "line-01-take-03.mov", "line-02-take-01.mp4"])

    def test_an_existing_take_is_never_overwritten(self):
        self.post("/take?line=1&take=1", b"first")
        self.assertEqual(json.loads(self.post("/take?line=1&take=1", b"first")[1])["take"], 1)  # a resend
        self.assertEqual(json.loads(self.post("/take?line=1&take=1", b"second", "video/webm")[1])["take"], 2)
        self.assertEqual(self.saved(), ["line-01-take-01.mp4", "line-01-take-02.webm"])
        self.assertEqual((self.work / "takes" / "line-01-take-01.mp4").read_bytes(), b"first")

    def test_bad_content_type(self):
        for kind in ("text/plain", "video/x-matroska"):
            self.assertEqual(self.post("/take?line=1&take=1", kind=kind)[0], 415)
        self.assertEqual(self.saved(), [])

    def test_bad_or_out_of_range_line_and_take(self):
        count = len(script.spoken_lines(SCRIPT))
        for query in (f"line={count + 1}&take=1", "line=-1&take=1", "line=a&take=1", "line=..%2F1&take=1", "take=1",
                      "line=1", "line=1&take=0", "line=1&take=1000", "line=1&take=1.5"):
            self.assertEqual(self.post("/take?" + query)[0], 400, query)
        self.assertEqual(self.saved(), [])
        self.assertEqual(self.post(f"/take?line={count}&take=1")[0], 200)

    def test_oversize_and_empty_bodies(self):
        host, port = self.base.removeprefix("http://").split(":")
        for length, expected in ((200 * 1024 * 1024 + 1, 413), (0, 400)):
            connection = http.client.HTTPConnection(host, int(port), timeout=5)
            self.addCleanup(connection.close)
            connection.putrequest("POST", "/take?line=1&take=1")
            connection.putheader("Content-Type", "video/mp4")
            connection.putheader("Content-Length", str(length))
            connection.endheaders()
            self.assertEqual(connection.getresponse().status, expected)
        self.assertEqual(self.saved(), [])

    def test_cut_off_upload_leaves_nothing(self):
        host, port = self.base.removeprefix("http://").split(":")
        with socket.create_connection((host, int(port)), timeout=5) as client:
            client.sendall(b"POST /take?line=1&take=1 HTTP/1.1\r\nHost: x\r\nContent-Type: video/mp4\r\n"
                           b"Content-Length: 100\r\n\r\nhalf")
            client.shutdown(socket.SHUT_WR)
            self.assertIn(b" 400 ", client.recv(200))
        self.assertEqual(self.saved(), [])

    def test_done_writes_time_and_counts(self):
        self.post("/take?line=1&take=1", b"a")
        self.post("/take?line=1&take=2", b"b")
        self.post("/take?line=2&take=1", b"c")
        status, body = self.post("/done", b"{}", "application/json")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True, "takes": 3})
        done = json.loads((self.work / "takes" / "done.json").read_text(encoding="utf-8"))
        self.assertEqual((done["takes"], done["lines"]), (3, {"1": 2, "2": 1}))
        self.assertRegex(done["time"], r"^\d{4}-\d\d-\d\dT")

    def test_done_refuses_a_plain_cross_site_post(self):
        self.assertEqual(self.post("/done", b"x=1", "application/x-www-form-urlencoded")[0], 415)
        self.assertEqual(self.saved(), [])

    def test_uploads_only_from_this_computer(self):
        self.assertTrue(prompter.is_local("127.0.0.1"))
        self.assertFalse(prompter.is_local("192.168.1.20"))
        with mock.patch.object(prompter, "is_local", return_value=False):
            self.assertEqual(self.post("/take?line=1&take=1")[0], 403)
            self.assertEqual(self.post("/done", b"{}", "application/json")[0], 403)
        self.assertEqual(self.saved(), [])

    def test_lines_unchanged_and_other_posts_refused(self):
        self.assertEqual(json.loads(self.get(self.base + "/lines")), {"lines": script.spoken_lines(SCRIPT)})
        self.assertEqual(self.post("/lines")[0], 405)

    def test_plain_teleprompter_refuses_takes(self):
        self.base = self.serve()
        self.assertEqual(self.post("/take?line=1&take=1")[0], 405)


class ScriptTests(RecorderCase):
    CUE = {"type": "keyword", "text": "Simpan", "at": "duit"}
    DATA = {"version": 1, "format": "explainer", "language": "ms", "platform": "reels", "topic": "wang",
            "hooks": {"a": "Kenapa *duit* habis?", "b": "Gaji masuk, gaji hilang"}, "hook": "a",
            "lines": [{"say": "Simpan *duit* dulu", "explain": CUE}, {"say": "Belanja kemudian", "explain":
                      {"type": "keyword", "text": "Belanja", "at": "kemudian"}}]}

    def setUp(self):
        super().setUp()
        self.write(self.DATA)
        self.original = self.path.read_bytes()
        self.base = self.serve(record=True, work=self.root / "work")
        self.backup = self.root / "script.json.bak"

    post = ServerTests.post

    def save(self, *rows):
        return self.post("/script", json.dumps({"lines": rows}).encode("utf-8"), "application/json")

    def stored(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def assert_untouched(self):
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertFalse(self.backup.exists())
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_saves_keeps_unchanged_cues_and_drops_changed_ones(self):
        status, _ = self.save("Kenapa duit habis?", "", "Buat bajet 📝 — “serius”", "Simpan duit dulu", "Belanja lepas itu", "  ")
        self.assertEqual(status, 200)
        data = self.stored()
        self.assertEqual(data["hooks"], self.DATA["hooks"])  # unchanged, so the markup stays
        self.assertEqual(data["lines"], [{"say": "Buat bajet 📝 — “serius”"}, self.DATA["lines"][0],
                                         {"say": "Belanja lepas itu"}])
        for key in ("version", "format", "language", "platform", "topic", "hook"):
            self.assertEqual(data[key], self.DATA[key])
        self.assertIn("📝", self.path.read_text(encoding="utf-8"))
        self.assertEqual(self.backup.read_bytes(), self.original)
        self.assertEqual(json.loads(self.get(self.base + "/lines"))["lines"],
                         ["Kenapa duit habis?", "Buat bajet 📝 — “serius”", "Simpan duit dulu", "Belanja lepas itu"])
        self.assertEqual(list(self.root.glob("*.part")), [])

    def test_first_row_replaces_only_the_chosen_hook(self):
        self.assertEqual(self.save("Duit pergi mana?", "Simpan duit dulu")[0], 200)
        self.assertEqual(self.stored()["hooks"], {"a": "Duit pergi mana?", "b": "Gaji masuk, gaji hilang"})

    def test_backup_is_the_previous_version(self):
        self.save("Satu", "Dua")
        first = self.path.read_bytes()
        self.save("Satu", "Tiga")
        self.assertEqual(self.backup.read_bytes(), first)
        self.save("Satu", "Tiga")  # nothing changed: the backup still holds the version before
        self.assertEqual(self.backup.read_bytes(), first)

    def test_refuses_an_invalid_script(self):
        for rows, message in (((), "at least"), (("Satu",), "non-empty"), (("Satu", "\ud800"), "surrogates")):
            status, body = self.save(*rows)
            self.assertEqual(status, 400, rows)
            self.assertIn(message, body)
        for body in (b"not json", b"[]", b'{"lines": "Satu"}', b'{"lines": [1]}', b"[" * 60000):
            self.assertEqual(self.post("/script", body, "application/json")[0], 400, body[:20])
        self.assert_untouched()

    def test_refuses_other_computers_other_types_and_large_bodies(self):
        body = json.dumps({"lines": ["Satu", "Dua"]}).encode()
        with mock.patch.object(prompter, "is_local", return_value=False):
            self.assertEqual(self.post("/script", body, "application/json")[0], 403)
        self.assertEqual(self.post("/script", body, "text/plain")[0], 415)
        host, port = self.base.removeprefix("http://").split(":")
        for length, expected in ((64 * 1024 + 1, 413), (None, 411)):
            connection = http.client.HTTPConnection(host, int(port), timeout=5)
            self.addCleanup(connection.close)
            connection.putrequest("POST", "/script")
            connection.putheader("Content-Type", "application/json")
            if length:
                connection.putheader("Content-Length", str(length))
            connection.endheaders()
            self.assertEqual(connection.getresponse().status, expected)
        self.assert_untouched()

    def test_only_in_record_mode(self):
        self.base = self.serve()
        self.assertEqual(self.save("Satu", "Dua")[0], 405)
        self.assert_untouched()


class CommandTests(RecorderCase):
    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            with mock.patch.object(prompter._Server, "serve_forever", side_effect=KeyboardInterrupt):
                code = cli.main(["prompter", str(self.path), "--port", "0", *args])
        return code, out.getvalue(), err.getvalue()

    def test_record_requires_a_work_folder(self):
        code, _, err = self.run_cli("--record")
        self.assertEqual(code, 1)
        self.assertIn("--work", err)

    def test_record_prints_where_takes_go_and_the_https_note(self):
        code, out, _ = self.run_cli("--record", "--work", str(self.root / "w"))
        self.assertEqual(code, 0)
        self.assertIn("HTTPS", out)
        self.assertIn(str(self.root / "w" / "takes"), out)

    def test_ui_option_reaches_the_server(self):
        for args, ui in (((), "en"), (("--ui", "ms"), "ms")):
            with mock.patch.object(prompter, "make_server", wraps=prompter.make_server) as make:
                self.run_cli("--record", "--work", str(self.root / "w"), *args)
            self.assertEqual(make.call_args.kwargs["ui"], ui)
