// A unit's health bar crossing the bottom edge of the battle screen: do the pictures after it still agree?
//   node bottom_edge.mjs <page address> [<picture folder>]        about 70 s; env SCALE=1..4 (4), SECONDS (3)
// Plays scenario 1 into its first battle and stops at a message, shows the bars that otherwise come with a hit, slides
// the Eva's over the bottom edge and past it, hides them, and compares every refresh with the two before it: a strip of
// 16 lines "takes turns" if it differs from the last picture and not from the one before that.  Fails if any does
// more than a few times (a picture that changes once is not one that takes turns).  The message matters: with little
// moving, a finished picture is shown for two refreshes, and what the next frame does to its buffer is seen in the second.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
const [, , address, folder] = process.argv, SCALE = process.env.SCALE || '4', SECONDS = Number(process.env.SECONDS || 3);
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-edge-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1920, height: 1150 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0], errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (/error|abort/i.test(m.text())) errors.push(m.text().slice(0, 200)); });
await page.addInitScript({ path: fileURLToPath(new URL('helpers.js', import.meta.url)) });
await page.goto(address);
const got = await page.evaluate(async ([SCALE, SECONDS]) => {
  for (let i = 0; i < 400 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1500);
  const size = document.getElementById('scale'); size.value = SCALE; size.dispatchEvent(new Event('change'));
  await T.choose(0);
  await T.until(() => T.screen().id === 'scenarios', 20000);
  await T.sleep(500);
  await T.choose(0);
  T.key('ControlLeft', 'keydown');
  const I = gameControls.inspect, phase = () => I.attach() ? I.word(I.program + 0x2f9dfc) : 0;
  for (const end = performance.now() + 120000; performance.now() < end && phase() !== 3; await T.sleep(30))
    if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter');
  T.key('ControlLeft', 'keyup');
  if (phase() !== 3) return { problem: 'no battle' };
  await T.until(() => T.screen().text, 20000);
  await T.sleep(3000); // until the whole message is there
  // The bars (made at 0x15d6c0): 20 bytes each, two objects at +8 and +12; an object's place beside its unit is at
  // +0x80 and +0x84, bit 0x10 of the word at +0x104 shows it.
  const view = () => new DataView(HEAPU8.buffer), at = a => (Module._pspweb_ram() >>> 0) + (a & 0x1ffffff), D = I.program + 0x1daa00;
  const bars = [...Array(view().getInt32(at(D + 0x15a04c), true)).keys()].map(i => [8, 12].map(k => view().getUint32(at(D + 0x159ef8 + 20 * i + k), true)));
  const show = on => { for (const o of bars.flat()) { const f = view().getUint32(at(o + 0x104), true); view().setUint32(at(o + 0x104), on ? f | 0x10 : f & ~0x10, true); } };
  const put = y => { for (const bar of bars.slice(0, 2)) view().setFloat32(at(bar[1] + 0x84), y, true); };
  const W = 960, H = 544, pen = Object.assign(document.createElement('canvas'), { width: W, height: H }).getContext('2d', { willReadFrequently: true }), canvas = document.getElementById('canvas');
  const compare = seconds => new Promise(done => {
    const past = [], turns = new Array(17).fill(0), by = new Array(17).fill(0), end = performance.now() + seconds * 1000; let refreshes = 0;
    const differ = (a, b, s) => { let sum = 0; for (let i = s * 32 * W * 4, to = i + 32 * W * 4; i < to; i += 8) sum += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]); return sum / (32 * W / 2 * 3); };
    const tick = () => {
      pen.drawImage(canvas, 0, 0, W, H);
      const now = pen.getImageData(0, 0, W, H).data;
      if (past.length === 2) { ++refreshes; for (let s = 0; s < 17; ++s) { const d = differ(now, past[1], s); if (d > 0.15 && differ(now, past[0], s) < d * 0.4) { ++turns[s]; by[s] = Math.max(by[s], +d.toFixed(2)); } } past.shift(); }
      past.push(now);
      if (performance.now() < end) requestAnimationFrame(tick); else done({ refreshes, turns, by });
    };
    requestAnimationFrame(tick);
  });
  const out = { before: await compare(SECONDS) }, was = view().getFloat32(at(bars[0][1] + 0x84), true);
  show(true); put(100); await T.sleep(300);
  out.bar = canvas.toDataURL ? await createImageBitmap(canvas).then(i => { const c = Object.assign(document.createElement('canvas'), { width: i.width, height: i.height }); c.getContext('2d').drawImage(i, 0, 0); return c.toDataURL('image/png'); }) : '';
  for (let y = 40; y <= 180; y += 2) { put(y); await T.sleep(70); }
  put(was); show(false); await T.sleep(500);
  out.after = await compare(SECONDS);
  const kept = []; for (let i = 0; i < 4; ++i) { await new Promise(r => requestAnimationFrame(r)); kept.push(createImageBitmap(canvas)); }
  out.pictures = []; for (const k of kept) { const i = await k, c = Object.assign(document.createElement('canvas'), { width: i.width, height: i.height }); c.getContext('2d').drawImage(i, 0, 0); out.pictures.push(c.toDataURL('image/png')); }
  out.screen = T.screen().id; out.fps = document.getElementById('fps').textContent;
  return out;
}, [SCALE, SECONDS]);
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
if (got.problem) { console.log(got.problem); process.exit(1); }
if (folder) { fs.mkdirSync(folder, { recursive: true }); [got.bar, ...got.pictures].forEach((u, i) => fs.writeFileSync(`${folder}/${i ? 'after' + i : 'bar'}.png`, Buffer.from(u.split(',')[1], 'base64'))); }
for (const when of ['before', 'after']) console.log(`${when.padEnd(6)} ${got[when].refreshes} refreshes, strips taking turns: ${got[when].turns.join(' ')} | by up to ${Math.max(...got[when].by)} of 255`);
console.log(got.screen, '|', got.fps, '|', errors.length ? errors.join('; ') : 'no errors');
process.exit(errors.length || Math.max(...got.after.turns) > 5 ? 1 : 0);
