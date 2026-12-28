// The web copy as a player meets it, in Spanish: node kopie.mjs <address>. Under a minute; ends itself.
import { chromium, webkit } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
const S = new URL('./shots/', import.meta.url).pathname.replace(/%20/g, ' ');
const b = await (process.env.WEBKIT ? webkit.launch({ headless: true }) : chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio', '--autoplay-policy=no-user-gesture-required'] }));
const page = await (await b.newContext({ bypassCSP: true, viewport: { width: 1000, height: 600 } })).newPage();
setTimeout(() => { console.log('time is up'); process.exit(1); }, 70000).unref();
const asked = [];
page.on('pageerror', e => console.log('pageerror', e.message));
page.on('request', r => { if (/ES\.BIN|spanish|EBOOT|JA\.BIN|japanese/.test(r.url())) asked.push(r.url().split('/').pop()); });
page.on('response', r => { if (r.status() >= 400) console.log(r.status(), r.url()); });
const lang = process.argv[3] || 'es', P = 'kopie_' + lang + '_';
await page.goto(process.argv[2] + '?language=' + lang); await page.waitForTimeout(1500);
await page.keyboard.press('Enter'); await page.waitForTimeout(1200);
await page.evaluate(() => document.getElementById('play').click());
let game; for (let i = 0; i < 60 && !game; ++i) { await page.waitForTimeout(500); for (const f of page.frames()) if (await f.evaluate(() => !!window.gameControls && !!window.Module).catch(() => false)) game = f; }
console.log('frame', !!game, asked.join(' '));
await game.addScriptTag({ content: fs.readFileSync(new URL('../pacing/helpers.js', import.meta.url), 'utf8') });
await page.waitForTimeout(1500); for (let i = 0; i < 12 && await game.evaluate(() => T.screen().id) !== 'title'; ++i) { await page.keyboard.press(i % 2 ? 'KeyO' : 'Enter'); await page.waitForTimeout(700); }
console.log(await game.evaluate(async () => { for (let i = 0; i < 60 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO'); await T.sleep(200); } await T.sleep(600); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 15000); await T.sleep(1000); return gameWords.language + ' ' + T.screen().id; }));
for (const n of [0, 1, 2, 3]) { await page.screenshot({ path: S + 'wk_' + lang + '_' + n + '.png' }); await page.waitForTimeout(1200); }
await b.close(); process.exit(0);
