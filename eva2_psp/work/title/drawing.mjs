// Counts how often the title screen draws a second: shown, behind a panel, with its background stopped, while the game
// covers it, and back from the game, with a window that changed its size meanwhile. Also looks for the ring of a press.
// Half a minute, with the game served at 127.0.0.1:8613 (scripts/serve.sh): node drawing.mjs
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';

const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const sleep = ms => new Promise(r => setTimeout(r, ms));
await page.addInitScript(() => {
  if (top !== window) return; // the game in its frame has pictures of its own
  window.draws = 0;
  const draw = WebGLRenderingContext.prototype.drawArrays;
  WebGLRenderingContext.prototype.drawArrays = function () { draws++; return draw.apply(this, arguments); };
});
page.on('pageerror', e => { console.log('FAIL', e.message); process.exitCode = 1; });
const measure = async (what, want) => {
  await sleep(600);
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('Performance.enable');
  const read = async () => [await page.evaluate(() => [draws, performance.now()]), (await cdp.send('Performance.getMetrics')).metrics.find(m => m.name === 'TaskDuration').value];
  const [[a, s], c] = await read();
  await sleep(2000);
  const [[b, t], d] = await read();
  const rate = (b - a) / 3 / (t - s) * 1000, ok = want ? rate > 50 && rate < 70 : rate < 1; // three draws make one picture
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}: ${rate.toFixed(1)} pictures a second, the page's thread busy ${((d - c) / (t - s) * 1e5).toFixed(1)}%`);
  if (!ok) process.exitCode = 1;
  await cdp.detach();
};
// The most of the ring's sheet that is painted at any time after a press.
const ring = async what => {
  const seen = await page.evaluate(async () => {
    const sheet = document.getElementById('ring'), pen = sheet.getContext('2d');
    let most = 0;
    document.getElementById('controls-open').click();
    for (let i = 0; i < 25; i++) {
      await new Promise(requestAnimationFrame);
      const data = pen.getImageData(0, 0, sheet.width, sheet.height).data;
      let n = 0;
      for (let k = 3; k < data.length; k += 64) if (data[k]) n++;
      most = Math.max(most, n);
    }
    return most;
  });
  console.log(`${seen ? 'ok  ' : 'FAIL'} ${what}: a press makes a ring (${seen} points)`);
  if (!seen) process.exitCode = 1;
  await page.waitForSelector('#controls[open]');
};
await page.goto('http://127.0.0.1:8613/start.html?timer&fps=60');
await sleep(1500);
await measure('title', true);
for (const width of [1200, 1240, 1280]) {
  await page.setViewportSize({ width, height: 800 });
  await sleep(100);
}
await measure('title, after three changes of the window', true);
await page.keyboard.press('Enter');
await sleep(2000);
await measure('menu', true);
await ring('menu');
await sleep(1500); // the ring has left the window
await measure('behind a panel', false);
await page.keyboard.press('Escape');
await measure('panel closed', true);
await page.click('#motion');
await measure('background stopped', false);
await page.click('#motion');
await measure('background moves again', true);
await page.click('#play');
await page.waitForSelector('#skip:visible');
await sleep(500);
await page.keyboard.press('Escape');
await page.waitForSelector('#game');
const game = await (await page.$('#game')).contentFrame();
await game.waitForFunction(() => window.gameControls?.inspect.attach() && gameControls.inspect.screen()?.id, null, { timeout: 40000, polling: 200 });
await measure('the game covers it', false);
await page.setViewportSize({ width: 1100, height: 760 });
await measure('window changed under the game', false);
await page.evaluate(() => history.back());
await page.waitForSelector('#gate:visible');
await measure('back from the game', true);
await ring('back from the game');
await browser.close();
