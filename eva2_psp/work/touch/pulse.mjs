// The pulse check (SUCCESS ZONE) at the size of a phone: what the ends of its bars say, and which button a tap on each bar sends.
// It is started from PRESS START by sending the waiting task into the game's own routine (0x17ddf4).
// With the game served at 127.0.0.1:8613: node pulse.mjs <folder for pictures> <web folder whose scripts to use> [wide] [high] [gamepad]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
const [pictures, web, wide = 852, high = 393, gamepad] = process.argv.slice(2);
fs.mkdirSync(pictures, { recursive: true });
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-pulse-'), sleep = ms => new Promise(r => setTimeout(r, ms));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: +wide, height: +high }, hasTouch: true, isMobile: true,
  deviceScaleFactor: 2, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
try {
  const page = browser.pages()[0] || await browser.newPage();
  for (const name of ['controls.js', 'touch.js', 'touch.css'])
    await page.route('**/' + name + '*', route => route.fulfill({ path: web + '/' + name, contentType: name.endsWith('css') ? 'text/css' : 'text/javascript',
      headers: { 'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Resource-Policy': 'same-origin' } }));
  page.on('pageerror', e => console.log('pageerror', e.message));
  await page.goto('http://127.0.0.1:8613/index.html?direct&touch');
  await page.waitForFunction(() => window.gameTouch?.follow && gameControls.inspect.attach() && gameControls.inspect.tasks().some(t => t.pc === 0x18800), null, { timeout: 90000 });
  console.log(await page.evaluate(() => {
    const I = gameControls.inspect, P = I.program, view = new DataView(HEAPU8.buffer), at = a => Module._pspweb_ram() + (a & 0x1ffffff);
    const get = a => view.getUint32(at(a), true), set = (a, v) => view.setUint32(at(a), v >>> 0, true), setf = (a, v) => view.setFloat32(at(a), v, true);
    const text = (a, s) => { for (let i = 0; i <= s.length; i++) view.setUint8(at(a + i), s.charCodeAt(i) || 0); };
    // What the game was sent, frame by frame
    const was = Module.pspInput; window.sent = []; let last = 0;
    Module.pspInput = function () { const r = was.apply(this, arguments), b = get(P + 0x353e10) & 0xffff; if (b !== last && b) sent.push(b); last = b; return r; };
    let task = get(P + 0x306814), found = 0;
    for (let n = 0; task >= 0x08800000 && n < 64; n++, task = get(task + 0x6c)) {
      const sp = get(task + 32);
      if (sp >= 0x08800000 && get(sp + 36) - P !== 0x6e4e8) { found = task; break; }
    }
    if (!found) return 'no task to send';
    const S = get(found + 32), frame = S + 96 - 592, B = frame - 96, old = [], C = P + 0x32d484;
    for (let i = 0; i < 24; i++) old.push(get(S + i * 4));
    for (let i = 0; i < 0xa8; i += 4) set(C + i, 0);
    text(C, 'Training'); set(C + 0x2c, 60); set(C + 0x30, 0); text(C + 0x34, 'Skill'); set(C + 0x60, 100); text(C + 0x64, 'Hard'); set(C + 0x90, 100);
    [0.5, 0.5, 0.5, 0.3, 0.3].forEach((v, i) => setf(C + 0x94 + i * 4, v));
    old.forEach((v, i) => set(B + i * 4, v));
    set(B, C); set(B + 36, P + 0x17ddf4);
    set(frame + 576, old[0]); set(frame + 580, old[1]); set(frame + 584, old[9]);
    set(found + 32, B);
    return 'pulse check started';
  }));
  await page.waitForFunction(() => gameControls.inspect.screen().id === 'timing', null, { timeout: 30000 });
  if (gamepad) await page.evaluate(() => { const f = gameControls.frame; let n = 0; gameControls.frame = i => f(n++ < 3 ? { ...i, buttons: 0x100 } : i); }); // SELECT for a moment
  await sleep(1500);
  const name = `${pictures}/pulse_${wide}x${high}${gamepad ? '_gamepad' : ''}.png`;
  await page.screenshot({ path: name });
  if (!gamepad) {
    const box = await page.evaluate(() => { const c = document.getElementById('canvas').getBoundingClientRect(); return { x: c.left, y: c.top, w: c.width, h: c.height }; });
    const cdp = await page.context().newCDPSession(page);
    const names = { 0x1000: 'triangle', 0x2000: 'circle', 0x4000: 'cross' };
    for (const [bar, y, want] of [['top', 103, 0x1000], ['middle', 138, 0x2000], ['bottom', 173, 0x4000]])
      for (const x of [20, 240, 460]) { // on its left end, in its middle and on its right end
        await page.evaluate(() => { sent.length = 0; });
        const spot = { x: box.x + x / 480 * box.w, y: box.y + y / 272 * box.h, id: 1 };
        await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [spot] });
        await sleep(60);
        await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
        await sleep(350);
        const [got, id] = await page.evaluate(() => [sent.slice(), gameControls.inspect.screen().id]);
        console.log(got.length === 1 && got[0] === want ? 'ok  ' : 'FAIL', bar.padEnd(7), 'at', x, '->', got.map(b => names[b] || b.toString(16)).join(' ') || '(nothing)', id === 'timing' ? '' : 'on screen ' + id);
      }
  }
  await page.screenshot({ path: name.replace('.png', '_after.png') });
  console.log(name);
} finally { await browser.close(); fs.rmSync(profile, { recursive: true, force: true }); }
