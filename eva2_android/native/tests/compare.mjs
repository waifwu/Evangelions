// The browser version's scripts, run on the memory that compare.cpp hands over: node compare.mjs <web folder> <memory file>
// One line of JSON comes in for each frame, and one goes out with what the scripts make of it.
import fs from 'node:fs';
import vm from 'node:vm';
import readline from 'node:readline';

const [web, memory] = process.argv.slice(2);
const RAM = 0x2000000, BASE = 16;
const heap = new Uint8Array(new ArrayBuffer(BASE + RAM));
const file = fs.openSync(memory, 'r');
let now = 0, writes = [], asked = 0, black = 0, files = {}, lines = '', every = null;

class Watched extends DataView {}
for (const [name, size] of [['setInt32', 4], ['setUint32', 4], ['setUint8', 1]]) {
  Watched.prototype[name] = function (at, value, little) {
    if (this.buffer === heap.buffer) writes.push([at - BASE, size, value >>> 0]);
    return DataView.prototype[name].call(this, at, value, little);
  };
}
const element = () => ({
  style: {}, classList: { contains: name => name === 'touch', toggle() {}, add() {} }, addEventListener() {}, setAttribute() {}, append() {},
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 480, height: 272 }), setPointerCapture() {}, parentNode: { append() {}, style: {} },
  set textContent(text) { lines = text; }
});
const window = {};
Object.assign(window, {
  window, console, Math, JSON, HEAPU8: heap, DataView: Watched, Uint8Array, TextEncoder, TextDecoder, performance: { now: () => now },
  document: { body: element(), documentElement: {}, createElement: element, addEventListener() {}, getElementById: element, querySelector: element, querySelectorAll: () => [] },
  addEventListener() {}, matchMedia: () => ({ matches: true, addEventListener() {} }), localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  navigator: { languages: ['en'] }, location: { search: '' }, getComputedStyle: () => ({ position: 'static' }), setTimeout: () => 0, clearTimeout() {}, setInterval: work => { every = work; },
  Module: {
    _pspweb_ram: () => BASE, _pspweb_look_for_black: n => { asked = n; }, _pspweb_black_pictures: () => black, canvas: element(),
    pspSavesChanged() {}
  },
  FS: {
    readFile: path => { if (!files[path]) throw new Error('none'); return files[path]; },
    writeFile: (path, data) => { files[path] = Uint8Array.from(data); }, mkdirTree() {},
    rename: (from, to) => { files[to] = files[from]; delete files[from]; }
  }
});
vm.createContext(window);
for (const name of ['words.js', 'bindings.js', 'controls.js', 'unlocks.js', 'pauses.js']) vm.runInContext(fs.readFileSync(web + '/' + name, 'utf8'), window, { filename: name });
const controls = window.gameControls;
controls.start(element());

const number = v => v === undefined || v === null ? 0 : v === Infinity ? 1e300 : +v;
const box = b => [b.x, b.y, b.w, b.h].map(number);
const triple = p => [p.x, p.y, p.z].map(number);
function plain(s) {
  if (!s) return null;
  return {
    id: String(s.id), kind: s.kind || s.store || '', rows: s.rows ? s.rows.map(r => [r.index, ...box(r), r.off ? 1 : 0]) : null,
    cursor: number(s.cursor), count: number(s.count), first: number(s.first), back: number(s.back), forward: number(s.forward),
    flags: [s.busy, s.stick, s.look, s.text, s.each, s.menu, s.turns, s.hover, s.details !== false, s.un !== false, s.store === 'shelf' && s.taken].map(f => f ? 1 : 0), across: number(s.across), press: number(s.press), hold: s.hold ? 1 : 0, skips: number(s.skips),
    walk: s.walk ? [...Array.from(s.walk.camera.m), ...triple(s.walk.camera), ...triple(s.walk.from), number(s.walk.heading.x), number(s.walk.heading.z),
                    s.walk.near, s.walk.run, s.walk.reach, s.walk.turns ? 1 : 0] : null,
    people: (s.people || []).map(p => [p.id, ...box(p), ...triple(p.at)]), spots: (s.spots || []).map(p => [...box(p), number(p.press)]),
    beside: plain(s.beside)
  };
}

for await (const line of readline.createInterface({ input: process.stdin })) {
  const m = JSON.parse(line);
  fs.readSync(file, heap, BASE, RAM, 0);
  writes = [];
  now = m.now;
  if (m.unlocks) { // as if a second had passed
    files = {};
    lines = '';
    every();
    every();
    const out = {};
    for (const [path, data] of Object.entries(files)) out[path.split('/').pop()] = Buffer.from(data).toString('hex');
    console.log(JSON.stringify({ writes, lines, files: out }));
    continue;
  }
  asked = 0;
  black = m.black;
  window.gamePauses.frame();
  if (m.let_go) controls.letGo();
  for (const [id, what, x, y, at] of m.fingers) { now = at; controls.finger(id, ['down', 'move', 'up', 'cancel'][what], x, y); }
  now = m.now;
  controls.inspect.attach();
  const screen = plain(controls.inspect.screen());
  const out = controls.frame({ keys: 0, struck: 0, buttons: m.pad, tapped: m.tapped, x: m.pad_x || m.x, y: m.pad_y || m.y, touch: { keys: m.keys, struck: m.struck, used: true } });
  console.log(JSON.stringify({ screen, buttons: out.buttons >>> 0, x: out.x, y: out.y, writes, asked }));
}
