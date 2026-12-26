// A headless Chrome that stays open with the game in the living room (scenario 2), for scripts that
// connect to it: node stay.mjs <debugging port> <page address> [ready file].  Ends when it is told to.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
const [, , port, address, ready] = process.argv;
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-stay-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto(address);
const began = Date.now(), say = (...what) => console.log(((Date.now() - began) / 1000).toFixed(1), ...what);
await page.addScriptTag({ path: fileURLToPath(new URL('helpers.js', import.meta.url)) });
say('title', await page.evaluate(async () => {
  // Select opens the title's menu and does nothing in it. Enter would choose there if it comes too late.
  for (let i = 0; i < 200 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); }
  return T.screen().id;
}));
say('room', await page.evaluate(async () => {
  await T.sleep(500);
  await T.choose(0);
  await T.until(() => T.screen().id === 'scenarios', 20000);
  await T.sleep(500);
  await T.choose(1);
  T.key('ControlLeft', 'keydown'); // hurries the opening along
  await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 80000);
  T.key('ControlLeft', 'keyup');
  await T.free();
  const first = T.screen().id;
  return [first, await T.leaveRoom()];
}));
if (ready) fs.writeFileSync(ready, 'ready');
const end = async () => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(0); };
process.on('SIGTERM', end); process.on('SIGINT', end);
await new Promise(() => {});
