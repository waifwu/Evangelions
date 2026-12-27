// The game's own sound from its title on, loading included: node whole.mjs <address> <name> map|battle <slowdown>   DESKTOP=1: as a computer. Writes <name>.s16 for holes.py
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , address, name, route = 'map', slow = 1] = process.argv, profile = fs.mkdtempSync(os.tmpdir() + '/eva2-raw-');
const look = process.env.DESKTOP ? {viewport:{width:1280, height:760}} : {viewport:{width:915, height:412}, deviceScaleFactor:2.6, hasTouch:true, isMobile:true, userAgent:'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36'};
const b = await chromium.launchPersistentContext(profile, {channel:'chrome', headless:true, ...look, args:['--autoplay-policy=no-user-gesture-required', '--mute-audio']});
const p = b.pages()[0], faults = []; p.on('pageerror', e => faults.push(e.message)); const cdp = await b.newCDPSession(p);
await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
await p.goto(address + '?profile' + (process.env.QUERY || '')); await p.waitForFunction(() => typeof titleScreen === 'object');
for (let i = 0; i < 60 && await p.evaluate(() => titleScreen.scene) !== 'menu'; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(200); }
await p.evaluate(() => document.getElementById('play').click()); await p.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, {timeout:60000}).catch(() => {}); await p.waitForTimeout(1500);
await p.evaluate(() => document.getElementById('skip').click());
const g = await (await p.waitForSelector('#game', {state:'attached'})).contentFrame(); await g.waitForFunction(() => window.T && window.gameControls && Module.pspAudio, null, {timeout:60000});
if (+slow > 1) await cdp.send('Emulation.setCPUThrottlingRate', {rate:+slow});
await g.evaluate(() => { window.rec = []; const old = Module.pspAudio; Module.pspAudio = s => { rec.push(s.slice()); old(s); }; });
const walk = g.evaluate(async route => {
  for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1200); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(600); await T.choose(route === 'battle' ? 0 : 1); T.key('ControlLeft', 'keydown');
  if (route === 'battle') {
    const phase = () => { const I = gameControls.inspect; return I?.attach() ? I.word(I.program + 0x2f9dfc) : 0; };
    for (const end = performance.now() + 100000; performance.now() < end && phase() !== 3; await T.sleep(30)) if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter');
    const got = phase(); for (let i = 0; i < 40; ++i) { await T.sleep(250); if (T.screen().text) await T.tap('Enter'); } T.key('ControlLeft', 'keyup'); return 'battle phase ' + got;
  }
  await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 80000); T.key('ControlLeft', 'keyup'); await T.free(); await T.leaveRoom();
  for (const [x, z] of [[-0.8, 5], [-0.8, -2.2], [-1.5, -2.4], [-4, -2.5], [-3.9, 1], [-6.5, 1], [-7.4, 1.3], [-8.4, 1.3]]) await T.goTo(x, z);
  for (let i = 0; i < 4 && !T.map(); ++i) { T.key('KeyW', 'keydown'); await T.until(() => T.list() || T.map(), 2500); T.key('KeyW', 'keyup'); if (T.list()) await T.tap('Enter'); await T.until(T.map, 9000); }
  await T.sleep(1500); return 'map ' + T.map();
}, route);
const came = await Promise.race([walk.catch(e => 'fault ' + String(e).slice(0, 200)), p.waitForTimeout(170000).then(() => 'took too long')]);
const got = await g.evaluate(() => { const n = rec.reduce((a, s) => a + s.length, 0), all = new Int16Array(n); let at = 0; for (const s of rec) { all.set(s, at); at += s.length; }
  const u = new Uint8Array(all.buffer); let t = ''; for (let i = 0; i < u.length; i += 32768) t += String.fromCharCode(...u.subarray(i, i + 32768)); return [btoa(t), document.getElementById('profile')?.textContent]; });
fs.writeFileSync(name + '.s16', Buffer.from(got[0], 'base64')); await p.screenshot({path:name + '.png'}).catch(() => {}); await b.close().catch(() => {}); fs.rmSync(profile, {recursive:true, force:true});
console.log(name.split('/').pop(), came, '|', /sound buffers.*/.exec(got[1])?.[0] ?? got[1]?.slice(-160), faults.length ? 'FAULTS ' + faults.slice(0, 3).join(' / ') : 'no faults');
