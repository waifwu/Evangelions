// A phone-like visit: node phone.mjs <address> <name> <seconds in the room> [profile folder]   SLOW=background|utility: which cores Chrome gets
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os';
const [, , address, name, stay = 40, folder] = process.argv, profile = folder || fs.mkdtempSync(os.tmpdir() + '/eva2-phone-');
const b = await chromium.launchPersistentContext(profile, {executablePath:decodeURIComponent(new URL('slowchrome.sh', import.meta.url).pathname), headless:true, viewport:{width:915, height:412}, deviceScaleFactor:2.6, hasTouch:true, isMobile:true,
  userAgent:'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Mobile Safari/537.36', args:['--autoplay-policy=no-user-gesture-required', '--mute-audio']});
const p = b.pages()[0], began = Date.now(), at = () => +((Date.now() - began) / 1000).toFixed(1), marks = [], faults = []; p.on('pageerror', e => faults.push(e.message));
const cdp = await b.newCDPSession(p); const events = [];
await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
await p.addInitScript(scale => { try { const o = JSON.parse(localStorage.getItem('pspweb-ui') || '{}'); o.scale = scale; localStorage.setItem('pspweb-ui', JSON.stringify(o)); } catch {} }, +(process.env.SCALE || 3));
await p.addInitScript(() => { window.long = []; try { new PerformanceObserver(l => long.push(...l.getEntries().map(e => [Math.round(performance.timeOrigin + e.startTime), Math.round(e.duration)]))).observe({type:'longtask'}); } catch {} });
if (process.env.TRACE) { cdp.on('Tracing.dataCollected', e => events.push(...e.value)); await cdp.send('Tracing.start', {transferMode:'ReportEvents', traceConfig:{includedCategories:['v8.wasm', 'disabled-by-default-v8.wasm.detailed', 'disabled-by-default-v8.wasm.turbofan', 'v8', 'devtools.timeline', 'toplevel'], recordMode:'recordAsMuchAsPossible'}}).catch(e => faults.push('trace ' + e.message)); }
const t0 = Date.now(); await p.goto(address + '?profile' + (process.env.QUERY || '')); await p.waitForFunction(() => typeof titleScreen === 'object');
for (let i = 0; i < 60 && await p.evaluate(() => titleScreen.scene) !== 'menu'; i++) { await p.keyboard.press('Enter'); await p.waitForTimeout(250); }
await p.evaluate(() => document.getElementById('play').click()); await p.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, {timeout:90000}).catch(() => {}); await p.waitForTimeout(3000);
await p.evaluate(() => document.getElementById('skip').click());
const g = await (await p.waitForSelector('#game', {state:'attached'})).contentFrame(); await g.waitForFunction(() => window.T && window.gameControls, null, {timeout:90000});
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
await Promise.race([walk.catch(e => faults.push(String(e).slice(0, 200))), p.waitForTimeout(210000)]); clearInterval(timer);
const long = await g.evaluate(() => long).catch(() => []);
if (process.env.TRACE) { const done = new Promise(r => cdp.once('Tracing.tracingComplete', r)); await cdp.send('Tracing.end'); await done; }
await p.screenshot({path:name + '.png'}); await b.close().catch(() => {}); if (!folder) fs.rmSync(profile, {recursive:true, force:true});
fs.writeFileSync(name + '.json', JSON.stringify({began, marks, secs, long, events, faults}));
const room = marks.find(m => m[1] === 'living room')?.[0] ?? Infinity, inRoom = secs.filter(s => s[0] > room + 2), mean = a => a.reduce((x, y) => x + y, 0) / a.length;
console.log(name, marks.map(m => m.join(' ')).join(' | '), '\n  in the room: speed', mean(inRoom.map(s => s[2])).toFixed(3), 'fps', mean(inRoom.map(s => s[1])).toFixed(1), '| long tasks', long.filter(l => (l[0] - began) / 1000 > room).map(l => l[1]).sort((a, b) => b - a).slice(0, 12).join(' '), '\n  last line:', secs.at(-1)?.[3], faults.length ? 'FAULTS ' + faults.slice(0, 3) : '');
