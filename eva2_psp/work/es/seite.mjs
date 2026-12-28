// the page itself in Spanish: title, menu, guide; with a check for text that runs out of its box. Ends itself.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const W = new URL('./shots/', import.meta.url).pathname.replace(/%20/g, ' ');
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
const page = await b.newPage({ viewport: { width: 1280, height: 760 } }); setTimeout(() => process.exit(1), 60000).unref();
page.on('pageerror', e => console.log('pageerror', e.message));
await page.goto('http://127.0.0.1:8623/index.html?language=es'); await page.waitForTimeout(2500);
await page.screenshot({ path: W + 'p0.png' });
console.log(await page.evaluate(() => JSON.stringify({ title: document.title, lang: document.documentElement.lang, missing: [...gameWords.missing], buttons: [...document.querySelectorAll('button, a')].filter(e => e.offsetWidth).map(e => e.textContent.trim().slice(0, 40)) })));
const over = () => page.evaluate(() => [...document.querySelectorAll('body *')].filter(e => e.offsetWidth && e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX !== 'visible' && e.children.length < 3).map(e => e.id + '.' + e.className + ':' + e.textContent.trim().slice(0, 40)));
console.log('over', JSON.stringify(await over()));
let n = 1;
for (const name of process.argv.slice(2)) {
  const hit = await page.evaluate(w => { const e = [...document.querySelectorAll('button, a, [role=button], g, text')].find(e => e.textContent.trim().toLowerCase().includes(w.toLowerCase()) && e.getBoundingClientRect().width); if (!e) return null; e.dispatchEvent(new MouseEvent('click', { bubbles: true })); return e.tagName + ' ' + e.id; }, name);
  await page.waitForTimeout(1500); await page.screenshot({ path: `${W}p${n++}.png` }); console.log(name, hit, 'missing', JSON.stringify(await page.evaluate(() => [...gameWords.missing])), 'over', JSON.stringify(await over()));
}
await b.close(); process.exit(0);
