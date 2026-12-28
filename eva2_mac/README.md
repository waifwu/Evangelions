# Evangelion 2 for the Mac

The master edition (`../eva2_psp`) as an app of its own: the C++ of the port, compiled for Apple silicon, without a browser.
It needs an Apple silicon Mac with macOS 14 or later. Everything is in the app (1.6 GB), and it opens straight into the game.

**Download:** [Evangelion2.dmg](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.dmg) (1.64 GB). Open it and drag the app to Applications. It has no
certificate from Apple, so macOS refuses the first start of a downloaded copy: allow it in System Settings > Privacy & Security ("Open Anyway").

- Saves: `~/Library/Application Support/Evangelion 2/PSP/SAVEDATA`, each a folder. Game > Export Saves and Import Saves use the
  same ZIP files as the browser version and the apps for Android and Windows. An import is checked as a whole first; a damaged file changes nothing.
- Settings: Command-comma or M. Fullscreen: F, or Control-Command-F. The game's own OPTIONS has all of them too, with the saves, the
  updates and Back to Title (`../eva2_psp/README.md`, "The settings in the game's Options").
- Language: the Mac's, English or Japanese; Settings, View > Language or OPTIONS choose another. The app starts itself again for it.
- Updates: five seconds after the start and every six hours the app asks GitHub for the newest release, and says so when it is newer and has a file for the Mac. "Check for
  Updates" in the app's menu and in OPTIONS asks at once. It then opens the download in the browser; the new app is dragged over the old one. Saves and settings stay.
- In Spanish the game is an app of its own, "Evangelion 2 Español" (below).
- A build of your own is `build/Evangelion 2.app`. It is signed "ad hoc", for the Mac that made it, and starts there without a question.

## How it is made

| Part | What it does |
|---|---|
| `native/engine.mm` | Runs the game and draws it, after `../eva2_android/native/engine.cpp`. Two threads: the game's, which the display's refresh wakes, and the one for graphics. |
| `native/desk.cpp` | Mouse, keys and gamepad, after `../eva2_psp/web/controls.js`. It builds on the Android app's reading of the screens. |
| `native/audio.cpp` | Sound. The queue is that of the Android app. |
| `native/picture_queue.hpp` | Finds out whether pictures are queued before the display. |
| `native/even_spacing.hpp` | When a finished picture is handed to a display of 118 Hz and more. |
| `native/eva2.h` | All that the Swift side can call, and what the engine calls back. |
| `app/` | Swift: window, menus, settings, messages, list of saves, gamepads. |
| `third_party/angle/` | OpenGL ES on Metal. The two libraries are copies of those in the Chrome that Playwright keeps in `~/Library/Caches/ms-playwright/chromium_headless_shell-1234`; nothing was downloaded. Its licence is in the app. |

The app only reads `../eva2_psp` and `../eva2_android` and changes nothing there.

## Building

    cmake -S native -B build/native -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_DEPLOYMENT_TARGET=14.0   # once
    cmake --build build/native -j 4     # minutes the first time, seconds later
    tools/build_app.sh                  # the app, with copies of the game's files that share their room on the disk
    tools/make_dmg.sh                   # build/Evangelion2.dmg, for a release

After a change in `../eva2_psp` (texts, pictures, program) or in the Android app's sources, run the last two again. When a script
of the browser version changes (`controls.js`, `bindings.js`, the saves in `shell.html`), its twin here has to change too:
`desk.cpp`, `Bindings.swift`, `Panels.swift`. `tools/make_icon.swift` makes the icon.

## The Spanish edition

"Evangelion 2 Español" comes from the same files, but it is an app of its own that can be installed beside the ordinary one. It is always in Spanish,
whatever the Mac speaks, and offers no other language, neither in its settings and menu nor in OPTIONS. The ordinary app has no Spanish in it: on a Mac in Spanish it is in English.

    tools/build_app.sh es               # "build/Evangelion 2 Español.app"
    tools/make_dmg.sh es                # build/Evangelion2-ES.dmg
    tools/build_app.sh test es          # build/test/Evangelion 2 Español, for EVA2_EDITION=es tools/try.sh

