// Walking helpers for the page, from ../saves/menu.mjs (window.T).
(() => {
  const T = window.T = {
    key(code, type) { document.getElementById('canvas').dispatchEvent(new KeyboardEvent(type, { code, key: code, bubbles: true, cancelable: true })); },
    sleep: ms => new Promise(r => setTimeout(r, ms)),
    async until(f, ms = 5000) { for (const end = performance.now() + ms; performance.now() < end; await T.sleep(30)) { const r = f(); if (r) return r; } return null; },
    async tap(code, ms = 90) { T.key(code, 'keydown'); await T.sleep(ms); T.key(code, 'keyup'); await T.sleep(ms); },
    screen() { const I = window.gameControls?.inspect; return I?.attach() && I.screen() || {}; },
    room() { return /^room/.test(T.screen().id); },
    map() { const I = gameControls.inspect, s = T.screen(); return typeof s.id === 'number' && I.word(s.id + 0x94) === I.program + 0xdb478; },
    list() { const s = T.screen(); return typeof s.id === 'number' && !!s.rows && !T.map(); },
    saves() { return document.getElementById('saves').open; },
    // Ends talks and lists until Shinji can walk.
    async free(ms = 30000) {
      for (const end = performance.now() + ms; performance.now() < end;) {
        if (T.map()) return true;
        if (T.room()) { await T.sleep(350); if (T.room()) return true; continue; }
        const s = T.screen(), id = s.id;
        if (s.text) { await T.tap('Enter'); continue; }
        await T.tap('Backspace');
        await T.until(() => T.screen().id !== id, 600);
        if (T.screen().id === id && s.rows) await T.tap('Enter');
      }
      return false;
    },
    async goTo(x, z, ms = 12000) {
      const held = new Set(), hold = keys => { for (const k of held) if (!keys.includes(k)) { T.key(k, 'keyup'); held.delete(k); } for (const k of keys) if (!held.has(k)) { T.key(k, 'keydown'); held.add(k); } };
      let best = 1e9, since = performance.now();
      for (const end = performance.now() + ms; performance.now() < end; await T.sleep(40)) {
        if (T.map()) break;
        const w = T.room() && T.screen().walk;
        if (!w) { hold([]); await T.free(); since = performance.now(); continue; }
        const dx = x - w.from.x, dz = z - w.from.z, d = Math.hypot(dx, dz), h = w.heading, l = Math.hypot(h.x, h.z);
        if (d < 0.25) { hold([]); return true; }
        if (d < best - 0.05) { best = d; since = performance.now(); } else if (performance.now() - since > 1500) break;
        const right = (dz * h.x - dx * h.z) / l, up = (dx * h.x + dz * h.z) / l, keys = [];
        if (Math.abs(right) > 0.38 * d) keys.push(right > 0 ? 'KeyD' : 'KeyA');
        if (Math.abs(up) > 0.38 * d) keys.push(up > 0 ? 'KeyW' : 'KeyS');
        hold(keys);
      }
      hold([]);
      const w = T.screen().walk;
      return w ? [w.from.x.toFixed(1), w.from.z.toFixed(1), T.screen().id].join(' ') : String(T.screen().id);
    },
    // The row `index` of the list that is open.
    async choose(index) {
      for (let i = 0; i < 20 && T.screen().cursor !== index; ++i) { await T.tap(T.screen().cursor < index ? 'ArrowDown' : 'ArrowUp'); await T.sleep(80); }
      if (T.screen().cursor !== index) return false;
      await T.tap('Enter');
      return true;
    }
  };
  T.leaveRoom = async () => {
    for (let i = 0; i < 4 && T.screen().id === 'room4'; ++i) { // the sliding door: "Open Fusum", then through it
      await T.goTo(-2.25, 6);
      await T.tap('Enter');
      if (await T.until(T.list, 1200)) await T.tap('Enter');
      await T.sleep(2500);
      T.key('KeyW', 'keydown');
      await T.until(() => T.room() && T.screen().id !== 'room4', 3000);
      T.key('KeyW', 'keyup');
      await T.free();
    }
    return T.screen().id;
  };
  // Notes every refresh until stopped: when, what the page ran and showed, the camera and the player.
  // With `keep`, up to that many of the pictures themselves too, as shown at each refresh (T.kept).
  T.note = (keep = 0) => {
    const source = document.getElementById('canvas');
    T.kept = [];
    const rows = [], was = Module.pspFrame; let frame = [0, 0, 0], on = true;
    Module.pspFrame = function (cost, frames, shown) { frame = [cost, frames, shown]; return was.apply(this, arguments); };
    const tick = t => {
      if (!on) return;
      const now = performance.now(), s = T.screen(), w = s.walk;
      rows.push({ t, now, cost: frame[0], ran: frame[1], shown: frame[2], id: s.id, m: w ? Array.from(w.camera.m) : null, e: w ? [w.camera.x, w.camera.y, w.camera.z] : null, p: w ? [w.from.x, w.from.y, w.from.z] : null });
      frame = [0, 0, 0];
      if (T.kept.length < keep) T.kept.push(createImageBitmap(source));
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    return () => { on = false; Module.pspFrame = was; return rows; };
  };
})();
