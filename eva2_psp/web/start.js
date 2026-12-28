'use strict';
const byId = id => document.getElementById(id);
const {t} = gameWords; // a text in the player's language (words.js)
const menu = Array.from(document.querySelectorAll('.option'));
const gate = byId('gate');
const guide = byId('guide');
const movie = byId('movie');
const cinema = byId('cinema');
const loading = byId('loading');
const skip = byId('skip');
// A phone or tablet: it is held sideways, and the page speaks of taps instead of keys.
const byTouch = matchMedia('(pointer:coarse)').matches || /[?&]touch\b/.test(location.search);
document.body.classList.toggle('touch', byTouch);
// Start Game on a phone fills the screen and turns it sideways. A tablet is large enough as it is.
const phone = byTouch && Math.min(screen.width, screen.height) < 600;
document.body.classList.toggle('phone', phone);

let selected = 0;
function select(button) {
  selected = menu.indexOf(button);
  titleScreen.choose(selected);
}
for (const item of menu) {
  item.addEventListener('focus', () => select(item));
  item.addEventListener('pointerenter', () => select(item));
}
// A command can be clicked as soon as it is seen: the menu is there at once then, and the button does what it says.
gate.addEventListener('click', event => {
  if (titleScreen.scene === 'opening' && event.target.closest('.option,#app')) titleScreen.open();
}, true);
// On the first screen every press counts, wherever it lands, as it does on the PS2.
gate.addEventListener('click', event => {
  if (titleScreen.scene !== 'menu' && !event.target.closest('.tool')) titleScreen.open();
});
// The commands wait beside the picture. A browser that does not know overflow:clip can still scroll there, with the focus.
if (!CSS.supports('overflow', 'clip')) gate.addEventListener('scroll', () => gate.scrollTo(0, 0));
function tool(button, label, symbol) {
  label = t(label);
  button.title = label;
  button.setAttribute('aria-label', label);
  button.querySelector('use').setAttribute('href', '#' + symbol);
}
const audio = byId('audio');
// The game page keeps its settings under this name. Muting here mutes the game too, and the other way round.
const SETTINGS = 'pspweb-ui';
function settings() {
  try {
    return JSON.parse(localStorage.getItem(SETTINGS)) || {};
  } catch {
    return {};
  }
}
audio.onclick = () => {
  movie.muted = !movie.muted;
  try {
    localStorage.setItem(SETTINGS, JSON.stringify({...settings(), muted:movie.muted}));
  } catch {}
};
movie.onvolumechange = () => {
  titleScreen.mute(movie.muted);
  tool(audio, movie.muted ? 'Turn sound on' : 'Mute sound', movie.muted ? 'mute' : 'sound');
};
// The other languages, each by its own name. On Cloudflare Pages each language has its own path (/, /ja/, /es/); locally
// the single page reloads with the saved choice.
const hasRoutes = !!document.documentElement.dataset.routes;
const routeFor = code => code === 'en' ? '/' : '/' + code + '/';
window.switchLanguage = code => {
  gameWords.keep(code);
  if (hasRoutes) location.replace(routeFor(code));
  else location.reload();
};
const languages = [['en', 'English', 'Play in English'], ['ja', '日本語', '日本語で遊ぶ'], ['es', 'Español', 'Jugar en español']];
languages.filter(([code]) => code !== gameWords.language).forEach(([code, name, offer], n) => {
  const link = byId(n ? 'language-2' : 'language');
  link.href = routeFor(code);
  link.hreflang = code;
  link.lang = code;
  link.textContent = name;
  link.title = offer;
  link.setAttribute('aria-label', offer);
  link.onclick = event => {
    gameWords.keep(code);
    if (!hasRoutes) {
      event.preventDefault();
      location.reload();
    }
  };
});
const guidePage = byId('guide-page');
if (guidePage) {
  if (hasRoutes) guidePage.href = (gameWords.language === 'en' ? '' : '/' + gameWords.language) + '/guide/';
  else guidePage.hidden = true;
}
const motion = byId('motion');
let stopped = false;
motion.onclick = () => {
  stopped = !stopped;
  titleScreen.pause(stopped);
  tool(motion, stopped ? 'Move the background' : 'Stop the background', stopped ? 'move' : 'halt');
};
// No page can fill the screen of an iPhone, only one opened from the Home Screen can. Safari has to be shown how: a
// page cannot add itself there. (An iPad does fill its screen. Other browsers give their own names: CriOS, FxiOS.)
// In Chrome the same dialog sends the player to Safari.
const home = byId('home');
const cannotFill = !navigator.standalone && !document.fullscreenEnabled && !document.webkitFullscreenEnabled;
const inChrome = cannotFill && /iPhone|iPod/.test(navigator.userAgent) && /CriOS\//.test(navigator.userAgent);
const inSafari = cannotFill && navigator.standalone === false &&
  /Version\/\S+ (Mobile\/\S+ )?Safari\//.test(navigator.userAgent) && !/(CriOS|FxiOS|EdgiOS|OPiOS|OPT|GSA|DuckDuckGo|Ddg)\//.test(navigator.userAgent);
