// The page's own storage of saves (psp-web-recomp/profile/web/shell.html), in headless Chrome with a profile of its own:
// saves of the old way of storing them are read, two tabs keep and see each other's saves, and storage that fails, is
// full or is cleared takes nothing with it and says so. The game itself is loaded here and not started: closing.mjs has what needs it.
// node storage.mjs, with the game served at 127.0.0.1:8613 (scripts/serve.sh)
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';

const SITE = 'http://127.0.0.1:8613/', ROOT = '/game/ms0/PSP/SAVEDATA/', GAME = 'ULJS00061';
const profile = fs.mkdtempSync(os.tmpdir() + '/eva2-saves-');
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true });
await browser.addInitScript(() => {
  let module;
  Object.defineProperty(window, 'Module', { get: () => module, set: m => {
    module = m;
    m.noInitialRun = true;
    m.onRuntimeInitialized = () => { window.loaded = true; };
  } });
  // What the tests do to a page: a save has the files and sizes of the game's own.
  const root = '/game/ms0/PSP/SAVEDATA/', files = { 'SECURE.BIN': 536032, 'PARAM.SFO': 4912, 'ICON0.PNG': 20000 };
  window.save = (slot, sign) => {
    FS.mkdirTree(root + slot);
    for (const name in files) FS.writeFile(root + slot + '/' + name, new Uint8Array(files[name]).fill(sign.charCodeAt(0)));
    Module.pspSavesChanged();
  };
  window.erase = slot => {
    for (const name of FS.readdir(root + slot)) if (name[0] !== '.') FS.unlink(root + slot + '/' + name);
    FS.rmdir(root + slot);
    Module.pspSavesChanged();
  };
  window.local = () => {
    const out = {};
    for (const slot of FS.readdir(root)) if (slot[0] !== '.') out[slot] = FS.readdir(root + slot).filter(n => n[0] !== '.').sort()
      .map(n => String.fromCharCode(FS.readFile(root + slot + '/' + n)[0])).join('');
    return out;
  };
});
const warnings = [];
const open = async (before, site = SITE) => {
  const page = await browser.newPage();
  page.on('console', m => { if (/^saves:/.test(m.text())) warnings.push(m.text()); });
  page.on('pageerror', e => warnings.push(e.message));
  if (before) await page.addInitScript(before);
  await page.goto(site + 'index.html?direct');
  await page.waitForFunction(() => window.loaded, null, { timeout: 30000 });
  return page;
};
// The storage itself, read by a page of the site without the game: slot -> first letters of its files.
const plain = await browser.newPage();
await plain.goto(SITE + 'look.css');
const stored = (page = plain) => page.evaluate(root => new Promise((resolve, reject) => {
  const request = indexedDB.open(root.slice(0, -1));
  request.onerror = () => reject(request.error);
  request.onsuccess = () => {
    const out = {}, db = request.result;
    db.transaction('FILE_DATA').objectStore('FILE_DATA').openCursor().onsuccess = e => {
      const c = e.target.result;
      if (!c) { db.close(); resolve(out); return; }
      const [slot, file] = c.key.slice(root.length).split('/');
      out[slot] ??= '';
      if (file) out[slot] += String.fromCharCode(c.value.contents[0]);
      c.continue();
    };
  };
}), ROOT);
const same = async (want, ...pages) => {
  let last;
  for (let n = 0; n < 40; ++n) {
    last = [await stored(), ...await Promise.all(pages.map(p => p.evaluate(() => local())))];
    try { last.forEach(l => assert.deepEqual(l, want)); return; } catch (e) { await new Promise(r => setTimeout(r, 50)); }
  }
  last.forEach(l => assert.deepEqual(l, want));
};
const test = async (name, body) => { await body(); console.log('ok   ' + name); };

