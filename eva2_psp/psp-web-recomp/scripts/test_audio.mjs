// Exercise the actual AudioWorklet with synthetic game frames, without audio hardware.
// Run with node scripts/test_audio.mjs.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const shell = readFileSync(new URL('../profile/web/shell.html', import.meta.url), 'utf8');
const worklet = vm.runInNewContext(shell.slice(shell.indexOf('var WORKLET ='), shell.indexOf('var sound =')) + 'WORKLET');
let Output;
vm.runInNewContext(worklet, {
  AudioWorkletProcessor: class { port = { postMessage() {} }; },
  registerProcessor(name, processor) { Output = processor; }
});

const PHONE = {start:4410, least:2940, most:6615};
for (const [rate, options, floor, most] of [[44100, {}, 1470, 4410], [48000, {}, 1470, 4410], [48000, PHONE, 2940, 6615]]) {
  const player = new Output({processorOptions: {rate, ...options}});
  const channels = [new Float32Array(128), new Float32Array(128)];
  let sent = 0, before = 0, before2 = 0, roughest = 0, lowest = 1;
  // A steady tone of 220 Hz: any cut or missing piece bends the wave more than the tone itself does.
  const push = () => {
    const data = new Float32Array(735 * 2);
    for (let i = 0; i < 735; ++i, ++sent) data[2 * i] = data[2 * i + 1] = 0.5 * Math.sin(sent * 2 * Math.PI * 220 / 44100);
    player.port.onmessage({data});
  };
  const render = () => {
    player.process([], [channels]);
    let loudest = 0;
    for (const s of channels[0]) {
      roughest = Math.max(roughest, Math.abs(s - 2 * before + before2)); before2 = before; before = s; loudest = Math.max(loudest, Math.abs(s));
    }
    return loudest;
  };
  let now = 0, due = 0;
  // `late`: how many of the PSP's frames at `frame` are still to come
  const play = (seconds, late = () => 0) => {
    for (const end = now + seconds * rate; now < end; now += 128) {
      while (due + late(Math.floor(due / (rate / 60))) * rate / 60 <= now) { push(); due += rate / 60; }
      lowest = Math.min(lowest, render());
    }
  };
  play(1); roughest = 0; lowest = 1;
  play(100);
  assert.equal(player.under, 0);
  assert.equal(player.repeated, 0);
  assert.equal(player.target, floor); // the least wait there is, after a hundred quiet seconds
  assert.ok(player.frames / 44.1 < floor / 44.1 + 20);
  const tone = roughest;
  assert.ok(tone < 0.001);
  // Six refreshes in a row without a frame, every two seconds, as on a slow phone: not heard as a cut or a hole, and it learns.
  const gaps = frame => (frame % 120 < 6 ? 6 - frame % 120 : 0);
  play(6, gaps);
  assert.ok(player.under <= (options.start ? 0 : 1)); // the first is longer than what a computer lets wait: once it fades out
  const learned = player.under;
  lowest = 1;
  play(54, gaps);
  assert.equal(player.under, learned);
  assert.ok(player.target <= most && player.target > floor, 'target ' + player.target);
  assert.ok(player.repeated / 44100 < 1, 'repeated ' + player.repeated); // of 3 s that came late
  assert.ok(roughest < 0.004, 'a click: ' + roughest);
  assert.ok(lowest > 0.1, 'a hole: ' + lowest);
  // The game at 85 % speed, then as fast as it should be again.
  const start = due / (rate / 60), slow = [player.repeated, player.under];
  play(20, frame => (frame - start) * 0.15 / 0.85);
  assert.equal(player.under, slow[1]);
  assert.ok(roughest < 0.004, 'a click at 85 %: ' + roughest);
  due = now;
  // Nothing at all for half a second: out softly, silence, in again softly.
  for (let i = 0; i < 0.5 * rate / 128; ++i) render();
  assert.equal(player.under, slow[1] + 1);
  assert.ok(channels.every(c => c.every(s => s === 0)));
  now = due = 0;
  play(5);
  assert.ok(roughest < 0.004, 'a click around a pause: ' + roughest);
  // Much too much at once is left out.
  for (let i = 0; i < 40; ++i) push();
  now = due = 0;
  play(3);
  assert.ok(player.frames <= player.target + 1102 + 735, 'left ' + player.frames);
  assert.ok(roughest < 0.004, 'a click at a jump: ' + roughest);
  // Six quiet minutes later it waits no longer than at first.
  play(400);
  assert.equal(player.target, floor);
  player.port.onmessage({data: null}); // mute
  for (let i = 0; i < 6; ++i) render(); // 16 ms, softly
  assert.ok(roughest < 0.004, 'a click at mute: ' + roughest);
  assert.equal(player.frames, 0);
  assert.ok(channels.every(c => c.every(s => s === 0)));
  console.log(rate + ' Hz' + (options.start ? ', phone' : '') + ' passed; roughest ' + roughest.toFixed(5) + ', the tone alone ' + tone.toFixed(5));
}
