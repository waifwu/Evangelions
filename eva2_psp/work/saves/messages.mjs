// The messages the game leaves to the PSP, in the running game: without a save, and with a damaged one, it asks whether
// to stop loading. The page shows the question and the game gets the answer, by mouse, keys and gamepad; the list of
// saves is answered by the same buttons of a gamepad as the game. Three quarters of a minute, with the game served at
// 127.0.0.1:8613 (scripts/serve.sh): node messages.mjs [folder for pictures]
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';

const SITE = 'http://127.0.0.1:8613/', pictures = process.argv[2];
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
const limit = setTimeout(() => { console.log('FAIL took too long'); process.exitCode = 1; browser.close(); }, 180000);
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let shown = 0;
page.on('console', m => { if (/^\[(utility|savedata)\]|^saves:/.test(m.text())) { console.log('     ' + m.text()); if (/^\[utility\]/.test(m.text())) shown++; } });
page.on('pageerror', e => { console.log('FAIL ' + e.message); process.exitCode = 1; });
await page.addInitScript(() => {
  // One gamepad with nothing pressed, and what the test presses on it
  const pad = window.pad = { axes: [0, 0, 0, 0], buttons: Array.from({ length: 16 }, () => ({ pressed: false })) };
  navigator.getGamepads = () => [pad, null, null, null];
  window.T = {
    sleep: ms => new Promise(r => setTimeout(r, ms)),
    async until(f, ms = 8000) { for (const end = performance.now() + ms; performance.now() < end; await T.sleep(30)) { const r = f(); if (r) return r; } return null; },
    async press(button, ms = 90) { pad.buttons[button].pressed = true; await T.sleep(ms); pad.buttons[button].pressed = false; await T.sleep(ms); },
    screen() { const I = window.gameControls?.inspect; return I?.attach() && I.screen() || {}; },
    // What stands in the middle: the message, the list of saves or nothing
    front() {
      if (document.getElementById('notice').open) return ['message', document.getElementById('notice-text').textContent,
        [...document.querySelectorAll('#notice-buttons button')].map(b => (b.classList.contains('sel') ? '*' : '') + b.textContent).join(' ')];
      return document.getElementById('saves').open ? ['saves', document.getElementById('saves-title').textContent] : [];
    }
  };
});
const front = () => page.evaluate(() => T.front());
const wait = async (kind, what) => {
  const ok = await page.evaluate(kind => T.until(() => T.front()[0] === kind && T.front()), kind || undefined);
  assert(ok, `never: ${what}, but ${JSON.stringify(await front())}`);
  await sleep(100); // sooner than any player: the page's first look at the gamepad only finds out what is held already
  return ok;
};
const test = async (name, body) => { await body(); console.log('ok   ' + name); };
const picture = name => pictures && page.screenshot({ path: `${pictures}/message_${name}.png` });
const title = async () => assert(await page.evaluate(() => T.until(() => T.screen().id === 'title')), 'back at the title');
const CROSS = 0, CIRCLE = 1, DOWN = 13, LEFT = 14, RIGHT = 15;
const pad = (button, ms) => page.evaluate(([button, ms]) => T.press(button, ms), [button, ms]);

