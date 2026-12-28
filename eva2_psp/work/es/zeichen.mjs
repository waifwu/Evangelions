// node zeichen.mjs <port> [es|en|ja] [prefix]: the signs of other keyboards as names of keys in the game: first what spell() gives and which bytes the game
// gets on four layouts, then the hint line of the battle map with each set of four; about a minute, ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , port, lang = 'es', prefix = 'z_'] = process.argv, W = '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-es-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1000, height: 600 },
  args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', `--remote-debugging-port=${port}`] });
const end = async code => { await browser.close().catch(() => {}); fs.rmSync(profile, { recursive: true, force: true }); process.exit(code || 0); };
setTimeout(() => { console.log('time is up'); end(1); }, 100000);
await browser.addInitScript(() => { window.printed = new Map(); Object.defineProperty(navigator, 'keyboard', { value: { getLayoutMap: async () => window.printed } }); });
const page = browser.pages()[0] || await browser.newPage();
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('console', m => { if (/abort|unknown|dispatch/i.test(m.text())) console.log('console', m.text().slice(0, 200)); });
await page.goto('http://127.0.0.1:8623/index.html?direct&timer&language=' + lang);
await page.addScriptTag({ path: W + 'pacing/helpers.js' });
console.log(await page.evaluate(() => {
  const codes = ['Backquote', 'Minus', 'Equal', 'BracketLeft', 'BracketRight', 'Backslash', 'Semicolon', 'Quote', 'IntlBackslash'], out = [];
  for (const [name, signs] of [['US', '`-=[]\\;\'<'], ['Spain', "º'¡`+çñ´<"], ['Latin America', "|'¿´+}ñ{<"], ['Portugal', "\\'«+´~çº<"], ['Norway', '|+\\å¨\'øæ<'], ['none', '']]) {
    printed.clear(); codes.forEach((c, i) => { if (signs[i]) printed.set(c, signs[i]); });
    out.push(name.padEnd(14) + codes.map(c => (signs[codes.indexOf(c)] || '-') + ' ' + gameBindings.spell(c)).join(' | '));
  }
  printed.clear(); return out.join('\n');
}));
await page.evaluate(async () => {
  for (let i = 0; i < 400 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1200); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(800); await T.choose(0);
  T.key('ControlLeft', 'keydown');
  const phase = () => { const I = gameControls.inspect; return I?.attach() ? I.word(I.program + 0x2f9dfc) : 0; };
  for (const end = performance.now() + 60000; performance.now() < end && phase() !== 3; await T.sleep(30)) if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter', 40);
  await T.until(() => T.screen().id === 'battle', 20000); T.key('ControlLeft', 'keyup');
});
const CODES = ['Enter', 'Escape', 'KeyC', 'KeyV'], sets = (process.argv[5] || '[]=< {}|` ^_@# ><Ññ ¡¿Óñ').split(' ');
let n = 0;
for (const four of sets) {
  const bytes = await page.evaluate(async ([four, CODES]) => {
    for (let i = 0; i < 12 && T.screen().id !== 'battle'; ++i) { await T.tap(T.screen().id === 'map' ? 'Escape' : 'Enter', 40); await T.sleep(350); }
    printed.clear(); CODES.forEach((c, i) => printed.set(c, four[i])); await T.sleep(200);
    await T.tap('Enter', 40); await T.until(() => T.screen().rows, 5000).catch(() => {}); await T.sleep(300);
    const rows = T.screen().rows?.length; await T.choose(rows > 3 ? 1 : 0); await T.until(() => T.screen().id === 'map', 8000).catch(() => {}); await T.sleep(700);
    const I = gameControls.inspect; I.attach(); const at = I.program + 0x59060;
    return [rows, T.screen().id].concat([1, 2, 3, 4].map(k => { let s = ''; for (let i = 0; i < 16; ++i) { const b = I.byte ? I.byte(at + k * 16 + i) : (I.word((at + k * 16 + i) & ~3) >>> 8 * ((at + k * 16 + i) & 3)) & 255; if (!b) break; s += b.toString(16).padStart(2, '0'); } return s; }));
  }, [four, CODES]);
  await page.screenshot({ path: W + `es/shots/${prefix}${lang}_${n++}.png` }); console.log(four, bytes.join(' '));
}
await end();
