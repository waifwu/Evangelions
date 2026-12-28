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
  const say = window.gameWords ? gameWords.t : text => text;
  let language = window.gameWords?.language || 'en';

  // A packed file of the page itself. The page shows how much of it is there next to what else it counts.
  let coming; // in the frame: what the title page is loading right now, so that it is not loaded twice
  const onItsWay = url => coming?.get(new URL(url, document.baseURI).pathname)?.catch(() => {});
  async function unpack(url, type, size) {
    const there = await onItsWay(url);
    const packed = there ? new Response(there) : await fetch(url);
    if (!packed.ok) throw new Error(packed.status + ': ' + url);
    return counted(packed.body.pipeThrough(new DecompressionStream('gzip')), url, type, size);
  }
  function counted(body, url, type, size) {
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
  // The program and its data come from functions/program, half as large, and the browser unpacks them itself. Where that does
  // not answer (another server, or too many visits in a day) the packed file beside it is taken.
  async function program(url, spare, type, size) {
    await onItsWay(url);
    const answer = await fetch(url).catch(() => {});
    if (!answer?.ok || answer.headers.get('Content-Type') !== type) return unpack(spare, type, size);
    if (type !== 'application/wasm') return counted(answer.body, url, type, size);
    // Chrome keeps the compiled program for the next visit, but only for an answer as it came. So a copy of it is counted.
    counted(answer.clone().body, url, type, size).body.pipeTo(new WritableStream()).catch(() => {});
    return answer;
  }

  // While a piece does not come the game stands still. After a few seconds the page says why.
  const told = piece => async (name, start) => {
    const late = setTimeout(() => window.note?.(say('Waiting for the connection…')), 4000);
    try {
      return await piece(name, start);
    } finally {
      clearTimeout(late);
    }
  };
  // The game runs in a frame on the title page and goes on with the loader of that page, unless a new version was put online
  // since that page was opened: then the files that one knows may be gone.
  try {
    if (parent !== window && parent.pages?.list === LIST) {
      parent.pages.speak(language);
      coming = parent.pages.flying;
      return {...parent.pages, piece:told(parent.pages.piece), unpack, program};
    }
  } catch {}

  // A list that did not come is asked for anew by whoever needs it next.
  let listed;
  function list(options) {
    return listed ||= fetch(LIST, {...options, signal:AbortSignal.timeout(40000)}).then(answer => {
      if (!answer.ok) throw new Error('HTTP ' + answer.status);
      return answer.json();
    }).then(read => ({...read, places:new Map(read.files.map(([path], i) => [path, i]))})).catch(error => {
      listed = undefined;
      throw error;
    });
  }
  // A game that is told its disc cannot be read does not get over it, so a line that is gone for minutes is waited for.
  // Only what the server says it does not have is given up.
  async function insist(work) {
    for (let tries = 0; ; ++tries) {
      try {
        return await work(tries ? {cache:'reload'} : {});
      } catch (error) {
        if (tries >= (/^HTTP 4/.test(error.message) ? 4 : 200)) throw error;
        await new Promise(done => setTimeout(done, Math.min(500 * (tries + 1), 5000)));
      }
    }
  }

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
  // The same for what comes from functions/program. It is large once it is unpacked, so nobody keeps it here: it is only to be
  // in the browser's store.
  function loadProgram([url, spare, size]) {
    const going = fetch(url, {priority:'low'}).then(async answer => {
      if (!answer.ok) throw new Error('HTTP ' + answer.status);
      await answer.body.pipeTo(new WritableStream());
    }).finally(() => flying.delete(url));
    flying.set(url, going);
    return going.catch(() => load(spare, size, {priority:'low'}));
  }
  function find({files, pictures}, item) {
    if (item < 0) return [`/hd/${pictures.version}/${pictures.at[~item]}.bin`, pictures.size[~item]];
    const [, hash, size] = files[item >> 11], n = item & 2047;
    return [`/disc/${hash}/${n}.bin`, Math.min(PIECE, size - n * PIECE)];
  }

  // The list names the English files. One in another language can be shorter: then there is no such piece.
  function own({files, other}, item) {
    const place = item >= 0 ? other[language]?.[item >> 11] : undefined;
    if (place === undefined) return item;
    return (item & 2047) * PIECE < files[place][2] ? place * 2048 + (item & 2047) : undefined;
  }

  // What comes next, and what may come at some time. The second is left alone on a line that counts what it carries and
  // while nobody looks at the page.
  const soon = [], later = [];
  let wanted = 0, running = 0;
  // The disc waits for the opening, which is what Start Game shows and leaves a minute and a half for all the rest.
  let held = titlePage;
  // The opening while it comes in parts: with less than eight seconds of it in hand the line is its own.
  let shown;
  function short() {
    if (!shown) return false;
    const {buffered, currentTime, duration, ended} = shown;
    for (let i = 0; i < buffered.length; ++i) if (buffered.start(i) <= currentTime + .1 && buffered.end(i) > Math.min(currentTime + 8, duration - 1)) return false;
    return !ended;
  }
  // Safari and Firefox do not say what line they are on. For a phone or tablet it may be one that counts, for a computer
  // hardly ever.
  const line = navigator.connection, unknown = !line && matchMedia('(pointer:coarse)').matches;
  const quiet = () => document.hidden || unknown || line?.saveData || line?.type === 'cellular';
  // On a phone every piece takes time from the game (its line, its store, 512 KB more to clear away each time). So while one
  // plays, what may come at some time comes one by one with a rest after each: all of it in two or three minutes.
  const phone = matchMedia('(pointer:coarse)').matches, REST = 350;
  let playing = false, resting = false;
  async function ahead() {
    const all = await list();
    // Nothing new is begun while the game itself waits for something.
    const slow = phone && playing;
    while (!held && !wanted && !short() && running < (soon.length ? 4 : slow ? 1 : 2) && (soon.length || later.length && !quiet() && !resting)) {
      const some = !soon.length;
      const item = own(all, some ? later.shift() : soon.shift());
      if (item === undefined) continue;
      const [url, size] = find(all, item);
      if (had.has(url) || flying.has(url)) continue;
      ++running;
      load(url, size, {priority:'low'}).catch(() => {}).finally(() => {
        --running;
        if (some && slow) {
          resting = true;
          setTimeout(() => {
            resting = false;
            ahead().catch(() => {});
          }, REST);
        }
        ahead().catch(() => {});
      });
    }
  }
  document.addEventListener('visibilitychange', () => ahead().catch(() => {}));

  // The game asks for a piece of its disc.
  async function piece(name, start) {
    held = false;
    playing ||= !titlePage; // on the title page it reads its first files behind the opening
    ++wanted;
    try {
      const all = await insist(list), place = all.places.get(name.replace(/^disc\//, ''));
      if (place === undefined) throw new Error('not in this copy');
      if (start === 0) {
        soon.unshift(...all.next[place] || []);
        for (const set of all.then[place] || []) later.unshift(...all.sets[set].splice(0));
      }
      const [url, size] = find(all, place * 2048 + start / PIECE);
      return await insist(options => load(url, size, {...options, priority:'high'}));
    } finally {
      --wanted;
      ahead().catch(() => {});
    }
  }

  // The opening. If all of it is here by Start Game it is played from memory. If not, it is played while it comes, from a server
  // that sends a movie in parts: Cloudflare's store near the player does, Pages itself does not, and Safari plays none from
  // there. Then all of it has to come first; the line over the black says how far it is, and it can be skipped as ever.
  let film; // {got: bytes so far, all: a promise, blob: once it is there, stop}
  function loadFilm() {
    if (film) return film;
    const own = film = {got:0, stop:new AbortController()};
    own.all = (async () => {
      const answer = await fetch(OPENING, {signal:own.stop.signal}), parts = [];
      if (!answer.ok) throw new Error('HTTP ' + answer.status);
      for (const reader = answer.body.getReader();;) {
        const {done, value} = await reader.read();
        if (done) break;
        parts.push(value);
        own.got += value.length;
      }
      own.blob = new Blob(parts, {type:'video/mp4'});
    })().catch(() => {
      if (film === own) film = undefined;
    });
    return own;
  }
  function comesInParts() {
    const stop = new AbortController(), late = setTimeout(() => stop.abort(), 3000);
    return fetch(OPENING, {headers:{Range:'bytes=0-1'}, signal:stop.signal}).then(answer => answer.status === 206, () => false).finally(() => {
      clearTimeout(late);
      stop.abort(); // or all of it would come from a server that knows no parts
    });
  }
  // Puts the opening into the video, before it returns if it is there already. Once `end` is aborted nobody watches it any
  // more: it leaves the memory, or the line to the game if it was still on its way.
  async function opening(video, line, end) {
    held = false; // its turn is now, and it is not fetched once more later if it is skipped
    end.addEventListener('abort', () => playing = true);
    if (!film?.blob) {
      ++wanted; // nothing is fetched ahead meanwhile
      let waits = true;
      const goOn = () => {
        if (!waits) return;
        waits = false;
        --wanted;
        ahead().catch(() => {});
      };
      const count = setInterval(() => {
        const text = film && say('Loading opening… {0}%', Math.floor(100 * film.got / OPENING_SIZE));
        if (text && line.textContent !== text) line.textContent = text;
      }, 200);
      const inParts = await comesInParts();
      if (inParts && !film?.blob && !end.aborted) {
        clearInterval(count);
        film?.stop.abort();
        film = undefined;
        goOn();
        shown = video;
        const look = setInterval(() => ahead().catch(() => {}), 1000);
        end.addEventListener('abort', () => {
          clearInterval(look);
          shown = undefined;
          ahead().catch(() => {});
        });
        video.src = OPENING;
        return;
      }
      if (!end.aborted) {
        const stop = loadFilm().stop;
        end.addEventListener('abort', () => stop.abort());
        await film.all;
      }
      clearInterval(count);
      goOn();
      if (end.aborted) return forget();
    }
    const address = film?.blob && URL.createObjectURL(film.blob);
    end.addEventListener('abort', () => {
      forget();
      setTimeout(() => URL.revokeObjectURL(address), 1000); // Safari may be in the middle of reading it
    });
    video.src = address || OPENING;
  }
  function forget() {
    film?.stop.abort();
    film = undefined;
  }

  // While the title is on the screen: the game itself, the opening and what the game reads until its own menu. The game goes
  // first, for it is needed whether the opening is watched or skipped. When Start Game calls for the opening before its
  // turn, that one goes ahead on the same line (priority). On a line that counts what it carries the opening waits for that call.
  async function preload() {
    const {start, sets, language:byLanguage, program:parts} = await insist(list), ofPage = start.filter(Array.isArray);
    soon.push(...start.filter(item => !Array.isArray(item)));
    later.push(...sets.first.splice(0));
    if (held) { // not if the game has been started by now: then it loads itself
      await Promise.all([...[...ofPage, ...byLanguage[language]].map(([url, size]) => load(url, size, {priority:'low'})),
        ...parts.map(loadProgram)].map(going => going.catch(() => {})));
      if (held && !quiet()) await loadFilm().all;
    }
    held = false;
    await ahead();
  }
  // The game can change its language in the frame, without a new title page around it.
  function speak(other) {
    if (other === language) return;
    language = other;
    insist(list).then(({start}) => {
      soon.unshift(...start.filter(item => !Array.isArray(item)));
      return ahead();
    }).catch(() => {});
  }
  const begin = () => preload().catch(() => {});
  if (titlePage) {
    // The list is small and all the rest waits for it, so it does not wait for the page's pictures as the rest does.
    list({priority:'low'}).catch(() => {});
    window.addEventListener('load', begin);
    window.caches?.delete('pspweb-wasm-v1').catch(() => {}); // 57 MB that earlier versions of this copy put there
  } else begin();

  return {list:LIST, flying, piece:titlePage ? piece : told(piece), opening, unpack, program, speak};
})();
