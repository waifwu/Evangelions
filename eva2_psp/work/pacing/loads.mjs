// Plays through the waits of the game and notes when each screen came:
//   node loads.mjs <page address> <out.json> [map|battle]
// map: page start, title, scenario 2's bedroom, the living room, the Tokyo-3 map (about 70 s).
// battle: page start, title, scenario 1 into its first battle.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
const [, , address, out, route = 'map'] = process.argv;
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-loads-');
fs.writeFileSync(profile + '/Local State', JSON.stringify({ performance_tuning: { battery_saver_mode: { state: 0 } } }));
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
await page.addInitScript(() => {
  window.marks = [];
  window.mark = what => marks.push([performance.now(), what]);
  // Every change of the game's screen, and a small picture's brightness at each refresh: a wait is dark or still.
  let last;
  // How loud each frame's sound is, as the game hands it to the page.
  window.sounds = [];
  addEventListener('DOMContentLoaded', () => {
    const play = window.Module?.pspAudio;
    if (play) Module.pspAudio = samples => {
      let sum = 0;
      for (let i = 0; i < samples.length; i += 4) sum += samples[i] * samples[i];
      sounds.push([performance.now(), Math.round(Math.sqrt(4 * sum / samples.length))]);
      play(samples);
    };
  });
  const pen = Object.assign(document.createElement('canvas'), { width: 32, height: 18 }).getContext('2d', { willReadFrequently: true });
  window.looks = [];
  window.tasks = [];
  let lastTasks = '';
  const tick = () => {
    try {
      const s = window.T?.screen(), id = s && (typeof s.id === 'number' ? (s.rows ? 'list' : s.text ? 'text' : 'other') : s.id);
      if (id !== last) mark('screen ' + (last = id));
      const I = window.gameControls?.inspect, now = I?.attach() ? I.tasks().map(t => t.pc.toString(16)).join(' ') : '';
      if (now !== lastTasks) tasks.push([performance.now(), lastTasks = now]);
      const canvas = document.getElementById('canvas');
      if (canvas) {
        pen.drawImage(canvas, 0, 0, 32, 18);
        const d = pen.getImageData(0, 0, 32, 18).data;
        let sum = 0, hash = 0;
        for (let i = 0; i < d.length; i += 4) { sum += d[i] + d[i + 1] + d[i + 2]; hash = (hash * 31 + d[i] * 65536 + d[i + 1] * 256 + d[i + 2]) | 0; }
        looks.push([performance.now(), Math.round(sum / 1728), hash]);
      }
    } catch {}
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
});
const save = async () => fs.writeFileSync(out, JSON.stringify(await page.evaluate(() => ({ marks, looks, tasks, sounds, waits: window.Module?.waits, log: window.Module?.loadLog || [],
  net: performance.getEntriesByType('resource').map(r => [r.name.replace(location.origin, ''), r.startTime, r.responseEnd, r.encodedBodySize]) }))));
const limit = setTimeout(async () => { console.log('took too long'); await save(); await page.screenshot({ path: out + '.png' }); await browser.close(); process.exit(1); }, 280000);
await page.addInitScript({ path: fileURLToPath(new URL('helpers.js', import.meta.url)) });
await page.goto(address);
const say = await page.evaluate(async route => {
  const done = what => mark('done: ' + what);
  for (let i = 0; i < 400 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  done('title'); await T.sleep(1500);
  await T.choose(0); mark('chose start');
  await T.until(() => T.screen().id === 'scenarios', 20000); done('scenarios');
  await T.sleep(500);
  if (route === 'battle') {
    await T.choose(0); mark('chose scenario 1');
    T.key('ControlLeft', 'keydown');
    const phase = () => { const I = gameControls.inspect; return I?.attach() ? I.word(I.program + 0x2f9dfc) : 0; };
    let was = 0;
    const end = performance.now() + 200000;
    while (performance.now() < end) {
      if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter');
      const now = phase(); if (now !== was) mark('phase ' + (was = now));
      if (now === 3) break;
      await T.sleep(30);
    }
    done('battle phase');
    for (let i = 0; i < 60; ++i) { await T.sleep(250); if (T.screen().text) await T.tap('Enter'); }
    T.key('ControlLeft', 'keyup');
    return T.screen().id;
  }
  await T.choose(1); mark('chose scenario 2');
  T.key('ControlLeft', 'keydown');
  await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 80000); done('bedroom');
  T.key('ControlLeft', 'keyup');
  await T.free(); mark('free');
  await T.leaveRoom(); done('living room');
  for (const [x, z] of [[-0.8, 5], [-0.8, -2.2], [-1.5, -2.4], [-4, -2.5], [-3.9, 1], [-6.5, 1], [-7.4, 1.3], [-8.4, 1.3]]) await T.goTo(x, z);
  for (let i = 0; i < 4 && !T.map(); ++i) { // on through the open door to "Go Out"
    T.key('KeyW', 'keydown');
    await T.until(() => T.list() || T.map(), 2500);
    T.key('KeyW', 'keyup');
    if (T.list()) { mark('go out'); await T.tap('Enter'); }
    await T.until(T.map, 9000);
  }
  done('map ' + T.map()); await T.sleep(1500);
  return T.screen().id;
}, route);
await save();
clearTimeout(limit);
const marks = JSON.parse(fs.readFileSync(out)).marks;
for (const [t, what] of marks) console.log((t / 1000).toFixed(2).padStart(7), what);
await browser.close();
