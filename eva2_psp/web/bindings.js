// Which key or mouse button does what, and the Controls panel where that is changed.
//
// The title screen (index.html) and the game page (shell.html) both load this file. An input is the
// `code` of a key, Mouse0 to Mouse4 (left, middle, right and the two at the side), WheelUp or WheelDown.
// What the player changes is kept in the browser, apart from the saves.
(function () {
  'use strict';

  var STORE = 'eva2-controls', ROOM = 3; // inputs for one action
  var t = gameWords.t, join = gameWords.join, names = function (all) { return gameWords.list(all.map(function (action) { return action.name; })); };
  var WHEEL = /^Wheel/; // cannot be held down, and does not count as a press where a browser asks for one

  // id, name, inputs to begin with, what it does, and the inputs that cannot do it. The actions of `pointer`
  // belong to different places under the pointer, so one button may have them all; no others share.
  var COLUMNS = [
    [['Mouse', [
      ['choose', 'Choose / next line', ['Mouse0'], 'Picks what the pointer is on, such as a menu line or the small battle map. In a conversation it shows the next line.'],
      ['walk', 'Walk / steer', ['Mouse0'], 'Walks to the place you click. Hold it to steer.'],
      ['talk', 'Talk to someone', ['Mouse0'], 'Walks up to the person you click and opens what you can say or do.'],
      ['hurry', 'Hurry talk (hold)', ['Mouse0'], 'Runs through a conversation for as long as you hold it.', WHEEL],
      ['back', 'Back / actions', ['Mouse2', 'Mouse3'], 'Goes back. It opens the actions while you walk about, and the commands in battle.'],
      ['scrollUp', 'Scroll up', ['WheelUp'], 'Moves up a list.'],
      ['scrollDown', 'Scroll down', ['WheelDown'], 'Moves down a list.']
    ]], ['Move', [
      ['up', 'Up / forward', ['KeyW', 'ArrowUp'], 'Moves up in menus and walks up the picture. In battle it walks forward.', WHEEL],
      ['down', 'Down / back', ['KeyS', 'ArrowDown'], 'Moves down in menus and walks down the picture. In battle it walks back.', WHEEL],
      ['left', 'Left', ['KeyA', 'ArrowLeft'], 'Moves left in menus and walks left. In battle it turns left.', WHEEL],
      ['right', 'Right', ['KeyD', 'ArrowRight'], 'Moves right in menus and walks right. In battle it turns right.', WHEEL],
      ['slow', 'Walk slowly (hold)', ['ShiftLeft'], 'Hold it with a direction to walk instead of run.', WHEEL]
    ]]],
    [['Buttons', [
      ['confirm', '○ Confirm / act', ['Enter', 'Space', 'KeyX'], 'Chooses, and shows the next line of a conversation. It opens the actions while you walk about.'],
      ['cancel', '✕ Cancel', ['Backspace', 'KeyZ'], 'Goes back.'],
      ['escape', '✕ Cancel, or △', ['Escape', 'KeyB'], 'Goes back. Where nothing is open it opens the system menu instead.'],
      ['menu', '△ System menu', ['KeyV', 'Mouse1'], 'Opens Status, Relations and the rest of the menu. In battle it opens the large map.'],
      ['skip', 'Skip text (hold)', ['ControlLeft'], 'Runs through the text for as long as you hold it. It stops at a choice.', WHEEL],
      ['square', '□ Square', ['KeyC'], 'The □ button of the PSP.'],
      ['l', 'L trigger', ['KeyQ'], 'The left trigger of the PSP.'],
      ['r', 'R trigger', ['KeyE'], 'The right trigger of the PSP.'],
      ['start', 'Start', ['KeyP'], 'The START button of the PSP.'],
      ['select', 'Select', ['KeyO'], 'The SELECT button of the PSP.']
    ]], ['Page', [
      ['fullscreen', 'Fullscreen', ['KeyF'], 'Fills the screen with the game, and leaves fullscreen again.', /^(Wheel|Escape|Control)/],
      ['settings', 'Settings', ['KeyM'], 'Opens picture size, sound and copies of your saves.', /^(Wheel|Control)/]
    ]]]
  ];
  var HINT = t('Click a key to change it, or + to add one. Gamepads work too.');
  var POINTER = ['choose', 'walk', 'talk', 'hurry'];

  var actions = [], byId = {}, bound = {}, listeners = [];
  COLUMNS.forEach(function (column) {
    column.forEach(function (group) {
      group[1] = group[1].map(function (row) {
        var action = { id: row[0], name: t(row[1]), first: row[2], what: t(row[3]), not: row[4], pointer: POINTER.indexOf(row[0]) >= 0 };
        actions.push(action);
        return byId[action.id] = action;
      });
    });
  });

  // ---- The table ----

  // These pairs do the same and count as one key.
  var TWINS = { NumpadEnter: 'Enter', ShiftRight: 'ShiftLeft', ControlRight: 'ControlLeft' };
  function plain(code) { return TWINS[code] || code; }
  function has(id, code) { return bound[id].indexOf(plain(code)) >= 0; }
  function keyOf(id, code) { return has(id, code) ? code : bound[id][0] || ''; }
  function setFirst() { actions.forEach(function (action) { bound[action.id] = action.first.slice(); }); }
  function changed() {
    return actions.some(function (action) { return bound[action.id].join() !== action.first.join(); });
  }
  function load() {
    var kept = null;
    setFirst();
    try { kept = JSON.parse(localStorage.getItem(STORE)); } catch (e) {}
    if (kept) actions.forEach(function (action) {
      if (!Array.isArray(kept[action.id])) return;
      bound[action.id] = kept[action.id].filter(function (code, n, all) {
        return /^[A-Z][A-Za-z0-9]{0,30}$/.test(code) && all.indexOf(code) === n;
      }).slice(0, ROOM);
    });
    // B came to Esc later. A table from before gets it too, unless its player changed that line or uses B for something.
    if (kept && !kept.withB && bound.escape.join() === 'Escape' && !actions.some(function (action) { return has(action.id, 'KeyB'); }))
      bound.escape.push('KeyB');
  }
  function tell() { listeners.forEach(function (work) { work(); }); }
  function keep() {
    try {
      if (changed()) localStorage.setItem(STORE, JSON.stringify(Object.assign({ withB: true }, bound)));
      else localStorage.removeItem(STORE);
    } catch (e) {}
    tell();
  }
  function clash(a, b) { return a !== b && !(a.pointer && b.pointer); }

  // Gives an action an input. Whatever had that input gets the one it replaces, if that is free then.
  // Returns those others as [{ action, now }], where now is '' if the input was only taken away.
  function assign(id, slot, code) {
    var mine = bound[id], old = mine[slot] || '', twin = mine.indexOf(code), moved = [];
    if (twin >= 0) {
      if (!old || twin === slot) return moved;
      mine[twin] = old;
    }
    mine[slot < mine.length ? slot : mine.length] = code;
    actions.forEach(function (other) {
      var theirs = bound[other.id], at = theirs.indexOf(code);
      if (at < 0 || !clash(other, byId[id])) return;
      var free = old && !(other.not && other.not.test(old)) && theirs.indexOf(old) < 0 && !actions.some(function (third) {
        return clash(third, other) && bound[third.id].indexOf(old) >= 0;
      });
      if (free) theirs[at] = old; else theirs.splice(at, 1);
      moved.push({ action: other, now: free ? old : '' });
    });
    keep();
    return moved;
  }

  // ---- What an input is called ----

  var NAMES = {
    Mouse0: 'Left click', Mouse1: 'Middle click', Mouse2: 'Right click', Mouse3: 'Side back', Mouse4: 'Side forward',
    WheelUp: 'Wheel up', WheelDown: 'Wheel down', Escape: 'Esc', ShiftLeft: 'Shift', ControlLeft: 'Ctrl', PageUp: 'Page up', PageDown: 'Page down',
    ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Backquote: '`', Minus: '-', Equal: '=', BracketLeft: '[',
    BracketRight: ']', Backslash: '\\', Semicolon: ';', Quote: "'", Comma: ',', Period: '.', Slash: '/', IntlBackslash: '<',
    NumpadAdd: 'Num +', NumpadSubtract: 'Num -', NumpadMultiply: 'Num *', NumpadDivide: 'Num /', NumpadDecimal: 'Num .'
  };
  var SPOKEN = { ArrowUp: 'Up arrow', ArrowDown: 'Down arrow', ArrowLeft: 'Left arrow', ArrowRight: 'Right arrow' };
  // What is printed on the keys, where the browser tells: KeyW is Z on a French keyboard.
  var layout = null;
  if (navigator.keyboard && navigator.keyboard.getLayoutMap)
    navigator.keyboard.getLayoutMap().then(function (map) { layout = map; tell(); }, function () {});
  function named(code) {
    return NAMES[code] || code.replace(/^(Key|Digit)(?=.$)/, '').replace(/^Numpad/, 'Num ').replace(/([a-z])(?=[A-Z])/g, '$1 ');
  }
  function label(code) {
    var printed = layout && layout.get(code);
    return printed ? printed.toUpperCase() : t(named(code));
  }

  // The same in plain letters, for the texts of the game: "O umlaut" for the key with Ö. A French 2 has É on it as well.
  var MARKS = { '\u0300': 'grave', '\u0301': 'acute', '\u0302': 'hat', '\u0303': 'tilde', '\u0308': 'umlaut', '\u030a': 'ring', '\u030c': 'caron',
    '\u0327': 'cedilla' };
  var SIGNS = { '\u00b2': 'Squared', '\u00b4': 'Acute', '\u00a8': 'Umlaut', '\u00a7': 'Section', '\u00b0': 'Degree', '\u00c6': 'AE', '\u0152': 'OE', '\u00d8': 'O slash',
    '\u00a1': 'Inverted !', '\u00bf': 'Inverted ?', '\u00ba': 'Ordinal', '\u00ab': 'Guillemet', '\u00bd': 'Half', '\\': 'Backslash', '~': 'Tilde' }; // the game's font has a yen sign and a line above in these two places
  function plainName(code) {
    var printed = layout && layout.get(code), name = printed ? printed.toUpperCase() : named(code), parts = name.normalize('NFD');
    if (/^[ -~]+$/.test(name)) return SIGNS[name] || name;
    if (/^Digit/.test(code)) return named(code);
    if (gameWords.spanish && /^[ÁÉÍÓÚÑ¿¡]$/.test(name)) return name;
    if (/^[A-Z].$/.test(parts) && MARKS[parts[1]]) return parts[0] + ' ' + MARKS[parts[1]];
    return SIGNS[name] || named(code);
  }

  // ---- The panel ----

  // Keys that the browser or the system does not hand over.
  var KEPT = /^(CapsLock|Fn|FnLock|ContextMenu|F5|F11|F12|(Alt|Meta|OS)(Left|Right))$/;

  // Fills .keys of a dialog with the actions, and its row of buttons with what explains and answers.
  function panel(dialog) {
    var list = dialog.querySelector('.keys'), foot = dialog.querySelector('.panel-actions'), close = foot.querySelector('button');
    var waiting = null; // { id, slot } while the next press is taken as the new input
    var undo = null, shown = null, timer = 0, swallow = false, released = '';

    function make(tag, name, text) {
      var el = document.createElement(tag);
      if (name) el.className = name;
      if (text) el.textContent = text;
      return el;
    }
    function button(text, work) {
      var el = make('button', '', text);
      el.type = 'button';
      el.addEventListener('click', work);
      return el;
    }
    var box = make('div', 'info'), about = box.appendChild(make('p')), said = box.appendChild(make('p'));
    said.setAttribute('role', 'status');
    var reset = button(t('Defaults'), function () {
      if (undo) { bound = undo; undo = null; keep(); say(t('Your own controls are back.')); return; }
      undo = bound; bound = {};
      setFirst();
      keep();
      say(t('All controls are back to how they began.'));
    });
    var remove = button(t('Remove'), function () {
      var gone = bound[waiting.id].splice(waiting.slot, 1)[0], action = byId[waiting.id];
      undo = null;
      stop();
      keep();
      say(join([t('{0} no longer works for {1}.', label(gone), action.name), without([action])]));
    });
    var leave = button(t('Cancel'), function () { stop(); say(''); });
    remove.classList.add('answer');
    leave.classList.add('answer');
    foot.prepend(box, reset, remove, leave);

    function explain() {
      about.textContent = shown ? shown.what : HINT;
      about.hidden = !!said.textContent;
      said.hidden = !said.textContent;
    }
    // A message stays for a while, the question until it is answered.
    function say(text) {
      clearTimeout(timer);
      said.hidden = false; // a screen reader reads only what changes in plain sight
      said.textContent = text;
      if (text && !waiting) timer = setTimeout(say, 6000, '');
      explain();
    }
    function without(all) {
      var none = all.filter(function (action) { return !bound[action.id].length; });
      return none.length ? t('Nothing is set for {0} now.', names(none)) : '';
    }

    function draw() {
      var focus = document.activeElement, at = focus && focus.dataset ? focus.dataset : {};
      var scroll = list.scrollTop;
      list.replaceChildren.apply(list, COLUMNS.map(function (column) {
        var side = make('div', 'side');
        column.forEach(function (group) {
          var frame = side.appendChild(make('section', 'group'));
          frame.appendChild(make('h3', '', t(group[0])));
          group[1].forEach(function (action) { frame.appendChild(line(action)); });
        });
        return side;
      }));
      list.scrollTop = scroll;
      var again = at.action && list.querySelector('[data-action=' + at.action + '][data-slot="' + at.slot + '"]');
      if (again) again.focus({ preventScroll: true });
      reset.textContent = t(undo ? 'Undo' : 'Defaults');
      reset.disabled = !undo && !changed();
      reset.hidden = close.hidden = !!waiting;
      leave.hidden = !waiting;
      remove.hidden = !waiting || waiting.slot >= bound[waiting.id].length;
    }
    function line(action) {
      var row = make('div', 'line'), keys = make('span', 'set'), codes = bound[action.id];
      row.dataset.id = action.id;
      row.appendChild(make('span', 'name', action.name));
      row.appendChild(keys);
      for (var slot = 0; slot <= codes.length && slot < ROOM; slot++) keys.appendChild(key(action, slot, codes[slot]));
      return row;
    }
    function key(action, slot, code) {
      var el = button(code ? label(code) : '+', function () { ask(action, slot); });
      el.className = code ? 'key' : 'key add';
      el.dataset.action = action.id;
      el.dataset.slot = slot;
      el.setAttribute('aria-label', code ? t('{0}: {1}. Change', action.name, SPOKEN[code] ? t(SPOKEN[code]) : label(code)) : t('Add a key for {0}', action.name));
      if (waiting && waiting.id === action.id && waiting.slot === slot) el.classList.add('waiting');
      return el;
    }

    function ask(action, slot) {
      waiting = { id: action.id, slot: slot };
      shown = action;
      window.addEventListener('keydown', onKey, true);
      window.addEventListener('pointerdown', onPointer, true);
      window.addEventListener('wheel', onWheel, { capture: true, passive: false });
      window.addEventListener('blur', leaveIt);
      draw();
      say(t('Press the new key or mouse button for {0}.', action.name));
    }
    function stop() {
      waiting = null;
      window.removeEventListener('keydown', onKey, true);
      window.removeEventListener('pointerdown', onPointer, true);
      window.removeEventListener('wheel', onWheel, true);
      window.removeEventListener('blur', leaveIt);
      draw();
    }
    function leaveIt() { if (waiting) { stop(); say(''); } }
    function take(code) {
      var action = byId[waiting.id];
      code = plain(code);
      if (action.not && action.not.test(code)) {
        say(t('{0} cannot do that. Press something else for {1}.', label(code), action.name));
        return;
      }
      var moved = assign(waiting.id, waiting.slot, code), text = [t('{0} is now {1}.', action.name, label(code))];
      undo = null;
      var swapped = moved.filter(function (one) { return one.now; }), lost = moved.filter(function (one) { return !one.now; });
      function who(all) { return names(all.map(function (one) { return one.action; })); }
      if (swapped.length) text.push(t(swapped.length > 1 ? '{0} have {1} instead.' : '{0} has {1} instead.', who(swapped), label(swapped[0].now)));
      if (lost.length) text.push(t('It no longer works for {0}.', who(lost)), without(lost.map(function (one) { return one.action; })));
      stop();
      say(join(text));
    }

    function eat(e) { e.preventDefault(); e.stopImmediatePropagation(); }
    function onKey(e) {
      if (e.key === 'Tab') return; // goes on to Remove and Cancel
      if (e.target.closest && e.target.closest('.answer') && /^(Enter|NumpadEnter|Space)$/.test(e.code)) return;
      if (e.repeat) { eat(e); return; } // the key that chose this line is still down
      if (KEPT.test(e.code) || !e.code) {
        eat(e);
        say(t('That key belongs to the browser. Press another one for {0}.', byId[waiting.id].name));
        return;
      }
      if ((e.ctrlKey && !/^Control/.test(e.code)) || e.metaKey || e.altKey) return; // a shortcut of the browser
      eat(e);
      released = e.code;
      take(e.code);
    }
    function onPointer(e) {
      if (e.target.closest && e.target.closest('.answer')) return;
      var r = dialog.getBoundingClientRect();
      var inside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
      if (!inside || e.pointerType === 'touch') { leaveIt(); return; }
      e.stopImmediatePropagation(); // not stopped altogether, or a side button would leave the page
      swallow = true;
      take('Mouse' + e.button);
    }
    var turned = 0;
    function onWheel(e) {
      eat(e);
      turned += e.deltaMode === 1 ? e.deltaY * 33 : e.deltaY;
      if (Math.abs(turned) < 40) return;
      var code = turned > 0 ? 'WheelDown' : 'WheelUp';
      turned = 0;
      take(code);
    }
    // The press that was taken as an input is not a click on what lies under it as well.
    dialog.addEventListener('pointerdown', function () { swallow = false; }, true);
    ['mousedown', 'mouseup', 'click', 'auxclick', 'contextmenu'].forEach(function (type) {
      dialog.addEventListener(type, function (e) {
        if (type === 'contextmenu' || e.button > 2) e.preventDefault();
        if (swallow) eat(e);
        if (type === 'click' || type === 'auxclick') swallow = false;
      }, true);
    });
    dialog.addEventListener('keyup', function (e) {
      if (e.code === released) e.preventDefault();
      released = '';
    }, true);
    dialog.addEventListener('cancel', function (e) { if (waiting) { e.preventDefault(); leaveIt(); } });
    dialog.addEventListener('close', function () { undo = shown = null; if (waiting) stop(); else draw(); say(''); });
    function show(e) {
      var row = e.target.closest && e.target.closest('.line');
      if (waiting || !row) return;
      shown = byId[row.dataset.id];
      explain();
    }
    list.addEventListener('pointerover', show);
    list.addEventListener('focusin', show);
    listeners.push(draw);
    draw();
    explain();
  }

  load();
  // The title screen stays open around the game, and the other way round: each sees what the other changed.
  window.addEventListener('storage', function (e) { if (e.key === STORE || e.key === null) { load(); tell(); } });

  window.gameBindings = {
    has: has, label: label, panel: panel,
    // The actions an input has, and every input with its action
    of: function (code) { return actions.filter(function (action) { return has(action.id, code); }).map(function (action) { return action.id; }); },
    each: function (work) {
      actions.forEach(function (action) {
        bound[action.id].forEach(function (code) {
          work(code, action.id);
          for (var twin in TWINS) if (TWINS[twin] === code) work(twin, action.id);
        });
      });
    },
    // The input that stands for an action in a text or picture: the one that was written for, or else the first it has
    // now; '' if it has none
    keyOf: keyOf,
    nameFor: function (id, code) { return label(keyOf(id, code)) || t('no key'); },
    // The notice in fullscreen, on the title screen and in the game. Without a key of the page it is the browser's own.
    sayExit: function (el) {
      var code = keyOf('fullscreen', 'KeyF'), key = document.createElement('b');
      key.textContent = code ? label(code) : 'Esc';
      if (gameWords.japanese) el.replaceChildren(key, code ? 'を押すとフルスクリーンを解除します' : 'を長押しするとフルスクリーンを解除します');
      else if (gameWords.spanish) el.replaceChildren(code ? 'Pulsa ' : 'Mantén pulsada ', key, ' para salir de pantalla completa');
      else el.replaceChildren(code ? 'Press ' : 'Hold ', key, ' to exit fullscreen');
    },
    // What an input is called in a text inside the game, which shows plain letters only. Twelve letters at most; the
    // longest name that fits in is WIDEST in tools/font_spacing.py. Its font has a letter in the place of some signs: ñ in
    // that of |, and in Spanish the accented ones in many more (tools/spanish_letters.py). Such a sign is shown in the
    // double width that Japanese text has, and a Spanish letter as itself; controls.js puts both in the game's code.
    spell: function (code) {
      if (!code) return '';
      var name = SPOKEN[code] || plainName(code);
      if ((gameWords.spanish ? /^[`^_{}|@#<>[\]=]$/ : /^\|$/).test(name)) return String.fromCharCode(name.charCodeAt(0) + 0xfee0);
      return name.slice(0, 12);
    },
    onchange: function (work) { listeners.push(work); }
  };
})();
