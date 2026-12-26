// Leaves the running game right after a save and looks whether the storage has the save. The page is closed the way a
// player does it: the browser asks while a save is on its way, and they take a moment to answer. Or it goes back to the
// title, where the start page takes the game off. About a minute, with the game served at 127.0.0.1:8613
// (scripts/serve.sh): node closing.mjs [closing] [going]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';

const SITE = 'http://127.0.0.1:8613/', ROOT = '/game/ms0/PSP/SAVEDATA/';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-saves-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
await browser.addInitScript(() => {
  const root = '/game/ms0/PSP/SAVEDATA/', files = { 'SECURE.BIN': 536032, 'PARAM.SFO': 4912, 'ICON0.PNG': 20000 };
  window.saveAt = (slot, at) => { // returns how long the call took
    while (Date.now() < at);
    const start = performance.now();
    FS.mkdirTree(root + slot);
    for (const name in files) FS.writeFile(root + slot + '/' + name, new Uint8Array(files[name]).map(() => Math.random() * 256));
    const written = performance.now();
    Module.pspSavesChanged();
    return [written - start, performance.now() - written];
  };
});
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
      out[slot] ??= 0;
      if (file) out[slot] += c.value.contents.length;
      c.continue();
    };
  };
}), ROOT);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const WHOLE = 536032 + 4912 + 20000;
let count = 0;
async function settled(frame) { // in its first seconds the page still compiles the game
  await frame.waitForFunction(() => window.gameControls?.inspect.attach() && gameControls.inspect.screen(), null, { timeout: 30000, polling: 100 });
  await sleep(4000);
}
async function start(page) { // the start page with the game in its frame
  await page.evaluate(() => { history.pushState('game', ''); openGame(); });
  const frame = await (await page.waitForSelector('#game')).contentFrame();
  await settled(frame);
  await page.keyboard.press('KeyC'); // a browser only asks on a page that has been used
  return frame;
}
async function trial(how, delay, frame, leave) {
  const slot = 'ULJS00061T' + count++, at = Date.now() + 150;
  const took = frame.evaluate(([slot, at]) => saveAt(slot, at), [slot, at]).catch(() => null);
  while (Date.now() < at + delay) await new Promise(setImmediate);
  const note = await leave() || '';
  await took;
  await sleep(300);
  console.log(`${how} ${delay} ms after the save began: ${(await stored())[slot] === WHOLE ? 'stored' : 'LOST'}${note}`);
}
async function closing() {
  for (const delay of [0, 10, 20, 30, 40, 1000]) {
    const page = await browser.newPage(), closed = page.waitForEvent('close');
    let asked = '';
    page.on('dialog', async dialog => { asked = ', asked'; await sleep(200); await dialog.accept(); });
    await page.goto(SITE + '?timer&fps=60');
    const frame = await start(page);
    await trial('page closed', delay, frame, async () => { await page.close({ runBeforeUnload: true }); await closed; return asked; });
  }
}
async function going() {
  const page = await browser.newPage();
  await page.goto(SITE + '?timer&fps=60');
  for (const delay of [0, 10, 20, 30, 40, 1000]) {
    const frame = await start(page);
    await trial('went back', delay, frame, () => page.evaluate(() => history.back()));
    if (await page.locator('#game').count()) console.log('the game is still there');
  }
  await page.close();
}
const parts = { closing, going }, wanted = process.argv.slice(2);
const limit = setTimeout(() => { console.log('took too long'); browser.close(); }, 240000);
try {
  if (wanted.length) for (const part of wanted) await parts[part]();
  else await Promise.all([closing(), going()]); // two games at a time
} finally {
  clearTimeout(limit);
  await browser.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
