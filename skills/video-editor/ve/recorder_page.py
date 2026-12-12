"""The recording teleprompter: front camera full screen, the script over the top, takes kept on the phone until sent."""
import json

LABELS = {
    "en": {"open": "Open camera", "https": "Camera needs HTTPS", "blocked": "Camera blocked", "record": "Record",
           "stop": "Stop", "again": "Again", "next": "Next", "done": "Done", "pause": "Pause", "resume": "Resume",
           "speed": "Speed", "size": "Size", "line": "Line", "whole": "Whole", "sent": "sent", "waiting": "left",
           "takes": "takes", "failed": "Recording failed", "unsaved": "Not saved. Keep this page open",
           "edit": "Edit", "save": "Save", "cancel": "Cancel", "rows": "One line per row. The first row is the opening hook.",
           "notSaved": "Script not saved"},
    "ms": {"open": "Buka kamera", "https": "Kamera perlu HTTPS", "blocked": "Kamera disekat", "record": "Rakam",
           "stop": "Henti", "again": "Lagi", "next": "Seterusnya", "done": "Siap", "pause": "Jeda", "resume": "Sambung",
           "speed": "Laju", "size": "Saiz", "line": "Baris", "whole": "Penuh", "sent": "dihantar", "waiting": "belum",
           "takes": "take", "failed": "Rakaman gagal", "unsaved": "Belum disimpan. Jangan tutup",
           "edit": "Ubah", "save": "Simpan", "cancel": "Batal", "rows": "Satu baris satu ayat. Baris pertama ialah pembuka.",
           "notSaved": "Skrip tidak disimpan"},
}

