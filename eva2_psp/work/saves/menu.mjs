// Saves and loads through the game's own menus, with the game open in two tabs: the first walks Shinji out of the
// apartment to the Tokyo-3 map and saves there, the second loads that save and saves in another place, then the first
// saves once more. All three saves have to be there in both tabs, in the storage and after a new start.
// A minute and a half, with the game served at 127.0.0.1:8613 (scripts/serve.sh): node menu.mjs [folder for pictures]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';

const SITE = 'http://127.0.0.1:8613/', ROOT = '/game/ms0/PSP/SAVEDATA/', pictures = process.argv[2];
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-saves-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
let closing;
const close = () => closing ??= browser.close();
const limit = setTimeout(async () => { console.log('took too long'); await pictureAll(); close(); }, 240000);
const sleep = ms => new Promise(r => setTimeout(r, ms));

await browser.addInitScript(root => {
  const T = window.T = {
    key(code, type) { document.getElementById('canvas').dispatchEvent(new KeyboardEvent(type, { code, key: code, bubbles: true, cancelable: true })); },
    sleep: ms => new Promise(r => setTimeout(r, ms)),
    async until(f, ms = 5000) { for (const end = performance.now() + ms; performance.now() < end; await T.sleep(30)) { const r = f(); if (r) return r; } return null; },
    async tap(code, ms = 90) { T.key(code, 'keydown'); await T.sleep(ms); T.key(code, 'keyup'); await T.sleep(ms); },
    screen() { const I = window.gameControls?.inspect; return I?.attach() && I.screen() || {}; },
    room() { return /^room/.test(T.screen().id); },
    map() { const I = gameControls.inspect, s = T.screen(); return typeof s.id === 'number' && I.word(s.id + 0x94) === I.program + 0xdb478; },
    list() { const s = T.screen(); return typeof s.id === 'number' && !!s.rows && !T.map(); },
    saves() { return document.getElementById('saves').open; },
    // Ends talks and lists until Shinji can walk.
    async free(ms = 30000) {
      for (const end = performance.now() + ms; performance.now() < end;) {
        if (T.map()) return true;
        if (T.room()) { await T.sleep(350); if (T.room()) return true; continue; }
        const s = T.screen(), id = s.id;
        if (s.text) { await T.tap('Enter'); continue; }
        await T.tap('Backspace');
        await T.until(() => T.screen().id !== id, 600);
        if (T.screen().id === id && s.rows) await T.tap('Enter');
      }
      return false;
    },
    async goTo(x, z, ms = 12000) {
      const held = new Set(), hold = keys => { for (const k of held) if (!keys.includes(k)) { T.key(k, 'keyup'); held.delete(k); } for (const k of keys) if (!held.has(k)) { T.key(k, 'keydown'); held.add(k); } };
      let best = 1e9, since = performance.now();
      for (const end = performance.now() + ms; performance.now() < end; await T.sleep(40)) {
        if (T.map()) break;
        const w = T.room() && T.screen().walk;
        if (!w) { hold([]); await T.free(); since = performance.now(); continue; }
        const dx = x - w.from.x, dz = z - w.from.z, d = Math.hypot(dx, dz), h = w.heading, l = Math.hypot(h.x, h.z);
        if (d < 0.25) { hold([]); return true; }
        if (d < best - 0.05) { best = d; since = performance.now(); } else if (performance.now() - since > 1500) break;
        const right = (dz * h.x - dx * h.z) / l, up = (dx * h.x + dz * h.z) / l, keys = [];
        if (Math.abs(right) > 0.38 * d) keys.push(right > 0 ? 'KeyD' : 'KeyA');
        if (Math.abs(up) > 0.38 * d) keys.push(up > 0 ? 'KeyW' : 'KeyS');
        hold(keys);
      }
      hold([]);
      const w = T.screen().walk;
      return w ? [w.from.x.toFixed(1), w.from.z.toFixed(1), T.screen().id].join(' ') : String(T.screen().id);
    },
    // The row `index` of the list that is open.
    async choose(index) {
      for (let i = 0; i < 20 && T.screen().cursor !== index; ++i) { await T.tap(T.screen().cursor < index ? 'ArrowDown' : 'ArrowUp'); await T.sleep(80); }
      if (T.screen().cursor !== index) return false;
      await T.tap('Enter');
      return true;
    },
    files() {
      const out = {};
      for (const slot of FS.readdir(root)) if (slot[0] !== '.') out[slot] = FS.readdir(root + slot).filter(n => n[0] !== '.').map(n => FS.stat(root + slot + '/' + n).size).reduce((a, b) => a + b, 0);
      return out;
    }
  };
}, ROOT);

