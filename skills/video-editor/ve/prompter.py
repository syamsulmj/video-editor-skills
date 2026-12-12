"""A local teleprompter: shows a script one line at a time, like a news anchor's prompter.

Read-only and local by default. The script is re-read on every request, so edits show on reload.
"""
import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import socketserver

from . import recorder_page, script

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Teleprompter</title>
<style>
  html, body { margin: 0; height: 100%; background: #000; color: #fff; font-family: -apple-system, "Segoe UI", Inter, sans-serif; }
  body { display: flex; flex-direction: column; justify-content: center; align-items: center; cursor: pointer; user-select: none; }
  #stage { width: min(92vw, 1400px); text-align: center; }
  #now { font-size: var(--size, 7vmin); font-weight: 700; line-height: 1.25; }
  #next { font-size: calc(var(--size, 7vmin) * 0.55); color: #6b6b6b; margin-top: 1.2em; line-height: 1.3; min-height: 2.6em; }
  #bar { position: fixed; left: 0; right: 0; bottom: 0; padding: 10px 16px; font-size: 14px; color: #888;
         display: flex; justify-content: space-between; background: #0c0c0c; }
  #track { position: fixed; left: 0; bottom: 38px; height: 3px; background: #ff6a00; transition: width .2s; }
  body.mirror #stage { transform: scaleX(-1); }
  #error { color: #ff7a7a; font-size: 20px; white-space: pre-wrap; }
</style>
</head>
<body>
<div id="stage"><div id="now">Loading…</div><div id="next"></div></div>
<div id="track"></div>
<div id="bar"><span id="where"></span><span>Space / tap: next · ← back · + − size · M mirror</span></div>
<script>
let lines = [], i = 0, size = 7;
const now = document.getElementById('now'), next = document.getElementById('next');
function show() {
  if (!lines.length) return;
  now.textContent = lines[i];
  next.textContent = lines[i + 1] || '';
  document.getElementById('where').textContent = 'Line ' + (i + 1) + ' of ' + lines.length;
  document.getElementById('track').style.width = ((i + 1) / lines.length * 100) + '%';
}
function go(step) { i = Math.max(0, Math.min(lines.length - 1, i + step)); show(); }
fetch('/lines').then(async r => {
  const body = await r.text();
  if (!r.ok) { now.innerHTML = '<div id="error"></div>'; document.getElementById('error').textContent = body; return; }
  lines = JSON.parse(body).lines; show();
});
document.addEventListener('keydown', e => {
  if ([' ', 'ArrowRight', 'ArrowDown', 'PageDown', 'Enter'].includes(e.key)) { e.preventDefault(); go(1); }
  else if (['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); go(-1); }
  else if (e.key === '+' || e.key === '=') { size = Math.min(16, size + 1); document.body.style.setProperty('--size', size + 'vmin'); }
  else if (e.key === '-') { size = Math.max(3, size - 1); document.body.style.setProperty('--size', size + 'vmin'); }
  else if (e.key === 'm' || e.key === 'M') { document.body.classList.toggle('mirror'); }
});
document.addEventListener('click', e => go(e.clientX < innerWidth / 4 ? -1 : 1));
</script>
</body>
</html>
"""


def page_html() -> str:
    return PAGE


def lan_address() -> str | None:
    """This machine's address on the local network. The UDP connect sends no packet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("192.0.2.1", 9))
            return probe.getsockname()[0]
    except OSError:
        return None


def _recorder_html(script_path: Path) -> str:
    try:
        language = script.load_script(script_path).get("language", "en")
    except ValueError:  # the page itself shows the problem, from /lines
        language = "en"
    script_id = hashlib.sha256(str(script_path.resolve()).encode("utf-8")).hexdigest()[:16]
    return recorder_page.page_html(language, script_id)


def _handler(script_path: Path, record: bool = False):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status, kind, body: str):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if record and self.path.partition("?")[0] == "/":
                return self._send(HTTPStatus.OK, "text/html", _recorder_html(script_path))
            if self.path == "/":
                return self._send(HTTPStatus.OK, "text/html", page_html())
            if self.path == "/lines":
                try:
                    lines = script.spoken_lines(script.load_script(script_path))
                except ValueError as exc:  # PlanError: show the problem on the page
                    return self._send(HTTPStatus.INTERNAL_SERVER_ERROR, "text/plain", str(exc))
                return self._send(HTTPStatus.OK, "application/json", json.dumps({"lines": lines}, ensure_ascii=False))
            return self._send(HTTPStatus.NOT_FOUND, "text/plain", "Not found")

        def _refuse(self):
            self._send(HTTPStatus.METHOD_NOT_ALLOWED, "text/plain", "This teleprompter is read-only.")

        do_POST = do_PUT = do_DELETE = do_PATCH = _refuse

        def log_message(self, *args):
            pass

    return Handler


class _Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        # HTTPServer.server_bind looks up the full host name, which can stall for 30+ seconds
        # on a Mac whose DNS doesn't answer for it. The teleprompter never uses the name.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def host_for(lan: bool) -> str:
    return "0.0.0.0" if lan else "127.0.0.1"


def make_server(script_path: Path, lan: bool = False, port: int = 8765, record: bool = False) -> ThreadingHTTPServer:
    server = _Server((host_for(lan), port), _handler(Path(script_path), record))
    return server
