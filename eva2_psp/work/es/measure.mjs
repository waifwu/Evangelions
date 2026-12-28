import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const b = await chromium.launch({ channel: 'chrome', headless: true }), p = await b.newPage({ viewport: { width: 1280, height: 760 } });
await p.goto('http://127.0.0.1:8623/index.html'); await p.waitForTimeout(1500);
console.log(JSON.stringify(await p.evaluate(() => {
  const es = ['Iniciar juego', 'Cómo jugar', 'Controles', 'Descargas', 'Otros juegos'];
  return [...document.querySelectorAll('text[data-ja]')].map((el, i) => {
    const own = +el.getAttribute('textLength'), box = el.closest('svg').getAttribute('viewBox'), size = el.getAttribute('font-size');
    el.removeAttribute('textLength'); const natural = el.getComputedTextLength(); const word = el.textContent; el.textContent = es[i]; const n = el.getComputedTextLength();
    return [word, box, size, own, +natural.toFixed(1), es[i], +(n * own / natural).toFixed(1)];
  });
})));
await b.close();
