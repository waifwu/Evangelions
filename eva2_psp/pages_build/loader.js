'use strict';
// For the copy of the game that make_pages.py makes for Cloudflare Pages: hands the game its disc, which lies there in
// small files, and fetches ahead what it will ask for next. What is fetched ahead goes nowhere but the browser's own
// store (_headers lets it keep these files for good), so the game finds it there, and so does the thread that reads the
// finer pictures. make_pages.py fills in the names between the marks and writes the list this works from.
//
// An item is a number: 2048 times the place of a file in the list plus the piece of it, or ~n for the finer picture n.
window.pages = (() => {
  const LIST = '/*list*/', OPENING = '/*opening*/', OPENING_SIZE = +'/*opening size*/';
  const PIECE = 262144;
  const titlePage = 'title' in document.currentScript.dataset;

  // A packed file of the page itself. The page shows how much of it is there next to what else it counts.
  async function unpack(url, type, size) {
    const packed = await fetch(url);
    if (!packed.ok) throw new Error(packed.status + ': ' + url);
    let body = packed.body.pipeThrough(new DecompressionStream('gzip'));
    if (size) {
      const all = Module.dataFileDownloads ||= {}, own = all[url] = {loaded:0, total:size};
      body = body.pipeThrough(new TransformStream({transform(bytes, out) {
        own.loaded += bytes.length;
        const sum = key => Object.values(all).reduce((n, part) => n + part[key], 0);
        Module.setStatus?.(`Downloading data... (${sum('loaded')}/${sum('total')})`);
        out.enqueue(bytes);
      }}));
    }
    return new Response(body, {headers:{'Content-Type':type}});
  }

  // While a piece does not come the game stands still. After a few seconds the page says why.
  const told = piece => async (name, start) => {
    const late = setTimeout(() => window.note?.('Waiting for the connection…'), 4000);
    try {
      return await piece(name, start);
    } finally {
      clearTimeout(late);
    }
  };
  // The game runs in a frame on the title page and goes on with the loader of that page.
  try {
    if (parent !== window && parent.pages) return {...parent.pages, piece:told(parent.pages.piece), unpack};
  } catch {}

  const list = fetch(LIST).then(answer => {
    if (!answer.ok) throw new Error('HTTP ' + answer.status);
    return answer.json();
  }).then(read => ({...read, places:new Map(read.files.map(([path], i) => [path, i]))}));
  list.catch(() => {});

  const flying = new Map();
  const had = new Set();
  // Two requests for one file at the same time are one request.
  function load(url, size, options) {
    let going = flying.get(url);
    if (!going) {
      going = fetch(url, {...options, signal:AbortSignal.timeout(20000 + size / 10)}).then(async answer => {
        if (!answer.ok) throw new Error('HTTP ' + answer.status);
        const bytes = await answer.arrayBuffer();
        if (bytes.byteLength !== size) throw new Error(bytes.byteLength + ' bytes instead of ' + size);
        had.add(url);
        return bytes;
      }).finally(() => flying.delete(url));
      flying.set(url, going);
    }
    return going;
  }
  function find({files, pictures}, item) {
    if (Array.isArray(item)) return item;
    if (item < 0) return [`/hd/${pictures.version}/${pictures.at[~item]}.bin`, pictures.size[~item]];
    const [, hash, size] = files[item >> 11], n = item & 2047;
    return [`/disc/${hash}/${n}.bin`, Math.min(PIECE, size - n * PIECE)];
  }

  // What comes next, and what may come at some time. The second is left alone on a line that counts what it carries and
  // while nobody looks at the page.
  const soon = [], later = [];
  let wanted = 0, running = 0;
  // The opening comes first: it is what Start Game shows, and it leaves a minute and a half for all the rest.
  let held = titlePage;
  const quiet = () => document.hidden || navigator.connection?.saveData || navigator.connection?.type === 'cellular';
  async function ahead() {
    const all = await list;
    // Nothing new is begun while the game itself waits for something.
    while (!held && !wanted && running < (soon.length ? 4 : 2) && (soon.length || later.length && !quiet())) {
      const [url, size] = find(all, soon.length ? soon.shift() : later.shift());
      if (had.has(url) || flying.has(url)) continue;
      ++running;
      load(url, size, {priority:'low'}).catch(() => {}).finally(() => {
        --running;
        ahead();
      });
    }
  }
  document.addEventListener('visibilitychange', () => ahead().catch(() => {}));

  // The game asks for a piece of its disc.
  async function piece(name, start) {
    held = false;
    ++wanted;
    try {
      const all = await list, place = all.places.get(name.replace(/^disc\//, ''));
      if (place === undefined) throw new Error('not in this copy');
      if (start === 0) {
        soon.unshift(...all.next[place] || []);
        for (const set of all.then[place] || []) later.unshift(...all.sets[set].splice(0));
      }
      const [url, size] = find(all, place * 2048 + start / PIECE);
      // A game that is told its disc cannot be read does not get over it, so a line that is gone for minutes is waited
      // for. Only a piece the server says it does not have is given up.
      for (let tries = 0; ; ++tries) {
        try {
          return await load(url, size, tries ? {priority:'high', cache:'reload'} : {priority:'high'});
        } catch (error) {
          if (tries >= (/^HTTP 4/.test(error.message) ? 4 : 200)) throw error;
          await new Promise(done => setTimeout(done, Math.min(500 * (tries + 1), 5000)));
        }
      }
    } finally {
      --wanted;
      ahead().catch(() => {});
    }
  }

  // The opening is played from memory: Safari plays no movie from a server that cannot send it in parts, and Pages may
  // not. Until all of it is there the line over the black says how far it is, and it can be skipped as ever.
  let movie, got = 0;
  function loadOpening() {
    return movie ||= (async () => {
      const answer = await fetch(OPENING), parts = [];
      if (!answer.ok) throw new Error('HTTP ' + answer.status);
      for (const reader = answer.body.getReader();;) {
        const {done, value} = await reader.read();
        if (done) break;
        parts.push(value);
        got += value.length;
      }
      return movie.ready = URL.createObjectURL(new Blob(parts, {type:'video/mp4'}));
    })().catch(error => {
      movie = undefined;
      got = 0;
      throw error;
    });
  }
  function opening(video, line) {
    const going = loadOpening();
    if (going.ready) {
      video.src = going.ready;
      return;
    }
    video.removeAttribute('src');
    video.load();
    const count = setInterval(() => {
      if (!line.hidden) line.textContent = `Loading opening… ${Math.floor(100 * got / OPENING_SIZE)}%`;
    }, 200);
    going.catch(() => OPENING).then(source => {
      clearInterval(count);
      video.src = source;
    });
  }

  // While the title is on the screen: the opening, the game itself and what it reads until its own menu.
  async function preload() {
    const {start, sets} = await list;
    soon.push(...titlePage ? start : start.filter(item => !Array.isArray(item)));
    later.push(...sets.first.splice(0));
    if (titlePage) await loadOpening().catch(() => {});
    held = false;
    await ahead();
  }
  const begin = () => preload().catch(() => {});
  if (titlePage) window.addEventListener('load', begin);
  else begin();

  return {piece:titlePage ? piece : told(piece), opening, unpack};
})();
