# Neon Genesis Evangelion 2: Master Edition

The PSP game *Evangelion 2: Another Cases* in English, recompiled to run in a browser and as an app for the Mac, Windows
and Android. Two scenarios and other material that only the PS2 version had are in it as well.

Play in the browser at **[eva.ayanami.date](https://eva.ayanami.date/)**, or download the Mac, Windows or Android app
from [Releases](https://github.com/waifwu/Evangelions/releases/latest).

**The game itself is not in this repository.** Here are the code, the translation and the tools. To build from source
you need your own discs.

## What this edition has

- **English throughout:** story, menus, help and most lettering in pictures. Japanese can be chosen as well.
- **20 scenarios:** the 18 of the PSP version, and "Another World" and "Toji Again" from the PS2 version.
- **Finer pictures:** sharper letters, portraits, cards and drawings, and 3D rooms drawn at full size.
- **60 pictures a second,** at the game's original speed. The original rate can be chosen in the settings.
- **Any way to play:** mouse, keyboard, gamepad or touch. The controls can be changed.
- **One kind of save:** export the saves as a ZIP file in one version and import them in another.
- **Settings in the game:** language, picture size, frame rate, sound and saves are in its own OPTIONS menu.

## The versions

| Version | Needs | Download |
|---|---|---|
| [Browser](eva2_psp/README.md) | A current browser | [eva.ayanami.date](https://eva.ayanami.date/) |
| [Mac](eva2_mac/README.md) | Apple silicon, macOS 14 or later | [Evangelion2.dmg](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.dmg) (1.64 GB) |
| [Windows](eva2_windows/README.md) | Windows 10 (1607) or later, 64 bit, OpenGL 3.3 | [Evangelion2-Setup.exe](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2-Setup.exe) (1.72 GB) |
| [Android](eva2_android/README.md) | Android 10 or later, arm64, OpenGL ES 3.0 | [Evangelion2.apk](https://github.com/waifwu/Evangelions/releases/latest/download/Evangelion2.apk) (1.74 GB) |

Each app holds the whole game and takes 1.6 to 1.7 GB. They are not signed with an Apple or Microsoft certificate: on a
Mac allow the first start in System Settings > Privacy & Security, and on Windows choose "More info" and "Run anyway".

**On a phone's browser,** Start Game fills the screen and turns it sideways by itself. An iPhone allows neither, so the
page turns the picture there. Open the game from the Home Screen to get rid of Safari's bars.

## Playing in the browser

After a build, double-click `eva2_psp/Play Another Cases.command` on a Mac and keep its window open, or run:

```bash
eva2_psp/psp-web-recomp/scripts/serve.sh eva2psp 8613
```

Then open <http://localhost:8613/>.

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

The mouse can do everything too: click a row to choose it, click the floor to walk there, click a person to talk.

## What is in the folders

| Folder | What it is |
|---|---|
| [eva2_psp](eva2_psp/README.md) | The browser version, and the base of all others: translation, tools, pages and the changed engine |
| [eva2_psp/pages_build](eva2_psp/pages_build/README.md) | Makes the copy for Cloudflare Pages, which loads files ahead |
| [eva2_mac](eva2_mac/README.md) | The Mac app |
| [eva2_windows](eva2_windows/README.md) | The Windows app and its installer |
| [eva2_android](eva2_android/README.md) | The Android app |
| eva2_script | Five files that the tools in `eva2_psp` read: the corrected English of the PS2 version, and code for its pictures and lettering |

## Building

It was all made on a Mac with Apple silicon, with Emscripten, CMake, Ninja and Bash from Homebrew. Only step 1 has been
tried from a fresh copy of this repository.

1. Get the recompiler's other half, and add this game's changes to it:

   ```bash
   eva2_psp/psp-web-recomp/scripts/setup.sh --no-emsdk
   git -C eva2_psp/psp-web-recomp/PSPRecomp apply ../../patches/psprecomp-eva2psp.patch
   eva2_psp/psp-web-recomp/scripts/build_tools.sh
   ```

2. Put in what is left out here (the table below).
3. Write the English text and the pictures into the game's files:
   [The master build](eva2_psp/README.md#the-master-build-english-and-ps2-material-in-the-port).
4. Translate the program to C++ and build the page:

   ```bash
   eva2_psp/rebuild.sh --generate
   ```

5. For an app, go on with the README in its folder. The apps use the files of the browser version.

### What is left out

| Left out | Where it belongs | Where it comes from |
|---|---|---|
| Disc images | `eva2_psp/disc` | Your own discs: ULJS00061 (PSP), SLPS-25299 (PS2) |
| The game's files and program | `eva2_psp/psp-web-recomp/games/eva2psp`, `eva2_psp/native` | Taken from the PSP disc, see [eva2_psp](eva2_psp/README.md) |
| The program translated to C++ | `eva2_psp/psp-web-recomp/profile/generated` | Step 4 |
| `PSPRecomp` | `eva2_psp/psp-web-recomp/PSPRecomp` | Step 1 |
| The opening movie | `eva2_psp/web/opening.mp4` | Converted from the PS2 disc, see [eva2_psp](eva2_psp/README.md) |
| The finer pictures, packed | `eva2_psp/build/hd` | `build_hd_*.py` and `hd_pack.py` in `eva2_psp/tools` |
| Finished builds | `eva2_psp/pages`, and `build` in each app's folder | `eva2_psp/pages_build/make_pages.py`, and `tools` in each app's folder |
| The PPSSPP page, a fallback | `eva2_psp/ppsspp-web` | Named in [eva2_psp](eva2_psp/README.md) |

The other READMEs are working notes, written along the way for one Mac. Some paths in them exist only there. They also
name `eva2_recomp`, `check_report` and `pictures_for_image_gen`, which are not part of this edition.

## From others

The recompiler is [psp-web-recomp](https://github.com/snuri00/psp-web-recomp) by Samir Nuri (MIT). It is here with the
changes made for this game, its license beside it. The Mac app draws through
[ANGLE](https://chromium.googlesource.com/angle/angle).

*Evangelion 2* belongs to its owners. This is an unofficial fan project.
