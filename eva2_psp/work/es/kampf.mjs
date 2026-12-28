// node kampf.mjs <port>: scenario 1 hurried into its first battle, then a picture of every new screen for a minute; ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const port = process.argv[2], W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-es-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1000, height: 600 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
process.on('SIGTERM', end); setTimeout(end, 5 * 60000);
const page = browser.pages()[0] || await browser.newPage(), t0 = Date.now(), at = () => ((Date.now() - t0) / 1000).toFixed(0) + ' s';
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/abort|error|unknown|dispatch/i.test(m.text())) console.log('console', m.text().slice(0, 200)); });
await page.goto('http://127.0.0.1:8623/index.html?direct&timer&language=' + (process.env.LANGUAGE || 'es'));
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
await page.evaluate(async () => {
  for (let i = 0; i < 400 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1200); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(800); await T.choose(0);
  T.key('ControlLeft', 'keydown');
  const phase = () => { const I = gameControls.inspect; return I?.attach() ? I.word(I.program + 0x2f9dfc) : 0; };
  for (const end = performance.now() + 100000; performance.now() < end && phase() !== 3; await T.sleep(30)) if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter');
  T.key('ControlLeft', 'keyup');
});
console.log(at(), 'battle');
let n = 0; const shot = async w => { await page.screenshot({ path: W + `es/shots/k_${String(n++).padStart(2, '0')}.png` }); console.log(n - 1, at(), w); };
const keys = (process.argv[3] || 'Enter').split(',');
for (let i = 0; i < 18 && Date.now() - t0 < 80000; ++i) { await shot(await page.evaluate(() => { const s = T.screen(); return [s.id, !!s.text, s.rows?.length, s.pc?.toString(16)].join(' '); })); await page.evaluate(k => T.tap(k), keys[i % keys.length]); await new Promise(r => setTimeout(r, 1300)); }
await end();
