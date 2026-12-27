// Plays scenario 1 with fingers only, as on a phone, and notes for each screen which touch buttons it shows.
// Where a loop of the game waits and nothing is shown, the addresses of the waiting loops are printed: one that reads
// the pad belongs into SCREENS of web/controls.js.
// With the game served at 127.0.0.1:8613: node buttons.mjs [minutes] [folder for pictures] [old web folder, to compare]
// SCENARIO=2 before it plays another scenario; number 2 starts in a room.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';

const minutes = Number(process.argv[2] || 5), pictures = process.argv[3], old = process.argv[4];
if (pictures) fs.mkdirSync(pictures, { recursive: true });
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-buttons-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 852, height: 393 },
  hasTouch: true, isMobile: true, deviceScaleFactor: 1, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
if (old) for (const name of ['controls.js', 'touch.js', 'touch.css'])
  await page.route('**/' + name + '*', route => route.fulfill({ path: old + '/' + name, contentType: name.endsWith('css') ? 'text/css' : 'text/javascript',
    headers: { 'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Resource-Policy': 'same-origin' } }));
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8613/index.html?direct&timer&touch&fps=60');
const sleep = ms => new Promise(r => setTimeout(r, ms));
await page.waitForFunction(() => window.gameTouch && window.gameTouch.follow && window.gameControls.inspect.attach(), null, { timeout: 90000 });
await page.evaluate(() => {
  const was = gameTouch.follow, L = window.L = { rows: [], now: null };
  gameTouch.follow = function (screen) {
    was(screen);
    const words = [...document.querySelectorAll('#pad .button:not([hidden])')].map(b => b.className.replace(/button | on/g, '') + ':' + b.textContent);
    if (!document.querySelector('#pad .stick').hidden) words.unshift('stick');
    const id = typeof screen.id === 'number' ? 'list' : screen.id, key = id + ' [' + words.join(' ') + ']', time = performance.now();
    if (!L.now || L.now.key !== key) { L.now = { key, id, words: words.join(' '), from: time, frames: 0, pcs: {} }; L.rows.push(L.now); }
    L.now.frames++;
    L.now.to = time;
    if (!words.length || id === 'other') for (const t of gameControls.inspect.tasks()) L.now.pcs[t.pc.toString(16)] = (L.now.pcs[t.pc.toString(16)] || 0) + 1;
  };
});
const cdp = await page.context().newCDPSession(page);
const touch = async (x, y, ms = 70) => {
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y, id: 1 }] });
  await sleep(ms);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
};
const state = () => page.evaluate(() => {
  const s = gameControls.inspect.screen(), box = e => { const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }, buttons = {};
  for (const b of document.querySelectorAll('#pad .button:not([hidden])')) buttons[b.className.split(' ')[1]] = { ...box(b), word: b.textContent };
  const c = document.getElementById('canvas').getBoundingClientRect();
  return { id: typeof s.id === 'number' ? 'list' : s.id, text: !!s.text, cursor: s.cursor, rows: (s.rows || []).length, buttons, stick: !document.querySelector('#pad .stick').hidden, canvas: { x: c.left, y: c.top, w: c.width, h: c.height } };
});
const seen = new Set();
const end = Date.now() + minutes * 60000;
let n = 0;
while (Date.now() < end) {
  const s = await state(), b = s.buttons, look = s.id + ' ' + (s.stick ? 'stick ' : '') + Object.entries(b).map(([k, v]) => k + ':' + v.word).join(' ');
  if (pictures && !seen.has(look) && s.id !== 'other') { seen.add(look); await page.screenshot({ path: `${pictures}/${String(n++).padStart(2, '0')}_${look.replace(/\W+/g, '_')}.png` }); }
  if (s.id === 'scenarios' && s.cursor < Number(process.env.SCENARIO || 1) - 1) { await page.keyboard.press('ArrowDown'); await sleep(300); await touch(420, 5); await sleep(300); continue; }
  if (/^room/.test(s.id)) { // to and fro, and into the menu now and then
    const way = [[0, -1], [1, 0], [0, 1], [-1, 0]][n % 4 ^ Math.floor(Date.now() / 1500) % 4];
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 100, y: 290, id: 1 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 100 + way[0] * 70, y: 290 + way[1] * 70, id: 1 }] });
    await sleep(1200);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    const next = Math.random() < 0.5 ? b.confirm : b.menu;
    if (next && Math.random() < 0.5) await touch(next.x, next.y);
    await sleep(300);
    continue;
  }
  if (s.id === 'list' && b.cancel && Math.random() < 0.5) { await touch(b.cancel.x, b.cancel.y); await sleep(350); continue; }
  if (b.skip) { await touch(b.skip.x, b.skip.y, 900); continue; }
  if (s.id === 'attack' && b.cancel) { await touch(b.cancel.x, b.cancel.y); await sleep(300); continue; }
  if (b.confirm) await touch(b.confirm.x, b.confirm.y);
  await sleep(s.id === 'battle' ? 1500 : 350);
}
const rows = await page.evaluate(() => L.rows);
fs.writeFileSync((pictures || os.tmpdir()) + '/buttons.json', JSON.stringify(rows));
const sums = new Map();
for (const r of rows) { const s = sums.get(r.key) || { frames: 0, times: 0, longest: 0 }; s.frames += r.frames; s.times++; s.longest = Math.max(s.longest, r.to - r.from); sums.set(r.key, s); }
for (const [key, s] of [...sums].sort((a, b) => b[1].frames - a[1].frames)) console.log(String(s.frames).padStart(7), 'frames', String(s.times).padStart(4), 'times, longest', (s.longest / 1000).toFixed(1) + ' s', key);
const bare = {};
for (const r of rows) if (!r.words && r.to - r.from > 300) for (const [pc, k] of Object.entries(r.pcs)) bare[pc] = (bare[pc] || 0) + k;
console.log('waiting while nothing was shown:', Object.entries(bare).sort((a, b) => b[1] - a[1]).slice(0, 25).map(([pc, k]) => pc + ' ' + k).join(', '));
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
