// Puts the tall scissor (448 lines) that the health bar sets in battle into the game's own drawing lists, anywhere in the game.
window.tall = async (ms = 3000) => {
  const base = Module._pspweb_ram() >>> 0, words = () => new Uint32Array(HEAPU8.buffer, base, 0x2000000 >> 2);
  const from = [0xD5043DDF, 0x16043DDF], to = [0xD506FDDF, 0x1606FDDF]; let hits = 0, places = new Set();
  const w0 = words(); for (let i = 0; i < w0.length; ++i) if (w0[i] === from[0] || w0[i] === from[1]) places.add(i);
  const end = performance.now() + ms;
  while (performance.now() < end) { const w = words(); for (const i of places) { const k = from.indexOf(w[i]); if (k >= 0) { w[i] = to[k]; ++hits; } } await new Promise(r => { const c = new MessageChannel(); c.port1.onmessage = r; c.port2.postMessage(0); }); }
  const w = words(); for (const i of places) { const k = to.indexOf(w[i]); if (k >= 0) w[i] = from[k]; }
  return places.size + ' places, ' + hits + ' written';
};
