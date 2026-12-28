# Neon Genesis Evangelion 2: Master Edition

The PSP game *Evangelion 2: Another Cases* in English and Spanish, recompiled to run in a browser and as an app for the
Mac, Windows and Android. Two scenarios and other material that only the PS2 version had are in it as well.

**Play it in the browser** at [eva.ayanami.date](https://eva.ayanami.date/), or **download the app** for the
[Mac](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.dmg),
[Windows](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-Setup.exe) or
[Android](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.apk).
In Spanish it is an app of its own, for the [Mac](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES.dmg),
[Windows](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES-Setup.exe) or
[Android](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES.apk).
The site and the apps are complete: you need nothing else to play.

This repository has the code, the translation and the tools they are made with. The game's own files are not among them.

## What this edition has

- **English throughout:** story, menus, help and most lettering in pictures. Japanese can be chosen as well.
- **Spanish:** story, menus, help, battle screens and title cards. Other lettering in pictures stays English. In the browser
  you choose it like the other languages; the Spanish app stands beside the ordinary one and has its own saves.
- **20 scenarios:** the 18 of the PSP version, and "Another World" and "Toji Again" from the PS2 version.
- **Finer pictures:** sharper letters, portraits, cards and drawings, and 3D rooms drawn at full size.
- **60 pictures a second,** at the game's original speed. The original rate can be chosen in the settings.
- **Any way to play:** mouse, keyboard, gamepad or touch. The controls can be changed.
- **One kind of save:** export the saves as a ZIP file in one version and import them in another.
- **Settings in the game:** language, picture size, frame rate, sound and saves are in its own OPTIONS menu.

## Play or download

| Version | Needs | Get it |
|---|---|---|
| Browser | A current browser | [eva.ayanami.date](https://eva.ayanami.date/) |
| Mac | Apple silicon, macOS 14 or later | [Evangelion2.dmg](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.dmg) (1.64 GB) |
| Windows | Windows 10 (1607) or later, 64 bit, OpenGL 3.3 | [Evangelion2-Setup.exe](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-Setup.exe) (1.72 GB) |
| Android | Android 10 or later, arm64, OpenGL ES 3.0 | [Evangelion2.apk](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.apk) (1.74 GB) |
| Mac, in Spanish | The same | [Evangelion2-ES.dmg](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES.dmg) (1.68 GB) |
| Windows, in Spanish | The same | [Evangelion2-ES-Setup.exe](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES-Setup.exe) (1.75 GB) |
| Android, in Spanish | The same | [Evangelion2-ES.apk](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-ES.apk) (1.78 GB) |

All versions are listed under [Releases](https://github.com/waifwu/Evangelions/releases).

### Installing an app

The apps are not signed with an Apple or Microsoft certificate, so your system asks before the first start. The Spanish
apps install the same way; their files have `-ES` in the name.

- **Mac:** open `Evangelion2.dmg` and drag the app to Applications. If macOS refuses to open it, go to System Settings >
  Privacy & Security and choose Open Anyway.
- **Windows:** run `Evangelion2-Setup.exe`. If Windows warns, choose "More info", then "Run anyway". It installs for you
  alone and needs no administrator.
- **Android:** open `Evangelion2.apk` on the phone and allow your browser or file manager to install apps when asked. Keep
  about 3.5 GB free while it installs; you can delete the downloaded file afterwards.

### New versions and saves

The apps look for a new release by themselves and tell you when there is one. "Check for Updates" in OPTIONS asks at once.
Install the new version over the old one; saves and settings stay.

Export Saves in OPTIONS writes a ZIP file that every version can import, so you can move from the browser to an app and back,
or between the ordinary app and the Spanish one.

### In a phone's browser

Start Game fills the screen and turns it sideways by itself. An iPhone allows neither, so the page turns the picture there.
Open the game from the Home Screen to get rid of Safari's bars.

## Controls

These keys work in the browser, on the Mac and on Windows. They can be changed in the settings.

| Key | What it does |
|---|---|
| WASD or arrows | Move |
| Enter, Space or X | Confirm |
| Esc, Backspace or Z | Back |
| V | Menu |
| C | Square button |
| Q and E | L and R |
| Shift | Walk slowly |
| F | Fullscreen |
| M | Settings |

The mouse can do everything too: click a row to choose it, click the floor to walk there, click a person to talk. Gamepads
work in every version, and phones show touch buttons.

## What is in the folders

| Folder | What it is |
|---|---|
| [eva2_psp](eva2_psp/README.md) | The browser version, and the base of all others: translation, tools, pages and the changed engine |
| [eva2_psp/pages_build](eva2_psp/pages_build/README.md) | Makes the copy for Cloudflare Pages that is online at eva.ayanami.date |
| [eva2_mac](eva2_mac/README.md) | The Mac app |
| [eva2_windows](eva2_windows/README.md) | The Windows app and its installer |
| [eva2_android](eva2_android/README.md) | The Android app |
| eva2_script | Five files that the tools in `eva2_psp` read: the corrected English of the PS2 version, and code for its pictures and lettering |

## Building it yourself

You only need this to change something. It takes your own discs, since the game's files are not in the source.

It was all made on a Mac with Apple silicon, with Emscripten, CMake, Ninja and Bash from Homebrew. Only step 1 has been
tried from a fresh copy of this repository.

1. Get the recompiler's other half, and add this game's changes to it:

   ```bash
   eva2_psp/psp-web-recomp/scripts/setup.sh --no-emsdk
   git -C eva2_psp/psp-web-recomp/PSPRecomp apply ../../patches/psprecomp-eva2psp.patch
   eva2_psp/psp-web-recomp/scripts/build_tools.sh
   ```

2. Put in what the source does not have (the table below).
3. Write the English text and the pictures into the game's files:
   [The master build](eva2_psp/README.md#the-master-build-english-and-ps2-material-in-the-port).
4. Translate the program to C++ and build the page:

   ```bash
   eva2_psp/rebuild.sh --generate
   ```

5. Try your build: double-click `eva2_psp/Play Another Cases.command` on a Mac and keep its window open, or run the line
   below, then open <http://localhost:8613/>.

   ```bash
   eva2_psp/psp-web-recomp/scripts/serve.sh eva2psp 8613
   ```

6. For an app, go on with the README in its folder. The apps use the files of the browser version.
   [A new version](eva2_mac/README.md#a-new-version) says how a release is made.

### What is not in the source

| Missing | Where it belongs | Where it comes from |
|---|---|---|
| Disc images | `eva2_psp/disc` | Your own discs: ULJS00061 (PSP), SLPS-25299 (PS2) |
| The game's files and program | `eva2_psp/psp-web-recomp/games/eva2psp`, `eva2_psp/native` | Taken from the PSP disc, see [eva2_psp](eva2_psp/README.md) |
| The program translated to C++ | `eva2_psp/psp-web-recomp/profile/generated` | Step 4 |
| `PSPRecomp` | `eva2_psp/psp-web-recomp/PSPRecomp` | Step 1 |
| The opening movie | `eva2_psp/web/opening.mp4` | Converted from the PS2 disc, see [eva2_psp](eva2_psp/README.md) |
| The finer pictures, packed | `eva2_psp/build/hd` | `build_hd_*.py` and `hd_pack.py` in `eva2_psp/tools` |
| Your own builds | `eva2_psp/pages`, and `build` in each app's folder | `eva2_psp/pages_build/make_pages.py`, and `tools` in each app's folder. The finished apps are under [Releases](https://github.com/waifwu/Evangelions/releases) |
| The PPSSPP page, a fallback | `eva2_psp/ppsspp-web` | Named in [eva2_psp](eva2_psp/README.md) |

The other READMEs are working notes, written along the way for one Mac. Some paths in them exist only there. They also
name `eva2_recomp`, `check_report` and `pictures_for_image_gen`, which are not part of this edition.

## From others

The recompiler is [psp-web-recomp](https://github.com/snuri00/psp-web-recomp) by Samir Nuri (MIT). It is here with the
changes made for this game, its license beside it. The Mac app draws through
[ANGLE](https://chromium.googlesource.com/angle/angle).

*Evangelion 2* belongs to its owners. This is an unofficial fan project.
