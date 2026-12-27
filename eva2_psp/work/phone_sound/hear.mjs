// Real sound of the game through the old and the new player with bad supply, and what is wrong in the result:
//   node hear.mjs <old shell.html> <new shell.html> <sound s16 stereo 44.1> <rate> [phone]
import fs from 'node:fs';
const [, , oldShell, newShell, wav, rate = 44100, phone] = process.argv;
const pcm = new Int16Array(fs.readFileSync(wav).buffer.slice(0));
function player(shell, options) {
  const html = fs.readFileSync(shell, 'utf8'), text = html.slice(html.indexOf('var WORKLET ='), html.indexOf('var sound ='));
  let Made; class P { constructor() { this.port = {postMessage() {}}; } }
  new Function('AudioWorkletProcessor', 'registerProcessor', 'sampleRate', new Function(text + ';return WORKLET')())(P, (n, c) => { Made = c; }, +rate);
  return new Made({processorOptions:options});
}
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
// when each of the game's frames arrives, in ms
const supplies = {
  'even, 60 a second': n => n * 16.683,
  'gaps of 2 to 6 refreshes (Chrome, measured)': (() => { let t = 0, hold = 0; const at = []; return n => { while (at.length <= n) { hold = 1; const r = rnd(); if (r > .82) hold = 2 + Math.floor(rnd() * 5); t += hold * 16.683; for (let k = 0; k < hold; k++) at.push(t); } return at[n]; }; })(),
  'the same, two frames at most each time': (() => { let t = 0; const at = []; return n => { while (at.length <= n) { const r = rnd(); const hold = r > .82 ? 2 + Math.floor(rnd() * 5) : 1; t += hold * 16.683; for (let k = 0; k < Math.min(2, hold); k++) at.push(t); } return at[n]; }; })(),
  'a pause of 130 ms every 7 s': n => Math.max(n * 16.683, Math.floor(n * 16.683 / 7000) * 7000 + 130),
  'game at 93 % speed': n => n * 16.683 / .93,
  'game at 80 % speed': n => n * 16.683 / .8 };
for (const [what, when] of Object.entries(supplies)) for (const [name, shell] of [['before', oldShell], ['now', newShell]]) {
  seed = 7; const p = player(shell, name === 'now' && phone ? {rate:+rate, start:4410, least:2940, most:6615} : {rate:+rate}); const out = [[new Float32Array(128), new Float32Array(128)]], all = [], frames = Math.floor(pcm.length / 1470); let n = 0, level = 0, blocks = 0;
  const seconds = Math.min(60, frames / 60), burst = phone ? 14 : 1; // blocks the device takes at once
  for (let i = 0; i < seconds * rate / 128; i++) {
    const t = Math.floor(i / burst) * burst * 128 / rate * 1000; while (n < frames && when(n) <= t) { const d = new Float32Array(1470); for (let k = 0; k < 1470; k++) d[k] = pcm[n * 1470 + k] / 32768; p.port.onmessage({data:d}); n++; }
    p.process([], out); all.push(...out[0][0]); level += p.frames; blocks++;
  }
  // a click: the wave breaks its own course far more than around it
  let clicks = 0, silent = 0, last = -1e9; const d2 = i => Math.abs(all[i - 2] - 3 * all[i - 1] + 3 * all[i] - all[i + 1]);
  for (let i = 400; i < all.length - 400; i++) { if (all[i] === 0) silent++; const d = d2(i); if (d > .02 && i - last > 500) { let near = 0; for (let k = 20; k < 220; k += 2) near = Math.max(near, d2(i - k), d2(i + k)); if (d > 4 * near) { clicks++; last = i; } } }
  console.log(what.padEnd(46), name.padEnd(7), 'clicks', String(clicks).padStart(4), '| dropouts', String(p.under).padStart(4), '| silent', (silent / rate).toFixed(2).padStart(6), 's of', seconds.toFixed(0), '| waits', (level / blocks / 44.1).toFixed(0).padStart(4), 'ms', p.repeated !== undefined ? '| repeated ' + (p.repeated / 44100).toFixed(2) + ' s, skipped ' + (p.skipped / 44100).toFixed(2) + ' s, asks for ' + (p.target / 44.1).toFixed(0) + ' ms, never under ' + (p.least / 44.1).toFixed(0) : '');
  if (process.env.WAV) { const s = new Int16Array(all.length); all.forEach((v, i) => { s[i] = Math.max(-32768, Math.min(32767, v * 32768)); }); fs.writeFileSync(process.env.WAV + '-' + what.replace(/\W+/g, '_').slice(0, 24) + '-' + name + '.s16', Buffer.from(s.buffer)); }
}
