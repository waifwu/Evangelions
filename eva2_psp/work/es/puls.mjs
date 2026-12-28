// The pulse check (SUCCESS ZONE) with a keyboard: what the ends of its bars say, and which button each key sends.
// Started like work/touch/pulse.mjs. With the game served at 127.0.0.1:8613: node pulse_keys.mjs <folder for pictures> <name> [stored keys as JSON]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
const [pictures, name, stored] = process.argv.slice(2);
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-pulse-'), sleep = ms => new Promise(r => setTimeout(r, ms));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 720 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
try {
  const page = browser.pages()[0] || await browser.newPage();
  if (stored) await page.addInitScript(text => { if (!localStorage.getItem('eva2-controls')) localStorage.setItem('eva2-controls', text); }, stored);
  page.on('pageerror', e => console.log('pageerror', e.message));
  await page.goto('http://127.0.0.1:8623/?language=es');
  await sleep(800);
  await page.evaluate(() => openGame()); // in its frame, as Start Game does after the opening
  const game = await (await page.waitForSelector('#game')).contentFrame();
  await game.waitForFunction(() => window.gameControls?.inspect && gameControls.inspect.attach() && gameControls.inspect.tasks().some(t => t.pc === 0x18800), null, { timeout: 45000 });
  console.log(await game.evaluate(() => {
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
    text(C, 'Entrenamiento'); set(C + 0x2c, 60); set(C + 0x30, 0); text(C + 0x34, 'Habilidad'); set(C + 0x60, 100); text(C + 0x64, 'Muy dif\x7ccil'); set(C + 0x90, 100);
    [0.5, 0.5, 0.5, 0.3, 0.3].forEach((v, i) => setf(C + 0x94 + i * 4, v));
    old.forEach((v, i) => set(B + i * 4, v));
    set(B, C); set(B + 36, P + 0x17ddf4);
    set(frame + 576, old[0]); set(frame + 580, old[1]); set(frame + 584, old[9]);
    set(found + 32, B);
    return 'pulse check started';
  }));
  await game.waitForFunction(() => gameControls.inspect.screen().id === 'timing', null, { timeout: 30000 });
  await sleep(1200);
  await page.evaluate(() => focusGame());
  await page.screenshot({ path: `${pictures}/${name}.png` });
  console.log(name, 'B does:', await game.evaluate(() => gameBindings.of('KeyB').join()), '| keys for it:', await game.evaluate(() => ['Escape', 'KeyB'].filter(k => gameBindings.has('escape', k)).join()));
  const names = { 0x1000: 'triangle', 0x2000: 'circle', 0x4000: 'cross' };
  for (const [key, want] of [['KeyB', 'cross'], ['Escape', 'cross'], ['KeyV', 'triangle'], ['Enter', 'circle']]) {
    await game.evaluate(() => { sent.length = 0; });
    const before = await game.evaluate(() => gameControls.inspect.screen().id);
    await page.keyboard.down(key); await sleep(60); await page.keyboard.up(key); await sleep(350);
    const got = (await game.evaluate(() => sent.slice())).map(b => names[b] || b.toString(16)).join(' ') || '(nothing)';
    console.log(got === want ? 'ok   ' : 'other', name, key, '->', got, 'on', before);
  }
} finally { await browser.close(); fs.rmSync(profile, { recursive: true, force: true }); }
