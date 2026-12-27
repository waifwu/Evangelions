// A phone-like visit: node phone.mjs <address> <name> <seconds in the room> [profile folder]   SLOW=background|utility: which cores Chrome gets
import { chromium, webkit } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , address, name, stay = 40, folder] = process.argv, profile = folder || fs.mkdtempSync(os.tmpdir() + '/eva2-phone-');
const desk = !!process.env.DESKTOP, wk = process.env.ENGINE === 'webkit';
const look = desk ? {viewport:{width:1280, height:760}} : {viewport:{width:915, height:412}, deviceScaleFactor:2.6, hasTouch:true, isMobile:true, ...(wk ? {userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.5 Mobile/15E148 Safari/604.1'} : {})};
const b = wk ? await webkit.launchPersistentContext(profile, {headless:true, ...look}) : await chromium.launchPersistentContext(profile, {channel:'chrome', headless:true, ...look, args:['--autoplay-policy=no-user-gesture-required', '--mute-audio']});
const p = b.pages()[0], began = Date.now(), at = () => +((Date.now() - began) / 1000).toFixed(1), marks = [], faults = []; p.on('pageerror', e => faults.push(e.message));
const events = [], asked = []; p.on('request', r => { if (/\/(disc|hd)\//.test(r.url())) asked.push(at()); });
await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
await p.addInitScript(scale => { try { const o = JSON.parse(localStorage.getItem('pspweb-ui') || '{}'); o.scale = scale; if (location.search.includes('thirty')) o.rate = 30; localStorage.setItem('pspweb-ui', JSON.stringify(o)); } catch {} }, +(process.env.SCALE || 3));
await p.addInitScript(() => { window.long = []; try { new PerformanceObserver(l => long.push(...l.getEntries().map(e => [Math.round(performance.timeOrigin + e.startTime), Math.round(e.duration)]))).observe({type:'longtask'}); } catch {} });
const t0 = Date.now(); await p.goto(address + '?profile' + (process.env.QUERY || '')); await p.waitForFunction(() => typeof titleScreen === 'object');
for (let i = 0; i < 60 && await p.evaluate(() => titleScreen.scene) !== 'menu'; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(250); }
await p.evaluate(() => document.getElementById('play').click()); await p.waitForTimeout(800); if (await p.locator('#play-here').isVisible().catch(() => false)) await p.tap('#play-here'); await p.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, {timeout:wk ? 8000 : 60000}).catch(() => {}); await p.waitForTimeout(2500);
await p.evaluate(() => { document.getElementById('skip').click(); if (stage === 'opening' || stage === 'leaving') { stage = 'opening'; enterGame(); } });
const g = await (await p.waitForSelector('#game', {state:'attached'})).contentFrame(); await g.waitForFunction(() => window.T && window.gameControls, null, {timeout:90000});
const taps = wk && setInterval(() => p.touchscreen.tap(450, 190).catch(() => {}), 9000); setTimeout(() => clearInterval(taps), 20000);
const secs = []; let last = ''; const timer = setInterval(async () => { try { const [r, t] = await g.evaluate(() => [Module.pspRate, document.getElementById('profile')?.textContent]); if (t && t !== last) { last = t; secs.push([at(), r?.fps, r?.speed, t]); } } catch {} }, 500);
await p.exposeFunction('noteMark', w => { marks.push([at(), w]); });
const walk = g.evaluate(async seconds => {
  for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await noteMark('title'); await T.sleep(1500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(800); await T.choose(1); await noteMark('chosen');
  T.key('ControlLeft', 'keydown'); await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 100000); T.key('ControlLeft', 'keyup');
  await noteMark('bedroom'); await T.free(); await T.leaveRoom(); await noteMark('living room');
  const end = performance.now() + seconds * 1000, way = [[-0.8, 5], [-0.8, -2.2]];
  for (let i = 0; performance.now() < end; ++i) await T.goTo(...way[i % 2]);
  await noteMark('end');
}, +stay);
await Promise.race([walk.catch(e => faults.push(String(e).slice(0, 200))), p.waitForTimeout(210000)]); clearInterval(timer); console.log(name, 'sound', JSON.stringify(await g.evaluate(() => sound.context && [sound.context.sampleRate, sound.context.baseLatency, sound.context.outputLatency, sound.context.state, sound.node ? 1 : 0]).catch(e => String(e))));
const long = await g.evaluate(() => long).catch(() => []);
{ const n = {}; for (const s of asked) n[Math.floor(s / 5) * 5] = (n[Math.floor(s / 5) * 5] || 0) + 1; console.log(name, 'pieces fetched in each 5 s', JSON.stringify(n)); } await p.screenshot({path:name + '.png'}); await b.close().catch(() => {}); if (!folder) fs.rmSync(profile, {recursive:true, force:true});
fs.writeFileSync(name + '.json', JSON.stringify({began, marks, secs, long, events, faults}));
const room = marks.find(m => m[1] === 'living room')?.[0] ?? Infinity, inRoom = secs.filter(s => s[0] > room + 2), mean = a => a.reduce((x, y) => x + y, 0) / a.length;
console.log(name, marks.map(m => m.join(' ')).join(' | '), '\n  in the room: speed', mean(inRoom.map(s => s[2])).toFixed(3), 'fps', mean(inRoom.map(s => s[1])).toFixed(1), '| long tasks', long.filter(l => (l[0] - began) / 1000 > room).map(l => l[1]).sort((a, b) => b - a).slice(0, 12).join(' '), '\n  last line:', secs.at(-1)?.[3], faults.length ? 'FAULTS ' + faults.slice(0, 3) : '');
