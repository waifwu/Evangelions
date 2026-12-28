// Mouse, keyboard and touch controls for the game.
//
// The game only knows a PSP pad. This script works out from the game's own memory which screen is
// waiting for the player, where its rows are and where its cursor stands, and then presses the pad
// buttons that take the cursor to the row under the mouse. Nothing in the program is changed.
// The buttons and the stick for touch screens are in touch.js; a finger on the picture itself comes here.
//
// Addresses are offsets in the program (EBOOT.BIN, loaded at 0x08804000), as in the Ghidra dump.
// The game runs its screens as cooperative tasks: each one that waits for the next frame has saved
// its registers, so the return address tells which loop it is in and the registers tell its state.
(function () {
  'use strict';

  var PROGRAM = 0x08804000;
  var UP = 0x10, RIGHT = 0x20, DOWN = 0x40, LEFT = 0x80, ARROWS = 0xf0;
  var CONFIRM = 0x2000, CANCEL = 0x4000, MENU = 0x1000, SQUARE = 0x8000, START = 0x8; // circle, cross, triangle, square and START
  // Not buttons of the pad. ESCAPE is for escape(), and the four of POINTER do something at the pointer.
  var PAD = 0xffff, ESCAPE = 0x10000, SLOW = 0x20000, BACK = 0x40000, SCROLL_UP = 0x80000, SCROLL_DOWN = 0x100000;
  var CHOOSE = 0x200000, WALK = 0x400000, TALK = 0x800000, HURRY = 0x1000000, POINTER = CHOOSE | WALK | TALK | HURRY;
  var SKIP = 0x2000000;
  var BITS = {
    up: UP, right: RIGHT, down: DOWN, left: LEFT, confirm: CONFIRM, cancel: CANCEL, escape: ESCAPE, menu: MENU,
    square: SQUARE, l: 0x100, r: 0x200, start: START, select: 0x1, slow: SLOW, back: BACK,
    scrollUp: SCROLL_UP, scrollDown: SCROLL_DOWN, choose: CHOOSE, walk: WALK, talk: TALK, hurry: HURRY,
    skip: SKIP
  };
  // What each key, mouse button and turn of the wheel stands for: bindings.js has the table, the player changes it.
  var KEYS = {};
  function readKeys() {
    for (var old in KEYS) delete KEYS[old];
    gameBindings.each(function (code, id) { if (BITS[id]) KEYS[code] |= BITS[id]; });
  }
  readKeys();
  gameBindings.onchange(readKeys);
  var WIDTH = 480, HEIGHT = 272;

  // ---- Reading the game's memory ----

  var base = 0, view = null;
  function attach() {
    if (!base) base = Module._pspweb_ram ? Module._pspweb_ram() >>> 0 : 0;
    if (!base) return false;
    if (!view || view.buffer !== HEAPU8.buffer) view = new DataView(HEAPU8.buffer);
    return true;
  }
  function at(address) { return base + (address & 0x1ffffff); }
  function word(address) { return view.getUint32(at(address), true); }
  function int(address) { return view.getInt32(at(address), true); }
  function half(address) { return view.getInt16(at(address), true); }
  function byte(address) { return view.getUint8(at(address)); }
  function float(address) { return view.getFloat32(at(address), true); }
  function setInt(address, value) { view.setInt32(at(address), value, true); }
  function isPointer(value) { return value >= 0x08800000 && value < 0x0a000000; }
  function follow(address) { var value = word(address); return isPointer(value) ? value : 0; } // 0 if it leads nowhere

  // ---- Key names in the game's texts and on its buttons ----

  // The program shows these in place of its pictures of circle, cross, square and triangle, and the pictures where
  // a name is empty (tools/key_names.py): for a button without a key, and for who plays with a gamepad or by touch.
  var NAMES = PROGRAM + 0x59060, MAGIC = 'KEY NAMES 1\0', NAME = 16;
  // What spell() gives besides plain letters, in the game's code: the letters of the Spanish game and signs of double width
  var CODES = { 'Á': '#', 'É': '<', 'Í': '>', 'Ó': '[', 'Ú': ']', 'Ñ': '=', '¿': '~', '¡': '\\',
    '｀': '\x81\x4d', '＾': '\x81\x4f', '＿': '\x81\x51', '｛': '\x81\x6f', '｝': '\x81\x70', '｜': '\x81\x62', '＠': '\x81\x97', '＃': '\x81\x94', '＜': '\x81\x83', '＞': '\x81\x84', '［': '\x81\x6d', '］': '\x81\x6e', '＝': '\x81\x81' };
  var pad = false, touched = false, namesNow = ''; // touched: with fingers, and not a gamepad
  function keysNow() { // for circle, cross, square and triangle
    var key = gameBindings.keyOf;
    if (pad) return ['', '', '', ''];
    return [key('confirm', 'Enter'), key('escape', 'Escape') || key('cancel', 'Backspace'), key('square', 'KeyC'), key('menu', 'KeyV')];
  }
  function putNames() {
    var list = keysNow().map(gameBindings.spell), all = list.join('\n');
    if (all === namesNow) return;
    for (var n = 0; n < MAGIC.length; n++) if (byte(NAMES + n) !== MAGIC.charCodeAt(n)) return; // not loaded yet
    list.forEach(function (name, k) {
      name = CODES[name] || name;
      for (var i = 0; i < NAME; i++) view.setUint8(at(NAMES + (k + 1) * NAME + i), i < NAME - 1 ? name.charCodeAt(i) || 0 : 0);
    });
    namesNow = all;
  }

  // The buttons of the pulse check are a picture. tools/pulse_buttons.py made it a sheet with room for names: circle,
  // cross and triangle for the left ends of the bars, and below them the same for the right ends. The renderer takes
  // that sheet from here, FINE times the game's size, or shows the game's own symbols if there is none: with a gamepad.
  // By touch the bars themselves are the buttons, and their ends say so.
  var SIGN = { w: 40, h: 16, room: 30 }, FINE = 8, FONT = 'px "Helvetica Neue", Arial, sans-serif', signsNow = '\n\n';
  function putSigns() {
    var keys = keysNow();
    if (keys[1] && gameBindings.has('escape', 'KeyB')) keys[1] = 'KeyB'; // in these seconds B is nearer to the hand than Esc
    var list = touched ? Array(3).fill(gameWords.t('Tap')) : [keys[0], keys[1], keys[3]].map(gameBindings.label), all = list.join('\n');
    if (all === signsNow || !Module._pspweb_page_picture) return;
    signsNow = all;
    if (!list.some(Boolean)) { Module._pspweb_page_picture(0, 0); return; }
    var sheet = document.createElement('canvas'), width = sheet.width = SIGN.w * list.length * FINE, height = sheet.height = SIGN.h * 2 * FINE;
    var pen = sheet.getContext('2d', { willReadFrequently: true });
    pen.scale(FINE, FINE);
    list.forEach(function (name, k) {
      drawSign(pen, name, k, k * SIGN.w, 0, false);
      drawSign(pen, name, k, k * SIGN.w, SIGN.h, true);
    });
    Module.pagePicture = pen.getImageData(0, 0, width, height).data;
    Module._pspweb_page_picture(width, height);
    Module.pagePicture = null;
  }
  // Buttons in front of a word that is a picture: "ITEMS" and "STATUS" on the Status pages, "TAKE", "BASKET", "PUT BACK"
  // and "SHELF" in the store. tools/label_keys.py gives their sheets the numbers. The renderer lays the key over the
  // button and moves the word (from .. to, of a piece w wide) behind it. `mid` is the middle of the word. In Spanish the
  // words are others: OBJETOS, ESTADO, TOMAR, CANASTA, DEVOLVER, ESTANTE (tools/spanish_menus.py); they end at `es`.
  var LABELS = [
    { sheet: 1, key: 0, x: 128, y: 88, w: 96, from: 19.5, to: 63, es: 85, mid: 10 },
    { sheet: 1, key: 0, x: 128, y: 108, w: 96, from: 20, to: 76.25, es: 78, mid: 9.5 },
    { sheet: 2, key: 0, x: 0, y: 24, w: 92, from: 21, to: 56.75, es: 67.75, mid: 10 },
    { sheet: 2, key: 3, x: 92, y: 24, w: 92, from: 21.75, to: 73, es: 79, mid: 10 },
    { sheet: 2, key: 0, x: 0, y: 48, w: 92, from: 20.75, to: 72, es: 72, mid: 8.5 },
    { sheet: 2, key: 3, x: 92, y: 48, w: 92, from: 23, to: 60, es: 79, mid: 8.5 }
  ], LABEL = { h: 20, fine: 4, left: 2.5, gap: 1.5 }, labelsNow = ['', '', '', ''];
  function putLabels() {
    var list = keysNow().map(gameBindings.label);
    if (!Module._pspweb_page_key || list.join('\n') === labelsNow.join('\n')) return;
    LABELS.forEach(function (l) {
      var name = list[l.key], fine = LABEL.fine;
      function put(wide) { Module._pspweb_page_key(l.sheet, l.x * fine, l.y * fine, l.w * fine, LABEL.h * fine, l.from * fine, wide); }
      if (name === labelsNow[l.key]) return;
      if (!name) { put(0); return; }
      var sheet = document.createElement('canvas'), pen = sheet.getContext('2d', { willReadFrequently: true });
      var text = setName(pen, name, l.w - ((Module.pspLanguage === 'es' ? l.es : l.to) - l.from) - LABEL.left - LABEL.gap - 6);
      var wide = sheet.width = Math.ceil(Math.max(l.from, LABEL.left + signWidth(text) + LABEL.gap) * fine);
      sheet.height = LABEL.h * fine;
      pen.scale(fine, fine);
      drawKey(pen, text, l.key, LABEL.left, l.mid - 7.5);
      Module.pagePicture = pen.getImageData(0, 0, wide, sheet.height).data;
      put(wide);
      Module.pagePicture = null;
    });
    labelsNow = list;
  }
  // A name in one line, or in two where its letters come out larger that way
  function setName(pen, name, room) {
    function fit(lines, most) {
      pen.font = 'bold ' + most + FONT;
      var widest = Math.max.apply(null, lines.map(function (line) { return pen.measureText(line).width; }));
      return { lines: lines, size: most * Math.min(1, room / widest), width: Math.min(widest, room) };
    }
    var one = fit([name], /^[←↑→↓]$/.test(name) ? 14 : 9.5), space = name.indexOf(' ');
    if (space < 0) return one;
    var two = fit([name.slice(0, space), name.slice(space + 1)], 6.8);
    return two.size > one.size ? two : one;
  }
  function signWidth(text) { return text ? Math.max(15, text.width + 6) : 15; }
  function drawSign(pen, name, k, x, y, right) {
    var text = name ? setName(pen, name, SIGN.room) : null;
    drawKey(pen, text, k, right ? x + SIGN.w - signWidth(text) - 0.5 : x + 0.5, y + 0.5);
  }
  // A key like the game's own round buttons: black, with light falling on it from the upper left
  function drawKey(pen, text, k, x, y) {
    var w = signWidth(text), h = 15;
    var light = pen.createLinearGradient(x, y, x + h * 0.6, y + h);
    light.addColorStop(0, '#b4b4b4');
    light.addColorStop(0.6, '#3c3c3c');
    light.addColorStop(1, '#141414');
    pen.fillStyle = light;
    pen.beginPath();
    pen.roundRect(x, y, w, h, text ? 3.5 : h / 2);
    pen.fill();
    pen.fillStyle = '#000';
    pen.beginPath();
    pen.roundRect(x + 1, y + 1, w - 2, h - 2, text ? 2.5 : h / 2);
    pen.fill();
    x += w / 2;
    y += h / 2;
    if (!text) { drawSymbol(pen, k, x, y); return; }
    pen.fillStyle = '#0f0'; // as in the game's texts
    pen.font = 'bold ' + text.size + FONT;
    pen.textAlign = 'center';
    text.lines.forEach(function (line, n) {
      // Capitals are 0.72 of the size high.
      pen.fillText(line, x, y + text.size * (0.36 + (n - (text.lines.length - 1) / 2) * 0.95));
    });
  }
  // Circle, cross or triangle, for a button without a key beside others that have one
  function drawSymbol(pen, k, x, y) {
    pen.strokeStyle = '#c8c8c8';
    pen.lineWidth = 1.2;
    pen.beginPath();
    if (k === 0) pen.arc(x, y, 4, 0, Math.PI * 2);
    else if (k === 1) { pen.moveTo(x - 3.5, y - 3.5); pen.lineTo(x + 3.5, y + 3.5); pen.moveTo(x + 3.5, y - 3.5); pen.lineTo(x - 3.5, y + 3.5); }
    else { pen.moveTo(x, y - 4.2); pen.lineTo(x + 4.4, y + 3); pen.lineTo(x - 4.4, y + 3); pen.closePath(); }
    pen.stroke();
  }

  // ---- Options > D-Pad Behavior ----

  // Its second choice makes the D-pad press circle, cross, square and triangle, and leaves the directions to the stick.
  // From here, though, arrows go out on the D-pad: every menu then took "down" for cross and closed, the options too.
  // So the choice only counts while a gamepad's own D-pad is in use. The game keeps it at CHOSEN, and in its saves,
  // where it stays; IN_USE is what the program asks when it reads the pad.
  var CHOSEN = PROGRAM + 0x3c8cd4, IN_USE = PROGRAM + 0x301f58, padArrows = false;
  function dpadChoice(fromPads, sent) {
    if (sent & ~fromPads & ARROWS) padArrows = false;
    else if (fromPads & ARROWS) padArrows = true;
    var use = padArrows && int(CHOSEN) === 1 ? 1 : 0;
    if (int(IN_USE) !== use) setInt(IN_USE, use);
  }

  var TASKS = PROGRAM + 0x306814, SLEEP = 0x6e4e8;
  function waitingTasks() {
    var found = [], task = word(TASKS);
    for (var n = 0; isPointer(task) && n < 64; n++, task = word(task + 0x6c)) {
      var sp = word(task + 32);
      if (!isPointer(sp)) continue;
      var pc = word(sp + 36) - PROGRAM, frame = sp + 96;
      if (pc === SLEEP) { pc = word(frame) - PROGRAM; frame += 16; }
      found.push({ pc: pc, registers: sp, frame: frame });
    }
    return found;
  }
  function saved(task, n) { return word(task.registers + n * 4); } // s0 to s7

  // ---- The camera ----

  // The picture is 512 x 448 units of which the middle 480 x 272 are shown.
  function camera() {
    var slot = word(PROGRAM + 0x30e0e0), object = isPointer(slot) ? word(slot) : 0;
    var extra = isPointer(object) ? word(object + 0xe4) : 0;
    if (!isPointer(extra)) return null;
    var m = [];
    for (var i = 0; i < 16; i++) m.push(float(extra + 0xb0 + i * 4));
    if (!m.some(Boolean)) return null;
    return { m: m, x: float(object + 0x80), y: float(object + 0x84), z: float(object + 0x88) };
  }
  function project(cam, p) {
    var m = cam.m, w = m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15];
    if (w <= 0.01) return null;
    return {
      x: WIDTH / 2 + 256 * (m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12]) / w,
      y: HEIGHT / 2 - 224 * (m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13]) / w
    };
  }
  // The point of the floor (at height y) under a point of the picture; null above the horizon.
  function floorPoint(cam, point, y) {
    var m = cam.m, nx = (point.x - WIDTH / 2) / 256, ny = (HEIGHT / 2 - point.y) / 224;
    var a = m[0] - nx * m[3], b = m[8] - nx * m[11], c = -(m[12] - nx * m[15]) - (m[4] - nx * m[7]) * y;
    var d = m[1] - ny * m[3], e = m[9] - ny * m[11], f = -(m[13] - ny * m[15]) - (m[5] - ny * m[7]) * y;
    var det = a * e - b * d;
    if (Math.abs(det) < 1e-9) return null;
    var p = { x: (c * e - b * f) / det, y: y, z: (a * f - c * d) / det };
    return m[3] * p.x + m[7] * p.y + m[11] * p.z + m[15] > 0.01 ? p : null;
  }
  // Where a place on the floor lies from another, seen along a heading: x to the right and y back,
  // as the stick has them.
  function bearing(heading, from, to) {
    var length = Math.hypot(heading.x, heading.z), dx = to.x - from.x, dz = to.z - from.z, distance = Math.hypot(dx, dz);
    if (length < 1e-4 || distance < 1e-4) return null;
    length *= distance;
    return { x: (dz * heading.x - dx * heading.z) / length, y: -(dx * heading.x + dz * heading.z) / length, distance: distance };
  }

  // ---- The screens ----
  // Each describes itself as it stands this frame:
  //   id       tells one open menu from the next
  //   rows     [{ index, x, y, w, h, off }] in picture units, the topmost first
  //   cursor   the row the game's cursor is on
  //   count    how many rows there are with those out of sight; first is the topmost, if that is not row 0
  //   place    moves the cursor at once, for menus that read it again every frame
  //   back, forward   buttons that move the cursor
  //   busy     true while the game would not take circle yet
  //   beside   another such list in the same picture, and across the button that goes to it
  //   stick    true where the stick steers someone or something
  //   walk     who that is and how they move: { camera, from, heading, near, run, reach, turns }
  //   people   who can be walked up to
  //   spots    [{ x, y, w, h, press }] places that stand for a button
  //   look     true for a list that is only read: a click on a row goes to it and no further
  //   text     true for words that a press moves on; each, where every line wants its own press
  //   press    what a click anywhere presses, if it is not circle
  //   menu     true where nothing is open and triangle opens the menu
  //   act      what the right button of the mouse presses, if it is not the one that goes back
  //   turns    true for pages that left and right turn, one for each person
  //   kind     which of the maps of a battle this is, or of the units, for touch.js
  //   hold     true where cross has to be down for longer than a tap
  //   skips    the button that Skip stands for, where it is not cross

  function hold(value, low, high) { return Math.max(low, Math.min(high, value)); }

  // The plain list (FUN_00010e6c), used by most menus.
  function listMenu(task) {
    var menu = saved(task, 3);
    if (!isPointer(menu)) return null;
    var bar = follow(PROGRAM + 0x2f6f10 + int(menu + 0x20) * 4);
    var style = follow(PROGRAM + 0x2f6ac0 + int(menu + 0x1c) * 4), text = style && follow(style);
    var font = int(PROGRAM + 0x2f3024) * 24;
    var count = int(menu + 0x16a4), shown = Math.min(count, int(menu + 0x16b0)), top = int(menu + 0x16b4), rows = [];
    // The menu has room for 360 rows.
    if (!bar || !text || count < 1 || count > 360 || top < 0 || top + shown > 360) return { id: menu, rows: [], cursor: 0 };
    var height = (int(PROGRAM + 0x2f2ffc + font) + int(PROGRAM + 0x2f3004 + font)) * float(text + 0xa4);
    for (var i = 0; i < shown; i++)
      rows.push({ index: top + i, x: int(menu), y: int(menu + 4) + i * height, w: int(bar + 0x14), h: height,
                  off: int(menu + 0x30 + (top + i) * 16) !== 0 });
    return {
      id: menu, rows: rows, cursor: top + int(menu + 0x16a8), count: count, back: UP, forward: DOWN, hover: true,
      place: function (index) { setInt(menu + 0x16a8, index - top); }
    };
  }

  // The turning list of plates (FUN_00175508 and the status screens): the cursor's plate is the
  // fourth of seven and the others move past it.
  var PLATES = [3, 2, 4, 1, 5, 0, 6];
  function plateMenu(list) {
    if (!isPointer(list)) return null;
    var cursor = int(list + 0x80), count = int(list + 0xac), items = word(list + 0xa4), rows = [];
    if (count < 0 || count > 400) return null;
    // Some lists have wide plates and some narrow ones; their picture has a margin of 15 in all.
    var sprite = follow(list + 0x44), picture = sprite && follow(sprite + 0xe4), surface = picture && follow(picture);
    var width = surface ? hold(half(surface + 0x144) - 15, 100, 260) : 157;
    PLATES.forEach(function (slot) {
      var index = cursor + slot - 3, plate = word(list + 0x10 + slot * 16);
      if (index < 0 || index >= count || !isPointer(plate)) return;
      rows.push({ index: index, x: float(plate + 0x30) - 15, y: float(plate + 0x34) - 4, w: width, h: 24,
                  off: isPointer(items) && !(word(items + index * 16 + 8) & 1) });
    });
    // The maps are such lists too. Triangle opens the menu there (FUN_000db478), and bit 1 of the
    // list's flags says that it takes no notice of cross.
    var triangle = word(list + 0x94) - PROGRAM, menu = triangle === 0xdb478 && (int(list + 0x88) & 2) !== 0;
    // In the convenience store it goes from the shelf to the basket, once there is something in it, and back
    // (FUN_000d792c, FUN_000d7d1c).
    var store = triangle === 0xd792c ? 'shelf' : triangle === 0xd7d1c ? 'basket' : '';
    var taken = store && int(PROGRAM + 0x352850 + int(PROGRAM + 0x3be400) * 0x1a50 + 0x1934) > 0;
    return { id: list, rows: rows, cursor: cursor, count: count, back: UP, forward: DOWN, menu: menu, store: store, taken: taken };
  }

  // SECRET INFO (FUN_000d2b10): subjects on the left, their levels on the right. Circle goes from the
  // left list to the right one and cross goes back. The levels come a moment after the subject.
  function secrets() {
    var subjects = plateMenu(word(PROGRAM + 0x32aea8)), levels = plateMenu(word(PROGRAM + 0x32aeac));
    var left = int(PROGRAM + 0x32aecc) !== 0, screen = left ? subjects : levels;
    if (!screen) return null;
    screen.busy = !levels;
    screen.one = 'secrets';
    if (!left && subjects) // only the chosen subject is still drawn
      subjects.rows = subjects.rows.filter(function (row) { return row.index === subjects.cursor; });
    screen.beside = left ? levels : subjects;
    screen.across = left ? CONFIRM : CANCEL;
    return screen;
  }

  // OPTIONS (FUN_0004a690): settings on the left and what each is set to on the right. Circle on a
  // setting turns the right list into its choices. The routine is ours (tools/options_rows.c) and leaves word of itself.
  var OPEN = 0x0880110c;
  function options() {
    var state = follow(OPEN);
    var settings = state && plateMenu(word(state + 0xc)), values = state && plateMenu(word(state + 0x10));
    if (!settings || !values) return null;
    settings.one = values.one = 'options';
    if (word(OPEN + 4)) { // a value stands for its setting
      settings.rows = settings.rows.concat(values.rows);
      return settings;
    }
    settings.rows = settings.rows.filter(function (row) { return row.index === settings.cursor; });
    values.beside = settings;
    values.across = CANCEL;
    return values;
  }

  // SELECT SCENARIO, LOAD DATA, OPTIONS on the title screen (FUN_00018d68).
  function titleMenu(task) {
    var rows = [];
    for (var i = 0; i < 4; i++) {
      var entry = PROGRAM + 0x1e6614 + i * 36;
      if (int(entry + 12)) rows.push({ index: i, x: int(entry) - 95, y: int(entry + 4) - 26, w: 190, h: 44 });
    }
    return { id: 'title', rows: rows, cursor: saved(task, 3), first: rows.length ? rows[0].index : 0,
             count: rows.length ? rows[rows.length - 1].index + 1 : 0, back: UP, forward: DOWN, hover: true };
  }
  // The scenarios (FUN_00017bf0): the cursor's plate stays put and the rest turn past it.
  function scenarioMenu() {
    var list = follow(PROGRAM + 0x2f7a18);
    if (!list) return null;
    var count = int(list), cursor = int(list + 4), rows = [];
    if (count < 0 || count > 400) return null;
    for (var i = 0; i < count; i++) {
      var sprite = word(PROGRAM + 0x2f4ffc + int(list + 0x48 + i * 16) * 12);
      if (isPointer(sprite) && Math.abs(i - cursor) < 3)
        rows.push({ index: i, x: float(sprite + 0x80), y: float(sprite + 0x84), w: 258, h: i === cursor ? 39 : 35 });
    }
    rows.sort(function (a, b) { return Math.abs(a.index - cursor) - Math.abs(b.index - cursor); });
    return { id: 'scenarios', rows: rows, cursor: cursor, count: count, back: UP, forward: DOWN };
  }

  // Who comes along to a battle (FUN_0010ec34): up to five plates and below them the one that ends the choice,
  // which the game counts as the sixth however many there are. Cross does nothing.
  function pilots(task) {
    var state = saved(task, 0), count = isPointer(state) ? int(state) : -1, rows = [];
    if (count < 0 || count > 5) return null;
    for (var i = 0; i < count; i++) rows.push({ index: i, x: 22, y: 23 + i * 44, w: 240, h: 40 });
    rows.push({ index: count, x: 22, y: 242, w: 240, h: 24 });
    return { id: 'pilots', rows: rows, cursor: Math.min(int(state + 0xc0), count), count: count + 1, back: UP, forward: DOWN, hover: true };
  }

  function person(id) {
    var at = PROGRAM + 0x352850 + id * 0x1a50;
    return { id: id, room: byte(at + 0x1955), x: float(at + 0x1a20), y: float(at + 0x1a24), z: float(at + 0x1a28) };
  }
  // Walking about: the player is free to move.
  function room() {
    var cam = camera(), me = person(int(PROGRAM + 0x3be400)), people = [];
    // The gauges along the top and bottom open the menu.
    var spots = [{ x: 0, y: 0, w: WIDTH, h: 20, press: MENU }, { x: 0, y: 246, w: WIDTH, h: 26, press: MENU }];
    if (!cam) return { id: 'room', stick: true, menu: true, act: CONFIRM };
    for (var id = 1; id <= 16; id++) { // 16 is Pen Pen
      var one = person(id);
      if (one.room !== me.room) continue;
      var feet = project(cam, one), head = project(cam, { x: one.x, y: one.y + (id === 16 ? 0.7 : 1.6), z: one.z });
      if (!feet || !head) continue;
      var half = Math.abs(feet.y - head.y) * 0.17 + 3;
      var box = { id: id, at: one, x: Math.min(feet.x, head.x) - half, y: head.y,
                  w: Math.abs(feet.x - head.x) + half * 2, h: feet.y - head.y };
      if (id === me.id) { box.press = CONFIRM; spots.push(box); } else people.push(box);
    }
    return {
      id: 'room' + me.room, stick: true, menu: true, act: CONFIRM, people: people, spots: spots,
      walk: { camera: cam, from: me, heading: { x: me.x - cam.x, z: me.z - cam.z }, near: 0.12, run: 0.8, reach: 1 }
    };
  }

  // Somebody on the way by themselves (FUN_000a320c). If it is the player, triangle opens the menu on the way, as long
  // as they are in a room of the map that is shown (FUN_000b1ac0). The game leaves out rooms 31 and 32.
  function onTheWay(task) {
    var me = person(int(PROGRAM + 0x3be400)), shown = int(PROGRAM + 0x319350);
    function map(room) { return word(PROGRAM + 0x23d0c8 + room * 40); } // its name
    if (saved(task, 1) !== me.id || me.room === 31 || me.room === 32 || shown < 0 || shown > 255) return null;
    if (!int(PROGRAM + 0x31763c) || int(PROGRAM + 0x30e3d4)) return null;
    var a = map(shown), b = map(me.room);
    if (!isPointer(a) || !isPointer(b)) return null;
    for (var i = 0; a !== b && i < 32; i++) {
      if (byte(a + i) !== byte(b + i)) return null;
      if (!byte(a + i)) break;
    }
    return { id: 'walking', menu: true };
  }

  // Battle. The map is drawn turned half round: what stands at x, z is drawn at -x, -z.
  var BATTLE = PROGRAM + 0x3e7300;
  function unitAt(unit) { return { x: -float(unit + 0x60), y: 0, z: -float(unit + 0x68) }; }
  function units(cam, but) {
    var found = [];
    for (var unit = word(BATTLE + 0x90), n = 0; isPointer(unit) && n < 64; n++, unit = word(unit)) {
      var at = unitAt(unit), place = unit === but ? null : project(cam, at);
      if (place) found.push({ id: unit, at: at, x: place.x - 18, y: place.y - 16, w: 36, h: 32 });
    }
    return found;
  }
  // The Eva on the move (FUN_00114724). The stick turns it left and right and drives it on and back.
  function battle() {
    var cam = camera(), eva = word(BATTLE + 0xb8);
    if (eva !== word(BATTLE + 0xb0)) return battleMap('orders'); // to the others
    if (!cam || !isPointer(eva)) return { id: 'battle', stick: true, act: CONFIRM };
    var from = unitAt(eva), place = project(cam, from), angle = int(eva + 0x70) * Math.PI / 32768;
    var spots = [{ x: 367, y: 46, w: 103, h: 176, press: MENU }]; // the small map opens the large one
    if (place) spots.push({ x: place.x - 24, y: place.y - 22, w: 48, h: 40, press: CONFIRM });
    return {
      id: 'battle', stick: true, act: CONFIRM, spots: spots, people: units(cam, eva),
      walk: { camera: cam, from: from, heading: { x: -Math.cos(angle), z: -Math.sin(angle) }, near: 0.2, run: 0, reach: 0.9, turns: true }
    };
  }
  // The line along the top of those maps: "Enter Details  Esc Exit  C To Eva  V To UN". Its letters are in memory with
  // their places, and the names of the keys are green, so each word begins with green letters. A button without a key
  // is drawn as the PSP's symbol; then the words cannot be told apart and nothing can be clicked, as with a gamepad.
  // The page draws the letters a little closer than the game puts them (layout_letters in host/ge_gl.cpp), for these
  // words 0.91 to 0.94 of the way; that is near enough, as each area ends in a gap between two words.
  var GREEN = 0x8000ff00, CLOSER = 0.93;
  function hints(presses) {
    var box = word(PROGRAM + 0x2f6800 + int(BATTLE + 0x138) * 4), text = isPointer(box) && follow(PROGRAM + 0x2f6ac0 + int(box + 16) * 4);
    text = text && word(text);
    var line = isPointer(text) && word(text + 0xe4), widths = isPointer(line) && word(line + 0x38);
    if (!isPointer(widths)) return undefined;
    var scale = float(text + 0xa0), left = float(text + 0x80) + (600 - half(widths)) / 2 * scale, spots = [], spot = null;
    for (var i = 0, green = false; i < half(line + 0x1a) && i < 110; i++) {
      var letter = line + 0x40 + i * 16, x = left + half(letter) * scale * CLOSER, was = green;
      green = word(letter + 8) === GREEN;
      if (green && !was) spots.push(spot = { x: x - 2, y: 0, w: 0, h: 21, press: presses[spots.length] });
      if (spot) spot.w = x + 12 * scale - spot.x;
    }
    return spots.length === presses.length ? spots : undefined;
  }
  // The large map (FUN_0011cae0) and the choice of units before a battle (FUN_00110eb4): the stick
  // moves a cursor that stays in the middle of the picture.
  function battleMap(kind) {
    var cam = camera(), cursor = word(BATTLE + 0xb8), spots, details, un;
    if (kind !== 'orders') { // what the line along the top says, and leaves out (FUN_00118348, FUN_001114bc)
      var thing = word(BATTLE + 0x15c);
      details = isPointer(thing) && (!!(byte(thing + 0xc) & 8) || half(thing + 4) === 0x16);
      un = int(BATTLE + 0xfc) !== 0;
      var plan = kind === 'units', first = !plan ? (details ? [CONFIRM, CANCEL] : [CANCEL]) : cursor === word(BATTLE + 0xac) ? [CONFIRM] : [CONFIRM, CANCEL];
      spots = hints(first.concat(un ? [SQUARE, MENU] : [SQUARE]));
    }
    if (!cam || !isPointer(cursor)) return { id: 'map', kind: kind, stick: true, spots: spots, details: details, un: un };
    return {
      id: 'map', kind: kind, stick: true, people: units(cam, cursor), spots: spots, details: details, un: un,
      walk: { camera: cam, from: unitAt(cursor), heading: { x: cam.m[3], z: cam.m[11] }, near: 0.1, run: 0, reach: 0.1 }
    };
  }

  // Two battles that are fought with circle, at the right moment. In parts of them the stick turns the Eva (FUN_0017d23c).
  function strike() { return { id: 'strike', stick: int(PROGRAM + 0x33c958) !== 0 }; }
  // Nothing but the stick is of use.
  function steering() { return { id: 'steering', stick: true }; }
  // An attack is shown, and cross skips it. Most look for cross held down over four frames (FUN_00153820).
  function attack() { return { id: 'attack' }; }
  function longAttack() { return { id: 'attack', hold: true }; }
  // One picture after another, up and down for the next; circle and cross both leave.
  function chart() { return { id: 'chart', back: UP, forward: DOWN, press: CANCEL }; }
  // A pause in a story scene. Cross ends it, unless the scene forbids that (FUN_0003c4b8).
  function wait() {
    var scene = follow(PROGRAM + 0x1ed77c), state = scene && follow(scene);
    return state && int(state + 0x54) ? { id: 'wait', text: true } : null;
  }

  // The status pages: an arrow on each side for the next person, and at the bottom what circle does.
  var PAGES = [{ x: 0, y: 32, w: 40, h: 34, press: LEFT }, { x: 440, y: 32, w: 40, h: 34, press: RIGHT },
               { x: 376, y: 222, w: 104, h: 24, press: CONFIRM }];

  // The timing check: three bars, each with a button of its own.
  var BARS = [{ x: 0, y: 86, w: WIDTH, h: 35, press: MENU }, { x: 0, y: 121, w: WIDTH, h: 35, press: CONFIRM },
              { x: 0, y: 156, w: WIDTH, h: 35, press: CANCEL }];

  // Loops of the program and what they show, the more particular first. [from, to) holds the
  // address the waiting loop goes on from. A loop that waits for the player and is missing here has no buttons in touch.
  var SCREENS = [
    [0x187f8, 0x18808, function () { return { id: 'start' }; }], // PRESS START: any button will do
    [0x18d68, 0x18e30, titleMenu],
    [0x17bf0, 0x17d1c, scenarioMenu],
    [0x10e6c, 0x113dc, listMenu],
    [0x175508, 0x175820, function (task) { return plateMenu(saved(task, 0)); }],
    [0xcef28, 0xcf060, function () { return { id: 'status', spots: PAGES, back: LEFT, forward: RIGHT, turns: true }; }],
    [0xd05c0, 0xd0898, function () {
      var list = plateMenu(word(PROGRAM + 0x32ac60)) || { id: 'items' };
      list.look = list.turns = true;
      list.one = 'items'; // the same for the next person
      list.spots = PAGES;
      return list;
    }],
    [0xd2b10, 0xd3258, secrets],
    [0x4a690, 0x4b118, options],
    [0x4cc3c, 0x4cf00, function (task) {
      var owner = saved(task, 2);
      return isPointer(owner) ? plateMenu(word(owner + 0x18)) : null;
    }],
    [0xfc28, 0xfd0c, function () { return { id: 'message', text: true, each: true }; }],
    [0xe85c8, 0xe877c, function () { return { id: 'feelings', text: true, each: true }; }],
    [0x2ad34, 0x2ada8, function () { return { id: 'text', text: true, each: true }; }],
    [0x2ad34, 0x3e088, function () { return { id: 'text', text: true }; }],
    [0x126a48, 0x126a94, function () { return { id: 'text', text: true }; }],
    // the tutorial's "△ button: Press it."
    [0x107f38, 0x107f50, function () { return { id: 'prompt', press: MENU }; }],
    // and its "○ button: Press it."
    [0x107f58, 0x107f70, function () { return { id: 'prompt' }; }],
    [0x55ab4, 0x55c80, function () { return { id: 'timing', spots: BARS }; }],
    [0x11cae0, 0x11cbe4, function () { return battleMap('large'); }],
    [0x110eb4, 0x1110c4, function () { return battleMap('units'); }],
    [0x10ec34, 0x10ed2c, pilots],
    [0x17f188, 0x17f330, strike],
    [0x17ff30, 0x1800cc, strike],
    [0x173f94, 0x174204, steering], // the chase after Jet Alone
    [0x123e7c, 0x123edc, steering], // a battle that takes no orders yet
    // where those with orders have been set up before a battle (FUN_00112f20)
    [0x112f20, 0x113038, function () { return battleMap('large'); }],
    // what is known of a unit: an Eva has a list of its attacks behind it
    [0x13f98c, 0x13fac8, function () { return { id: 'unit', kind: 'eva' }; }],
    [0x13f144, 0x13f670, function () { return { id: 'unit' }; }],
    [0x1400b0, 0x140588, function () { return { id: 'unit' }; }],
    // a pause in a battle until circle or cross
    [0x1537a4, 0x1537e0, function () { return { id: 'pause' }; }],
    [0x11288c, 0x112b08, function () { return { id: 'pause' }; }],
    [0x112c0c, 0x112dd0, function () { return { id: 'pause' }; }],
    // the title of a scenario before its credits
    [0x17243c, 0x1724e8, function () { return { id: 'pause' }; }],
    [0x12131c, 0x1214c8, attack],
    [0x140fdc, 0x1410a8, attack],
    [0x13a82c, 0x13a8d4, longAttack],
    [0x13a9a4, 0x13aaac, longAttack],
    [0x1345f0, 0x134740, longAttack],
    [0x181650, 0x181720, longAttack],
    // a page of the tutorials or of Secret Info: circle turns it, and closes the last one
    [0xd3790, 0xd3c78, function () { return { id: 'page' }; }],
    // the relations of one person, and what somebody thinks of each of the others
    [0xded9c, 0xdf128, chart],
    [0xf02e0, 0xf0600, chart],
    // the staff roll, which only START ends
    [0x171a04, 0x171b20, function () { return { id: 'credits', skips: START }; }],
    // the battle everybody knows, and two that have a loop of their own around it
    [0x114724, 0x114864, battle],
    [0x178498, 0x1785b0, battle],
    [0x179dc8, 0x179ea0, battle],
    [0xa9cb8, 0xa9d3c, room],
    // Last, as they may run beside something that the player can do: the way to somewhere, a line of a story scene that
    // goes on by itself or with circle, and its pauses
    [0xa320c, 0xa3380, onTheWay],
    [0x467dc, 0x46880, function () { return { id: 'text', text: true }; }],
    [0x46734, 0x467dc, wait]
  ];
  function currentScreen() {
    var tasks = waitingTasks();
    for (var i = 0; i < SCREENS.length; i++)
      for (var n = 0; n < tasks.length; n++)
        if (tasks[n].pc >= SCREENS[i][0] && tasks[n].pc < SCREENS[i][1]) {
          var screen = SCREENS[i][2](tasks[n]);
          if (screen) { screen.pc = tasks[n].pc; return screen; }
        }
    return { id: 'other' };
  }

  // ---- Pressing the pad ----
  // A press is held until the game has read it and the next one waits until the game has read the
  // release, so none is lost or repeated whatever speed the game runs at.

  var queue = [], pressing = null;
  function tap(button) { if (queue.length < 8) queue.push(button); }
  function stepPresses(padNow, screen) {
    if (!pressing) {
      if (!queue.length) return 0;
      if (menu ? !takes(screen, queue[0], padNow) : (padNow | owed) & queue[0]) {
        if (menu && ++waited > 75) { queue = []; waited = 0; }
        return 0;
      }
      pressing = { button: queue.shift(), frames: 0 };
      waited = 0;
    }
    if ((padNow & pressing.button) || ++pressing.frames > 30) { pressing = null; return 0; }
    return pressing.button;
  }

  // passed holds the buttons that are down although the game must not see it yet, as their press still waits in the queue
  // or was overtaken by another one.
  var passed = 0;
  // The game has the press. If the button is still down it stays so from here on, without a gap.
  function given(padNow) {
    if (pressing && padNow & pressing.button && !queue.length) passed &= ~pressing.button;
  }

  // A key is read once a frame and may be let go before the game has looked, so each strike is held
  // until it has. One more of the same button before that waits, or the two would be one.
  var owed = 0, owedFrames = 0;
  function strikes(strokes, padNow, screen) {
    owed &= ~padNow;
    var ahead = queue.reduce(function (all, button) { return all | button; }, padNow | owed | (pressing ? pressing.button : 0));
    strokes.forEach(function (button) {
      if (screen.stick && button & ARROWS) return; // there they push the stick, which answers at once
      if (button & ahead) { tap(button); passed |= button; } else { owed |= button; owedFrames = 0; }
      ahead |= button;
    });
    if (++owedFrames > 30) owed = 0;
    return owed;
  }

  // ---- Presses that come too early ----
  // A menu does not take every press: a list of plates (FUN_00175508) none while it turns, some 12 frames, and no
  // direction while another button is still down; SECRET INFO no circle until the levels of a subject are there, some
  // 22 frames. On the PSP such a press is gone. Here the presses in a menu wait in the queue, in their order, until it
  // takes them. Where the moment counts, on the move and in talks they go to the game at once, as above.
  var AT_ONCE = /^(start|timing|strike|steering|attack|credits|prompt|walking|pause)$/;
  // menu is the one that is open or turning (one of several lists takes longer, 36 frames in OPTIONS), turned how many
  // frames it has been doing that, looking how many it has been
  // back, and waited those the first press in the queue has. leaning is where the stick is pushed.
  var menu = null, turned = 0, looking = 0, waited = 0, padsHeld = 0, leaning = 0;
  // In a menu, and where a press has to meet a moment (pulse checks, two battles), the page shows each picture as soon as it
  // is finished, not one refresh later. Between two looks of the game no known loop is waiting ('other'): it goes on then.
  var TIMED = /^(timing|strike)$/, timed = 0;
  function atOnce() { return !!menu || timed > 0; }
  var HALF = PROGRAM + 0x2f78e0; // not 0: the game takes two frames for each of its own (FUN_00015b48)
  function followMenu(screen, padNow) {
    if (screen.id !== 'other') timed = TIMED.test(screen.id) ? 30 : 0;
    else if (timed) timed--;
    if (screen.id === 'other') { // turning, or gone
      looking = 0;
      if (menu && ++turned > (menu.lists ? 60 : 30)) { menu = null; queue = []; }
      return;
    }
    var was = menu;
    turned = 0;
    looking++;
    menu = screen.stick || screen.text || AT_ONCE.test(screen.id) ? null : { id: screen.one || screen.id, lists: !!screen.one };
    // What was meant for one menu must not choose something in the next. A press that the game has read may have opened it.
    if (was && !(menu && menu.id === was.id)) {
      queue = []; waited = 0; looking = 1;
      if (pressing && !(padNow & pressing.button)) pressing = null;
    }
  }
  // Of the directions a list reads which are down, and counts one again once it has looked and seen no button at all.
  function takes(screen, button, padNow) {
    if (screen.id === 'other' || button & CONFIRM && screen.busy) return false;
    return button & ARROWS ? !(padNow & PAD) && looking > (int(HALF) ? 2 : 1) : !(padNow & button);
  }
  // Returns which of the buttons that are down the game gets to see.
  function early(held, strokes, padNow) {
    passed &= held;
    given(padNow); // and a list runs on as ever
    strokes.forEach(function (button) { tap(button); passed |= held; });
    return held & ~passed;
  }
  // The buttons struck since the last frame, one by one. Of those that came together without an order, the directions first.
  function inOrder(strokes, all) {
    var list = [], seen = 0;
    function add(bits) {
      [ARROWS, PAD & ~ARROWS].forEach(function (some) {
        for (var bit = 1; bit <= PAD; bit <<= 1) if (bits & some & bit) list.push(bit);
      });
      seen |= bits;
    }
    (strokes || []).forEach(function (bits) { add(bits & ESCAPE ? bits & ~ESCAPE | escapes : bits); });
    add(all & ~seen);
    return list;
  }
  // The directions a stick stands for in a menu
  function lean(x, y) {
    var far = Math.max(Math.abs(x), Math.abs(y));
    if (far < (leaning ? 0.35 : 0.5)) return 0;
    return Math.abs(x) > Math.abs(y) ? (x > 0 ? RIGHT : LEFT) : y > 0 ? DOWN : UP;
  }

  // What gamepads hold and have tapped, without what they have held since letGo(): that is in stale, and padsDown is all
  // they hold. A stick that is pushed is one more button there.
  var LEANS = 1 << 30, padsDown = 0, stale = 0;
  function fromPads(input) {
    padsDown = input.buttons | (Math.max(Math.abs(input.x), Math.abs(input.y)) >= 0.35 ? LEANS : 0);
    stale &= padsDown;
    var still = stale & LEANS;
    return { buttons: input.buttons & ~stale | input.tapped, x: still ? 0 : input.x, y: still ? 0 : input.y };
  }

  // A tap on Skip is over before the game has seen cross down for long enough.
  var lasting = 0;
  function last(screen, struck) {
    if (!screen.hold) lasting = 0; else if (struck & CANCEL) lasting = 12;
    return lasting && lasting-- ? CANCEL : 0;
  }

  // Esc goes back, and opens the menu where there is nothing to go back from. What it stands for is
  // settled when it goes down and kept until it is let go, or holding it would close the menu and
  // open it again.
  var escapes = CANCEL;
  function escape(input, screen) {
    if (input.struck & ESCAPE) escapes = screen.menu ? MENU : CANCEL;
    return {
      keys: input.keys & ESCAPE ? input.keys & ~ESCAPE | escapes : input.keys,
      struck: input.struck & ESCAPE ? input.struck & ~ESCAPE | escapes : input.struck
    };
  }

  // Circle and triangle each open a list in a room. Until tools/stop_walk.py the game read them for some nine frames
  // after walking stops but did nothing with them, so what opened nothing is pressed again until a list is open. That is
  // only a safety net now. A key still held by then counts as used up, or it would choose the first row of that list.
  var OPENERS = CONFIRM | MENU, heard = 0, quiet = 0, again = 0, spent = 0;
  function insist(screen, padNow, buttons, moving) {
    var read = padNow & OPENERS;
    spent &= buttons;
    if (moving || !screen.walk || !screen.walk.run) {
      if (again) {
        queue = queue.filter(function (button) { return !(button & OPENERS); });
        if (pressing && pressing.button & OPENERS) pressing = null;
      }
      heard = again = 0;
    } else if (read) {
      heard = read; quiet = 0;
      spent |= buttons & read;
    } else if (heard && ++quiet > (heard & MENU ? 8 : 2)) { // the menu takes longer to open
      if (++again < 5) tap(heard & MENU ? MENU : CONFIRM); else again = 0;
      heard = 0;
    }
    return buttons & ~spent;
  }

  // While the skip key is held the text runs on by itself, from the first line it meets to the next thing that
  // wants an answer. Between two lines no known loop is waiting ('other').
  var skipping = false;
  function runsOn(screen) { return !!screen.text || /^(other|pause|attack)$/.test(screen.id); }
  function skip(held, screen) {
    if (held && runsOn(screen)) return skipping = skipping || !!screen.text;
    // A press meant for the last line must not choose the first row of the list that came after it.
    if (skipping && screen.rows) { queue = []; pressing = null; }
    return skipping = false;
  }

  // ---- Taking the cursor to a row ----

  // A new press of up or down on the last row of a list goes round to the other end (tools/menu_cycle.py). So
  // the next press on the mouse's behalf waits until the game has read the release of the one before, when the
  // cursor is sure to have moved.
  function settled(padNow) { return !pressing && !queue.length && !(padNow & (UP | DOWN)); }

  var goal = null;
  function chase(screen, padNow) {
    if (!goal) return;
    if (screen.id !== goal.id || !screen.rows) { // a list that is turning waits elsewhere for a moment
      if (goal.across && !pressing && !queue.length) { tap(goal.across); goal.across = 0; }
      if (++goal.away > 45) goal = null;
      return;
    }
    goal.away = 0;
    if (!settled(padNow)) return;
    var distance = goal.index - screen.cursor;
    if (!distance) {
      if (goal.confirm && screen.busy && ++goal.tries < 60) return;
      if (goal.confirm) tap(CONFIRM);
      goal = null;
      return;
    }
    goal.tries = goal.cursor === screen.cursor ? goal.tries + 1 : 0;
    goal.cursor = screen.cursor;
    if (goal.tries > 10) { goal = null; return; }
    // The last step is a press, so that the game makes its own sound.
    if (screen.place && Math.abs(distance) > 1) screen.place(goal.index - Math.sign(distance));
    tap(distance > 0 ? screen.forward : screen.back);
  }
  function aim(screen, row, confirm) {
    goal = { id: screen.id, index: row.index, confirm: confirm, cursor: null, tries: 0, away: 0 };
  }

  // The wheel stops at the ends of a list.
  var rolls = 0, rolling = 0; // rows still to go, down if above 0; frames spent waiting for the list
  function roll(screen, padNow) {
    if (!rolls) return;
    if (!screen.rows) { // turning
      if (++rolling > 45) rolls = 0;
      return;
    }
    rolling = 0;
    if (!settled(padNow)) return;
    if (rolls > 0 ? screen.cursor >= screen.count - 1 : screen.cursor <= (screen.first || 0)) { rolls = 0; return; }
    tap(rolls > 0 ? screen.forward : screen.back);
    rolls -= Math.sign(rolls);
  }

  // ---- The mouse ----

  var canvas = null;
  // left is the press that may become a click or go on as steering, whatever button or key it came from.
  // down holds the buttons that are down and what they stand for.
  var mouse = { x: -1, y: -1, moved: false, left: null, clicks: [], wheel: 0, seen: -1e9, down: {}, struck: 0 };
  var walk = null;

  // How far a point is outside a box, 0 if it is in it.
  function outside(box, point) {
    return Math.hypot(Math.max(box.x - point.x, 0, point.x - box.x - box.w), Math.max(box.y - point.y, 0, point.y - box.y - box.h));
  }
  function inside(box, point) {
    return point.x >= box.x && point.x < box.x + box.w && point.y >= box.y && point.y < box.y + box.h;
  }
  // The box at a point. A finger (point.wide) may miss it by so much, and then the nearest one counts.
  function under(boxes, point) {
    if (!boxes) return null;
    var hit = boxes.find(function (box) { return inside(box, point); });
    if (hit || !point.wide) return hit;
    return boxes.reduce(function (best, box) {
      var off = outside(box, point);
      return off < point.wide && (!best || off < outside(best, point)) ? box : best;
    }, null);
  }
  function rowUnder(screen, point) { return under(screen.rows, point); }
  function personUnder(screen, point) { return under(screen.people, point); }
  // Most of these are large and lie beside something else that can be pressed, so a finger gets no more room.
  function spotUnder(screen, point) { return under(screen.spots, { x: point.x, y: point.y }); }

  function click(screen, point) {
    var can = point.can, spot = can & CHOOSE && spotUnder(screen, point);
    goal = walk = null;
    rolls = 0;
    if (can & BACK) { tap(screen.act || CANCEL); return; }
    if (spot) { tap(spot.press); return; }
    if (screen.rows) {
      if (!(can & CHOOSE)) return;
      var row = rowUnder(screen, point), other = !row && screen.beside && rowUnder(screen.beside, point);
      if (row) aim(screen, row, !screen.look);
      else if (other) {
        aim(screen.beside, other, screen.across === CONFIRM);
        goal.across = screen.across;
      }
      return;
    }
    if (!screen.walk) { if (can & CHOOSE) tap(screen.press || CONFIRM); return; }
    var one = can & TALK && personUnder(screen, point);
    var to = one ? one.at : can & WALK && floorPoint(screen.walk.camera, point, screen.walk.from.y);
    if (to) walk = { id: screen.id, to: to, person: one ? one.id : 0, best: Infinity, still: 0, steps: 0,
                    last: Infinity, aside: 0, angle: 0, tries: 0, idle: 0 };
  }

  // Straight on ends at the first desk in the way. Once a walk through a room gets no nearer it goes
  // aside for a moment, to one side and then the other, and gives up when none of that helps.
  var ASIDE = [45, -45, 90, -90];
  function around(stick) {
    if (stick.distance < walk.best - 0.1) { walk.best = stick.distance; walk.tries = walk.idle = 0; }
    else if (++walk.idle > 150) return null; // someone who keeps moving out of reach
    if (walk.aside) walk.aside--;
    else if (stick.distance < walk.last - 0.004) walk.still = 0;
    else if (++walk.still > 8) {
      if (walk.tries === ASIDE.length) return null;
      walk.angle = ASIDE[walk.tries++] * Math.PI / 180;
      walk.aside = 10;
      walk.still = 0;
    }
    walk.last = stick.distance;
    if (!walk.aside) return stick;
    var c = Math.cos(walk.angle), s = Math.sin(walk.angle);
    return { x: stick.x * c - stick.y * s, y: stick.x * s + stick.y * c, distance: stick.distance };
  }

  // Which way the stick goes this frame: toward the pointer while the button is held, or on to the
  // place that was clicked.
  function steer(screen) {
    var way = screen.walk, stick;
    if (mouse.left && mouse.left.steering) {
      var feet = project(way.camera, way.from);
      if (way.turns) { // the view turns along, so the picture itself is the guide
        if (!feet) return null;
        var dx = mouse.x - feet.x, dy = mouse.y - feet.y, length = Math.hypot(dx, dy);
        return length < 20 ? null : { x: dx / length, y: dy / length };
      }
      var to = floorPoint(way.camera, mouse, way.from.y);
      stick = to && bearing(way.heading, way.from, to);
      if (!to && feet) { // above the horizon
        var ax = mouse.x - feet.x, ay = mouse.y - feet.y, far = Math.hypot(ax, ay) || 1;
        stick = { x: ax / far, y: ay / far, distance: Infinity };
      }
      // Once there he sets out again only for a place twice as far off: the camera still comes after him, and with it
      // the place under the pointer moves on.
      mouse.left.there = !stick || stick.distance < way.near * (mouse.left.there ? 2 : 1);
      if (mouse.left.there) return null;
    } else {
      if (!walk) return null;
      if (walk.id !== screen.id) { walk = null; return null; }
      var near = way.near;
      if (walk.person) {
        var person = screen.people.find(function (p) { return p.id === walk.person; });
        if (!person) { walk = null; return null; }
        walk.to = person.at;
        near = way.reach;
      }
      stick = bearing(way.heading, way.from, walk.to);
      var there = !stick || stick.distance < near;
      // Someone within reach already still has to be faced, which takes a few steps toward them.
      if (there && stick && walk.person && way.run && walk.steps < 6) there = false;
      walk.steps++;
      if (!there && way.turns && stick.y > -0.94) { // more than 20 degrees off: turn first
        walk.still = 0;
        return { x: stick.x < 0 ? -1 : 1, y: 0 };
      }
      var distance = stick ? stick.distance : 0;
      if (!there && way.run) {
        stick = around(stick);
        there = !stick;
      } else if (!there) {
        if (distance < walk.best - 0.004) { walk.best = distance; walk.still = 0; }
        else if (++walk.still > 30) there = true; // something is in the way
      }
      if (there) {
        if (walk.person && distance < near * 2) tap(CONFIRM);
        walk = null;
        return null;
      }
    }
    var speed = stick.distance > way.run ? 1 : 0.65;
    return { x: stick.x * speed, y: stick.y * speed };
  }

  function onPicture(clientX, clientY) {
    var box = canvas.getBoundingClientRect();
    return { x: (clientX - box.left) * WIDTH / box.width, y: (clientY - box.top) * HEIGHT / box.height };
  }
  function pointerAt(event) {
    var at = onPicture(event.clientX, event.clientY);
    mouse.x = at.x;
    mouse.y = at.y;
    mouse.seen = performance.now();
  }
  // A press at the pointer and its end. by is the button, or 'key'.
  function press(bits, by) {
    mouse.seen = performance.now();
    if (bits & BACK) mouse.clicks.push({ can: BACK, x: mouse.x, y: mouse.y });
    if (bits & POINTER) mouse.left = { can: bits & POINTER, by: by, x: mouse.x, y: mouse.y, since: mouse.seen, done: false };
  }
  function release(by) {
    var left = mouse.left;
    if (!left || left.by !== by) return;
    if (!left.done) mouse.clicks.push(left);
    mouse.left = null;
  }
  // While one button is down the browser reports the others as moves, so each event is asked which are down.
  var BUTTONS = ['Mouse0', 'Mouse2', 'Mouse1', 'Mouse3', 'Mouse4']; // in the order of event.buttons
  function buttons(event) {
    BUTTONS.forEach(function (code, n) {
      var now = event.buttons >> n & 1;
      if (!now && code in mouse.down) { delete mouse.down[code]; release(code); }
      // A button that came down elsewhere and is dragged here is none of the game's.
      if (!now || code in mouse.down || event.button < 0 || 'Mouse' + event.button !== code) return;
      var bits = mouse.down[code] = KEYS[code] || 0;
      mouse.struck |= bits & ~(POINTER | BACK);
      press(bits, code);
    });
  }

  // ---- Fingers on the picture ----
  // touch.js hands over the fingers that land on neither a button nor the stick. What one does depends on the
  // screen it came down on:
  //   walk    a tap walks there or to the person, and a finger that stays steers, like the button of the mouse
  //   press   words, the pulse check and the like: it counts as it comes down, and hurries the text if it stays
  //   list    a tap chooses, up and down moves through the list, and to the sides turns the pages of Status
  //   scene   nothing is waiting: a tap is circle, and a stroke is one of the arrows. The relations are the
  //           same, but there the stroke pulls the next chart in, as in a list
  var fingers = {}, WIDE = 10, DRAG = 9;
  function finger(id, what, clientX, clientY) {
    var one = fingers[id], at = onPicture(clientX, clientY), now = performance.now();
    if (what === 'down') { fingers[id] = { x: at.x, y: at.y, from: at, since: now, trail: [] }; return; }
    if (!one) return;
    if (what === 'cancel') { one.gone = true; one.off = true; return; }
    one.x = at.x;
    one.y = at.y;
    one.trail.push({ y: at.y, time: now });
    if (what === 'up') one.gone = true;
  }
  function kindOf(screen) {
    if (screen.walk) return 'walk';
    if (screen.rows || screen.turns) return 'list';
    return screen.id === 'other' || screen.id === 'chart' ? 'scene' : 'press';
  }
  function tapAt(point) { return { can: CHOOSE | WALK | TALK, x: point.x, y: point.y, wide: WIDE }; }
  function beside(point) { return point.x < 0 || point.x >= WIDTH; } // in the black next to the picture
  function stepFingers(screen, now) {
    var any = false;
    for (var id in fingers) {
      var one = fingers[id], by = 'finger' + id;
      any = true;
      if (!one.kind) {
        one.kind = kindOf(screen);
        one.screen = screen.id;
        if (one.kind === 'list' && rolls) { rolls = 0; one.still = true; } // it only stops the list
        if (one.kind === 'press' || one.kind === 'scene' || (one.kind === 'walk' && !beside(one))) {
          if (one.kind === 'press') mouse.clicks.push(tapAt({ x: hold(one.x, 0, WIDTH - 1), y: one.y }));
          if (!mouse.left) { // only one finger at a time steers or hurries
            mouse.x = one.x;
            mouse.y = one.y;
            press(POINTER, by);
            mouse.left.finger = true;
            mouse.left.done = one.kind !== 'walk';
          }
        }
      }
      var owns = mouse.left && mouse.left.by === by;
      if (owns) { mouse.x = one.x; mouse.y = one.y; }
      if (one.kind === 'list') drag(screen, one, now);
      if (!one.gone) continue;
      if (one.kind === 'walk' && owns) {
        // Not on what has come up under the finger since
        if (!mouse.left.done && !one.off && one.screen === screen.id) mouse.clicks.push(tapAt(one.from));
        mouse.left.done = true;
      }
      if (one.kind === 'scene' && !one.off) stroke(screen, one, now);
      release(by);
      delete fingers[id];
    }
    return any;
  }
  function apart(rows) { // from one row to the next, in units of the picture
    var tops = rows.map(function (row) { return row.y; }).sort(function (a, b) { return a - b; });
    return tops.length < 2 ? 28 : hold((tops[tops.length - 1] - tops[0]) / (tops.length - 1), 14, 60);
  }
  function drag(screen, one, now) {
    var dx = one.x - one.from.x, dy = one.y - one.from.y, same = one.screen === screen.id;
    if (!one.way && Math.hypot(dx, dy) > DRAG) { one.way = Math.abs(dx) > Math.abs(dy) ? 'x' : 'y'; one.mark = one.from.y; }
    if (one.way === 'y' && same && screen.rows && screen.rows.length) {
      if (screen.hover && screen.rows.length >= screen.count - (screen.first || 0)) { // all in sight: the cursor goes along
        var row = under(screen.rows, { x: screen.rows[0].x + 1, y: one.y });
        if (row && !row.off && row.index !== screen.cursor && !goal) aim(screen, row, false);
      } else {
        one.step = apart(screen.rows);
        var steps = Math.trunc((one.mark - one.y) / one.step);
        if (steps) { one.mark -= steps * one.step; rollBy(steps); }
      }
    }
    if (!one.gone || one.off) return;
    if (!one.way) { if (!one.still && same) mouse.clicks.push(tapAt(one.from)); }
    else if (one.way === 'x') { if (screen.turns && Math.abs(dx) > 35) tap(dx < 0 ? RIGHT : LEFT); }
    else if (one.step && same) { // let go in full swing, the list runs on a little
      var start = one.trail.find(function (at) { return now - at.time < 100; });
      if (start && now > start.time) rollBy(Math.round((start.y - one.y) / Math.max(now - start.time, 30) * 160 / one.step));
    }
  }
  function rollBy(steps) {
    goal = null;
    rolls = hold((rolls * steps > 0 ? rolls : 0) + steps, -12, 12);
  }
  function stroke(screen, one, now) {
    var dx = one.x - one.from.x, dy = one.y - one.from.y;
    if (screen.id !== one.screen) return;
    if (Math.hypot(dx, dy) <= 30) { if (now - one.since < 600) tap(screen.press || CONFIRM); }
    else if (screen.forward) { if (Math.abs(dy) > Math.abs(dx)) tap(dy < 0 ? screen.forward : screen.back); }
    else tap(Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? RIGHT : LEFT) : dy > 0 ? DOWN : UP);
  }

  function letGo() {
    mouse.left = null; mouse.clicks = []; mouse.wheel = mouse.struck = 0; mouse.down = {};
    queue = []; pressing = goal = walk = menu = null; owed = passed = padsHeld = leaning = heard = spent = 0;
    stale = padsDown;
    rolls = rolling = waited = quiet = again = lasting = 0;
    skipping = false;
    fingers = {};
  }
  function start(element) {
    canvas = element;
    pad = touched = document.body.classList.contains('touch'); // the page finds that out after it has loaded this file
    canvas.addEventListener('pointermove', function (e) {
      if (e.pointerType === 'touch') return;
      pointerAt(e);
      buttons(e);
      mouse.moved = true;
    });
    canvas.addEventListener('pointerdown', function (e) {
      if (e.pointerType === 'touch') return;
      pointerAt(e);
      canvas.setPointerCapture(e.pointerId); // to hear of its end wherever that is
      buttons(e);
    });
    canvas.addEventListener('pointerup', function (e) {
      if (e.pointerType === 'touch') return;
      pointerAt(e);
      buttons(e);
    });
    canvas.addEventListener('pointercancel', function () { mouse.left = null; mouse.down = {}; });
    // The middle button would scroll the page, and the side buttons leave it.
    canvas.addEventListener('mousedown', function (e) { if (e.button) e.preventDefault(); });
    canvas.addEventListener('mouseup', function (e) { if (e.button > 2) e.preventDefault(); });
    canvas.addEventListener('auxclick', function (e) { e.preventDefault(); });
    canvas.addEventListener('wheel', function (e) {
      if (e.ctrlKey) return; // zooming the page
      e.preventDefault();
      pointerAt(e);
      var amount = e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
      // One notch of a wheel is one row; a trackpad sends many small amounts instead.
      mouse.wheel = Math.abs(amount) >= 50 ? Math.sign(amount) * 40 : mouse.wheel + amount;
    }, { passive: false });
  }

  function pointerShape(screen, now) {
    if (now - mouse.seen > 3000 && !mouse.left) return 'none';
    var hit = spotUnder(screen, mouse) || rowUnder(screen, mouse) || personUnder(screen, mouse) || screen.text ||
      (screen.beside && rowUnder(screen.beside, mouse));
    return hit ? 'pointer' : 'default';
  }

  // Called once a frame with what the keys that are down stand for and those struck since the last time
  // (the bits of KEYS), what gamepads hold and, where the page hears of it, what went down on them since the last time even
  // if it is up again, and in touch the same as from the keys for the buttons and the stick of touch.js. Returns what the
  // pad holds.
  var NOTHING = { keys: 0, struck: 0 };
  function frame(input) {
    var down = input.keys, struck = input.struck, touch = input.touch || NOTHING;
    if (Math.abs(mouse.wheel) >= 40) {
      struck |= KEYS[mouse.wheel > 0 ? 'WheelDown' : 'WheelUp'] || 0;
      mouse.wheel = 0;
    }
    if (struck & (POINTER | BACK)) press(struck, 'key');
    if (!(down & POINTER)) release('key');
    struck |= mouse.struck;
    mouse.struck = 0;
    for (var code in mouse.down) down |= mouse.down[code];
    var onPads = input.buttons | input.tapped;
    if (onPads || touch.used) { pad = true; touched = !onPads; } else if (down || struck) pad = touched = false;
    down |= touch.keys;
    struck |= touch.struck;

    var ready = canvas && attach(), screen = ready ? currentScreen() : { id: 'other' };
    var typed = escape({ keys: down, struck: struck }, screen);
    if (window.gameTouch && gameTouch.follow) gameTouch.follow(screen);
    if (ready) { putNames(); putSigns(); putLabels(); }
    if (!ready) return { buttons: onPads | (typed.keys | typed.struck) & PAD, x: input.x, y: input.y };
    var padNow = word(PROGRAM + 0x353e10) & 0xffff, now = performance.now();
    var sent = fromPads(input), keys, buttons = sent.buttons, x = sent.x, y = sent.y, hit = typed.struck & PAD;
    followMenu(screen, padNow);
    var pads = buttons & PAD & (int(CHOSEN) === 1 ? ~ARROWS : PAD); // the D-pad may stand for the other buttons (dpadChoice)
    leaning = lean(x, y);
    var strokes = inOrder(input.strokes, hit);
    var pushed = (menu ? pads | leaning : pads) & (~padsHeld | input.tapped & pads) & ~hit;
    strokes = strokes.concat(inOrder(null, pushed));
    if (menu) {
      owed = 0;
      keys = early(typed.keys & PAD | pads | leaning, strokes, padNow);
      hit |= pushed;
      buttons &= ~pads;
      x = y = 0;
    } else {
      passed &= (typed.keys | pads) & ~ARROWS; // whoever holds a direction walks on with it
      given(padNow);
      keys = strikes(strokes, padNow, screen) | typed.keys & PAD & ~passed;
      buttons &= ~passed;
    }
    padsHeld = pads & padsDown | leaning; // one that is up again can be tapped anew in the next frame

    if (keys || hit || buttons || x || y) { // the keys take over from the mouse
      goal = walk = null;
      rolls = 0;
      if (now - mouse.seen > 400) mouse.seen = -1e9;
    }
    // The arrows and WASD push the stick, which runs where the D-pad only walks. In a menu they are the
    // D-pad alone: a press comes from the queue without the stick, and the title counted the stick, which
    // followed while the key was still down, as a second press.
    var pushX = (keys & RIGHT ? 1 : 0) - (keys & LEFT ? 1 : 0), pushY = (keys & DOWN ? 1 : 0) - (keys & UP ? 1 : 0);
    if (!menu && (pushX || pushY)) {
      // Slowly, the stick goes as far on a diagonal as straight on, or two keys together would run.
      var push = down & SLOW && screen.walk && screen.walk.run ? 0.65 / Math.hypot(pushX, pushY) : 1;
      x = pushX * push; y = pushY * push;
    }
    buttons |= (screen.stick ? keys & ~ARROWS : keys) | last(screen, typed.struck);
    if (screen.skips && struck & SKIP) tap(screen.skips);

    stepFingers(screen, now);
    var left = mouse.left;
    if (left && !left.done) {
      if (!screen.walk || !(left.can & WALK)) { // a click counts from the press, except where holding the button walks
        left.done = true;
        if (!left.finger) mouse.clicks.push(left);
      } else if (now - left.since > (left.finger ? 280 : 200) || Math.hypot(mouse.x - left.x, mouse.y - left.y) > (left.finger ? 14 : 8)) {
        left.done = left.steering = true;
        walk = null;
      }
    }
    // Holding the button or the skip key through a conversation hurries it along. Story scenes do that
    // while cross is held; the rest want a press for each line.
    if (left && left.can & HURRY && screen.text && (now - left.since > 600 || !(left.can & CHOOSE))) left.hurry = true;
    if (skip(down & SKIP, screen) || (left && left.hurry && runsOn(screen))) {
      if (!screen.each) buttons |= CANCEL;
      else if (!pressing && !queue.length) tap(CONFIRM);
    }
    while (mouse.clicks.length) click(screen, mouse.clicks.shift());
    if (struck & (SCROLL_UP | SCROLL_DOWN)) {
      var step = struck & SCROLL_DOWN ? 1 : -1;
      goal = null;
      if (screen.rows || rolls) rolls = hold((rolls * step > 0 ? rolls : 0) + step, -8, 8);
      else if (!screen.stick) tap(step > 0 ? screen.forward || DOWN : screen.back || UP);
    }
    if (mouse.moved) {
      mouse.moved = false;
      if (screen.hover && !(goal && goal.confirm)) {
        var row = rowUnder(screen, mouse);
        if (row && !row.off && row.index !== screen.cursor) aim(screen, row, false);
      }
    }
    roll(screen, padNow);
    chase(screen, padNow);
    if (screen.walk && !x && !y) {
      var stick = steer(screen);
      if (stick) { x = stick.x; y = stick.y; }
    }
    buttons = insist(screen, padNow, buttons, x || y);
    var shape = pointerShape(screen, now);
    if (canvas.style.cursor !== shape) canvas.style.cursor = shape;
    buttons |= stepPresses(padNow, screen);
    dpadChoice(sent.buttons, buttons);
    return { buttons: buttons, x: x, y: y, atOnce: atOnce() };
  }

  // The page (shell.html) calls these.
  window.gameControls = {
    keys: KEYS, bits: BITS, start: start, frame: frame, letGo: letGo, finger: finger,
    // Which bits answer the page's own list of saves
    confirm: CONFIRM, cancel: CANCEL | ESCAPE | BACK, up: UP | SCROLL_UP, down: DOWN | SCROLL_DOWN,
    title: gameWords.t('Neon Genesis Evangelion 2 · Master Edition'),
    panel: gameBindings.panel, // fills the Controls panel
    // What an input does on the page itself: 'fullscreen', 'settings' or nothing
    page: function (code) { return gameBindings.of(code).find(function (id) { return !BITS[id]; }); },
    // for looking into the game from the browser's console
    inspect: { attach: attach, tasks: waitingTasks, saved: saved, screen: currentScreen, camera: camera, project: project, floor: floorPoint,
               word: word, int: int, half: half, byte: byte, float: float, program: PROGRAM }
  };
})();