const onlyFromHome = inSafari || inChrome;
byId('from-safari').hidden = inChrome;
byId('from-chrome').hidden = !inChrome;
if (inChrome) byId('play-here').textContent = t('Play in Chrome');
const PLAYS_HERE = 'eva2-in-safari'; // or in Chrome, which has a storage of its own
const fullscreen = byId('fullscreen');
fullscreen.hidden = !document.fullscreenEnabled && !onlyFromHome;
if (onlyFromHome) tool(fullscreen, 'Play full screen', 'expand');
fullscreen.onclick = async () => {
  if (onlyFromHome) {
    byId('play-here').hidden = true;
    home.showModal();
    return;
  }
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch {
    fullscreen.hidden = true;
  }
};
const hint = byId('hint');
let hintTimer;
document.addEventListener('fullscreenchange', () => {
  const full = !!document.fullscreenElement;
  tool(fullscreen, full ? 'Exit fullscreen' : 'Enter fullscreen', full ? 'shrink' : 'expand');
  // In the game its own page shows this.
  if (full && stage === 'title' && !byTouch) {
    gameBindings.sayExit(hint);
    hint.classList.add('on');
    clearTimeout(hintTimer);
    hintTimer = setTimeout(() => hint.classList.remove('on'), 5000);
  } else hint.classList.remove('on');
  // A browser without the keyboard lock keeps Esc for itself, so leaving fullscreen is how Esc skips the opening. Fingers
  // have the button for that, and leave fullscreen with a swipe.
  if (!full && !byTouch) enterGame();
});

