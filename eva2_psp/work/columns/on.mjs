// Steps in the browser of stay.mjs: [PORT=n] node on.mjs js:<expression> tap:<key> wait:<ms> shot:<name>
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
const S = new URL('.', import.meta.url).pathname.replace(/%20/g, ' ');
fs.mkdirSync(S + 'shots', { recursive: true });
const b = await chromium.connectOverCDP('http://127.0.0.1:' + (process.env.PORT || 9377)), page = b.contexts()[0].pages().find(p => p.url().includes('index.html'));
for (const step of process.argv.slice(2)) {
  const k = step.indexOf(':'), what = step.slice(0, k), arg = step.slice(k + 1);
  if (what === 'shot') for (let i = 0; i < 6; ++i) { // now and then a headless picture is black
    const png = await page.screenshot({ path: S + 'shots/' + arg + '.png' });
    if (png.length > 60000) break;
    await new Promise(r => setTimeout(r, 120));
  }
  else if (what === 'wait') await new Promise(r => setTimeout(r, +arg));
  else if (what === 'js') console.log(JSON.stringify(await page.evaluate(arg)));
  else if (what === 'tap') await page.evaluate(c => T.tap(c), arg);
}
process.exit(0);
