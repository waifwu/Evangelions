// Opens a scenario as soon as its condition is met, and saves that by itself.
//
// The game works out which scenarios are open in one place only (0x8624), and only when a scenario has been
// played to its ending, just before it writes the "Scenario Clear File". This script applies the same rule
// while a scenario is being played. It sets the bits the ending would set and writes the same small save
// (ULJS00061_SYS, 68 bytes, read when the game starts). The player's own save slots are not touched.
//
// Addresses are offsets in the program, as in controls.js, which reads the memory for this script too.
(function () {
  'use strict';
  var I = window.gameControls && window.gameControls.inspect;
  if (!I) return;

  var P = I.program;
  var PHASE = P + 0x2f9dfc;          // what is running: see PLAYING
  var PLAYING = { 2: true, 3: true, 5: true }; // daily life, battle, minigame (1 is the title, 4 the ending, which checks by itself)
  var HEADER = P + 0x353e50;         // the head of a save, also kept while playing
  var SYSTEM = P + 0x2f214c;         // the clear file as it was last read or written; the title screen copies it to HEADER
  var SIZE = 0x44, MAGIC = 0x20051125, SAVE_SIZE = 0x82de0;
  var CLEARED = 0xc, KIND = 0x10, OPEN = 0x20, NEW = 0x24; // in both; a scenario's bit is its number
  var PLAYER = P + 0x3be400, SCENARIO = P + 0x3be408;
  var WATCHING = 19;                 // Heart Watching: nobody is being played
  var OPENS = P + 0x1b121c;          // for each character, the scenario that getting close to them opens
  var TITLES = P + 0x1e5fe8;         // for each scenario, its title as the scenario list shows it
  var GAME_TITLE = P + 0x1e6084, SAVE_WORDS = P + 0x1e6034; // texts of the save screen
  var FIRST = 0x1e;                  // 1 to 4 are open from the start
  var ALL = 0x3fffe, LAST = 1 << 18; // with 1 to 17 open, 18 opens

  var SAVE = 'ULJS00061_SYS', ROOT = '/game/ms0/PSP/SAVEDATA/';

  function text(address) {
    var out = [];
    for (var c; out.length < 128 && (c = I.byte(address + out.length)); ) out.push(c);
    return new TextDecoder().decode(new Uint8Array(out));
  }
  // What one character feels for another: interest and affection, 0 to 999.
  function feeling(from, to) {
    var at = P + 0x352850 + from * 0x1a50 + to * 0x174;
    return { interest: I.half(at), affection: I.half(at + 2) };
  }
  // 0x9f98: both take an interest, and both like or both dislike each other.
  function close(a, b) {
    if (a === b) return false;
    var x = feeling(a, b), y = feeling(b, a);
    return x.interest >= 700 && y.interest >= 700 &&
      (x.affection >= 700 ? y.affection >= 700 : x.affection <= 300 && y.affection <= 300);
  }
  function reached() { // the scenarios whose condition is met now, as bits
    if (!I.attach() || !PLAYING[I.int(PHASE)]) return 0;
    var player = I.int(PLAYER), scenario = I.int(SCENARIO), bits = 0;
    if (player < 1 || player > 16 || scenario < 1 || scenario === WATCHING) return 0;
    for (var other = 4; other <= 16; other++) if (close(player, other)) bits |= 1 << I.int(OPENS + other * 4);
    return bits;
  }

  // The clear file can change under the running game: saves were imported, or the game is open in another tab too and
  // opened a scenario there. The game reads the file only when it starts, and would write its own state over it at the
  // next chance. So the two are joined, like the game does when a save is loaded (0x7fe8): what is open or cleared in
  // one of them is in both.
  function join() {
    var file;
    try { file = FS.readFile(ROOT + SAVE + '/SECURE.BIN'); } catch (e) { return; } // there is none
    var saved = new DataView(file.buffer, file.byteOffset, file.length);
    if (file.length !== SIZE || saved.getUint32(0, true) !== MAGIC || !I.attach() || !I.int(PHASE)) return;
    if (I.word(SYSTEM) !== MAGIC) for (var i = 0; i < SIZE; i += 4) set(SYSTEM + i, saved.getUint32(i, true));
    [OPEN, CLEARED].forEach(function (offset) {
      var there = saved.getUint32(offset, true), here = I.word(SYSTEM + offset), all = there | here;
      if (offset === OPEN && (all & ALL) === ALL) all |= LAST;
      if (all !== here) set(SYSTEM + offset, all);
      if (all & ~I.word(HEADER + offset)) set(HEADER + offset, all | I.word(HEADER + offset));
      if (all !== there) unsaved = true;
    });
  }

  function set(address, value) { new DataView(HEAPU8.buffer).setUint32(Module._pspweb_ram() + (address & 0x1ffffff), value, true); }
  function count(bits) { var n = 0; for (var i = 1; i <= 18; i++) n += bits >> i & 1; return n; }

  // PARAM.SFO: a table of names (in order of the alphabet) and their values.
  function sfo(values) {
    var names = Object.keys(values).sort(), room = names.map(function (n) { return values[n][1]; });
    var keys = names.join('\0') + '\0', head = 20 + names.length * 16, data = head + (keys.length + 3 & ~3);
    var out = new Uint8Array(data + room.reduce(function (a, b) { return a + b; }, 0)), view = new DataView(out.buffer);
    [0x46535000, 0x101, head, data, names.length].forEach(function (v, i) { view.setUint32(i * 4, v, true); });
    var key = 0, at = 0;
    for (var i = 0; i < keys.length; i++) out[head + i] = keys.charCodeAt(i);
    names.forEach(function (name, i) {
      var value = values[name][0], entry = 20 + i * 16, number = typeof value === 'number';
      var bytes = number ? null : new TextEncoder().encode(value);
      if (number) view.setUint32(data + at, value, true); else out.set(bytes, data + at);
      view.setUint16(entry, key, true);
      view.setUint16(entry + 2, number ? 0x404 : 0x204, true);
      view.setUint32(entry + 4, number ? 4 : bytes.length + 1, true);
      view.setUint32(entry + 8, room[i], true);
      view.setUint32(entry + 12, at, true);
      key += name.length + 1;
      at += room[i];
    });
    return out;
  }
  function store() {
    var data = new Uint8Array(SIZE);
    for (var i = 0; i < SIZE; i++) data[i] = I.byte(SYSTEM + i);
    var words = function (offset) { return text(I.word(SAVE_WORDS + offset)); };
    var line = function (label, bits) { return label + ' ' + String(count(bits)).padStart(2) + '/18\n'; };
    var about = sfo({
      CATEGORY: ['MS', 4], PARENTAL_LEVEL: [1, 4], SAVEDATA_DIRECTORY: [SAVE, 64], TITLE: [text(GAME_TITLE), 128],
      SAVEDATA_TITLE: [words(0x44), 128],
      SAVEDATA_DETAIL: [line(words(0x48), I.word(SYSTEM + OPEN)) + line(words(0x4c), I.word(SYSTEM + CLEARED)), 1024]
    });
    // Both are there in full before one of them takes the place of the old one.
    var place = ROOT + SAVE + '/';
    FS.mkdirTree(ROOT + SAVE);
    FS.writeFile(place + 'SECURE.BIN.new', data);
    FS.writeFile(place + 'PARAM.SFO.new', about);
    FS.rename(place + 'SECURE.BIN.new', place + 'SECURE.BIN');
    FS.rename(place + 'PARAM.SFO.new', place + 'PARAM.SFO');
    if (Module.pspSavesChanged) Module.pspSavesChanged(); // keeps it in the browser's storage
  }

  var box = null, hide = 0;
  function announce(bits) {
    var lines = [];
    for (var n = 1; n <= 18; n++) if (bits >> n & 1) lines.push(gameWords.t('Scenario {0} is open: {1}', n, text(I.word(TITLES + n * 4))));
    show(lines.join('\n'));
  }
  function show(words) {
    if (!box) {
      box = document.createElement('div');
      box.id = 'unlocked';
      box.setAttribute('role', 'status');
      box.style.cssText = 'position:absolute;top:5%;left:50%;transform:translateX(-50%);z-index:5;padding:.5em 1em;' +
        'box-sizing:border-box;width:max-content;max-width:94%;' +
        'background:rgba(0,9,50,.88);color:#fff;border:1px solid #6c9cff;font:600 clamp(12px,3.4vw,16px)/1.4 system-ui,sans-serif;' +
        'text-align:center;white-space:pre-line;pointer-events:none';
      var screen = Module.canvas.parentNode;
      if (getComputedStyle(screen).position === 'static') screen.style.position = 'relative';
      screen.append(box);
    }
    box.textContent = words;
    box.hidden = false;
    clearTimeout(hide);
    hide = setTimeout(function () { box.hidden = true; }, 8000);
  }

  function open(bits) {
    var known = I.word(SYSTEM) === MAGIC, before = I.word(HEADER + OPEN) | (known ? I.word(SYSTEM + OPEN) : 0);
    var now = before | FIRST | bits;
    if ((now & ALL) === ALL) now |= LAST;
    var cleared = I.word(HEADER + CLEARED) | (known ? I.word(SYSTEM + CLEARED) : 0);
    var fresh = now & ~before & ~FIRST;
    if (!fresh) return 0;
    set(HEADER + OPEN, now);
    if (!known) for (var i = 0; i < SIZE; i += 4) set(SYSTEM + i, I.word(HEADER + i));
    set(SYSTEM, MAGIC);
    set(SYSTEM + CLEARED, cleared);
    set(SYSTEM + KIND, 3);
    set(SYSTEM + OPEN, now);
    set(SYSTEM + NEW, fresh);
    set(SYSTEM + 0x40, SAVE_SIZE);
    unsaved = true;
    announce(fresh);
    return fresh;
  }

  // Twice a second. A condition has to hold on two looks in a row, so a scenario or save that is just being
  // read into memory cannot open anything.
  var last = 0;
  function look() {
    join();
    var bits = reached(), sure = bits & last;
    last = bits;
    var fresh = sure ? open(sure) : 0;
    if (wait) wait--; else if (unsaved) save();
    return fresh;
  }
  // If it does not work it is tried again, but the player hears of it only the first time.
  var unsaved = false, told = false, wait = 0; // looks until it is stored again
  function save() {
    try {
      store();
      unsaved = told = false;
    } catch (e) {
      wait = 20;
      if (told) return;
      told = true;
      console.warn('unlocks:', e);
      show(gameWords.t('The browser could not store your saves: {0}. They will be gone when you leave the game. Export them to keep them.', e.message || e));
    }
  }
  setInterval(function () {
    try { look(); } catch (e) { console.warn('unlocks:', e); }
  }, 500);

  window.scenarioUnlocks = { reached: reached, feeling: feeling, look: look }; // for the browser's console
})();