// Choose the video only on Play. Its error handler cannot bypass an idle menu.
let stage = 'title';
let idle;
// The skip button and the pointer go away when nothing moves.
function wake() {
  cinema.classList.remove('idle');
  clearTimeout(idle);
  if (stage === 'opening' && loading.hidden) idle = setTimeout(() => cinema.classList.add('idle'), 2500);
}
for (const event of ['pointerdown', 'keydown']) cinema.addEventListener(event, wake);
// A new subtitle under a resting pointer also counts as a move to the browser, at the same place.
let pointer = '';
cinema.addEventListener('pointermove', event => {
  const place = event.screenX + ',' + event.screenY;
  if (pointer && pointer !== place) wake();
  pointer = place;
});
// The browser reads opening.vtt and keeps time; the page draws the lines as karaoke.  A time inside a
// line, <00:24.350>, is when the singing reaches that point; a line without any fills at an even pace.
const words = byId('words');
const captions = movie.textTracks[0];
let parts = [];
let sweep;
function seconds(stamp) {
  return stamp.split(':').reduce((total, part) => total * 60 + +part, 0);
}
function plain(markup) {
  const holder = document.createElement('template');
  holder.innerHTML = markup;
  return holder.content.textContent;
}
function karaoke(cue) {
  const line = document.createElement('p');
  line.className = 'ink';
  const cut = cue.text.split(/<([\d:.]+)>/);
  for (let i = 0; i < cut.length; i += 2) {
    const from = i ? seconds(cut[i - 1]) : cue.startTime;
    const to = i + 1 < cut.length ? seconds(cut[i + 1]) : cue.endTime;
    plain(cut[i]).split('\n').forEach((text, row) => {
      if (row) line.append(document.createElement('br'));
      if (!text) return;
      const piece = document.createElement('i');
      piece.textContent = text;
      line.append(piece);
      parts.push([piece, from, to]);
    });
  }
  const edge = line.cloneNode(true);
  edge.className = 'edge';
  edge.ariaHidden = 'true';
  words.append(edge, line);
}
function fill() {
  const now = movie.currentTime;
  for (const [piece, from, to] of parts) {
    const sung = Math.min(Math.max((now - from) / Math.max(to - from, .01), 0), 1);
    piece.style.backgroundSize = sung * 100 + '% 100%, 100% 100%';
  }
  if (parts.length) sweep = requestAnimationFrame(fill);
}
function clearWords() {
  cancelAnimationFrame(sweep);
  parts = [];
  words.replaceChildren();
  words.hidden = true;
}
captions.mode = gameWords.japanese ? 'disabled' : 'hidden'; // the lines are the song in English
captions.oncuechange = () => {
  clearWords();
  // A cue change can still arrive after the opening was skipped.
  if (stage !== 'opening') return;
  const cue = Array.from(captions.activeCues || []).findLast(c => c.text.trim());
  if (!cue) return;
  words.hidden = false;
  karaoke(cue);
  fill();
};
function enterGame() {
  if (stage !== 'opening') return;
  // Going back leads to the menu, and reloading starts the game again.
  history.pushState('game', '');
  openGame();
}
function endOpening() {
  clearTimeout(idle);
  cinema.classList.remove('idle');
  movie.pause();
  movie.removeAttribute('src'); // and out of the memory with it
  movie.load();
  opening?.abort();
  clearWords();
  cinema.hidden = true;
}
// The game runs in a frame on this page: a browser leaves fullscreen when it opens another page.
let game;
let closed = Promise.resolve(); // once the game before is gone
function loadGame(wait, query = location.search) {
  const frame = game = document.createElement('iframe');
  frame.id = 'game';
  frame.title = document.title;
  // Its page is in this one, so there is no second file to load. It has no address of its own: the frame says what comes after the ?.
  frame.dataset.query = query;
  frame.dataset.language = gameWords.language;
  frame.srcdoc = '<!doctype html>' + byId('game-page').innerHTML;
  if (wait) frame.dataset.wait = wait;
  frame.inert = !!wait;
  frame.onload = () => {
    if (frame === game && stage === 'game') focusGame();
  };
  // It reads the saves as it starts, so the last one has to be stored by then.
  closed.then(() => {
    if (frame === game) document.body.append(frame);
  });
}
function focusGame() {
  if (!leave.open) game?.contentWindow?.focus();
}
// While the opening runs the game gets ready out of sight and stands still where it would start the title's music.
function prepareGame() {
  if (!game && (stage === 'leaving' || stage === 'opening')) loadGame('bgm02.bin');
}
function openGame() {
  stage = 'game';
  endOpening();
  gate.hidden = true;
  if (game?.dataset.wait) {
    delete game.dataset.wait;
    game.inert = false;
    game.contentWindow?.gameShown?.(); // not there yet if the page is still loading: then it starts as it does alone
    focusGame();
    return;
  }
  closeGame();
  loadGame();
}
function closeGame() {
  if (!game) return;
  const frame = game, before = closed;
  game = null;
  frame.hidden = true;
  closed = (async () => {
    await before;
    // A save of the last moment is still on its way to the storage. One that gets stuck there does not keep the next game waiting.
    const stored = frame.contentWindow?.Module?.pspSavesStored, late = new Promise(done => setTimeout(done, 5000));
    await Promise.race([stored, late]).catch(() => {});
    frame.remove();
  })();
}
// For the page of the game, which cannot load itself again. In another language if one is named.
function restartGame(language) {
  const {wait, query} = game.dataset, all = new URLSearchParams(query);
  if (language) all.set('language', language);
  closeGame();
  loadGame(wait, language ? '?' + all : query);
}
function showTitle() {
  stage = 'title';
  endOpening();
  closeGame();
  movie.muted = !!settings().muted;
  gate.hidden = false;
  titleScreen.menu();
  byId('play').focus();
  padHeld = ~0;
  watchPads();
}
// A thumb that starts at the edge of the screen can come out as the browser's swipe back, so there it asks first.
const leave = byId('leave');
window.addEventListener('popstate', event => {
  if (event.state === 'game') openGame();
  else if (byTouch && stage === 'game') {
    history.pushState('game', '');
    if (!leave.open) leave.showModal();
  } else showTitle();
});
// The game's own Options lead here too (shell.html).
function leaveGame() {
  history.replaceState(null, '');
  showTitle();
}
leave.onclose = () => {
  if (leave.returnValue === 'leave') leaveGame();
  else focusGame();
  leave.returnValue = '';
};
byId('play').onclick = () => {
  if (stage !== 'title' || titleScreen.scene !== 'menu') return;
  // Asked before the first game and not after it: the saves of the one do not come along to the other.
  if (onlyFromHome && !playsHere()) {
    byId('play-here').hidden = false;
    home.showModal();
  } else startGame();
};
function playsHere() {
  try {
    return !!localStorage.getItem(PLAYS_HERE);
  } catch {
    return false;
  }
}
byId('play-here').onclick = () => {
  try {
    localStorage.setItem(PLAYS_HERE, '1');
  } catch {}
  home.close();
  startGame();
};
// Resolves once the opening can be played. It is not wanted any more when `end` is aborted. (In the copy for Cloudflare
// Pages all of it has to be there first: pages_build/loader.js.)
let opening;
async function bringOpening(end) {
  movie.src = 'opening.mp4';
}
function startGame() {
  stage = 'leaving';
  hint.classList.remove('on');
  opening = new AbortController();
  const there = bringOpening(opening.signal);
  if (phone) fillPhone();
  // Safari lets a movie with sound start later only if it was started once in the press itself, be it without a source.
  movie.play().catch(() => {});
  movie.pause();
  titleScreen.confirm(true, () => showOpening(there));
  // Getting ready holds this page up twice for a third of a second. Begun here, the first time falls on the black after
  // the title and the second before the first line is sung.
  setTimeout(prepareGame, 450);
}
// Android turns a page that fills the screen. An iPhone lets a page do neither: there the picture is turned (start.css).
function turnSideways() {
  if (byTouch) screen.orientation?.lock?.('landscape').catch(() => {});
}
// Browsers allow this only in the press itself, so it cannot wait for the opening.
function fillPhone() {
  if (document.fullscreenElement) turnSideways();
  else if (document.fullscreenEnabled) document.documentElement.requestFullscreen({navigationUI:'hide'}).then(turnSideways).catch(() => {});
}
async function showOpening(there) {
  stage = 'opening';
  gate.hidden = true;
  cinema.hidden = byId('screen').hidden = skip.hidden = loading.hidden = false;
  loading.textContent = t('Starting opening…');
  skip.focus({preventScroll:true});
  wake();
  // The opening and the game stay in the window, or in fullscreen if it was turned on at the title or by a phone's Start Game.
  if (document.fullscreenElement) turnSideways();
  // Esc skips the opening and is a key of the game. Where the browser allows it, holding Esc leaves fullscreen instead.
  navigator.keyboard?.lock?.(['Escape']).catch(() => {});
  try {
    await there;
    if (stage === 'opening') await movie.play();
  } catch {
    enterGame();
  }
}
movie.onplaying = () => {
  if (stage !== 'opening') return;
  loading.hidden = true;
  wake();
};
movie.onended = movie.onerror = skip.onclick = enterGame;
// A call or the lock screen stops the movie, and Safari may let it go on only in a press.
function goOn() {
  if (stage === 'opening' && movie.paused && !document.hidden) movie.play().catch(() => {});
}
document.addEventListener('visibilitychange', goOn);
cinema.addEventListener('click', goOn);

