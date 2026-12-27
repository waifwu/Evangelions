// Imports saves into the running game, twice, with the game open in a second tab: what is open in the imported clear
// file is open in both games at once, and neither the import nor the next scenario that opens takes anything away.
// node unlocks.mjs, with the game served at 127.0.0.1:8613 (scripts/serve.sh)
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';

const SITE = 'http://127.0.0.1:8613/';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-saves-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const limit = setTimeout(() => { console.log('took too long'); browser.close(); }, 240000);
const sleep = ms => new Promise(r => setTimeout(r, ms));
const until = async (what, f, ms = 10000) => {
  for (const start = Date.now(); Date.now() - start < ms; await sleep(100)) if (await f()) return;
  throw new Error('never: ' + what);
};
const bits = (...numbers) => numbers.reduce((all, n) => all | 1 << n, 0);
// A ZIP as the page's own export makes it, with a clear file in it.
function clearFile(open, cleared) {
  const data = Buffer.alloc(0x44);
  data.writeUInt32LE(0x20051125, 0); data.writeUInt32LE(cleared, 0xc); data.writeUInt32LE(3, 0x10);
  data.writeUInt32LE(open, 0x20); data.writeUInt32LE(0x82de0, 0x40);
  fs.mkdirSync(profile + '/zip/ULJS00061_SYS', { recursive: true });
  fs.writeFileSync(profile + '/zip/ULJS00061_SYS/SECURE.BIN', data);
  fs.rmSync(profile + '/saves.zip', { force: true });
  execFileSync('zip', ['-qr', '../saves.zip', '.'], { cwd: profile + '/zip' });
  return profile + '/saves.zip';
}
const state = page => page.evaluate(() => {
  const I = gameControls.inspect, P = I.program, HEADER = P + 0x353e50, SYSTEM = P + 0x2f214c;
  I.attach();
  let file = [0, 0];
  try { const d = FS.readFile('/game/ms0/PSP/SAVEDATA/ULJS00061_SYS/SECURE.BIN'), v = new DataView(d.buffer, d.byteOffset); file = [v.getUint32(0x20, true), v.getUint32(0xc, true)]; } catch (e) {}
  return { header: [I.word(HEADER + 0x20), I.word(HEADER + 0xc)], system: [I.word(SYSTEM + 0x20), I.word(SYSTEM + 0xc)], file, phase: I.int(P + 0x2f9dfc), screen: I.screen()?.id, rows: I.screen()?.count };
});
const has = async (page, open, cleared) => {
  let s;
  await until('open ' + open.toString(2), async () => { s = await state(page); return [s.header, s.system, s.file].every(([o, c]) => o === open && c === cleared); }, 20000).catch(() => {}); // it takes a second, but a busy computer can stand still for several
  assert.deepEqual([s.header, s.system, s.file], [[open, cleared], [open, cleared], [open, cleared]]);
};
// Select opens the title's menu and does nothing in it. Enter would choose there if the page answers late.
const title = page => until('the title', async () => {
  const s = await page.evaluate(() => window.gameControls?.inspect.attach() && gameControls.inspect.screen()?.id).catch(() => null);
  if (s && s !== 'title') { await page.keyboard.press('KeyO'); await sleep(400); }
  return s === 'title';
}, 90000);
const game = async () => {
  const page = await browser.newPage();
  page.on('console', m => { if (/^(saves|unlocks):/.test(m.text())) console.log(m.text()); });
  page.on('pageerror', e => console.log(e.message));
  await page.goto(SITE + 'index.html?direct&timer&fps=60');
  await title(page);
  return page;
};
try {
  const [a, b] = await Promise.all([game(), game()]);
  console.log('at the title', JSON.stringify(await state(a)));

  // The import, at the title: 1 to 9 open, 1 and 2 cleared
  await a.setInputFiles('#import-file', clearFile(bits(1, 2, 3, 4, 5, 6, 7, 8, 9), bits(1, 2)));
  await has(a, bits(1, 2, 3, 4, 5, 6, 7, 8, 9), bits(1, 2));
  await has(b, bits(1, 2, 3, 4, 5, 6, 7, 8, 9), bits(1, 2));
  console.log('ok   the imported scenarios are open in both games');
  await a.keyboard.press('Enter');
  await until('the scenario list', async () => (await state(a)).screen === 'scenarios');
  await sleep(600);
  console.log('     the scenario list has', (await state(a)).rows, 'rows');

  // Another import with less in it takes nothing away
  await a.setInputFiles('#import-file', clearFile(bits(1, 2, 3, 4, 12), bits(3)));
  await has(a, bits(1, 2, 3, 4, 5, 6, 7, 8, 9, 12), bits(1, 2, 3));
  await has(b, bits(1, 2, 3, 4, 5, 6, 7, 8, 9, 12), bits(1, 2, 3));
  console.log('ok   an import with less in it takes nothing away');

  // A scenario that opens while playing: Shinji gets close to somebody. The other game is at its title meanwhile.
  await a.keyboard.press('ArrowDown'); await sleep(500);
  await a.keyboard.press('Enter');
  await a.keyboard.down('Control');
  await until('the room', async () => { const s = await state(a); if (s.screen === 'scenarios') { await a.keyboard.press('Enter'); await sleep(500); } return s.phase === 2; }, 60000);
  await sleep(1500);
  await a.keyboard.up('Control');
  const opened = await a.evaluate(() => {
    const I = gameControls.inspect, P = I.program, player = I.int(P + 0x3be400), before = I.word(P + 0x353e50 + 0x20);
    const view = new DataView(HEAPU8.buffer), put = (address, value) => view.setInt16(Module._pspweb_ram() + (address & 0x1ffffff), value, true);
    for (let other = 4; other <= 16; other++) {
      const number = I.int(P + 0x1b121c + other * 4);
      if (other === player || before >> number & 1) continue;
      for (const [x, y] of [[player, other], [other, player]]) { const at = P + 0x352850 + x * 0x1a50 + y * 0x174; put(at, 800); put(at + 2, 800); }
      return { player, other, number };
    }
  });
  console.log('     made friends:', JSON.stringify(opened));
  await has(a, bits(1, 2, 3, 4, 5, 6, 7, 8, 9, 12, opened.number), bits(1, 2, 3));
  await has(b, bits(1, 2, 3, 4, 5, 6, 7, 8, 9, 12, opened.number), bits(1, 2, 3));
  console.log('ok   a scenario that opens while playing is added to the imported ones, in both games');

  // And after a new start
  await a.close();
  await b.reload();
  await title(b);
  await has(b, bits(1, 2, 3, 4, 5, 6, 7, 8, 9, 12, opened.number), bits(1, 2, 3));
  console.log('ok   all of them are open after a new start');
} finally {
  clearTimeout(limit);
  await browser.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
