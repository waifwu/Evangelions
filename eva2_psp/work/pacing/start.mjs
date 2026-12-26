// Times the start of the game page, several addresses in turn, each in a fresh browser and once more in the same one:
//   node start.mjs <rounds> <page address> [<page address> ...]
// Prints milliseconds from opening the page: runtime ready, title files asked for, first picture seen, title menu usable
// (it comes at a key press, so keys are pressed all the time).
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
const [, , rounds, ...addresses] = process.argv;
for (let n = 0; n < +rounds; ++n) for (const address of addresses) {
  const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-start-');
  const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 },
    args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
  const page = browser.pages()[0];
  page.on('pageerror', e => console.log('pageerror', e.message));
  await page.addInitScript({ path: fileURLToPath(new URL('helpers.js', import.meta.url)) });
  for (const visit of ['first ', 'second']) {
    await page.goto(address);
    const got = await page.evaluate(async () => {
      let ready = 0, seen = 0;
      const end = performance.now() + 15000;
      const pen = Object.assign(document.createElement('canvas'), { width: 16, height: 9 }).getContext('2d', { willReadFrequently: true });
      const look = () => {
        pen.drawImage(document.getElementById('canvas'), 0, 0, 16, 9);
        if (pen.getImageData(0, 0, 16, 9).data.some((v, i) => i % 4 < 3 && v > 40)) seen = performance.now();
        else requestAnimationFrame(look);
      };
      requestAnimationFrame(look);
      while (performance.now() < end && T.screen()?.id !== 'title') {
        if (!ready && document.body.classList.contains('started')) ready = performance.now();
        if (T.screen()?.id) await T.tap('KeyO', 20); else await T.sleep(10);
      }
      const title = performance.now(), file = performance.getEntriesByType('resource').find(r => r.name.includes('title.har'));
      return [ready, file?.startTime || 0, seen, title].map(Math.round);
    });
    console.log(address.match(/:(\d+)/)[1], visit, 'ready', got[0], ' title files', got[1], ' picture', got[2], ' menu', got[3]);
  }
  await browser.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
