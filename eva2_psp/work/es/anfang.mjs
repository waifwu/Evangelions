// node anfang.mjs <port> <scenario row> <seconds> <prefix>: plays a scenario from its start, one picture for every line; ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , port, row, seconds, prefix] = process.argv, W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-es-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1000, height: 600 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
process.on('SIGTERM', end); setTimeout(end, 4 * 60000);
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/abort|error|unknown|dispatch/i.test(m.text())) console.log('console', m.text().slice(0, 200)); });
await page.goto('' + (process.env.SITE || 'http://127.0.0.1:8623/') + 'index.html?direct&timer&language=' + (process.env.LANGUAGE || 'es'));
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
const eva = (f, a) => page.evaluate(f, a);
await eva(async () => { for (let i = 0; i < 200 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); } });
await page.screenshot({ path: W + `es/shots/${prefix}_title.png` });
await eva(async n => { await T.sleep(500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(900); for (let i = 0; i < n; ++i) { await T.tap('ArrowDown'); await T.sleep(150); } await T.sleep(600); }, +row);
await page.screenshot({ path: W + `es/shots/${prefix}_list.png` });
await eva(async () => { await T.tap('Enter'); await T.sleep(1200); });
await page.screenshot({ path: W + `es/shots/${prefix}_pick.png` });
let n = 0, last = ''; const until = Date.now() + seconds * 1000;
while (Date.now() < until) {
  const s = await eva(() => { const s = T.screen(); return { id: s.id, text: s.text && String(s.text.text || s.text), rows: !!s.rows }; });
  const now = JSON.stringify(s);
  if (s.text && now !== last) {
    await new Promise(r => setTimeout(r, 900));
    await page.screenshot({ path: W + `es/shots/${prefix}_${String(n++).padStart(2, '0')}.png` });
    console.log(n - 1, now.slice(0, 260)); last = now;
  }
  await eva(() => T.tap('Enter')); await new Promise(r => setTimeout(r, 250));
}
await end();
