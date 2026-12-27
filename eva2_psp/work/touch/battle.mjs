// Scenario 1 up to its first battle, by touch, then attacks the Angel. Says what the attacks'
// pictures show for buttons, and whether a short tap on Skip ends them.
// Up to three minutes, with the game served at 127.0.0.1:8613: node battle.mjs <folder for pictures> [tap in ms, 0 for none] [how near]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
const pictures = process.argv[2], tapFor = Number(process.argv[3] ?? 60);
fs.mkdirSync(pictures, { recursive: true });
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-battle-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 852, height: 393 }, hasTouch: true, isMobile: true,
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage(), sleep = ms => new Promise(r => setTimeout(r, ms));
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8613/index.html?direct&touch&fps=60');
await page.waitForFunction(() => window.gameTouch?.follow && gameControls.inspect.attach(), null, { timeout: 60000 });
const cdp = await page.context().newCDPSession(page);
const down = (x, y, id = 1) => cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y, id }] });
const to = (x, y, id = 1) => cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x, y, id }] });
const up = () => cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
const touch = async (b, ms = 70) => { await down(b.x, b.y); await sleep(ms); await up(); };
const state = () => page.evaluate(() => {
  const s = gameControls.inspect.screen(), box = e => { const b = e.getBoundingClientRect(); return { x: b.left + b.width / 2, y: b.top + b.height / 2 }; }, buttons = {};
  for (const b of document.querySelectorAll('#pad .button:not([hidden])')) buttons[b.className.split(' ')[1]] = { ...box(b), word: b.textContent };
  const c = document.getElementById('canvas').getBoundingClientRect(), w = s.walk;
  return { id: typeof s.id === 'number' ? 'list' : s.id, pc: (s.pc || 0).toString(16), hold: !!s.hold, cursor: s.cursor, buttons, now: performance.now(),
    rows: (s.rows || []).filter(r => !r.off).map(r => ({ index: r.index, x: c.left + (r.x + r.w / 2) * c.width / 480, y: c.top + (r.y + r.h / 2) * c.height / 272 })),
    turn: w && w.turns ? all().map(p => { const dx = p.x - w.from.x, dz = p.z - w.from.z, l = Math.hypot(dx, dz) || 1; return { id: p.id, enemy: p.enemy, kind: p.kind, x: (dz * w.heading.x - dx * w.heading.z) / l, y: -(dx * w.heading.x + dz * w.heading.z) / l, d: l }; }) : null };
  function all() { // also those behind the camera, which the screen does not have
    const I = gameControls.inspect, out = [];
    for (let u = I.word(I.program + 0x3e7390), n = 0; u >= 0x08800000 && u < 0x0a000000 && n < 64; ++n, u = I.word(u))
      out.push({ id: u, kind: I.half(u + 4), enemy: !!(I.byte(u + 0xc) & 8), x: -I.float(u + 0x60), z: -I.float(u + 0x68) });
    return out;
  }
});
const end = Date.now() + 170000, seen = {};
let angel = 0;
let n = 0, battle = 0, attacks = 0;
const shot = async name => page.screenshot({ path: `${pictures}/${String(n++).padStart(2, '0')}_${name}.png` });
while (Date.now() < end && attacks < 1) {
  const s = await state(), b = s.buttons;
  const look = s.id + ' ' + s.pc + ' [' + Object.entries(b).map(([k, v]) => k + ':' + v.word).join(' ') + ']';
  if (battle && s.id !== 'other' && !seen[look]) { seen[look] = 1; console.log(((Date.now() - battle) / 1000).toFixed(0).padStart(4) + ' s', look); await shot(s.id + '_' + s.pc); }
  if (s.id === 'attack') {
    await sleep(500); // some of it is seen first
    const before = await state();
    if (before.id !== 'attack') continue;
    if (tapFor) await touch(before.buttons.cancel, tapFor); // 0: how long it lasts by itself
    const gone = await page.evaluate(async pc => { const t = performance.now(); while (performance.now() - t < 15000) { const s = gameControls.inspect.screen(); if (s.id !== 'attack' || s.pc.toString(16) !== pc) return performance.now() - t; await new Promise(r => setTimeout(r, 10)); } return null; }, before.pc);
    console.log('      attack at', before.pc, before.hold ? '(cross has to be held)' : '', 'after a tap of', tapFor, 'ms:', gone === null ? 'still there after 15 s' : 'over in ' + gone.toFixed(0) + ' ms');
    attacks++;
    continue;
  }
  if (b.skip) { await touch(b.skip, 700); continue; }
  if (s.id === 'battle') {
    if (!battle) { battle = Date.now(); console.log('in the battle', (s.turn || []).map(u => u.kind + (u.enemy ? '!' : '') + ' ' + u.d.toFixed(0)).join(', ')); }
    const enemy = (s.turn || []).find(u => u.kind !== 17 && u.kind !== 2); // not the aeroplanes and not the Eva itself
    if (enemy && enemy.id !== angel) { angel = enemy.id; console.log('      the Angel is', enemy.d.toFixed(1), 'away'); }
    const near = s.turn && s.turn.find(u => u.id === angel);
    if (!near) { await sleep(300); continue; }
    // The Angel is far and the cable is short: for the test it is put in front of the Eva.
    await page.evaluate(([angel, far]) => {
      const I = gameControls.inspect, w = I.screen().walk, view = new DataView(HEAPU8.buffer), at = a => Module._pspweb_ram() + (a & 0x1ffffff);
      if (!w) return;
      view.setFloat32(at(angel + 0x60), -(w.from.x + w.heading.x * far), true);
      view.setFloat32(at(angel + 0x68), -(w.from.z + w.heading.z * far), true);
    }, [angel, Number(process.argv[4] || 1.2)]);
    await sleep(500);
    const next = await state();
    if (next.id === 'battle' && next.buttons.confirm) await touch(next.buttons.confirm);
    await sleep(600);
    continue;
  }
  if (s.id === 'list' && battle) { // the first row that is not the one tried last
    const row = s.rows.sort((a, c) => a.y - c.y)[0];
    if (row) { console.log('      list of', s.rows.length); await shot('list'); await touch(row); }
    await sleep(700);
    continue;
  }
  if (s.id === 'map' && battle && /^To/.test(b.menu?.word || '') === false) { await touch(b.confirm); await sleep(400); continue; }
  if (s.id === 'map' || s.id === 'unit') { if (b.cancel) await touch(b.cancel); await sleep(400); continue; }
  if (b.confirm) await touch(b.confirm);
  await sleep(300);
}
console.log(attacks + ' attacks');
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
