# Evangelion 2 for Windows

The master edition of *Evangelion 2: Another Cases* as a Windows program: the same C++ engine as the Android and Mac apps, drawn
with OpenGL 3.3, sound through WASAPI. Built on this Mac, without a Windows PC. It needs Windows 10 (version 1607) or later,
64 bit, a processor with SSE4.2 and a graphics card with OpenGL 3.3.

**Download:** [Evangelion2-Setup.exe](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-Setup.exe) (1.72 GB). Run it; it installs for you alone and needs no
administrator. Nobody has signed the program, so Windows may warn before the first start: choose "More info", then "Run anyway".

"Check for Updates" in the menu and in OPTIONS asks GitHub for a newer release; the app also looks by itself. The new installer goes over the old version, and saves and settings stay.

| Where | What |
|---|---|
| `build/Evangelion2-Setup.exe` | the installer as `tools/build_app.sh` makes it, in English and Japanese |
| `build/Evangelion 2/` | the same program with `game.pak` and `pictures.pak`; runs from any folder |
| Saves, settings, `log.txt` | `%APPDATA%\Evangelion 2`; the uninstaller leaves them. A log of 4 MB becomes `log.old.txt` |

## How it is made

| Folder | What |
|---|---|
| `native/` | the engine around the port: `engine.cpp` (threads, pictures, timing), `wgl.cpp` (OpenGL and the display's refresh), `audio.cpp`, `layers.cpp` (panels over the picture), `platform_files.cpp` (the packs), `shim/` (what the port expects of a browser or a phone). `CMakeLists.txt` takes the port's files through `eva2_android/tools/carry_over.py` and the controls, story and options from `eva2_android/native` and `eva2_mac/native/desk.cpp` |
| `app/` | the window and its menu (`main.cpp`), messages, saves and settings painted in the game's style (`panels.cpp`, `paint.cpp`), keys (`bindings.cpp`), gamepads (XInput, and winmm for others), ZIP files of saves, the updater, key pictures (`keyart.cpp`) |
| `app/ja.strings`, `app/es.strings` | Japanese and Spanish words that the Mac app does not have, or has otherwise. `tools/make_words.py` joins them with the Mac's and stops the build if one is missing |
| `installer/installer.nsi` | the installer |

## Building

`tools/build_app.sh` makes all of it (Homebrew's `mingw-w64`, `cmake`, `ninja`; `makensis` out of electron-builder's cache).
The first build translates the 475 generated files and takes minutes, later ones seconds.
A new version: raise the numbers in `app/version.h`, build, and make a release for all three apps (`../eva2_mac/README.md`, "A new version").
The app only offers a release that has this file, so one for the other systems alone does not reach Windows.
The installer may not grow much more: with 2 GB `makensis` can make none, and it has 1.72 GB.

### Native Windows checks with MSYS2 UCRT64

On Windows, a UCRT64 terminal with GCC, CMake, Ninja, Python and Git can compile the native UI language tests without PSPRecomp or game data:

```bash
# From the repository root
bash eva2_windows/tools/test_ui_msys2.sh
# Also display a small Windows text preview using the actual translated labels:
bash eva2_windows/tools/test_ui_msys2.sh --preview
```

The tests exercise every generated dictionary key, numeric and string substitutions, persisted language choices across separate processes, and the Japanese and Spanish editions' selection behavior. They write settings only under `eva2_windows/build/ui-language-msys2/`, never into the installed application's save directory. The optional dialog is a text preview, not the game's actual settings screen.

For visual testing of the actual native app menu and settings panels without a game, run:

```bash
bash eva2_windows/tools/preview_ui_msys2.sh
```

The preview links the real app shell against a test-only rendering stub. It starts with Russian settings open, draws the real panel bitmaps over a plain background, exercises the real language restart/confirmation path (a session is simulated), and disables gameplay, gamepad polling and network updates. It has a separate window identity and requires an isolated `-saves` folder; the script creates one under `build/ui-shell-msys2`. Neither the installed game files nor its saves are used. Close the preview and report any text clipping or switch problems before testing a full game build.

For the full native Windows executable, once PSPRecomp and the generated C++ sources are available (see the top-level README's build prerequisites):

```bash
bash eva2_windows/tools/build_app_msys2.sh
```

This configures a separate `build/native-ucrt64` directory and builds the ordinary edition with the UCRT64 compiler. Set `JOBS` to change the parallel job count (default 2). It neither generates game data nor builds an installer. Running the resulting executable requires the corresponding game packs. The original macOS build script remains available.

### The Spanish edition

`tools/build_app.sh es` makes "Evangelion 2 Español", a program of its own that can be installed beside the ordinary one: `build/Evangelion 2 Español/` and
`build/Evangelion2-ES-Setup.exe`. It is always in Spanish, whatever Windows speaks, and offers no other language, neither in its settings and menu nor in OPTIONS. The ordinary
one has no Spanish in it: on a Windows in Spanish it is in English.

The sign `EVA2_SPANISH` tells the two apart. `edition` in `app/common.hpp` has the names: of the program and its folder in `%APPDATA%`, of the window and the mutex (with the same ones
each would take the other for a second start of itself), and of the file that the updater looks for. The first lines of `installer/installer.nsi` have the same names and the
uninstall key. Everything is compiled into `build/native-es`, so the first time takes minutes. The game's files are `EBOOT.ES.BIN`, `spanish.manifest`, `disc`, `spanish`, `flash0`,
the finer pictures and `font.spanish.bin`; the two packs are made again when one of them has changed. Saves go from one to the other by export and import.

`tools/build_app.sh test es` and `EVA2_EDITION=es tools/try.sh` are for the tests. Built for the first time on 27 December 2026 at 15:15, version 1.3 (installer 1.75 GB). Tested under Wine 11 with a Spanish region (`LC_ALL=es_ES.UTF-8`): Shinji's room, the map, saving,
loading after a new start, the settings, the key `[` in the game's text; the installer, all 2,054 files in the packs, a start of the installed program, and uninstalling, which leaves the saves. Never on a real PC.

## Tests

`tools/build_app.sh test` builds `build/native/test.exe`, and `tools/try.sh <script> <saves folder>` plays a script with it under
Wine, behind all windows and without sound. The commands are at the top of `tests/script.cpp`; `tests/png.py` turns its pictures
into PNG files. In the test program `EVA2_UPDATE_FEED` names another address in place of the releases page, for the updater.
`tools/try_parts.sh <folder>` tries the parts without a window: JSON, 75 good and bad ZIP files with saves, files that another
program holds, the settings and the log. `native/tests/parts.cpp` does the same for the engine: threads, sound, the queue of pictures and the
display's refresh, against made-up ones; how to build it is in its first lines. A new Wine folder needs `ShowCrashDialog`=0 in
`HKCU\Software\Wine\WineDbg` first, or a crash in a test puts a window on the screen.

Tested so on 26 December 2026, on this Mac under Wine 11 only: title, scenario 2 into Shinji's room and out to the map, saving, loading, deleting,
export and import, a saves folder with umlauts and Japanese letters, messages and quick presses after them, key changes, both languages
with the restart between them, fullscreen, quitting, the updater against a local server, a damaged and a missing pack, the installer (new,
over an older one, uninstalling), display scaling of 150 %. 60 pictures a second, no gap in the sound (muted, through the real sound device).

Built again later that day with presses that wait until a menu takes them ("Presses that come too early" in `../eva2_psp/README.md`). Its test
program was run under Wine 11: nine rows of presses with keys and a gamepad's bits (`pad`), once slowly and once with taps of 16 to 24 ms, ended on the
same rows of the same lists. Both packs were compared with the game's files: no difference.

That build moved two rows for one press on the title screen, as all versions did; repaired, and built again at 8:11. Checked with it under Wine: one row for each press on the
title, Secret Info slowly and quickly, held keys, OPTIONS, the map, walking with stick and key, the installer over an older version.

Repaired the same day, and tried with the test program under Wine 11: panels under a moving mouse, AltGr, F10, keys while the window is moved,
export and import through the menu, deleting, a restart, the updater against a local server with and without a file for Windows, Japanese. With small
files in place of the game's: the installer over an older version, with a held file, a running app, too little room on the disk. The panels are
painted about eight times as fast and look the same, dot for dot.

Built again on 26 December 2026 at 13:20 with the repairs for even pictures ("Even pictures" in `../eva2_psp/README.md`); `picture_queue.hpp` lies in `../eva2_mac/native` now, for both apps. `parts.cpp`: all about
displays, queues and panels right. Its normal sound device ran dry twice in 12 seconds, although `audio.cpp` is as it was. This was under the Wine 7.7 of Apple's Game Porting Toolkit, not Wine 11: there a
refresh is told 8 to 37 ms after the last, so the display counts as 85 to 111 Hz, with the count of before as well. A walk through Shinji's room ran at full speed.

New in the installer of 26 December 2026, 16:56 ("Smoother motion" in `../eva2_psp/README.md`): the disc is read by a thread of its own, the room camera has 10 and 4 degrees, and on
displays of 118 Hz and more pictures come evenly (`../eva2_mac/native/even_spacing.hpp`, `rest_until` in `wgl.cpp`). The changed files were compiled, and `parts.cpp` tests the rule for the spacing.
Also in it ("Quicker answers" there): the sound's reserve goes down to 25 ms where the device allows it (33 at the least since the build of 27 December), pictures do not wait for a refresh in timing checks, and circle and triangle count as soon
as a walk ends.
Tested with that build under Wine 7.7: from the start to Shinji's room, circle and triangle four pictures after a walk, and on to the map, in English and Japanese; `parts.cpp` 76 right, none wrong; all 2,071 files in the two packs are the
project's. One of five such walks did not reach the map within its 110 seconds, though the game ran on at full speed; the same script arrived in 35 to 38 seconds twice afterwards, and why it did not that once is not known. The sound has a
gap every 15 to 20 seconds under this Wine, with the sound code of before as well (4 gaps against 5 in 77 seconds, side by side). When the time limit of `tools/try.sh` ends the game, Wine's services can keep it waiting: write to a file then.

**Not tried: a real Windows PC**, a real gamepad (`gamepads.cpp` ran with made-up ones), the sound by ear, the pages and questions of the installer
(it ran silently), a processor without SSE4.2, displays with more than 60 Hz, battles.

## Worth knowing

- GCC evaluates the arguments of a call from right to left, clang from left to right. `f(next(), next(), next())` in the port came out
  in the other order, and the letters of all texts stood on the game's own uneven steps, because `layout_letters` did not know them
  any more. `ge.cpp` now does it in three lines. New code in the port must not rely on this order.
- `long` has 32 bits on Windows.
- Wine takes the region from the Mac and not from its registry. `LC_ALL=de_DE.UTF-8 LANG=de_DE.UTF-8` before `tools/try.sh` plays as on a German PC; end that Wine first (`wineserver -k`).
- An import checks the whole ZIP file first (sums, sizes, names, at most 64 MB) with the rules of the browser version, and then
  puts all saves in place or none.
- Steam and DS4Windows show a DualShock a second time as an Xbox controller. Beside one of those it counts by itself only after
  it has done something alone (`gamepads.cpp`).
- Windows does not tell a program with OpenGL that other windows cover all of it, so the game goes on drawing then. It rests
  while it is minimised or on another virtual desktop.
- An OpenGL 3.3 context is asked for "forward compatible"; Wine on macOS gives none otherwise.
- `makensis` stops with "bad_alloc" unless `LC_ALL=en_US.UTF-8` is set.
- A fresh Wine folder links its Desktop to the real one. Replace the link with a folder before running the installer in it.
- The Mac's disk takes `A1.png` and `a1.png` for the same file.

Built again on 26 December 2026 at 12:07 with the repairs after the audit (`../eva2_psp/README.md`). Its test program under Wine 11: a gamepad's button that answers a message
and stays down does not press in the game, and does once it was let go; a save written over an old one, with the program ended 0, 0.2 and 1.5 seconds later, was
whole each time. Five short gaps in the sound in a minute, four of them while loading. Still not on a real PC.

New in the installer of 27 December 2026, 1:49: the sound no longer has holes when the game's sound thread is late ("Phones: crackling sound and late pictures" in `../eva2_psp/README.md`), its reserve never goes below 33 ms, and
*Picture size* begins with **Automatic** ("Automatic picture size" there). A size that was chosen by hand stays.
Tested with the test program under Wine 7.7: into Shinji's room without a gap in the sound, at 3x of 3 on this screen; with `EVA2_SLOW=2` down to 2x, one try with 3x, then 2x for good; the settings in both languages. The
installer put in the same three files as in `build/Evangelion 2`. `tools/try_parts.sh`: 313 right, 2 wrong, both about the log file; the sources of the day before have the same two under Wine 7.7, so it
is this Wine. Under it the user is called `crossover`, and its Desktop is a folder, not a link. Still not on a real PC.

New in the installer of 27 December 2026, 3:28, version 1.2: B does the same as Esc from the beginning, and the bars of a pulse check ask for it ("Key names on the buttons of the pulse check" in `../eva2_psp/README.md`). Who has given B to something else keeps that, and sees Esc.
Tested with the test program under Wine 7.7: `pulse` in a script starts a pulse check from PRESS START and `buttons` prints what the game sees held (`../eva2_android/native/tests/pulse.hpp`). V, Enter and B stood at the bars and each sent its button; with Confirm on J, and with B on □, as well; in Shinji's room
B opened the menu and closed it. `tools/try_parts.sh`: 313 right, the same 2 wrong as before. All 2,071 files in the packs are the originals, and the installer put in the three files of `build/Evangelion 2`.
The first build of that night still said 1.1 in the details of the program: the resources were not compiled again for a new `version.h`. The build knows now that they depend on it. Still not on a real PC.

Repaired in the sources on 27 December 2026, after a player's report: where a comma stands in 1,5 (German, French, Spanish, Russian, Brazilian Windows and others) versions 1.1 and 1.2 answer "There is no saved data." to
Save Data and to LOAD DATA, and "Check for Updates" fails with "GitHub answered 200.". `setlocale(LC_ALL, ".UTF8")` had brought in the region's numbers, and `strtod` in `json.cpp` then took the comma behind `"focus":0` for a part of it, so the
whole list was unreadable. `json.cpp` reads numbers with `from_chars` now, and `main.cpp` takes only the letters (`LC_CTYPE`) from Windows. Saves that exist are untouched. Tested under Wine 11 with a German region: a first save, loading it, and the
updater against GitHub; `tests/parts.cpp` goes through seven regions (336 right; with the old parser 8 wrong). The installer has it since the build of 27 December, 10:30.

New in the installer of 27 December 2026, 10:30, version 1.3: that repair; a voice that is cut off by a press fades out without a click; the renderer keeps what did not change since the last picture (`../eva2_mac/README.md`, at the end).
Tested with the test program of the same sources under Wine 11: with a German region into Shinji's room, out to the map, a first save, and loading it after a new start; the same in Japanese, at 60 pictures a second. All 2,071 files in the packs are the originals,
and the program in the installer is the one in `build/Evangelion 2`. Still not on a real PC.

Repaired in the sources on 27 December 2026, late in the evening, after a player's report of crashes in the classroom at the start of episodes 3 and 4: two places in the shared code that read memory which is no longer there,
and lists and disc files that changed meanwhile ("Memory that is no longer there" in `../eva2_psp/README.md`). The installers of 27 December 2026, 23:07 (Spanish: 23:08), version 1.4, have the repairs; those of 1.3 do not.
Tested under Wine with the test programs of the same sources: both editions from the save before episode 4 through its first scenes. The programs in the installers are the ones in `build`. Still not on a real PC.
