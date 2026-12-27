// Runs the page as if the display refreshed at another rate: requestAnimationFrame and the
// timeline's time are replaced by a clock of that rate. Reads the ?profile line at the title.
// node rates.mjs 120 144 ...   ("timer" runs the real page with ?timer instead)
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const sleep = ms => new Promise(r => setTimeout(r, ms));
for (const arg of process.argv.slice(2)) {
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 760 } });
  page.on('pageerror', e => console.log('pageerror', e.message));
  if (arg !== 'timer') await page.addInitScript(hz => {
    const period = 1000 / hz, channel = new MessageChannel();
    let queue = [], next = performance.now() + period, at = 0;
    Object.defineProperty(document, 'timeline', { get: () => ({ currentTime: at }) });
    window.requestAnimationFrame = f => { queue.push(f); return queue.length; };
    channel.port1.onmessage = () => {
      const now = performance.now();
      if (now >= next) {
        at = next; next += period;
        if (now - next > 200) next = now + period;
        const run = queue; queue = [];
        for (const f of run) f(at);
      }
      channel.port2.postMessage(0);
    };
    channel.port2.postMessage(0);
  }, Number(arg));
  await page.goto('http://127.0.0.1:8613/index.html?direct&profile' + (arg === 'timer' ? '&timer' : ''));
  await sleep(52000);
  for (let i = 0; i < 3; i++) {
    await sleep(2500);
    const out = await page.evaluate(() => [document.getElementById('fps').textContent, document.getElementById('profile').textContent]);
    console.log(`[${arg}] ${out[0]} | ${out[1].replace(/^.*readbacks [\d.]+ \| /, '').replace(/ \| audio.*/, '')}`);
  }
  await browser.close();
}