const search = byId('search');
const topics = byId('topics');
const article = guide.querySelector('article');
const narrow = matchMedia('(max-width:700px)');
const scene = byId('scene');
const markers = byId('markers');
const copy = byId('copy');
let reference = false;
let matches = [];
// What the guide says is long, and is there only when somebody opens it: guide.js, guide.ja.js or guide.es.js.
const guideEntries = [], walkthrough = [], forFingers = [];
function topic(group, title, ...body) {
  const number = String(guideEntries.length + 1).padStart(2, '0');
  guideEntries.push({group, number, title, body});
}
function lesson(group, title, image, alt, ...steps) {
  const number = String(walkthrough.length + 1).padStart(2, '0');
  walkthrough.push({group, number, title, image, alt, steps});
}
let guideComes;
function loadGuide() {
  return guideComes ||= new Promise(done => {
    const script = document.createElement('script');
    script.src = gameWords.japanese ? 'guide.ja.js' : gameWords.spanish ? 'guide.es.js' : 'guide.js';
    script.onload = done;
    script.onerror = () => {
      guideComes = undefined; // the next click tries again
      script.remove();
      done();
    };
    document.head.append(script);
  });
}
// The guide was written for the first set of keys. Brackets mark a key in it, and what that key did then is
// called by the key that does it now.
const KEYS_IN_TEXT = {
  Enter:['confirm','Enter'], Esc:['escape','Escape'], B:['escape','KeyB'], V:['menu','KeyV'], Shift:['slow','ShiftLeft'], Ctrl:['skip','ControlLeft'],
  W:['up','KeyW'], A:['left','KeyA'], S:['down','KeyS'], D:['right','KeyD'], '↑':['up','ArrowUp'], '↓':['down','ArrowDown'],
  M:['settings','KeyM'], 'Right click':['back','Mouse2']
};
const keyToday = name => KEYS_IN_TEXT[name] ? gameBindings.nameFor(...KEYS_IN_TEXT[name]) : name;
const forHands = text => byTouch ? forFingers.reduce((words, [key, tap]) => words.replaceAll(key, tap), text) : text;
const plainKeys = text => forHands(text).replace(/\[([^\]]+)\]/g, (all, name) => keyToday(name));
let current = 0;
function table({columns, rows}) {
  const table = document.createElement('table');
  table.setAttribute('aria-labelledby', 'topic-title');
  const head = table.createTHead().insertRow();
  for (const column of columns) {
    const cell = document.createElement('th');
    cell.scope = 'col';
    cell.textContent = column;
    head.append(cell);
  }
  const body = table.createTBody();
  for (const row of rows) {
    const line = body.insertRow();
    row.forEach((text,i) => {
      const cell = document.createElement(i ? 'td' : 'th');
      if (i) cell.dataset.column = columns[i];
      else cell.scope = 'row';
      cell.textContent = text;
      line.append(cell);
    });
  }
  return table;
}
function showTopic(i, read = false) {
  current = i;
  const page = matches[i];
  for (const button of topics.querySelectorAll('button')) {
    if (+button.value === i) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  }
  byId('topic-title').textContent = page ? page.title : t(walkthrough.length ? 'No matching topics' : 'No connection');
  scene.hidden = !page?.image;
  markers.replaceChildren();
  copy.replaceChildren();
  if (page?.image) {
    const image = scene.querySelector('img');
    image.alt = page.alt;
    image.src = 'guide/' + page.image + '.png';
    page.steps.forEach(([x,y,text], index) => {
      const pin = document.createElement('span');
      pin.className = 'pin';
      pin.textContent = index + 1;
      const row = document.createElement('p');
      row.append(pin.cloneNode(true));
      pin.style.left = x + '%';
      pin.style.top = y + '%';
      markers.append(pin);
      const instruction = document.createElement('span');
      forHands(text).split(/(\[[^\]]+\])/).forEach(part => {
        if (!part.startsWith('[')) return instruction.append(part);
        const key = document.createElement('kbd');
        key.textContent = keyToday(part.slice(1,-1));
        instruction.append(key);
      });
      row.append(instruction);
      copy.append(row);
    });
  } else {
    for (const text of page ? page.body : walkthrough.length ? [t('Clear your search or try a different word.')] : []) {
      if (text.rows) {
        copy.append(table(text));
        continue;
      }
      const p = document.createElement('p');
      p.textContent = plainKeys(text);
      copy.append(p);
    }
  }
  byId('count').textContent = page ? (i + 1) + ' / ' + matches.length : '0 / 0';
  byId('prev').disabled = i <= 0;
  byId('next').disabled = i >= matches.length - 1;
  article.scrollTop = 0;
  if (read) {
    guide.classList.add('reading');
    if (!narrow.matches) topics.querySelector('[aria-current]')?.scrollIntoView({block:'nearest'});
    article.focus({preventScroll:true});
  }
}
function findTopics() {
  const query = search.value.trim().toLowerCase();
  matches = !reference ? walkthrough : guideEntries.filter(p => {
    const text = [p.group, p.title, ...p.body.map(part => part.rows ? part.rows.flat().join(' ') : plainKeys(part))].join(' ');
    // "AT" is a stat. Ignore the preposition and matches inside longer words.
    return query === 'at' ? /\bAT\b/.test(text) : text.toLowerCase().includes(query);
  });
  topics.replaceChildren();
  let group;
  matches.forEach((page,i) => {
    if (group !== page.group) {
      group = page.group;
      const heading = document.createElement('h3');
      heading.textContent = group;
      topics.append(heading);
    }
    const button = document.createElement('button');
    button.value = i;
    const number = document.createElement('span');
    number.textContent = page.number;
    button.append(number, page.title);
    button.onclick = () => showTopic(i,true);
    topics.append(button);
  });
  if (!matches.length && walkthrough.length) {
    const p = document.createElement('p');
    p.textContent = t('No results. Try another word or clear your search.');
    topics.append(p);
  }
  topics.scrollTop = 0;
  showTopic(0);
}
search.oninput = findTopics;
search.onkeydown = event => {
  if (event.key === 'Enter' && matches.length) showTopic(0,true);
};
byId('contents').onclick = () => {
  guide.classList.remove('reading');
  topics.querySelector('[aria-current]')?.focus();
};
byId('prev').onclick = () => showTopic(current - 1,true);
byId('next').onclick = () => showTopic(current + 1,true);
function setMode(useReference) {
  reference = useReference;
  guide.classList.toggle('reading', !reference);
  guide.classList.toggle('reference', reference);
  byId('reference').setAttribute('aria-pressed', reference);
  byId('walkthrough').setAttribute('aria-pressed', !reference);
  search.hidden = !reference;
  search.value = '';
  findTopics();
  if (reference) search.focus();
  else article.focus({preventScroll:true});
}
byId('walkthrough').onclick = () => setMode(false);
byId('reference').onclick = () => setMode(true);
byId('guide-open').onclick = () => {
  const comes = loadGuide();
  titleScreen.confirm(false, async () => {
    await comes;
    if (stage !== 'title' || document.querySelector('dialog[open]')) return;
    guide.showModal();
    setMode(false);
  });
};
gameBindings.panel(byId('controls'));
const toKeys = document.createElement('button');
toKeys.textContent = t('Mouse and keys');
const touchPanel = gameTouch.panel(document.body, toKeys);
toKeys.onclick = () => {
  touchPanel.close();
  byId('controls').showModal();
};
byId('controls-open').onclick = () => titleScreen.confirm(false, () => (byTouch ? touchPanel : byId('controls')).showModal());
// The finished apps lie in downloads/ beside the page (rebuild.sh links them there). The page asks for each, so that it
// offers only what there is. A row that has its address in index.html is left as it is.
const downloads = byId('downloads'), games = byId('games');
async function findApp(row) {
  const about = row.querySelector('.about');
  try {
    const answer = await fetch(row.dataset.file, {method:'HEAD'});
    if (!answer.ok) {
      about.textContent = t('Coming soon');
      return;
    }
    const size = answer.headers.get('content-length') / 1e6;
    about.textContent = [row.dataset.needs, size && (size < 1000 ? Math.round(size) + '\u00a0MB' : (size / 1000).toFixed(2) + '\u00a0GB')]
      .filter(Boolean).join(' · ');
    row.href = row.dataset.file;
    row.download = '';
  } catch {
    about.textContent = t('No connection');
  }
}
byId('downloads-open').onclick = () => {
  const found = Promise.all(Array.from(downloads.querySelectorAll('[data-file]:not([href])'), findApp));
  titleScreen.confirm(false, async () => {
    downloads.showModal();
    await found;
    if (document.activeElement === downloads.querySelector('.close')) stops(downloads)[0].focus();
  });
};
// The notice beside the menu names the app for this system and does what Downloads does. Without an app for it there is no notice:
// none for an iPhone or iPad (which calls itself a Mac, but has fingers), and none for Linux.
const agent = navigator.userAgent, app = byId('app');
const system = /iPhone|iPad|iPod/.test(agent) ? '' : /Android/.test(agent) ? 'Android' : /Windows NT/.test(agent) ? 'Windows' :
  /Macintosh/.test(agent) && navigator.maxTouchPoints < 2 ? 'Mac' : '';
