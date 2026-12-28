// The download window of the title page in Spanish: node laden.mjs
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const S = new URL('./shots/', import.meta.url).pathname.replace(/%20/g, ' ');
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
setTimeout(() => { console.log('time is up'); process.exit(1); }, 40000).unref();
for (const [name, w, h] of [['breit', 1200, 700], ['schmal', 390, 780]]) {
  const page = await b.newPage({ viewport: { width: w, height: h } });
  page.on('pageerror', e => console.log('pageerror', e.message));
  await page.goto('http://127.0.0.1:8623/index.html?language=es'); await page.waitForTimeout(1200); await page.keyboard.press('Enter'); await page.waitForTimeout(1200);
  console.log(name, await page.evaluate(() => { const e = [...document.querySelectorAll('button,a')].find(e => /Descarga la app/.test(e.textContent)); if (!e) return 'no button'; e.click(); return e.textContent.trim(); }));
  await page.waitForTimeout(1000); await page.screenshot({ path: S + 'laden_' + name + '.png' }); await page.close();
}
await b.close(); process.exit(0);
