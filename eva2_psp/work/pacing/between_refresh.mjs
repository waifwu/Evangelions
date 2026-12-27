// A display faster than the PSP's: boots the port headless with every frame callback of the
// page called twice, the second time as a refresh in which no frame of the game is due
// ("calls with 0/1/2 frames" then reads 60/60/0), goes into Shinji's room and reads how many
// pictures between frames were made there.  All 30 a second are expected; when the main
// thread took a picture back at every call, due or not, it was 9 to 15.
// node between_refresh.mjs [fps=60|fps=30]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

const query = 'profile&' + (process.argv[2] || 'fps=60');
const keep = Number(process.argv[3] || 0);
const here = fileURLToPath(new URL('.', import.meta.url));
// A profile of its own with Chrome's Energy Saver off: on a battery at 20% or less it halves
// the page to 30 refreshes a second, and then every refresh has a picture of the game's.
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-between-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
// A display twice as fast as the PSP's: every frame callback of the page is called a second
// time right after the first, as a refresh in which no frame of the game is due.
await browser.addInitScript(() => {
  const real = window.requestAnimationFrame.bind(window);
  let queue = [], asked = false;
  window.requestAnimationFrame = cb => {
    queue.push(cb);
    if (!asked) {
      asked = true;
      real(t => {
        asked = false;
        for (let pass = 0; pass < 2; ++pass) { const run = queue; queue = []; for (const f of run) f(t); }
      });
    }
    return 0;
  };
});
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/error|abort|GE |renderer/i.test(m.text())) console.log('console:', m.text().slice(0, 200)); });
await page.goto('http://127.0.0.1:8613/index.html?direct&' + query);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const read = async label => {
  const out = await page.evaluate(() => ({ fps: document.getElementById('fps').textContent, profile: document.getElementById('profile').textContent }));
  console.log(`[${label}] ${out.fps}\n    ${out.profile}`);
};
// The pictures of `count` refreshes in a row, 480x272 each: how much each differs from the
// one before (mean absolute difference of the colours), and the first `keep` as PNG.
const watch = async (label, count) => {
  const out = await page.evaluate(({ count, keep }) => new Promise(resolve => {
    const source = document.getElementById('canvas');
    const copy = document.createElement('canvas');
    copy.width = 480; copy.height = 272;
    const pen = copy.getContext('2d', { willReadFrequently: true });
    const diffs = [], pngs = [];
    let last = null, n = 0;
    const tick = () => {
      pen.drawImage(source, 0, 0, 480, 272);
      const now = pen.getImageData(0, 0, 480, 272).data;
      if (last) {
        let sum = 0;
        for (let i = 0; i < now.length; i += 4) sum += Math.abs(now[i] - last[i]) + Math.abs(now[i + 1] - last[i + 1]) + Math.abs(now[i + 2] - last[i + 2]);
        diffs.push(sum / (now.length / 4 * 3));
      }
      if (n < keep) {
        // The picture, and beside it what changed since the one before, eight times as strong.
        const sheet = document.createElement('canvas');
        sheet.width = 960; sheet.height = 272;
        const ink = sheet.getContext('2d');
        ink.drawImage(copy, 0, 0);
        if (last) {
          const diff = ink.createImageData(480, 272);
          for (let i = 0; i < now.length; i += 4) {
            diff.data[i] = Math.min(255, 8 * Math.abs(now[i] - last[i]));
            diff.data[i + 1] = Math.min(255, 8 * Math.abs(now[i + 1] - last[i + 1]));
            diff.data[i + 2] = Math.min(255, 8 * Math.abs(now[i + 2] - last[i + 2]));
            diff.data[i + 3] = 255;
          }
          ink.putImageData(diff, 480, 0);
        }
        pngs.push(sheet.toDataURL('image/png'));
      }
      last = now;
      if (++n < count) requestAnimationFrame(tick); else resolve({ diffs, pngs });
    };
    requestAnimationFrame(tick);
  }), { count, keep });
  const same = out.diffs.filter(d => d === 0).length;
  const moving = out.diffs.filter(d => d > 0);
  const mean = moving.reduce((a, b) => a + b, 0) / Math.max(moving.length, 1);
  console.log(`[${label}] ${out.diffs.length} refreshes: ${same} showed the picture before again, ${moving.length} a new one (mean change ${mean.toFixed(3)})`);
  console.log('    changes: ' + out.diffs.slice(0, 40).map(d => d.toFixed(2)).join(' '));
  out.pngs.forEach((png, i) => fs.writeFileSync(`${here}between_${label.replace(/\W/g, '_')}_${String(i).padStart(2, '0')}.png`, Buffer.from(png.split(',')[1], 'base64')));
};

// Where the game keeps the player and what it is doing (addresses as in sixty.mjs).
const P = 0x08804000;
const where = async label => {
  const w = await page.evaluate(P => {
    const base = Module._pspweb_ram() >>> 0, v = new DataView(HEAPU8.buffer);
    const at = a => base + (a & 0x1ffffff);
    const me = v.getInt32(at(P + 0x3be400), true), p = P + 0x352850 + me * 0x1a50;
    return { phase: v.getInt32(at(P + 0x2f9dfc), true), x: v.getFloat32(at(p + 0x1a20), true), z: v.getFloat32(at(p + 0x1a28), true) };
  }, P);
  console.log(`[${label}] phase ${w.phase}, at ${w.x.toFixed(3)}, ${w.z.toFixed(3)}`);
};
let under = 0; const began = Date.now();
const poll = setInterval(async () => {
  try {
    const t = await page.evaluate(() => document.getElementById('fps').textContent + ' | ' + document.getElementById('profile').textContent);
    const m = /(\d+) underruns/.exec(t);
    if (m && Number(m[1]) !== under) { under = Number(m[1]); console.log(`[underrun ${under} at ${((Date.now() - began) / 1000).toFixed(0)} s] ` + t.replace(/\n/g, ' ').slice(0, 60) + ' ... ' + (/between.*/.exec(t) || [''])[0].slice(0, 150)); }
  } catch (e) {}
}, 500);
await sleep(50000);
await read('title');
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await read('menu');
await page.keyboard.press('ArrowDown'); await sleep(600);
await page.keyboard.press('Enter'); await sleep(2500);
for (let i = 0; i < 14; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await sleep(3000);
await page.keyboard.press('Enter'); // Get Up From Bed
await sleep(6000);
await read('room');
await sleep(2000);
await read('room again');
await sleep(2000);
await read('room once more');
clearInterval(poll);
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