if (system) app.querySelector('b').textContent = t('Download the {0} app', system);
else app.remove();
app.onclick = () => {
  select(byId('downloads-open'));
  byId('downloads-open').click();
};
byId('games-open').onclick = () => titleScreen.confirm(false, () => games.showModal());
// In these two the arrows go from row to row, as in the menu. What the pointer is on is chosen too.
function stops(shelf) {
  return Array.from(shelf.querySelectorAll('a[href],.close'));
}
function moveStop(shelf, step) {
  const all = stops(shelf);
  all[(all.indexOf(document.activeElement) + step + all.length) % all.length].focus();
}
for (const row of document.querySelectorAll('.shelf a')) row.addEventListener('pointerenter', () => row.focus());
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.querySelector('.close').onclick = () => dialog.close();
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
}
function moveChoice(step) {
  const choice = menu[(selected + step + menu.length) % menu.length];
  select(choice);
  choice.focus();
}
document.addEventListener('keydown', event => {
  if (event.metaKey || event.altKey || event.ctrlKey) return;
  const does = id => gameBindings.has(id, event.code);
  if (stage === 'opening') {
    // Enter counts wherever the focus is: a click on the movie takes it off the skip button. The Enter
    // that chose Start Game may still be held, and its repeats skip nothing.
    if (event.key === 'Enter' && event.repeat) event.preventDefault();
    else if (!event.repeat && (event.key === 'Enter' || event.key === 'Escape' || does('confirm') || does('cancel') || does('escape'))) enterGame();
    return;
  }
  if (stage === 'game') focusGame();
  if (stage !== 'title') return;
  const modal = document.querySelector('dialog[open]');
  // The arrows and Enter always work here, whatever they do in the game.
  const down = event.key === 'ArrowDown' || does('down'), up = event.key === 'ArrowUp' || does('up');
  const confirm = event.key === 'Enter' || does('confirm');
  if (modal) {
    if (modal.classList.contains('shelf') && (up || down || confirm)) {
      // The Enter that opened the panel may still be held, and its repeats choose nothing.
      event.preventDefault();
      if (up || down) moveStop(modal, down ? 1 : -1);
      else if (!event.repeat) document.activeElement.click();
      return;
    }
    if (modal === guide && event.target !== search && (!narrow.matches || guide.classList.contains('reading'))) {
      if (event.key === 'ArrowLeft') byId('prev').click();
      if (event.key === 'ArrowRight') byId('next').click();
    }
    if ((does('cancel') || does('escape')) && event.target !== search) modal.close();
    return;
  }
  if (titleScreen.scene !== 'menu') {
    // Any key is any button, but for the ones that work the page itself.
    if (event.repeat || ['Tab','Shift','CapsLock'].includes(event.key) || event.target.closest('.tool')) return;
    if (does('fullscreen') && !fullscreen.hidden) return fullscreen.click();
    event.preventDefault();
    titleScreen.open();
    return;
  }
  if (up || down) {
    event.preventDefault();
    moveChoice(down ? 1 : -1);
  } else if (does('fullscreen') && !event.repeat && !fullscreen.hidden) fullscreen.click();
  else if (!event.repeat && event.code !== 'Space' && confirm && !(event.key === 'Enter' && event.target.closest('.tool,#app'))) {
    event.preventDefault();
    menu[selected].click();
  }
});

