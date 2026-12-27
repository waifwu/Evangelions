// The setting itself, in the page's Settings and in the game's OPTIONS: node setting.mjs <address> <folder for pictures> [ja]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , address, out, lang] = process.argv, profile = fs.mkdtempSync(os.tmpdir() + '/eva2-size-');
const b = await chromium.launchPersistentContext(profile, {channel:'chrome', headless:true, viewport:{width:1280, height:760}, screen:{width:1920, height:1080}, locale:lang === 'ja' ? 'ja-JP' : 'en-US', args:['--autoplay-policy=no-user-gesture-required', '--mute-audio']});
const p = b.pages()[0], faults = [], say = (what, x) => console.log(lang || 'en', what, JSON.stringify(x)); p.on('pageerror', e => faults.push(e.message));
await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
await p.goto(address + '?profile'); await p.waitForFunction(() => typeof titleScreen === 'object');
for (let i = 0; i < 60 && await p.evaluate(() => titleScreen.scene) !== 'menu'; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(200); }
await p.evaluate(() => document.getElementById('play').click()); await p.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, {timeout:60000}).catch(() => {}); await p.waitForTimeout(1500);
await p.evaluate(() => document.getElementById('skip').click());
const g = await (await p.waitForSelector('#game', {state:'attached'})).contentFrame(); await g.waitForFunction(() => window.T && window.gameControls && Module.pspSize, null, {timeout:60000});
const state = () => g.evaluate(() => ({text:document.getElementById('scale').selectedOptions[0].textContent, all:[...document.getElementById('scale').options].map(o => o.textContent), saved:localStorage.getItem('pspweb-ui'), size:/size \d.*?(?=\||$)/.exec(document.getElementById('profile').textContent)?.[0]}));
await g.evaluate(async () => { for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); } await T.sleep(2500); }); say('at first', await state());
// the page's own list
const pick = async v => { await g.evaluate(v => { const el = document.getElementById('scale'); el.value = v; el.dispatchEvent(new Event('change', {bubbles:true})); }, v); await p.waitForTimeout(2200); return state(); };
say('1 chosen', await pick('1')); say('automatic again', await pick('0'));
await g.evaluate(() => document.getElementById('settings').showModal?.()).catch(() => {}); await p.waitForTimeout(500); await p.screenshot({path:out + '/settings' + (lang || '') + '.png'}); await g.evaluate(() => document.getElementById('settings').close?.()); await p.waitForTimeout(400);
// the game's OPTIONS
say('title rows', await g.evaluate(() => T.screen())); await g.evaluate(async () => { await T.choose(2); await T.until(() => T.list(), 15000); await T.sleep(1200); }); await p.screenshot({path:out + '/options1' + (lang || '') + '.png'});
say('screen', await g.evaluate(() => JSON.stringify(T.screen()).slice(0, 300)));
for (let n = 0; n < 12; n++) { await g.evaluate(() => T.tap('ArrowDown')); await p.waitForTimeout(700); if (process.env.EACH) await p.screenshot({path:`${out}/row${n}.png`}); if (n + 1 === +(process.env.DOWN || 99)) break; }
await p.screenshot({path:out + '/options2' + (lang || '') + '.png'});
if (process.env.DOWN) { await g.evaluate(() => T.tap('Enter')); await p.waitForTimeout(900); await p.screenshot({path:out + '/values' + (lang || '') + '.png'});
  await g.evaluate(async () => { await T.tap('ArrowDown'); await T.sleep(300); await T.tap('Enter'); }); await p.waitForTimeout(2200); say('one down in OPTIONS', await state());
  await g.evaluate(async () => { await T.tap('Enter'); await T.sleep(900); await T.tap('ArrowUp'); await T.sleep(300); await T.tap('Enter'); }); await p.waitForTimeout(2200); say('and up again', await state()); await p.screenshot({path:out + '/options3' + (lang || '') + '.png'}); }
say('faults', faults); await b.close(); fs.rmSync(profile, {recursive:true, force:true});
