// The browser version's scripts, run on the memory that compare.cpp hands over: node compare.mjs <web folder> <memory file> <keys as JSON>
// One line of JSON comes in for each frame, and one goes out with what the scripts make of it.
import fs from 'node:fs';
import vm from 'node:vm';
import readline from 'node:readline';

const [web, memory, keys] = process.argv.slice(2);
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
  style: {}, classList: { contains: () => false, toggle() {}, add() {} }, addEventListener(type, work) { this.on[type] = work; }, setAttribute() {}, append() {}, on: {},
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 480, height: 272 }), setPointerCapture() {}, parentNode: { append() {}, style: {} },
  set textContent(text) { lines = text; }
});
const window = {};
Object.assign(window, {
  window, console, Math, JSON, HEAPU8: heap, DataView: Watched, Uint8Array, TextEncoder, TextDecoder, performance: { now: () => now },
  document: { body: element(), documentElement: {}, createElement: element, addEventListener() {}, getElementById: element, querySelector: element, querySelectorAll: () => [] },
  addEventListener() {}, matchMedia: () => ({ matches: true, addEventListener() {} }), localStorage: { getItem: name => name === 'eva2-controls' ? keys : null, setItem() {}, removeItem() {} },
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
const canvas = element();
controls.start(canvas);
let down = 0; // buttons of the mouse, as the browser counts them
const BUTTON = [1, 4, 2, 8, 16];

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
  for (const [what, x, y, button, amount, at] of m.mouse) {
    now = at;
    const e = { clientX: x, clientY: y, pointerType: 'mouse', pointerId: 1, preventDefault() {}, button: -1, buttons: down, deltaMode: 0, deltaY: amount };
    if (what === 'w') { canvas.on.wheel(e); continue; }
    if (what === 'm') { canvas.on.pointermove(e); continue; }
    // While one button is down the browser reports the others as moves, but such a move is one here as well.
    const before = down;
    down = what === 'p' ? down | BUTTON[button] : down & ~BUTTON[button];
    canvas.on[what === 'p' ? 'pointerdown' : 'pointerup']({ ...e, button, buttons: down });
  }
  now = m.now;
  controls.inspect.attach();
  const screen = plain(controls.inspect.screen());
  const bits = codes => codes.reduce((all, code) => all | controls.keys[code], 0);
  const out = controls.frame({ keys: bits(m.held), struck: bits(m.struck), strokes: m.struck.map(code => controls.keys[code]), buttons: m.pad, tapped: m.tapped, x: m.pad_x, y: m.pad_y, touch: null });
  console.log(JSON.stringify({ screen, buttons: out.buttons >>> 0, x: out.x, y: out.y, writes, asked, shape: canvas.style.cursor || 'default' }));
}
