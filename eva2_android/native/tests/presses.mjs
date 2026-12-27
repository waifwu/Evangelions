// presses.cpp for the browser version's script: node presses.mjs <web folder>
import fs from 'node:fs';
import vm from 'node:vm';

const web = process.argv[2];
const heap = new Uint8Array(new ArrayBuffer(16 + 0x2000000)), view = new DataView(heap.buffer);
const PAD = 16 + ((0x8804000 + 0x353e10) & 0x1ffffff), CONFIRM = 0x2000, CANCEL = 0x4000;
let wrong = 0, now = 0;
function check(ok, what) {
  if (!ok) wrong++;
  console.log((ok ? 'ok   ' : 'FAIL ') + what);
}
const element = () => ({
  style: {}, classList: { contains: () => false, toggle() {}, add() {} }, addEventListener() {}, setAttribute() {}, append() {},
  getBoundingClientRect: () => ({ left: 0, top: 0, width: 480, height: 272 }), setPointerCapture() {}, parentNode: { append() {}, style: {} }
});
const list = id => ({ id, count: 5 }), room = { id: 'room', stick: true, menu: true }, talk = { id: 'talk', text: true };
class Game {
  constructor() {
    const window = this.window = {};
    Object.assign(window, {
      window, console, Math, JSON, HEAPU8: heap, DataView, Uint8Array, TextEncoder, TextDecoder, performance: { now: () => now },
      document: { body: element(), documentElement: {}, createElement: element, addEventListener() {}, getElementById: element, querySelector: element, querySelectorAll: () => [] },
      addEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {} }), localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
      navigator: { languages: ['en'] }, location: { search: '' }, setTimeout: () => 0, clearTimeout() {}, setInterval() {},
      Module: { _pspweb_ram: () => 16, canvas: element() }
    });
    vm.createContext(window);
    for (const name of ['words.js', 'bindings.js', 'controls.js']) {
      let script = fs.readFileSync(web + '/' + name, 'utf8');
      if (name === 'controls.js') { // the screens are made up
        const parts = script.split('function currentScreen(');
        if (parts.length !== 2) throw new Error('controls.js reads the screen in another way now');
        script = parts.join('function currentScreen() { return window.madeUp; }\n  function readScreen(');
      }
      vm.runInContext(script, window, { filename: name });
    }
    this.controls = window.gameControls;
    this.controls.start(element());
    this.reads(0);
  }
  reads(pad) { view.setUint32(PAD, pad, true); } // what the game has seen of the pad
  frame(screen, { pad = 0, tapped = 0, keys = 0, struck = 0, y = 0 } = {}) {
    now += 16.7;
    this.window.madeUp = { ...screen };
    const out = this.controls.frame({ keys, struck, buttons: pad, tapped, x: 0, y });
    return { buttons: out.buttons & 0xffff, y: out.y, atOnce: out.atOnce };
  }
  play(screen, input) { const out = this.frame(screen, input); this.reads(out.buttons); return out; } // it reads at once what it was given
  times(n, screen, input, how = 'play') { let any = 0, y = 0; while (n--) { const out = this[how](screen, input); any |= out.buttons; y ||= out.y; } return { any, y }; }
}
const O = { pad: CONFIRM };
{
  const g = new Game();
  g.times(5, list('one'), {}, 'frame');
  const given = g.frame(list('one'), O).buttons === CONFIRM;
  check(given && !g.times(40, list('two'), {}, 'frame').any, 'a press that the game has not read stays out of the next menu');
}
{
  const g = new Game();
  g.times(5, list('one'), {}, 'frame');
  g.frame(list('one'), O);
  check(!g.times(40, talk, {}, 'frame').any, 'and out of a talk');
}
{
  const g = new Game();
  g.times(5, list('one'));
  g.frame(list('one'), { keys: CONFIRM, struck: CONFIRM });
  g.reads(CONFIRM);
  check(g.frame(list('two'), { keys: CONFIRM }).buttons === CONFIRM && g.frame(list('two'), { keys: CONFIRM }).buttons === CONFIRM, 'one that opened the next menu and is still held goes on without a gap');
}
{
  const g = new Game();
  g.times(5, list('one'));
  g.times(2, list('one'), O);
  g.controls.letGo();
  g.reads(0);
  const leaks = g.times(20, list('one'), O).any;
  g.play(list('one'));
  check(!leaks && g.play(list('one'), O).buttons === CONFIRM, 'a button held while all is let go counts again once it was up');
}
{
  const g = new Game();
  g.times(5, room);
  g.play(room, { y: 1 });
  g.controls.letGo();
  g.reads(0);
  const moves = g.times(20, room, { y: 1 }).y;
  g.play(room);
  check(!moves && g.play(room, { y: 1 }).y === 1, 'so does the stick');
}
{
  const g = new Game();
  g.times(5, list('one'));
  g.play(list('one'), O);
  g.controls.letGo();
  g.reads(0);
  check(g.play(list('one'), { pad: CANCEL }).buttons === CANCEL, 'another button counts at once');
}
{
  const g = new Game();
  g.times(5, list('one'));
  let presses = 0, was = false;
  for (let i = 0; i < 20; i++) {
    const is = g.play(list('one'), { tapped: i < 2 ? CONFIRM : 0 }).buttons === CONFIRM;
    if (is && !was) presses++;
    was = is;
  }
  check(presses === 2, "a gamepad's taps in two frames running are two presses");
}
{
  const g = new Game(), other = { id: 'other' }, room = { id: 7, stick: true, menu: true }, is = s => g.play(s).atOnce;
  const menu = is(list('one')), walking = is(room);
  let timed = true, on = 0;
  for (const id of ['timing', 'strike']) for (let i = 0; i < 60; i++) timed = is(i % 20 ? other : { id }) && timed;
  const after = is(room);
  is({ id: 'timing' });
  while (g.play(other).atOnce && on < 100) on++;
  check(menu && !walking && timed && !after && on === 29, 'pictures are shown at once in menus and timing checks, not while walking (' + [menu, walking, timed, after, on] + ')');
}
console.log(wrong + ' wrong');
process.exit(wrong ? 1 : 0);
