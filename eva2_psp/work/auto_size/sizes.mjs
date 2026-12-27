// What the automatic picture size does on a device: node sizes.mjs <address> <name> <seconds in the room>
// SOFT=1: drawn in software (a very weak graphics chip)   SLOW=8: the processor so many times slower   DESKTOP=1   ENGINE=webkit   PREFS='{"scale":3}'   QUERY='&threads=1'
import { chromium, webkit } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , address, name, stay = 40] = process.argv, E = process.env, profile = fs.mkdtempSync(os.tmpdir() + '/eva2-size-'), wk = E.ENGINE === 'webkit';
const look = E.DESKTOP ? {viewport:{width:1280, height:760}, screen:{width:1920, height:1080}} : {viewport:{width:915, height:412}, screen:{width:915, height:412}, deviceScaleFactor:2.6, hasTouch:true, isMobile:true,
  userAgent:wk ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1' : 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36'};
const args = ['--autoplay-policy=no-user-gesture-required', '--mute-audio', ...(E.SOFT ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] : [])];
const b = wk ? await webkit.launchPersistentContext(profile, {headless:true, ...look}) : await chromium.launchPersistentContext(profile, {channel:'chrome', headless:true, ...look, args});
const p = b.pages()[0], faults = []; p.on('pageerror', e => faults.push(e.message));
await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
if (E.PREFS) await p.addInitScript(t => { try { if (!localStorage.getItem('pspweb-ui')) localStorage.setItem('pspweb-ui', t); } catch {} }, E.PREFS);
await p.goto(address + '?profile' + (E.QUERY || '')); await p.waitForFunction(() => typeof titleScreen === 'object');
for (let i = 0; i < 60 && await p.evaluate(() => titleScreen.scene) !== 'menu'; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(200); }
await p.evaluate(() => document.getElementById('play').click()); await p.waitForTimeout(800); if (await p.locator('#play-here').isVisible().catch(() => false)) await p.tap('#play-here');
await p.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, {timeout:wk ? 8000 : 60000}).catch(() => {}); await p.waitForTimeout(1500);
await p.evaluate(() => { document.getElementById('skip').click(); if (stage === 'opening' || stage === 'leaving') { stage = 'opening'; enterGame(); } });
const g = await (await p.waitForSelector('#game', {state:'attached'})).contentFrame(); await g.waitForFunction(() => window.T && window.gameControls && Module.pspSize, null, {timeout:90000});
await g.evaluate(() => { window.way = []; window.lines = []; const old = Module.pspSize, t0 = performance.now(), at = () => Math.round((performance.now() - t0) / 100) / 10; Module.pspSize = (s, l, ok) => { way.push([at(), T.screen().id, s, l, ok]); old(s, l, ok); };
  let last = ''; setInterval(() => { const t = document.getElementById('profile')?.textContent; if (t && t !== last) { last = t; lines.push([at(), Module.pspRate?.speed, t, T.screen().id, T.list() ? 'list' : T.screen().text ? 'text' : '']); } }, 300); window.at = at; });
if (E.SLOW && !wk) await (await b.newCDPSession(p)).send('Emulation.setCPUThrottlingRate', {rate:+E.SLOW});
const walk = g.evaluate(async seconds => {
  for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1200); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(600); await T.choose(1);
  T.key('ControlLeft', 'keydown'); await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 90000); T.key('ControlLeft', 'keyup'); await T.free(); await T.leaveRoom(); window.room = at();
  const end = performance.now() + seconds * 1000, way = [[-0.8, 5], [-0.8, -2.2]]; for (let i = 0; performance.now() < end; ++i) await Promise.race([T.goTo(...way[i % 2]), T.sleep(end - performance.now())]);
}, +stay);
await Promise.race([walk.catch(e => faults.push(String(e).slice(0, 200))), p.waitForTimeout(150000)]);
const r = await g.evaluate(() => ({room:window.room, way, lines, prefs:localStorage.getItem('pspweb-ui'), text:document.getElementById('scale').selectedOptions[0].textContent, canvas:[Module.canvas.clientWidth, Module.canvas.clientHeight]}));
await p.screenshot({path:name + '.png'}); fs.writeFileSync(name + '.json', JSON.stringify(r)); await b.close().catch(() => {}); fs.rmSync(profile, {recursive:true, force:true});
const pick = t => [/pictures \d+ in \d+ frames/, /on the display [^|]*/, /between \(resting\)/, /size .*?(?= \||$)/].map(x => x.exec(t)?.[0].trim()).filter(Boolean).join(' | ');
console.log(name.split('/').pop(), 'room from', r.room, 's; sizes [s, screen, size, too much, settled]', JSON.stringify(r.way), '\n  setting:', r.text, '| saved:', r.prefs, faults.length ? 'FAULTS ' + faults.slice(0, 2) : '');
for (const l of r.lines.filter((x, i, a) => i % Math.ceil(a.length / 9) === 0 || i === a.length - 1)) console.log('   ', l[0], 'speed', l[1]?.toFixed(2), l[3], l[4], pick(l[2]));
