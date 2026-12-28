# Evangelion 2 · Master Edition for Android

The translated game of `../eva2_psp` as a native app (arm64, Android 10 or later, OpenGL ES 3.0). It opens straight into the
game. Everything is in the APK, which is 1.7 GB for that reason; the app reads the game's files right there and unpacks nothing.

**Download:** [Evangelion2.apk](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.apk) (1.74 GB). Open it on the phone and allow the browser or file manager
to install apps when Android asks. It takes twice its size until the downloaded file is deleted.

## On the phone

The three lines at the upper left, or the phone's back button, open the settings: picture size, frame rate, sound, touch
buttons, what the fingers do, and saves as a ZIP file (the browser version's export can be imported). "Speed" shows
measurements during play. The list of saves can delete one: the Delete button, △ on a gamepad or Del on a keyboard.

An import looks through the whole ZIP file first, by the same rules as the browser version: at most 64 MB and 5,000 files, and no file name that leads out
of its folder. If something is wrong with it, no save is changed. Then each save is put in the place of the old one at once. The game stands still
meanwhile, as it does for an export and for a deletion.

Where the black beside or below the picture is too narrow for the touch buttons, the picture gets a little smaller and moves
aside, as in the browser version. Buttons and stick keep clear of the hole for a camera.

If the phone is full, the app says that nothing was saved, and the old save stays. If the phone resets its graphics, the game
cannot go on; the app says so and goes back to the title. Back to the title waits until settings and saves are on the disk.

"Picture size" on Automatic remembers what this phone can do. Android's backup leaves that out, so that a new phone finds out for itself.

On a gamepad the right button chooses and the lower one goes back, in the game and in its messages and lists. With Sound on,
the app takes the phone's sound while it is in front and gives it back when you leave it. When a headset comes or goes, or something else takes the sound's
device away, a new stream is opened, and again every second if that fails. After a pause nothing old is heard.

What is held while a message or the settings close counts once it was let go, each button for itself, and the stick. What is pressed while the game loads does
not count.

The finer pictures may take a sixteenth of the phone's memory, 512 MB at most. When Android asks for memory they are dropped, and they come back when the game
draws them again.

The app speaks the phone's language, English or Japanese; "Language" at the top of the settings, or in the game's own OPTIONS, chooses the other one, and
the game starts again. OPTIONS has the app's other settings too (`../eva2_psp/README.md`, "The settings in the game's Options").

Spanish is an app of its own, "Evangelion 2 Español" (`eva2.anothercases.es`), made of the same source. It stands beside the ordinary one with saves and settings of its own, is in Spanish on
every phone, has no language to choose, and takes its updates from `Evangelion2-ES.apk`. 
Built for the first time on 27 December 2026 at 15:16, version 1.3 (`build/evangelion2-es.apk`, 1.78 GB), with the same key. `check_apk` (1,414 files) and `check_hd` (489 and 3,422 pictures) without a fault,
`app/tests/run.sh` 208 checks right. In the emulator, on a phone in English: title, scenario 3 into the first room, touch and gamepad, the settings, away to the home screen and back, at 53 to 60 pictures a second.
For that speed start the emulator with `-gpu host`; without it, it draws 4 to 8 pictures a second and Android's own windows stop answering. Not saved there, and never on a real phone.

Once a day, five seconds after the start, the app asks GitHub for the newest release and says so when it is newer. "Check for updates" in the settings and in
OPTIONS asks at once. The download opens in the phone's browser; opening the file there installs it over the old app, and saves and settings stay.
That is what the app has the right to use the network for (`INTERNET`); the game needs none. A release without `Evangelion2.apk` is not offered: the app looks
whether the file is there before it says anything. How to make a release: `../eva2_mac/README.md`, "A new version".

**26 December 2026:** after a message was closed, the first presses could get lost, because the controls waited until nothing was held. Now only a gamepad's
buttons are waited for (`feed_controls` in `native/engine.cpp`).

## Building

    tools/build_native.sh     # the engine: build/native/libeva2.so
    tools/build_apk.sh        # the app: build/evangelion2.apk
    tools/build_apk.sh es     # the Spanish edition: build/evangelion2-es.apk

They need the Android SDK with an NDK, CMake, Ninja and Android Studio's Kotlin compiler, and download nothing.

To put a build of your own on a phone, turn on USB debugging, connect it and run `tools/install.sh`. It goes over the downloaded app only if both have the same key (below).

`tools/build_apk.sh test` makes `build/evangelion2.test.apk` for measuring and trying, not for players: simpleperf and `run-as` get into it, and it takes
settings from the start (`adb shell am start -n eva2.anothercases/eva2.app.MainActivity --ei scale 1 --ez speed true --es language ja`). `tools/install.sh test` puts it on the phone.
Both commands take `es` too, for the Spanish edition (`test es`). It differs only in `app/res-es`, its id and the game's files that go into it; the code asks `Words.spanish`.
The other one takes neither. Kotlin's library goes through R8, which leaves out what the app does not use; the app's own classes stay as written (`app/keep.txt`).

### The key

Android installs a new version over the old one only if both are signed with the same key. Version 1.1 is out since 27 December 2026, signed
with `~/.android/debug.keystore` of the Mac it was made on. **Every later release needs that same file: keep a copy of it somewhere else.** Its certificate begins with `cb5579ba` (SHA-256), which `build_apk.sh` prints at its end.
For a build with another key, `build_apk.sh` reads `EVA2_KEYSTORE` (the file), `EVA2_KEYSTORE_PASSWORD`, `EVA2_KEY_ALIAS` and `EVA2_KEY_PASSWORD` (left out if it is the same).

**Another key means that every installed copy refuses the update.** Whoever has one must export the saves in the settings, uninstall the app (which deletes its
saves), install the new one and import them. So the key stays as it is, now that the app is out. Android can also be shown that a new key follows the
old one (`apksigner rotate`), which needs both keys; that has not been tried here.

- `native/`: window, frame timing, sound, touch buttons and controls. The game and its engine are read from
  `../eva2_psp/psp-web-recomp`; `tools/carry_over.py` puts the phone's parts in and stops if a place it changes has changed.
  `controls.cpp`, `touchpad.cpp` and `story.cpp` follow `web/controls.js`, `touch.js`, `unlocks.js` and `pauses.js`.
  The Mac and Windows apps use this `controls.cpp` too. Since 26 December 2026 presses wait until a menu takes them
  ("Presses that come too early" in `../eva2_psp/README.md`).
  `save_files.cpp` writes a save beside the old one and changes them over once it is on the disk.
- `app/`: the Kotlin part, which has the settings, the list of saves and the game's messages.

## Tests

All run on the Mac, without a phone; the head of each file has its command.

| In `native/tests/` | Checks |
|---|---|
| `compare.cpp` | plays the game with random fingers, keys and gamepad and compares the C++ files with the browser's scripts, frame by frame. Building it compiles the whole game; 1,000 frames take about half a minute. CMake needs `-DGL_HEADERS=<folder with GLES3 and KHR>` |
| `screens.cpp` | which buttons each screen gets, on the cases of `../eva2_psp/work/touch/screens.mjs` |
| `layout.mjs`, `layout.cpp` | picture, buttons and stick stand where the browser's page has them; nothing lies under a camera hole or over something else |
| `fingers.cpp` | letting go, the drawn stick, Options > D-Pad Behavior, the room for the buttons |
| `saves.cpp` | saving on a disk that is really full, when a call to the system fails, and when the app ends in the middle |
| `unlocks.cpp`, `unlocks.mjs` | the clear file, in C++ and in the browser's script |
| `presses.cpp`, `presses.mjs` | presses while a menu changes, and letting everything go |
| `disc.cpp` | the reader of the disc (`disc_files.cpp`, a thread of its own since 26 December 2026) with files that come at once, late, twice or not at all |
| `sound.cpp` | `audio.cpp` with a stand-in for the phone's sound: devices that go away or refuse to open, 8 to 192 kHz (half a minute) |
| `picture_size.cpp` | the automatic picture size on made-up displays of 30 to 144 Hz and weak graphics chips |
| `damaged.cpp` | an APK whose list of files is damaged |
| `check_apk.cpp`, `check_hd.cpp` | every file of the game in the APK against the original, once for each language (the Spanish APK with `es`), and that nothing of the other edition is in it; every finer picture unpacked with the phone's code |

`app/tests/run.sh <folder>` runs the settings, the messages, the list of saves, import and export, the updater's answers and the handling of keys with the
Android classes that Android Studio draws its previews with (a minute), and leaves pictures of them in the folder. The engine is a stand-in there, but for the
saves, which are `native/save_files.cpp`. What only a window of Android's does is not in it: `onCreate`, the picture, and killing the old process for the title.

Checked on 25 December 2026, with the APK of 19:50 that day, the first with the smooth room camera (`../eva2_psp/README.md`,
"The room camera turns smoothly"): all of these, without a fault; `compare.cpp` in three games of 2,600 frames, none of which came to a room.
A walk through the bedroom in this engine, built for the Mac, turned the camera as the formula says. The app had not run on a phone or in an
emulator then; the emulator came on 27 December 2026 (below). Only on a phone can be seen: picture and sound, speed and heat, vibration, a real gamepad and camera hole, a graphics
reset, the picture behind the settings after coming back, and whether the sound drops out while a room loads.

Checked again on 25 December 2026 with version 1.1 (APK of 23:42): all of these, without a fault; `compare.cpp` in two games of 1,500 frames. The panels also in Japanese,
with the updater and the rows of OPTIONS (93 checks). The rows are the same C++ (`native/options.hpp`) that was tried in the Mac app.

On 26 December 2026 (APK of 8:11, one press moves one row on the title screen again): `check_apk` in both languages without a fault, `compare.cpp` 1,200 frames without
a difference. `compare.cpp` can be linked in seconds with the libraries that the Mac app's build leaves (`libhost.a`, `libgame.a`, `libcore.a`, `libat3.a`) and the
headers in `eva2_mac/third_party/angle/include`.

Later on 26 December 2026, after changes to the settings, messages, saves, updater and packaging: `app/tests/run.sh` without a fault (183 checks). `tools/build_apk.sh`
was tried with small stand-ins for the engine and the game's files. Import takes and refuses the same 55 ZIP files as the browser version. Still not on a phone: turning
it round, calls and other apps' sound, a headset that comes or goes, the file chooser, a memory warning, and the new start for the title.

The APK of 12:08 that day has all of this, with the repairs of the engine (sound, windows, memory, damaged files, gamepads). `check_apk` in both languages without a fault, every
name that `libeva2.so` offers is in the app's code, `compare.cpp` three games of 3,000 frames without a difference, `sound.cpp` and `damaged.cpp` without a fault.
`engine.cpp` and `jni.cpp` also ran in a Java process on the Mac, with stand-ins for Android's window and sound.

The APK of 13:19 that day has the repairs for even pictures ("Even pictures" in `../eva2_psp/README.md`). `check_apk` in both languages without a fault, `compare.cpp` 1,800 frames
without a difference, `screens.cpp`, `fingers.cpp`, `presses.cpp` and `unlocks.cpp` without a fault. The time at which a picture is shown was only worked out, not seen on a phone.

New in the APK of 26 December 2026, 16:54 ("Quicker answers" in `../eva2_psp/README.md`): in menus, messages and timing checks a picture is shown as soon as it is finished, not 25 ms after its
refresh; the sound's reserve goes below 33 ms only if the phone has left enough over, and stays there once it ran out (never below 33 since the APK of 27 December); circle and triangle count as soon as a walk ends. The same holds for the changes of that
afternoon ("Smoother motion" there). `check_apk` in both languages without a fault. It had to learn that the disc is read by a thread of its own: it now
waits for the next frame like the game, or it takes nearly every file for a wrong one. All 2,071 files in the APK were also compared byte by byte without the app's code. `sound.cpp`, `presses.cpp` and `disc.cpp` without a fault. Still never on a phone.

The APK of 27 December 2026, 3:24, is version 1.2 like the other two apps. Only the number is new: every other file in it is the one of 1.1, and `check_apk` found no fault in either language. It has the same key.

New in the APKs of 27 December 2026, 23:07 (Spanish: 23:08), version 1.4: the repairs of "Memory that is no longer there" in `../eva2_psp/README.md`. The same key. Tested: `check_apk` in the three languages and `check_hd` for both without
a fault; the ordinary one in the emulator from the title through the opening of scenario 1. On a gamepad the right button (B) confirms, so `adb shell input gamepad keyevent KEYCODE_BUTTON_B`; A goes back. Not tried: the Spanish one in
the emulator, a save loaded on Android, a real phone.

New in the APK of 27 December 2026, 10:15, version 1.3: a voice that is cut off by a press fades out without a click, and the renderer keeps what did not change since the last picture (`../eva2_mac/README.md`, at the end). The same key.
Tested: `check_apk` in both languages, `check_hd` and `app/tests/run.sh` (188 checks) without a fault. In the emulator it went over version 1.2 as an update, and from the title into scenario 1. The emulator drew without a graphics chip this time,
9 to 15 pictures a second with 1.2 and 10 to 15 with 1.3, so it says nothing about a phone's speed. Still never on a real phone.

New in the APK of 27 December 2026, 1:48: the sound no longer has holes when the game's sound thread is late ("Phones: crackling sound and late pictures" in `../eva2_psp/README.md`), its reserve never goes below 33 ms, and
*Picture size* begins with **Automatic** ("Automatic picture size" there).
Tested on the Mac: `check_apk` in both languages, `check_hd`, `picture_size.cpp` and `app/tests/run.sh` (188 checks) without a fault.

**The app ran on Android for the first time that night**, in Android Studio's emulator (Android 17, 16 KB pages): title, messages, OPTIONS, the settings and scenario 1 up to Misato's car at 60 pictures a second, with gamepad
buttons and touch. The size went from 2x to 3x by itself and was remembered after a restart. A few gaps in the sound came while loading, on a Mac that was busy. To do it again: start the emulator with
`-read-only -no-window -no-snapshot`, so the virtual phone stays as it was, install with `--no-incremental`, and `adb shell wm density 480`, or it counts as a tablet and stays upright.
Found there and not repaired: after a touch, the arrow keys of a keyboard light the whole panel instead of a button, and Enter then does nothing in a message; touch and a gamepad's buttons work
(`shade` and `column` in `Panels.show` take the focus, because they can be clicked). Still never on a real phone.
