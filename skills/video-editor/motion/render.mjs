// Usage: node render.mjs frames <page.html> <outdir> <from> <to> <fps>
//        node render.mjs stills <page.html> <outdir> <t1,t2,...>
//        node render.mjs alpha <page.html> <outdir> <a-z,a-z,...> <fps>   (transparent PNG frames, only in those ranges)
// Draws one frame per setT(t) call, so output is identical on every run and any machine.
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';
import { pathToFileURL } from 'url';

const cache = process.env.VE_CACHE || path.join(process.env.HOME || process.env.USERPROFILE || '.', '.cache', 'video-editor');
let playwright;
for (const base of [process.env.VE_PLAYWRIGHT_PATH, path.join(cache, 'render'), process.cwd()].filter(Boolean)) {
  try { playwright = createRequire(path.join(base, 'x.js'))('playwright'); break; } catch (e) { /* try the next folder */ }
}
if (!playwright) { console.error('playwright is not installed. Run: ve motion setup'); process.exit(2); }

const [, , mode, page, out, a, b, fps] = process.argv;
const browser = await playwright.chromium.launch({ args: ['--disable-dev-shm-usage', '--no-sandbox'] });
const tab = await browser.newPage({ viewport: { width: 540, height: 960 }, deviceScaleFactor: 2 });
tab.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 3; });
await tab.goto(pathToFileURL(page).href);
await tab.evaluate(() => document.fonts.ready);
// every picture is decoded before the first frame, so none pops in late
await tab.evaluate(() => Promise.all(Array.from(document.images).map(i => i.decode().catch(() => {}))));
fs.mkdirSync(out, { recursive: true });
if (mode === 'stills') {
  for (const t of a.split(',').map(Number)) {
    await tab.evaluate(t => setT(t), t);
    await tab.screenshot({ path: path.join(out, `t${String(t).replace('.', '_')}.png`) });
  }
} else if (mode === 'alpha') {
  for (const range of a.split(',')) {
    const [first, last] = range.split('-').map(Number);
    for (let i = first; i < last; i++) {
      await tab.evaluate(t => setT(t), i / Number(b));
      await tab.screenshot({ path: path.join(out, `${String(i).padStart(5, '0')}.png`), omitBackground: true });
    }
  }
} else {
  for (let i = Number(a); i < Number(b); i++) {
    await tab.evaluate(t => setT(t), i / Number(fps));
    await tab.screenshot({ path: path.join(out, `${String(i).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 94 });
  }
}
await browser.close();