try {
  await test('saves that the old way (IDBFS) stored are read', async () => {
    await plain.evaluate(root => new Promise(resolve => {
      const request = indexedDB.open(root.slice(0, -1), 21);
      request.onupgradeneeded = () => request.result.createObjectStore('FILE_DATA').createIndex('timestamp', 'timestamp', { unique: false });
      request.onsuccess = () => {
        const work = request.result.transaction('FILE_DATA', 'readwrite'), store = work.objectStore('FILE_DATA'), t = new Date(2026, 11, 20);
        store.put({ timestamp: t, mode: 0o40777 }, root + 'ULJS00061OLD');
        for (const n of ['ICON0.PNG', 'PARAM.SFO', 'SECURE.BIN']) store.put({ timestamp: t, mode: 0o100666, contents: new Uint8Array(9).fill(111) }, root + 'ULJS00061OLD/' + n);
        work.oncomplete = () => { request.result.close(); resolve(); };
      };
    }), ROOT);
    const page = await open();
    await same({ [GAME + 'OLD']: 'ooo' }, page);
    await page.close();
  });

  const a = await open(), b = await open();
  await test('a save in one tab stays when the other saves', async () => {
    await a.evaluate(() => save('ULJS00061DATA01', 'a'));
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA01']: 'aaa' }, a, b);
    await b.evaluate(() => save('ULJS00061DATA02', 'b'));
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA01']: 'aaa', [GAME + 'DATA02']: 'bbb' }, a, b);
  });
  await test('an older save in one tab does not replace a newer one of the other', async () => {
    await a.evaluate(() => save('ULJS00061DATA02', 'c'));
    await b.evaluate(() => save('ULJS00061DATA03', 'd')); // b may not have read c yet
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA01']: 'aaa', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'ddd' }, a, b);
  });
  await test('a save deleted in one tab is gone in both, and does not come back', async () => {
    await a.evaluate(() => erase('ULJS00061DATA01'));
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'ddd' }, a, b);
    await b.evaluate(() => save('ULJS00061DATA03', 'e'));
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'eee' }, a, b);
  });
  await test('two tabs that save the same place at almost the same time end up with the same save', async () => {
    for (let n = 0; n < 12; ++n) {
      // A few milliseconds apart: the second begins before the first is stored. (Files changed in the same millisecond look the same.)
      const at = Date.now() + 100, later = [0, 0].fill(3 + n, n % 2, n % 2 + 1);
      await Promise.all([[a, 'A'], [b, 'B']].map(([page, sign], k) => page.evaluate(([sign, at]) => {
        while (Date.now() < at);
        save('ULJS00061DATA04', sign);
      }, [sign, at + later[k]])));
      let all;
      for (let k = 0; k < 40; ++k) {
        all = [await stored(), await a.evaluate(() => local()), await b.evaluate(() => local())].map(l => l[GAME + 'DATA04']);
        if (new Set(all).size === 1) break;
        await new Promise(r => setTimeout(r, 50));
      }
      assert.equal(new Set(all).size, 1, String(all));
      assert.match(all[0], /^(AAA|BBB)$/);
    }
  });
  await test('one tab deletes a place while the other saves to it: it is whole or gone', async () => {
    for (let n = 0; n < 8; ++n) {
      await a.evaluate(() => save('ULJS00061DATA04', 'x'));
      await new Promise(r => setTimeout(r, 200));
      const at = Date.now() + 100;
      await Promise.all([a.evaluate(at => { while (Date.now() < at); erase('ULJS00061DATA04'); }, at + n % 4 * 4),
        b.evaluate(at => { while (Date.now() < at); save('ULJS00061DATA04', 'y'); }, at + 6)]);
      await new Promise(r => setTimeout(r, 300));
      const all = [await stored(), await a.evaluate(() => local()), await b.evaluate(() => local())].map(l => l[GAME + 'DATA04']);
      assert.equal(new Set(all).size, 1, String(all));
      assert.ok(all[0] === undefined || all[0] === 'yyy', String(all));
    }
    await a.evaluate(() => { try { erase('ULJS00061DATA04'); } catch (e) {} });
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'eee' }, a, b);
  });
  await test('the save list asks before writing over what another tab just saved', async () => {
    await b.evaluate(() => Module.pspSaveDialog({ mode: 'save', focus: 0, root: '/game/ms0/PSP/SAVEDATA', game: 'ULJS00061',
      slots: ['DATA07', 'DATA08'].map(name => ({ name, exists: false, title: '', subtitle: '', detail: '', time: 0 })) }));
    assert.equal(await b.locator('#saves li b').first().textContent(), 'New save');
    await a.evaluate(() => save('ULJS00061DATA07', 'f'));
    await b.waitForFunction(() => document.querySelector('#saves li b').textContent !== 'New save', null, { timeout: 3000 });
    await b.evaluate(() => document.getElementById('saves-ok').click());
    assert.match(await b.locator('#saves').innerText(), /Overwrite this save\?/i);
    await b.evaluate(() => { document.getElementById('saves-cancel').click(); });
    await a.evaluate(() => erase('ULJS00061DATA07'));
  });
  await test('the browser asks before it closes the page while a save is stored, and not after it or after importing nothing', async () => {
    const asks = () => !dispatchEvent(new Event('beforeunload', { cancelable: true }));
    await a.evaluate(() => Module.pspSavesStored); // the last test's
    assert.equal(await a.evaluate(asks), false);
    assert.equal(await a.evaluate(`save('ULJS00061DATA06', 'h'); (${asks})()`), true);
    await a.evaluate(() => Module.pspSavesStored);
    assert.equal(await a.evaluate(asks), false);
    await a.setInputFiles('#import-file', { name: 'nothing.zip', mimeType: 'application/zip', buffer: Buffer.from('PK\x05\x06'.padEnd(22, '\0'), 'latin1') });
    await a.waitForFunction(() => /No saves found/.test(document.querySelector('.note').textContent), null, { timeout: 3000, polling: 50 });
    await a.evaluate(() => Module.pspSavesStored);
    assert.equal(await a.evaluate(asks), false);
    await a.evaluate(() => erase('ULJS00061DATA06'));
  });
  await test('storage that is cleared while the game is open gets everything again with the next save', async () => {
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'eee' }, a, b);
    await b.close();
    const cdp = await browser.newCDPSession(a);
    await cdp.send('Storage.clearDataForOrigin', { origin: SITE.slice(0, -1), storageTypes: 'indexeddb' });
    await new Promise(r => setTimeout(r, 300));
    await a.evaluate(() => save('ULJS00061DATA05', 'g'));
    await same({ [GAME + 'OLD']: 'ooo', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'eee', [GAME + 'DATA05']: 'ggg' }, a);
  });
  // What the page's message says: its title, its text and its buttons, the chosen one with a star.
  const notice = page => page.evaluate(() => document.getElementById('notice').open && ['title', 'text'].map(id => document.getElementById('notice-' + id).textContent)
    .concat([...document.querySelectorAll('#notice-buttons button')].map(b => (b.classList.contains('sel') ? '*' : '') + b.textContent).join(', ')));
  const says = async (page, ...want) => {
    await page.waitForFunction(() => document.getElementById('notice').open, null, { timeout: 3000, polling: 30 });
    (await notice(page)).forEach((part, n) => assert.match(part, want[n]));
  };
  const asks = page => page.evaluate(() => !dispatchEvent(new Event('beforeunload', { cancelable: true })));
  const before = { [GAME + 'OLD']: 'ooo', [GAME + 'DATA02']: 'ccc', [GAME + 'DATA03']: 'eee', [GAME + 'DATA05']: 'ggg' };
  await a.close();
  await test('a full storage: the page says that the save is not stored, exports it, and stores it once there is room', async () => {
    assert.deepEqual(warnings, []);
    // Under another address, with a storage of its own: Chrome asks how much room there is once in half a minute at most.
    const site = 'http://localhost:8613/', cdp = await browser.newCDPSession(plain);
    const quota = size => cdp.send('Storage.overrideQuotaForOrigin', { origin: site.slice(0, -1), ...size });
    await quota({ quotaSize: 10000 });
    const a = await open(null, site), full = [/^Not stored$/, /its storage is full\.\n\nThey will be gone when you leave the game/, /^Export saves, \*Try again, Close$/];
    await a.evaluate(() => save('ULJS00061DATA09', 'q'));
    await says(a, ...full);
    if (process.argv[2]) await a.screenshot({ path: process.argv[2] + '/storage_full.png' });
    assert.deepEqual(await stored(a), {});
    assert.equal(await asks(a), true); // before the page is closed: the save is only in it
    const [file] = await Promise.all([a.waitForEvent('download'), a.click('#notice-buttons button:first-child')]);
    assert.match(fs.readFileSync(await file.path(), 'latin1'), /ULJS00061DATA09\/SECURE\.BIN/);
    assert.equal(await notice(a), false);
    assert.equal(await asks(a), true);
    await a.evaluate(() => save('ULJS00061DATA09', 'r')); // the next save says it again
    await says(a, ...full);
    assert.equal(warnings.length, 2); // one for each time it said so
    await a.keyboard.press('Enter'); // Try again
    for (let n = 0; n < 60 && warnings.length < 3; ++n) await new Promise(r => setTimeout(r, 50));
    await says(a, ...full);
    await quota({});
    await a.keyboard.press('Enter');
    await a.waitForFunction(() => document.querySelector('#bar .note').textContent === 'Saves stored', null, { timeout: 3000, polling: 30 });
    assert.deepEqual(await stored(a), { [GAME + 'DATA09']: 'rrr' });
    assert.equal(await notice(a), false);
    assert.equal(await asks(a), false);
    assert.equal(warnings.splice(0).length, 3);
    await a.close();
  });
  // As long as window.broken says so, the browser cannot open the storage.
  const breaking = how => `
    window.broken = ${how};
    const real = indexedDB.open.bind(indexedDB);
    IDBFactory.prototype.open = function (name, version) {
      if (!window.broken || !/SAVEDATA/.test(name)) return real(name, version);
      const request = {}; setTimeout(() => { request.error = new DOMException('Made to fail.'); request.onerror?.(); }); return request;
    };`;
  await test('storage that cannot be read at the start: the page says so, and Try again reads it', async () => {
    const page = await open(breaking(`!sessionStorage.second && (sessionStorage.second = 'yes')`));
    await says(page, /^Saves$/, /could not read your saves: Made to fail\.\n\nNothing was deleted/, /^\*Try again, Play without them$/);
    if (process.argv[2]) await page.screenshot({ path: process.argv[2] + '/storage_unread.png' });
    assert.deepEqual(await page.evaluate(() => local()), {});
    await Promise.all([page.waitForEvent('load'), page.keyboard.press('Enter')]);
    await page.waitForFunction(() => window.loaded, null, { timeout: 30000 });
    assert.equal(await notice(page), false);
    assert.deepEqual(await page.evaluate(() => local()), before);
    await page.close();
  });
  await test('playing without them: the list of saves reads again, and a new save takes no place of another', async () => {
    const page = await open(breaking('true'));
    await says(page, /^Saves$/, /Made to fail/, /Try again/);
    await page.keyboard.press('Escape');
    assert.equal(await notice(page), false);
    const list = () => page.evaluate(() => Module.pspSaveDialog({ mode: 'save', focus: 0, root: '/game/ms0/PSP/SAVEDATA', game: 'ULJS00061',
      slots: ['DATA02', 'DATA06'].map(name => ({ name, exists: false, title: '', subtitle: '', detail: '', time: 0 })) }));
    await list();
    await page.waitForFunction(() => /Could not read/.test(document.querySelector('.note').textContent), null, { timeout: 3000, polling: 30 });
    assert.equal(await notice(page), false); // said once; what was played since would be lost with a new start
    await page.keyboard.press('Escape');
    await page.evaluate(() => { window.broken = false; });
    await list();
    await page.waitForFunction(() => document.querySelector('#saves li b').textContent !== 'New save', null, { timeout: 3000, polling: 30 });
    await page.keyboard.press('Escape');
    await page.evaluate(() => save('ULJS00061DATA06', 'h'));
    await same({ ...before, [GAME + 'DATA06']: 'hhh' }, page);
    await page.close();
  });
} finally {
  await browser.close();
  fs.rmSync(profile, { recursive: true, force: true });
}
