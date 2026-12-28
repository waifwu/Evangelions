// node liste.mjs <port> <prefix>: opens every scenario in the running game's memory and takes a picture of each row of the list; about a minute, ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , port, prefix] = process.argv, W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/', profile = fs.mkdtempSync(os.tmpdir() + '/eva2-es-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1000, height: 600 }, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
setTimeout(end, 100000);
const page = browser.pages()[0] || await browser.newPage(), eva = (f, a) => page.evaluate(f, a), shot = n => page.screenshot({ path: W + `es/shots/${prefix}_${n}.png` });
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8623/index.html?direct&timer&language=' + (process.env.LANGUAGE || 'es'));
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
await eva(async () => { for (let i = 0; i < 200 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); } await T.sleep(1500); });
await eva(() => { const I = gameControls.inspect, v = new DataView(HEAPU8.buffer), P = I.program; for (const a of [P + 0x353e50, P + 0x2f214c]) for (const o of [0x20, 0xc]) v.setUint32(Module._pspweb_ram() + ((a + o) & 0x1ffffff), 0x3fffff, true); });
await shot('titel');
console.log(await eva(async () => { await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(1200); const s = T.screen(); return [s.id, s.cursor, s.count]; }));
for (let i = 0; i < 22; ++i) { await shot(String(i).padStart(2, '0')); await eva(async () => { await T.tap('ArrowDown'); await T.sleep(700); }); }
await end();
