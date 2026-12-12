"""A local teleprompter: shows a script one line at a time, like a news anchor's prompter.

Read-only and local by default. The script is re-read on every request, so edits show on reload.
With record on, the page is the camera recorder and this computer may send it takes and edit the script
(see recorder_page).
"""
from datetime import datetime
import filecmp
import hashlib
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import socketserver
import tempfile
import threading
from urllib.parse import parse_qs

from . import recorder_page, script, takes

MAX_TAKE = 200 * 1024 * 1024
MAX_SCRIPT = 64 * 1024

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


def _recorder_html(script_path: Path, ui: str) -> str:
    script_id = hashlib.sha256(str(script_path.resolve()).encode("utf-8")).hexdigest()[:16]
    return recorder_page.page_html(ui, script_id)


def is_local(address: str) -> bool:
    """Only this computer may write. An HTTPS tunnel or proxy running here connects from here too."""
    return ipaddress.ip_address(address).is_loopback


def _number(query: dict, key: str) -> int | None:
    value = query.get(key, [""])[0]
    return int(value) if re.fullmatch(r"[0-9]{1,3}", value) else None


def _keep(part: Path, work: Path, line: int, take: int, extension: str) -> tuple[int, Path]:
    """Give a finished upload its name. A take already on disk is never replaced."""
    while True:
        existing = [takes.takes_dir(work) / takes.name(line, take, ext) for ext in takes.EXTENSIONS.values()]
        existing = [path for path in existing if path.exists()]
        if not existing:
            path = takes.takes_dir(work) / takes.name(line, take, extension)
            os.replace(part, path)
            return take, path
        for path in existing:
            if path.suffix == f".{extension}" and filecmp.cmp(part, path, shallow=False):  # sent twice
                part.unlink()
                return take, path
        take += 1


def _handler(script_path: Path, record: bool = False, work: Path | None = None, ui: str = "en"):
    naming = threading.Lock()
    editing = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        timeout = 120  # a phone that goes away mid-upload must not hold a thread for ever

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
                return self._send(HTTPStatus.OK, "text/html", _recorder_html(script_path, ui))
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

        def do_POST(self):
            path, _, query = self.path.partition("?")
            if work is None or path not in ("/take", "/done", "/script"):
                return self._refuse()
            length = self.headers.get("Content-Length", "")
            if not re.fullmatch(r"[0-9]{1,12}", length):
                return self._send(HTTPStatus.LENGTH_REQUIRED, "text/plain", "Content-Length is required.")
            length = int(length)
            if length > (MAX_SCRIPT if path == "/script" else MAX_TAKE):
                limit = "A script can be 64 KB" if path == "/script" else "A take can be 200 MB"
                return self._send(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "text/plain", f"{limit} at most.")
            if not is_local(self.client_address[0]):
                what = "Script changes" if path == "/script" else "Takes"
                return self._reject(length, HTTPStatus.FORBIDDEN, f"{what} are only accepted from this computer.")
            kind = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if path != "/take":
                if kind != "application/json":  # a web page elsewhere cannot send this without asking first
                    return self._reject(length, HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send application/json.")
                body = self.rfile.read(length)
                return self._done() if path == "/done" else self._script(body)
            self._take(length, kind, parse_qs(query))

        def _reject(self, length: int, status, message: str):
            while length > 0:  # read what is coming, so the browser gets the answer and not a reset
                chunk = self.rfile.read(min(length, 1 << 20))
                if not chunk:
                    break
                length -= len(chunk)
            self._send(status, "text/plain", message)

        def _take(self, length: int, kind: str, query: dict):
            if kind not in takes.EXTENSIONS:
                return self._reject(length, HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Send MP4, QuickTime or WebM video.")
            try:
                count = len(script.spoken_lines(script.load_script(script_path)))
            except ValueError as exc:
                return self._reject(length, HTTPStatus.INTERNAL_SERVER_ERROR, str(exc))
            line, take = _number(query, "line"), _number(query, "take")
            if line is None or line > count or not take:  # line 0 is a take of the whole script
                return self._reject(length, HTTPStatus.BAD_REQUEST, "No such line or take.")
            if not length:
                return self._send(HTTPStatus.BAD_REQUEST, "text/plain", "The take is empty.")
            takes.takes_dir(work).mkdir(parents=True, exist_ok=True)
            handle, part = tempfile.mkstemp(suffix=".part", dir=takes.takes_dir(work))
            part = Path(part)
            try:
                with os.fdopen(handle, "wb") as out:
                    while length > 0:
                        chunk = self.rfile.read(min(length, 1 << 20))
                        if not chunk:
                            break
                        out.write(chunk)
                        length -= len(chunk)
                if length:  # delete the piece before answering
                    part.unlink()
                    return self._send(HTTPStatus.BAD_REQUEST, "text/plain", "The upload was cut off.")
                with naming:
                    take, path = _keep(part, work, line, take, takes.EXTENSIONS[kind])
            finally:
                part.unlink(missing_ok=True)
            self._send(HTTPStatus.OK, "application/json", json.dumps({"ok": True, "name": path.name, "take": take}))

        def _script(self, body: bytes):
            try:
                data = json.loads(body.decode("utf-8"))
                rows = data.get("lines") if isinstance(data, dict) else None
                if not isinstance(rows, list) or not all(isinstance(row, str) for row in rows):
                    raise ValueError('Send {"lines": ["...", "..."]}.')
                with editing:
                    script.rewrite(script_path, rows)
            except (ValueError, RecursionError) as exc:  # bad JSON, bad text or an invalid script
                return self._send(HTTPStatus.BAD_REQUEST, "text/plain", str(exc))
            except OSError as exc:
                return self._send(HTTPStatus.INTERNAL_SERVER_ERROR, "text/plain", f"Could not save the script: {exc}")
            self._send(HTTPStatus.OK, "application/json", json.dumps({"ok": True}))

        def _done(self):
            counts = {str(line): len(found) for line, found in takes.saved(work).items()}
            total = sum(counts.values())
            takes.takes_dir(work).mkdir(parents=True, exist_ok=True)
            summary = {"time": datetime.now().astimezone().isoformat(timespec="seconds"), "takes": total, "lines": counts}
            (takes.takes_dir(work) / "done.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            self._send(HTTPStatus.OK, "application/json", json.dumps({"ok": True, "takes": total}))

        do_PUT = do_DELETE = do_PATCH = _refuse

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


def make_server(script_path: Path, lan: bool = False, port: int = 8765, record: bool = False,
                work: Path | None = None, ui: str = "en") -> ThreadingHTTPServer:
    server = _Server((host_for(lan), port), _handler(Path(script_path), record, Path(work) if record and work else None, ui))
    return server
