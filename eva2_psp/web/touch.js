// Touch controls, for a phone or tablet held sideways, and the panel where they are set.
//
// The picture itself takes most touches: controls.js knows what is on the screen and gets every finger that
// lands on neither a button nor the stick. What lies over the picture is only what the screen at hand has a
// use for: the stick where somebody can walk, and one or two buttons in the corner, which on a long phone is
// the black beside the picture. The start page (start.html) loads this file for the panel alone.
(function () {
  'use strict';

  // ---- What the player has set ----

  var STORE = 'eva2-touch', t = gameWords.t;
  var CHOICES = {
    buttons: ['Buttons', [['smart', 'As needed'], ['all', 'Whole pad'], ['none', 'None']]],
    size: ['Size', [['0.85', 'Small'], ['1', 'Medium'], ['1.2', 'Large']]],
    strength: ['Visibility', [['0.4', 'Faint'], ['0.7', 'Medium'], ['1', 'Strong']]],
    side: ['Walk with', [['left', 'Left thumb'], ['right', 'Right thumb']]],
    buzz: ['Vibration', [['on', 'On'], ['off', 'Off']]]
  };
  var FIRST = { buttons: 'smart', size: '1', strength: '0.7', side: 'left', buzz: 'on' };
  var set = {}, listeners = [];
  function load() {
    var kept = null;
    try { kept = JSON.parse(localStorage.getItem(STORE)); } catch (e) {}
    for (var name in FIRST) {
      var known = kept && CHOICES[name][1].some(function (one) { return one[0] === kept[name]; });
      set[name] = known ? kept[name] : FIRST[name];
    }
  }
  function tell() { listeners.forEach(function (work) { work(); }); }
  function keep() {
    try { localStorage.setItem(STORE, JSON.stringify(set)); } catch (e) {}
    tell();
  }
  load();
  window.addEventListener('storage', function (e) { if (e.key === STORE || e.key === null) { load(); tell(); } });

  function make(tag, name, text) {
    var el = document.createElement(tag);
    if (name) el.className = name;
    if (text) el.textContent = text;
    return el;
  }

  // ---- The panel ----

  var HOW = [
    ['Choose', 'Tap it'],
    ['Next line', 'Tap anywhere'],
    ['Skip text', 'Hold Skip'],
    ['Walk', 'Drag on the left, or tap the floor'],
    ['Walk slowly', 'Drag only a little'],
    ['Talk to someone', 'Tap them'],
    ['Scroll a list', 'Drag it up or down'],
    ['Next person in Status', 'Swipe left or right'],
    ['Pulse check', 'Tap the bar']
  ];
  // The panel is a dialog like the one for the keys (bindings.js), or with a heading of its own a part of the page. more is an
  // extra button for it, if there is one.
  function panel(parent, more, heading) {
    var dialog = make(heading ? 'section' : 'dialog', 'panel'), title = make(heading ? 'h2' : 'h1', 'panel-title');
    var name = make('span', '', heading || t('Touch'));
    dialog.id = 'touch-panel';
    name.id = 'touch-title';
    dialog.setAttribute('aria-labelledby', name.id);
    title.append(name);
    var body = make('div', 'keys'), foot = make(heading ? 'div' : 'form', 'panel-actions');

    function group(heading) {
      var side = make('div', 'side'), frame = make('section', 'group');
      frame.append(make('h3', '', t(heading)));
      side.append(frame);
      body.append(side);
      return frame;
    }
    var how = group('How to play'), choices = group('On the screen'), walk;
    HOW.forEach(function (row) {
      var line = make('div', 'line'), does = make('span', 'does', t(row[1]));
      line.append(make('span', 'name', t(row[0])), does);
      how.append(line);
      if (row[0] === 'Walk') walk = does;
    });
    var lists = {};
    Object.keys(CHOICES).forEach(function (id) {
      if (id === 'buzz' && !navigator.vibrate) return; // iPhones have no vibration for pages
      var line = make('label', 'line'), list = lists[id] = make('select');
      CHOICES[id][1].forEach(function (one) { list.append(new Option(t(one[1]), one[0])); });
      list.addEventListener('change', function () { set[id] = list.value; keep(); });
      line.append(make('span', 'name', t(CHOICES[id][0])), list);
      choices.append(line);
    });
    if (more) {
      more.type = 'button';
      foot.append(more);
    }
    if (!heading) {
      var close = make('button', 'primary close', t('Close'));
      close.autofocus = true;
      foot.method = 'dialog';
      foot.append(close);
      dialog.setAttribute('closedby', 'any');
    }
    dialog.append(title, body, foot);
    parent.append(dialog);
    function show() {
      for (var id in lists) lists[id].value = set[id];
      walk.textContent = t('Drag on the ' + set.side + ', or tap the floor');
    }
    listeners.push(show);
    show();
    return dialog;
  }

  // ---- What lies over the picture ----

  var SIGNS = {
    confirm: '<circle cx="12" cy="12" r="8"/>',
    cancel: '<path d="M5 5 19 19M19 5 5 19"/>',
    menu: '<path d="M12 3.5 21 19.5H3Z"/>',
    square: '<path d="M4.5 4.5H19.5V19.5H4.5Z"/>',
    skip: '<path d="M4 5 12 12 4 19ZM13 5 21 12 13 19Z"/>'
  };
  var WORDS = { l: 'L', r: 'R', select: 'Select', start: 'Start' };
  var ARROWS = ['up', 'right', 'down', 'left'];

  // Which buttons a screen of controls.js has a use for, and what they do there.
  function uses(screen) {
    switch (screen.id) {
      case 'timing': return { whole: true };   // its bars are the buttons
      case 'start': return { confirm: 'Start' };
      case 'prompt': return screen.press ? { menu: 'Press' } : { confirm: 'Press' }; // the tutorial asks for triangle or circle
      case 'strike': return screen.stick ? { stick: true, confirm: 'Press' } : { confirm: 'Press' };
      case 'steering': return { stick: true };
      case 'title': case 'pilots': return { confirm: 'Select' };
      case 'walking': return { menu: 'Menu' };
      case 'wait': case 'credits': return { skip: 'Skip' };
      case 'page': return { confirm: 'Next', cancel: 'Back' }; // cross leaves it at every page
      case 'pause': return { confirm: 'Next' };
      case 'attack': return { cancel: 'Skip' };
      case 'unit': return screen.kind === 'eva' ? { confirm: 'Attacks', cancel: 'Back' } : { cancel: 'Back' };
      case 'chart': return { cancel: 'Back' };
      case 'battle': return { stick: true, confirm: 'Act', menu: 'Map' };
      case 'map':
        // The words of the large map and of the planning map before a battle are those along their top, and come and go
        // with them; "Make Plan" is wider than a button.
        var un = screen.un === false ? undefined : 'To UN';
        if (screen.kind === 'large')
          return { stick: true, confirm: screen.details === false ? undefined : 'Details', cancel: 'Exit', menu: un, square: 'To Eva' };
        if (screen.kind === 'units') return { stick: true, confirm: 'Plan', menu: un, square: 'To Eva' };
        return { stick: true, confirm: 'Select', cancel: 'Back', menu: 'To UN', square: 'To Eva' };
      case 'status': return { confirm: 'Items', cancel: 'Back' };
      case 'items': return { confirm: 'Status', cancel: 'Back' };
    }
    if (screen.text) return { confirm: 'Next', skip: 'Skip' };
    if (screen.stick) return { stick: true, confirm: 'Act', menu: 'Menu' };
    if (screen.menu) return { confirm: 'Go', menu: 'Menu' };
    if (screen.look) return { confirm: 'Status', cancel: 'Back' };
    // The words of the store's own picture, which leaves out the empty basket too; its "Put Back" is wider than a button.
    if (screen.store === 'shelf') return { confirm: 'Take', cancel: 'Back', menu: screen.taken ? 'Basket' : undefined };
    if (screen.store) return { confirm: 'Return', cancel: 'Back', menu: 'Shelf' };
    if (screen.rows) return { confirm: 'Select', cancel: 'Back' };
    return null; // not known, or nothing to do at the moment
  }

  // page: { canvas, outer, busy() } from shell.html. outer is the window that holds the frame the game runs in, and
  // busy() is true while a panel has the touches.
  function start(page) {
    var controls = window.gameControls, bits = controls.bits, canvas = page.canvas;
    var pad = make('div'), stick = pad.appendChild(make('div', 'stick')), knob = stick.appendChild(make('i'));
    var cross = pad.appendChild(make('div', 'cross')), buttons = {};
    pad.id = 'pad';
    pad.setAttribute('aria-hidden', 'true');
    stick.append(make('span', '', t('Move')));
    ARROWS.forEach(function (way) { cross.append(make('i', way)); });
    Object.keys(SIGNS).concat(Object.keys(WORDS)).forEach(function (id) {
      var el = make('div', 'button ' + id);
      if (SIGNS[id]) el.innerHTML = '<svg viewBox="0 0 24 24">' + SIGNS[id] + '</svg>';
      el.append(make('span', '', WORDS[id]));
      pad.append(el);
      buttons[id] = { id: id, bit: bits[id], el: el, word: el.lastChild };
    });
    var turn = make('div', 'turn');
    turn.innerHTML = '<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="5" y="22" width="38" height="21" rx="3.5"/><path d="M9 15A17 17 0 0 1 36 12M36.5 4V12.5H28"/></svg>';
    turn.append(make('p', '', t('Turn your device sideways to play.')));
    document.body.append(pad, turn);
    var gear = document.querySelector('.settings-open');
    gear.innerHTML = '<svg viewBox="0 0 22 22" aria-hidden="true"><path d="M2 5H20M2 11H20M2 17H20"/></svg>';
    gear.setAttribute('aria-label', t('Settings'));
    // The page around the frame stays when the game is closed. What was put there goes with the game, or it would keep all of it.
    var left = new AbortController();
    window.addEventListener('pagehide', function (e) {
      if (e.persisted) return;
      left.abort();
      probe.remove();
    });
    // Browsers tell a frame nothing about the notch, so the page around it is asked.
    var probe = page.outer.document.body.appendChild(page.outer.document.createElement('div'));
    probe.style.cssText = 'position:fixed;visibility:hidden;pointer-events:none;' +
      'padding:0 env(safe-area-inset-right, 0px) 0 env(safe-area-inset-left, 0px)';

    // ---- Where everything is ----

    // The camera's cut-out, in the middle of one short side. An iPhone gives the same inset for both sides, so the way
    // it is turned tells which one it is. Opened from the Home Screen it says it is upright until it is turned for the
    // first time: then either side may be the one. The cut-out is about 9 less deep than the inset, and as long as
    // Apple makes it: the island 126, the older notch 210. Its ends are round. (On a phone held upright the page around
    // turns this one and keeps it off the camera itself: start.css.)
    var ROUND = 19;
    function cutout() {
      var style = page.outer.getComputedStyle(probe), left = parseFloat(style.paddingLeft) || 0, right = parseFloat(style.paddingRight) || 0;
      var screen = page.outer.screen, deep = Math.max(left, right), turned = screen.orientation ? screen.orientation.angle : page.outer.orientation;
      return {
        inset: deep,
        deep: left === right ? deep - 9 : deep,
        half: left !== right ? 40 : deep > 55 ? 63 : 105,
        side: !deep ? 'none' : left !== right ? (left > right ? 'left' : 'right') : { 90: 'left', 270: 'right', '-90': 'right' }[turned] || 'either',
        middle: innerHeight - Math.min(screen.width, screen.height) / 2 // the browser's bars are above the page
      };
    }

    // The picture is as large as the page allows, in its middle. Where the black around it has no room for the buttons it
    // makes some: on a phone of the older shape, 16:9, it goes to the side and is about a tenth smaller, so that there is
    // one strip for the buttons and the settings; a tablet has the black already and gets all of it below the picture.
    // The whole pad is too large for that, and there and without buttons only the settings get their room.
    var SHAPE = 480 / 272, ROW = 64, frame = canvas.parentElement, main = canvas.closest('main'), gearAt = '';
    function picture(button) {
      var wide = innerWidth, high = innerHeight, w = Math.min(wide, high * SHAPE), over = high - w / SHAPE;
      var smart = set.buttons === 'smart', need = smart ? button + 14 : 52, side = smart && set.side !== 'right' ? 'right' : 'left';
      var style = { width: '', marginLeft: '', marginRight: '' }, up = '';
      gearAt = 'left';
      if (awake && !upright.matches && document.body.classList.contains('touch') && (wide - w) / 2 < need && over / 2 < (smart ? ROW : 37)) {
        var beside = Math.min(wide - need, high * SHAPE), below = Math.min(wide, (high - ROW) * SHAPE);
        if (below > beside) {
          w = below;
          up = smart ? 'flex-start' : 'flex-end';
          if (smart) gearAt = 'below';
        } else {
          w = beside;
          gearAt = side;
          style[side === 'right' ? 'marginRight' : 'marginLeft'] = Math.max(need, (wide - w) / 2) + 'px';
        }
        style.width = w + 'px';
      }
      for (var name in style) if (frame.style[name] !== style[name]) frame.style[name] = style[name];
      if (main.style.justifyContent !== up) main.style.justifyContent = up;
      return canvas.getBoundingClientRect();
    }

    var places = [], corner = [], reach = 0;
    function place() {
      var size = +set.size, high = innerHeight, notch = cutout();
      var button = Math.max(50, Math.min(76, high * 0.155)) * size;
      button = Math.min(button, (high - FOOT - 56) / 4 - GAP); // four of them below the button for the settings
      var box = picture(button), right = set.side !== 'right';
      // A tablet leaves black below the picture: the buttons stand in there, side by side, off the game's numbers.
      var below = high - box.bottom, row = below >= ROW - 1 && set.buttons !== 'all', foot = FOOT;
      if (row) { button = Math.min(button, below - 14); foot = (below - button) / 2; }
      var radius = Math.max(46, Math.min(78, high * 0.15)) * size;
      reach = radius;
      // In the middle of the black beside the picture where a button fits there, or else close to the edge. A round
      // button fits a round corner.
      var black = { left: Math.max(0, box.left), right: Math.max(0, innerWidth - box.right) };
      function edge(width, side) { return black[side] >= width + 8 ? (black[side] - width) / 2 : 10; }
      // The stick rests above the gauges along the lower edge of the picture, which are 26 of its 272 high.
      var rest = Math.max(14, below + box.height * 26 / 272 + 5);
      // How much further in something round has to go to be clear of the cut-out: x from its side, y from the top.
      function aside(side, x, y, r) {
        var past = Math.max(0, Math.abs(y - notch.middle) - notch.half + ROUND), room = ROUND + 2 + r;
        if ((side !== notch.side && notch.side !== 'either') || past >= room) return 0;
        return Math.max(0, notch.deep - ROUND + Math.sqrt(room * room - past * past) - x);
      }
      function put(name, value) { pad.style.setProperty(name, value + 'px'); }
      put('--button', button);
      put('--edge', edge(button, right ? 'right' : 'left'));
      put('--foot', foot);
      put('--gap', GAP);
      put('--reach', radius);
      put('--rest', rest);
      var beside = gearAt === 'right' ? 'right' : 'left';
      document.body.style.setProperty('--gear', edge(44, beside) + 'px');
      document.body.style.setProperty('--gear-foot', (below - 44) / 2 + 'px');
      document.body.dataset.gear = gearAt;
      document.body.classList.toggle('no-strip', gearAt !== 'below' && black[beside] < 44 && box.top < 37);
      var x = edge(button, right ? 'right' : 'left') + button / 2, y = high - foot - button / 2;
      var here = right ? 'right' : 'left', there = right ? 'left' : 'right';
      corner = [0, 1, 2, 3].map(function (nth) {
        var far = nth * (button + GAP), up = row ? y : y - far, more = row ? far : aside(here, x, up, button / 2), from = x + more;
        if (nth) put('--aside' + nth, more);
        return { x: right ? innerWidth - from : from, y: up, r: button / 2 };
      }).slice(0, 2);
      put('--aside-stick', aside(there, 14 + radius, high - rest - radius, radius));
      // The whole pad: the cross above the stick, and the four buttons, which keep their places to one another.
      var wide = button * 0.95, small = button * 0.43;
      put('--aside-cross', aside(there, 14 + wide, high - radius * 2 - rest - 10 - wide, wide));
      put('--aside-four', aside(here, 10 + small, high - foot - small * 2.96, small));
      put('--aside-skip', aside(here, 10 + small, 60 + small, small));
      document.body.style.setProperty('--inset', notch.inset + 'px');
      pad.style.setProperty('--strength', set.strength);
      pad.dataset.buttons = set.buttons;
      pad.classList.toggle('swapped', set.side === 'right');
      pad.classList.toggle('row', row);
      measure();
    }
    // Fingers are matched with the buttons by where they are, so that one can slide on to the next.
    function measure() {
      places = [];
      for (var id in buttons) {
        var box = buttons[id].el.getBoundingClientRect();
        if (box.width) places.push({ button: buttons[id], x: box.left + box.width / 2, y: box.top + box.height / 2, w: box.width / 2, h: box.height / 2 });
      }
    }
    var FOOT = 12, GAP = 10; // below the lowest button, and between two
    var ROOM = 9; // what a finger may miss a button by
    function buttonAt(x, y) {
      var best = null, nearest = Infinity;
      places.forEach(function (one) {
        var dx = Math.abs(x - one.x) - one.w, dy = Math.abs(y - one.y) - one.h, off = Math.hypot(x - one.x, y - one.y);
        if (dx < ROOM && dy < ROOM && off < nearest) { best = one.button; nearest = off; }
      });
      return best;
    }

    // ---- What is shown ----

    var shown = '', now = {}, lost = 0, known = {};
    function show(use) {
      now = use;
      var all = set.buttons === 'all', key = set.buttons + JSON.stringify(use);
      if (key === shown) return;
      shown = key;
      for (var f in fingers) if (fingers[f].kind === 'stick') { moveStick(fingers[f], fingers[f].at.x, fingers[f].at.y); sum(); }
      stick.hidden = set.buttons === 'none' || !(all || use.stick);
      cross.hidden = !all;
      for (var id in buttons) {
        var word = use[id];
        buttons[id].el.hidden = set.buttons === 'none' || !(all ? id !== 'skip' || word : word);
        if (SIGNS[id]) buttons[id].word.textContent = all && id !== 'skip' ? '' : word ? gameWords.button(word) : '';
      }
      measure();
    }
    // Between two screens there is a moment that belongs to neither. The buttons stay through it, and go when
    // it lasts: then a scene is playing. A finger on such a scene brings circle, cross and triangle.
    var WAIT = 600, STAY = 4000, called = -1e9, line = -1e9;
    function follow(screen) {
      var use = uses(screen), time = performance.now();
      // Next stays through a short pause in a scene, or it would blink from one line to the next.
      if (screen.id !== 'wait') line = time; else if (known.skip && time - line < WAIT) use = known;
      if (use) { known = use; lost = 0; called = -1e9; }
      else {
        lost = lost || time;
        if (time - lost > WAIT) known = time - called < STAY ? { stick: true, confirm: 'OK', cancel: 'Back', menu: 'Menu' } : {};
      }
      show(known);
    }
    // Only a finger that comes down once the scene is there asks for them. The tap that led to it does not.
    function call(finger) {
      var time = performance.now();
      if (finger.calls = finger.calls || (lost && time - lost > WAIT)) called = time;
    }
    // Where a button stood a moment ago a second tap may still come down. It is not for the picture, except where
    // the whole of it is one button.
    function vacant(x, y) {
      if (set.buttons !== 'smart' || now.skip || known.whole) return false;
      return corner.some(function (spot) { return near(spot, x, y, 0); });
    }

    // ---- The fingers ----

    var fingers = {}, held = 0, struck = 0, push = { x: 0, y: 0 }, used = false;
    function sum() {
      held = 0;
      for (var id in buttons) buttons[id].el.classList.remove('on');
      cross.dataset.on = '';
      for (var f in fingers) {
        var finger = fingers[f];
        held |= finger.bits || 0;
        if (finger.button) finger.button.el.classList.add('on');
        if (finger.kind === 'cross') cross.dataset.on = finger.ways;
      }
    }
    function buzz() { if (set.buzz === 'on' && navigator.vibrate) navigator.vibrate(8); }
    function onto(finger, button) { // a button keeps what it stood for when the finger came down
      if (finger.button === button) return;
      finger.button = button;
      finger.bits = button ? button.bit : 0;
      struck |= finger.bits;
      if (button) buzz();
    }

    // The stick stands where the thumb comes down, and comes along when the thumb goes further than it reaches.
    // The game knows two speeds in a room (walking from 50 of 127, running from 115), so there are two here.
    // In lists, most of which do not look at the stick, it is a cross: that is only so with the whole pad, where it is
    // there all the time.
    var SLACK = 10;
    function moveStick(finger, x, y) {
      var dx = x - finger.x, dy = y - finger.y, far = Math.hypot(dx, dy);
      finger.at = { x: x, y: y };
      if (!finger.moving && far < SLACK) return;
      finger.moving = true;
      if (far > reach) {
        finger.x += dx * (1 - reach / far);
        finger.y += dy * (1 - reach / far);
        dx *= reach / far; dy *= reach / far; far = reach;
      }
      var part = far / reach, speed = part < 0.18 ? 0 : part < 0.62 ? 0.65 : 1;
      point(finger, now.stick ? 0 : dx, now.stick ? 0 : dy, reach * 0.4);
      if (!now.stick) speed = 0;
      push = { x: far ? dx / far * speed : 0, y: far ? dy / far * speed : 0 };
      stick.style.translate = finger.x - finger.home.x + 'px ' + (finger.y - finger.home.y) + 'px';
      knob.style.translate = dx + 'px ' + dy + 'px';
      stick.classList.add('on');
      stick.classList.remove('new');
    }
    function dropStick() {
      push = { x: 0, y: 0 };
      stick.style.translate = knob.style.translate = '';
      stick.classList.remove('on');
    }
    function moveCross(finger, x, y) { point(finger, x - finger.x, y - finger.y, finger.r * 0.2); }
    // The arrows for a finger that far from the middle.
    function point(finger, dx, dy, least) {
      var angle = Math.atan2(dy, dx) * 4 / Math.PI, ways = [];
      if (Math.hypot(dx, dy) > least) {
        if (Math.abs(angle) < 1.5) ways.push('right');
        if (Math.abs(angle) > 2.5) ways.push('left');
        if (angle > 0.5 && angle < 3.5) ways.push('down');
        if (angle < -0.5 && angle > -3.5) ways.push('up');
      }
      var were = finger.bits || 0;
      finger.bits = ways.reduce(function (all, way) { return all | bits[way]; }, 0);
      finger.ways = ways.join(' ');
      struck |= finger.bits & ~were;
      if (finger.bits & ~were) buzz();
    }

    function centre(el) {
      var box = el.getBoundingClientRect();
      return { x: box.left + box.width / 2, y: box.top + box.height / 2, r: box.width / 2 };
    }
    function near(spot, x, y, room) { return Math.hypot(x - spot.x, y - spot.y) < spot.r + room; }
    // Everything of the page's own keeps its touches: the panels, messages and the button for the settings.
    function ours(target) {
      return !page.busy() && !upright.matches && !(target.closest && target.closest('dialog, button, select, .bar, .message'));
    }
    var upright = matchMedia('(orientation: portrait)');

    function down(e) {
      if (e.pointerType !== 'touch') return;
      wake(true);
      if (!ours(e.target)) return;
      used = true;
      var x = e.clientX, y = e.clientY, button = buttonAt(x, y), finger = fingers[e.pointerId] = { kind: 'button' };
      call(finger);
      if (button) onto(finger, button);
      else if (!cross.hidden && near(centre(cross), x, y, 6)) {
        var middle = centre(cross);
        finger.kind = 'cross'; finger.x = middle.x; finger.y = middle.y; finger.r = middle.r;
        moveCross(finger, x, y);
      } else {
        var home = centre(stick), left = x < innerWidth * 0.45, right = x > innerWidth * 0.55;
        var resting = !stick.hidden && near(home, x, y, 0);
        var side = (set.side === 'right' ? right : left) && y > innerHeight * 0.2;
        var taken = Object.keys(fingers).some(function (id) { return fingers[id].kind === 'stick'; });
        if (set.buttons !== 'none' && !taken && (now.stick ? resting || side : resting)) {
          finger.kind = 'stick';
          finger.home = home;
          // On the stick at rest the thumb pushes it from its middle; elsewhere the stick comes to the thumb.
          finger.x = resting ? home.x : x;
          finger.y = resting ? home.y : y;
          finger.resting = resting;
          finger.from = finger.at = { x: x, y: y, time: performance.now() };
          if (resting) moveStick(finger, x, y);
        } else {
          finger.kind = vacant(x, y) ? 'nothing' : 'picture';
          if (finger.kind === 'picture') controls.finger(e.pointerId, 'down', x, y);
        }
      }
      sum();
    }
    function move(e) {
      var finger = fingers[e.pointerId];
      if (!finger) return;
      if (finger.kind === 'picture') controls.finger(e.pointerId, 'move', e.clientX, e.clientY);
      else if (finger.kind === 'stick') moveStick(finger, e.clientX, e.clientY);
      else if (finger.kind === 'cross') moveCross(finger, e.clientX, e.clientY);
      else if (finger.kind === 'button') onto(finger, buttonAt(e.clientX, e.clientY));
      sum();
    }
    function up(e) {
      var finger = fingers[e.pointerId], off = e.type === 'pointercancel';
      if (!finger) return;
      delete fingers[e.pointerId];
      if (finger.calls) call(finger);
      if (finger.kind === 'picture') controls.finger(e.pointerId, off ? 'cancel' : 'up', e.clientX, e.clientY);
      if (finger.kind === 'stick') {
        // A tap on the floor over there is still a tap.
        if (!finger.moving && !finger.resting && !off && performance.now() - finger.from.time < 350) {
          controls.finger(e.pointerId, 'down', finger.from.x, finger.from.y);
          controls.finger(e.pointerId, 'up', finger.from.x, finger.from.y);
        }
        dropStick();
      }
      sum();
    }
    function letGo() {
      for (var id in fingers) if (fingers[id].kind === 'picture') controls.finger(+id, 'cancel', 0, 0);
      fingers = {};
      struck = 0;
      dropStick();
      sum();
    }
    window.addEventListener('pointerdown', down, true);
    window.addEventListener('pointermove', move, true);
    window.addEventListener('pointerup', up, true);
    window.addEventListener('pointercancel', up, true);
    // Keeps Safari from its magnifier, its zoom by double tap and its swipe back to the page before.
    // On main, not on window: in a page in a frame, an iPhone drops touches on the black beside the picture, where the
    // buttons are, unless an element there listens for them itself.
    canvas.closest('main').addEventListener('touchstart', function (e) { if (e.cancelable && ours(e.target)) e.preventDefault(); }, { passive: false });
    ['gesturestart', 'contextmenu'].forEach(function (type) {
      window.addEventListener(type, function (e) { if (document.body.classList.contains('by-touch')) e.preventDefault(); });
    });

    // Who takes up a mouse or the keys does not need the buttons, until the next touch.
    var awake;
    function wake(on) {
      if (awake === on) return;
      awake = on;
      document.body.classList.toggle('by-touch', on);
      if (!on) letGo();
      place();
    }
    wake(document.body.classList.contains('touch'));
    window.addEventListener('keydown', function () { wake(false); });
    window.addEventListener('pointermove', function (e) { if (e.pointerType === 'mouse' && (e.movementX || e.movementY)) wake(false); });

    window.addEventListener('resize', place);
    // Turned right round, the page keeps its size, but the cut-out has changed sides.
    if (page.outer.screen.orientation) page.outer.screen.orientation.addEventListener('change', function () { place(); setTimeout(place, 300); }, { signal: left.signal });
    var shapes = new ResizeObserver(place); // Safari's resize can come before the page has its new shape
    shapes.observe(canvas);
    shapes.observe(document.documentElement);
    upright.addEventListener('change', letGo);
    listeners.push(function () { shown = ''; place(); show(known); });
    stick.classList.add('new');
    place();
    show({});

    // The screen would go dark in the middle of a long scene. The browser ends the lock whenever the page is hidden.
    function stayLit() {
      if (awake && !document.hidden && navigator.wakeLock) navigator.wakeLock.request('screen').catch(function () {});
    }
    document.addEventListener('visibilitychange', stayLit);
    window.addEventListener('pointerup', stayLit, { once: true });
    stayLit();

    window.gameTouch.follow = follow; // controls.js tells which screen it sees, once a frame
    return {
      letGo: letGo,
      // Once a frame of the game: what the buttons and the stick hold, and what was struck since the last time.
      read: function () {
        var out = { keys: held, struck: struck, x: push.x, y: push.y, used: used };
        struck = 0;
        used = false;
        return out;
      }
    };
  }

  window.gameTouch = { panel: panel, start: start };
})();
