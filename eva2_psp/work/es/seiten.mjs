// node seiten.mjs <port> <prefix>: scenario 2 to its first room, then every page of the pause menu, then the store; under two minutes, ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , port, prefix] = process.argv, W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/', profile = fs.mkdtempSync(os.tmpdir() + '/eva2-es-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1000, height: 600 }, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
setTimeout(() => { console.log('time is up'); end(); }, 150000);
const page = browser.pages()[0] || await browser.newPage(), eva = (f, a) => page.evaluate(f, a);
const shot = async n => { await page.screenshot({ path: W + `es/shots/${prefix}_${n}.png` }); console.log(n, JSON.stringify(await eva(() => { const s = T.screen(); return [s.id, s.store, s.cursor, s.count]; }))); };
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8623/index.html?direct&timer&language=' + (process.env.LANGUAGE || 'es'));
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
await eva(async () => {
  for (let i = 0; i < 200 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); }
  await T.sleep(500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(900); await T.tap('ArrowDown'); await T.sleep(500); await T.tap('Enter');
  const t = performance.now(); while (performance.now() - t < 60000) { if (/^room/.test(T.screen().id)) { await T.sleep(500); if (/^room/.test(T.screen().id)) return; } if (T.screen().text) await T.tap('Enter'); await T.sleep(150); }
});
await shot('room');
const key = (k, ms = 1100) => eva(async ([k, ms]) => { await T.tap(k); await T.sleep(ms); }, [k, ms]);
await key('KeyV'); await shot('menu');
const rows = await eva(() => T.screen().count) || 6;
for (let i = 0; i < Math.min(rows, 8); ++i) {
  await key('Enter', 1500); await shot('p' + i + 'a');
  if (i < 1) { await key('Enter'); await shot('p' + i + 'b'); await key('Backspace'); await key('KeyE'); await shot('p' + i + 'c'); }
  for (let n = 0; n < 5 && await eva(() => T.screen().count) !== rows; ++n) await key('Backspace', 900);
  await key('ArrowDown', 300);
}
for (let n = 0; n < 4 && !/^room/.test(String(await eva(() => T.screen().id))); ++n) await key('Backspace', 900);
await shot('back');
console.log('sent', await eva(() => {
  const I = gameControls.inspect, view = new DataView(HEAPU8.buffer), at = a => Module._pspweb_ram() + (a & 0x1ffffff);
  for (let task = I.word(I.program + 0x306814), n = 0; task >= 0x08800000 && n < 64; n++, task = I.word(task + 0x6c)) {
    const sp = I.word(task + 32), pc = sp >= 0x08800000 ? I.word(sp + 36) - I.program : 0;
    if (pc >= 0xa9cb8 && pc < 0xa9d3c) { view.setUint32(at(sp + 36), I.program + 0xd7280, true); return true; }
  }
  return false;
}));
await eva(() => T.until(() => T.screen().store === 'shelf', 15000)); await eva(() => T.sleep(1200)); await shot('store');
await key('Enter'); await key('Enter'); await shot('store1');
await key('KeyV'); await shot('store2');
await end();
