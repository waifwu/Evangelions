// With the temporary pairing probe built into ge.cpp: prints its lines at the title, in the
// scenario list, and in Shinji's room standing, walking and with the camera turned.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const sleep = ms => new Promise(r => setTimeout(r, ms));
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
const page = await browser.newPage({ viewport: { width: 1280, height: 760 } });
let label = 'boot', last = '';
page.on('console', m => { const t = m.text(); if (t.startsWith('[probe]')) last = t; });
const say = async (name, ms) => { label = name; last = ''; await sleep(ms); console.log(`== ${name}\n${last.replace(/ \| /g, '\n   ')}`); };
await page.goto('http://127.0.0.1:8613/index.html?direct');
await sleep(48000);
await say('title', 4000);
await page.mouse.click(640, 380);
for (let i = 0; i < 3; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await say('scenario list', 3000);
await page.keyboard.press('ArrowDown'); await sleep(600);
await page.keyboard.press('Enter'); await sleep(2500);
for (let i = 0; i < 14; i++) { await page.keyboard.press('Enter'); await sleep(2500); }
await sleep(3000);
await say('room, menu open', 3000);
await page.keyboard.press('Enter'); await sleep(6000);
await say('room, standing', 3000);
await page.keyboard.down('KeyA'); await say('room, walking left', 2500); await page.keyboard.up('KeyA');
await page.keyboard.down('KeyD'); await say('room, walking right', 2500); await page.keyboard.up('KeyD');
await page.keyboard.down('KeyQ'); await say('room, L held (camera)', 2500); await page.keyboard.up('KeyQ');
await page.keyboard.down('KeyE'); await say('room, R held (camera)', 2500); await page.keyboard.up('KeyE');
await page.screenshot({ path: new URL('.', import.meta.url).pathname + 'probe_room.png' });
await browser.close();
