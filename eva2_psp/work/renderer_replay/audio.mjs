import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import http from 'node:http';
const shell = fs.readFileSync(process.argv[2], 'utf8');
const worklet = shell.slice(shell.indexOf('var WORKLET ='), shell.indexOf('var sound ='));
const srv = http.createServer((q, r) => { r.writeHead(200, {'Content-Type':'text/html','Cross-Origin-Opener-Policy':'same-origin','Cross-Origin-Embedder-Policy':'require-corp'}); r.end('<title>t</title>'); }).listen(0, '127.0.0.1');
await new Promise(d => srv.once('listening', d));
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const p = await b.newPage(); await p.goto('http://127.0.0.1:' + srv.address().port);
console.log(await p.evaluate(async source => {
  const WORKLET = new Function(source + ';return WORKLET')();
  const c = new AudioContext({ sampleRate: 44100, latencyHint: 'interactive' });
  await c.audioWorklet.addModule(URL.createObjectURL(new Blob([WORKLET], { type: 'application/javascript' })));
  const n = new AudioWorkletNode(c, 'psp-output', { outputChannelCount: [2], processorOptions: { rate: c.sampleRate } });
  let stats; n.port.onmessage = e => stats = e.data; n.connect(c.destination); await c.resume();
  const heap = new Int16Array(new SharedArrayBuffer(1470 * 2)); for (let i = 0; i < 1470; i++) heap[i] = 20000 * Math.sin(i / 9);
  const costs = []; const began = performance.now(); let sent = 0;
  await new Promise(done => { const t = () => { const now = performance.now(); if (now - began > 25000) return done();
    while (sent < (now - began) * .06) { const a = performance.now(); const d = new Float32Array(heap.length); for (let i = 0; i < heap.length; i++) d[i] = heap[i] / 32768; n.port.postMessage(d, [d.buffer]); costs.push(performance.now() - a); ++sent; }
    requestAnimationFrame(t); }; t(); });
  costs.sort((a, b) => a - b); return { isolated: crossOriginIsolated, state: c.state, sent, median: costs[costs.length >> 1], p95: costs[costs.length * .95 | 0], max: costs.at(-1), stats };
}, worklet));
await b.close(); srv.close();