| | Ordinary | Spanish |
|---|---|---|
| Swift | `Edition` and `Language` in `app/Words.swift` | the same, with `-D SPANISH` |
| Words | `en.lproj`, `ja.lproj` | `es.lproj` alone. What the browser version says too has the same words as in `web/words.js` |
| The game's files | English and Japanese | `EBOOT.ES.BIN`, `spanish.manifest`, `disc`, `spanish`, `flash0`; the finer pictures and `font.spanish.bin` |
| Settings | `eva2.anothercases.mac` | `eva2.anothercases.mac.es` |
| Saves | `Application Support/Evangelion 2` | `Application Support/Evangelion 2 Español`. Export and Import carry them from one to the other |
| Updates | `Evangelion2.dmg` | `Evangelion2-ES.dmg`. For either app a release without its own file is no update |

The build takes the game's files as they are at that moment, so new pictures only need `tools/build_app.sh es` again.

Built for the first time on 27 December 2026 at 15:00, version 1.3: `build/Evangelion 2 Español.app` and `build/Evangelion2-ES.dmg` (1.68 GB). Tested with the test build, on a Mac in English and
in French: title, scenario 2 into Shinji's room and out to the map, saving, loading, a pulse check, the settings, and keys whose sign is a letter in the Spanish font (`[`, `=`, `` ` ``). The game's
files in the app are the originals, and the finished app starts from the disk image. A first start takes up to 20 seconds, while macOS checks the signature. The list of places on the map keeps
the key name it was opened with; a changed key shows there at the next visit. Not listened to, and no whole scenario played.

## A new version

