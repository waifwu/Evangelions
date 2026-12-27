// Real Firefox as a desktop computer, kept open and driven over http: POST /eval (function text), GET /shot?file=
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import http from 'node:http'; import os from 'node:os';
const [, , address, control = 9444, bidi = 9335] = process.argv, folder = fs.mkdtempSync(os.tmpdir() + '/eva2-firefox-');
const prefs = {'media.autoplay.default':0, 'media.autoplay.blocking_policy':0, 'remote.active-protocols':1, 'datareporting.policy.dataSubmissionEnabled':false, 'app.update.enabled':false, 'browser.shell.checkDefaultBrowser':false, 'media.volume_scale':'0.0', 'toolkit.telemetry.enabled':false, ...JSON.parse(process.env.PREFS || '{}')};
fs.writeFileSync(folder + '/user.js', Object.entries(prefs).map(([k, v]) => `user_pref(${JSON.stringify(k)}, ${JSON.stringify(v)});`).join('\n'));
const fox = spawn('/Applications/Firefox.app/Contents/MacOS/firefox', ['--headless', '--no-remote', '--profile', folder, '--remote-debugging-port', bidi, '--width', '1280', '--height', '800'], {stdio:['ignore', fs.openSync(os.tmpdir() + '/eva2-firefox' + control + '.log', 'w'), fs.openSync(os.tmpdir() + '/eva2-firefox' + control + '.err', 'w')]});
fs.writeFileSync(os.tmpdir() + '/eva2-pid' + control, String(fox.pid));
const sleep = ms => new Promise(r => setTimeout(r, ms)); let ws;
for (let i = 0; i < 120 && !ws; i++) { await sleep(250); ws = await new Promise(r => { const w = new WebSocket(`ws://127.0.0.1:${bidi}/session`); w.onopen = () => r(w); w.onerror = () => r(); }); }
console.log(ws ? 'connected' : 'no connection'); let id = 0; const waits = new Map(), log = fs.createWriteStream(os.tmpdir() + '/eva2-console' + control + '.log');
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id) { waits.get(m.id)?.(m); waits.delete(m.id); } else if (m.method === 'log.entryAdded') log.write(new Date().toISOString().slice(11, 23) + ' ' + m.params.level + ' ' + m.params.text + '\n'); };
const send = (method, params) => new Promise((r, x) => { waits.set(++id, m => m.type === 'error' ? x(new Error(method + ': ' + m.message.slice(0, 500))) : r(m.result)); ws.send(JSON.stringify({id, method, params})); });
await send('session.new', {capabilities:{}}); await send('session.subscribe', {events:['log.entryAdded']});
const context = (await send('browsingContext.getTree', {})).contexts[0].context;
const helpers = fs.readFileSync(new URL('../pacing/helpers.js', import.meta.url), 'utf8');
await send('script.addPreloadScript', {functionDeclaration:`() => { ${helpers} }`});
await send('browsingContext.navigate', {context, url:address, wait:'interactive'});
const run = async text => { const r = await send('script.evaluate', {expression:`(async () => JSON.stringify(await (${text})()))()`, target:{context}, awaitPromise:true, userActivation:true}); if (r.type === 'exception') throw new Error(r.exceptionDetails.text.slice(0, 500)); return r.result.value; };
http.createServer(async (q, a) => {
  try {
    const u = new URL(q.url, 'http://x');
    if (u.pathname === '/shot') { const s = await Promise.race([send('browsingContext.captureScreenshot', {context}), sleep(8000).then(() => { throw new Error('no picture in 8 s'); })]); fs.writeFileSync(u.searchParams.get('file'), Buffer.from(s.data, 'base64')); a.end('ok\n'); return; }
    if (u.pathname === '/quit') { a.end('bye\n'); ws.close(); fox.kill(); await sleep(1500); fs.rmSync(folder, {recursive:true, force:true, maxRetries:5}); process.exit(0); }
    let body = ''; for await (const c of q) body += c;
    a.end((await run(body)) + '\n');
  } catch (e) { a.end('FAULT ' + e.message + '\n'); }
}).listen(+control, '127.0.0.1');
console.log('ready');
