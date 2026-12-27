// Boots the port headless, goes to the title and then into Shinji's room (scenario 2),
// and prints the page's counter and the ?profile line at both places.
// node room.mjs [query]   e.g. node room.mjs profile
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';

const query = process.argv[2] || 'profile';
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 760 } });
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/error|abort|GE |renderer/i.test(m.text())) console.log('console:', m.text().slice(0, 200)); });
await page.goto('http://127.0.0.1:8613/index.html?direct&' + query);
await page.evaluate(() => { window.__noSaves = true; });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const read = async label => {
  const out = await page.evaluate(() => ({
    fps: document.getElementById('fps').textContent,
    profile: document.getElementById('profile').textContent,
    rate: Module.pspRate || null,
    phase: (() => { try { const ram = Module._pspweb_ram(); return ram ? new Int32Array(Module.HEAPU8.buffer, 0, 0).length : -1; } catch (e) { return String(e); } })(),
  }));
  console.log(`[${label}] ${out.fps}\n    ${out.profile}`);
  return out;
};
// How even are the browser's own frame times, and does the timeline give the frame's time?
const raf = await page.evaluate(() => new Promise(resolve => {
  const rows = []; let n = 0;
  const tick = t => {
    rows.push([t, document.timeline.currentTime, performance.now()]);
    if (++n < 240) requestAnimationFrame(tick); else resolve(rows);
  };
  requestAnimationFrame(tick);
}));
{
  const d = (i, k) => raf[i][k] - raf[i - 1][k];
  let sameAsArg = 0, maxLate = 0, minDt = 1e9, maxDt = 0, minClock = 1e9, maxClock = 0;
  for (let i = 1; i < raf.length; i++) {
    if (Math.abs(raf[i][0] - raf[i][1]) < 0.01) sameAsArg++;
    maxLate = Math.max(maxLate, raf[i][2] - raf[i][1]);
    minDt = Math.min(minDt, d(i, 1)); maxDt = Math.max(maxDt, d(i, 1));
    minClock = Math.min(minClock, d(i, 2)); maxClock = Math.max(maxClock, d(i, 2));
  }
  console.log(`rAF: timeline time equals the callback's time in ${sameAsArg}/${raf.length - 1} frames; ` +
    `timeline steps ${minDt.toFixed(3)}..${maxDt.toFixed(3)} ms, clock steps ${minClock.toFixed(3)}..${maxClock.toFixed(3)} ms, called up to ${maxLate.toFixed(2)} ms late`);
}
await sleep(50000);
await read('title');
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await read('menu');
await page.keyboard.press('ArrowDown'); await sleep(600);
await page.keyboard.press('Enter'); await sleep(2500);
for (let i = 0; i < 14; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await sleep(4000);
await page.screenshot({ path: new URL('.', import.meta.url).pathname + 'room_' + query.replace(/\W/g, '_') + '.png' });
for (let i = 0; i < 4; i++) { await sleep(2500); await read('room ' + i); }
// Walk about so the room is redrawn from a moving camera.
await page.keyboard.down('KeyA'); await sleep(1500); await page.keyboard.up('KeyA');
await page.keyboard.down('KeyD'); await sleep(1500);
await read('walking');
await page.keyboard.up('KeyD');
await browser.close();
