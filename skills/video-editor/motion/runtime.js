// Deterministic motion runtime. The page never animates by itself: the renderer calls setT(seconds)
// for every frame, so any frame can be drawn on its own and in any order.
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, x) => a + (b - a) * x;
const easeOut = x => 1 - Math.pow(1 - cl(x), 3);
const easeIn = x => Math.pow(cl(x), 2);
const back = (x, c = 1.9) => { x = cl(x); return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
const spring = x => { x = cl(x); return x >= 1 ? 1 : 1 - Math.exp(-7 * x) * Math.cos(13 * x); };
window.MOTION = { cl, lerp, easeOut, easeIn, back, spring };

const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const scenes = $$('.sc').map(el => ({
  el, t0: +el.dataset.t0, t1: +el.dataset.t1, tr: el.dataset.tr || 'punch',
  items: $$('[data-in]', el).map(e => ({
    e, at: +(e.dataset.at || 0), out: e.dataset.out === undefined ? null : +e.dataset.out,
    kind: e.dataset.in, dur: +(e.dataset.dur || 0.45), rot: +(e.dataset.rot || 0),
    text: e.dataset.in === 'type' ? e.textContent : null, count: e.dataset.count === undefined ? null : +e.dataset.count,
  })),
  kb: $$('.kb', el),
}));

// Caption groups: real text nodes (a space between words), one span per word.
const capsRoot = document.getElementById('caps');
const groups = (TL.caps || []).map(g => {
  const div = document.createElement('div');
  div.className = 'cg' + (g.light ? ' lt' : '');
  div.style.top = (g.y || 640) + 'px';
  const spans = g.words.map((w, i) => {
    const s = document.createElement('span');
    s.className = 'w' + (w.hl ? ' h' : '');
    s.textContent = w.w;
    if (i) div.appendChild(document.createTextNode(' '));
    div.appendChild(s);
    return { s, t: w.t, hl: w.hl };
  });
  capsRoot.appendChild(div);
  return { div, spans, t0: g.t0, t1: g.t1 };
});

function animate(it, local) {
  const t = local - it.at, e = it.e;
  if (t < 0) { e.style.opacity = 0; return; }
  const k = cl(t / it.dur);
  let o = 1, tx = 0, ty = 0, sc = 1, ry = 0;
  switch (it.kind) {
    case 'pop': sc = lerp(0.55, 1, back(k)); o = cl(t / 0.08); break;
    case 'rise': ty = lerp(60, 0, spring(k)); o = cl(t / 0.12); break;
    case 'drop': ty = lerp(-220, 0, back(k, 1.3)); o = cl(t / 0.06); break;
    case 'slide-l': tx = lerp(-340, 0, spring(k)); o = cl(t / 0.08); break;
    case 'slide-r': tx = lerp(340, 0, spring(k)); o = cl(t / 0.08); break;
    case 'flip': ry = lerp(90, 0, back(k, 1.2)); o = k > 0 ? 1 : 0; break;
    case 'zoom': sc = lerp(1.5, 1, easeOut(k)); o = cl(t / 0.12); break;
    case 'fade': o = k; break;
    case 'type': e.textContent = it.text.slice(0, Math.ceil(it.text.length * k)); break;
    case 'count': break;
  }
  if (it.count !== null) (e.querySelector('.num') || e).textContent = Math.round(it.count * easeOut(cl(t / (it.dur || 1))));
  if (it.out !== null && local > it.out) {
    const x = cl((local - it.out) / 0.2);
    o *= 1 - easeIn(x); sc *= lerp(1, 0.9, easeIn(x)); ty -= 20 * easeIn(x);
  }
  e.style.opacity = o;
  e.style.transform = `translate(${tx}px,${ty}px) rotate(${it.rot}deg) rotateY(${ry}deg) scale(${sc})`;
}

const stage = document.getElementById('stage');
const flash = document.getElementById('flash');
window.setT = function (t) {
  let cur = null;
  for (const s of scenes) {
    const on = t >= s.t0 && t < s.t1;
    s.el.style.display = on ? 'block' : 'none';
    if (on) cur = s;
  }
  let dx = 0, dy = 0, zoom = 1;
  if (cur) {
    const local = t - cur.t0;
    for (const it of cur.items) animate(it, local);
    for (const k of cur.kb) k.style.transform = `scale(${lerp(1, 1.14, cl(local / (cur.t1 - cur.t0)))})`;
    const x = cl(local / 0.28);
    if (cur.tr === 'punch') zoom = lerp(1.1, 1, easeOut(x));
    if (cur.tr === 'whip') dx = lerp(540, 0, easeOut(cl(local / 0.22)));
  }
  for (const [ts, amp] of TL.shakes || []) {
    const d = t - ts;
    if (d >= 0 && d < 0.35) {
      const f = Math.exp(-d * 10) * amp;
      dx += Math.sin(d * 90) * f; dy += Math.cos(d * 75) * f * 0.7;
    }
  }
  stage.style.transform = `translate(${dx}px,${dy}px) scale(${zoom})`;
  let fl = 0;
  for (const [a, b, col, al] of TL.flashes || []) {
    if (t >= a && t < b) { flash.style.background = col; fl = Math.max(fl, al * (1 - (t - a) / (b - a))); }
  }
  flash.style.opacity = fl;
  for (const g of groups) {
    const on = t >= g.t0 && t < g.t1;
    g.div.style.display = on ? 'block' : 'none';
    if (!on) continue;
    const gl = cl((t - g.t0) / 0.1);
    g.div.style.opacity = Math.min(gl, 1 - cl((t - (g.t1 - 0.08)) / 0.08));
    for (const w of g.spans) {
      const d = t - w.t;
      let sc = 1, o = 1;
      if (d < 0) o = 0;
      else { sc = lerp(0.7, 1, back(d / 0.2)); if (w.hl && d < 0.22) sc *= 1 + 0.15 * Math.sin(Math.PI * d / 0.22); }
      w.s.style.opacity = o;
      w.s.style.transform = `scale(${sc})`;
    }
  }
};
setT(0);
