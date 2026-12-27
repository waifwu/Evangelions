// Runs the page's own sound processor over recorded deliveries: node sim.mjs <shell.html> <recording...>; RULES in here
import fs from 'node:fs';
const [, , shell, ...files] = process.argv;
const html = fs.readFileSync(shell, 'utf8'), text = html.slice(html.indexOf('var WORKLET ='), html.indexOf('var sound ='));
const source = new Function(text + ';return WORKLET')();
const change = pairs => { let s = source; for (const [a, b] of pairs) { if (s.split(a).length < 2) throw new Error('missing ' + a); s = s.replaceAll(a, b); } return s; };
const rules = { 'as it is': [], ...(process.env.ONLY ? {} : {
  'least 33 ms': [['Math.max(2205, this.target - 735)', 'Math.max(1470, this.target - 735)']],
  'measured': [
    ['this.drift = 0; this.under = 0;', 'this.drift = 0; this.least = 1103; this.low = Infinity; this.under = 0;'],
    ['{ this.target = Math.max(2205, this.target - 735); this.stable = 0; }', '{ if (this.target > 2205) this.target -= 735; else if (this.low >= 368 + 441) this.target = Math.max(this.least, this.target - 368); this.stable = 0; this.low = Infinity; }'],
    ['this.target = Math.min(4410, this.target + 735);', 'if (this.target < 2205) this.least = 2205; this.target = Math.max(this.least, Math.min(4410, this.target + 735)); this.low = Infinity;'],
    ['this.queue.shift(); }\n    }\n    return true;', 'this.queue.shift(); }\n    }\n    if (this.primed) this.low = Math.min(this.low, this.frames);\n    return true;'] ],
  'least 25 ms': [['Math.max(2205, this.target - 735)', 'Math.max(1103, this.target - 735)']] }) };
export function run(source, log) {
  let Made; class AudioWorkletProcessor { constructor() { this.port = { postMessage() {} }; } }
  new Function('AudioWorkletProcessor', 'registerProcessor', 'sampleRate', source)(AudioWorkletProcessor, (n, c) => { Made = c; }, 44100);
  const p = new Made({ processorOptions: { rate: 44100 } }), out = [[new Float32Array(128), new Float32Array(128)]];
  let level = 0, n = 0, late = 0, m = 0, under = 0; const gaps = []; const half = log.length / 2;
  for (let i = 0; i < log.length; i += 4) {
    for (let k = 0; k < log[i]; k++) { p.process([], out); if (p.under !== under) { under = p.under; gaps.push(+((log[i + 3] - log[3]) / 1000).toFixed(1)); } if (p.primed) { level += p.frames; n++; if (i > half) { late += p.frames; m++; } } }
    const d = new Float32Array(log[i + 1] * 2).fill(0.1); p.port.onmessage({ data: d });
  }
  return { gaps, mean: level / n / 44.1, late: late / m / 44.1, target: p.target / 44.1 };
}
if (process.argv[1].endsWith('sim.mjs')) for (const f of files) { let [log] = JSON.parse(fs.readFileSync(f + '-sound.json')); if (process.env.LONG) { const cut = Math.floor(log.length / 12) * 4, tail = log.slice(cut), span = log.at(-1) - log[cut + 3] + 17; for (let k = 1; k <= +process.env.LONG; k++) for (let i = 0; i < tail.length; i += 4) log.push(tail[i], tail[i + 1], tail[i + 2], tail[i + 3] + k * span); } console.log(f, (log.length / 4 / 60).toFixed(0) + ' s');
  for (const [name, pairs] of Object.entries(rules)) { const r = run(change(pairs), log); console.log('  ' + name.padEnd(14), 'gaps', r.gaps.length, JSON.stringify(r.gaps.slice(0, 8)), 'waits on average', r.mean.toFixed(1), 'second half', r.late.toFixed(1), 'ms; reserve at the end', r.target.toFixed(1)); } }
