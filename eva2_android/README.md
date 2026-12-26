# Evangelion 2 · Another Cases for Android

The translated game of `../eva2_psp` as a native app (arm64, Android 10 or later, OpenGL ES 3.0). It opens straight into the
game. Everything is in the APK, which is 1.5 GB for that reason; the app reads the game's files right there and unpacks nothing.

## On the phone

Turn on USB debugging, connect the phone, then:

    tools/install.sh

Or copy `build/evangelion2.apk` to the phone and open it there. It then takes twice its size until the copy is deleted.

The three lines at the upper left, or the phone's back button, open the settings: picture size, frame rate, sound, touch
buttons, what the fingers do, and saves as a ZIP file (the browser version's export can be imported). "Speed" shows
measurements during play. The list of saves can delete one: the Delete button, △ on a gamepad or Del on a keyboard.

Where the black beside or below the picture is too narrow for the touch buttons, the picture gets a little smaller and moves
aside, as in the browser version. Buttons and stick keep clear of the hole for a camera.

If the phone is full, the app says that nothing was saved, and the old save stays. If the phone resets its graphics, the game
cannot go on; the app says so and goes back to the title.

On a gamepad the right button chooses and the lower one goes back, in the game and in its messages and lists. With Sound on,
the app takes the phone's sound while it is in front and gives it back when you leave it.

## Building

    tools/build_native.sh     # the engine: build/native/libeva2.so
    tools/build_apk.sh        # the app: build/evangelion2.apk

They need the Android SDK with an NDK, CMake, Ninja and Android Studio's Kotlin compiler, and download nothing.

- `native/`: window, frame timing, sound, touch buttons and controls. The game and its engine are read from
  `../eva2_psp/psp-web-recomp`; `tools/carry_over.py` puts the phone's parts in and stops if a place it changes has changed.
  `controls.cpp`, `touchpad.cpp` and `story.cpp` follow `web/controls.js`, `touch.js`, `unlocks.js` and `pauses.js`.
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
| `saves.cpp` | saving on a disk that is really full |
| `check_apk.cpp`, `check_hd.cpp` | every file of the game in the APK against the original; every finer picture unpacked with the phone's code |

`app/tests/run.sh <folder>` runs the settings, the messages, the list of saves and the handling of keys with the Android classes
that Android Studio draws its previews with (half a minute), and leaves pictures of them in the folder.

Checked on 25 December 2026, with the APK of 19:50 that day, the first with the smooth room camera (`../eva2_psp/README.md`,
"The room camera turns smoothly"): all of these, without a fault; `compare.cpp` in three games of 2,600 frames, none of which came to a room.
A walk through the bedroom in this engine, built for the Mac, turned the camera as the formula says. **The app has not run on a phone or in an
emulator yet.** Only there can be seen: picture and sound, speed and heat, vibration, a real gamepad and camera hole, a graphics
reset, the picture behind the settings after coming back, and whether the sound drops out while a room loads.
