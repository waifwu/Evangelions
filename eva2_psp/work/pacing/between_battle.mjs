// Pictures between the game's frames in events and a battle: starts scenario 1 and presses
// the button through its opening into the first battle, printing the ?profile line and
// keeping a screenshot every 20 seconds.
// node between_battle.mjs [fps=60|fps=30] [minutes]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const query = 'profile&' + (process.argv[2] || 'fps=60');
const minutes = Number(process.argv[3] || 5);
const here = fileURLToPath(new URL('.', import.meta.url));
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-between-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/error|abort/i.test(m.text())) console.log('console:', m.text().slice(0, 200)); });
await page.goto('http://127.0.0.1:8613/index.html?direct&' + query);
const sleep = ms => new Promise(r => setTimeout(r, ms));
await sleep(50000);
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await page.keyboard.press('Enter'); await sleep(2500); // scenario 1
const start = Date.now();
let shot = 0;
while (Date.now() - start < minutes * 60000) {
  for (let i = 0; i < 16; i++) { await page.keyboard.press('Enter'); await sleep(1250); }
  const out = await page.evaluate(() => ({ fps: document.getElementById('fps').textContent, profile: document.getElementById('profile').textContent }));
  const at = Math.round((Date.now() - start) / 1000);
  console.log(`[${at} s] ${out.fps} | ${out.profile.replace(/^.*?\| draws/, 'draws').replace(/ \| calls.*?\| between/, ' | between').replace(/ \| audio.*/, '')}`);
  await page.screenshot({ path: `${here}battle_${String(shot++).padStart(2, '0')}.png` });
}
// In the battle: out of the attack list, then move about the map, and look at the pictures
// of successive refreshes as between.mjs does.
const watch = async (label, count) => {
  const out = await page.evaluate(({ count }) => new Promise(resolve => {
    const source = document.getElementById('canvas');
    const copy = document.createElement('canvas');
    copy.width = 480; copy.height = 272;
    const pen = copy.getContext('2d', { willReadFrequently: true });
    const diffs = [];
    let last = null, n = 0;
    const tick = () => {
      pen.drawImage(source, 0, 0, 480, 272);
      const now = pen.getImageData(0, 0, 480, 272).data;
      if (last) {
        let sum = 0;
        for (let i = 0; i < now.length; i += 4) sum += Math.abs(now[i] - last[i]) + Math.abs(now[i + 1] - last[i + 1]) + Math.abs(now[i + 2] - last[i + 2]);
        diffs.push(sum / (now.length / 4 * 3));
      }
      last = now;
      if (++n < count) requestAnimationFrame(tick); else resolve({ diffs });
    };
    requestAnimationFrame(tick);
  }), { count });
  const same = out.diffs.filter(d => d === 0).length;
  const text = await page.evaluate(() => document.getElementById('fps').textContent + ' | ' + document.getElementById('profile').textContent.replace(/^.*\| between/, 'between').replace(/ \| audio.*/, ''));
  console.log(`[${label}] ${out.diffs.length} refreshes: ${same} showed the picture before again | ${text}`);
  console.log('    changes: ' + out.diffs.slice(0, 30).map(d => d.toFixed(2)).join(' '));
  await page.screenshot({ path: `${here}battle_${label.replace(/\W/g, '_')}.png` });
};
await page.keyboard.press('Escape'); await sleep(2000);
await watch('map', 60);
for (const key of ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'ArrowLeft', 'ArrowUp', 'KeyQ', 'KeyE']) {
  await page.keyboard.down(key); await sleep(900);
  await watch(key, 60);
  await page.keyboard.up(key); await sleep(600);
}
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
