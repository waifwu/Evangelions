// From the start page through the opening movie into the game:
//   node opening.mjs <start.html address> <picture folder>
// For each way out of the movie: time to the game's first picture and to its menu, how smoothly the movie ran until then,
// and whether the game stood still behind it.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
const [, , address, pictures] = process.argv;
const helpers = fileURLToPath(new URL('helpers.js', import.meta.url));
const name = address.match(/:(\d+)/)[1];
for (const way of ['skip after 6 s', 'skip at once', 'to its end', 'back and again']) {
  const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-opening-');
  const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
    args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
  const page = browser.pages()[0];
  page.on('pageerror', e => console.log('pageerror', e.message));
  page.on('console', m => { if (/error|abort|fail/i.test(m.text())) console.log('console', m.text().slice(0, 200)); });
  await page.addInitScript({ path: helpers });
  await page.addInitScript(() => {
    if (top !== window) return;
    window.gaps = []; let last = 0;
    requestAnimationFrame(function tick(t) { if (last && t - last > 25 && window.playing) gaps.push(Math.round(t - last)); last = t; requestAnimationFrame(tick); });
  });
  await page.goto(address);
  await page.waitForTimeout(600);
  await page.keyboard.press('Enter'); // the first screen
  await page.waitForFunction(() => titleScreen.scene === 'menu');
  await page.waitForTimeout(300);
  await page.keyboard.press('Enter'); // Start Game
  await page.waitForFunction(() => document.getElementById('movie').currentTime > 0.05, null, { timeout: 15000 });
  await page.evaluate(() => { window.playing = true; });
  const wait = way === 'skip at once' ? 100 : 6000;
  await page.waitForTimeout(wait);
  const behind = await page.evaluate(() => {
    const frame = document.getElementById('game'), I = frame?.contentWindow.gameControls?.inspect, q = document.getElementById('movie').getVideoPlaybackQuality();
    return { frame: !!frame, seen: frame ? getComputedStyle(frame).visibility : '', focus: document.activeElement?.id, dropped: q.droppedVideoFrames, of: q.totalVideoFrames, gaps, screen: frame ? String(frame.contentWindow.T?.screen()?.id) : '' };
  });
  if (way === 'skip after 6 s') await page.screenshot({ path: `${pictures}/opening_${name}_movie.png` });
  if (way === 'back and again') {
    await page.keyboard.press('Enter');
    await page.waitForTimeout(2500);
    await page.goBack();
    await page.waitForFunction(() => titleScreen.scene === 'menu' && !document.getElementById('game'), null, { timeout: 8000 });
    await page.waitForTimeout(500);
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => document.getElementById('movie').currentTime > 0.05 && !document.getElementById('movie').paused, null, { timeout: 15000 });
    await page.waitForTimeout(4000);
  }
  // Watches the picture from inside the frame as soon as there is one.
  const seen = page.evaluate(() => new Promise(done => {
    const pen = Object.assign(document.createElement('canvas'), { width: 16, height: 9 }).getContext('2d', { willReadFrequently: true });
    const movie = document.getElementById('movie');
    let from = 0;
    (function look() {
      if (!from && document.getElementById('cinema').hidden) from = performance.now();
      const canvas = document.getElementById('game')?.contentDocument?.getElementById('canvas');
      if (from && canvas?.width) {
        pen.drawImage(canvas, 0, 0, 16, 9);
        if (pen.getImageData(0, 0, 16, 9).data.some((v, i) => i % 4 < 3 && v > 40)) return done([from, performance.now()]);
      }
      if (from && performance.now() - from > 15000) return done([from, 0]);
      requestAnimationFrame(look);
    })();
    if (window.toEnd) movie.currentTime = movie.duration - 0.5;
  }));
  if (way === 'to its end') await page.evaluate(() => { const m = document.getElementById('movie'); m.currentTime = m.duration - 0.5; });
  else await page.keyboard.press('Enter');
  const [from, first] = await seen;
  await page.waitForTimeout(1200);
  await page.screenshot({ path: `${pictures}/opening_${name}_${way.replaceAll(' ', '_')}.png` });
  let menu = 0; // real key presses: they have to reach the game
  for (let i = 0; i < 60 && !menu; ++i) {
    await page.keyboard.press('KeyO', { delay: 40 });
    menu = await page.evaluate(() => document.getElementById('game').contentWindow.T.screen().id === 'title' ? performance.now() : 0);
    if (!menu) await page.waitForTimeout(60);
  }
  const after = await page.evaluate(() => { const w = document.getElementById('game').contentWindow; return { rate: w.Module.pspRate, fullscreen: !!document.fullscreenElement }; });
  console.log(name, way.padEnd(15), 'first picture', Math.round(first - from), 'ms, menu', menu ? Math.round(menu - from) : 'never', JSON.stringify(behind), JSON.stringify(after));
  await browser.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
