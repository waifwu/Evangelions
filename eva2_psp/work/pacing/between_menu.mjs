// Pictures between the game's frames for 2D: boots the port headless, goes into Shinji's
// room (scenario 2) and looks at the pictures of successive refreshes while a text window
// of the opening goes on, the action menu opens, its cursor moves and it closes again.
// node between_menu.mjs [fps=60|fps=30] [pictures to keep of each]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const rate = process.argv[2] || 'fps=60';
const keep = Number(process.argv[3] || 0);
const here = fileURLToPath(new URL('.', import.meta.url));
// Chrome's Energy Saver off (see between.mjs).
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-between-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/error|abort/i.test(m.text())) console.log('console:', m.text().slice(0, 200)); });
await page.goto('http://127.0.0.1:8613/index.html?direct&profile&' + rate);
const sleep = ms => new Promise(r => setTimeout(r, ms));
// Watches `count` refreshes while `act` runs; keeps `keep` pictures in a row from the first
// that changed much, each with what changed since the one before (eight times as strong) beside it.
const watch = async (label, count, act) => {
  const watching = page.evaluate(({ count, keep }) => new Promise(resolve => {
    const source = document.getElementById('canvas');
    const copy = document.createElement('canvas');
    copy.width = 480; copy.height = 272;
    const pen = copy.getContext('2d', { willReadFrequently: true });
    const diffs = [], pngs = [];
    let last = null, n = 0, keeping = false;
    const tick = () => {
      pen.drawImage(source, 0, 0, 480, 272);
      const now = pen.getImageData(0, 0, 480, 272).data;
      if (last) {
        let sum = 0;
        for (let i = 0; i < now.length; i += 4) sum += Math.abs(now[i] - last[i]) + Math.abs(now[i + 1] - last[i + 1]) + Math.abs(now[i + 2] - last[i + 2]);
        diffs.push(sum / (now.length / 4 * 3));
        if (sum / (now.length / 4 * 3) > 1) keeping = true;
        if (keeping && pngs.length < keep) {
          const sheet = document.createElement('canvas');
          sheet.width = 960; sheet.height = 272;
          const ink = sheet.getContext('2d');
          ink.drawImage(copy, 0, 0);
          const diff = ink.createImageData(480, 272);
          for (let i = 0; i < now.length; i += 4) {
            for (let k = 0; k < 3; k++) diff.data[i + k] = Math.min(255, 8 * Math.abs(now[i + k] - last[i + k]));
            diff.data[i + 3] = 255;
          }
          ink.putImageData(diff, 480, 0);
          pngs.push(sheet.toDataURL('image/png'));
        }
      }
      last = now;
      if (++n < count) requestAnimationFrame(tick); else resolve({ diffs, pngs });
    };
    requestAnimationFrame(tick);
  }), { count, keep });
  await sleep(250);
  await act();
  const out = await watching;
  // From the first change to the last: how many refreshes in that stretch repeated the picture before.
  const first = out.diffs.findIndex(d => d > 0), last = out.diffs.findLastIndex(d => d > 0);
  const span = first < 0 ? [] : out.diffs.slice(first, last + 1);
  const text = await page.evaluate(() => document.getElementById('fps').textContent + ' | ' + document.getElementById('profile').textContent.replace(/^.*\| between/, 'between').replace(/ \| audio.*/, ''));
  console.log(`[${label}] changing for ${span.length} refreshes, ${span.filter(d => d === 0).length} of them repeated the picture before | ${text}`);
  console.log('    changes: ' + span.slice(0, 44).map(d => d.toFixed(2)).join(' '));
  out.pngs.forEach((png, i) => fs.writeFileSync(`${here}menu_${rate.replace(/\W/g, '')}_${label.replace(/\W/g, '_')}_${String(i).padStart(2, '0')}.png`, Buffer.from(png.split(',')[1], 'base64')));
};
const press = key => () => page.keyboard.press(key);

await sleep(50000);
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await page.keyboard.press('ArrowDown'); await sleep(600);
await page.keyboard.press('Enter'); await sleep(2500);
for (let i = 0; i < 14; i++) {
  if (i === 4 || i === 8) await watch('opening ' + i, 150, press('Enter'));
  else { await page.keyboard.press('Enter'); await sleep(2500); }
}
await sleep(3000);
// The list of what to do in bed is open here (Get Up From Bed, Gaze At Ceiling, Think Of Someone, Relive Happy
// Times, Recall Hard Times, Play Music): its lines shift by a row at each press, always the same way.
await watch('bed down', 90, press('ArrowDown'));
await watch('bed down again', 90, press('ArrowDown'));
await watch('bed down thrice', 90, press('ArrowDown'));
await watch('bed up', 90, press('ArrowUp'));
await watch('bed up again', 90, press('ArrowUp'));
await watch('bed up thrice', 90, press('ArrowUp'));
await page.keyboard.press('Enter'); // Get Up From Bed
await sleep(16000);
await watch('line closes', 120, press('Enter'));
await sleep(1500);
await page.keyboard.press('Enter'); // Sit On The Bed: the list of what to do there opens by itself
await sleep(9000);
await watch('list down', 90, press('ArrowDown'));
await watch('list down again', 90, press('ArrowDown'));
await watch('list up', 90, press('ArrowUp'));
await watch('list up again', 90, press('ArrowUp'));
await watch('list closes', 120, press('Escape'));
await sleep(1500);
// The pause menu and the status screen: 2D only.
await watch('pause opens', 120, press('Escape'));
await sleep(800);
await watch('pause down', 90, press('ArrowDown'));
await watch('pause up', 90, press('ArrowUp'));
await watch('pause chosen', 150, press('Enter'));
await sleep(1500);
await watch('status down', 90, press('ArrowDown'));
await watch('status closes', 150, press('Escape'));
await sleep(500);
await page.screenshot({ path: `${here}menu_${rate.replace(/\W/g, '')}_end.png` });
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
