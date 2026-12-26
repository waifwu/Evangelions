// Ends the pauses of the story scenes in which there is nothing but a black screen.
//
// A scene is a list of commands, and one of them (0x90) waits for a number of milliseconds. Many of those waits have
// a card, a picture or a line on the screen; many others only black. Which ones cannot be told from the list alone
// (a room may lie behind it), so this script looks: during the first pictures of such a wait the runtime says
// whether they are black from edge to edge, and if they are the wait is over. Nothing on the disc is changed.
//
// Addresses are offsets in the program, as in controls.js, which reads the memory for this script too.
(function () {
  'use strict';
  var I = window.gameControls && window.gameControls.inspect;
  if (!I) return;

  var P = I.program;
  var WAITING = 0x4676c, COMMAND = 0x4329c; // where the routine that waits, and the command that calls it, go on
  var SCENE = P + 0x1ed77c;                 // the scene that runs: list at +0xc, places in it at +0x18, now at +0x20
  var TEXT = 0x01, WAIT = 0x90, SOUND = 0x92;
  var LOOK = 20, ENOUGH = 8;                // pictures looked at, and black ones in a row that end the wait
  // A picture is there two or three frames after the command before the wait, so ENOUGH leaves it time to appear.

  function command(scene, n) { return I.word(scene + 0xc) + I.word(I.word(scene + 0x18) + n * 4); }
  function op(scene, n) { return I.half(command(scene, n)) & 0xffff; }

  // A sound that has just begun is something, even over black: a door, a telephone, a blow. True if one of the
  // commands since the last line or wait plays a sound.
  function heard(scene, n) {
    while (n-- > 0) {
      var o = op(scene, n);
      if (o === SOUND) return true;
      if (o === TEXT || (o === WAIT && I.word(command(scene, n) + 4) > 0)) return false;
    }
    return false;
  }

  var now = null; // the wait being looked at
  function frame() {
    if (!Module._pspweb_look_for_black || !I.attach()) return;
    var task = I.tasks().find(function (t) { return t.pc === WAITING && I.word(t.frame + 8) - P === COMMAND; });
    if (!task) { now = null; return; }
    var scene = I.word(SCENE), n = I.word(scene + 0x20), list = I.word(scene + 0xc);
    if (!now || now.n !== n || now.list !== list) {
      now = { n: n, list: list, ms: I.word(command(scene, n) + 4), kind: I.word(I.word(scene)), number: I.word(I.word(scene) + 4), frames: 0 };
      now.why = heard(scene, n) ? 'sound' : '';
      if (!now.why) Module._pspweb_look_for_black(LOOK);
      if (pauses.seen) pauses.seen(now);
      return;
    }
    ++now.frames;
    if (now.why) return;
    if (Module._pspweb_black_pictures() >= ENOUGH) {
      new DataView(HEAPU8.buffer).setInt32(Module._pspweb_ram() + (task.registers & 0x1ffffff), 0, true); // what is left of it
      now.why = 'black';
      ++pauses.ended;
    } else if (now.frames > LOOK + 2) now.why = 'shown';
  }

  // The page (shell.html) calls `frame` before each frame of the game. `seen` is for tests: called with each wait.
  var pauses = window.gamePauses = { frame: frame, ended: 0, seen: null };
})();
