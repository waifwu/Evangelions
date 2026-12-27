// The buffered sound path of shell.html, fed a pure tone with uneven supply, mixed as the browser would; looks for clicks.
import fs from 'node:fs';
const src = fs.readFileSync(process.argv[2], 'utf8'), from = src.indexOf('  var BUF_RATE'), to = src.indexOf('  function updateSoundButton');
const F = 440, RATE = 48000;
function run(name, supply, seconds) {
  const placed = []; const ctx = { currentTime: 0, createBuffer: (c, n) => { const d = [new Float32Array(n), new Float32Array(n)]; return { getChannelData: i => d[i], d }; },
    createBufferSource() { const s = { playbackRate: { value: 1 }, connect() {}, disconnect() {}, stop() {}, start(t) { placed.push([t, s.playbackRate.value, s.buffer.d[0]]); } }; return s; } };
  const sound = { context: ctx, gain: {}, sources: new Set(), buffered: true };
  const push = new Function('sound', src.slice(from, to) + '\nreturn pushBuffered;')(sound);
  let phase = 0; const give = n => { const a = new Int16Array(n * 2); for (let i = 0; i < n; i++) { const v = Math.round(12000 * Math.sin(2 * Math.PI * F * phase++ / 44100)); a[i * 2] = a[i * 2 + 1] = v; } push(a); };
  for (const [t, n] of supply(seconds)) { ctx.currentTime = t; give(n); }
  const out = new Float64Array(Math.ceil((seconds + 1) * RATE));
  for (const [t, r, d] of placed) for (let i = Math.ceil(t * RATE); i < out.length; i++) { const x = (i / RATE - t) * 44100 * r; if (x >= d.length - 1) break; const k = Math.floor(x), f = x - k; out[i] += d[k] * (1 - f) + d[k + 1] * f; }
  // residual against a tone: second difference should equal -w^2 x; a click breaks it
  const w = 2 * Math.PI * F / RATE, a = Math.floor(0.5 * RATE), z = Math.floor((seconds - 0.2) * RATE); let worst = 0, clicks = 0, lastAt = -1e9, silent = 0;
  for (let i = a; i < z; i++) { const e = Math.abs(out[i + 1] - 2 * Math.cos(w) * out[i] + out[i - 1]) / 0.366; worst = Math.max(worst, e); if (e > 0.03 && i - lastAt > 480) { clicks++; } if (e > 0.03) lastAt = i; if (Math.abs(out[i]) + Math.abs(out[i + 1]) + Math.abs(out[i - 1]) < 1e-6) silent++; }
  const st = sound.stats; console.log(name.padEnd(34), 'worst step', worst.toFixed(4), '| clicks', clicks, '| silent ms', (silent / 48).toFixed(0), '| shortages', st.under, '| cut ms', (st.skipped / 44.1).toFixed(0), '| waiting at end ms', (st.queued / 44.1).toFixed(0));
}
const per = 44100 * 1001 / 30000;
const steady = (jitter, speed = 1) => function* (s) { let owed = 0; for (let i = 0; i * 1.001 / 30 < s; i++) { owed += per * speed; const n = Math.floor(owed); owed -= n; yield [i * 1.001 / 30 + (Math.sin(i * 7.3) * 0.5 + 0.5) * jitter, n]; } };
run('steady', steady(0), 30); run('uneven by up to 25 ms', steady(0.025), 30);
run('game at 97 % speed', steady(0.01, 0.97), 30); run('game at 85 % speed', steady(0.01, 0.85), 30);
run('150 ms halt every 5 s, then caught up', function* (s) { for (const [t, n] of steady(0.005)(s)) yield [t % 5 < 0.15 ? t - t % 5 + 0.15 : t, n]; }, 30);
run('250 ms halt every 5 s, then caught up', function* (s) { for (const [t, n] of steady(0.005)(s)) yield [t % 5 < 0.25 ? t - t % 5 + 0.25 : t, n]; }, 30);
