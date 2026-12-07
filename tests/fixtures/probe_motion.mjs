// Usage: node probe_motion.mjs <page.html> <json>   where json = {"times":[...], "sel":"#caps .w" | ".banner"}
// Prints the on-screen boxes of every visible element that matches, at each time.
import { createRequire } from 'module';
import path from 'path';
import { pathToFileURL } from 'url';

const cache = process.env.VE_CACHE || path.join(process.env.HOME || '.', '.cache', 'video-editor');
let playwright;
for (const base of [process.env.VE_PLAYWRIGHT_PATH, path.join(cache, 'render'), process.cwd()].filter(Boolean)) {
  try { playwright = createRequire(path.join(base, 'x.js'))('playwright'); break; } catch (e) { /* next */ }
}
const [, , page, spec] = process.argv;
const { times, sel } = JSON.parse(spec);
const browser = await playwright.chromium.launch({ args: ['--no-sandbox'] });
const tab = await browser.newPage({ viewport: { width: 540, height: 960 } });
await tab.goto(pathToFileURL(page).href);
await tab.evaluate(() => document.fonts.ready);
const out = [];
for (const t of times) {
  await tab.evaluate(t => setT(t), t);
  out.push(await tab.evaluate(sel => Array.from(document.querySelectorAll(sel)).filter(e => {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    let p = e, hidden = false;
    while (p && p !== document.body) { const c = getComputedStyle(p); if (c.display === 'none' || +c.opacity < 0.5) hidden = true; p = p.parentElement; }
    return !hidden && r.width > 0 && s.visibility !== 'hidden';
  }).map(e => { const r = e.getBoundingClientRect(); return { text: e.textContent, l: r.left, r: r.right, t: r.top, b: r.bottom, fs: parseFloat(getComputedStyle(e).fontSize) }; }), sel));
}
console.log(JSON.stringify(out));
await browser.close();
