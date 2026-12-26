// Runs steps in the Chrome of stay.mjs: node on.mjs <debugging port> <step> ...
// Steps: shot:<file.png>  press:<key>  down:<key>  up:<key>  wait:<ms>  at (where the player is)  js:<expression>
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
const [, , port, ...steps] = process.argv;
const browser = await chromium.connectOverCDP(`http://127.0.0.1:${port}`);
const page = browser.contexts()[0].pages().find(p => p.url().includes('index.html'));
for (const step of steps) {
  const [what, ...rest] = step.split(':'), arg = rest.join(':');
  if (what === 'shot') await page.screenshot({ path: arg });
  else if (what === 'press') await page.keyboard.press(arg, { delay: 60 });
  else if (what === 'down') await page.keyboard.down(arg);
  else if (what === 'up') await page.keyboard.up(arg);
  else if (what === 'wait') await new Promise(r => setTimeout(r, Number(arg)));
  else if (what === 'js') console.log(JSON.stringify(await page.evaluate(arg)));
  else if (what === 'at') console.log(JSON.stringify(await page.evaluate(P => {
    const base = Module._pspweb_ram() >>> 0, v = new DataView(HEAPU8.buffer), at = a => base + (a & 0x1ffffff);
    const me = v.getInt32(at(P + 0x3be400), true), p = P + 0x352850 + me * 0x1a50;
    return [v.getInt32(at(P + 0x2f9dfc), true), v.getInt32(at(P + 0x2f78e0), true), me, v.getFloat32(at(p + 0x1a20), true), v.getFloat32(at(p + 0x1a24), true), v.getFloat32(at(p + 0x1a28), true)];
  }, 0x08804000)));
}
process.exit(0);
