// rec.mjs <port> <name> <seconds>: taps through the voiced lines of scenario 1's opening while they speak; writes each channel and the finished mix
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs'; import fs from 'node:fs';
const [, , port, name, secs = 40] = process.argv, out = (process.env.OUT || '.') + '/' + name, b = await chromium.launch({channel:'chrome', headless:true, args:['--autoplay-policy=no-user-gesture-required', '--mute-audio']}), p = await b.newPage({viewport:{width:1280, height:760}}), faults = [];
p.on('pageerror', e => faults.push(e.message)); await p.addInitScript({path:'/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js'});
await p.goto(`http://127.0.0.1:${port}/index.html?direct&profile`);
const limit = setTimeout(() => { console.log(name, 'TOOK TOO LONG', faults); process.exit(1); }, 130000);
const got = await p.evaluate(async secs => {
  for (let i = 0; i < 900 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await T.sleep(1500); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 30000); await T.sleep(800); await T.choose(0);
  const I = gameControls.inspect, state = () => I.attach() ? I.word(I.program + 0x1daa00 + 0x10ae88) : 0, notes = [];
  const rec = [], old = Module.pspAudio; let mixed = 0; Module.pspAudio = s => { rec.push(s.slice()); mixed += s.length / 2; old(s); };
  await T.until(() => { if (!state()) T.tap('Enter', 40); return state(); }, 30000);
  if (Module._pspweb_tap) Module._pspweb_tap(1); const t0 = performance.now();
  const at = () => [Math.round(performance.now() - t0), Module._pspweb_tap ? Module._pspweb_tap(2) : 0, mixed];
  while (performance.now() - t0 < secs * 1000) {
    if (!await T.until(state, 5000)) { await T.tap('Enter', 40); continue; }
    await T.sleep(650 + Math.random() * 900); if (!state()) { await T.tap('Enter', 40); continue; }
    const before = state(), text = T.screen().text; notes.push(['tap', ...at(), before, String(text).slice(0, 40)]); await T.tap('Enter', 40);
    let s = before; for (const e = performance.now() + 400; performance.now() < e; await T.sleep(4)) if (state() !== s) { s = state(); notes.push(['state', ...at(), s]); if (!s) break; }
  }
  await T.sleep(300); Module.pspAudio = old;
  const b64 = u => { let t = ''; for (let i = 0; i < u.length; i += 32768) t += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(t); };
  const all = new Int16Array(rec.reduce((a, s) => a + s.length, 0)); let o = 0; for (const s of rec) { all.set(s, o); o += s.length; }
  const chans = []; if (Module._pspweb_tap) { const n = Module._pspweb_tap(2), base = Module._pspweb_tap(3) >>> 0; for (let c = 0; c < 9; c++) { const u = new Uint8Array(HEAPU8.buffer, base + c * 44100 * 60 * 2, n * 2).slice(); chans.push(u.some(x => x) ? b64(u) : null); } }
  const text = Module._pspweb_tap ? new TextDecoder().decode(new Uint8Array(HEAPU8.buffer, Module._pspweb_tap(4) >>> 0, Module._pspweb_tap(5)).slice()) : ""; return {text, notes, mix:b64(new Uint8Array(all.buffer)), chans};
}, +secs); clearTimeout(limit);
fs.writeFileSync(out + '.mix.s16', Buffer.from(got.mix, 'base64')); got.chans.forEach((c, i) => c && fs.writeFileSync(`${out}.ch${i}.s16`, Buffer.from(c, 'base64'))); fs.writeFileSync(out + '.json', JSON.stringify(got.notes));
fs.writeFileSync(out + '.calls.txt', got.text); console.log(name, got.notes.filter(n => n[0] === 'tap').length, 'taps, channels', got.chans.map((c, i) => c ? i : '').join(' '), faults); got.notes.slice(0, 14).forEach(n => console.log(' ', n.join(' | '))); await p.screenshot({path:out + '.png'}); await b.close();
