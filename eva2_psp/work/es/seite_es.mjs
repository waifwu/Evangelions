// node seite_es.mjs <address> [es|en|ja]: the web page on a wide window and on a phone at once: title, menu, dialogs, every lesson and topic of the guide;
// tells what runs out of its box, which marks of keys stay unreplaced, and which pages it saw; half a minute, ends itself
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const S = new URL('./shots/', import.meta.url).pathname.replace(/%20/g, ' '), lang = process.argv[3] || 'es';
setTimeout(() => { console.log('time is up'); process.exit(1); }, 70000).unref();
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
const over = () => [...document.querySelectorAll('dialog[open] *, main *, #menu *')].filter(e => e.offsetWidth && e.children.length === 0 || e.matches?.('button,li,h1,h2,h3,p,figure,td,th'))
  .filter(e => e.offsetWidth && (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline' && e.clientWidth && !e.closest('svg') && !e.matches('.sr,input') || e.getBoundingClientRect().right > innerWidth + 1))
  .map(e => (e.id || e.className || e.tagName) + ': ' + e.textContent.trim().replace(/\s+/g, ' ').slice(0, 60));
await Promise.all([['s', 1000, 640, false], ['h', 390, 780, true]].map(async ([name, width, height, touch]) => {
  const page = await (await b.newContext({ viewport: { width, height }, hasTouch: touch, isMobile: touch })).newPage(), say = (...a) => console.log(name, ...a);
  page.on('pageerror', e => say('pageerror', e.message));
  const shot = n => page.screenshot({ path: S + lang + '_' + name + '_' + n + '.png' });
  await page.goto(process.argv[2] + '?language=' + lang); await page.waitForTimeout(1000); await shot('0');
  await page.keyboard.press('Enter'); await page.waitForTimeout(700); await shot('1'); say('menu', await page.evaluate(over));
  for (const id of ['controls', 'downloads', 'games']) {
    await page.evaluate(id => document.getElementById(id + '-open').click(), id); await page.waitForTimeout(400); await shot(id); say(id, await page.evaluate(over));
    await page.evaluate(() => document.querySelector('dialog[open]')?.close()); await page.waitForTimeout(100);
  }
  await page.evaluate(() => document.getElementById('guide-open').click()); await page.waitForTimeout(900);
  for (const mode of ['walkthrough', 'reference']) {
    await page.evaluate(m => document.getElementById(m).click(), mode); await page.waitForTimeout(200);
    if (mode === 'reference') await page.evaluate(() => document.querySelector('#topics button').click());
    const seen = [];
    for (let i = 0; i < 80; ++i) {
      const r = await page.evaluate(() => ({ t: document.getElementById('topic-title').textContent, c: document.getElementById('count').textContent, x: document.getElementById('copy').textContent, end: document.getElementById('next').disabled }));
      const o = await page.evaluate(over); if (o.length) say(mode, r.c, r.t, o);
      if (/\[[A-Z]\w*\]|undefined|\{\d\}/.test(r.x)) say('mark left', r.t, r.x.match(/.{20}(\[[A-Z]\w*\]|undefined|\{\d\})/)?.[0]);
      if (mode === 'walkthrough' ? i % 5 === 1 : i % 6 === 0) { await page.waitForTimeout(120); await shot(mode[0] + i); }
      if (seen.includes(r.c) || r.end) break; seen.push(r.c); await page.evaluate(() => document.getElementById('next').click()); await page.waitForTimeout(25);
    }
    say(mode, seen.length + 1, 'pages');
  }
}));
await b.close(); process.exit(0);
