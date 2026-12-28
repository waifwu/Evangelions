// node seiten2.mjs <port> <prefix>: Relationships, Secret info, Tutorial and Options of the pause menu, with time to load; ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , port, prefix] = process.argv, W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/', profile = fs.mkdtempSync(os.tmpdir() + '/eva2-es-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1000, height: 600 }, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
setTimeout(() => { console.log('time is up'); end(); }, 110000);
const page = browser.pages()[0] || await browser.newPage(), eva = (f, a) => page.evaluate(f, a);
const shot = async n => { await page.screenshot({ path: W + `es/shots/${prefix}_${n}.png` }); console.log(n, JSON.stringify(await eva(() => { const s = T.screen(); return [s.id, s.cursor, s.count]; }))); };
await page.goto('http://127.0.0.1:8623/index.html?direct&timer&language=' + (process.env.LANGUAGE || 'es'));
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
await eva(async () => {
  for (let i = 0; i < 200 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); }
  await T.sleep(500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(900); await T.tap('ArrowDown'); await T.sleep(500); await T.tap('Enter');
  const t = performance.now(); while (performance.now() - t < 60000) { if (/^room/.test(T.screen().id)) { await T.sleep(500); if (/^room/.test(T.screen().id)) return; } if (T.screen().text) await T.tap('Enter'); await T.sleep(150); }
});
const key = (k, ms = 1000) => eva(async ([k, ms]) => { await T.tap(k); await T.sleep(ms); }, [k, ms]);
const row = async n => { for (let i = 0; i < 4 && /^room/.test(String(await eva(() => T.screen().id))) === false && await eva(() => T.screen().count) !== 7; ++i) await key('Backspace', 1200);
  if (await eva(() => T.screen().count) !== 7) await key('KeyV'); for (let i = 0; i < 8 && await eva(() => T.screen().cursor) !== n; ++i) await key('ArrowDown', 250); await key('Enter', 2600); };
for (const n of [1, 2, 3, 4]) { await row(n); await shot('q' + n + 'a'); await key('Enter', 2200); await shot('q' + n + 'b'); await key('Enter', 2200); await shot('q' + n + 'c'); }
await end();