Version 1.3 is out since 27 December 2026, with the builds of 10:15 (Android), 10:16 (Mac) and 10:30 (Windows) that day, at
[github.com/waifwu/Evangelions/releases](https://github.com/waifwu/Evangelions/releases). Versions 1.1 and 1.2 came out earlier the same day,
with the builds of 1:48 and 1:49, and of 3:24, 3:25 and 3:28. A release needs a higher number than the one before: an app only offers a release whose number is above its own,
so another 1.3 would reach nobody who has one. (Builds from before the first release were called 1.1, too. They are offered 1.3 like any 1.1.)

Version 1.4 is out since 27 December 2026, 23:46, both editions, with the builds of 23:07 to 23:09 that night. The next release needs 1.5.

1. Raise the number in all three apps, always to the same one: `CFBundleShortVersionString` and `CFBundleVersion` in `app/Info.plist`; `versionName` and `versionCode` in
   `../eva2_android/app/AndroidManifest.xml`; all three lines of `../eva2_windows/app/version.h`, and the number in `app.manifest` beside it.
2. Build all three: `tools/build_app.sh` and `tools/make_dmg.sh` here, `tools/build_native.sh` and `tools/build_apk.sh` for Android (with the same key as before, see its README), `tools/build_app.sh` for Windows.
   For the Spanish edition add `es` to the commands for the Mac and Windows.
3. Make a release at github.com/waifwu/Evangelions with the number and a v as its tag (the next is `v1.5`) and the files `Evangelion2.dmg`, `Evangelion2.apk` and `Evangelion2-Setup.exe`, always all three, under these
   names. The APK is called `evangelion2.apk` when it is built and needs its capital letter. GitHub takes files up to 2 GB; those of 1.2 and 1.3 have 1.64, 1.74 and 1.72 GB.
4. The links on the site and in the READMEs go to the latest release and stay as they are. Only the sizes beside them, in `../eva2_psp/web/index.html` and the READMEs, are written by hand,
   and so is the version for search engines: `softwareVersion` in `../eva2_psp/web/index.html` and `../eva2_psp/pages_build/seo.py`. Raise it after the release and upload the site.

The Spanish editions look for `Evangelion2-ES.dmg` and `Evangelion2-ES-Setup.exe` in the same release; those belong in it as well once the first of them is out.

An app offers a release only if its own file is in it. The apps look at the latest release alone: one with a repair for a single system still needs all three files, or it hides the release before it from the others.

The updaters ask `/releases/latest` as anybody would and hold no key, so they work only while the repository is public. Without a release they say that GitHub answered 404. The address is `Releases` in `Info.plist`,
`Updater.kt` on Android and `updater.cpp` on Windows. The app does not put a new version in its own place, because macOS has to allow each downloaded copy. `updater.log` beside the saves says what GitHub answered.

## Tests

- `tests/compare.cpp`: plays the browser's `controls.js` and `desk.cpp` side by side on the same game with made-up mouse, keys
  and gamepad, and compares every frame.

      cmake --build build/native --target compare
      build/native/compare "$PWD/build/game" "$PWD/../eva2_psp/web" <empty folder> <frames> <seed> [0 first keys | 1 other keys]

- `tests/sound.cpp`: the sound's queue without a loudspeaker, how far its reserve goes down on made-up devices, and that nothing old is heard when the sound starts again. Until 26 December 2026, 14:00, the Mac
  kept what waited: 33 ms after a pause, which only went on where it had stopped, but up to 0.37 s of old sound if no device had opened for a while (`forget()` in `native/audio.cpp`).
- `tests/Script.swift`: `tools/build_app.sh test` makes a second app with settings of its own that plays a file of commands
  with real window events: `tools/try.sh <commands> <folder for saves>`. It stays behind all windows. `room` and `town` walk
  to Shinji's room and to the map where the game can be saved. `window <file>` takes a picture.
  `EVA2_LANGUAGE=ja` plays in Japanese, `EVA2_EDITION=es` takes the Spanish edition, `EVA2_UPDATE_FEED=<address>` lets something else answer for GitHub: `<address>/latest` with `{"tag_name": "v9.9"}` and
  `<address>/download/v9.9/Evangelion2.dmg` (the finished app does not look at this variable), and
  `EVA2_THEN=<commands>` is for the app after it has started itself again. For that, `EVA2_GAME` has to be a folder outside the Desktop with real copies:
  the test app only links to the files, and one that the Mac starts by itself waits for leave to read the Desktop. The finished app has its files inside.
- `EVA2_SPEED=1` prints a line each second: pictures, times, sound.

The test build lies in `build/test/Evangelion 2`, without `.app`: with it macOS listed it beside the finished app as a second
"Evangelion 2". `tools/try.sh` runs a copy of it in a temporary folder and takes that out of the list again. Backups of the app
need a name that does not end in `.app` for the same reason.

**26 December 2026:** after a message was closed, the first presses could get lost, because the controls waited until nothing was held. Now only what a
gamepad holds is waited for, each button and the stick by itself (`let_go` and `feed_controls` in `native/engine.mm`). Checked with the test build: a held gamepad
button does not count until it was let go, and does not hold up the stick. That quick presses after a message count at once was checked before the buttons were told apart.

## Worth knowing

- Leaving: `eva2_end()` stops the threads, waits up to five seconds for a save that is still being written, and the app then leaves with `_exit`.
  The usual way out clears the engine's memory under its running threads, which crashed in five of the first test runs.
- The game's saves are written by a thread of their own (`../eva2_android/native/save_files.cpp`). Import, export and deleting hold it up
  (`eva2_hold_saves`), and the app waits for it before it starts itself again.
- A change to fullscreen can leave pictures queued before the display, which delays every key by up to 1/15 s. `native/picture_queue.hpp`
  (the Windows app uses it, too) leaves out two pictures when it finds that, and two more if it helped. A Mac on which every picture waits for the display anyway loses two, once.
- "Back to Title" starts the app anew, since the engine lives as long as its process. If the Mac cannot open it again, the running one says so and stays.
- In the panels the arrow keys, Esc and Delete are fixed; the keys set for the game work too, and I, J, K, L only if nothing is set for them. A save is
  deleted with the key for △ (V), since the "delete" key of a MacBook is Backspace and goes back.
- The game stands still while the window is hidden or minimised, and behind the settings.
- Left out, as on Android: the PS2 title screen, the opening movie and the guide.

Checked on 25 December 2026, version 1.1: `compare.cpp` in two games of 1,500 frames without a difference; in the test app every row of OPTIONS but Full Screen, in both
languages, at the title and during play; a newer, an equal and a missing release; the change of language; an English save loaded in Japanese. The finished
app was started once, hidden and with an empty home folder, and opened the Japanese game from its own files.

On 26 December 2026, with presses that wait until a menu takes them ("Presses that come too early" in `../eva2_psp/README.md`): `compare.cpp` in both
languages without a difference, now also with several keys struck in one frame; in the test app quick and overlapping keys and a gamepad's tap of 24 ms, all counted.
Built again at 8:11 because one press moved two rows on the title screen: `compare.cpp` 1,500 frames without a difference, one row for each press on the title.

Later on 26 December 2026, after repairs to the saves, the restart, the updater and the gamepad: `compare.cpp` 1,500 frames
in each language and with both sets of keys without a difference; 55 made-up ZIP files, good and damaged, with the same answers as the browser version; in the test app
an import of 18 saves zipped as the Finder does it, deleting, quitting and going back to the title right after a save with a slow disk, an app that was moved while it ran, and
the updater against releases with and without a file for the Mac.

The app and disk image of 13:18 that day have all of this and the repairs for even pictures ("Even pictures" in `../eva2_psp/README.md`): `compare.cpp` 1,800 frames without a difference, and a walk
through the room and the town in the test app at 60 pictures a second without a gap in the sound. A real change to fullscreen was not tried with it.

New in the app and disk image of 26 December 2026, 16:55 ("Smoother motion" in `../eva2_psp/README.md`): the disc is read by a thread of its own, the room camera has 10 and 4 degrees, and on
displays of 118 Hz and more pictures come evenly. The changed files were compiled, nothing more: this Mac has 60 Hz.
Also in it ("Quicker answers" there): the sound's reserve goes down to 25 ms where the device allows it (33 at the least since the build of 27 December), pictures do not wait for a refresh in timing checks, and circle and triangle count as soon
as a walk ends.
Tested with that build: in the test app from the title to Shinji's room, circle and triangle four pictures after a walk, and on to the map, in English and Japanese, at 59 to 60 pictures a second with one gap in the sound in 135
seconds; `compare.cpp` 1,500 frames without a difference; the app in the disk image is the same as `build/Evangelion 2.app`, and its program and sharp pictures are the project's. The finished app itself was not started.

New in the app and disk image of 27 December 2026, 1:49: the sound no longer has holes when the game's sound thread is late ("Phones: crackling sound and late pictures" in `../eva2_psp/README.md`), its reserve never goes below 33 ms, and
*Picture size* begins with **Automatic** ("Automatic picture size" there). A size that was chosen by hand stays.
Tested: 43 seconds of play with `compare.cpp` and `EVA2_SOUND`, 344 holes with a hard edge without the repair and none with it, and no frame that differs from the browser's scripts; the test app into Shinji's room
at 60 pictures a second and 4x without a gap; with `EVA2_SLOW=2`, which makes each picture take 2 ms times the square of its size, from 4x to 2x, one try with 3x, then 2x for good; the setting in OPTIONS and in
the window. The finished app itself was not started.

New in the app and disk image of 27 December 2026, 3:25, version 1.2: B does the same as Esc from the beginning, and the bars of a pulse check ask for it ("Key names on the buttons of the pulse check" in `../eva2_psp/README.md`). A table of keys from before gets B too, unless its player changed Esc
or uses B for something else. Tested with the test build: `pulse` in a script starts a pulse check from PRESS START and `buttons` prints what the game sees held (`../eva2_android/native/tests/pulse.hpp`).
V, Enter and B stood at the bars and each sent its button, also with tables from before; in Shinji's room B opened the menu and closed it. The app in the disk image is the one in `build`.

New in the app and disk image of 27 December 2026, 23:08 (Spanish: 23:09), version 1.4: the repairs of "Memory that is no longer there" in `../eva2_psp/README.md`. Tested: both test apps from the save before episode 4 through its first
scenes. The finished apps themselves were not started.

New in the app and disk image of 27 December 2026, 10:16, version 1.3: a voice that is cut off by a press fades out without a click ("The click" in `../eva2_psp/README.md`), and the renderer keeps what did not change since the last
picture ("Reusing scenery lighting across frames" there).
Tested: `compare.cpp` 1,500 frames with each set of keys without a difference; the test app from the title to Shinji's room and the map at 60 pictures a second without a gap in the sound; the voiced lines of scenario 1's opening in this
engine, cut off by a press and once more whole, in English and Japanese: each cut voice is the whole one times the fade, to within 1 of 32,768. The app in the disk image is the one in `build`, and all its game files are the project's.
Measured, not listened to; the finished app itself was not started.
