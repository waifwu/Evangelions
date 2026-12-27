// The game's own sound as it reaches the page, before any player: node raw.mjs <address> <name> <seconds> <slowdown>   writes <name>.s16 (stereo, 44.1 kHz)
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , address, name, stay = 20, slow = 1] = process.argv, profile = fs.mkdtempSync(os.tmpdir() + '/eva2-raw-');
const b = await chromium.launchPersistentContext(profile, {channel:'chrome', headless:true, viewport:{width:915, height:412}, deviceScaleFactor:2.6, hasTouch:true, isMobile:true,
  userAgent:'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36', args:['--autoplay-policy=no-user-gesture-required', '--mute-audio']});
const p = b.pages()[0], faults = []; p.on('pageerror', e => faults.push(e.message)); const cdp = await b.newCDPSession(p);
await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
await p.addInitScript(scale => { try { localStorage.setItem('pspweb-ui', JSON.stringify({scale})); } catch {} }, +(process.env.SCALE || 3));
await p.goto(address + '?profile' + (process.env.QUERY || '')); await p.waitForFunction(() => typeof titleScreen === 'object');
for (let i = 0; i < 60 && await p.evaluate(() => titleScreen.scene) !== 'menu'; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(200); }
await p.evaluate(() => document.getElementById('play').click()); await p.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, {timeout:60000}).catch(() => {}); await p.waitForTimeout(1500);
await p.evaluate(() => document.getElementById('skip').click());
const g = await (await p.waitForSelector('#game', {state:'attached'})).contentFrame(); await g.waitForFunction(() => window.T && window.gameControls, null, {timeout:60000});
const run = g.evaluate(async () => {
  for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1200); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(600); await T.choose(1);
  T.key('ControlLeft', 'keydown'); await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 60000); T.key('ControlLeft', 'keyup'); await T.free(); await T.leaveRoom();
});
await run; if (+slow > 1) await cdp.send('Emulation.setCPUThrottlingRate', {rate:+slow}); await p.waitForTimeout(1500);
const got = await g.evaluate(async seconds => {
  const rec = [], old = Module.pspAudio, lines = []; Module.pspAudio = s => { rec.push(s.slice()); old(s); };
  const note = setInterval(() => lines.push([Module.pspRate?.fps, Module.pspRate?.speed, document.getElementById('profile')?.textContent]), 1000);
  const end = performance.now() + seconds * 1000, way = [[-0.8, 5], [-0.8, -2.2]]; for (let i = 0; performance.now() < end; ++i) await Promise.race([T.goTo(...way[i % 2]), T.sleep(end - performance.now())]);
  clearInterval(note); Module.pspAudio = old; const n = rec.reduce((a, s) => a + s.length, 0), all = new Int16Array(n); let at = 0; for (const s of rec) { all.set(s, at); at += s.length; }
  const u = new Uint8Array(all.buffer); let t = ''; for (let i = 0; i < u.length; i += 32768) t += String.fromCharCode(...u.subarray(i, i + 32768)); return {lines, data:btoa(t), sizes:rec.map(s => s.length / 2)};
}, +stay);
fs.writeFileSync(name + '.s16', Buffer.from(got.data, 'base64')); fs.writeFileSync(name + '.lines.json', JSON.stringify({lines:got.lines, sizes:got.sizes, faults}));
await b.close().catch(() => {}); fs.rmSync(profile, {recursive:true, force:true}); console.log(name, 'speed', got.lines.map(l => l[1]?.toFixed(2)).join(' '), '\n ', got.lines.at(-1)?.[2], faults.slice(0, 2).join());
