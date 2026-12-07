// Usage: node render.mjs frames <page.html> <outdir> <from> <to> <fps>
//        node render.mjs stills <page.html> <outdir> <t1,t2,...>
//        node render.mjs shoot <url> <out.png> <width> <height> <full|screen> [links]   (a phone-sized page screenshot)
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
if (mode === 'shoot') {   // page is a URL here: load it like a phone does, let it settle, save one picture
  const browser = await playwright.chromium.launch({ args: ['--disable-dev-shm-usage', '--no-sandbox'] });
  const phone = await browser.newContext({ viewport: { width: Number(a), height: Number(b) }, deviceScaleFactor: 2,
    isMobile: true, hasTouch: true,
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1' });
  const tab = await phone.newPage();
  await tab.goto(page, { waitUntil: 'networkidle', timeout: 45000 }).catch(() => tab.waitForLoadState('load'));
  setTimeout(() => { console.error(`Gave up on ${page}: it kept loading for 2 minutes.`); process.exit(4); }, 120000).unref();
  await tab.waitForTimeout(1500);
  // pictures get 10 s to decode; maps and feeds that never stop loading are shot as they are
  await Promise.race([tab.evaluate(() => Promise.all(Array.from(document.images).map(i => i.decode().catch(() => {})))),
                      tab.waitForTimeout(10000)]);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  await tab.screenshot({ path: out, fullPage: fps === 'full' });
  if (process.argv[8] === 'links') {
    const host = new URL(tab.url()).host;
    const hrefs = await tab.$$eval('a[href]', as => as.map(x => x.href));
    for (const h of [...new Set(hrefs)]) { try { if (new URL(h).host === host) console.log(h); } catch (e) { /* skip */ } }
  }
  await browser.close();
  process.exit(0);
}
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
