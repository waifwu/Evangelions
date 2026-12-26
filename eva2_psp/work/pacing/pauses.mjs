// The pauses in scenes (web/pauses.js): plays scenes and follows every wait in them.
//   node pauses.mjs <page address> <folder> watch|cut <scene> ...
// A scene is the name of its archive in event/ without .har, such as cev0107; it is played in place of the first scene
// of scenario 1.  `watch`: no wait is ended, so it shows what would still have come in those the script would end.
// `cut`: as in the game.  Writes <folder>/<scene>.json and a sheet of pictures, one for each wait.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
const [, , address, folder, mode, ...names] = process.argv, LONGEST = +(process.env.LONGEST || 75) * 1000;
fs.mkdirSync(folder, { recursive: true });
for (const name of names) {
  const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-pauses-');
  const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 }, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
  const page = browser.pages()[0], errors = []; page.on('pageerror', e => errors.push(e.message));
  await page.addInitScript({ path: path.join(import.meta.dirname, 'helpers.js') });
  await page.goto(address);
  const got = await page.evaluate(async ([name, mode, LONGEST, SCALE]) => {
    const I = gameControls.inspect, SCENE = I.program + 0x1ed77c;
    for (let i = 0; i < 300 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
    await T.sleep(1200); await T.choose(0); await T.until(() => T.screen().id === 'scenarios', 20000); await T.sleep(400);
    if (SCALE) { const el = document.getElementById('scale'); el.value = SCALE; el.dispatchEvent(new Event('change')); }
    const put = (at, text) => { const to = Module._pspweb_ram() + (I.program + at & 0x1ffffff); for (let i = 0; i <= text.length; ++i) HEAPU8[to + i] = text.charCodeAt(i) || 0; };
    if (name !== 'tev0101') { put(0x1b6ea0, name); if (/^[ct]ev\d{4}$/.test(name)) put(0x1b82ac, name.slice(0, 3) + '_' + name.slice(3) + '.bin'); }
    const waits = [], W = 160, H = 91, small = Object.assign(document.createElement('canvas'), { width: 240, height: 136 }), pen = small.getContext('2d', { willReadFrequently: true });
    const sheet = Object.assign(document.createElement('canvas'), { width: W * 8, height: 12 * (H + 12) }), draw = sheet.getContext('2d');
    draw.fillStyle = '#334'; draw.fillRect(0, 0, sheet.width, sheet.height);
    let current = null, scene = 0;
    const words = at => String.fromCharCode(...HEAPU8.subarray(Module._pspweb_ram() + (at & 0x1ffffff), Module._pspweb_ram() + (at & 0x1ffffff) + 12)).split('\0')[0];
    gamePauses.seen = w => { current = { n: w.n, ms: w.ms, w, list: w.list, from: performance.now(), dark: [], light: [] }; waits.push(current); };
    if (mode === 'watch') { const black = Module._pspweb_black_pictures; let most = 0; Module._pspweb_black_pictures = () => { const k = black(); if (current) current.most = Math.max(current.most || 0, k); return 0; }; }
    await T.choose(0);
    const from = performance.now(); let done = 0, played = 0, first = 0, tap = 0;
    const running = () => I.word(I.word(SCENE) + 0xc) === scene && I.word(I.word(I.word(SCENE)) + 4) === 101; // the list of the first scene, number 101
    while (performance.now() - from < LONGEST) {
      const t = performance.now();
      if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter');
      if (!first && I.word(I.word(SCENE) + 0xc)) { first = t; scene = I.word(I.word(SCENE) + 0xc); }
      if (current && current.end === undefined) {
        const still = I.tasks().some(k => k.pc === 0x4676c) && I.word(I.word(SCENE) + 0x20) === current.n;
        if (still) {
          pen.drawImage(document.getElementById('canvas'), 0, 0, 240, 136);
          const p = pen.getImageData(0, 0, 240, 136).data; let top = 0; for (let i = 0; i < p.length; i += 4) top = Math.max(top, p[i], p[i + 1], p[i + 2]);
          const at = Math.round(t - current.from); (top <= 6 ? current.dark : current.light).push(at); if (top > (current.top || 0)) current.top = top;
          if (!current.pictured && (at > 250 || current.w.why === 'black')) {
            const k = waits.indexOf(current); current.pictured = true;
            if (k < 96) { const x = k % 8 * W, y = Math.floor(k / 8) * (H + 12); draw.drawImage(small, x, y + 11, W - 2, H - 2); draw.fillStyle = '#fd4'; draw.font = '10px sans-serif'; draw.fillText(`${current.n}: ${current.ms} ms ${current.w.why}`, x + 2, y + 9); }
          }
        } else current.end = Math.round(t - current.from);
      }
      if (t - tap > 120) { tap = t; if (T.screen().text || T.screen().rows) T.tap('Enter'); }
      if (first && !running()) { if (!done) done = t; if (t - done > 1500) break; } else done = 0;
      await T.sleep(12);
    }
    const state = I.word(SCENE);
    return { name, seconds: +((performance.now() - (first || from)) / 1000).toFixed(1), ended: !!done, last: I.word(state + 0x20), ended_waits: gamePauses.ended,
      waits: waits.map(w => ({ n: w.n, ms: w.ms, why: w.w.why, took: w.end, most: w.most, dark: w.dark.length, light: w.light.length, first_light: w.light[0], last_light: w.light.at(-1), top: w.top })), sheet: sheet.toDataURL('image/jpeg', 0.8) };
  }, [name, mode, LONGEST, process.env.SCALE || '']).catch(e => ({ name, error: e.message, waits: [] }));
  if (got.sheet) fs.writeFileSync(`${folder}/${name}.jpg`, Buffer.from(got.sheet.split(',')[1], 'base64'));
  delete got.sheet; got.errors = errors;
  fs.writeFileSync(`${folder}/${name}.json`, JSON.stringify(got));
  console.log(name, got.error || '', got.seconds, 's, to its end:', got.ended, 'waits', got.waits.length, 'ended', got.ended_waits, errors.length ? errors : '');
  await browser.close(); fs.rmSync(profile, { recursive: true, force: true });
}
