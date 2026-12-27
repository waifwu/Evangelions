// The convenience store by touch, at the size of a phone: the buttons of the shelf and of the basket, and what each does.
// Scenario 2 is started and played into its first room; there the waiting task is sent into the game's own routine for the
// store (0xd7280). When the store is left it opens again.
// About a minute, with the game served at 127.0.0.1:8613: node store.mjs <folder for pictures> <web folder whose scripts to use> [wide] [high]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
const [pictures, web, wide = 852, high = 393] = process.argv.slice(2);
fs.mkdirSync(pictures, { recursive: true });
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-store-'), sleep = ms => new Promise(r => setTimeout(r, ms));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: +wide, height: +high }, hasTouch: true, isMobile: true,
  deviceScaleFactor: 2, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
let wrong = 0;
try {
  const page = browser.pages()[0] || await browser.newPage();
  for (const name of ['controls.js', 'touch.js', 'touch.css'])
    await page.route('**/' + name + '*', route => route.fulfill({ path: web + '/' + name, contentType: name.endsWith('css') ? 'text/css' : 'text/javascript',
      headers: { 'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Resource-Policy': 'same-origin' } }));
  page.on('pageerror', e => { wrong++; console.log('pageerror', e.message); });
  await page.goto('http://127.0.0.1:8613/index.html?direct&touch&fps=60');
  await page.waitForFunction(() => window.gameTouch?.follow && gameControls.inspect.attach(), null, { timeout: 90000 });
  const cdp = await page.context().newCDPSession(page);
  const touch = async (b, ms = 70) => {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: b.x, y: b.y, id: 1 }] });
    await sleep(ms);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  };
  const state = () => page.evaluate(() => {
    const s = gameControls.inspect.screen(), buttons = {};
    for (const b of document.querySelectorAll('#pad .button:not([hidden])')) {
      const r = b.getBoundingClientRect(), t = b.lastChild.getBoundingClientRect();
      buttons[b.className.split(' ')[1]] = { x: r.left + r.width / 2, y: r.top + r.height / 2, word: b.textContent, room: r.width - t.width };
    }
    return { id: typeof s.id === 'number' ? 'list' : s.id, store: s.store || '', cursor: s.cursor, count: s.count, buttons };
  });
  for (const end = Date.now() + 100000; ;) { // to the first room
    const s = await state(), b = s.buttons;
    if (/^room/.test(s.id)) break;
    if (Date.now() > end) throw new Error('no room after 100 seconds, but ' + s.id);
    if (s.id === 'scenarios' && s.cursor < 1) { await page.keyboard.press('ArrowDown'); await sleep(300); await touch({ x: wide / 2, y: 5 }); await sleep(300); continue; }
    if (b.skip) await touch(b.skip, 900); else if (b.confirm) await touch(b.confirm);
    await sleep(300);
  }
  const sent = await page.evaluate(() => {
    const I = gameControls.inspect, view = new DataView(HEAPU8.buffer), at = a => Module._pspweb_ram() + (a & 0x1ffffff);
    for (let task = I.word(I.program + 0x306814), n = 0; task >= 0x08800000 && n < 64; n++, task = I.word(task + 0x6c)) {
      const sp = I.word(task + 32), pc = sp >= 0x08800000 ? I.word(sp + 36) - I.program : 0;
      if (pc >= 0xa9cb8 && pc < 0xa9d3c) { view.setUint32(at(sp + 36), I.program + 0xd7280, true); return true; }
    }
    return false;
  });
  if (!sent) throw new Error('no task waits in the room');
  await page.waitForFunction(() => gameControls.inspect.screen().store === 'shelf', null, { timeout: 20000 });
  await sleep(900);
  const check = async (what, where, words, count) => {
    const s = await state(), got = ['confirm', 'cancel', 'menu', 'square'].map(k => s.buttons[k] && k + ':' + s.buttons[k].word).filter(Boolean).join(' ');
    const tight = Object.values(s.buttons).filter(b => b.room < 4).map(b => b.word), ok = s.store === where && got === words && !tight.length && (count === undefined || s.count === count);
    if (!ok) wrong++;
    console.log(ok ? 'ok  ' : 'FAIL', what.padEnd(34), s.store || s.id, got, s.count + ' rows', tight.length ? 'too wide: ' + tight : '');
    await page.screenshot({ path: `${pictures}/${what.replace(/\W+/g, '_')}_${wide}x${high}.png` });
    return s.buttons;
  };
  const EMPTY = 'confirm:Take cancel:Back', SHELF = EMPTY + ' menu:Basket', BASKET = 'confirm:Return cancel:Back menu:Shelf';
  let b = await check('the shelf', 'shelf', EMPTY);
  for (let i = 0; i < 2; i++) { await touch(b.confirm); await sleep(1500); }
  b = await check('Take, twice', 'shelf', SHELF);
  await touch(b.menu); await sleep(1500);
  b = await check('Basket', 'basket', BASKET, 2);
  await touch(b.confirm); await sleep(1500);
  b = await check('Return', 'basket', BASKET, 1);
  await touch(b.menu); await sleep(1500);
  b = await check('Shelf', 'shelf', SHELF);
  await touch(b.menu); await sleep(1500);
  b = await check('Basket again', 'basket', BASKET, 1);
  await touch(b.cancel); await sleep(1500);
  b = await check('Back from the basket', 'shelf', SHELF);
  await touch(b.menu); await sleep(1500);
  b = await check('Basket a third time', 'basket', BASKET, 1);
  await touch(b.confirm); await sleep(1500);
  b = await check('Return the last one', 'shelf', EMPTY);
} finally { await browser.close(); fs.rmSync(profile, { recursive: true, force: true }); }
console.log(wrong ? wrong + ' faults' : 'no faults');