const plain = await browser.newPage();
await plain.goto(SITE + 'look.css');
const stored = () => plain.evaluate(root => new Promise((resolve, reject) => {
  const request = indexedDB.open(root.slice(0, -1));
  request.onerror = () => reject(request.error);
  request.onsuccess = () => {
    const out = {}, db = request.result;
    db.transaction('FILE_DATA').objectStore('FILE_DATA').openCursor().onsuccess = e => {
      const c = e.target.result;
      if (!c) { db.close(); resolve(out); return; }
      const [slot, file] = c.key.slice(root.length).split('/');
      if (file) out[slot] = (out[slot] || 0) + c.value.contents.length;
      c.continue();
    };
  };
}), ROOT);
let pictured = 0;
const picture = async (page, name) => { if (pictures) await page.screenshot({ path: `${pictures}/menu_${pictured++}_${name}.png` }); };
const pictureAll = async () => { if (pictures) for (const page of browser.pages()) await page.screenshot({ path: `${pictures}/menu_fail_${pictured++}.png` }).catch(() => {}); };
const start = async () => {
  const page = await browser.newPage();
  page.on('console', m => { if (/^saves:/.test(m.text())) console.log(m.text()); });
  page.on('pageerror', e => console.log(e.message));
  await page.goto(SITE + 'index.html?direct&timer&fps=60');
  assert(await page.evaluate(async () => {
    // Select opens the title's menu and does nothing in it. Enter would choose there if it comes too late.
    for (let i = 0; i < 100 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(250); }
    return T.screen().id === 'title';
  }), 'the title');
  return page;
};
const began = Date.now(), clock = () => `${Math.round((Date.now() - began) / 1000)} s`.padStart(5);
const toRoom = async page => {
  assert(await page.evaluate(async () => {
    await T.sleep(500);
    await T.choose(0);
    await T.until(() => T.screen().id === 'scenarios', 20000);
    await T.sleep(500);
    await T.choose(1);
    T.key('ControlLeft', 'keydown'); // hurries the opening along
    await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 80000);
    T.key('ControlLeft', 'keyup');
    return T.free();
  }), 'the room');
  console.log(clock(), '    in the room');
};
const toMap = async page => {
  const way = await page.evaluate(async () => {
    const out = [], go = async (x, z) => { const r = await T.goTo(x, z); if (r !== true) out.push(`(${x}, ${z}): ${r}`); };
    for (let i = 0; i < 4 && T.screen().id === 'room4'; ++i) { // the sliding door: "Open Fusum", then through it
      await go(-2.25, 6);
      await T.tap('Enter');
      if (await T.until(T.list, 1200)) await T.tap('Enter');
      await T.sleep(2500);
      T.key('KeyW', 'keydown');
      await T.until(() => T.room() && T.screen().id !== 'room4', 3000);
      T.key('KeyW', 'keyup');
      await T.free();
    }
    out.push(T.screen().id);
    for (const [x, z] of [[-0.8, 5], [-0.8, -2.2], [-1.5, -2.4], [-4, -2.5], [-3.9, 1], [-6.5, 1], [-7.4, 1.3], [-8.4, 1.3]]) await go(x, z);
    for (let i = 0; i < 4 && !T.map(); ++i) { // on through the open door to "Go Out"
      T.key('KeyW', 'keydown');
      await T.until(() => T.list() || T.map(), 2500);
      T.key('KeyW', 'keyup');
      if (T.list()) { await T.sleep(200); await T.tap('Enter'); await T.until(T.map, 8000); }
      if (!T.map()) { await T.free(); await go(-8.4, 1.3); }
    }
    return { map: T.map(), out };
  });
  await picture(page, 'map');
  assert(way.map, 'the map: ' + way.out.join('; '));
  console.log(clock(), '    on the Tokyo-3 map');
};
// "Save Data" in the menu of the map, then the place `slot` in the page's list. Returns what the list shows.
const save = async (page, slot) => {
  assert(await page.evaluate(async () => {
    await T.sleep(500);
    for (let i = 0; i < 4 && !T.list(); ++i) { await T.tap('Escape'); await T.until(T.list, 1500); }
    await T.sleep(400);
    await T.choose(6);
    return T.until(T.saves, 6000);
  }), 'the list of saves');
  const shown = await page.evaluate(() => [...document.querySelectorAll('#saves-list .slot b')].map(b => b.textContent));
  await picture(page, 'save');
  await page.evaluate(async slot => {
    const rows = document.querySelectorAll('#saves-list .slot');
    if (!rows[slot].classList.contains('sel')) rows[slot].click();
    document.getElementById('saves-ok').click();
  }, slot);
  const name = 'ULJS00061_USR000' + slot;
  assert(await page.evaluate(name => T.until(() => T.files()[name] > 500000, 8000), name), 'the game wrote ' + name);
  await sleep(700);
  await page.evaluate(() => T.free(8000));
  return shown;
};
const load = async page => { // "Load Data" on the title, the first save
  assert(await page.evaluate(async () => { await T.sleep(500); await T.choose(1); return T.until(T.saves, 8000); }), 'the list to load from');
  const shown = await page.evaluate(() => [...document.querySelectorAll('#saves-list .slot')].map(s => s.innerText.replace(/\s*\n\s*/g, ' | ')));
  await picture(page, 'load');
  return shown;
};
const check = (what, ok, more = '') => { console.log(`${clock()} ${ok ? 'ok  ' : 'FAIL'} ${what}${more && ': ' + more}`); if (!ok) process.exitCode = 1; };
try {
  const a = await start();
  await toRoom(a);
  await toMap(a);
  const b = await start(); // not while the first walks: loading slows the other tab down, and Shinji with it
  const first = await save(a, 0);
  let now = await stored();
  check('a save made in the game\'s menu is stored', now.ULJS00061_USR0000 > 500000 && first.every(name => name === 'New save'), JSON.stringify(now));

  const offered = await load(b);
  check('the other tab offers it without a new start', offered.length === 1 && !/New save/.test(offered[0]), offered.join(' / '));
  await b.evaluate(() => document.getElementById('saves-ok').click());
  check('and loads it', await b.evaluate(() => T.until(T.map, 20000)));
  await picture(b, 'loaded');
  const second = await save(b, 1);
  const third = await save(a, 2);
  check('each tab\'s list has what the other saved', /World/.test(second[0]) && third.filter(name => name !== 'New save').length === 2, JSON.stringify([second.slice(0, 3), third.slice(0, 4)]));
  now = await stored();
  const [inA, inB] = await Promise.all([a, b].map(page => page.evaluate(() => T.files())));
  const three = ['ULJS00061_USR0000', 'ULJS00061_USR0001', 'ULJS00061_USR0002'];
  check('all three are stored whole, and in both tabs', three.every(name => now[name] > 500000 && inA[name] === now[name] && inB[name] === now[name]), JSON.stringify(now));
  await Promise.all([a.close(), b.close()]);
  const again = await load(await start());
  check('and offered after a new start', again.length === 3, again.join(' / '));
} catch (e) {
  console.log('FAIL ' + e.message);
  process.exitCode = 1;
  if (!closing) await pictureAll();
}
clearTimeout(limit);
await close();
fs.rmSync(profile, { recursive: true, force: true });