PAGE = r"""<!DOCTYPE html>
<html lang="__LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes">
<title>Teleprompter</title>
<style>
  :root { --font: 28px; --top: env(safe-area-inset-top, 0px); --bottom: env(safe-area-inset-bottom, 0px); }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body { margin: 0; height: 100%; overflow: hidden; background: #000; color: #fff;
               font-family: -apple-system, system-ui, sans-serif; user-select: none; -webkit-user-select: none; }
  [hidden] { display: none !important; }
  #cam { position: fixed; inset: 0; width: 100%; height: 100%; object-fit: cover; transform: scaleX(-1); }
  #shade { position: fixed; left: 0; right: 0; top: 0; height: 56%; pointer-events: none;
           background: linear-gradient(#000d 0%, #000a 70%, #0000 100%); }
  #prompt { position: fixed; left: 0; right: 0; top: calc(var(--top) + 64px); height: calc(45% - var(--top) - 64px);
            overflow: hidden; padding: 0 22px; text-align: center; text-shadow: 0 1px 3px #000; font-weight: 700; line-height: 1.3; }
  #now { font-size: var(--font); }
  #next { font-size: calc(var(--font) * .65); opacity: .4; margin-top: .9em; }
  #whole { position: absolute; inset: 0; overflow: hidden; padding: 0 22px; font-size: var(--font);
           -webkit-mask-image: linear-gradient(#000 0%, #000 75%, #0000 100%); mask-image: linear-gradient(#000 0%, #000 75%, #0000 100%); }
  #whole p { margin: 0 0 .7em; opacity: .45; }
  #whole p.now { opacity: 1; }
  #whole::after { content: ""; display: block; height: 60vh; }
  button { font: inherit; font-size: 15px; font-weight: 600; color: #fff; border: 0; border-radius: 22px; min-width: 44px;
           height: 44px; padding: 0 14px; background: #0009; backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); }
  #top { position: fixed; top: calc(var(--top) + 10px); left: 10px; right: 10px; display: flex; justify-content: space-between;
         align-items: center; gap: 6px; }
  .chip { display: flex; align-items: center; height: 44px; padding: 0 12px; border-radius: 22px; background: #0009;
          font-size: 13px; white-space: nowrap; font-variant-numeric: tabular-nums; }
  #timer.rec { background: #e53935cc; }
  #panel { position: fixed; left: 10px; right: 10px; bottom: calc(var(--bottom) + 12px); display: flex; flex-direction: column; gap: 10px; }
  #dots { display: flex; gap: 8px; overflow-x: auto; scrollbar-width: none; }
  #dots button { flex: none; width: 44px; padding: 0; font-size: 13px; line-height: 1.1; }
  #dots button.done { background: #2e7d32cc; }
  #dots button.now { box-shadow: inset 0 0 0 2px #fff; }
  .slider { display: flex; align-items: center; gap: 10px; height: 44px; padding: 0 14px; border-radius: 22px; background: #0009; font-size: 13px; }
  .slider span { width: 44px; }
  input[type=range] { flex: 1; min-width: 0; height: 44px; accent-color: #f26b1d; }
  #controls { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 12px; }
  #left { justify-self: start; }
  #right { justify-self: end; }
  #rec { width: 76px; height: 76px; border-radius: 50%; background: #fff; padding: 0; display: grid; place-items: center; }
  #rec span { width: 60px; height: 60px; border-radius: 50%; background: #e53935; transition: all .2s; }
  #rec.on span { width: 28px; height: 28px; border-radius: 6px; }
  #rec:disabled { opacity: .5; }
  #toast { position: fixed; left: 50%; top: 52%; transform: translateX(-50%); max-width: 90vw; background: #000c;
           padding: 12px 18px; border-radius: 22px; font-weight: 600; text-align: center; }
  #edit { width: 44px; padding: 0; font-size: 13px; }
  #editor { position: fixed; inset: 0; display: flex; flex-direction: column; gap: 10px; background: #000;
            padding: calc(var(--top) + 10px) 10px calc(var(--bottom) + 12px); }
  #editor header { display: flex; justify-content: space-between; }
  #editor button { background: #333; }
  #editor #save { background: #f26b1d; }
  #editor p { margin: 0; font-size: 13px; opacity: .7; }
  #editor #problem { color: #ff7a7a; opacity: 1; white-space: pre-wrap; max-height: 30%; overflow: auto; }
  #text { flex: 1; min-height: 0; width: 100%; resize: none; font: inherit; font-size: 18px; line-height: 1.5; color: #fff;
          background: #141414; border: 0; border-radius: 12px; padding: 12px; user-select: text; -webkit-user-select: text; }
  #start { position: fixed; inset: 0; display: grid; place-items: center; background: #000; }
  #start button { background: #f26b1d; height: 52px; padding: 0 28px; font-size: 17px; border-radius: 26px; }
</style>
</head>
<body>
<video id="cam" playsinline muted autoplay></video>
<div id="shade"></div>
<div id="prompt">
  <div id="single"><div id="now"></div><div id="next"></div></div>
  <div id="whole" hidden></div>
</div>
<div id="top">
  <button id="mode"></button>
  <div class="chip" id="timer">0:00</div>
  <div class="chip" id="sent"></div>
  <button id="edit" data-t="edit"></button>
  <button id="done"></button>
</div>
<div id="panel">
  <div id="dots"></div>
  <div class="slider" id="speedRow" hidden><span data-t="speed"></span><input id="speed" type="range" min="80" max="220" step="5" value="130"></div>
  <div class="slider"><span data-t="size"></span><input id="size" type="range" min="20" max="44" value="28"></div>
  <div id="controls">
    <div id="left"><button id="again" data-t="again" hidden></button></div>
    <button id="rec" disabled><span></span></button>
    <div id="right"><button id="nextLine" data-t="next"></button><button id="pause" hidden></button></div>
  </div>
</div>
<div id="toast" hidden></div>
<div id="editor" hidden>
  <header><button id="cancel" data-t="cancel"></button><button id="save" data-t="save"></button></header>
  <p data-t="rows"></p>
  <p id="problem" role="alert" hidden></p>
  <textarea id="text" spellcheck="false" autocapitalize="sentences"></textarea>
</div>
<div id="start"><button id="go"></button></div>
<script>
const CONFIG = __CONFIG__;
const T = CONFIG.labels;
const params = new URLSearchParams(location.search);
const linesUrl = params.get('lines') || 'lines';
const uploadBase = params.get('upload') || '';
const endpoint = name => uploadBase ? uploadBase.replace(/\/?$/, '/') + name : name;
const SID = [CONFIG.id, linesUrl, uploadBase].join('|');
const $ = id => document.getElementById(id);

let lines = [], index = 0, mode = CONFIG.mode;
let stream = null, mime = '', recorder = null, saving = false, startedAt = 0, tick = 0;
let queue = [], sent = 0, pumping = false, retryTimer = 0, doneWanted = false, toastTimer = 0;
let paused = false, position = 0, lastFrame = 0;
let counts = {};
try { counts = JSON.parse(localStorage.getItem('takes|' + SID)) || {}; } catch (e) {}

const recording = () => !!recorder && recorder.state === 'recording';
const busy = () => recording() || saving;

function toast(text, keep) {
  clearTimeout(toastTimer);
  $('toast').textContent = text;
  $('toast').hidden = !text;
  if (text && !keep) toastTimer = setTimeout(() => { $('toast').hidden = true; }, 3000);
}

function render() {
  const whole = mode === 'whole';
  $('single').hidden = whole;
  $('whole').hidden = !whole;
  $('dots').hidden = whole;
  $('speedRow').hidden = !whole;
  $('pause').hidden = !whole;
  $('nextLine').hidden = whole || busy() || index >= lines.length - 1;
  $('again').hidden = whole || busy() || !counts[index + 1];
  $('mode').textContent = whole ? T.whole : T.line;
  $('mode').disabled = busy();
  $('done').textContent = T.done;
  $('done').disabled = busy();
  $('edit').hidden = busy();
  $('edit').disabled = !lines.length;
  $('pause').textContent = paused ? T.resume : T.pause;
  $('rec').classList.toggle('on', recording());
  $('rec').disabled = !stream || !lines.length || saving;
  $('rec').setAttribute('aria-label', recording() ? T.stop : T.record);
  $('now').textContent = lines[index] || '';
  $('next').textContent = lines[index + 1] || '';
  $('sent').textContent = T.sent + ' ' + sent + (queue.length ? ' · ' + T.waiting + ' ' + queue.length : '');
  [...$('dots').children].forEach((dot, i) => {
    const n = counts[i + 1] || 0;
    dot.textContent = n ? '✓' + n : String(i + 1);
    dot.setAttribute('aria-label', T.line + ' ' + (i + 1) + (n ? ', ' + n + ' ' + T.takes : ''));
    dot.classList.toggle('done', n > 0);
    dot.classList.toggle('now', i === index);
    dot.disabled = busy();
  });
}

function goTo(i) {
  if (busy()) return;
  index = Math.max(0, Math.min(lines.length - 1, i));
  render();
  const dot = $('dots').children[index];
  if (dot) $('dots').scrollLeft = dot.offsetLeft - $('dots').clientWidth / 2;
}

// ---- takes: kept in IndexedDB until the server confirms them -----------------------------------

const database = new Promise(resolve => {
  try {
    const open = indexedDB.open('ve-takes', 1);
    open.onupgradeneeded = () => open.result.createObjectStore('takes', { keyPath: 'id', autoIncrement: true });
    open.onsuccess = () => resolve(open.result);
    open.onerror = () => resolve(null);
  } catch (e) { resolve(null); }
});

async function store(access, action) {
  const db = await database;
  if (!db) throw new Error('no storage');
  return new Promise((resolve, reject) => {
    const tx = db.transaction('takes', access);
    const request = action(tx.objectStore('takes'));
    tx.oncomplete = () => resolve(request.result);
    tx.onerror = tx.onabort = () => reject(tx.error);
  });
}

async function save(line, blob) {
  const take = (counts[line] || 0) + 1;
  counts[line] = take;
  try { localStorage.setItem('takes|' + SID, JSON.stringify(counts)); } catch (e) {}
  const record = { sid: SID, line, take, blob };
  try { record.id = await store('readwrite', s => s.add(record)); }
  catch (e) { toast(T.unsaved, true); }
  queue.push(record);
}

async function send(record) {
  const url = endpoint('take') + '?line=' + record.line + '&take=' + record.take;
  const response = await fetch(url, { method: 'POST', headers: { 'Content-Type': record.blob.type }, body: record.blob });
  const body = response.ok ? await response.json() : null;
  if (body && body.ok) return body;
  const error = new Error('refused');
  error.permanent = response.status >= 400 && response.status < 500;
  throw error;
}

async function pump() {
  if (pumping) return;
  pumping = true;
  clearTimeout(retryTimer);
  let record;
  while ((record = queue.find(r => !r.refused))) {
    try {
      const body = await send(record);
      if (record.id !== undefined) await store('readwrite', s => s.delete(record.id)).catch(() => {});
      queue.splice(queue.indexOf(record), 1);
      sent += 1;
      if (body.take > (counts[record.line] || 0)) counts[record.line] = body.take;
    } catch (e) {
      if (e.permanent) record.refused = true;
      else { retryTimer = setTimeout(pump, 5000); break; }
    }
    render();
  }
  pumping = false;
  render();
  if (doneWanted && !queue.length) finish();
}

async function resume() {
  const saved = await store('readonly', s => s.getAll()).catch(() => []);
  queue = saved.filter(r => r.sid === SID).concat(queue);
  for (const r of queue) counts[r.line] = Math.max(counts[r.line] || 0, r.take);
  render();
  pump();
}

async function finish() {
  doneWanted = false;
  try {
    const response = await fetch(endpoint('done'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    const body = await response.json();
    if (!response.ok || !body.ok) throw new Error('refused');
    toast('✓ ' + body.takes + ' ' + T.takes, true);
  } catch (e) { toast(T.done + ' ✗'); }
}

// ---- camera and recording ----------------------------------------------------------------------

function pickMime() {
  for (const m of ['video/mp4;codecs=avc1.640028,mp4a.40.2', 'video/mp4;codecs=avc1,mp4a', 'video/mp4', 'video/webm;codecs=vp9,opus', 'video/webm'])
    if (window.MediaRecorder && MediaRecorder.isTypeSupported(m)) return m;
  return '';
}

async function openCamera() {
  stream = await navigator.mediaDevices.getUserMedia({
    video: { facingMode: 'user', width: { ideal: 1920 }, height: { ideal: 1080 }, frameRate: { ideal: 30 } },
    audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false }
  });
  $('cam').srcObject = stream;
  mime = pickMime();
}

function start() {
  if (busy() || !stream || !lines.length) return;
  const line = mode === 'line' ? index + 1 : 0;
  const chunks = [];
  toast('');
  try {
    recorder = new MediaRecorder(stream, { mimeType: mime || undefined, videoBitsPerSecond: 10000000, audioBitsPerSecond: 160000 });
    recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = async () => {
      saving = true;
      clearInterval(tick);
      $('timer').classList.remove('rec');
      render();
      const type = (recorder.mimeType || mime || 'video/mp4').split(';')[0];
      const blob = new Blob(chunks, { type });
      if (blob.size) await save(line, blob); else toast(T.failed);
      saving = false;
      render();
      pump();
    };
    recorder.start(1000);
  } catch (e) { toast(T.failed); return; }
  startedAt = Date.now();
  $('timer').textContent = '0:00';
  $('timer').classList.add('rec');
  tick = setInterval(() => {
    const s = Math.floor((Date.now() - startedAt) / 1000);
    $('timer').textContent = Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }, 250);
  if (mode === 'whole') { rewind(); paused = false; lastFrame = 0; requestAnimationFrame(scroll); }
  render();
}

function stop() { if (recording()) recorder.stop(); }

// ---- whole mode scrolling ----------------------------------------------------------------------

// The line being read sits a quarter of the way down, near the lens. Scrolling waits until the reader gets there.
const readingPoint = () => $('whole').clientHeight * 0.25;

// Pixels a second that read the whole script at the speed slider's words a minute, at any text size.
function pace() {
  const p = $('whole').children;
  if (!p.length) return 0;
  const height = p[p.length - 1].offsetTop + p[p.length - 1].offsetHeight - p[0].offsetTop;
  const words = lines.join(' ').split(/\s+/).length;
  return height / words * Number($('speed').value) / 60;
}

function highlight() {
  const at = Math.max(0, position + readingPoint());
  const passed = [...$('whole').children].filter(p => p.offsetTop <= at);
  [...$('whole').children].forEach(p => p.classList.toggle('now', p === passed[passed.length - 1]));
}

function rewind() { position = -readingPoint(); $('whole').scrollTop = 0; highlight(); }

function scroll(time) {
  if (!recording()) return;
  if (!paused && lastFrame) {
    position += (time - lastFrame) / 1000 * pace();
    $('whole').scrollTop = Math.max(0, position);
  }
  lastFrame = time;
  highlight();
  requestAnimationFrame(scroll);
}

// ---- editing the script ------------------------------------------------------------------------

function problem(text) {
  $('problem').textContent = text;
  $('problem').hidden = !text;
}

async function loadLines() {
  const response = await fetch(linesUrl);
  const body = await response.text();
  if (!response.ok) throw new Error(body);
  lines = JSON.parse(body).lines;
  index = 0;
  $('whole').textContent = '';
  $('dots').textContent = '';
  lines.forEach((text, i) => {
    const p = document.createElement('p');
    p.textContent = text;
    $('whole').appendChild(p);
    const dot = document.createElement('button');
    dot.onclick = () => goTo(i);
    $('dots').appendChild(dot);
  });
  $('dots').scrollLeft = 0;
  render();
  rewind();
}

async function saveScript() {
  // a take still on the phone is filed under its line number, so it has to arrive before the lines move
  const waiting = queue.filter(r => !r.refused).length;
  if (waiting) { problem(T.waiting + ' ' + waiting); pump(); return; }
  const before = lines;
  $('save').disabled = true;
  problem('');
  try {
    const response = await fetch(endpoint('script'), { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                                       body: JSON.stringify({ lines: $('text').value.split('\n') }) });
    if (!response.ok) throw new Error(await response.text());
    await loadLines();
    before.forEach((text, i) => { if (lines[i] !== text) delete counts[i + 1]; });  // that tick was for other words
    try { localStorage.setItem('takes|' + SID, JSON.stringify(counts)); } catch (e) {}
    $('editor').hidden = true;
    render();
  } catch (e) { problem(T.notSaved + '\n' + e.message); }
  $('save').disabled = false;
}

// ---- controls ----------------------------------------------------------------------------------

document.querySelectorAll('[data-t]').forEach(el => { el.textContent = T[el.dataset.t]; });
$('go').textContent = T.open;
$('go').onclick = async () => {
  if (!navigator.mediaDevices || !window.MediaRecorder) { $('go').textContent = T.https; return; }
  try { await openCamera(); $('start').remove(); render(); }
  catch (e) { $('go').textContent = T.blocked; }
};
$('rec').onclick = () => recording() ? stop() : start();
$('again').onclick = start;
$('nextLine').onclick = () => goTo(index + 1);
$('mode').onclick = () => { if (busy()) return; mode = mode === 'line' ? 'whole' : 'line'; paused = false; render(); rewind(); };
$('pause').onclick = () => { paused = !paused; render(); };
$('edit').onclick = () => { if (busy()) return; $('text').value = lines.join('\n\n'); problem(''); $('editor').hidden = false; };
$('cancel').onclick = () => { $('editor').hidden = true; };
$('save').onclick = saveScript;
$('whole').onclick = () => $('pause').onclick();
$('size').oninput = e => {
  const before = pace();
  document.documentElement.style.setProperty('--font', e.target.value + 'px');
  if (before && position > 0) { position *= pace() / before; $('whole').scrollTop = position; }  // keep the place
  highlight();
};
$('done').onclick = () => {
  if (busy()) return;
  doneWanted = true;
  queue.forEach(r => { r.refused = false; });
  if (queue.length) { toast(T.waiting + ' ' + queue.length); pump(); } else finish();
};
window.addEventListener('online', () => { queue.forEach(r => { r.refused = false; }); pump(); });
document.addEventListener('visibilitychange', async () => {
  if (document.hidden) { stop(); return; }
  if (stream && stream.getTracks().some(t => t.readyState === 'ended')) {
    try { await openCamera(); } catch (e) { toast(T.blocked, true); }
  }
});

loadLines().catch(error => toast(error.message, true));
render();
resume();
</script>
</body>
</html>
"""


def page_html(ui: str = "en", script_id: str = "") -> str:
    """The recorder with its buttons in `ui`, whatever the script's language. `script_id` keeps unsent takes with their script."""
    code = str(ui).split("-")[0].lower()
    code = code if code in LABELS else "en"
    config = json.dumps({"id": script_id, "mode": "whole", "labels": LABELS[code]}, ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.replace("__LANG__", code).replace("__CONFIG__", config)
