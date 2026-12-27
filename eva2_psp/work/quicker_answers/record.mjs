// Plays a route of the game and writes down every piece of the disc and every finer picture it asked for, in order.
//   node trace.mjs <address of the game page> <out.json> <story|battle|map>
// story: scenario 1's opening line by line. battle: scenario 1 hurried into its first battle.
// map: scenario 2's bedroom, the living room and out to the Tokyo-3 map.
// Works on the ordinary server (parts of files) and on the pages folder (whole small files). On the pages folder the
// address of the site itself (.../) goes the way a player goes, over the title and the opening, which is skipped after
// SKIP milliseconds. LANGUAGE=ja plays the Japanese game. The output then also has how long the game waited for every piece of the disc. BARE=1: nothing is
// fetched ahead, to compare.
import { chromium } from '/Users/h009/src/fateextra/node_modules/playwright-core/index.mjs';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
const [, , address, out, route = 'story'] = process.argv;
const profile = process.env.PROFILE || fs.mkdtempSync(os.tmpdir() + '/eva2-trace-'); // PROFILE: a folder to keep, for a second visit
const browser = await chromium.launchPersistentContext(profile, { channel: 'chrome', headless: true, viewport: { width: 1280, height: 760 }, locale: process.env.LANGUAGE || 'en',
  args: ['--autoplay-policy=no-user-gesture-required', ...(process.env.FAKE ? ['--mute-audio'] : [])] });
