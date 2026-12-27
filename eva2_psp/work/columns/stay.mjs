// ../pacing/stay.mjs without leaving the first room, plus cards.js; ends by itself after 25 minutes.
// node stay.mjs <debugging port> <ready file> [address of the server]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , port, ready] = process.argv, W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-cards-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
process.on('SIGTERM', end); process.on('SIGINT', end); setTimeout(end, 25 * 60000);
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/abort|error|unknown|dispatch/i.test(m.text())) console.log('console', m.text().slice(0, 200)); });
await page.goto(''+(process.argv[4]||'http://127.0.0.1:8613')+'/index.html?direct&timer');
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
const began = Date.now(), say = (...what) => console.log(((Date.now() - began) / 1000).toFixed(1), ...what);
say('title', await page.evaluate(async () => { for (let i = 0; i < 200 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); } return T.screen().id; }));
say('room', await page.evaluate(async () => {
  await T.sleep(500); await T.choose(0);
  await T.until(() => T.screen().id === 'scenarios', 20000);
  await T.sleep(500); await T.choose(1);
  T.key('ControlLeft', 'keydown');
  await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 80000);
  T.key('ControlLeft', 'keyup'); await T.free(); return T.screen().id;
}));
await page.addScriptTag({ path: W + 'columns/cards.js' });
fs.writeFileSync(ready, 'ready');
await new Promise(() => {});
