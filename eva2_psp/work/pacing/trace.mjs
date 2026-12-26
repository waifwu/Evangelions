// What reaches the screen: connects to the Chrome of stay.mjs, holds a key (or none) and records the browser's
// own trace of its compositor for some seconds.  Writes <out>.json for trace_read.py.
// node trace.mjs <debugging port> <out> [key, walk or none] [seconds] [categories]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
const [, , port, out, key = 'none', seconds = '4'] = process.argv;
const browser = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
const page = browser.contexts()[0].pages().find(p => p.url().includes('index.html'));
const cdp = await browser.newBrowserCDPSession();
const sleep = ms => new Promise(r => setTimeout(r, ms));
const events = [];
cdp.on('Tracing.dataCollected', e => events.push(...e.value));
if (key === 'walk') { // to and fro through the apartment
  await page.evaluate(fs.readFileSync(new URL('helpers.js', import.meta.url), 'utf8'));
  await page.evaluate(() => { T.walking = true; (async () => { await T.free(); while (T.walking) for (const [x, z] of [[-0.8, -2.2], [-1.5, -2.4], [-4, -2.5], [-3.9, 1], [-6.5, 1], [-3.9, 1], [-4, -2.5], [-1.5, -2.4], [-0.8, -2.2], [-0.8, 5]]) if (T.walking) await T.goTo(x, z, 5000); })(); });
} else if (key !== 'none') { await page.keyboard.down(key); await sleep(150); }
await cdp.send('Tracing.start', { transferMode: 'ReportEvents', traceConfig: { recordMode: 'recordUntilFull',
  includedCategories: (process.argv[6] || 'viz,benchmark,graphics.pipeline,devtools.timeline').split(',') } });
await sleep(Number(seconds) * 1000);
const done = new Promise(r => cdp.once('Tracing.tracingComplete', r));
await cdp.send('Tracing.end'); await done;
if (key === 'walk') await page.evaluate(() => { T.walking = false; }); else if (key !== 'none') await page.keyboard.up(key);
fs.writeFileSync(out + '.json', JSON.stringify(events));
const names = {};
for (const e of events) names[e.cat + ' | ' + e.name] = (names[e.cat + ' | ' + e.name] || 0) + 1;
console.log(events.length, 'events');
console.log(Object.entries(names).sort((a, b) => b[1] - a[1]).slice(0, 70).map(([n, c]) => c + '  ' + n).join('\n'));
console.log(await page.evaluate(() => document.getElementById('fps').textContent + '\n' + document.getElementById('profile').textContent));
process.exit(0);
