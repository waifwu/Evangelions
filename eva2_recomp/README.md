# Evangelion 2, recompiled for the browser

Your disc (SLPS-25299) turned into a web page by ps2-web-recomp: the game's own machine code is
translated to C++ and compiled to WebAssembly, and the rest of the PS2 is emulated around it.
Everything is served from this Mac to this Mac.

This is the experimental port. For the plain emulator version, use `../eva2_browser`.

## Play

1. Double-click `Play Evangelion 2 (port).command`. A Terminal window opens, then Chrome.
2. Click **Start** on the page. That also turns on sound.

Keep the Terminal window open while you play. Close it to stop.

`Play Evangelion 2 in English (port).command` does the same for the English fan translation
(see "English version" below).

| PS2 | Keyboard |
|---|---|
| Circle (confirm) | X |
| Cross (cancel) | Z |
| Triangle / Square | S / A |
| D-pad | Arrow keys |
| Left stick (walks the Eva on the battle map) | I J K L |
| Right stick | 8 4 5 6 |
| Start / Select | Return / Backspace |
| L1, R1, L2, R2 | Q, W, 1, 2 |
| Fullscreen | F |

Memory card saves are kept by Chrome for `http://localhost:8620`. **Menu → Export card** saves the card
as a file (PCSX2's format), and **Import card** loads one back. The English version runs at
`http://localhost:8630` and so has its own card; a card exported from one loads in the other.

## What was tested

Muted, in an app's built-in browser (Chromium), on this Mac: boot, Bandai logo, opening movie,
title with music, new game, story scenes, the first battle's map and its first 3D cut. The story,
title and battle map held 60 frames per second.

Without a window (the same translated code): the whole first episode with its 3D combat scenes,
formatting the card, saving, loading that save from a fresh boot, episode 2 and the start of free mode.

Free mode reaches one function the translation never saw (0x15D018), on either disc. The page runs
it in its slower interpreter and has the server note it in `games/eva2/entries.txt` for the next
rebuild. Seen on the English page: a save loaded, the function was interpreted and noted, and free
mode's first room came up at 60 frames per second.

Not tested: your own Chrome, saving in the page (loading an imported card works), free mode beyond
its first room, later chapters, gamepads.

## English version

The fan translation by basilrum (https://github.com/basilrum/eva2_ps2_eng_translation, v1.1) is a
patch for this exact disc image. It changes the game's text, tables and pictures but none of its
code, so the port's translated code runs it without a new translation: the English page is the
Japanese page with the English program's data in place of the Japanese one, and the launcher
remakes it after a rebuild.

One exception. Before it uses the translated code of a loaded module (`PROG/*.BIN`), the port
checks that the module in memory is the one that was translated, 16 KiB at a time, and that check
takes in some of the module's text. For `TITLE`, `BATTLE` and `FREE` the text sits in other 16 KiB
pieces than the code, so nothing changes. `MINIGAME` and `ENDING` are smaller than one piece, so on
the English disc they no longer pass and should run in the page's slower interpreter instead. That
follows from the check table; neither module was reached in a test. Giving them translated code
needs a rebuild that takes in the English copies of those two modules, which was not tried here.

- `../eva2_english_patch/nge2_english.xdelta` is the patch as downloaded (md5
  `a58c9ca79272a341a847abffde7ee081`).
- `../eva2_browser/disc/evangelion2_english.iso` is the patched image (md5
  `de86078fff0e757de8bab35799d7983a`), made with
  `xdelta3 -d -s evangelion2.iso nge2_english.xdelta evangelion2_english.iso`.
  It was then corrected in place (percent signs, choices, diary phrases and about a thousand
  lines of text), and the Latin letters of its two fonts were redrawn to be readable (md5
  `4b4cf94a1149eb3eccfba3244cda5887` at that point). What changed, the checks and the undo
  commands are in `../eva2_script/translation_check/REPORT.md`; the tools and the replaced files
  are in `../eva2_script/translation_fix`.
  Then 190 pictures that still showed Japanese or wrong English were redrawn and put in (md5
  `6ca38f9e0840e7e2a559c23431931ee4` at that point). The list, what was seen in the game and the
  undo command are in `../eva2_script/image_check/REPORT.md`; the tools are in
  `../eva2_script/image_fix`.
  Last, 147 more lines from a second script review were put in. It now has md5
  `74e702c925af1b50dbfab98744cf471f`. See "Second review" in
  `../eva2_script/translation_check/REPORT.md`; the lines and the replaced files are in
  `../eva2_script/review_fix`.
- `ps2-web-recomp/games/eva2/data-english` holds its files, taken out with
  `python3 scripts/vdisc.py extract <english image> games/eva2/data-english --share games/eva2/data`.
  The 876 files the patch leaves alone (voices, movie, music) are shared with the Japanese folder
  and take no room of their own.

Tested without a window, with no interpreter allowed: the options menu, and a new game through the
story and the first battle with its 3D combat scenes, all in English. With the interpreter allowed:
a save made on the Japanese disc loaded and continued into episode 2 and the first room of free
mode. In the page: a new game as far as the first story scenes, and that same save loaded and
continued into free mode's first room. Minigames, the ending and everything later are not tested. The patch's author reports freezes on some dialogue; those would
freeze here too.

## Changes made to ps2-web-recomp

Saved as `eva2-runtime-changes.patch` (against commit 36006f7):

- **Disc streaming** (`runtime/src/iop/cdvd.cpp`, `runtime/src/iop/kernel.hpp`): the I/O processor's
  `sceCdSt*` calls, which the game's sound driver uses to stream from the disc (character voices in
  `VOICE/VOICE.002`). Without them the title screen was silent and ran at half speed.
- **Quieter log** (`runtime/src/memory.cpp`): an unmapped memory access is logged once per place in
  the code. The game touches an address just past its scratchpad every frame; logging each one slowed
  the page to a few frames per second.

Saved as `eva2-data-folder.patch`:

- **Play from the game's files** (`scripts/vdisc.py`, new, and `scripts/serve.py`): `vdisc.py` takes
  every file out of the disc image into a folder, and `serve.py` serves that folder to the page as
  the same image, byte for byte. The built page is unchanged.

Game-specific setup in `ps2-web-recomp/games/eva2`:

- `windows.txt` declares the area at 0x1F00000 where the game loads its extra code (`PROG/*.BIN`:
  title, battle, free mode, minigame, ending).
- `overlays/01F00000_*.bin` are copies of those five files from the disc, so all of them are translated.

## Rebuild

- `./rebuild.sh` rebuilds the web page, for example after changing the runtime (several minutes).
- `./rebuild.sh --full` translates the game again, plays it headless to find code reached through
  pointers, and builds everything (about 17 minutes). Run it after playing if the server recorded new
  entry points in `games/eva2/entries.txt`. It needs the disc image at `games/eva2/disc.iso`.

It uses Homebrew's bash, CMake, Ninja and Emscripten 7, which are installed. The project pins
Emscripten 6.0.11; with version 7 one file needs `-include cstdlib`, which `rebuild.sh` adds.

## Keep in mind

- The port plays from `ps2-web-recomp/games/eva2/data`: the disc's 1,278 files under `files/`, the
  disc's own directory sectors under `gaps/`, and `layout.txt`, which says where each piece sits.
  The page asks the server for the pieces it needs as it plays; it never loads the whole disc.
- The disc image is no longer needed to play. If the `data` folder is missing, the launcher falls back
  to `../eva2_browser/disc/evangelion2.iso` through the link `games/eva2/disc.iso`.
- The image is still needed for `./rebuild.sh --full`, for the emulator version in `../eva2_browser`,
  and for patching. The folder makes the identical image again (md5
  `cbe94757814172a7f210ca167154db0a`), from inside `ps2-web-recomp`:
  `python3 scripts/vdisc.py iso games/eva2/data games/eva2/disc.iso`.
  `python3 scripts/vdisc.py verify games/eva2/data` checks the folder is still whole.
- The generated code, the built pages, the copied `PROG` files and the `data` and `data-english`
  folders are translations and copies of the game. Keep them on your own machine; do not publish them.

ps2-web-recomp: https://github.com/snuri00/ps2-web-recomp (MIT)
