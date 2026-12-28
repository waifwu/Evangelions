// The page's own settings in the game's Options screen, and the game in Japanese or Spanish.
//
// The screen has the rows below from tools/options_rows.c. Both sides look into a box in the game's memory: the page
// writes which rows there are and what holds, the screen what was chosen (eva2_android/native/options.hpp does the same
// for the apps). The page (shell.html) loads this file, calls `rows` once and `frame` before each frame of the game.
(function () {
  'use strict';
  var I = window.gameControls && window.gameControls.inspect;
  if (!I) return;

  // In the order of ROWS in tools/options_rows.py. From `controls` on a row does something when it is chosen.
  var ROWS = ['language', 'size', 'sizeAuto', 'rate', 'full', 'sound', 'speed', 'controls', 'export', 'import', 'folder', 'update', 'title'];
  var BOX = 0x08801000, READY = 0x32415645, SHOWN = 4, VALUE = 8, TOLD = 0xc8, SAID = 0xcc, SIZE = 0x114;
  var LANGUAGES = 0x187648; // how many the language row has: two in the program, for the apps; the page has Spanish too
  var rows = {}, shown = 0, told = 0;

  var view = null; // of the game's memory, which gets another buffer when it grows
  function set(address, value) {
    if (!view || view.buffer !== HEAPU8.buffer) view = new DataView(HEAPU8.buffer);
    view.setUint32(Module._pspweb_ram() + (address & 0x1ffffff), value, true);
  }

  // First what was chosen, and only then what holds: until the page has answered, that is the new choice.
  function frame() {
    if (!shown || !I.attach()) return;
    if (I.word(BOX) !== READY) {
      for (var at = 0; at < SIZE; at += 4) set(BOX + at, 0);
      set(BOX + SHOWN, shown);
      set(I.program + LANGUAGES, 3);
      told = 0;
    }
    var now = I.word(BOX + TOLD);
    if (now - told > 8) told = now - 8;
    for (; told !== now; told++) {
      var said = BOX + SAID + (told & 7) * 8, row = rows[ROWS[I.int(said)]];
      if (row && row.choose) row.choose(I.int(said + 4));
    }
    ROWS.forEach(function (name, n) { if (rows[name]) set(BOX + VALUE + n * 4, rows[name].value ? rows[name].value() : 0); });
    set(BOX, READY);
  }

  // ---- The program in another language ----

  // It lies beside the page with a list of the disc's files, in which a line "J <path>" names each that has another one
  // under japanese/ or spanish/ (tools/japanese.py, tools/spanish_disc.py). host/main.cpp starts it if it finds the two; the
  // streaming of the disc asks Module.pspRemap where a file is. Resolves once all is there.
  var PROGRAMS = { ja: ['EBOOT.JA.BIN', 'japanese.manifest', 'japanese/'], es: ['EBOOT.ES.BIN', 'spanish.manifest', 'spanish/'] };
  async function other(language) {
    var names = PROGRAMS[language].slice(0, 2), folder = PROGRAMS[language][2];
    Module.pspLanguage = language; // controls.js: how long the words behind the keys are
    var files = await Promise.all(names.map(async function (name) {
      var answer = await fetch(name, { cache: 'no-cache' });
      if (!answer.ok) throw new Error(name + ' ' + answer.status);
      return new Uint8Array(await answer.arrayBuffer());
    }));
    var own = new Set(new TextDecoder().decode(files[1]).split('\n').filter(function (line) { return line.startsWith('J '); })
      .map(function (line) { return 'disc/' + line.slice(2); }));
    if (!own.size) throw new Error(names[1]);
    Module.pspRemap = function (url) { return own.has(url) ? folder + url.slice(5) : url; };
    names.forEach(function (name, n) { FS.writeFile('/game/' + name, files[n]); });
  }

  window.gameOptions = {
    // name of a row -> { value: what holds now, a number of its list; choose: what to do with another }
    rows: function (all) {
      rows = all;
      shown = ROWS.reduce(function (bits, name, n) { return rows[name] ? bits | 1 << n : bits; }, 0);
    },
    frame: frame,
    // The game in another language: 'ja' or 'es'
    other: other,
    // Whether something would be lost by leaving: daily life, a battle or a minigame (PHASE in unlocks.js)
    playing: function () { return I.attach() && [2, 3, 5].indexOf(I.int(I.program + 0x2f9dfc)) >= 0; }
  };
})();
