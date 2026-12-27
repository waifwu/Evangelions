// How even walking is: goes into Shinji's room (scenario 2), walks left and right and notes, for every
// refresh of the display, when the page was called, how many of the PSP's frames it ran, how many new
// pictures were shown, what they cost, where the player is and what the camera's place is; then the same
// with the pictures themselves kept (480x272, grey) for walk_shift.py to measure how far they moved.
// node walk.mjs <folder to write to> [query, fps=60] [port, 8613] [page folder path on the server, index.html]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';

const out = process.argv[2];
const query = 'profile&' + (process.argv[3] || 'fps=60');
const port = process.argv[4] || 8613;
fs.mkdirSync(out, { recursive: true });
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-walk-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto(`http://127.0.0.1:${port}/index.html?direct&` + query);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const P = 0x08804000;
const read = async label => {
  const o = await page.evaluate(() => ({ fps: document.getElementById('fps').textContent, profile: document.getElementById('profile').textContent }));
  console.log(`[${label}] ${o.fps}\n    ${o.profile}`);
};
const where = () => page.evaluate(P => {
  const base = Module._pspweb_ram() >>> 0, v = new DataView(HEAPU8.buffer), at = a => base + (a & 0x1ffffff);
  const me = v.getInt32(at(P + 0x3be400), true), p = P + 0x352850 + me * 0x1a50;
  return { phase: v.getInt32(at(P + 0x2f9dfc), true), x: v.getFloat32(at(p + 0x1a20), true), z: v.getFloat32(at(p + 0x1a28), true) };
}, P);
// Notes `count` refreshes; `pictures`: keeps them too.
const note = async (label, count, pictures) => {
  const got = await page.evaluate(({ count, pictures, P }) => new Promise(resolve => {
    const base = Module._pspweb_ram() >>> 0, at = a => base + (a & 0x1ffffff);
    const me = new DataView(HEAPU8.buffer).getInt32(at(P + 0x3be400), true), p = P + 0x352850 + me * 0x1a50;
    const rows = [], source = document.getElementById('canvas');
    let copy, pen, sheet;
    if (pictures) {
      copy = document.createElement('canvas'); copy.width = 480; copy.height = 272;
      pen = copy.getContext('2d', { willReadFrequently: true });
      sheet = new Uint8Array(count * 480 * 272);
    }
    const was = Module.pspFrame;
    let frame = [0, 0, 0];
    Module.pspFrame = function (cost, frames, shown) { frame = [cost, frames, shown]; return was.apply(this, arguments); };
    const tick = t => {
      const now = performance.now(), v = new DataView(HEAPU8.buffer);
      rows.push([t, now, frame[0], frame[1], frame[2], v.getFloat32(at(p + 0x1a20), true), v.getFloat32(at(p + 0x1a28), true)]);
      frame = [0, 0, 0];
      if (pictures) {
        pen.drawImage(source, 0, 0, 480, 272);
        const d = pen.getImageData(0, 0, 480, 272).data, o = (rows.length - 1) * 480 * 272;
        for (let i = 0, j = o; i < d.length; i += 4, j++) sheet[j] = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8;
      }
      if (rows.length < count) { requestAnimationFrame(tick); return; }
      Module.pspFrame = was;
      let text = '';
      if (pictures) for (let i = 0; i < sheet.length; i += 32768) text += String.fromCharCode.apply(null, sheet.subarray(i, i + 32768));
      resolve({ rows, sheet: pictures ? btoa(text) : '' });
    };
    requestAnimationFrame(tick);
  }), { count, pictures, P });
  fs.writeFileSync(`${out}/${label}.json`, JSON.stringify(got.rows));
  if (pictures) fs.writeFileSync(`${out}/${label}.gray`, Buffer.from(got.sheet, 'base64'));
  const r = got.rows, gaps = r.slice(1).map((x, i) => x[0] - r[i][0]);
  const count_of = (list, k) => list.filter(x => x === k).length;
  const shown = r.slice(1).map(x => x[4]), ran = r.slice(1).map(x => x[3]);
  console.log(`[${label}] refresh gaps over 20 ms: ${gaps.filter(g => g > 20).length} (most ${Math.max(...gaps).toFixed(1)}); PSP frames 0/1/2: ${[0, 1, 2].map(k => count_of(ran, k)).join('/')}; new pictures 0/1/2: ${[0, 1, 2].map(k => count_of(shown, k)).join('/')}`);
};
const until = async (test, most) => { const from = Date.now(); while (Date.now() - from < most) { if (await test()) return true; await sleep(250); } return false; };
await until(async () => page.evaluate(() => typeof Module !== 'undefined' && Module._pspweb_ram && document.getElementById('profile').textContent !== '').catch(() => false), 60000);
await sleep(Number(process.env.TITLE_MS || 45000));
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await page.keyboard.press('ArrowDown'); await sleep(600);
await page.keyboard.press('Enter'); await sleep(2500);
for (let i = 0; i < 14; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await sleep(3000);
await page.keyboard.press('Enter'); // Get Up From Bed
await sleep(16000);
await read('room');
for (const [key, label] of [['KeyA', 'left'], ['KeyD', 'right'], ['KeyA', 'left_seen'], ['KeyD', 'right_seen']]) {
  const from = await where();
  await page.keyboard.down(key); await sleep(400);
  await note(label, label.endsWith('seen') ? 90 : 120, label.endsWith('seen'));
  await read(label);
  await page.keyboard.up(key);
  const to = await where();
  console.log(`    phase ${to.phase}, from ${from.x.toFixed(3)}, ${from.z.toFixed(3)} to ${to.x.toFixed(3)}, ${to.z.toFixed(3)}`);
  await sleep(800);
}
await page.screenshot({ path: out + '/end.png' });
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
