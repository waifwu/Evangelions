// Which touch buttons each waiting loop of the game gets, without playing up to it: the address is put into the saved
// registers of a waiting task for a moment, the page's own scripts look at it, and the memory is put back before the
// game goes on. About half a minute, with the game served at 127.0.0.1:8613: node screens.mjs [old web folder | --for folder]
// With --for it also leaves the memory and the cases there for eva2_android/native/tests/screens.cpp.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
const leave = process.argv[2] === '--for' ? process.argv[3] : '', old = leave ? '' : process.argv[2], profile = fs.mkdtempSync(os.tmpdir() + '/eva2-screens-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 852, height: 393 }, hasTouch: true, isMobile: true,
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
if (old) for (const name of ['controls.js', 'touch.js', 'touch.css'])
  await page.route('**/' + name + '*', route => route.fulfill({ path: old + '/' + name, contentType: name.endsWith('css') ? 'text/css' : 'text/javascript',
    headers: { 'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Resource-Policy': 'same-origin' } }));
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8613/index.html?direct&touch');
await page.waitForFunction(() => window.gameTouch?.follow && gameControls.inspect.attach() && gameControls.inspect.tasks().some(t => t.pc === 0x18800), null, { timeout: 60000 });
if (leave) {
  await page.exposeFunction('keepPart', (at, text) => fs.appendFileSync(leave + '/memory.bin', Buffer.from(text, 'base64')));
  fs.rmSync(leave + '/memory.bin', { force: true });
}
const { out: result, memory } = await page.evaluate(async leave => {
  const I = gameControls.inspect, P = I.program, view = new DataView(HEAPU8.buffer), at = a => Module._pspweb_ram() + (a & 0x1ffffff);
  const S = 0x9f00000; // scratch memory of the test, put back as well
  const M = P + 0x3e7300; // the battle map
  // [what, address, buttons it should have, registers s0.., [address, value] to be in memory]
  const cases = [
    ['PRESS START', 0x18800, 'confirm:Start'],
    ['tutorial: press triangle', 0x107f40, 'menu:Press'],
    ['tutorial: press circle', 0x107f60, 'confirm:Press'],
    ['Jet Alone', 0x174198, 'stick'],
    ['battle', 0x114800, 'stick confirm:Act menu:Map'],
    ['battle of its own 1', 0x178534, 'stick confirm:Act menu:Map'],
    ['battle of its own 2', 0x179e40, 'stick confirm:Act menu:Map'],
    ['battle without orders', 0x123ea8, 'stick'],
    ['strike 1, stick off', 0x17f244, 'confirm:Press', [], [[P + 0x33c958, 0]]],
    ['strike 1, stick on', 0x17f244, 'stick confirm:Press', [], [[P + 0x33c958, 1]]],
    ['strike 2, stick on', 0x17ffe0, 'stick confirm:Press', [], [[P + 0x33c958, 1]]],
    ['attack', 0x13a890, 'cancel:Skip'], ['attack in parts', 0x13aa3c, 'cancel:Skip'],
    ['attack 3', 0x1346b8, 'cancel:Skip'], ['attack 4', 0x1816e0, 'cancel:Skip'],
    ['pilots', 0x10ec70, 'confirm:Select', [S], [[S, 3], [S + 0xc0, 5]]],
    ['planning map', 0x110fe0, 'stick confirm:Plan menu:To UN square:To Eva', [], [[M + 0xfc, 1]]],
    ['planning map, no UN', 0x110fe0, 'stick confirm:Plan square:To Eva', [], [[M + 0xfc, 0]]],
    ['large map, a unit', 0x11cae0, 'stick confirm:Details cancel:Exit menu:To UN square:To Eva', [], [[M + 0x15c, S], [S + 4, 1], [S + 0xc, 8], [M + 0xfc, 1]]],
    ['large map, a building', 0x11cae0, 'stick confirm:Details cancel:Exit square:To Eva', [], [[M + 0x15c, S], [S + 4, 0x16], [S + 0xc, 0], [M + 0xfc, 0]]],
    ['large map, no details', 0x11cae0, 'stick cancel:Exit menu:To UN square:To Eva', [], [[M + 0x15c, S], [S + 4, 1], [S + 0xc, 0], [M + 0xfc, 1]]],
    ['large map, open ground', 0x11cae0, 'stick cancel:Exit square:To Eva', [], [[M + 0x15c, 0], [M + 0xfc, 0]]],
    ['page with one after it', 0xd3a74, 'confirm:Next cancel:Back'], ['last page', 0xd3c28, 'confirm:Next cancel:Back'],
    ['ChooseFriend', 0xf042c, 'cancel:Back'],
    ['a list', 0x1755a0, 'confirm:Select cancel:Back', [S], [[S + 0x80, 0], [S + 0xac, 0], [S + 0x44, 0], [S + 0x88, 0], [S + 0x94, 0]]],
    ['store, shelf', 0x1755a0, 'confirm:Take cancel:Back menu:Basket', [S], [[S + 0x80, 0], [S + 0xac, 0], [S + 0x44, 0], [S + 0x88, 0], [S + 0x94, P + 0xd792c], [P + 0x3be400, 5], [P + 0x352850 + 5 * 0x1a50 + 0x1934, 1]]],
    ['store, nothing taken yet', 0x1755a0, 'confirm:Take cancel:Back', [S], [[S + 0x80, 0], [S + 0xac, 0], [S + 0x44, 0], [S + 0x88, 0], [S + 0x94, P + 0xd792c], [P + 0x3be400, 5], [P + 0x352850 + 5 * 0x1a50 + 0x1934, 0]]],
    ['store, basket', 0x1755a0, 'confirm:Return cancel:Back menu:Shelf', [S], [[S + 0x80, 0], [S + 0xac, 0], [S + 0x44, 0], [S + 0x88, 0], [S + 0x94, P + 0xd7d1c]]],
    ['travel map', 0x1755a0, 'confirm:Go menu:Menu', [S], [[S + 0x80, 0], [S + 0xac, 0], [S + 0x44, 0], [S + 0x88, 2], [S + 0x94, P + 0xdb478]]],
    ['staff roll', 0x171ae8, 'skip:Skip'], ['staff roll, end', 0x171b14, 'skip:Skip'],
    ['title card', 0x1724ac, 'confirm:Next'],
    ['walking, the player', 0xa32dc, 'menu:Menu', [0, 5], [[P + 0x3be400, 5], [P + 0x319350, 4], [P + 0x31763c, 1], [P + 0x30e3d4, 0], ['room', 5, 6]]],
    ['walking, on another map', 0xa32dc, '', [0, 5], [[P + 0x3be400, 5], [P + 0x319350, 4], [P + 0x31763c, 1], [P + 0x30e3d4, 0], ['room', 5, 9]]],
    ['walking, somebody else', 0xa32dc, '', [0, 6], [[P + 0x3be400, 5], [P + 0x319350, 4], [P + 0x31763c, 1], [P + 0x30e3d4, 0], ['room', 5, 6]]],
    ['timed line', 0x46820, 'confirm:Next skip:Skip'],
    ['pause that can be ended', 0x4676c, 'skip:Skip', [], [[P + 0x1ed77c, S], [S, S + 16], [S + 16 + 0x54, 1]]],
    ['pause that cannot', 0x4676c, '', [], [[P + 0x1ed77c, S], [S, S + 16], [S + 16 + 0x54, 0]]]
  ];
  // The clock is ours, so that the buttons of the case before are gone
  let now = performance.now(); const clock = performance.now; performance.now = () => now;
  const first = I.word(P + 0x306814), sp = I.word(first + 32), out = [], memory = [];
  const ram = leave && HEAPU8.slice(Module._pspweb_ram(), Module._pspweb_ram() + 0x2000000);
  for (const [what, pc, want, regs = [], mem = []] of cases) {
    const undo = [], put = (a, v) => { undo.push([a, view.getUint32(at(a), true)]); view.setUint32(at(a), v >>> 0, true); };
    put(first + 0x6c, 0); // the only task
    put(sp + 36, P + pc);
    regs.forEach((v, i) => put(sp + i * 4, v));
    for (const m of mem) if (m[0] === 'room') { const a = P + 0x352850 + m[1] * 0x1a50 + 0x1955, w = a & ~3, k = (a & 3) * 8; put(w, I.word(w) & ~(255 << k) | m[2] << k); } else put(...m);
    memory.push([what, want, ...undo.map(([a]) => (a & 0x1ffffff) + ' ' + view.getUint32(at(a), true))].join('|'));
    let got, screen;
    try {
      gameTouch.follow({ id: 'other' }); now += 700; gameTouch.follow({ id: 'other' }); now += 5000; gameTouch.follow({ id: 'other' });
      screen = I.screen();
      gameTouch.follow(screen);
      now += 700; gameTouch.follow(I.screen());
      got = [...document.querySelectorAll('#pad .button:not([hidden])')].map(b => b.className.replace('button ', '') + ':' + b.textContent);
      if (!document.querySelector('#pad .stick').hidden) got.unshift('stick');
    } finally { undo.reverse().forEach(([a, v]) => view.setUint32(at(a), v, true)); }
    out.push([what, pc.toString(16), screen.id, got.join(' '), want, screen.rows ? screen.rows.length + ' rows, cursor ' + screen.cursor : '']);
  }
  performance.now = clock;
  for (let i = 0; ram && i < ram.length; i += 0x300000) {
    let text = ''; const part = ram.subarray(i, i + 0x300000);
    for (let k = 0; k < part.length; k += 0x6000) text += btoa(String.fromCharCode(...part.subarray(k, k + 0x6000)));
    await keepPart(i, text);
  }
  return { out, memory };
}, !!leave);
if (leave) fs.writeFileSync(leave + '/cases.txt', memory.join('\n') + '\n');
let wrong = 0;
for (const [what, pc, id, got, want, more] of result) { const ok = got === want; if (!ok) wrong++; console.log(ok ? 'ok  ' : 'FAIL', what.padEnd(26), pc.padEnd(7), String(id).padEnd(9), got || '(nothing)', ok ? '' : ' wanted ' + (want || '(nothing)'), more); }
console.log(wrong + ' of ' + result.length + ' are not as they should be');
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
