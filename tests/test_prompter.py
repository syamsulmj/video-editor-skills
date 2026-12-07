import contextlib
import io
import json
from pathlib import Path
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

from tests.test_paths import SKILL
from ve import cli, prompter, script

SCRIPT = {
    "version": 1, "format": "explainer", "language": "en", "platform": "tiktok",
    "hooks": {"a": "Why does your laptop sound like a jet engine?"},
    "hook": "a",
    "lines": [
        {"say": "We cut returns from forty-seven to zero.",
         "explain": {"type": "counter", "at": "forty-seven", "from": 47, "to": 0}},
        {"say": "Clean the fan and replace the paste."},
    ],
}


class PrompterTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "script.json"
        self.write(SCRIPT)

    def write(self, data):
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def serve(self):
        server = prompter.make_server(self.path, port=0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f"http://127.0.0.1:{server.server_address[1]}"

    def get(self, url):
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.headers.get("Content-Type", ""), response.read().decode("utf-8")

    def test_default_binds_localhost_only(self):
        self.assertEqual(prompter.host_for(lan=False), "127.0.0.1")
        self.assertEqual(prompter.host_for(lan=True), "0.0.0.0")  # not bound here: binding it opens a firewall prompt
        server = prompter.make_server(self.path, port=0)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        server.server_close()

    def test_lines_endpoint_has_hook_then_lines_and_no_cues(self):
        _, kind, body = self.get(self.serve() + "/lines")
        self.assertIn("application/json", kind)
        self.assertEqual(json.loads(body)["lines"], script.spoken_lines(SCRIPT))
        self.assertNotIn("counter", body)

    def test_edit_shows_on_next_request(self):
        base = self.serve()
        self.get(base + "/lines")
        self.write({**SCRIPT, "lines": [{"say": "A brand new first line."}]})
        self.assertIn("A brand new first line.", json.loads(self.get(base + "/lines")[2])["lines"])

    def test_broken_script_is_reported_not_crashed(self):
        base = self.serve()
        self.write({**SCRIPT, "hook": "zzz"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get(base + "/lines")
        self.assertEqual(caught.exception.code, 500)
        self.assertIn("hook must be one of a", caught.exception.read().decode("utf-8"))

    def test_read_only(self):
        request = urllib.request.Request(self.serve() + "/lines", data=b"{}", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 405)

    def test_unknown_path(self):
        with self.assertRaises(urllib.error.HTTPError) as caught:
            self.get(self.serve() + "/../../etc/passwd")
        self.assertEqual(caught.exception.code, 404)

    def test_page_served(self):
        status, kind, body = self.get(self.serve() + "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", kind)
        self.assertIn("fetch('/lines')", body)

    def test_port_in_use_is_one_line_error(self):
        taken = socket.socket()
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        self.addCleanup(taken.close)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["prompter", str(self.path), "--port", str(taken.getsockname()[1])]), 1)
        self.assertNotIn("Traceback", err.getvalue())

    def test_example_script_is_valid(self):
        script.load_script(SKILL / "examples" / "explainer" / "script.json")


if __name__ == "__main__":
    unittest.main()
