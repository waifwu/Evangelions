// Where the browser version's page puts its picture, buttons and stick, at many sizes and with every setting, for layout.cpp.
// Under a minute, with the game served at 127.0.0.1:8613: node layout.mjs <file for the cases>
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
const SIZES = [[568, 320], [640, 360], [667, 375], [736, 414], [720, 360], [740, 360], [780, 360], [852, 393], [915, 412], [960, 540], [800, 600],
  [1024, 768], [1180, 820], [1280, 800], [1280, 720], [884, 720]];
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-layout-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 852, height: 393 }, hasTouch: true, isMobile: true,
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8613/index.html?direct&touch');
await page.waitForFunction(() => window.gameTouch?.follow && gameControls.inspect.attach(), null, { timeout: 60000 });
const lines = [];
await page.evaluate(() => {
  window.showUses = gameTouch.follow; // the game goes on, but no longer says which screen it is on
  gameTouch.follow = () => {};
});
for (const [width, height] of SIZES) {
  await page.setViewportSize({ width, height });
  await page.waitForFunction(([w, h]) => innerWidth === w && innerHeight === h, [width, height]);
  lines.push(...await page.evaluate(async () => {
    await new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done, 50))));
    const out = [], screens = {
      map: { id: 'map', kind: 'large', stick: true, details: true, un: true }, room: { id: 'room', stick: true }, text: { id: 'x', text: true }, list: { id: 'list', rows: [] }
    };
    for (const buttons of ['smart', 'all', 'none']) for (const size of ['0.85', '1', '1.2']) for (const side of ['left', 'right']) {
      localStorage.setItem('eva2-touch', JSON.stringify({ buttons, size, strength: '0.7', side, buzz: 'off' }));
      window.dispatchEvent(new StorageEvent('storage', { key: 'eva2-touch' }));
      for (const name in screens) {
        showUses(screens[name]);
        const parts = [], add = (what, el) => {
          const b = el.getBoundingClientRect();
          if (b.width) parts.push([what, b.left, b.top, b.width, b.height].join(' '));
        };
        add('picture', document.getElementById('canvas') || document.querySelector('canvas'));
        add('gear', document.querySelector('.settings-open'));
        add('stick', document.querySelector('#pad .stick'));
        add('cross', document.querySelector('#pad .cross'));
        for (const id of ['confirm', 'cancel', 'menu', 'square', 'skip', 'l', 'r', 'select', 'start']) add(id, document.querySelector('#pad .button.' + id));
        out.push([innerWidth, innerHeight, buttons, size, side, name].join(' ') + '|' + parts.join('|'));
      }
    }
    return out;
  }));
}
fs.writeFileSync(process.argv[2], lines.join('\n') + '\n');
console.log(lines.length + ' cases');
await browser.close();
fs.rmSync(profile, { recursive: true, force: true });