try {
  await page.goto(SITE + 'index.html?direct&timer&fps=60');
  assert(await page.evaluate(async () => {
    // Select opens the title's menu and does nothing in it. Circle would choose there if it comes too late.
    for (let i = 0; i < 120 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.press(8); await T.sleep(250); }
    return T.screen().id === 'title';
  }), 'the title');
  const openLoad = async () => {
    await sleep(500);
    for (let i = 0; i < 10 && await page.evaluate(() => T.screen().cursor) !== 1; ++i) { await pad(DOWN); await sleep(120); }
    assert.equal(await page.evaluate(() => T.screen().cursor), 1);
    await pad(CIRCLE);
  };
  const QUESTION = 'Loading from the Memory Stick™ is not\nfinished.\n\nStop loading and continue the game?';
  await openLoad();
  await test('without a save the page says so, and then the game asks', async () => {
    assert.deepEqual(await wait('message', 'the message'), ['message', 'There is no saved data.', '*OK']);
    await picture('nothing');
    await pad(CROSS);
    await page.evaluate(() => T.until(() => T.front()[2] !== '*OK'));
    assert.deepEqual(await wait('message', 'the question'), ['message', QUESTION, 'Yes *No']);
    await pad(LEFT);
    await pad(CIRCLE);
    await title();
  });
  // Saves the size of the game's own with nothing right in them
  await page.evaluate(() => {
    for (const n of [0, 1]) {
      const slot = '/game/ms0/PSP/SAVEDATA/ULJS00061_USR000' + n;
      FS.mkdirTree(slot);
      FS.writeFile(slot + '/SECURE.BIN', new Uint8Array(0x82de0));
    }
  });
  await openLoad();
  await wait('saves', 'the list of saves');
  await picture('list');
  await test('cross leaves the list, as in the game', async () => {
    await pad(CROSS);
    await wait('', 'the list is gone');
    await title();
    assert.equal(shown, 1); // leaving is no failure, so the game says nothing
  });
  await openLoad();
  await wait('saves', 'the list of saves');
  await test('circle chooses, and a damaged save makes the game ask, with No chosen first', async () => {
    await pad(CIRCLE);
    assert.deepEqual(await wait('message', 'the question'), ['message', QUESTION, 'Yes *No']);
    await sleep(400); // the button is let go and nothing answers for the player
    assert.deepEqual(await front(), ['message', QUESTION, 'Yes *No']);
    await picture('question');
  });
  await test('No brings the list back', async () => {
    await pad(CIRCLE);
    await wait('saves', 'the list after No');
    assert.equal(shown, 2);
  });
  await test('back does too', async () => {
    await page.click('#saves-ok');
    await wait('message', 'the question');
    await page.keyboard.press('Escape');
    await wait('saves', 'the list after back');
  });
  await test('a button that is held when the question comes does not answer it', async () => {
    await page.evaluate(() => { pad.buttons[1].pressed = true; });
    await wait('message', 'the question');
    await sleep(700);
    assert.equal((await front())[0], 'message');
    await page.evaluate(() => { pad.buttons[1].pressed = false; });
    await sleep(100);
  });
  await test('the arrow keys, Tab, the stick and the D-pad move between Yes and No', async () => {
    const now = async want => { await sleep(80); assert.equal((await front())[2], want); };
    await page.keyboard.press('ArrowLeft'); await now('*Yes No');
    await page.keyboard.press('ArrowLeft'); await now('Yes *No');
    await page.keyboard.press('Shift+Tab'); await now('*Yes No');
    await pad(RIGHT); await now('Yes *No');
    await page.evaluate(async () => { pad.axes[0] = -1; await T.sleep(400); pad.axes[0] = 0; }); await now('*Yes No');
    await picture('yes');
  });
  await test('Yes stops loading', async () => {
    await page.keyboard.press('Enter');
    await wait('', 'the question is gone');
    await title();
    await sleep(500);
    assert.deepEqual(await front(), []);
  });
  await openLoad();
  await wait('saves', 'the list of saves');
  await test('a message without a question has one button (the game says so after the PSP was asleep)', async () => {
    // The game's parameters of the load are on its stack. Result 2 is what the PSP gives after its sleep.
    const at = await page.evaluate(() => {
      const base = Module._pspweb_ram(), ram = new Uint32Array(HEAPU8.buffer, base, 0x2000000 / 4);
      for (let i = 0; i < ram.length - 0x180; ++i)
        if (ram[i] === 0x600 && ram[i + 12] === 4 && ram[i + 15] === 0x534a4c55) return i * 4; // size, mode, "ULJS"
    });
    assert(at, 'the parameters');
    await page.evaluate(at => {
      const choice = Module._pspweb_save_choice;
      Module._pspweb_save_choice = index => {
        choice(index);
        new Uint32Array(HEAPU8.buffer, Module._pspweb_ram() + at, 8)[7] = 2;
        Module._pspweb_save_choice = choice;
      };
    }, at);
    await page.click('#saves-ok');
    assert.deepEqual(await wait('message', 'the message'), ['message', 'Load complete.', '*OK']);
    await picture('ok');
    await pad(CIRCLE);
    await page.evaluate(() => T.until(() => T.front()[1] !== 'Load complete.'));
    assert.deepEqual(await wait('message', 'the question'), ['message', QUESTION, 'Yes *No']); // the save is still a damaged one
    await page.click('#notice-buttons button:first-child');
    await title();
  });
} catch (e) {
  console.log('FAIL ' + e.message);
  process.exitCode = 1;
  if (pictures) await page.screenshot({ path: `${pictures}/message_fail.png` }).catch(() => {});
}
clearTimeout(limit);
await browser.close();
