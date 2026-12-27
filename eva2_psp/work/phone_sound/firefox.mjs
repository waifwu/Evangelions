// The real Firefox as a phone: node firefox.mjs <address> <name> <seconds>
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os';
const [, , address, name, stay = 15] = process.argv, folder = fs.mkdtempSync(os.tmpdir() + '/eva2-fox-'), port = +(process.env.PORT || 9333);
fs.writeFileSync(folder + '/user.js', Object.entries({'ui.primaryPointerCapabilities':1, 'ui.allPointerCapabilities':1, 'dom.w3c_touch_events.enabled':1, 'media.autoplay.default':0, 'media.autoplay.blocking_policy':0, 'remote.active-protocols':1, 'datareporting.policy.dataSubmissionEnabled':false, 'app.update.enabled':false, 'browser.shell.checkDefaultBrowser':false, 'media.volume_scale':'0.0',
  'general.useragent.override':'Mozilla/5.0 (Android 15; Mobile; rv:150.0) Gecko/150.0 Firefox/150.0'}).map(([k, v]) => `user_pref(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join('\n'));
const cmd = process.env.SLOW ? ['/usr/sbin/taskpolicy', ['-c', process.env.SLOW, '/Applications/Firefox.app/Contents/MacOS/firefox']] : ['/Applications/Firefox.app/Contents/MacOS/firefox', []];
const fox = spawn(cmd[0], [...cmd[1], '--headless', '--no-remote', '--profile', folder, '--remote-debugging-port', port, '--width', '915', '--height', '412'], {stdio:'ignore'});
const sleep = ms => new Promise(r => setTimeout(r, ms)); let ws;
for (let i = 0; i < 80 && !ws; i++) { await sleep(250); ws = await new Promise(r => { const w = new WebSocket(`ws://127.0.0.1:${port}/session`); w.onopen = () => r(w); w.onerror = () => r(); }); }
console.log(name, ws ? 'connected' : 'no connection'); let id = 0; const waits = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { waits.get(m.id)?.(m); waits.delete(m.id); } };
const send = (method, params) => new Promise((r, x) => { if (process.env.LOUD) console.log('>', method, JSON.stringify(params).slice(0, 90)); waits.set(++id, m => m.type === 'error' ? x(new Error(method + ': ' + m.message.slice(0, 300))) : r(m.result)); ws.send(JSON.stringify({id, method, params})); });
await send('session.new', {capabilities:{}}); const context = (await send('browsingContext.getTree', {})).contexts[0].context;
const run = async (text, userActivation = true) => { const r = await send('script.evaluate', {expression:`(async () => JSON.stringify(await (${text})()))()`, target:{context}, awaitPromise:true, userActivation}); if (r.type === 'exception') throw new Error(r.exceptionDetails.text.slice(0, 300)); return r.result.value && JSON.parse(r.result.value); };
const began = Date.now(), at = () => ((Date.now() - began) / 1000).toFixed(1), say = (...w) => console.log(name, at(), ...w); let bad;
try {
  const helpers = fs.readFileSync('/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js', 'utf8');
  await send('script.addPreloadScript', {functionDeclaration:`() => { try { const o = JSON.parse(localStorage.getItem('pspweb-ui') || '{}'); if ('${process.env.SCALE || 3}' !== '0') o.scale = +'${process.env.SCALE || 3}'; localStorage.setItem('pspweb-ui', JSON.stringify(o)); } catch {} ${helpers} }`});
  await send('browsingContext.navigate', {context, url:address + '?profile', wait:'interactive'});
  const enter = () => send('input.performActions', {context, actions:[{type:'key', id:'k', actions:[{type:'keyDown', value:'\uE007'}, {type:'pause', duration:40}, {type:'keyUp', value:'\uE007'}]}]});
  for (let i = 0; i < 80 && await run(`async () => typeof titleScreen === 'object' && titleScreen.scene`) !== 'menu'; i++) { await enter(); await sleep(300); }
  await run(`async () => { document.getElementById('play').click(); }`); say('start');
  await run(`async () => { const s = performance.now(); while (performance.now() - s < 60000 && (!document.getElementById('loading').hidden || movie.paused)) await new Promise(r => setTimeout(r, 200)); await new Promise(r => setTimeout(r, 2500)); document.getElementById('skip').click(); }`); say('skipped');
  await run(`async () => { let w; while (!(w = document.getElementById('game')?.contentWindow)?.gameControls || !w.eval('typeof T === "object"')) await new Promise(r => setTimeout(r, 200)); window.W = w; const T = w.eval('T');
    for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); } }`); say('title');
  await run(`async () => { const T = W.eval('T'); await T.sleep(1500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(800); await T.choose(1);
    T.key('ControlLeft', 'keydown'); await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 100000); T.key('ControlLeft', 'keyup'); await T.free(); }`); say('bedroom');
  const look = `async () => ({line:W.document.getElementById('profile')?.textContent, speed:W.eval('Module.pspRate'), sound:W.eval('sound.context && [sound.context.sampleRate, sound.context.baseLatency, sound.context.outputLatency, sound.context.state]')})`;
  await run(`async () => { const T = W.eval('T'); await T.leaveRoom(); }`); say('living room', JSON.stringify(await run(look)).slice(0, 900));
  await run(`async () => { const T = W.eval('T'), end = performance.now() + ${stay} * 1000; for (let i = 0; performance.now() < end; ++i) await T.goTo(...[[-0.8, 5], [-0.8, -2.2]][i % 2]); }`); say('end', JSON.stringify(await run(look)).slice(0, 900));
} catch (e) { bad = e; console.log(name, 'FAULT', e.message); }
ws.close(); fox.kill(); await sleep(1200); fs.rmSync(folder, {recursive:true, force:true, maxRetries:5}); process.exit(bad ? 1 : 0);
