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

for (const rate of [44100, 48000]) {
  const player = new Output({processorOptions: {rate}});
  const channels = [new Float32Array(128), new Float32Array(128)];
  const push = () => player.port.onmessage({data: new Float32Array(735 * 2).fill(0.5)});
  const render = () => player.process([], [channels]);
  const steady = seconds => {
    let due = 0;
    for (let frame = 0; frame < seconds * rate; frame += 128) {
      if (frame >= due) { push(); due += rate / 60; }
      render();
      if (frame >= rate) assert.equal(channels[0][0], 0.5);
    }
  };
  steady(36);
  assert.equal(player.under, 0);
  assert.equal(player.target, 2205);
  assert.ok(player.frames / 44.1 < 70);
  for (let i = 0; i < 60; ++i) render(); // a long scheduling stall
  assert.equal(player.under, 1);
  assert.equal(player.target, 2940);
  steady(12);
  assert.equal(player.under, 1);
  assert.equal(player.target, 2205);
  for (let i = 0; i < 30; ++i) push();
  assert.ok(player.frames <= 4410);
  player.port.onmessage({data: null}); // mute
  render();
  assert.equal(player.frames, 0);
  assert.equal(player.under, 1);
  assert.ok(channels.every(c => c.every(s => s === 0)));
  console.log(rate + ' Hz passed');
}
