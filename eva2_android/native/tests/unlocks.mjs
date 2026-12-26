// unlocks.cpp for the browser version's script: node unlocks.mjs <web folder>
import fs from 'node:fs';
import vm from 'node:vm';

const web = process.argv[2];
const P = 0x8804000, HEADER = P + 0x353e50, SYSTEM = P + 0x2f214c, MAGIC = 0x20051125, OPEN = 0x20, CLEARED = 0xc;
const BASE = 16, SEVENTEEN = 0x3fffe, ALL = 0x7fffe, FILE = '/game/ms0/PSP/SAVEDATA/ULJS00061_SYS/SECURE.BIN';
let wrong = 0, all = 0;
function check(ok, what) {
  all++;
  if (!ok) wrong++;
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
}
const element = () => ({ style: {}, classList: { contains: () => false }, addEventListener() {}, setAttribute() {}, append() {}, parentNode: { append() {}, style: {} } });

function start(open) {
  const heap = new Uint8Array(BASE + 0x2000000), view = new DataView(heap.buffer), at = address => BASE + (address & 0x1ffffff);
  const g = { files: {}, broken: false, warned: 0, shown: [], stored: 0 };
  let every = null;
  const window = {};
  Object.assign(window, {
    window, console: { warn: () => { g.warned++; }, log() {} }, HEAPU8: heap, TextEncoder, TextDecoder, performance: { now: () => 0 }, addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }),
    document: { body: element(), documentElement: {}, createElement: () => Object.defineProperty(element(), 'textContent', { set: text => g.shown.push(text) }), addEventListener() {}, getElementById: element, querySelector: element, querySelectorAll: () => [] },
    navigator: { languages: ['en'] }, location: { search: '' }, localStorage: { getItem: () => null }, getComputedStyle: () => ({ position: 'static' }), setTimeout: () => 0, clearTimeout() {}, setInterval: work => { every = work; },
    Module: { _pspweb_ram: () => BASE, canvas: element(), pspSavesChanged: () => { g.stored++; } },
    FS: {
      readFile: path => { if (!g.files[path]) throw new Error('none'); return g.files[path]; },
      writeFile: (path, data) => { g.files[path] = new Uint8Array(0); if (g.broken) throw new Error('no room'); g.files[path] = Uint8Array.from(data); }, // it is cut to nothing first
      rename: (from, to) => { g.files[to] = g.files[from]; delete g.files[from]; }, mkdirTree() {}
    }
  });
  vm.createContext(window);
  for (const name of ['words.js', 'bindings.js', 'controls.js', 'unlocks.js']) vm.runInContext(fs.readFileSync(web + '/' + name, 'utf8'), window, { filename: name });
  const set = (address, value) => view.setUint32(at(address), value, true);
  set(P + 0x2f9dfc, 2); set(P + 0x3be400, 1); set(P + 0x3be408, 1);
  for (let other = 4; other <= 16; other++) set(P + 0x1b121c + other * 4, other + 1);
  for (const place of [HEADER, SYSTEM]) { set(place, MAGIC); set(place + OPEN, open); }
  g.word = address => view.getUint32(at(address), true);
  g.write = (open, cleared) => { const data = new DataView(new ArrayBuffer(0x44)); data.setUint32(0, MAGIC, true); data.setUint32(OPEN, open, true); data.setUint32(CLEARED, cleared, true); g.files[FILE] = new Uint8Array(data.buffer); };
  g.there = offset => { const data = g.files[FILE]; return data && data.length === 0x44 ? new DataView(data.buffer).getUint32(offset, true) : 0; };
  g.look = times => { while (times-- > 0) every(); };
  g.open = bits => g.word(HEADER + OPEN) === bits && g.word(SYSTEM + OPEN) === bits && g.there(OPEN) === bits;
  g.like = other => { for (const [a, b] of [[1, other], [other, 1]]) for (const offset of [0, 2]) view.setInt16(at(P + 0x352850 + a * 0x1a50 + b * 0x174 + offset), 900, true); };
  return g;
}

{
  const g = start(0x3fe);
  g.write(0x3fc1e, 6);
  g.look(3);
  check(g.open(ALL), '10 to 17 from the file and 1 to 9 from memory: that opens 18, in memory and in the file');
  check(g.there(CLEARED) === 6 && g.word(SYSTEM + CLEARED) === 6, 'what is cleared in the file stays so');
  check(!g.shown.length, 'nothing is announced for it');
  const stored = g.stored;
  g.look(50);
  check(stored > 0 && g.stored === stored, 'it is stored once');
}
{
  const g = start(0x1e);
  g.write(SEVENTEEN, 0);
  g.look(3);
  check(g.open(ALL), 'a file with 1 to 17, as an earlier version joined it, gets 18');
}
{
  const g = start(0x7e);
  g.look(3);
  check(!g.files[FILE], 'without a file all goes on');
  g.write(0x18, 0);
  g.look(3);
  check(g.open(0x7e), 'a file with less in it, as after an import, gets the rest');
}
{
  const g = start(0x1e);
  g.like(4);
  g.look(3);
  check(g.open(0x3e) && g.shown.length === 1 && g.files[FILE.replace('SECURE.BIN', 'PARAM.SFO')], 'a scenario opens and is stored');
  g.broken = true;
  g.like(5);
  g.look(60);
  check(g.warned === 1 && g.shown.length === 3 && /no room/.test(g.shown[2]), 'it cannot write the next one, and the player hears of it once (' + g.warned + ')');
  check(g.word(SYSTEM + OPEN) === 0x7e && g.there(OPEN) === 0x3e, 'it is open all the same, and the file is as it was');
  g.broken = false;
  g.look(25);
  check(g.open(0x7e) && g.warned === 1 && Object.keys(g.files).length === 2, 'when it can write again it is stored');
  g.broken = true;
  g.like(6);
  g.look(60);
  check(g.warned === 2, 'the next failure is told again');
}
{
  const g = start(0x1e);
  g.broken = true;
  g.like(4);
  g.look(5);
  g.broken = false;
  g.look(25);
  check(g.warned === 1 && g.open(0x3e), 'the same where there was no file yet');
}
console.log(`\n${wrong} of ${all} wrong`);
process.exit(wrong ? 1 : 0);
