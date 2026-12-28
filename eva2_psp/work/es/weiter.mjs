// answers "Start again" and waits for the title of the game that starts anew
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const b = await chromium.connectOverCDP('http://127.0.0.1:' + process.argv[2]), page = b.contexts()[0].pages().find(p => p.url().includes('index.html'));
await page.evaluate(() => [...document.querySelectorAll('button')].find(e => e.offsetWidth && /Start again/.test(e.textContent)).click());
await page.waitForTimeout(9000); await page.keyboard.press('KeyO'); await page.waitForTimeout(2500);
console.log(page.url(), await page.evaluate(() => [gameWords.language, document.documentElement.lang, JSON.stringify(gameControls.inspect.attach() && gameControls.inspect.screen().id)].join(' ')));
await page.screenshot({ path: new URL('./shots/x_en_lang4.png', import.meta.url).pathname.replace(/%20/g, ' ') }); process.exit(0);