// A gamepad does here what the keys do. The game has the same buttons: circle confirms and cross goes back
// (PAD_BUTTONS in the page of the game, which reads the gamepads itself once it is there).
const CROSS = 1 << 0, CIRCLE = 1 << 1, START = 1 << 9, UP = 1 << 12, DOWN = 1 << 13, LEFT = 1 << 14, RIGHT = 1 << 15;
let padHeld = 0; // a button counts once, when it goes down
let padWatch = 0;
function padButtons() {
  let all = 0;
  for (const pad of navigator.getGamepads?.() || []) {
    if (!pad) continue;
    pad.buttons.forEach((button, i) => { if (button.pressed) all |= 1 << i; });
    const [x = 0, y = 0] = pad.axes;
    all |= (y < -.5 && UP) | (y > .5 && DOWN) | (x < -.5 && LEFT) | (x > .5 && RIGHT);
  }
  return all;
}
function watchPads() {
  cancelAnimationFrame(padWatch);
  if (stage === 'game' || !Array.from(navigator.getGamepads?.() || []).some(pad => pad)) return;
  padWatch = requestAnimationFrame(watchPads);
  const now = padButtons(), fresh = now & ~padHeld;
  padHeld = now;
  if (fresh && document.hasFocus()) pressPad(fresh);
}
function pressPad(buttons) {
  if (stage === 'opening') {
    if (buttons & (CIRCLE | CROSS | START)) enterGame();
    return;
  }
  if (stage !== 'title') return;
  const modal = document.querySelector('dialog[open]');
  if (modal) {
    if (modal === guide && buttons & LEFT) byId('prev').click();
    if (modal === guide && buttons & RIGHT) byId('next').click();
    if (modal === guide && buttons & (UP | DOWN)) article.scrollBy({top:buttons & UP ? -120 : 120, behavior:'smooth'});
    if (modal.classList.contains('shelf')) {
      if (buttons & (UP | DOWN)) moveStop(modal, buttons & DOWN ? 1 : -1);
      else if (buttons & (CIRCLE | START)) return document.activeElement.click();
    }
    if (buttons & CROSS) modal.close();
    return;
  }
  if (titleScreen.scene !== 'menu') return titleScreen.open();
  if (buttons & (UP | DOWN)) moveChoice(buttons & DOWN ? 1 : -1);
  else if (buttons & (CIRCLE | START)) menu[selected].click();
}
window.addEventListener('gamepadconnected', watchPads);

movie.muted = !!settings().muted;
if (history.state === 'game') openGame();