const page = browser.pages()[0] || await browser.newPage();
const began = Date.now(), wrong = [], reads = [], marks = [], faults = [];
const at = () => (Date.now() - began) / 1000;
page.on('request', r => reads.push([at(), decodeURIComponent(r.url().replace(new URL(address).origin, '')), r.headers().range || '', r.resourceType()]));
const xhr = [];
page.on('requestfinished', async r => { if (!r.url().includes('/hd/')) return; const s = at(), t = r.timing(); xhr.push([+s.toFixed(3), r.resourceType(), r.url().split('/').pop(), Math.round(t.startTime - began), Math.round(t.responseEnd)]); });
page.on('response', r => { if (r.status() >= 400) wrong.push(r.status() + ' ' + r.url()); });
page.on('pageerror', e => faults.push(e.message));
page.on('console', m => { if (/abort|webfs\]|could not|dispatch/i.test(m.text())) faults.push(m.text().slice(0, 200)); });
await page.exposeFunction('noteMark', what => { marks.push([at(), what]); console.log(at().toFixed(1), what); });
await page.addInitScript({ path: '/Users/h009/Desktop/Evangelion 2/eva2_psp/work/pacing/helpers.js' });
let shot = () => {};
const finish = async code => {
  const profiles = []; let ended; const waits = [], isolated = [], long = [], rates = [];
  for (const frame of page.frames()) {
    waits.push(...await frame.evaluate(() => (window.waits || []).map(([t, ...rest]) => [t, ...rest])).catch(() => []));
    rates.push(...await frame.evaluate(() => window.rates || []).catch(() => []));
    long.push(...await frame.evaluate(() => window.long || []).catch(() => []));
    profiles.push(...await frame.evaluate(() => window.profiles || []).catch(() => [])); const e = await frame.evaluate(() => window.gamePauses?.ended).catch(() => undefined); if (e !== undefined) ended = e;
    isolated.push([frame.url(), await frame.evaluate(() => crossOriginIsolated).catch(() => null)]);
  }
  await shot('end');
  for (const frame of page.frames()) { const log = await frame.evaluate(() => [window.soundLog || [], window.soundLast]).catch(() => [[]]); if (log[0].length) fs.writeFileSync(out.replace('.json', '-sound.json'), JSON.stringify(log)); }
  fs.writeFileSync(out, JSON.stringify({ profiles, ended, xhr, route, marks, reads, faults, began: began / 1000, waits, isolated, long, rates }));
  console.log(reads.length, 'requests', faults.length, 'faults', faults.slice(0, 5), 'refused', wrong.slice(0, 5), JSON.stringify(isolated));
  await browser.close().catch(() => {});
  if (!process.env.PROFILE) fs.rmSync(profile, { recursive: true, force: true });
  process.exit(code);
};
setTimeout(() => finish(1), 240000);
await page.addInitScript(bare => {
  let given;
  window.waits = [];
  Object.defineProperty(window, 'pages', { configurable: true, get: () => given, set: v => {
    const own = v.piece;
    if (own.timed) return given = v; // the game's frame goes on with the title page's, which is counted already
    given = { ...v, piece: async (name, start) => {
      const from = performance.now();
      try { return await own(name, start); } finally { waits.push([(performance.timeOrigin + from) / 1000, Math.round(performance.now() - from), name.split('USRDIR/').pop(), start / 262144]); }
    } };
    given.piece.timed = true;
  } });
  window.long = [];
  try { new PerformanceObserver(l => long.push(...l.getEntries().map(e => [(performance.timeOrigin + e.startTime) / 1000, Math.round(e.duration)]))).observe({ type: 'longtask' }); } catch {}
  if (!bare) return;
  const real = window.fetch;
  window.fetch = async (...a) => {
    const answer = await real(...a);
    if (!String(a[0]).includes('/app/list.')) return answer;
    const all = await answer.json();
    Object.assign(all, { next: {}, then: {}, start: [], sets: { first: [] } });
    return new Response(JSON.stringify(all));
  };
}, !!process.env.BARE);
// the order of deliveries and withdrawals, as the sound's processor sees it; nothing is heard
await page.route('**/index.html*', async route => {
  const answer = await route.fetch(); let html = await answer.text(); const put = (a, b) => { if (html.split(a).length !== 2) throw new Error('not once: ' + a); html = html.replace(a, () => b); };
  put('"      this.queue.push(e.data); this.frames += e.data.length / 2;"', '"      (this.log = this.log || []).push(this.calls | 0, e.data.length / 2, Math.round(this.frames), Date.now() % 1e7); this.calls = 0; this.queue.push(e.data); this.frames += e.data.length / 2;"');
  put('"    if (++this.blocks % 344 === 0)', '"    this.calls = (this.calls | 0) + 1; if (this.blocks % 344 === 343 && this.log) { this.port.postMessage({ log: this.log }); this.log = []; }","    if (++this.blocks % 344 === 0)');
  put('sound.node.port.onmessage=function(e){sound.stats=e.data}', 'sound.node.port.onmessage=function(e){if(e.data.log){(window.soundLog=window.soundLog||[]).push(...e.data.log);window.soundLast=[sound.context.baseLatency,sound.context.outputLatency,sound.stats,sound.context.state];return}sound.stats=e.data}');
  put('sound.gain.gain.value=sound.muted?0:1,sound.node.connect(', 'sound.gain.gain.value=0,sound.node.connect(');
  await route.fulfill({ response: answer, body: html });
});
if (process.env.SLOWER) { const cdp = await page.context().newCDPSession(page); await cdp.send('Emulation.setCPUThrottlingRate', { rate: +process.env.SLOWER }); }
await page.goto(address);
let game = page;
if (new URL(address).pathname === '/') {
  await page.waitForFunction(() => typeof titleScreen === 'object');
  for (let i = 0; i < 40 && await page.evaluate(() => titleScreen.scene) !== 'menu'; ++i) { await page.keyboard.press('Enter'); await page.waitForTimeout(250); }
  await page.click('#play'); marks.push([at(), 'start pressed']);
  if (process.env.SKIP !== '0') await page.waitForFunction(() => document.getElementById('loading').hidden && !movie.paused, null, { timeout: 90000 });
  marks.push([at(), 'opening plays']); console.log(at().toFixed(1), 'opening plays', await page.evaluate(() => [movie.currentSrc.slice(0, 40), movie.videoWidth, document.getElementById('loading').textContent].join(' ')));
  await page.waitForTimeout(+(process.env.SKIP ?? 3000));
  await page.click('#skip'); marks.push([at(), 'opening skipped']); console.log(at().toFixed(1), 'opening skipped');
  game = await (await page.waitForSelector('#game', { state: 'attached' })).contentFrame();
}
shot = name => page.screenshot({ path: out.replace('.json', '-' + name + '.png') });
await game.waitForFunction(() => window.T && window.gameControls);
await game.evaluate(() => { window.rates = []; setInterval(() => { const r = Module.pspRate; if (r) rates.push([Date.now() / 1000, +r.fps.toFixed(1), +r.speed.toFixed(3)]); const p = document.getElementById('profile')?.textContent; window.profiles ||= []; if (p && p !== profiles.at(-1)?.[1]) profiles.push([Date.now() / 1000, p]); window.endedNow = window.gamePauses?.ended; const told = document.querySelector('.note')?.textContent; if (told && told !== window.told) noteMark('the page says: ' + told); window.told = told; }, 1000); });
await game.evaluate(async ([route, seconds]) => {
  for (let i = 0; i < 600 && T.screen().id !== 'title'; ++i) { if (T.screen().id) await T.tap('KeyO', 40); await T.sleep(50); }
  await noteMark('title'); await T.sleep(1500);
  await T.choose(0);
  await T.until(() => T.screen().id === 'scenarios', 20000); await noteMark('scenarios');
  await T.sleep(800);
  await T.choose(route === 'map' ? 1 : 0); await noteMark('chosen');
  if (route === 'story') {
    const end = performance.now() + seconds * 1000;
    let last = '';
    while (performance.now() < end) {
      if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter');
      const text = T.screen().text;
      if (text && text !== last) { last = text; await noteMark('text'); await T.sleep(1800); }
      if (T.screen().text) await T.tap('Enter');
      await T.sleep(150);
    }
    return;
  }
  T.key('ControlLeft', 'keydown');
  if (route === 'battle') {
    const phase = () => { const I = gameControls.inspect; return I?.attach() ? I.word(I.program + 0x2f9dfc) : 0; };
    for (const end = performance.now() + 150000; performance.now() < end && phase() !== 3; await T.sleep(30)) if (T.screen().id === 'scenarios' || T.list()) await T.tap('Enter');
    await noteMark('battle');
    for (let i = 0; i < 60; ++i) { await T.sleep(250); if (T.screen().text) await T.tap('Enter'); }
    T.key('ControlLeft', 'keyup');
    return;
  }
  await T.until(() => { if (T.screen().id === 'scenarios' || T.list()) T.tap('Enter'); return T.room(); }, 80000);
  T.key('ControlLeft', 'keyup'); await noteMark('bedroom');
  await T.free(); await T.leaveRoom(); await noteMark('living room');
  for (const [x, z] of [[-0.8, 5], [-0.8, -2.2], [-1.5, -2.4], [-4, -2.5], [-3.9, 1], [-6.5, 1], [-7.4, 1.3], [-8.4, 1.3]]) await T.goTo(x, z);
  await noteMark('front door ' + T.screen().id);
  for (let i = 0; i < 4 && !T.map(); ++i) { // on through the open door to "Go Out"
    T.key('KeyW', 'keydown');
    await T.until(() => T.list() || T.map(), 2500);
    T.key('KeyW', 'keyup');
    if (T.list()) await T.tap('Enter');
    await T.until(T.map, 9000);
  }
  await noteMark('map ' + T.map()); await T.sleep(4000);
}, [route, +process.env.SECONDS || 100]);
await finish(0);
