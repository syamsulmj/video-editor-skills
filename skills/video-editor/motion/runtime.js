// Deterministic motion runtime. The page never animates by itself: the renderer calls setT(seconds)
// for every frame, so any frame can be drawn on its own and in any order.
const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lerp = (a, b, x) => a + (b - a) * x;
const easeOut = x => 1 - Math.pow(1 - cl(x), 3);
const easeIn = x => Math.pow(cl(x), 2);
const back = (x, c = 1.9) => { x = cl(x); return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
const spring = x => { x = cl(x); return x >= 1 ? 1 : 1 - Math.exp(-7 * x) * Math.cos(13 * x); };
const sm = (a, b, t) => cl((t - a) / (b - a));
window.MOTION = { cl, lerp, easeOut, easeIn, back, spring };

const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const num = (v, d = 0) => (v === undefined || v === '' ? d : +v);

// ---- scenes and their animated items --------------------------------------------------------------
const scenes = $$('.sc').map(el => ({
  el, t0: +el.dataset.t0, t1: +el.dataset.t1, tr: el.dataset.tr || 'punch',
  items: $$('[data-in]', el).filter(e => e.dataset.in !== 'stack').map(e => ({
    e, at: num(e.dataset.at), out: e.dataset.out === undefined ? null : +e.dataset.out,
    kind: e.dataset.in, dur: num(e.dataset.dur, 0.45), rot: num(e.dataset.rot),
    text: e.dataset.in === 'type' ? e.textContent : null,
    count: e.dataset.count === undefined ? null : +e.dataset.count,
  })),
  stacks: $$('.stackbox', el).map(box => ({
    step: num(box.dataset.step, 82), max: num(box.dataset.max, 3), y0: num(box.dataset.y, 0),
    list: $$('[data-in="stack"]', box).map(e => ({ e, at: num(e.dataset.at) })),
  })),
  kb: $$('.kb', el),
  flips: $$('[data-flip]', el),
  draws: $$('[data-draw]', el),
  typing: $$('[data-typing]', el),
  swaps: $$('[data-swap]', el),
  tilts: $$('[data-tilt]', el),
  picks: $$('[data-pick]', el),
  pans: $$('[data-pan]', el).filter(e => e.dataset.pan),
}));

// ---- caption groups: one span per word, a fixed gap from CSS margins (never from text spaces) -----
const capsRoot = document.getElementById('caps');
const groups = (TL.caps || []).map(g => {
  const div = document.createElement('div');
  div.className = 'cg' + (g.light ? ' lt' : '');
  div.style.top = (g.y || 670) + 'px';
  const spans = g.words.map(w => {
    const s = document.createElement('span');
    s.className = 'w' + (w.hl ? ' h' : '');
    s.textContent = w.w;
    div.appendChild(s);
    return { s, t: w.t, hl: w.hl };
  });
  capsRoot.appendChild(div);
  return { div, spans, t0: g.t0, t1: g.t1 };
});

// ---- the brand layer: logo and wordmark move across scenes ----------------------------------------
const logoEl = document.getElementById('bl');
const markEl = document.getElementById('bw');
const B = TL.brand || null;
let LW = 0, LH = 0, MW = 0, MH = 0;
function measure() {
  if (!B) return;
  LW = logoEl.offsetWidth; LH = logoEl.offsetHeight; MW = markEl.offsetWidth; MH = markEl.offsetHeight;
}
function brandAt(t) {
  const off = { lo: 0, mo: 0, lx: 270, ly: 300, ls: 1, mx: 270, my: 470, ms: 1 };
  if (!B || t < B.reveal) return off;
  for (const [a, b] of B.hides) if (t >= a && t < b) return off;
  const dockS = Math.min(1, 74 / (LH || 74)), dockMs = 0.5;
  const dock = { lo: 1, mo: 1, lx: 22 + LW * dockS / 2, ly: 108, ls: dockS, mx: 22 + LW * dockS + 14 + MW * dockMs / 2, my: 108, ms: dockMs };
  if (B.end !== null && t >= B.end) {
    const endS = Math.min(1.2, 250 / (LH || 250));
    const k = easeOut(sm(B.end, B.end + 0.5, t)), sp = sm(B.end, B.end + 0.4, t);
    return { lo: 1, mo: 1, lx: 270, ly: lerp(300, 236, k), ls: lerp(1, endS, k) * (1 + 0.5 * (1 - back(sp, 1.3))),
             mx: 270, my: 236 + LH * endS / 2 + 58, ms: lerp(1.6, 0.82, back(sp, 1.3)) };
  }
  if (B.hides.some(h => h[1] <= t)) return dock;
  const sp = sm(B.reveal, B.reveal + 0.4, t), mv = easeOut(sm(B.dock, B.dock + 0.35, t));
  const slam = 1 + 1.4 * (1 - back(sp, 1.3));
  const ms0 = 1 + 1.2 * (1 - back(sm(B.reveal + 0.05, B.reveal + 0.45, t), 1.3));
  return { lo: 1, mo: sp > 0.1 ? 1 : 0, lx: lerp(270, dock.lx, mv), ly: lerp(300, dock.ly, mv), ls: lerp(slam, dock.ls, mv),
           mx: lerp(270, dock.mx, mv), my: lerp(300 + LH / 2 + 62, dock.my, mv), ms: lerp(ms0, dockMs, mv) };
}

// ---- one animated item ----------------------------------------------------------------------------
function animate(it, local) {
  const t = local - it.at, e = it.e;
  if (t < 0) { e.style.opacity = 0; return; }
  const k = cl(t / it.dur);
  let o = 1, tx = 0, ty = 0, sc = 1, ry = 0, sx = 1;
  switch (it.kind) {
    case 'pop': sc = lerp(0.5, 1, back(k, 2.4)); o = cl(t / 0.08); break;
    case 'rise': ty = lerp(40, 0, easeOut(k)); o = cl(t / 0.12); break;
    case 'drop': ty = lerp(-120, 0, back(k, 1.5)); o = cl(t / 0.06); break;
    case 'slide-l': tx = lerp(-340, 0, spring(k)); o = cl(t / 0.08); break;
    case 'slide-r': tx = lerp(340, 0, spring(k)); o = cl(t / 0.08); break;
    case 'left': tx = lerp(-60, 0, easeOut(k)); o = cl(t / 0.1); break;
    case 'right': tx = lerp(60, 0, easeOut(k)); o = cl(t / 0.1); break;
    case 'flip': ry = lerp(90, 0, back(k, 1.2)); o = k > 0 ? 1 : 0; break;
    case 'zoom': sc = lerp(1.5, 1, easeOut(k)); o = cl(t / 0.12); break;
    case 'ring': sc = lerp(0.3, 4.3, easeOut(k)); o = 1 - k; break;
    case 'fade': o = k; break;
    case 'panel': ty = lerp(480, 0, easeOut(k)); break;      // explain split: the bottom half slides up
    case 'cover': sc = lerp(1.04, 1, easeOut(k)); o = k; break;   // explain cutaway: fills the frame
    case 'grow': sx = easeOut(k); break;                      // a line drawn left to right
    case 'type': e.textContent = it.text.slice(0, Math.ceil(it.text.length * k)); break;
    default: break;   // cut and count: shown at once
  }
  if (it.count !== null) {
    const from = num(e.dataset.from), dec = num(e.dataset.dec), v = lerp(from, it.count, easeOut(cl(t / (it.dur || 1))));
    (e.querySelector('.num') || e).textContent = (e.dataset.prefix || '') + v.toFixed(dec) + (e.dataset.suffix || '');
  }
  if (e.dataset.float) ty += Math.sin(local * 2.2 + num(e.dataset.float)) * 5;
  if (it.out !== null && local > it.out) {
    if (it.kind === 'panel') ty += 480 * easeIn(cl((local - it.out) / 0.3));   // slides back down
    else {
      const x = cl((local - it.out) / 0.2);
      o *= 1 - easeIn(x); sc *= lerp(1, 0.9, easeIn(x)); ty -= 14 * easeIn(x);
    }
  }
  e.style.opacity = o;
  e.style.transform = `translate(${tx}px,${ty}px) rotate(${it.rot}deg) rotateY(${ry}deg) scale(${sc})` + (sx === 1 ? '' : ` scaleX(${sx})`);
}

// ---- notification stack: newer banners push older ones down, so they never overlap ----------------
function drawStack(box, local) {
  box.list.forEach((it, i) => {
    const e = it.e;
    if (local < it.at) { e.style.opacity = 0; return; }
    let r = 0;
    for (let j = i + 1; j < box.list.length; j++) if (box.list[j].at <= local) r += easeOut((local - box.list[j].at) / 0.28);
    const p = cl((local - it.at) / 0.28);
    // position eases without overshoot (so neighbours never overlap); only the size springs
    e.style.opacity = cl(box.max - r) * Math.min(1, p * 4);
    e.style.transform = `translateY(${box.y0 + r * box.step - (1 - easeOut(p)) * 80}px) scale(${(0.75 + 0.25 * back(p, 1.8)) * Math.pow(0.96, r)})`;
  });
}

const stage = document.getElementById('stage');
const flash = document.getElementById('flash');
const glow = document.getElementById('glow');
let measured = false;
window.setT = function (t) {
  if (!measured) { measure(); measured = true; }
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
    for (const box of cur.stacks) drawStack(box, local);
    for (const k of cur.kb) {
      const a = num(k.dataset.g0, cur.t0), z = num(k.dataset.g1, cur.t1), p = sm(a, z, t);
      k.style.transform = `scale(${lerp(1.06, 1.3, p)}) translate(${-10 * p}px,${-14 * p}px)`;
    }
    for (const f of cur.flips) f.style.transform = `rotateY(${180 * back(cl((local - num(f.dataset.flip)) / 0.3), 1.4)}deg)`;
    for (const d of cur.draws) {
      const [a, len] = d.dataset.draw.split(',').map(Number);
      d.setAttribute('stroke-dashoffset', 30 * (1 - easeOut(cl((local - a) / (len || 0.3)))));
    }
    for (const m of cur.typing) {
      const a = num(m.dataset.at), dur = num(m.dataset.typing);
      m.classList.toggle('is-typing', local >= a && local < a + dur);
    }
    for (const s of cur.swaps) {   // text that changes at set times: data-swap="0:12:00|1.5:12:07"
      let label = '';
      for (const part of s.dataset.swap.split('|')) { const [a, ...rest] = part.split(':'); if (local >= +a) label = rest.join(':'); }
      if (s.textContent !== label) s.textContent = label;
    }
    for (const p of cur.pans) {   // a tall screenshot scrolls inside its frame: data-pan="start,duration"
      const [a, d] = p.dataset.pan.split(',').map(Number), q = cl((local - a) / d);
      const ease = q < 0.5 ? 2 * q * q : 1 - Math.pow(-2 * q + 2, 2) / 2;
      p.style.transform = `translateY(${-ease * Math.max(0, p.offsetHeight - p.parentElement.offsetHeight)}px)`;
    }
    for (const p of cur.picks) p.classList.toggle('pick', local >= num(p.dataset.pick));
    for (const tl of cur.tilts) {
      const [ry, rx, rz, sw] = tl.dataset.tilt.split(',').map(Number);
      tl.style.transform = `rotateY(${ry + (sw || 0) * Math.sin(local * 2)}deg) rotateX(${rx}deg) rotateZ(${rz}deg)`;
    }
    if (cur.tr === 'punch') zoom = lerp(1.06, 1, easeOut(cl(local / 0.28)));
    if (cur.tr === 'whip') dx = lerp(540, 0, easeOut(cl(local / 0.22)));
  }
  let beat = 1;
  for (const b of TL.beats || []) if (t >= b) beat = 1 + 0.04 * Math.exp(-(t - b) / 0.13);
  zoom *= beat;
  for (const [ts, amp] of TL.shakes || []) {
    const d = t - ts;
    if (d >= 0 && d < 0.5) {
      const f = Math.exp(-d * 10) * amp;
      dx += Math.sin(d * 90 + ts) * f; dy += Math.cos(d * 75 + ts * 2) * f * 0.7;
    }
  }
  stage.style.transform = `translate(${dx}px,${dy}px) scale(${zoom})`;
  if (glow) {   // the dark build before the reveal
    const bd = TL.build;
    if (bd && t >= bd[0] && t < bd[1]) {
      const q = sm(bd[0], bd[1], t);
      glow.style.opacity = 0.3 + 0.7 * q;
      glow.style.transform = `scale(${0.2 + 1.5 * q * q + 0.1 * Math.sin(t * 30) * q})`;
    } else glow.style.opacity = 0;
  }
  if (B) {
    const s = brandAt(t);
    logoEl.style.opacity = s.lo; markEl.style.opacity = s.mo;
    logoEl.style.transform = `translate(${s.lx - LW / 2}px,${s.ly - LH / 2}px) scale(${s.ls})`;
    markEl.style.transform = `translate(${s.mx - MW / 2}px,${s.my - MH / 2}px) scale(${s.ms})`;
    const hat = logoEl.querySelector('#hat');
    if (hat) {
      let hk = 0;
      for (const h0 of B.tips) if (t >= h0 && t < h0 + 0.5) hk = Math.sin(Math.PI * sm(h0, h0 + 0.5, t));
      const bb = hat.getBBox();
      hat.setAttribute('transform', `translate(${-bb.width * 0.05 * hk},${-bb.height * 0.3 * hk}) rotate(${-16 * hk} ${bb.x + bb.width / 2} ${bb.y + bb.height})`);
    }
  }
  let fl = 0;
  for (const [a, b, col, al] of TL.flashes || []) {
    if (t >= a && t < b) { flash.style.background = col; fl = Math.max(fl, al * (1 - (t - a) / (b - a))); }
  }
  flash.style.opacity = fl;
  for (const g of groups) {
    const on = t >= g.t0 && t < g.t1;
    g.div.style.display = on ? 'block' : 'none';
    if (!on) continue;
    g.div.style.opacity = cl((g.t1 - t) / 0.1);
    for (const w of g.spans) {
      const d = t - w.t;
      if (d < 0) { w.s.style.display = 'none'; continue; }   // unspoken words take no room, so the line stays centred
      w.s.style.display = 'inline-block';
      const p = cl(d / 0.2);
      let sc = 0.55 + 0.45 * back(p, 2.4);
      if (w.hl) sc *= 1 + 0.14 * Math.sin(Math.PI * cl(d / 0.22));
      w.s.style.opacity = Math.min(1, p * 4);
      w.s.style.transform = `scale(${sc})`;
    }
  }
};
setT(0);
