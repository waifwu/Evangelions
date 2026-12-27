// In Shinji's room: how far he walks in a second at the game's own 30 FPS setting, and with the
// game's frame-rate switch (program + 0x2f78e0) set to its 60 FPS value.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 760 } });
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8613/index.html?direct&profile');
await sleep(50000);
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await page.keyboard.press('ArrowDown'); await sleep(600);
await page.keyboard.press('Enter'); await sleep(2500);
for (let i = 0; i < 14; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await sleep(3000);
await page.keyboard.press('Enter'); // Get Up From Bed
await sleep(6000);
const PROGRAM = Number(process.argv[2]);
const state = () => page.evaluate(P => {
  const base = Module._pspweb_ram() >>> 0, v = new DataView(HEAPU8.buffer);
  const at = a => base + (a & 0x1ffffff);
  const me = v.getInt32(at(P + 0x3be400), true), p = P + 0x352850 + me * 0x1a50;
  return { mode: v.getInt32(at(P + 0x2f78e0), true), phase: v.getInt32(at(P + 0x2f9dfc), true), me,
           x: v.getFloat32(at(p + 0x1a20), true), z: v.getFloat32(at(p + 0x1a28), true),
           fps: document.getElementById('fps').textContent, t: performance.now() };
}, PROGRAM);
const setMode = m => page.evaluate(([P, m]) => {
  const base = Module._pspweb_ram() >>> 0; new DataView(HEAPU8.buffer).setInt32(base + ((P + 0x2f78e0) & 0x1ffffff), m, true);
}, [PROGRAM, m]);
const walk = async (key, label) => {
  await page.keyboard.down(key); await sleep(300);
  const a = await state(); await sleep(1200); const b = await state();
  await page.keyboard.up(key); await sleep(700);
  const d = Math.hypot(b.x - a.x, b.z - a.z), s = (b.t - a.t) / 1000;
  console.log(`${label}: mode ${b.mode}, phase ${b.phase}, ${b.fps} | walked ${d.toFixed(3)} in ${s.toFixed(2)} s = ${(d / s).toFixed(3)} a second`);
};
console.log(JSON.stringify(await state()));
await page.screenshot({ path: new URL('.', import.meta.url).pathname + 'sixty_before.png' });
await walk('KeyA', 'left, as the game sets it'); await walk('KeyD', 'right, as the game sets it');
await walk('KeyA', 'left, as the game sets it'); await walk('KeyD', 'right, as the game sets it');
await setMode(0); await sleep(1500);
await walk('KeyA', 'left, switch at 60'); await walk('KeyD', 'right, switch at 60');
await walk('KeyA', 'left, switch at 60'); await walk('KeyD', 'right, switch at 60');
await page.screenshot({ path: new URL('.', import.meta.url).pathname + 'sixty_after.png' });
console.log(await page.evaluate(() => document.getElementById('profile').textContent));
await setMode(1); await sleep(1500);
await walk('KeyA', 'left, back at 30'); await walk('KeyD', 'right, back at 30');
await browser.close();
