# Evangelion 2: Another Cases (PSP) — master version groundwork

The English master build uses the PSP edition (disc ID ULJS00061, v1.01) and material
from the PS2 version. It is finished and out: online at [eva.ayanami.date](https://eva.ayanami.date/), and as apps for the
Mac, Windows and Android under [Releases](https://github.com/waifwu/Evangelions/releases/latest). These are the working
notes behind it, written along the way; where a dated passage says that something is not in the apps, it was so on that day.

To play a build of your own on a Mac, double-click **Play Another Cases.command** to open
the title screen. Keep the server window open while you play.
The PPSSPP fallback still uses the original Japanese disc.

## What is here

| Item | What it is |
|---|---|
| `disc/another_cases.iso` | The disc image, unpacked from the zip in Downloads (sha256 `63c402ae…883dd`) |
| `native/EBOOT.dec.bin` | The game program, decrypted (sha256 `63a0f587…280af`). A relocatable PSP module named `USER_MAIN` |
| `native/EBOOT.reloc.elf` | The same with its 18,782 relocation words applied for load address 0, for disassemblers |
| `native/inventory.json` | Sections, segments, import tables and path strings |
| `native/imports.json` | All 165 imported system functions in 19 libraries, named by hash check |
| `native/ghidra/` | Ghidra 12.2 project `eva2psp`; `dump/` has function, call and reference tables. 9,677 functions lie in the code section; the list's other 2,155 entries are false ones Ghidra made in data it took for code (plus 149 import stubs) |
| `work/` | PPSSPP settings backup, the one-run settings file and logs from the dump and the builds |
| `psp-web-recomp/` | Clone of `snuri00/psp-web-recomp` at `37826ab`, with its `PSPRecomp` dependency, the translated game (`profile/generated/eva2psp`), the extracted disc (`games/eva2psp/root/disc`) and the web build (`build/web-eva2psp`) |
| `patches/psp-web-recomp-eva2psp.patch` | The changes made to that clone's runtime for this game (`git apply` it on a fresh clone) |
| `patches/psprecomp-eva2psp.patch` | The same for `PSPRecomp` inside it: one translation for two programs (`--alternate`), see "In Japanese"; the clock that is looked at in nested calls; memory accesses at its edge |
| `rebuild.sh` | Rebuilds the recompiled page with the Homebrew Emscripten |
| `pages_build/` | Makes `pages/`, the copy of the browser version for Cloudflare Pages that is online at `eva.ayanami.date`, with files fetched ahead; see its README |
| `ppsspp-web/site/` | The unofficial PPSSPP WebAssembly page, copied from `root-hunter.github.io/ppsspp-web` on 2026-12-18. `another_cases.iso` in it is a link to `disc/` |

## How the program was obtained

PPSSPP 2.0 wrote it during one boot of the disc, started with `--appendconfig work/dump_eboot.ini`
(`[General] DumpFileTypes = 1`). PPSSPP's own `ppsspp.ini` was restored from
`work/ppsspp.ini.before` afterwards. PPSSPP also rewrote its `controls.ini` (no copy was taken
beforehand) and left a shader cache file for this game.

The rest used the tools of the Fate/EXTRA project in `/Users/h009/src/fateextra/tools`:

```sh
python3 tools/native_inventory.py native/EBOOT.dec.bin -o native/inventory.json
python3 tools/prx_relocate.py native/EBOOT.dec.bin -o native/EBOOT.reloc.elf
python3 tools/nid_names.py native/inventory.json /Applications/PPSSPPSDL.app/Contents/MacOS/PPSSPPSDL -o native/imports.json
analyzeHeadless native/ghidra eva2psp -import native/EBOOT.reloc.elf -loader ElfLoader \
    -processor MIPS:LE:32:default -cspec eabi -scriptPath tools/ghidra \
    -preScript PreAnalysis.java -postScript DumpProgram.java native/ghidra/dump none
```

`analyzeHeadless` is at `/opt/homebrew/Cellar/ghidra/12.2/libexec/support/` and needs
`JAVA_HOME=/opt/homebrew/opt/openjdk@25/libexec/openjdk.jdk/Contents/Home`.

## What the program suggests

Read from the import tables and strings only. No function has been read, so none of this is observed behaviour.

- **One program.** The PS2 game loads five extra code files; this disc has no such files and one
  1.68 MB code section. It names four Sony library modules that are in `USRDIR/modules` (sound core,
  audio codec, ATRAC3plus, font) and imports the module-loading calls.
- **No movie library.** `sceMpeg` is not imported, and the disc has no movie file. The path
  `movie/MASAYUKI.pmf` is in the program but nothing on the disc matches it.
- **Text probably uses the PSP's system fonts**: `sceLibFont` is imported and no font file was found
  on the disc.
- **Saves**: the PSP save utility calls are imported, and `ms0:/PSP/SAVEDATA` is among the strings.
- **Disc reads by sector**: the string `disc0:/sce_lbn0x%x_size0x%x` is present, so files may be
  opened by position rather than by name.
- **Vector-unit code is light**: about 350 of 440,787 instructions.
- **About 4,400 Japanese strings (about 40,000 characters) are inside the program**: menus, item and
  help text, scenario names. 43 of them (character names, scenario titles) are UTF-8 rather than Shift-JIS.
- **Diary files are referenced** (`game/mw%03d.dat`) but are not on the disc.
- **Developer leftovers**: source paths (`/home/kaz/evapsp/src/psp/…`), a debug menu, and a battle
  test list naming every Angel.

### The 18 scenarios (from the title menu table)

| File | Title | About |
|---|---|---|
| `s001` | 使徒襲来 | The story as in the TV series, with the tutorial |
| `s002` | でも、この世界が好き | Shinji |
| `s003` | レイ、心の向こうに | Rei |
| `s004` | 脆いところへくちづけを | Asuka |
| `s005` | 女の戦い | Misato |
| `s006` | 人類補完計画 | Gendo |
| `s007` | 見果てぬ白昼夢 | Fuyutsuki |
| `s008` | 女は炎 | Ritsuko |
| `s009` | 若草の頃 | Maya |
| `s010` | 曖昧な空 | Hyuga |
| `s011` | コバルトスカイ | Aoba |
| `s012` | ＶＳ．ゼーレ | Kaji |
| `s013` | 心のありったけを | Toji |
| `s014` | 夢から覚めれば | Kensuke |
| `s015` | 春を見たヒト | Hikari |
| `s016` | 折れた翼 | Kaworu |
| `s017` | ニンゲンの手がまだ触れない | Pen Pen |
| `s018` | シバムラティックバランス | Hardest difficulty |
| `npcmode` | 心の補完観察 | Watch mode |

This pairs two string lists by their order (file name and title; description). The table that
links them has not been decoded. `sNNN` numbers are not the `cevNN` numbers of the event files.

## Playing it in the browser

Both were tried on 2026-12-18 with the unmodified disc, in an app's browser pane (Chromium
156, Apple M2). Each got through the logos, title, main menu and scenario select into scenario 1's
opening scene at 51 to 60 frames a second. Dialogue text was seen in the recompiled port; the
PPSSPP page was stopped at the scene's first picture. Nobody has listened to either. Saving and
anything past that first scene are untested.

Both were driven with scripted key events held for 60 to 250 ms. The browser tool's own key press
has no duration and did not register on either page, because both pages read which keys are held
when the game samples the pad. Since 2026-12-19 the recompiled port also keeps a key that was only
tapped until the game has read it, and that key press registers there. The PPSSPP page is unchanged.

### Recompiled port (the target)

The game's own code translated to C++ and compiled to WebAssembly: 475 code units (119 until 25 December 2026, see "Memory"), a 56 MB
`index.wasm`. Disc files are read on demand from `games/eva2psp/root/disc`.

```sh
./rebuild.sh                                  # about 3 minutes from scratch, under 1 after a runtime edit
psp-web-recomp/scripts/serve.sh eva2psp 8613  # then open http://localhost:8613/
```

Keys: WASD or arrows move, Enter, Space or X = circle (confirm), Esc, Backspace or Z = cross (Esc opens the menu when nothing is open; B does the same as Esc, but only a pulse check shows it),
V = triangle (the menu), C = square, Q/E = L/R, P = Start, O = Select, Shift = walk slowly, F = fullscreen,
M = settings. The mouse plays the whole game too; see "Mouse and keyboard: in the browser port", and so do fingers ("Touch controls"). These are the
keys to begin with: each can be changed in the Controls panel ("Changing the controls").

With `?timer` after the address (`http://localhost:8613/?timer`) the game runs from messages
instead of from the browser's repaint (its graphics thread always does, see "Frame pacing").
A browser slows a page it is not painting to one or two frames a second; with `?timer` the game
keeps 60 in a hidden or covered window (it uses a full processor core). Used for the checks here.
`Module.pspRemap(url)`, if the page defines it, lets a disc file be served from another address of
the same size.

What it took beyond the project's own `port.sh`:

- `native/EBOOT.dec.bin` copied in as `games/eva2psp/root/EBOOT.BIN`, so no decrypter was needed.
  The relocatable module loaded as is (107,287 relocations applied at 0x08804000).
- Fonts: `PSP_FONT_DIR` pointed at PPSSPP's bundled open fonts
  (`/Applications/PPSSPPSDL.app/Contents/Resources/assets/flash0/font`). The game can only ask for
  one of the 18: its table of font styles at 0x089BE974 has a single entry, "Japanese", and that is
  `jpn0.pgf`. `rebuild.sh` therefore takes the others out of `preload/`, which the page loads before
  it starts; `root/flash0/font` keeps them all.
- Emscripten 7.0.1 from Homebrew instead of the pinned 6.0.11. It needs `-include algorithm
  -include cstdlib`, which is why `rebuild.sh` exists; `tools/emsdk/emsdk_env.sh` is a stand-in that
  only puts Homebrew on the path.
- Of the game's 165 imports the runtime had no handler for ten (checked by function ID against
  its `hle(` and `add(` tables). Nine were added: `sceKernelAllocateFplCB`, `sceIoWriteAsync`,
  `sceIoRename`, `__sceSasSetNoise`, and stubs that return 0 for `sceUmdGetErrorStat`,
  `sceUmdDeactivate` and the three `sceUtilityNetconf*` calls. Without the first the game stopped at
  start-up. `__sceSasSetNoise` takes the sample away from the voice, because the game calls it in
  place of `__sceSasSetVoice` and then starts the voice; until 19 December 2026 the voice's previous
  sound was played again. The noise itself is made since 26 December 2026 (`NoiseSource` in `sas.cpp`); before, such a voice was
  silent. Sony's generator is not documented, so it is built like the first PlayStation's, whose 64 clocks are the same in number.
  Nobody has compared it with a real PSP by ear, and which sounds of the game use it is not known.
  The tenth, `sceUmdRegisterUMDCallBack`, still falls through to the runtime's "unimplemented,
  return 0" path and is logged once.
- `sceIoDevctl` was a stub that wrote nothing, so the game reported that no Memory Stick was
  present. It now answers the card-inserted, card-mounted, driver-state and free-space queries.
- The PSP's own messages (`sceUtilityMsgDialog`) were never shown, and every question was answered "Yes". Since 21 December
  2026 the page shows them and the player answers (see "The PSP's messages: in the browser port").
- Sound: the page's audio output received 4.08 million non-silent samples (peak 27,057 of 32,768)
  on the run into scenario 1, so music or effects are being produced. Whether they sound right is
  unchecked.

#### Memory

The game starts with 128 MB and may grow to 1 GB (`MAXIMUM_MEMORY` in `psp-web-recomp/profile/CMakeLists.txt`; 2 GB until 25 December
2026), on phones and computers alike. The browser sets the whole ceiling aside at the start, and some iPhones are said to refuse a high
one. Measured that day at a phone's size: 128 to 154 MB on the way to the map, 221 MB in scenario 1's first battle. With 450 MB more
taken on top of a battle it ran on at full speed, and a request beyond the ceiling was refused without stopping the game. Up to
256 MB of it are disc files kept for reuse (`kCacheLimit` in `webfs.cpp`). The finer pictures lie in graphics memory, up to 512 MB
(`kMaxHdTextureBytes` in `ge_gl.cpp`). Not tried: a real iPhone.

That is the game alone. The whole page process took up to 1.3 GB for some seconds: while the program loads, when a scenario starts
and when a battle starts. That was Chrome's compiler. It compiles functions that get busy a second time for speed, several at once,
and a code unit is one function, then of up to 390 KB. Since 25 December 2026 a unit holds 4 KB of the PSP's program instead of 16
(the last number in `scripts/generate.sh`) and is at most 130 KB. The runtime has room for 512 units
(`kGeneratedUnitFastCapacity`), so 2 KB would be too small. Measured from the title over the opening into scenario 1's first battle,
with a window of a phone's size, in Chrome on an M2 (macOS's own record of the highest footprint):

| | Before | After |
|---|---|---|
| Highest, version on port 8613 | 1208 to 1264 MB | 778 MB |
| Highest, copy for Cloudflare | 1271 to 1297 MB | 801 to 824 MB |
| At the end, in the battle | 667 to 748 MB | 714 to 734 MB |
| A picture in battle, half of them under | 3.6 ms | 3.9 to 4.1 ms |
| From the page's start to scenario 2's bedroom | 18.8 s | 16.4 s |

The speed was 100% before and after, also with the page slowed four times. Browser tools that record what a page loads (Playwright
does) add some hundred MB of their own; measure memory without them. Brought nothing: not keeping the unpacked program in Cache
Storage. The state before is in `work/before_small_pieces`.

#### Loading and audio

The web build puts a content hash in the URLs for `index.js` and `index.wasm` after linking.
The browser can reuse the script and the page keeps the current Wasm response in Cache Storage.
Emscripten checks the content hash of `index.data` before reusing its copy in IndexedDB.
If browser storage is unavailable the game can still download the files. Saves use a separate
database (see "Keeping the saves: in the browser port"). Clearing all site data can delete saves, so export them first.

`rebuild.sh` and `serve.sh` keep packed copies (`.gz`) of `index.wasm`, `index.data`, `index.js` and
`hd/index.bin` (`compress_page` in `scripts/common.sh`), 12.6 MB instead of 62.9 MB for the four.
`serve.py` does not send a copy that is older than its file. It keeps a connection open for the
next request: a walk from the start page into Shinji's room made 178 requests over 8 connections.

The audio queue starts with about 83 ms of sound. Every ten seconds in which enough was left at the worst moment
reduce the target by one game frame down to 50 ms and by half a one from there to 33 ms at the
least (see "Quicker answers"). A shortage adds a frame up to
100 ms. On phones and tablets it starts with 100 ms and stays between 67 and 150 (see "Phones"). Muting discards queued samples, softly.
The `?profile` display reports queued audio, what is aimed at, the number of underruns, and what was repeated or left out to avoid one.
It does not measure the output device's own delay.

Sound used to run out several times on the way into a scenario. Reading the disc was not the cause:
a read of a second did not interrupt it. Chrome compiles a piece of WebAssembly when it is first
called, and a new scene called several of the then 119 code units for the first time, 35 to 47 ms each in
the profile. `profile/host/warm_units.cpp` now calls every unit once on a thread of its own after the start,
with an entry number none of them has, so no game code runs. On an M2 that takes 3 to 5 seconds (up
to 13 with the machine busy), and is normally over before the title appears.

| Page load to scenario 2's first room, 19 December 2026 | Underruns in each run | Longest pause in the sound, best and worst run |
|---|---|---|
| Without the thread | 3, 7, 6, 7 | 407 and 718 ms |
| With it | 0, 0, 1, 3, 1, 6, 1, 0 | under 45 and 759 ms |

The runs with 3 and 6 were on a busy Mac (builds and other test browsers). In the two runs where it was recorded
(1 and 6 underruns), every pause fell where Chrome had stopped asking the page for new pictures,
which the game cannot prevent. The thread costs 26 MB of the game's memory and about 80 MB in all.

The graphics thread catches up for up to a second when it is late, but only while the page is hidden.
On a visible page it stops after 50 ms and shows a picture. Ordinary tab changes were no problem
before or after this (20 tried, no still picture longer than 49 ms); it matters when the thread itself was
held up.

The sound decoder compares a block's flag byte with 3 and 6 as whole numbers, not bit by bit. All 54
sound banks on the disc use only the flags 0, 1, 2, 3, 6 and 7, for which that is right.

Run these checks from `psp-web-recomp/` to test the server, simulate audio playback at
44.1 and 48 kHz, including a pause in the supply of new samples, and compare the reverb with its formula.

```sh
python3 -B scripts/test_serve.py
node scripts/test_audio.mjs
c++ -std=c++20 -O2 -I profile/host scripts/test_reverb.cpp -o /tmp/test_reverb && /tmp/test_reverb
```

The native test runner (`port.sh --native`) was not built.

### PPSSPP in the browser (the fallback)

```sh
python3 -I psp-web-recomp/scripts/serve.py ppsspp-web/site 8640   # then open http://localhost:8640/
```

Library, Library options, type `http://localhost:8640/another_cases.iso`, Download, then Play. The
page keeps its own 850 MB copy of the disc in browser storage. X is circle (confirm).
It is a third party's prebuilt copy of PPSSPP taken from that author's GitHub Pages site, not a
release and not built here from source. GitHub reports the repository's licence as one it does not
recognise. The emulator files are `build-wasm/PPSSPPSDL.wasm` (17.6 MB, sha256 `88111ce2…2a157`),
`.data` (22.4 MB) and `.js` (0.4 MB). The page needs the cross-origin isolation headers that
`serve.py` sends. It has relay, shared-session, account and demo-catalogue features; none was used,
and every request the page made in the test went to localhost. It installs a service worker.

## The master build: English and PS2 material in the port

The recompiled port's disc folder (`psp-web-recomp/games/eva2psp/root/disc`) and its copy of the
program (`.../root/EBOOT.BIN`) are no longer the Japanese originals. The text below is rebuilt by
script from untouched inputs: the text files copied to `build/orig`, the decrypted program in
`native/EBOOT.dec.bin`, `pairs_now.csv` of the corrected PS2 translation, the two tables of
English made for this build (`text/psp_translation.csv`, `text/psp_program.csv`; see "Text
translated for this build"), and the tables of later rewording (`text/edit_*.csv`; see "Editing
and translation check"), applied in the order given.

```
python3 -I tools/build_english.py --stop-voice-pages \
        ../eva2_script/translation_fix/pairs_now.csv build/orig \
        psp-web-recomp/games/eva2psp/root/disc build/report text/psp_translation.csv \
        text/edit_1_script.csv text/edit_2_script.csv text/edit_3_script.csv \
        text/edit_4_script.csv text/edit_5_script.csv text/edit_6_script.csv \
        text/edit_7_script.csv text/edit_8_script.csv text/edit_9_script.csv \
        text/edit_10_script.csv text/edit_11_script.csv text/edit_12_script.csv \
        text/edit_13_script.csv
python3 -I tools/build_program.py ../eva2_script/translation_fix/pairs_now.csv native/EBOOT.dec.bin \
        text/short_names.csv build/program/EBOOT.english.bin build/report text/psp_program.csv \
        text/edit_1_program.csv text/edit_2_program.csv text/edit_3_program.csv \
        text/edit_4_program.csv text/edit_5_program.csv text/edit_6_program.csv \
        text/edit_7_program.csv text/edit_8_program.csv text/edit_9_program.csv \
        text/edit_10_program.csv text/edit_11_program.csv text/edit_12_program.csv
# the end titles of the two PS2-only scenarios, which the next step puts into game/staff.har ($P as below: Python with numpy)
$P -I tools/end_titles.py build/drawn_pictures build/english_pictures build/scenarios/titles
# the two PS2-only scenarios (see "PS2-only scenarios: in the menu"), the letter spacing
# (see "Letter spacing"), the voiced lines (see "Voiced lines"), the key names (see "Key names in the
# game's text"), the lists that go round (see "Lists that go round"), the captions (see "Captions: what
# somebody is doing"), the columns (see "Cards with columns"), the shorter waits (see "Shorter waits"), the fight
# against Tabris (`tools/old_map.py`), the smooth room camera (`tools/steady_camera.py`), buttons that count as soon as a walk ends (`tools/stop_walk.py`), voices that are cut off without a click (`tools/voice_stop.py`), pages without a recording of their own (`tools/voice_pages.py`), small
# faults (`tools/small_repairs.py`) and the start without company logos; writes root/EBOOT.BIN
python3 -I tools/add_scenarios.py build/program/EBOOT.english.bin <PS2 disc> <pristine PSP disc> \
        psp-web-recomp/games/eva2psp/root build/scenarios/titles \
        ../eva2_script/translation_fix/pairs_now.csv
# the English pictures, always last: the steps above and pictures.sh write whole archives and bring
# Japanese pictures back (see "English pictures from the PS2 version")
python3 -I tools/put_pictures.py in build/english_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/drawn_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/menu_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/event_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/sign_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/button_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/label_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/more_signs \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
# the game in Japanese beside it, always after the English one (see "In Japanese"); `program` writes both programs again
$P -I tools/japanese.py titles build/scenarios/titles_japanese
python3 -I tools/japanese.py program native/EBOOT.dec.bin build/program/EBOOT.english.bin psp-web-recomp/games/eva2psp/root
python3 -I tools/japanese.py disc <pristine PSP disc> <Japanese PS2 disc> build/scenarios/titles_japanese \
        psp-web-recomp/games/eva2psp/root
./rebuild.sh --generate   # the program changed: translate it again (3 minutes); plain ./rebuild.sh
                          # is enough after a change to disc files or to the runtime
```

`build_english.py` puts every file it does not change back as it was, pictures included. To renew only a
few text files, give it an empty folder instead of `root/disc`, copy those files from there and run
`./rebuild.sh`. That is enough for `free/f2info.bin`, `free/f2tuto.bin` and `game/imtext.bin`, which hold no
pictures. An archive in `event/` or `btl/` holds both: after copying one, run the eight `put_pictures.py` steps
before `./rebuild.sh`, or replace only its `.evs` entry. Texts and program belong together: since 2026-12-24 the texts hold
the byte 0x01 in front of an added page (see "Voiced lines"), which only a program with `tools/voice_pages.py` takes off.

After a change to the program's text alone (`text/psp_program.csv`, `text/short_names.csv`, `text/captions.csv`, `tools/build_program.py`)
the archives can stay as they are and the two discs are not needed: run `tools/build_program.py` as above, then the line
with `tools/japanese.py program`, which writes both programs, and then `./rebuild.sh --generate`. The same is enough after a change to
`tools/options_rows.py`; after one to `tools/options_rows.c`, run `python3 -I tools/options_rows.py compile` first (it needs Homebrew's LLVM).

Open `http://localhost:8613/` for the title screen, a copy of the PS2
game's: any key, click or tap on the first screen opens the menu. There, use the arrow keys (or W and S) and
Enter, or click a menu item. **Start Game** runs the opening, and the game gets ready behind it (see "Shorter waits"). The movie fills
the window without the browser's player; **Skip opening** shows when the mouse moves, and it, Enter, Space, X or
Esc goes straight to the game. On a computer or tablet neither goes to fullscreen by itself (since 25 December 2026): F and the buttons on the title and in the game do. On a phone
**Start Game** does (since 26 December 2026), and turns the game sideways: see "Touch controls". Back leads to the menu again, and a reload starts the game
again. In a window, a row of buttons above the picture holds the picture size, sound, fullscreen, copies of the saves as a
ZIP file and the list of controls. **M** opens the same as a panel, with the frame rate, and is the way to it in fullscreen,
which shows the picture alone.
**How to Play** opens a 23-screen walkthrough: what is in the game, the first scenario, the first battle,
daily life, and how to progress. Use the left and right arrows or Previous and Next to turn pages.
**Reference** searches 37 topics: seven on the scenarios (how they open, who opens which, a list of all twenty,
endings, Watch Mode, Secret Info, saving), taken from the program and its data, and the 30 English adaptations
of the PSP tutorials from `free/f2tuto.bin`. **Controls** lists the mouse buttons and the keys, and is where they are changed.
The GitHub mark at the top right opens the source code in a new tab. The word beside it, **日本語** or **English**, changes the language of the page and of the game (see "In Japanese"). The row's settings are in the
game's own **OPTIONS** too (see "The settings in the game's Options").

The opening shows its song as karaoke: slim serif letters (Hoefler Text), light blue until they are sung
and then blue. `web/opening.vtt` holds the times of the 20
sung lines, and the words once they are put in. The words are under copyright: take them out with `--blank`
before passing the project on. To put them in, copy
them from a page that has the song with one sung line in each row, beginning at its first line, and run:

```sh
python3 -I tools/opening_words.py --clipboard  # writes web/opening.vtt and the copy beside the built game
```

Only the first 20 rows are used, because the opening is the beginning of the song. A translation that puts two
sung lines in one row needs `--lines`, the number of sung lines for each row: `--lines
1,1,1,1,2,1,1,2,1,1,1,1,1,1,1,1,1,1` is for one whose groups have 2, 6, 4 and 6 rows. A text file, or the .srt,
.vtt or .ass subtitles of the television opening or of an episode, can be given instead of `--clipboard`; the
shift between their times and this movie is found by itself, and karaoke marks in an .ass file are kept.
Otherwise the words of a line are spread by their syllables over the time the voice sounds. `--blank` takes
the words out again.

The title screen is the PS2 game's, in `web/title.js`, with the English PS2 title artwork
(`image_fix/artist_en/2465.png`). Its places, times and colours are the game's own: they were read from the draw
lists and the vertex trace of the native PS2 runner (`PS2_CAPTURE` and `PS2_TRACE_GSSEQ` in
`../eva2_recomp/ps2-web-recomp`). `web/title/` holds what came from there:

- `smoke.bin`, the 2888 points of the background's mesh as they lie on the screen, and `smoke.png`, its texture
  (`TITLE01.HAR`). Only the texture moves, 128 texels in 1200 frames, so it repeats after 40 seconds.
- `music.m4a`, recorded from the runner: 7.4 seconds that play once and 72.0007 that repeat.
- `cursor.m4a` and `confirm.m4a`, the difference between a recording with the press and one without it.

A ring is drawn for a press and at no other time. What differs from the PS2: **How to Play** and **Controls**
stand where **Load Data** and **Options** were, **Downloads** and **Other Games** are new below them (so the five are 55 apart, not 60), the lettering is drawn by the browser at the size of the window,
the three copyright lines at the foot are left out (what the game is stands there instead), PUSH ANY BUTTON blinks once in 1.6 seconds instead of 0.53,
commands that are not chosen are at 60 % instead of 50 % so that they can be read over the brightest smoke, a
window wider than 4:3 shows more of the smoke at the sides, and one taller than it is wide has its own places
(`TALL`). The word beside the small buttons is the other language. The three small buttons mute the sound (of the game too), stop the background and turn fullscreen on. A browser allows
sound only after the first press, so the music starts with the menu. Reduced motion leaves out the drift, the
blinking, the slides and the rings. It draws only while something on it moves and can be seen: not under the running game,
behind a panel or with the background stopped. (Until 21 December 2026 it drew 60 pictures a second under the game too, and
after every change of the window's size twice as many, three times as many and so on; `work/title/drawing.mjs` counts them.)
**Downloads** has the three apps. Since 27 December 2026 its rows in `web/index.html` lead to the latest release on GitHub
(`Evangelion2.apk`, `Evangelion2.dmg`, `Evangelion2-Setup.exe`), here and online; the sizes in them are written by hand. A row can also name a file beside the page with
`data-file` instead of `href`: the page then asks for it, and one that is not there reads "Coming soon". `rebuild.sh` still links the own builds into `downloads/` for that.
**Other Games** leads to five more Evangelion games, in the same tab; their pictures are `web/title/game-*.png`.

Since 27 December 2026 the first screen also says what the game is, at the foot, where the PS2 has its copyright lines: what is in it
from the PSP and the PS2, and what is new (`#about` in `web/index.html`, its Japanese in `web/words.js`). It goes with PUSH ANY
BUTTON, so the menu has none of it. It does not say "everything from the PS2", because some of that is not in here: see "What exists
only on the PS2 disc". Each line is short enough to stay one line on a phone 320 wide, and in a window too low for all of them they are left out.

In the menu a plate names the app for the player's system ("Download the Android app", for better performance) and opens **Downloads**: `#app`
in `web/index.html`, its place in `web/start.css`. It has the letters, the white and the blue of the menu; black with a yellow line, as the
game's panels are, it looked out of place there. It stands right above Start Game in a tall window, for which the logo went 34 lines
up in `TALL`, and under the logo at the left in any other. Whoever has a system without an app sees no plate: iPhone, iPad, Linux
(`system` in `web/start.js`). The arrows do not stop at it, because Downloads is in the menu already; Tab does.

The walkthrough uses captures from the English browser build (`web/guide/`, 966 x 547), with pin positions in `web/guide.js`.
A topic's body in that file is a list of paragraphs; an entry `{columns, rows}` becomes a table. `guide.js`,
`title.js` and `start.js` share one set of names on the page: a `const` declared twice stops the whole menu.
The rebuild script copies these files from `web/` beside the game.
Since 26 December 2026 `guide.js` or `guide.ja.js` is loaded only when How to Play is opened, and only the one of the language in
use; `topic()`, `lesson()` and `forFingers` are in `start.js` (`loadGuide()`).

#### One HTML file

Since 26 December 2026 the site is one HTML file, `index.html`; before, the title was `start.html` and the game `index.html`. The
sources stay apart: `web/index.html` is the title with an empty `<template id="game-page">` at its end, and
`psp-web-recomp/profile/web/shell.html` is the game. `rebuild.sh` puts the second into the first (`tools/one_page.py`), and
`make_pages.py` does the same for the copy online. After a change to either run `rebuild.sh`; copying `web/index.html` alone loses the game.

- `loadGame()` in `start.js` opens what is in the template as a frame (`srcdoc`), so nothing more is loaded for it. The game stays in
  a frame because the page has to outlive it: fullscreen holds from the opening on, Back can take the game away, and an iPhone gets
  the picture turned.
- The game has no address of its own there. What comes after the `?` is on the frame as `data-query`, which `shell.html`, `words.js` and
  `main.cpp` (`Module.pspQuery`) read. It cannot load itself again either: `startAgain()` asks the title page (`restartGame()`).
- The game alone, as the test scripts in `work/` need it: `http://localhost:8613/index.html?direct`, with more behind `&`. Only the
  server on this Mac knows that (`scripts/serve.py`), not the site online. It also leads the old address `/start.html` to `/`.

For some hours of that day How to Play, Controls, Downloads and Other Games lay under the title as parts of one long page to scroll.
That was not what was meant, and they are panels again. That version: `work/before_one_file`.

Checked in Chromium and WebKit without a window, on this Mac's server and on the copy for Cloudflare with its rules: the four panels,
Start Game, a save that the next game finds, Back, a reload, the game starting itself again in the other language, the switches after
the `?`; and Start Game as a phone does it.

The game page (`psp-web-recomp/profile/web/shell.html`) is the picture on black with a row of buttons
above it. `start.js` opens it
in a frame on the title page instead of going to it, because a browser leaves fullscreen when it opens another page.
For fullscreen the game page asks the outer page, and for the keyboard lock, with which a short Esc belongs to the
game and holding Esc leaves fullscreen (Chrome and Edge). Safari and Firefox have no such lock: there Esc ends
fullscreen. A browser also ends it to show its list of files (Import saves); then the next press in the game turns it on again. What the game prints goes to the
browser's console; if it stops, the page shows why and the last 40 lines. On a touch screen a button
with three lines at the top left opens the settings instead of the row.

The row starts in the top left corner, in the black above the picture. Nowhere inside the picture is free all the time:
the clock, the charge and the names stand at the top while walking, and distance, armor and the Angel's name in battle.
Where a window leaves less than 36 px, the picture gives way for them (1842 px wide at 1920 x 1080), so that the row never
covers the game.

In fullscreen the row is gone (`body.full`) and the picture takes its room (1906 px wide at 1920 x 1080). A notice says
"Press F to exit fullscreen" for five seconds: on the title screen, and in the game each time it goes to fullscreen or starts in
it. It names the key that is set in Controls today, or Esc (held) if there is none. It stands below the browser's own notice, waits
while a panel is open or the opening runs (F does nothing there), and stays away on touch screens. What the page has to
say otherwise ("Saves stored") shows in the same place, since it stood in the row. `showHint` in `shell.html`, `sayExit` in
`web/bindings.js`, `.hint` in `web/look.css`. Built and checked on 25 December 2026 in Chromium without a window: from
the key, the row, the panel and the title, with F, another key and no key, by touch, and a click on the game's menu at 1920 x 1080.
Chrome without a window refuses fullscreen ("not granted"); Playwright's `chrome-headless-shell` allows it. Not seen: a real
screen with the browser's own notice above. The files as they were: `work/before_fullscreen_notice`.

Below 720 px of width the row is **Settings** and **Controls**. A press with the mouse hands the keys back to the game at
once; with Tab the row can be used from the keyboard, and Esc leaves it. In `shell.html`, `data-do` says
what a button is for, since most of them exist in the row and in the panel.

The row and the four panels (Controls, Settings, the list of saves, messages) are drawn like the game's own OPTIONS screen:
black plates with three bars and a cut corner, yellow for what can be pressed, white with green words for what
something is set to, the stepped orange line over the title, a frame around the explanation. The slanted tabs are
those of STATUS, the pale blue glow is the chosen plate of the scenario list and the green bar in the list of sizes
is the ATTACK LIST's. All of it is drawn by the browser from `web/look.css`, which the title screen and the game page
both load; no picture of the game is used. The cut corners need `corner-shape` (Chrome and Edge 139); elsewhere the
corner is round. The list of sizes is drawn by the page only with a mouse and only where `appearance: base-select`
exists (Chrome and Edge 135, Safari 27); other browsers and touch screens show their own list.

Checked on 20 December 2026 in Chrome: the opening skipped and run to its end, Back, forward, reload, F, the settings,
the list of saves, saves copied out and in, a stop, and a phone's size upright and sideways. The frame costs no speed:
missed frames out of 900 at 1920 x 1088 were 8, 7, 14 and 3 for the page by itself and 8, 9, 6 and 11 in the frame. Not
checked: a hand on a real Esc key in fullscreen, Safari, Firefox and a real phone.

For a direct boot, use `http://localhost:8613/index.html?direct`. Both routes keep the same saves
when served from the same browser origin.

The four company logos the PSP game shows first (Bandai Namco Games, Bandai, Alfa System, Evangelion 10th
anniversary; about 16 seconds) are left out: the game opens on its title screen, where the Evangelion 2 logo
forms over the water, and any button there opens the menu. Two instructions do it, `NO_LOGOS` in
`tools/add_scenarios.py`; empty that table and build the program again to have the logos back.

### English text

| Where | English from the PS2 translation | English made for this build | Still Japanese |
|---|---|---|---|
| Event scripts, conversations, battle text (`event/*.har`, `btl/*.har`, `game/imtext.bin`, `btl/btimtext.bin`) | 34,034 lines | 12,527 lines | 0 |
| NERV database and tutorial pages (`free/f2info.bin`, `free/f2tuto.bin`) | 0 | 126 pages | 0 |
| Text inside the program (names, places, items, menus, battle lists) | 1,855 strings | 2,500 strings, and the 76 texts of the save screen | developer log lines and a few debug names (see below) |

- A PSP line gets the PS2 English when its Japanese is the same as a PS2 line, byte for byte
  (11,700) or once line breaks, page marks and spaces are ignored (22,334). The rest of the PSP
  text has no PS2 counterpart: 12,653 lines, most of them the PSP edition's new scenario scenes
  (`cev`, `tev`, `levent`) and new conversations in `imtext.bin`. They take the English of
  `text/psp_translation.csv`. `build/report/untranslated.csv` is now empty.
- The database and tutorial pages were rewritten for the PSP (no information codes, wider lines),
  so none matches its PS2 page exactly; all 126 were translated new.
- These pages are not wrapped like dialogue. The game reads the first line as the page count (room for
  15 bytes), the second as the title, and has six one-line boxes for the rest, each 54 columns and 54
  characters without spaces. From 18 to 19 December 2026 the wrapping ran count, title and text
  together in 38 of them, and closing such a page stopped the game ("Guest memory access outside PSP
  RAM"). `tools/info_pages.py` now wraps them: count and title stay as they are, a page has at most six
  lines, blank ones included, and one that needs more goes on to a new page with the count raised.
  A percent sign is written twice, because the game prints these lines as a format.
  `build_english.py` stops if a page breaks any of these limits; `python3 -I tools/info_pages.py <disc
  folder>` checks the finished files. On 19 December 2026 all 126 were opened, paged through and closed in
  the port, and the length and width of every line in the game's memory agreed with the files.
- The dialogue window prints its text as a format too. A single percent sign is dropped together with the
  character behind it ("20% of its tissue" came out as "20of its tissue", "400%!" as "400"), so
  `build_english.py` writes `%%` for it and leaves the game's own codes (`%s`, `%1i`) alone: 36 lines, 18 in
  event scripts and 18 in `game/imtext.bin`. Some battle texts are formatted twice (0x16cea4, 0x16cf30) and
  would need four signs; none has one, and the build stops if one ever does.
- The dialogue window has room for 102 characters a page, spaces not counted, and nothing in the game stops a
  longer page from writing behind it. One did, `cev0309` #0120 with 106 (mostly dots), and it stopped the
  game with "Guest memory access outside PSP RAM". It has 98 now (`text/edit_3_script.csv`), and the build stops
  at any page over 102.
- Both were checked in the port on 19 December 2026 in a test scene: 33 lines, 56 pages, compared character by
  character with the window's contents in memory. The other four of the 36 (`n003`, `n013`) are only spoken: lines
  with flag 0x2000 open no window. The 18 `imtext.bin` lines were shown through the event window, not in the
  situations they belong to.
- An event text may have 511 bytes; the game leaves out the rest (0x39e18). Five were longer and lost their end
  on screen: `cev0305` #0018, `cev0603` #0006, `cev0907` #0001, `f000` #0067 and `tev1205` #0052. They were
  shortened (`text/edit_3_script.csv`), page for page, and all 40 pages were read back in the port on 19 December
  2026. The build stops at a longer one.
- 408 lines have more than one English version on the PS2 and no scene of the same name to choose
  by; the most used version was taken (`build/report/several_versions.csv`).
- The PSP dialogue box shows 34 half-width columns (272 pixels) and 3 lines, measured in the port:
  a wider line wraps and a fourth line is cut off. English that is wider than the box of its
  script is wrapped again (228 texts with the present letter widths, 46 of them database and tutorial pages, `build/report/wrapped_again.csv`); widths are those of the
  proportional letters (see "Letter spacing" below), and what no longer fits on a page moves to the
  front of the next page of the same text. Scenes whose Japanese is itself
  wider (battle reports in `n*.har`, up to 62 columns) keep the PS2 line breaks; those have not
  been seen on screen.
- Program text is replaced in place and never moved, except that of the save screen (see "Save screen text"). A string may use its own bytes plus the
  padding up to the next 4-byte boundary. The first 1,835 edits were checked against the program's
  107,287 relocation slots and touch none; the later ones follow the same rule (text bytes and
  their padding only) but were not put through that check again.
- Two kinds of program string do not start right after a zero byte, and the first scan missed
  them. Battle hint lines hold button marks (byte 0x16 and a number) between their words; each
  word is translated alone and the marks stay (8 lines, "marks kept" in
  `build/report/program_english.csv`). A string may also follow a number such as 1.0
  (`00 00 80 3f`); a known string is replaced there only where it starts on a 4-byte boundary that
  the program points at, by a word in the data or a `lui`/`addiu` pair in the code (25 strings,
  "after data": "Yes    No", "Status", "Rei Ayanami", "First Steps"), plus one "Cancel" in the
  battle command table chosen by hand. A looser rule (any known string after non-text bytes) hit
  the tails of longer strings and was dropped. Every string starts on a multiple of 4. A table row whose Japanese begins
  with a stray sign, which is really half of the number in front, stops the build with the offset and the right text.
- Still Japanese inside the program: lines the developers print to a log (`%d` codes with English
  identifiers). Three names of pulse checks that no scan finds ("ガギエルの開口" is one) are written by address
  (`PULSE` in `tools/build_program.py`). Where the PS2 English was too long, a shorter wording from `text/short_names.csv` is used
  (156 entries, e.g. "S. Ikari", "Cube Angel"). These shortenings are new wording, not from the
  PS2 project. The speaker names under the portraits come from a separate table of names padded
  to 14 columns; their English is also in `text/short_names.csv`.
- "洞木ヒカリ" is "Hikari Horaguki" in one row of `pairs_now.csv` (15 other rows say Horaki). The
  PSP build uses Horaki.
- Seen on screen in the port: English dialogue with English speaker names through the whole
  opening of scenario 1; in the first battle (before the new translation) the menus ("Attack List", "No damage", "Unequipped",
  the attack names and their descriptions), the operator and commander callouts and Misato's
  tutorial lines. Not seen: a conversation from `imtext.bin`, the status and item screens outside
  battle, a battle report, any other scenario. The battle speaker names ("Katsuragi", "S. Ikari", "Maya Ibuki", "M. Hyuga")
  were seen in English in the first battle, which was played to its end, and the first minutes
  of the walk-around mode after it were reached.
- Both buttons in the battle's attack list are labelled "Back" (the PS2 English gives the same
  word to two different Japanese labels). Not corrected.
- Still Japanese on screen and not text at all: 13 pictures, most of them event art with small or
  incidental writing. See "English pictures from the PS2 version" and the sections after it.
- `tools/translation_batches.py` passes over strings with a single kanji and no kana. Two of those
  are on the attack sheet in battle and were translated later, by hand (`p13629`, `p13630`): the
  charge time `%s.%s秒` is now `%s.%ss` ("0.6s") and the arc `%s度` is `%s deg`. A scan of the program
  for the same kind of string found nothing else that looks like text for the player. Seen on the
  attack sheet of scenario 1's first battle: seconds on all five attacks, `deg` on the two that use it.

### Save screen text

The title, episode, day and name of a save and the memory stick messages are UTF-8 texts, shown by the
PSP's own dialogs (in the port, by the page's save list). Their English is `text/save_screen.csv`
(76 rows, 58 of them more than a single sign); titles are those on the save icons. To change one, edit the
table and build the program again (`build_program.py`, `add_scenarios.py`, `./rebuild.sh --generate`).

| Part of a save | Japanese | English |
|---|---|---|
| Title | 「でも、この世界が好き」 | “But I Love This World” |
| Details | 第壱話  1日目  AM 09:20 | Episode 1  Day 1  AM 09:20 |
| After an episode | 第壱話 終了 | Episode 1 Complete |
| System save | オープンシナリオ数, コンプリートシナリオ数 | Scenarios unlocked, Scenarios completed |

`save_screen()` in `tools/build_program.py` puts them in and says how. Three things are more than
swapping words:

- these texts are reached through pointer tables only, so their block is laid out anew (1,312 of 1,780
  bytes) and the pointers changed;
- the episode number was put together as in Japanese (11 = "ten", "one"). Two instructions now make plain
  digits, and the formats have "Day" in front of its number: nine instructions changed in all;
- the two added scenarios (numbers 20 and 21) look for their title behind the 18 titles, where the digits
  began. Those places hold "Another World" and "Toji Again" now.

Tried in the port on 2026-12-19:

- saved in scenario 2, "Another World" and "Toji Again", then loaded each of the three in a fresh game:
  same place, hour, A.T. and impulse as before;
- the lines for all 18 scenarios, all 16 names and the episode numbers 0 to 7, 9 to 13, 19 to 21, 24 and 26,
  "Episode 10 Complete" and the system save, by setting those numbers in the running game before a save.

Not seen on screen: the memory stick messages. The port answers them by itself and shows nothing, and a save
or load that works brings none. They were only joined outside the game the way its code does, and read.

The page's list shows the whole text of a save: episode and time, name, A.T. and impulse
(`psp-web-recomp/profile/web/shell.html`, `renderSaves`; it leaves out the empty line the game puts in between
and cut the text after two lines before). `build/report/save_list.png` shows it with five example saves made
for the picture. Nothing is cut at 375 x 667, 740 x 340 and 1200 x 800.

### Text translated for this build

Everything the PS2 translation does not cover was translated new on 2026-12-18, text only
(pictures with Japanese lettering are untouched). The translating was done by AI
subagents, one per batch; nobody has read the result through.

| Step | Where | What |
|---|---|---|
| Batches | `tools/translation_batches.py` writes `work/tr/in/*.jsonl` | Every Japanese text once, however often the disc repeats it: 33 dialogue batches (`d`, 11,066 texts), 3 page batches (`g`, 126), 6 program batches (`p`, 2,430). Each text comes with its speaker and listener where the files give them, and with finished neighbours and their English |
| Brief | `work/tr/GUIDE.md` | Voices of the characters, names and terms, the form rules below |
| Answers | `work/tr/out/*.jsonl` | One `{"id", "en"}` per text. 42 subagents; `p006` (9 strings the scan missed) was done by hand |
| Check | `tools/check_translation.py <in> <out...>` | Plain ASCII plus the game's own marks; the same page marks (`▽`, `$n`, `$m`) and name codes (`$a`, `%s`) as the Japanese; dialogue lines of at most 44 letters; pages no wider or longer than their Japanese; program strings within their bytes; menu choices with as many options. Every batch ends in `OK` |
| Wording | `work/tr/terms.py`, `work/tr/align_terms.py` | The first lists answers that lack the agreed word for a term; the second rewrites interface terms to the finished game's wording (144 answers): Desk, Intel, Melee, Tactics, R&D, Operation, Spy and Sync skill; hydration and sleep need; Public, General, Classified, Top Secret; A.T. Field; S2 Engine; the ○ and △ buttons |
| Label case | two more subagents | 494 command and menu labels put into the finished game's style, every word capitalised ("Say A Quick Hello" beside "Talk Gloomily") |
| Merge | `tools/merge_translation.py work/tr text` | Checks every answer again and writes `text/psp_translation.csv` (11,192 texts) and `text/psp_program.csv` (2,443 strings with those added by hand since, from `p13629` on) |

- The PS2 English always wins: a new translation is used only where no PS2 line matches.
- Do not run `tools/merge_translation.py` on `text/` again as it is: its width check follows the letter
  spacing, which changed after the translation, and it would now leave out 57 finished texts
  (tried in a scratch folder). Add rows to the two tables by hand instead.
- Do not run `tools/translation_batches.py` again unless the Japanese inputs change: it rewrites
  `work/tr/in`, and the answers are tied to its ids.
- Seen in the browser port (speed not measured on this build): the options screen and its help
  lines; the scenario menu's descriptions; the opening of scenario 2 (a new scene); the system menu
  (Status, Relations, Secret Info, Tutorial, Options, To Title Screen, Save Data); the tutorial
  lists (First Steps, Daily Life, Battle) and a tutorial page; a database page; the status screen
  (Desk, Intel, Melee, Sync) and the item screen; the menus of ways to address and to answer a
  character ("Show Interest", "Ask How It's Going", "Greet Back"); two new conversation lines
  ("Pen Pen seems to want to hear what's been happening lately.", "Pen Pen looked at Shinji
  favorably."); the command labels "Sit On The Bed", "Living Room・Open Fusuma" and "Study".
  Screenshots are in `build/pictures/translation`.
- Not seen: battles with the new hint lines and command names, the "Yes    No" prompt (its two
  words sat at fixed columns in the Japanese and may not line up), a conversation with a person
  other than Pen Pen, the other scenarios, and "Operator Work" in its own place at NERV (the
  reported cut was reproduced and the fix checked with that text put into another label).
- The box for the command at hand cut labels short ("Operator Wor", reported from play): it is as
  wide as half the label's byte count, see `tools/build_program.py`. 198 labels now end in spaces
  that widen the box, and 18 were reworded to fit (`text/short_names.csv`: "Understood", "Pack
  Lunch", "Dummy Plug Study"). Other boxes may size themselves the same way; none was found, and
  lists and the dialogue box do not.
- The same box still cut a place name or a name beside a label ("NERV Sit", "Living Room・Open Fusum", seen at all
  four picture sizes): the names of places are not in the command table and many have no byte to spare for spaces
  ("My Room", "Canteen", "1st Command"), and the halves of two odd byte counts are lost when texts are joined.
  Since 20 December 2026 the box is as wide as its text: the call that counted the bytes (0xccfac) goes to a
  routine that adds up the letters' steps, see "Letter spacing". Seen in Shinji's room at the sliding door
  ([after](output/playwright/graphics-review/fusuma-after.png)); the routine was run in a small MIPS interpreter
  over all 758 labels, 55 place names and 6,600 pairs of them, and gave the width `tools/font_spacing.py` works out
  for every one. "NERV Site" itself was not seen again in the game. The spaces at the end of labels stay: they no
  longer count for this box, and the other places that show a label may still need them.
- The whole script, PS2 lines included, was then edited and checked against the Japanese; see
  "Editing and translation check" below. The sightings above are from before those rounds.
- Weak points to expect. Memory and diary sentences are joined by the game from pieces
  (batches `p003`, `p004`: ": grades \"bad\"", " - given", "took a bath"); the pieces were written
  to read as notes, and no joined sentence has been seen. Many conversation lines exist in a polite
  and a casual version that differ little in English. Lines without a speaker number were given a
  speaker from the scene. `$o億円` is written "$o00 million yen", which is right only if the game
  puts a plain number there. Three English lines use `$o` more often than the Japanese (`IM1246`
  strings 12 to 14). That is safe: the disc's own `IM0700` string 31 uses it twice. Some program strings are shortened hard to fit ("rm", "Cmdr office",
  "Eva Repair Funds Req"). The skill names in the status screen did not line up in a column until
  19 December 2026 (see "Status page").
- "J.A." for ΘΑ and "Katsuragi-san" where the Japanese has 葛城さん are the translators' choices;
  the editing round carried "J.A." and "Pen Pen" (two words) into the PS2 lines as well.

### Editing and translation check

On 2026-12-18 the whole English script of this build went through two rounds, PS2 lines and new
lines alike: an editing round for the English, then a check of the edited English against the
Japanese. Both were done by AI subagents, one per batch of about 300 texts; a third,
small pass by script evened out what the batches could not see. Nobody has read the result
through. The PS2 project's own `pairs_now.csv` is untouched: every change is a row
`jp, was, en, id, src, note` in `text/edit_*.csv`, used only where both the Japanese and the
English before it match, so a round can be left out of the build by leaving its table off the
command line.

| Round | Tables | Texts changed | What |
|---|---|---|---|
| 1 Editing | `edit_1_script.csv`, `edit_1_program.csv` | 8,695 script and page texts, 319 program strings (7,766 from the PS2 translation, 1,248 new) | Unnatural or stiff English, wrong voice or register for the speaker, English that had drifted to another line's meaning, one wording for one term, dropped words, typos. Text that was already good was to be left alone; about a quarter of all texts changed |
| 2 Translation check | `edit_2_script.csv`, `edit_2_program.csv` | 389 script texts, 39 program strings (367 PS2, 61 new) | Meaning only, each with a note saying why: wrong speaker or subject, a statement read as a question, dropped or added content, a wrong word sense. 99 of the 428 are only an ellipsis character |
| 3 Consistency | `edit_3_script.csv`, `edit_3_program.csv` | 1,190 script texts, 40 program strings | By script: the remaining `…` characters written as `...`; 意見書 as "proposal" everywhere (the two rounds had left "Report" in the menus); one "activation experiment" and one "Ν missiles"; the 20 pieces of the recall sentence below. Six script texts were added later to fit the dialogue window (see "English text") |
| 4 Fixes after an outside check | `edit_4_script.csv`, `edit_4_program.csv` | 147 rows, used in 179 script texts; 107 program strings | 2026-12-20, from a check of the finished English made with another tool. Each of its points was compared with the Japanese first. Wrong meanings, a `$n` left as text, 18 page breaks in the middle of a clause, JSSDF and the Japan Heavy Chemical Industries Consortium as one name each, the menu name "View The Whole Map" in the lines that mention it, corrections from the second review of the PS2 text, and the halves of the memory list (below) |
| 5 Single fixes | `edit_5_script.csv` | 3 tutorial texts, 4 lines | 2026-12-20. The tutorial texts show key names (see "Key names in the game's text"). The lines are four places where ああ。 is an answer of yes and the English said "No." or the like; Fuyutsuki's in scenario 1 was the one seen on screen |
| 6 Reused lines | `edit_6_script.csv` | 136 rows, 61 texts | 2026-12-20. One Japanese text got one English wherever it stands, judged only where it stands first. All 1,428 texts used in more than one place were read again in their 3,945 different surroundings (6,180 places); 128 places wanted other words. Eight more rows: "The 3th Angel" is "The 3rd Angel" for Sachiel |
| 7 Captions | `text/captions.csv`, `edit_5_program.csv` | 520 captions, 1 program string | 2026-12-20. A label shown over what somebody else is doing has a wording of its own (see "Captions: what somebody is doing") |
| 8 Columns | `edit_6_program.csv` | 12 program strings | 2026-12-21. The cards with a table: columns by place instead of blanks (see "Cards with columns") |
| 9 Medium faults of the full check | `edit_7_script.csv`, `edit_7_program.csv` | 81 rows, used in 150 places; 2 program strings | 2026-12-24. 65 lines with a wrong sense or a wrong he/him (two of them named the wrong building for swapping weapons), "Angel No. $d" for "The $dth Angel" in 51 places, eight OPERATOR messages cut to the two lines of their box, the weapon swap question set in three lines; "Patient" and "They exist." in the program |
| 10 Missing pages | `edit_8_script.csv` | 118 rows | 2026-12-24. Voiced lines with fewer pages than the Japanese: the voice number goes up by one with every page, so the recordings of the missing pages were never played (140 places, 19 of them silent). The page marks are back, each English page says what the Japanese page of the same number says, and a first page of dots stays one. One more OPERATOR message for its two lines |
| 11 Small faults: slips | `edit_9_script.csv`, `edit_8_program.csv` | 179 rows, used in 255 places; 99 program strings | 2026-12-24. The small wrong lines of the full check, page marks of voiced lines that stood in the wrong place, choices that took two rows, two tutorial titles. In the program: labels that were cut, "Target" where the name of a person goes, names of meters, places and items |
| 12 Small faults: names | `edit_10_script.csv` | 469 rows, used in 782 places | 2026-12-24. One name for one thing, as the menus have it: commands, places, meters and buildings, Eva series, 2nd Branch, Dirac Sea, Fruit of Wisdom, autonomous self-destruct, and one spelling for each cry of Pen Pen |
| 13 Small faults: dots, controls, numbers | `edit_11_script.csv`, `edit_9_program.csv` | 259 rows, used in 274 places; 2 program strings (8 places) | 2026-12-25. A blank after "..." between two whole words (256 texts); a word broken up ("Mo...ther") has none, a repeated word has one ("I... I"), and after a closed sentence the blank stands in front of the dots ("Shh!! ...Shhh!"). "The direction controls" for the analog pad, which only a PSP has. 定数 in the pulse check is "Fixed": a factor that is the same number every time; five letters at most, one routine (0x45fd8) copies no more. The minutes in the question before an Eva is deployed are taken with `%d` (see "Cards with columns") |
| 14 The J.A. chase | `edit_10_program.csv` | 1 program string | 2026-12-25. "Catch the berserk J.A. before the Eva's battery runs out.": 内蔵電源 is the Eva's own supply, the 5:00 on the screen, while J.A. has a reactor |
| 15 Text boxes | `edit_12_script.csv`, `edit_11_program.csv` | 7 rows, used in 9 places; 3 program strings | 2026-12-25. Rows of a message that were wider than its box: battle reports, unison, talks, the sword question. D-Pad Behavior without key names. The marker of a yes/no question |
| 16 Words | `edit_13_script.csv`, `edit_12_program.csv` | 47 rows, used in 72 places; 49 program strings | 2026-12-25. 23 texts whose pages ended in the middle of a sentence, 20 with a stray dash for a drawn-out sound, four with the wrong sense; small first letters and plainer words for the memories, "Their A.T.", "Study Guide", "Green Tea", "Racy Mag", the time words |

- Page ends (2026-12-25): `tools/page_breaks.py`, called by `tools/build_english.py` for every text of the dialogue window, moves words over a page mark when the
  page would end in the middle of a sentence and a better place is near. It keeps the words, their order and the number of pages, and in
  voiced lines moves them only over the marks of added pages, so every recording stays with its words. Battle texts are left alone. Column
  `text` of `build/report/english_lines.csv` is the text before this step: that is what `was` in an edit table has to match.
- Tools: `tools/edit_batches.py` cuts the built text (`build/report`) into batches, each text with
  its speaker, listener, source and the lines around it; `tools/check_edit.py` checks a batch's
  answers (the form rules of `tools/check_translation.py`, counting only faults the text did not
  already have, plus the label width rule); `tools/merge_edits.py` writes the tables. The briefs
  are `work/ed/EDIT.md` and `work/ed/TLCHECK.md`; batches and answers are in `work/ed` (round 1)
  and `work/tlc` (round 2, cut from the text as round 1 left it).
- 14,378 of the disc's 46,687 text rows now differ from the unedited build (`build/report/english_stats.json`). After the first rounds no
  edited row has a name or number code the Japanese lacks, lines over 40 letters fell from 345 to
  92 among them, and the only non-ASCII letters left are the game's own marks and three `♪`.
- One text, several places. A row of an edit table may have a column `where` ("tev0101.har TEV0101 #0141", "imtext.bin
  IM1572 string 18"; several places are several rows). It then counts only there, before a row without one. Only rounds 5 and 6 use
  it. `tools/reuse_batches.py` cuts the texts that stand in several places into batches with the lines around each place
  (`work/reuse/in`, brief `work/reuse/REUSE.md`); copies of one scene count once. `tools/check_reuse.py` checks the answers in
  `work/reuse/out` and `--table` writes the edit table. Read by AI subagents, every correction then compared with
  the Japanese; most of the corrected lines have been read back from the disc files but not seen on screen.
- `$d` in a text is a bare number of the program, 3 to 17 (how many Angels have come so far, plus 3; it does not belong to
  the Angel), so an ending behind it is wrong for some number. All such lines say "Angel No. $d" (`edit_7_script.csv`).
- Terms settled for both rounds: Sub-commander, Special Inspection Department, the Committee,
  activation test, berserk, Entry Plug, Dummy Plug, command center, sync test, harmonics test,
  N2, S2 Engine, Spear of Longinus, proposal (意見書), incident report (始末書).
- `work/tlc/open_doubts.csv` lists what the editors and checkers were unsure of and left for a
  person: 244 batch notes, mostly readings where the Japanese leaves the subject open, page marks
  that the PS2 English has and the Japanese lacks (kept), and wording they found loose but not
  wrong.
- Sentences the game joins. Looking at the finished build in the port showed a line no batch
  could judge, because the game builds it from eight pieces: after "Gaze At Ceiling" the recall
  line read "Shinji , / A bit ago's events Remembered." and then "here / stared at ceiling.". The
  routine at 0x10b080 fills `$aは%s、\n%sの出来事を%s。$n%s%s%s\n%s%sを。` with: "to $b" or nothing;
  one of 21 time phrases; one of three verbs (思い出した, 話した, 愚痴った); the place; the name of
  who did it and a が (both left out when it was the one remembering); the name of whom it was
  done to; and the diary phrase for what was done. The order of the pieces cannot change, so the
  template and the pieces were reworded together (in `edit_3_program.csv`): "$a%s:\nsomething
  from %s\n%s:" with "came back", "came up", "was vented" and lower-case time phrases, giving
  "Shinji: / something from a bit ago / came back:" and then "here / stared at ceiling.". The が
  was still Japanese (a two-byte string, too short for the scan); `tools/build_program.py` now
  writes "," there by address. The second template of the same routine read "$a tried to
  Remembered." and is now "$a: the past came back." The other 12 templates with several pieces
  were read through and keep their piece order in English.
- Seen in the port on the final build, scenario 2: the opening narration, the room menus ("Sit
  On The Bed", "Gaze At Ceiling", "Enter Mind Maze", edited from "Enter maze"), Misato leaving
  ("I'm heading out, so lock up, please."), Ritsuko at the door with the choices "Invite In",
  "Pretend Not Home" (edited from "Play Dumb") and "Make An Excuse", the start of a conversation
  with her, a call to Intelligence by cell phone, and the reworded recall line. Of the 13,065
  script rows edited by then one came up in that stretch (Ritsuko's "Pardon the intrusion...", edited
  from "I'll intrude a bit..."); the rest of the dialogue seen there was text the editors had
  left alone. That the other edited rows are in the game's files rests on the build's own count
  (every row of each table used), not on a sighting.
- Limits. Each agent saw one batch, so the same Japanese phrase in two batches can still have two
  wordings. Lines about "the person asked about" now say "they" where the PS2 English said "he".
  Names in the table of ways to address someone keep or lose their honorific by the room they
  have ("Aoba-san" but "Hyuga", "Nagisa" for 渚くん).
- The list of memories (2026-12-20). A memory is written in two halves (a table of 1,790
  entries at 0x24745c, 750 different pairs), for
  example "'s present:" and "accepted gladly". The routine at 0x10ba58 joins them with a separator its
  caller names: the recall sentence above asks for a line break, the list (0x10b6b8) asked for nothing,
  which is right for Japanese and ran English words together. `MEMORY_CODE` in `tools/build_program.py`
  changes that one instruction (0x10b730) so that the list gets a space. 40 second halves had a space of
  their own in front, which showed as an indent in the recall sentence; those are gone. 734
  entries ran together before ("got allowance, sosaid thanks"); none does now and none has two spaces. The
  165 different pairs whose halves changed were printed joined and read.
- Seen in the port after round 4 (2026-12-20), in a browser with storage of its own: all 72 event texts
  the round changed, 144 pages in one test scene (`Module.pspRemap`), each inside its window; both added
  openings from start to play, with their seven reworded lines; the tutorial pages on condition and
  pulses; the recall line after "Gaze At Ceiling"; and the list of memories (talk to someone, "Share
  Recent News"), which the game cuts to 24 letters and "…", for example "Pen Pen,me: quietly mo…". Not
  seen on screen: the round's chat lines, its database pages and most of its menu labels.
- Looked at in round 4 and left: lines ending in ", sir" (74 of 76 are said only to Gendo or Fuyutsuki),
  "Spear", "J.A.", and wordings whose sibling lines say the same. "Smirk" stays because "Chuckle" is too
  wide for its box.

### Letter spacing: proportional Latin letters

The game was written for Japanese text. It keeps every character as a 20 x 20 picture from the
PSP's system font, steps half a cell after a single-byte character and squeezes that character's
picture to half its width. English therefore came out as thin letters on a fixed pitch. It can also
make a 16 x 16 font by shrinking the 20 x 20 pictures, but nothing was found that calls the routine
which opens it (0xcf40): the menus and the dialogue seen so far use the 20-pixel font, drawn at 0.8
of its size on the 480 x 272 screen. Two sizes differ: the three boxes of the status page are drawn at 0.76
and the label of the command at hand at 0.72.

`tools/font_spacing.py` holds the fix and explains each change; `tools/add_scenarios.py` writes it
into the program:

| Part | What |
|---|---|
| Step | The routine that places a character (0x6ff14) calls a new routine where it used to halve the cell. A letter 0x20..0x7e of a system font gets its own step in pixels from a table of 95, one number for each font size; anything else (half-width kana, other fonts) is stepped as before. |
| Drawing | The drawing routine (0x71508) calls a second new routine where it used to halve the picture: a letter is drawn at 13/16 of the cell, anything else at half as before. The mark that tells the two apart is byte 6 of the character's record (1 half width, 2 letter). |
| Widths | A letter's step is its right edge as drawn plus a gap of at least 1.1 pixels after an upright, 0.8 after a curve or slant and 0.3 after the arm of an f or t (0.6, 0.4 and 0.2 in the 16-pixel font), rounded up. The first version scaled the font's own advances and rounded them, which left i, l, r and t 0.3 pixels from the next letter and c, o and m 1.5. `python3 -I tools/font_spacing.py <jpn0.pgf>` works the table out again from a font file (the port draws with PPSSPP's `jpn0.pgf`) and checks that no letter is cut off. |
| Tails of g, j, p, q, y | The game shows only the first 19 of a picture's 20 rows, and the font's tails reach row 19 (a comma's row 20). The routine that asks for a picture (0x64da4) now puts letters below 0x80 two rows higher, so all of them fit. |
| The 16-pixel font | It asked the system font for 16 x 16 pixels and then shrank them as if they were 20 x 20 (0x65344), and shrank by leaving out every fifth row and every fifth pair of columns (0x64f04). Both are put right: it asks for the whole picture, and the shrinking routine, replaced in its own room, mixes neighbouring pixels. |
| The box of the command at hand | It was as wide as half the text's byte count (0xccec4), right for Japanese only. The call that counts the bytes (0xccfac) goes to a third new routine: the steps of the 20-pixel font added up, a whole cell for a character of two bytes, spaces at the end left out, rounded up to whole cells. |
| Where it lives | Table and the first two routines (216 bytes) follow the scenario tables in the reused end of the unwind table; four relocations are added for them (two jumps, the two halves of the table's address). 64 bytes of that area are left. The third routine (92 bytes, two more relocations) lies behind the captions in front of those tables; for it the unwind table was cut four records (128 bytes) earlier, at 0x1af8f4, which left 72 bytes there (48 since the numbers of "Cards with columns" took 24; none since the captions of 2026-12-24). The other changes are in place. |
| Wrapping | `tools/build_english.py` measures lines with the same steps (the wider of the two font sizes). The second version is a little wider than the first: the text of 31 files was wrapped again, and 21 menu labels that no longer fitted their box got shorter wording in `text/short_names.csv`. |

Seen in the browser port after `./rebuild.sh --generate`, 60 FPS: the scenario menu's information box,
and the first dialogue of scenario 1 with its name labels ("Emergency Phone Message", "Shinji Ikari").
The tails of g, j, p and y are whole and the thin letters stand clear of the next one. The program's own
instructions for fetching, shrinking and stepping a letter were also run in a small MIPS interpreter
over 110 characters, Latin and Japanese, in both font sizes: every picture came out as expected and
nothing was written outside it.

Not checked: the command labels on the map (the 21 shorter ones among them), battles, and the 16-pixel
font on screen. The status, items, relations, database and tutorial pages have been seen in the port with
the finer letters (see "Finer letters"), not with the game's own. On a real PSP the
system font is Sony's, whose letters need not match the table; that has not been tried, nor has the
PPSSPP page, which still runs the untouched disc.

### Status page: words lined up with blanks

The program puts the words of three boxes in place with blanks, which needs letters of one width. With
proportional letters the numbers under SKILL no longer stood in a column and the words under EMOTION and
CONDITION were off the middle. Put right on 19 December 2026:

| Box | What the program does | What was changed |
|---|---|---|
| SKILL | One text for all lines (0x2406c8, or 0x240708 for a person with three skills); the fourth skill's name comes from a table by person (0x240630) | The blanks after each name bring all numbers to the same pixel: a space is 6 pixels wide, the wide space U+3000 is 20. The text starts 5 pixels further right (0xd02f0), in the middle of the box |
| EMOTION | 14 spaces, less one for each letter of the word, then the word (0xcf1c8) | 13 spaces. The middle of a word is now at most 5 pixels from the middle of the box (Bitter, Shame), on average 0.2 |
| CONDITION | "Normal", or the days left in hospital, after fixed spaces | One space less, and one more |

The texts are `p12209` to `p12215`, `p13580` and `p13581` of `text/psp_program.csv`. The two numbers in the code are
`STATUS_CODE` in `tools/build_program.py`, which stops if the numbers would not line up, for instance after a
change to the letter steps. One of the 31 emotion words was still Japanese and is now "Shame" (`p13631`).

Seen in the browser port with finer letters: the page of all 16 people, so every fourth skill, eight emotion words and
the days left with one and two digits. The people not yet met, the words and the days were set in the test browser's
memory. Not seen: the page with the game's own letters. Other words that the program moves with blanks were not
changed, the speaker names under the portraits among them.

### Cards with columns

Reported from play on 2026-12-21: "this is all over the place in this card and all cards like this", with a picture of
Eva & Pilot Info. The program lined up its tables with blanks and names padded to ten letters, which needs letters of one
width. With proportional letters every row began its next column somewhere else. The heading of that card had also lost
its line break: the Japanese line is exactly as wide as the box and wraps by itself.

The text printer of the boxes (0x70180) now knows places, in pixels of the 20-pixel font from the left edge of the box:

| In the texts | Means |
|---|---|
| `{186}` | what follows begins at 186 |
| `{>150}` | what follows ends at 150, up to the next place, `{|}` or the end of the line |
| `{|}` | ends such a piece |

Places are multiples of 6 up to 564, not 30. A piece that has gone past its place already continues 6 pixels further, so
nothing is written over something else. `tools/columns.py` holds the routine and explains it; `tools/build_program.py` turns
the notation into bytes and `tools/add_scenarios.py` writes the routine in.

In a piece that ends at a place a figure counts 10 pixels, not the 11 of the game's step, because the finer letters draw it 9.9 wide
(since 2026-12-25). Before, every figure pulled the end of its number back by a pixel, and "0" ended three pixels further right than
"4000". With the game's own letters a number now ends a pixel per figure behind its place, so leave that room at the edge of a box: the
prices of the vending machine end at 234 for that reason, not at 240.

| Card | What changed |
|---|---|
| Eva & Pilot Info, Weapon Info | Five and three columns, numbers under the right edge of their heading. "Durab." is written out |
| EVA Battle Actions | Four columns, with all four headings on one line |
| NERV General Info, both pages | One column of numbers. They were full-width digits, each as wide as a kanji (0x1c844), and are ordinary ones now. "pct" is `%` |
| Damage report after a battle | The figures end in one column |
| How somebody rates a friend | Interest, liking and rating begin in one column |
| Vending machine | Prices in one column |

The texts are `edit_6_program.csv` and `p13632` to `p13636` of `text/psp_program.csv`. A `%` that is to be seen is `%%` in
them, `%%%%` in the damage report, because those texts go through the formatting routine once and twice. Rei Ayanami is
"R. Ayanami" in the pilot column only (`ONLY_HERE` in `tools/build_program.py`).

`python3 -I tools/columns.py psp-web-recomp/games/eva2psp/root/EBOOT.BIN` sets every card with its longest names and numbers,
prints where each piece begins and ends, and stops if two touch or one leaves its box. The 17,193 texts of the disc were
searched as well: none is a table made with blanks. Not changed: padded texts in what look like the developers' own test
screens (0x949ac to 0x95480, 0xe9820, 0x10d8d4, 0x125b50, 0x1347b8, 0x135c58).

Checked on 2026-12-21 in the browser port after `./rebuild.sh --generate`: every card above, opened and closed again in the
first room of scenario 2, Battle Actions for Units 00 and 02, the Eva card also with all five units. They were opened from the test
browser, by sending the waiting task into the card's own routine (`work/columns/cards.js`; `stay.mjs` and `on.mjs` there run it),
not by walking to where the game offers them. The second box of the damage report lies below the picture when opened that way and
was moved up in memory. Hidden behind the bar at the bottom and so not seen: the last line of the friend rating. The page
with the game's own letters was not looked at. Pictures: `build/pictures/translation/columns_all.png`, `columns_eva.png`.

The first build of this stopped the game when a NERV card opened: the nine calls for its numbers led nowhere, because a name in
`tools/add_scenarios.py` was used twice. `tools/columns.py` now refuses such a program.

Numbers in battle messages (`$d`, `$g`, `$h`, `$j` and the area `$f` in the script texts) are ordinary figures too since
2026-12-25: `MESSAGES` in `tools/columns.py` changes the routine that puts them in (0x3ac74), and an area is written `H-18`.
The question before an Eva is deployed takes its minutes with `%d` (`MINUTES`; the row p39324 of `text/edit_9_program.csv`
goes with it). Still full-width, on purpose: weapon and attack lists, ammo and unit plates, page numbers (both figures of "4／4":
`wide_count()` in `tools/info_pages.py`), and the
values `$o` and `$p` of everyday sentences (`game/imtext.bin`).

### Voiced lines: fast text, and the voice runs on

In the original, the text of a voiced line is typed at the speed of the voice and is complete after nine
tenths of it. A press shows the rest at once and cuts the voice; without one the game takes no press until
the voice is over. Changed on 2026-12-19 as the user asked: the text appears fast, the voice keeps its own
speed, and only going to the next line stops it.

`tools/voice_text.py` holds the change and lists every place; `tools/add_scenarios.py` writes it into the
program. All voiced text goes through one routine, 0x2cb98, so it applies to story scenes and messages alike.

| Part | What |
|---|---|
| Typing speed | `SPEED` in `tools/voice_text.py`, 45 letters a second since 2026-12-20. It can be 30, 45, 60, 72, 90, 180 or 360. Before that it was 180, which the user found too fast; this table called it 120 because the game's typing clock was taken for sixtieths of a second, and it runs at 90 a second in scenes drawn at 30 pictures a second (timed in the port); after a change put the program in as under "After a change to the program's text alone" above and run `./rebuild.sh --generate`. Lines without a voice appear at once, as before. |
| Completing a line | Only the text is completed. The arrow comes up and the next press is taken while the voice is still speaking. |
| Next line | The voice fades out (35 thousandths of a second since 27 December 2026, see "The click" below) and the game waits until it has stopped: it does not load the next voice while one is heard. |
| Voice over, player still reading | The music comes back up and the speaker's mouth stops at that moment. |
| Where it lives | Two routines nothing calls (0x5748 to 0x588f) make room for three new ones, and their relocation entries are used for the new instructions. "A voice still belongs to this page" is kept in the text window's first word, which the rest of the program only compares with zero. |

Lines spoken without a text window, and the radio talk that moves on by itself in battles, have code of their
own and are as they were.

**Pages.** Every page of a voiced line has a recording of its own: the number goes up by one at each page mark. English pages that
the Japanese does not have therefore played the recording of some other line (511 places, found by the full check of 2026-12-24).
`tools/voice_pages.py` gives the program a second kind of page mark, the byte 0x01 in front of the mark: on such an added page
the voice runs on, none starts and the number stays. `tools/build_english.py` writes the byte by itself. With one Japanese page every
further page is an added one; for the lines with several, `text/voice_marks.csv` says which (107 rows). `build/report/voice_pages.csv`
lists every line with added pages, and with `--stop-voice-pages` the build ends with an error if the pages of a voiced line do not come out.

Checked in the browser port on 2026-12-19, reading the voice's state in every frame. The first line of
scenario 1 was complete after 0.45 seconds (at the 180 letters a second of that day) and its voice ran on for 6.2. A second run went through nineteen
voiced lines with clicks, Enter and Esc at random moments: every voice was still playing when its line was
complete, going on stopped the 15 that had not ended by then, and the next one started each time. Holding the button from the start of scenario 1 to its first battle works, and
so do the voiceless lines at the start of scenario 2. It was read from the game's memory, not listened to.

**The click** (27 December 2026, reported by the user: the voice is cut abruptly, with a little sound). The game plays a voice in pieces of
512 samples. A voice told to stop got one more piece with a fade over it, and by a mistake of the game itself that was the piece heard just
before, not the next one: the sound jumped back by 12 ms in one step. Recorded in the browser port, the voice alone: in 7 of 7 cuts the last
piece was exactly the one before it, faded; the jump is loud when it falls into a loud place (one went from 25,277 to -3,871, where 32,768 is as loud as it gets).
`tools/voice_stop.py` lets the fade begin with the sample that is really next and go over the three pieces that are decoded by then, 35 ms
in place of 12. After it, 7 cuts without a jump; the time from the press to the end of the voice, as the game sees it, stayed at 82 to 85 ms
(before: 81 to 83). A voice that ends by itself is as it was: there the game hears one of the last pieces twice as well, at a loudness of a
few hundred, and that was left. `work/voice_stop/` has the recorder. Both programs, English and Japanese, have the change; it was measured, not listened to.
Online since 27 December 2026, about 10:08 (upload `3b1428ba`, the one before was `4c69c19e`); played there right after in both languages, five voices cut in each. The apps have it since version 1.3 (their builds of 27 December 2026, 10:15 to 10:30).

Timed again on 2026-12-20 at the slower speed, in every frame: 12 lines of scenario 1's opening and 4 in a room
of "Another World" typed at 39 to 45 letters a second (an 82-letter page in 1.83 seconds), and a press still
completed six others at once.

### Key names in the game's text

Where the game's text shows a button of the PSP, the port shows the key the player has for it: "press the Enter
button", in green. Asked for on 2026-12-20. The names follow the Controls panel at once, also in a text that comes up next
without a reload. The PSP's own symbols stay while a gamepad or the touch controls are in use, and for a button that has
no key.

| Part | What |
|---|---|
| In the text | `%1i` to `%4i` are circle, cross, square and triangle. The formatter (0x702dc) turns them into the byte 0x16 and the number; the hint lines of the battle map hold those two bytes themselves. |
| In the program | `tools/key_names.py`, written in by `tools/add_scenarios.py`. The call at 0x70298 that draws the symbol goes to a routine of our own, which looks in a table of four names and prints the name, or draws the symbol if the name is empty. It lives where an unused routine was (0x58fac to 0x590af). |
| On the page | `names()` in `web/controls.js` writes the table into the game's memory whenever a name changes. Circle is "Confirm", square and triangle are theirs; cross is the key of "Cancel, or △" (Esc) and, without one, that of "Cancel". `spell()` in `web/bindings.js` gives a name in plain letters, twelve at most: "O umlaut" for Ö, "2" for the French key with É and 2. |
| Room | A line is wrapped as if the widest name stood in it (`room()` in `tools/font_spacing.py`), so it fits with any key. Nine script lines were wrapped again for this, one of them in a test scene of the developers. |
| Boxes | The game makes a text box for a number of cells and does not stop when a text is longer: it writes on behind the box and breaks off. Two boxes were made for symbols and too small for names, so `ROOM` in `tools/key_names.py` makes them larger: the hidden line at the start (32 cells instead of 12) and the label of PILOT SELECT (10 instead of 4, and further left). The hint line of the battle maps is as wide as the screen: `tools/small_repairs.py` gives it room for four names of twelve letters and makes a line that is too wide smaller. |
| Tutorial pages | Three pages of `free/f2tuto.bin` had typed circles and triangles; they use the codes now (`text/edit_5_script.csv`). |

Checked in the game on 2026-12-20: Katsuragi's line about the area names, the hint lines of the large map and its lists;
with Enter changed to J in the Controls panel while the game ran; with four long names in one line ("Right arrow",
"Num -", "Enter", "Scroll Lock"); with a button that has no key; and with a simulated gamepad, after which one key
press brings the names back. Not checked: the other 60 or so script lines one by one.

### Key names on the buttons of the pulse check

The pulse check (the screen with the SUCCESS ZONE) shows a button at both ends of its three bars. They were the PSP's
△ ○ ✕; now they are the keys the player has for them, by default V, Enter and B. Asked for on 2026-12-21. They are
a picture and not text, so the change above did not reach them.

| Part | What |
|---|---|
| Picture | `game/cmnbtn.har` holds nothing else, and only the pulse check opens it. `tools/pulse_buttons.py` makes the 16 pixel symbols a sheet of parts 40 pixels wide, once for the left ends and once for the right, with the symbol at the outer end, where it was. `build/button_pictures` has both versions for `tools/put_pictures.py`. |
| In the program | Seven entries of the table at 0x22978c and the x of the right-hand buttons at 0x5841c and 0x58500 (440 instead of 464); `patch()` in the same tool, called by `tools/add_scenarios.py`. |
| In the pack | The part `your_keys` holds the symbols at twice the size, with the flag 2: the page may draw this picture itself. |
| On the page | `putSigns()` in `web/controls.js` draws the names on a canvas at eight times the game's size and hands it over with `pspweb_page_picture()` (`main.cpp`, `HdTextures::set_page_picture`, `GeGl::page_picture`). It does so whenever a name changes, so a running pulse check changes too. |

The names are those of the Controls panel, arrows included. A name of two words goes in two lines if that makes it
larger, and a long one is set smaller. While a gamepad is in use the renderer shows the game's own symbols. A button
without a key keeps its symbol beside the names of the others.

By touch all six ends say "Tap" (asked for on 2026-12-25), since the bars themselves are the buttons there. On a phone they
say so from the start; before, they showed the keys until the first touch. The app for Android does the same. The
files as they were are in `work/before_tap_signs/`.

The bottom bar says B, not Esc (asked for on 2026-12-27): B is nearer to the other two keys. It does the same as Esc everywhere and is
one of the keys to begin with. `putSigns()` shows it for as long as "Cancel, or △" has it, and otherwise the key that has the action.
Keys that a player had changed before are kept in the browser as a whole table, without B. `load()` in `web/bindings.js` adds it
there, unless that player changed the line of Esc or uses B for something else; `withB` in the table says that this is done, so a B
that was taken away stays away. The game's other texts still say Esc. `work/b_key/pulse_keys.mjs` starts a pulse check and presses
the keys; the files as they were are in `work/before_b_key/`. The Mac and Windows apps have it since version 1.2.

```bash
$P -I tools/pulse_buttons.py $U build/button_pictures build/hd_parts/art build/hd_parts/your_keys
```

`$P` is Blender's Python (it needs numpy) and `$U` the `USRDIR` folder. Afterwards run `put_pictures.py` and
`hd_pack.py` as above.

Checked in the running port on 2026-12-21, in pulse checks started from the title screen by sending the waiting task
into the game's own routine (0x17ddf4): both kinds (EFFECT PULSE and RESULT PULSE); a round of ten hits out of ten
pressing only the keys shown; Enter changed to J in the Controls panel, after which J scored; changes while a pulse
check was on screen, with "Scroll Lock", "Right click", "Backspace", "Num +", arrows and a button without a key; and a
simulated gamepad, which brings the symbols back. By touch on 2026-12-25, with `work/touch/pulse.mjs` at the sizes of two
phones: "Tap" at all six ends, and nine taps along the three bars each sent the right button. Not checked: a pulse check that
comes up in play (it is the same routine) and a real gamepad.

### Key names beside ITEMS, TAKE and BASKET, and in the travel maps

Reported from play on 25 December 2026: the Status page still showed the PSP's ○ beside "ITEMS". All pictures and texts of
the disc were searched for buttons then, and these were the last ones:

| Where | Was | Shows now, with the keys as they come |
|---|---|---|
| Status page and its item page | ○ ITEMS, ○ STATUS | Enter |
| Convenience store | ○ TAKE, △ BASKET, ○ PUT BACK, △ SHELF | Enter, V |
| First row of the two travel maps | NERV Site △, Tokyo-3 △ | V |

| Part | What |
|---|---|
| Tool | `tools/label_keys.py`; its head says how it works. `patch()` in it is called by `tools/add_scenarios.py`. |
| The two rows | Text: the typed triangle is the code of the button now (see "Key names in the game's text"), with fewer spaces in front, so that the longest name ends inside the row. |
| The six labels | Pictures: button and word are one piece of the sheets `status00` and `con00` in `game/free.har`. The part `your_labels` of the pack holds both sheets with a number in bits 8 to 15 of the flags. |
| On the page | `putLabels()` in `web/controls.js` draws the key and hands it over with `pspweb_page_key()`. The renderer lays it over the button and moves the word behind it (`PageKey`, `GeGl::lay_page_keys`), also while the page is on screen. |
| Room in the store | Its four pieces are 92 pixels wide each now, so BASKET and SHELF moved inside the sheet (`build/label_pictures`) and stand 16 pixels further right on the screen. The words below them moved too, see "The sums in the store". |

As before, the symbols stay for a button without a key and while a gamepad or the touch controls are in use.

```bash
$P -I tools/label_keys.py build/menu_pictures build/hd_parts/sheets build/label_pictures build/hd_parts/your_labels
```

It reads `con00` in the part `sheets` as it was before the move. To build that part again, first take the new picture out
of the disc folder with `put_pictures.py out build/label_pictures`, and put it back in afterwards.

Checked in the running port on 25 December 2026: all six labels and both rows with the first keys; with bindings changed
while they were on screen, among them "Backspace", "Page down", "Right click", "Middle click", "Num +", "Side forward",
"Scroll Lock" and an arrow; with a button without a key; the labels of the Status pages and the rows with a simulated gamepad;
the pulse check once more. The store was opened by sending the waiting task into its routine (0xd7280), not by walking there.
By touch the store shows the symbols, which are on the touch buttons too. Not checked: a real gamepad and the Android app on a phone.
The files from before are in `work/before_key_signs`.

### Lists that go round

Up on the first row of a list goes to the last row, and down on the last row to the first. Asked for on 2026-12-20, for the
keyboard; it holds for a gamepad and the touch controls as well, because it is in the program. Only a new press goes round: a
key that is held still stops at the end, and the mouse wheel stops there too. Three lists
went round on the disc already: the title menu and the Attack List of a battle, also while a key is held, and the subjects of
Secret Info. They are as they were.

| Part | What |
|---|---|
| In the program | `tools/menu_cycle.py`, written in by `tools/add_scenarios.py`. Its head lists the seven places. Each reads the pad, or takes one step in a list, through a routine of our own, which on a new press at the end puts the cursor one place past the other end; the game's own step then lands on the row, with its sound and movement. The box with two answers is given the other direction instead. The routines live where an unused one was (0x15d950 to 0x15db9b). |
| On the page | The wheel presses up and down, so `roll()` in `web/controls.js` counts the rows still to go and stops at the ends. `chase()`, which takes the cursor to a row that was clicked, waits for the release of one press before the next; a press too many would go round now. |
| Plain lists | `listMenu()` in `web/controls.js` took the rows of a plain list for twice as many as there are (count plus what fits, instead of the smaller of the two). Put right at the same time. |

Checked in the game on 2026-12-20 with W, S, the arrows, held keys and the wheel: the battle commands, the scenarios, Options
and its box with two answers, the actions and the system menu in a room, Secret Info, Inventory, both lists of Relations and
the page of two people behind them, and the Attack List. The Tokyo-3 and NERV maps use the same list as the battle commands
and were not tried. A new program needs `./rebuild.sh --generate`.

### Captions: what somebody is doing

Reported from play on 2026-12-20: "when you ask someone how's work it says Respond instead of Response". The 1,800 labels of
the command table are shown in two roles, and Japanese uses one form for both: as a choice ("Respond", "Sit On The Bed") and
as a caption over what somebody else is doing. Choices stay as they were. Captions have a wording of their own now:
"Response", "It's A Gift" (choice "Say It's A Gift"), "Talking To Them", "Curt Reply", "Deflated", "Worried About Them".

| Part | What |
|---|---|
| List | `text/captions.csv` (jp, label, caption): 520 of the 750 different labels, used by 681 entries of the table. A label that is not in it is its own caption ("Work's A Breeze", "Awkward Silence"). `label` must be the label as it stands; the build stops if a row has no label, or if a caption has more than the 24 letters the box shows, with the spaces it needs. |
| In the program | `tools/captions.py`, written in by `tools/add_scenarios.py`; its head says how. Every label has a second pointer that led to an empty text; it leads to the caption now. Two places ask for captions: the plate at the top of a conversation (0xd94f8) and the box at the bottom right beside a person's picture (0xcdaf8). The routine lives where an unused one was (0x8d5cc to 0x8d74f), the texts (2,260 bytes; with the two routines behind them the 2,376 bytes there are full, so a longer caption needs a shorter one elsewhere) in more of the C++ unwind table, which now ends at 0x1af974. |
| What you do yourself | After a choice its row moves up and stays as the plate, so your own turn shows the choice as you picked it ("Ask If Work Is Busy"). |

`python3 -I tools/captions.py psp-web-recomp/games/eva2psp/root/EBOOT.BIN` lists what the program shows, with the numbers of
the conversation pieces. Checked on 2026-12-20: the routine run for all 1,800 entries in a small interpreter, and in the game
two conversations with Misato, with "Talking To Them", "How It's Going" and "Work's A Breeze" on the plate and "It's A Gift"
in the box. "Response" and the longest caption were seen by leading other entries to them in the memory of a test copy; the
talk in which the game itself uses "Response" did not come up. Picture: `build/pictures/translation/captions.png`. Along
the way "Going To Meet The Visitor" became "Going To Meet Visitor" (`text/edit_5_program.csv`): the box cut off its last letter.
A new program needs `./rebuild.sh --generate`.


### What exists only on the PS2 disc

| PS2 material | In the master build? |
|---|---|
| Opening movie (`MOVIE/OPENING.PSS`, 90 s) | Yes. Converted to `web/opening.mp4` (picture by ffmpeg, sound by `tools/pss_audio.py`) and played by `web/index.html` before the game page. The PSP game itself has no movie player. |
| Script text | 10,312 of the 10,761 PS2 event lines are on the PSP disc already. Of the 449 that are not, 124 are reworded on the PSP and 177 are battle callouts in their PS2 wording (the PSP battle has its own callouts for the same events, and those that match show in English, e.g. "Area E-9 Weapon Building destroyed!"). Per scene: `build/report/ps2_scenes_on_psp.csv`. Nothing was added. Whether the PSP program would ever ask for one of them was not checked: it builds scene names from a prefix and a number (`bs`, `ba`, `bb`, `tev%04d`, `cev%04d`, ...). |
| Scenarios "Another World" (S006), "Toji Again" (S008, トウジふたたび; earlier called "Tokita Returns" here by mistake) and 補完される心 (S012 to S027, one file per character) | The first two are in the scenario menu as numbers 19 and 20: see "PS2-only scenarios: in the menu". The sixteen 補完される心 starts are converted (`build/scenarios/ps2_s012.dat` to `ps2_s027.dat`) but not offered: twelve of them are the starts the PSP disc reworked into its own scenarios 2, 4, 7 to 11 and 13 to 17. |
| Sound (`SOUND`, `STREAM/*.vb2`) | No, except the two effects in the opening of "Another World" (`tools/scene_sounds.py`). PS2 sound bank and stream formats; the PSP disc has its own sound files in its own format. Not converted, and the two were not compared (nor were the voices): the quality comparison covered pictures only. |

### PS2-only scenarios: in the menu

The PS2 disc has two story scenarios the PSP disc dropped: アナザー・ワールド, "Another World"
(`GAME/S006.DAT`, Shinji, a world without Angels) and トウジふたたび, "Toji Again" (`GAME/S008.DAT`,
Toji, after the last Angel). Both are in the PSP game's scenario menu now, as "SCENARIO - 19" and
"SCENARIO - 20", always offered, and each starts with its PS2 opening scene in English.

| Part | What was done |
|---|---|
| Start state | A scenario start is the same kind of file on both discs, a list of records, but the PSP has records the PS2 lacks and rebalanced the rest. `tools/convert_scenario.py` carries over what the PS2 file changes against the PS2 file the PSP template was made from; layout, tables and checks are in `build/report/scenario_layout.md`. The cast (record 3: who is in the world and in what state) is taken from the PS2 file as it is, because the PSP re-decided it scenario by scenario and the template's value is another scenario's decision. Written as `game/ps2s006.dat` and `game/ps2s008.dat`. |
| Scenario number | 20 and 21. Numbers 1 to 18 are the PSP's own scenarios and 19 its watch mode; a number above 18 gets none of the PSP's story events, so after the opening the two play as free starts. |
| Menu | `tools/add_scenarios.py`: enlarged copies of the scenario list (was 18 rows at 0x1e63c8) and of the file-name table (20 at 0x1e6560) written over the last 0x3a0 bytes of the C++ unwind table (the letter-spacing routine and its table sit there too), the four places in the code that name the tables pointed at the copies, the list loop raised to 20 rows, and its "offered" test widened. Twenty rows is all the screen's work area holds. |
| Opening scenes | The table that gives a scenario number its opening (0x1c3948) is copied and enlarged the same way; 20 and 21 get event kind 7, `event/s%3.3d.har`, which the PSP program still knows though its own disc never uses it. `event/s006.har` and `event/s008.har` are built from the PS2 archives: the script as it is, lines replaced by the corrected English (with the seven rewordings of `text/edit_4_openings.csv`, and wrapped again to the box where needed), voice numbers changed to the PSP's (see "Voices in the two openings"); the four backgrounds taken from the PSP disc, which has them under the same names; the title card (`st_t06`, `st_t08`) made smaller, 512 x 448 to 480 x 272. |
| Title plates | Two more plates in the sheet `scn01` of `game/title.har`, built from the game's own plate and digits; the title is drawn by `tools/draw_text.swift` (Hiragino Mincho W6). `tools/put_pictures.py` then replaces the sheet with the one that has all plates in the same lettering (see "Menu and battle pictures drawn for this build"). |
| Save icons | A save takes its icon from `game/save.har` by the scenario's number, and the disc ends at `ls18.png` (`ls19.png` is the empty place). Until 2026-12-19 "Save Data" therefore froze the game in these two scenarios. `tools/scenario_icons.py` draws `ls20.png` and `ls21.png` from the art of icons 1 and 13 (kept in `build/scenarios/titles`); `tools/add_scenarios.py` adds them to the archive with `har_put()` of `tools/nge.py`, which also writes the archive's table of names. That table, made again for all 336 archives that have one, was the same byte for byte. |

Seen in the browser port: both rows in the menu with their plates, player portraits and
descriptions. "Another World": the opening plays from the narration to Shinji's last line over
the apartment background, then the game starts with Shinji in his room at Misato's at 08:01 with
Asuka, Misato and Pen Pen near; a talk with Pen Pen ran in English. "Toji Again": the whole
opening was recorded frame by frame: the school background, Toji's and Misato's portraits, every
line, the title card, then Toji in the Eva cage at 10:06 with Misato near; Toji walks, the clock
runs, the action and status menus open. 60 frames a second throughout. After the change the
PSP's own scenario 2 was started again: its own opening and title card play and it reaches play.

Placement, checked against the PS2 files:

| | PS2 | In the game |
|---|---|---|
| Start place, hour, player | S006: (-3.0, 5.2), 08:00, Shinji. S008: (-9.5, 13.0), 10:00, Toji | The same bytes. On screen: Shinji's room at Misato's; the Eva cage. The PSP kept these coordinates in 17 of its 18 own starts, so they name the same places on both discs. |
| Cast of "Another World" | Shinji, Asuka, Rei, Misato, Hikari, Toji, Kensuke, Kaworu, Pen Pen in the world; Gendo, Fuyutsuki, Ritsuko, Maya, Hyuga, Aoba and Kaji not | The same 16 values. The first conversion left Kaworu out (the PSP template's value, kept because the PS2 file does not differ from its base there); fixed by taking record 3 whole. In the game the phone's "check whereabouts" list reads Asuka, Rei, Misato, Hikari, Toji, Kensuke, Kaworu, and Kaworu is reported at the junior high school. |
| Cast of "Toji Again" | Kaji and Kaworu dead, Hikari, Kensuke and Pen Pen away | The same 16 values (they were already carried). |
| Order inside the openings | the script | The script is the PS2's own, command for command; only the lines and voice numbers were changed. Both openings were recorded frame by frame: "Another World" runs emblem and narration, two lines in the dark, Shinji's room with Asuka's, Shinji's and Misato's portraits, the apartment front for Shinji's monologue, the title card, play. |
| Backgrounds | `f007_01a`, `f067_01a`, `f088_02a`, `f037_04a` | The PSP's pictures of the same names, compared side by side: three are the PS2 pictures cut to the wide screen; `f088_02a` (Shinji's room) is the PSP's own drawing of the same room from another side, with the moving boxes the PSP's 3D room also has. |
| Music and sound numbers | `0094` 8 and 11, `0092`, `0087` | Unchanged. Both discs number their music files alike (`BGM_08` and `bgm08`, the same gaps), which suggests the same tracks; not listened to. |

Voices in the two openings (since 2026-12-25). The PSP disc still has all 28 recordings, in `voice/na1.bin`, though none of its own
scenes uses them. It counts them 5,824 lower than the PS2: 31404 to 31417 ("Another World") are 25580 to 25593, 31430 to
31443 ("Toji Again") are 25606 to 25619. Each was compared with the PS2's by its sound. `tools/add_scenarios.py`
(`VOICES`, `voice()`) writes the PSP's numbers and stops if a page of a line has no recording. 17 of the 19 lines speak:
the narration of "Another World" has no number on the PS2 either, and the recording of the last line of "Toji Again"
("...") is empty on both discs. Both openings were played in a trial build and recorded: every recording is on its page, in order and
whole (likeness to the PS2's 0.89 to 0.98, at most 0.43 at any other place). The title cards are English ("English pictures from the PS2 version").

What does not carry over:

- **Memories, relationships and emotions.** The PS2 gives every character an authored memory
  table and works relationships out from it; the PSP gives all 18 of its scenarios one generic
  table and stores relationships in records the PS2 lacks. The converted starts carry the PSP's
  generic values, as the PSP's own versions of the PS2 scenarios do. What "Another World" changes
  on the PS2 is narrow: against the standard table (as in `S005.DAT`) 103 entries differ, 16 only
  in their time, and the other 87 are every character's memories of one topic (931, two memory
  types, no person involved) set to the same low weights. The PSP's generic tables have no
  memory of that topic at all, so nothing was added. A start with the full PS2 memory tables
  (`convert_scenario.py --memory ps2`) was tried through `Module.pspRemap`: it loads and plays,
  and the A.T. reading was 73 against 49 with the generic tables, so the PSP does seem to read
  them; it is not the shipped file because no PSP scenario is built that way.
- **Rules in the PS2 program** keyed to the scenario number: two "Another World" checks in
  `FREE.BIN` and one "Toji Again" check in `BATTLE.BIN` (not interpreted). The flag in the
  "Another World" start that switches off the game-over rule for eight lost characters is carried
  over and the PSP still reads it.
- How either scenario ends: both use the endings that all scenarios share (`event/e001` to `e004`), and the end is started by
  script command 0x86, the last one of a scenario's last event. Then comes the card `game/staff.har|titleeNN`, NN one less than the number inside the
  program, and the staff roll. The disc has 18 cards, so until 2026-12-24 the game stopped there for good; `tools/end_titles.py`
  draws the two that were missing (see "The six serious faults of the full check"). Neither scenario gets a "cleared" mark: the shared
  endings give it to 6 and 18 only, and "Scenarios completed" counts to 18.

### Pictures: which disc has the better one

`tools/psp_hgpt.py` reads and writes the PSP disc's pictures (layout in its first lines). All
12,993 are read without error and written back byte for byte (`tools/check_pictures.py`).
`tools/pair_pictures.py` pairs each with its PS2 picture and compares the two, scaled to a common
size (`build/report/picture_pairs.csv`; "finer" = same picture, PS2 has at least 1.2 times the
pixels over the part the PSP shows).

| Folder | PSP pictures | PS2 finer | By how much | About equal | Different picture or no partner |
|---|---|---|---|---|---|
| `map` (3D map textures) | 5,669 | 4,572 | 2 x 2 (64x64 from 128x128) | 182 | 915 |
| `chara` (3D character textures) | 528 | 492 | 2 x 2 | 0 | 36 |
| `btdemo` (battle scene textures) | 1,546 | 104 | 2 x 2, a few 4 x 4 | 1,138 | 296 |
| `face` (portraits) | 485 | 356 | about 1.3 x 1.4 | 0 | 129 |
| `event` (stills and backgrounds) | 3,570 | 410 | 1.07 x 1.25 to 1.65, vertical only | 1,865 | 1,161 |
| `game`, `im`, `btl`, `btface`, `free` | 1,195 | 60 | | 473 | 658 |

- The clear gain is in the 3D textures. Stills and backgrounds are mostly not better on the PS2:
  the PSP shows a 16:9 part of the 512x448 picture at about the same scale, usually with more
  colours (PSP 256, PS2 often 16), and 412 are scenes redrawn for the PSP under the same name.
- Portraits are finer on the PS2 but cannot be put into the game's files: the game draws a
  portrait at its pixel size, so a larger picture comes out larger, not sharper (tried). They are
  in the browser port another way; see "Finer portraits" below.
- 1,619 PS2 pictures have a name that is nowhere on the PSP disc
  (`build/report/ps2_only_pictures.csv`). Not looked at one by one.

### Finer textures: in the game

`tools/build_pictures.py` took the PS2 texture for 4,779 PSP pictures in 73 archives (`map` 4,226,
`chara` 458, `btdemo` 95; listed in `build/report/pictures_swapped.csv`) and wrote the archives to
`build/finer_pictures`. `./pictures.sh in` copied them into the port's disc folder.

What they are: 4,563 of the 4,779 are the face textures of the 3D characters (`NN_kao_*.hpt`,
64x64 on the PSP, 128x128 on the PS2). Every map archive carries its own copy of every
character's faces, so the 4,779 entries are only 252 different pictures. The rest are a few map
surfaces and the Eva and angel textures of `btdemo/eva*.har` and `angel.har`.
`build/pictures/swap/misato_face_before_after.png` shows one face before and after.

A picture is taken only if it is the same picture, whole on both discs, exactly 2 or 4 times the
size, powers of two, 8-bit on both, without a table of parts, and with no second PS2 picture of
the same name that fits as well. Checked offline: each written picture reads back as the PS2
picture, every archive keeps its entries, names and tags, and every repacked entry uses only the
kind of compressed block the PS2 game is known to need.

Seen in the game: after scenario 1's first battle the walk-around mode loads `map/mapobj10.har`
(208 swapped textures). Misato's 3D face, drawn from the 128x128 textures, sits correctly on the
model, the room draws normally, the page stays at about 60 frames a second and logs no error.
So the game places textures by position on the model, not by pixel.

Not seen: any other map, the `chara` archives, and the swapped Eva and angel textures (the first
battle loads `eva01a.har` and `sachiel.har`, which are not among them). No picture of the same
scene with the old textures was taken, so the gain on screen is shown only by the texture
comparison above. Some sets are mixed: where one PS2 match was not safe (Misato's `04_kao_b`,
three pictures) that picture stays at 64x64 beside its 128x128 neighbours.

```
./pictures.sh out    # put the untouched archives back (kept in build/orig_pictures) and rebuild
./pictures.sh in     # put the finer ones in again
```

Rebuilding `build/finer_pictures` itself needs both discs extracted; the extractions used here
were in a temporary folder and are not kept in the project. `btl/tabris.har` (two textures) is
left out because that archive also holds script text.

One pairing is made by hand (`PARTNER` in `tools/build_pictures.py`). The Kaworu who floats in the battle against the 17th Angel has three
faces on the PSP, but the PS2's battle archives hold one, so the pairing by name gave all three the same. They now
come from the PS2's `chara/kaworu00.har` (0, 5, 6: eyes open, half shut, shut). To renew single archives, name them at the end of the
line and give another report folder, otherwise the short list replaces the full `pictures_swapped.csv`:
`python3 -I tools/build_pictures.py build/report/picture_pairs.csv <PS2 disc> <pristine PSP disc> build/finer_pictures <other folder> btdemo/tabris.har btdemo/angel.har`.
Then copy the two archives into the disc folder and run the eight `put_pictures.py` steps.

### English pictures from the PS2 version

681 different pictures on the PSP disc (with the two title cards `add_scenarios.py` adds) hold
Japanese a player can read; `build/report/pictures_japanese.csv` lists them. 460 of them had an
English version in the PS2 project. These were fitted to the PSP pictures and are in the port, in
1,346 places. 61 more, the cards only the PSP has, and 90 of the menus and battle screens were drawn
new (next sections). Ten event illustrations were made with an image generator, and 36 logos, save
icons, credits, signs and textures were drawn by script.
Twelve small signs followed on 25 December 2026 (`build/more_signs`, see "The small faults of the full check: pictures").
The other 13 are still Japanese (column `english_in_port` empty; 19 more lines, "left out", need
nothing). They are small, cut off, written by hand or incidental; the user makes them with an image generator.

| Still Japanese | Pictures |
|---|---|
| Writing inside event art | 5 |
| Room textures 3, collages 4, the title logo's reflection in the water 1 | 8 |

`tools/refit_pictures.py` makes them (its first lines say how each kind is done) and
`tools/put_pictures.py` puts them in or takes them out:

```
P=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13    # has numpy
G=../eva2_recomp/ps2-web-recomp/games/eva2
U=psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 $P -I tools/refit_pictures.py \
        build/report/pictures_japanese.csv build/report/picture_pairs.csv \
        $G/data/files $G/data-english/files $U build/english_pictures      # 2 minutes; numbers at the end redo only those
python3 -I tools/result_parts.py build/english_pictures                    # the battle report's words cut where the English ends
python3 -I tools/put_pictures.py in build/english_pictures $U              # or out, for the Japanese ones
./rebuild.sh
```

`tools/result_parts.py` gives three sheets of the battle report (`btl/result.har`) other cutting rectangles, because the English
words are not as wide as the Japanese ones, and one sheet of the battle training (`btl/study.har`, `study06`), whose upper line stands lower. It also closes a slit in the M of MEDIUM and lets the comma of "EVA UNIT 01,"
down to the foot of its line (`rslt_f00`). If `rslt_f00` or `rslt_f01` changes, build `build/hd_parts/words` again.

`build/english_pictures` holds each picture before (`.jp.hpt`) and after (`.en.hpt`, `.png`) and
`list.csv`, which says what was done and every place it belongs. Keep the `.jp.hpt` files: they are
what `out` puts back. `put_pictures.py` can be run at any time; it replaces an entry only if it
holds exactly the picture expected, and names any place it leaves alone. After `./pictures.sh in`
or a new text build, run `in` again. (After `./pictures.sh out` the room textures are the small PSP
ones, for which no English was made; they are left alone.)

| Kind | Pictures | How |
|---|---|---|
| Cards, white on black | 321 | Same squeeze or cut as the PSP gave the Japanese card. For 51 the PSP had set the Japanese anew; there the English stands against the same margin. Four use a PS2 card of another name with the same words |
| Titles with an episode number | 9 | Title and number from two PS2 pictures, because the PS2 cards all say episode 1 |
| Episode numbers | 40 | Same resize as the Japanese |
| Signs in event art | 23 | Only the writing is laid over the PSP drawing, in its colours |
| Plain copies, credits | 45 | Same size on both discs; the credits keep the PSP's blue glow |
| Parts, own layouts | 22 | Battle report, warnings, logo, copyright line, two textures |

Checked: size, head and bits a pixel of all 460 are unchanged; every one of the 1,346 places reads
back as its English picture; the 2,264 other entries in the same 144 archives and files are
untouched; taking the pictures out of a copy gave back the Japanese ones. All 460 were looked at
beside the Japanese on review sheets.

Seen in the game (recompiled port): the title logo and copyright line, the story cards of scenario
1 up to its first battle (with "Angel Attack, Episode 1"), and the title card of "Toji Again". That
card said TOJI ONCE AGAIN then, as the PS2 English does; since 2026-12-24 it says TOJI AGAIN like the scenario list.

Not seen in the game:

- the battle report, where the game puts digits into gaps in the English words;
- the signs in event art, the seven room textures, the credits, and the cards of all other scenarios.

Known blemish: on the two pictures of the contract the paper beside the seals is patchy. On
`e001_19a` there are clear light spots next to the names; on `f053_01a` they are fainter.

### Title and story cards drawn for this build

`tools/draw_cards.py` draws the 61 cards that only the PSP has: 26 episode titles, 18 end titles and
17 cards in the middle of scenes, in 71 places. They are set like the PS2 patch's cards (Times New
Roman capitals, white, each line stretched to its box, the same weight of stroke) in the corners and
proportions of the Japanese layout. The episode numbers are the patch's own pictures.

```
$P -I tools/draw_cards.py build/report/pictures_japanese.csv build/english_pictures \
        $G/data/files $G/data-english/files $U build/drawn_pictures        # 10 seconds; P, G, U as above
python3 -I tools/put_pictures.py in build/drawn_pictures $U                # or out
./rebuild.sh
```

To change a wording or a position, edit the tables at the top of the tool and run these again. The
refit has to be there first: six end titles take their title from it. Run `tools/respace_cards.py`
afterwards (see "Crammed cards set again"): it sets some of these cards anew.

| Episode title | English |
|---|---|
| `titlec01` | BUT I LOVE THIS WORLD / EPISODE 1 |
| `titlec03` | KISS THE FRAGILE SPOT / EPISODE 1 |
| `titlec06` | ENDLESS REVERIE / EPISODE 1 |
| `titlec07` | A WOMAN IS FIRE / EPISODE 1 |
| `titlec08` | SALAD DAYS / EPISODE 1 |
| `titlec09` | VAGUE SKY / EPISODE 1 |
| `titlec10` | COBALT SKY / EPISODE 1 |
| `titlec12` | ALL MY HEART / EPISODE 1 |
| `titlec13` | UPON WAKING FROM THE DREAM / EPISODE 1 |
| `titlec14` | THE ONE WHO SAW SPRING / EPISODE 1 |
| `titlec15` | BROKEN WING / EPISODE 1 |
| `titlec16` | AS YET UNTOUCHED BY HUMAN HANDS / EPISODE 1 |
| `titlet02` | AN UNFAMILIAR CEILING / EPISODE 2 |
| `titlet03` | THE PHONE THAT NEVER RINGS / EPISODE 3 |
| `titlet07` | IN A MOMENT, HEARTS AS ONE / EPISODE 7 |
| `titlet08` | MAGMA DIVER / EPISODE 8 |
| `titlet09` | IN THE STILL DARKNESS / EPISODE 9 |
| `titlet10` | THE VALUE OF A MIRACLE / EPISODE 10 |
| `titlet11` | ANGEL INFILTRATION / EPISODE 11 |
| `titlet12` | THE SICKNESS UNTO DEATH, AND THEN / EPISODE 12 |
| `titlet13` | THE FOURTH CANDIDATE / EPISODE 13 |
| `titlet14` | A MAN'S BATTLE / EPISODE 14 |
| `titlet15` | LIES AND SILENCE / EPISODE 15 |
| `titlet16` | AT LEAST, BE HUMAN / EPISODE 16 |
| `titlet17` | TEARS / EPISODE 17 |
| `titlet19` | SINCERELY YOURS / EPISODE 19 |

| Story card | English |
|---|---|
| `c0117t1` | AND |
| `c0117t2` | TO EVERYONE |
| `c0210t3` | THIS PLACE IS FREEDOM |
| `c0601t1` | KYOTO, 1999 |
| `t0213t1` | NEXT MORNING |
| `c1013t1` | NEXT DAY |
| `t0102t1` | HUMAN INSTRUMENTALITY / COMMITTEE |
| `t0102t2` | SEVERAL HOURS LATER... |
| `t0505t3` | JAPAN HEAVY CHEMICAL / INDUSTRIES CONSORTIUM / J.A. UNVEILING PARTY HALL |
| `t0505t1` | MEANWHILE |
| `t1003t1` | ANTARCTICA |
| `t1206t1` | NERV HQ / 2,008 METERS UNDERGROUND / TERMINAL DOGMA |
| `t1405t1` | THE PLAN SEEMED FOR A TIME / TO HAVE FAILED, BUT |
| `t1405t2` | IN THE END, SHINJI IKARI / CAME BACK ALIVE |
| `t1901t1` | I FEEL SICK |
| `t1905t1` | THANK YOU, / MOTHER... |
| `t1905t2` | THANK YOU, / FATHER... |

The end titles (`titlee00` to `titlee17`) repeat the title of their scenario with THE END. Those of the two PS2-only
scenarios (`titlee19`, ANOTHER WORLD, and `titlee20`, TOJI AGAIN) are made by `tools/end_titles.py` in the same style.

How the wording was chosen: scenario titles are the names already in the program text, filled out where
that text had been cut to its room ("Ablaze" is A WOMAN IS FIRE, after the line in scene `cev0710`;
"Who Saw Spring" and "Upon Waking" are complete sentences here). The titles of scenario 1 are
translated literally, as the PS2 patch does, not taken from the English TV release. Terms follow the
script and the PS2 cards (CANDIDATE, NEXT DAY, HUMAN INSTRUMENTALITY COMMITTEE). "Women's War" in the
program text is A WOMAN'S BATTLE on the cards, as on the PS2 card; not brought into line.

Checked: size, palette and head of all 61 are unchanged; all 71 places read back as the English card
and the 370 other entries of the same 47 archives are untouched.

Seen in the game (recompiled port), each compared with the drawn card pixel by pixel, no difference:

- all 61, one after the other, in a test scene made from the bytes in the port;
- the 26 episode titles and the 17 story cards in their own scenes, in all 53 places. The scenes
  were started as the opening of scenario 1 (`Module.pspRemap` with the script entry renamed
  `tev0101`), not by playing up to them. `tev1904` was too big for that and ran with some
  backgrounds replaced;
- the end title of scenario 1 at the start of the real staff roll. The ending is started by script
  command 0x86, the last command of a scenario's last event. The other 17 end titles were only seen
  in the test scene.

`build/report/drawn_cards_in_game.png` shows all 61 as the game drew them. A press of X skips a card.
No scenario was played to its end.

### Crammed cards set again

Many English cards were squeezed into the width and the number of lines the Japanese had, though most
of the screen was empty: their letters came out at a fifth to two fifths of their normal width.
`tools/respace_cards.py` sets those again: same words, same typeface, on more lines, key words large
and linking words small, like the cards of the PS2 patch that have room. No letter is narrower than
0.59 of its normal width now. The tables at the top of the tool hold every line break and box.

| Cards | How many |
|---|---|
| Set again because they were crammed | 184 |
| Titles moved out of the way of the episode number the game lays over them | 14 |
| Only the episode number down the side made lower, same length (18 titles, 20 numbers `st_y`) | 38 |
| Set again for a name: COMMANDER'S OFFICE (`f014_03a`), THE DIRAC SEA (`n011_53b`), TOJI AGAIN (`st_t08` of `game/subtitle.har`) | 3 |

Left as they were: cards that read well, and the names and numbers of the Angels, which are tall on
purpose. One wording changed: DETAILS UNKNOWN - UNDER INVESTIGATION has a line break for its dash. Since
2026-12-24 the cards also use the names of the text: SPEAR for LANCE, FIRST, SECOND and THIRD CHILD for CHILDREN,
DIRAC SEA for SEA OF DIRAC, TOJI AGAIN. `n011_53b` keeps the height of the PS2 card, so its letters are narrower (.45, .54).

```
$P -I tools/respace_cards.py                                    # after refit_pictures.py and draw_cards.py; card names redo only those
python3 -I tools/put_pictures.py in build/english_pictures $U
python3 -I tools/put_pictures.py in build/drawn_pictures $U
$P -I tools/build_hd_cards.py text/hd_cards.json build/hd_parts/cards && python3 -I tools/hd_pack.py build/hd_parts build/hd
./rebuild.sh
```

It writes the new lines into `text/hd_cards.json` too, so the finer version stays the same card.

The titles `st_t11` to `st_t50` are the ones the game picks by itself at the start of an episode, from
the second on (routine 0xce298). The number (`st_x` across, `st_y` downwards) goes into a corner that
a table at 0x658fc of the data segment names for each title, 10 pixels from the side and 5 from the
top or bottom. The tool stops if a title it sets runs into that corner.

Checked: size, palette and head of every picture unchanged; all 1,417 places on the disc hold the new
pictures; every card looked at beside the old one; no title touches its episode number.

Seen in the game (recompiled port): five of the cards set again in their own scenes (scenario 1 and
`cev0401`), and titles 26, 28, 29, 31, 39 and 41 with their numbers, up to EPISODE 14. For those the
episode number (data segment 0x1e1450 + 9660) and the list of titles already used (+ 9668) were
changed in memory; they were not reached by playing. The battle report cards were not seen in the
game: that scene only plays after a battle.

### English event illustrations

`build/event_pictures/list.csv` gives the 82 locations of the store doors (1 and 2),
station views (6 to 8), Cobalt Sky ticket (12), Moca prize board (15), postcard (21),
blackboard (23) and register (27). The numbers refer to the original 33 event pictures
that lacked English art. The ticket keeps its all-zero date and the register uses the
original short year, month and day.

The English art is in `build/event_pictures/art`. The importer fits the lettering areas
to the original PSP palette and keeps the other pixels. To reapply after a disc rebuild,
run these commands from `eva2_psp`. The first step needs Node and FFmpeg and can be
skipped unless the art changed.

```sh
node tools/import_event_art.mjs
U=psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR
python3 -I tools/put_pictures.py in build/event_pictures "$U"
python3 -I tools/check_event_pictures.py check
./rebuild.sh
```

Use `out` in place of `in` and rebuild to restore just these Japanese textures.
The check reads the installed copies and writes decoded PNGs to `build/event_pictures/english`.
Keep the original `.jp.hpt` files for restores.

### Menu and battle pictures drawn for this build

`tools/draw_menus.py` draws the 87 pictures of the menus and battle screens, and the four sheets with
the title menu's words reflected in the water: 91 pictures in 92 places, nine archives. Each starts
from the PSP picture. The Japanese is taken out, the plate or panel under it is filled in again, and
the English is drawn in the same colours and the same box. Icons, frames, portraits and digits are
the game's own.

```
OPENBLAS_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 $P -I tools/draw_menus.py \
        build/report/pictures_japanese.csv $U build/menu_pictures          # 30 seconds; P and U as above; names at the end redo only those
python3 -I tools/put_pictures.py in build/menu_pictures $U                 # or out
./rebuild.sh
```

`list.csv` in the output folder gives the English on each picture. To change a word, edit the table of
that picture in the tool and run the three commands again. The tool starts from the Japanese originals it
kept (`.jp.hpt`), so do not delete them. If the folder is made from nothing, the Japanese pictures have to
be in the port, with the two scenarios of `add_scenarios.py` already in the plates.

| Where | Pictures |
|---|---|
| Title screen: subtitle, menu words, their reflections | THE CREATED WORLD, SELECT SCENARIO, LOAD DATA, OPTIONS, WATCH MODE |
| Scenario list: heading, 20 plates, the same plates lit up, 48 large names | the titles are those of the episode cards |
| Walking: name tags, map icons, status, items, relations, secret info, tutorial, shop | HUNGER, THIRST, SLEEP, WC, BATH; LIKING, INTEREST; EAT, DRINK, BED, VEND, SHOP |
| Battle: gauges, Evas and Angels, buildings, attack sheet, pilot selection | ARMOR, HAYFLICK, SYNC RATE, ATK DIR, CHARGE TIME; UNIT, 3RD ANGEL, SACHIEL; GO, WAIT |
| Others | watch mode, loading screen, impulse game |

Some words are shorter than the script's because the box is small: GO and WAIT for a pilot's order, WC,
VEND for the vending machine, REINF. SHIELD, MP EVA SWORD. The large names stop short of the
information box, so ASUKA LANGLEY is set narrower than SHINJI IKARI. MASS PROD on the plate of the mass production
Evas stands in one row, because the game lays the unit's number over the lower half (0x15ee30).

`title.hpt`, the reflection of the logo, is the one reflection still Japanese. `build/report/pictures_left.png`
shows it with the other 23 pictures left.

Checked: size and head of all 91 are unchanged; all 92 places read back as the English picture and the
186 other entries of the same nine archives are untouched. Every picture was looked at beside the
Japanese one.

Seen in the game (recompiled port):

- title screen with its menu words and their reflections, and the scenario list with plates and names
  for the six scenarios a new player can start (1, 2, 3, 4, 19, 20);
- walking, in scenarios 2 and 19: name tags, status, items, relations with the chart, secret info,
  tutorial, options, the Tokyo-3 map with its place icons, the shop's shelf and basket;
- battle, at the start of the first battles of scenarios 1 and 4: gauges, Eva and Angel names, unit
  status, attack sheet, whole map; and the loading screen.

Not seen in the game, only on the review sheets: pilot selection, the impulse game (`pulse00`), watch
mode (locked on a new save), the "no entry" marks on the map, the tutorial speaker tags, and the plates
and names of the other 14 scenarios.

### Logos, save icons, credits and signs drawn for this build

`tools/draw_signs.py` draws the last 36: the disc's icon and background, the 20 save icons and
backgrounds with Japanese on them, four sheets of the staff roll, eight pictures of event art and two
textures of Shin-Hakone-Yumoto station.

```
OPENBLAS_NUM_THREADS=2 VECLIB_MAXIMUM_THREADS=2 $P -I tools/draw_signs.py \
        build/report/pictures_japanese.csv build/english_pictures build/menu_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME build/sign_pictures      # a minute; names at the end redo only those
python3 -I tools/put_pictures.py in build/sign_pictures $U                 # or out; P and U as above
./rebuild.sh
```

It keeps the Japanese originals (`.jp.hpt`, `.jp.png`) and starts from them, so do not delete them. The
save icons and the disc's two pictures are plain PNG files; `put_pictures.py` handles those too.

| What | How | English |
|---|---|---|
| `ICON0.PNG`, `PIC1.PNG`, `ls00`, `lsyy` | The English logo and subtitle of the title screen, laid over the Japanese ones at the same size | NEON GENESIS, THE CREATED WORLD, master edition |
| Save icons `ls01` to `ls18` | Scenario titles as on the episode cards. What the Japanese letters hid of the face comes from the portrait of the scenario screen the icon was made from; only for `ls05` there is none with that look, and its hair was filled in smoothly | ANGEL ATTACK to SHIBAMURATIC BALANCE |
| `staff17` to `staff20` | White on blue glow like the other credits. Each name has its rectangle in the sheet's header; the names were sorted into the sheet anew and the rectangles moved | 31 staff names, roles, the production lines |
| `c060105`, `c142702` | Lettering at the slant of the sign | METAPHYSICAL BIOLOGY LABORATORY NO. 1, Fuyutsuki; Toji Suzuhara |
| `t030201`, `t150701` | Same | UNDERGROUND SHELTER 334, TOKYO-3 DISASTER PREVENTION SECTION; PLAY MESSAGES, AWAY, SPEED DIAL, REDIAL |
| `t050201` | The blacked-out report. The black bars stay; the English between them is made to read on across them | FIRST INTERIM REPORT ON THE OBJECTS CALLED ANGELS AND THE HUMAN INSTRUMENTALITY PROJECT (TENTATIVE) |
| `im1601a`, `im1601c`, `c160203` | Card and sticker of the prize draw; the new sticker is bent onto the can like the old one | ATTACH ENTRY STICKERS HERE, COLLECT 5 TO WIN!; 5 STICKERS, 5000 WIN PRESENTS!! |
| `y04`, `y12` | Station signs, worded as in the event pictures 6 to 8 | SHIN-HAKONE-YUMOTO STATION, HAKONE TOZAN RAILWAY, COIN LOCKERS, SOFT SERVE, SANDWICHES, HAKONE SOUVENIRS |

The staff names in Roman letters are readings. Most were found in the credits of other games; three
are less sure: Kei Hirono (one source spells it Hirano), Asuka Shimizu and Nanae Yamada (the usual
readings, not found in print).

Left as they are: the bits of Japanese in the dim collage behind the logo on `PIC1.PNG` and `lsyy`.

Checked: size and head of all 36 are unchanged; every one was looked at beside the Japanese picture;
all 36 places read back as the English one and the 83 other entries of the same eleven files are
untouched. Taking them out of a copy gave back the Japanese ones.

Seen in the game (recompiled port); `build/report/signs_in_game.png` shows them as the game drew them:

- the seven full-screen event pictures, compared pixel by pixel, no difference. Five ran in their own
  scenes, started as the opening of scenario 1. `c160203` and `im1601a` belong to the vending machine's
  prize draw (`im/im1600.har`), which was not played; they were shown in place of another scene's picture;
- the four credit sheets in the whole staff roll, from the end title to the last copyright line;
- both station textures, walking at Shin-Hakone station in scenario 2;
- `ls02` in the page's save list, with `lsyy` in the same save, and `ls00` with `lsyy` in the system
  save the ending writes. The bytes in the saves are those of the drawn pictures.

The other 17 save icons were later written into saves too, byte for byte the drawn ones (see "Save screen text").

Not seen: the disc's own icon and background (only a PSP's menu shows them)
and the small sticker `im1601c`.

### Finer portraits: in the browser port

The dialogue portraits come from the PS2 figures without changing a game file. The port's
renderer looks every texture the game binds up in a pack by a hash of its data and, on a hit,
draws from the pack's picture instead; texture coordinates stay in the game's own texels.

| Part | Where |
|---|---|
| Renderer | `psp-web-recomp/profile/host/hd_textures.cpp` and `.hpp`; hooks in `ge.cpp` (lookup when a texture is decoded) and `ge_gl.cpp` (`texture_for_state`, sampler choice) |
| Pack | `build/hd/index.bin`, `build/hd/pictures.pak`, joined by `tools/hd_pack.py` from the parts in `build/hd_parts/`; the portraits are the part `faces` (14 MB, 344 pictures). `rebuild.sh` links `build/hd` into the page as `hd/` |
| Builder | `tools/build_hd_faces.py`, output folder `build/hd_parts/faces`, then the joiner (see "Finer lettering in pictures"); per-archive results in `build/report/hd_faces.csv` |
| Check | `tools/check_hd_pack.py`; before/after pictures in `build/pictures/hd/` |

Both tools need numpy, which the system Python here does not have; they were run with Blender's
Python (`/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I`).

What was measured, per archive: the PSP face (282 x 320) is the top 471 rows or so of the PS2
figure (384 x 672), smaller by about 1.355 across and 1.469 down. A PSP mouth or eye picture is
not the PS2 one made smaller: it is a piece cut from the smaller figure with that part laid on,
and in 54 archives the three frames of a kind are in another order than on the PS2. The pack
holds the PS2 figure's top rows as they are, and a sheet rebuilt from the PS2 figure and parts.

| | Archives (of 260 in `face`) |
|---|---|
| Face and its sheet of eyes and mouths from the PS2 | 172 |
| PS2 suit has other colours | 2 (`f13_10`, `f13_11`: Toji in the plugsuit; `RECOLOURED` in the tool). Enlarged from the PSP's own by `tools/build_hd_art.py` instead |
| Face from the PS2, sheet left as it is (a part did not match) | 2 (`f05_05`, `f16_10`) |
| No PS2 archive of that name (new on the PSP) | 81 |
| PS2 picture differs | 3 (`f03_12`, `f15_04`, `f15_09`) |

Checked: every pack entry unpacks to its stated size and sum; drawn at the PSP's size with the
renderer's mapping, the faces differ from the PSP's own by 1.3 on average (0 to 255; worst 3.2)
and the 1,050 parts by 3.1 (worst 7.4). In the game: Shinji's first portrait of scenario 1 was
compared with and without the pack at the same frame: same place and size, eyes in line, visibly
sharper. The pack as last built (softer outline, frames reordered, 10 more archives) was then
seen in the game with `?timer`: the same portrait, cropped 1:1, is sharp with a smooth outline
and the eyes in line, and Toji's and Misato's portraits in the "Toji Again" opening draw in
place. Not looked at one by one: the other portraits.

Limits: the portraits in the pack carry no palette, so one the game recolours through its palette
would get the uncoloured replacement (none seen). The pictures made with waifu2x do carry theirs
(see "Finer drawings"). The pack is for the recompiled port only; PPSSPP has its own texture replacement, for which no pack was made.
To switch it off, remove `psp-web-recomp/build/web-eva2psp/profiles/web/hd` (a link) and reload.

### Finer letters: in the browser port

The browser uses Helvetica Neue Medium for printable English text in dialogue, menus and
information pages. The game still decides where lines start and wrap. The renderer uses the
font’s own fractional advances inside each line, including narrower letters like i and l.
The original game files and text embedded in pictures are unchanged.

| Part | Where |
|---|---|
| Font sheet and pack reader | `psp-web-recomp/profile/host/hd_font.cpp` and `hd_font.hpp` |
| Unpacking, for the finer pictures too | `hd_unpack.cpp` and `hd_unpack.hpp` |
| Sheet selection and placement | `ge.cpp` (`refresh_texture`) and `ge_gl.cpp` (`layout_letters`) |
| Pack | `build/hd/font.bin` (2.5 MB, 1,334 glyphs at 2×, 3× and 4×) |
| Builder | `tools/build_hd_font.py` with `tools/glyph_raster.swift` (macOS with NumPy) |

The game stores 20 × 20 cells on a 256 × 512 sheet, with 4 bits per pixel. The renderer
hashes each cell’s 200 bytes to find its replacement. It updates only changed cells and
uses the 2× sheet at native resolution. Missing glyphs fall back to the game’s own pixels.
The original EVHF pack still works with the original spacing.

A sheet holds only how solid each pixel is, in one byte; the shader adds the colour. All palettes that
grow solid evenly share one sheet, any other gets a sheet with its own curve. Until 19 December 2026
each palette had a coloured sheet to itself, and the same palette counted as a new one whenever
leftovers of an older, larger palette had changed behind it. That made five or six sheets on the way
into Shinji's room instead of one.

The EVH2 pack stores both the PSP step from `tools/font_spacing.py` and the outline advance
in 1/64-pixel units. The game skips drawing spaces, so the renderer uses the PSP step to
recognize a word gap. It places each letter and its shadow together and scales a run down
only when it exceeds the original width. Japanese and other non-ASCII glyphs keep their
Hiragino Sans W5 fitting and the game’s positions. The one exception is ♪ (`SIGNS` in the builder): the letters
end before the place the game gives it, so `layout_letters` moves it up to them. A step of a whole cell (20) in the
pack tells the renderer so, and the note is drawn 2 columns further left and 2 rows higher.

To place them the renderer has to know the size the game draws at, and the game cuts every edge to
whole pixels: a letter 14 or 15 rows high may be drawn at 0.72, 0.76 or 0.8. `letter_scale` therefore
looks at all letters drawn together and takes the size at which every cut fits, trying 0.8 first. Until
19 December 2026 the size was read from one letter's height in steps of 0.1. That was wrong for the boxes
of the status page: words came apart ("N orm al") and changed size from one to the next.

To change the English font, edit `LATIN_FONT` in the builder. Regenerate the pack from
`eva2_psp` and reload the page. The browser does not need the font installed.
The game in Japanese has a pack of its own, `build/hd/font.japanese.bin` (2,712 letters, 5.7 MB): the same command with
`--japanese` in front of the font and `EBOOT.JA.BIN` in place of `EBOOT.BIN`.

```bash
/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I tools/build_hd_font.py psp-web-recomp/games/eva2psp/root/flash0/font/jpn0.pgf psp-web-recomp/games/eva2psp/root/EBOOT.BIN build/hd
```

Checked in Chrome on the scenario menu, scenario 2 dialogue, the system menu and the Second
Child Public Info page. All four resolution settings kept the same five lines on that page.
See [before](output/playwright/second-child-before.png) and [after](output/playwright/second-child-after.png).
The separate 16-pixel font is outside this renderer.

The change of 19 December 2026 was compared with the code before it on 14 recorded scenes (menus, dialogue, a
walk through the room, status, items, relations, secret info, tutorial) at 2×, 3× and 4×. Only the three boxes of
the status page differ, and the label of the command at hand, which is now drawn at its own size (0.72 instead
of 0.7). Battles were not compared.

### Finer lettering in pictures: in the browser port

Pictures that hold only lettering (title and story cards, menu words, plates, battle labels, episode
numbers, staff credits) are drawn again at four times the game's size. They use the same lookup as the
portraits, so no game file is changed. Pictures with a drawing in them are the next section.

| Part | Builder (all need numpy, see above) | Holds |
|---|---|---|
| `build/hd_parts/cards` | `tools/build_hd_cards.py text/hd_cards.json build/hd_parts/cards` (3 min) | title and story cards, from the recipes in `text/hd_cards.json` |
| `build/hd_parts/sheets` | `tools/build_hd_sheets.py <USRDIR> build/hd_parts/sheets` (40 s) | menu sheets whose English was drawn here |
| `build/hd_parts/words` | `tools/build_hd_words.py <USRDIR> build/hd_parts/words` (4 min) | the PS2 patch's sheets, the staff credits and the disc's own Latin labels |

`<USRDIR>` is `psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR`. After any of them, join the parts
and reload the page; the page itself need not be rebuilt:

```bash
python3 -I tools/hd_pack.py build/hd_parts build/hd
$P -I tools/hd_pack.py --check build/hd
```

The second line unpacks every picture and compares its size and sum; like the waifu2x builder it needs
numpy. The joined pack holds 3,422 pictures in 648 MB: 435 cards, 344 portraits, 58 menu sheets, 95 sheets of
words (together 85.2 MB) and 2,488 drawings (562 MB, see "Finer drawings"), and the buttons of the pulse check (`your_keys`, see "Key names on the
buttons of the pulse check"). The part `your_labels` replaces two menu sheets (see "Key names beside ITEMS, TAKE and BASKET"). The last two builders of the table also take
the names of single sheets at the end of the line (`... build/hd_parts/words live01 b_name00`) and then
change only those in the part. If the small picture itself changed (`tools/draw_menus.py`), build the whole part, without names: its key
is new, and a run with names leaves the picture under the old key in the part.
If a drawing itself changed, give `hd_add.py` the old key at the end, which takes the old picture out.
A few drawings can be renewed alone: run `tools/build_hd_art.py` on a folder that holds only their archives (with the same
subfolders), into a part folder that has no other parts beside it, then `python3 -I tools/hd_add.py <that part> build/hd_parts/art`, then join.

The title logo and its subtitle (`title00`, `title12`) come from the part `z_logo` since 25 December 2026. They were
redrawn with thin, hard outlines, without the soft glow and the grey between the letters, because the user found the
enlarged ones blurry; at 1768 x 552 and 1096 x 184 they are 288 and 66 KB in the pack instead of 845 and 129. The part's
name sorts last, so it wins over the older two in `words` and `sheets` at every join. Both are also there as PNG files.
No script of the project makes this part, so do not delete it. The index from before is in `work/before_logo_swap`, with
how to go back.

**"Master Edition".** Since 26 December 2026 the game says "master edition" where it said "another cases", in English and in
Japanese: under the title (`title12`, and its white flash `title13`), on the save icons (`ls00`, `lsyy`), on the disc's own pictures
(`ICON0.PNG`, `PIC1.PNG`) and in the credits (`staff18`), as well as in the title of the page and of the Mac's and the Windows window. The
word, its font and place are `EDITION` in `tools/draw_menus.py` and `tools/draw_signs.py`. After a change there: `draw_menus.py` and
`draw_signs.py` for those names, `build_hd_sheets.py` and `build_hd_words.py` for `title12 title13` and `staff18`,
`tools/master_edition.py fine` for the part `z_logo`, `hd_pack.py`, `put_pictures.py in` for both folders, `tools/master_edition.py
japanese <port root>`, `rebuild.sh`. In `pages_build/routes.json` the old keys of the three sharp pictures give way to the new ones.
The names inside the apps that updates and saves depend on (`eva2.anothercases` and the like) stay.
The pictures, packs and pages from before are in `work/before_master_edition`.

How a word is redrawn. `tools/hd_lettering.py` sets it in the likely fonts at a high resolution, shrinks
each try to the game's size and slides, stretches and tracks it until it lies on the game's own letters.
The nearest font wins and is drawn at four times the size in the same place, with the colour, fade, glow or
dark edge read off the game's picture. If no font comes near enough, the word is only enlarged with a smooth
outline. The limit is .93 alike (1 is the same), lower on sheets of very small letters (`LESS` in the builder).
The PS2 patch's heavy serif font is not on this Mac, so its capitals and digits were rebuilt from the cards
themselves into `text/hd_letters.npz`.

Only fonts that are installed may be named in the builders: asking macOS for one that is not makes it offer
a download, once for every process.

A dedicated worker reads the picture index and the font as binary files at startup. For each new picture
it reads the requested range of `pictures.pak`, decompresses it and checks its size and sum. The game can
show the original texture briefly until the replacement is ready. The worker queues up to 32 requests
and keeps up to 48 MiB of decoded pictures waiting for upload. A failed picture can be retried after 30 seconds.
Two pictures at most go to the graphics card in one frame (`kMaxHdUploads` in `ge_gl.cpp`), and none while a picture between two frames is drawn. On the way into Shinji's
room and into the Eva hangar no more than 8 MB were ever waiting.

The renderer keeps a 512 MiB budget for finer pictures on the graphics card, counting each mipmap level
(256 until 2026-12-20, when the user asked for twice that). `set_hd_budget()` sets another one: the app for Android takes a
sixteenth of the phone's memory, 512 MiB at most, and lets go of what is not on the screen when Android runs short, and of all while it is in the background (`evict_hd()`).
It tracks draw order and removes the least recently drawn pictures individually until the next one fits
(`make_room_for_hd` in `ge_gl.cpp`). A picture drawn within the last 30 frames stays even if that goes over the budget:
if one view ever needed more than fits, its pictures would otherwise push each other out without end. Tried on
2026-12-20 with the limit forced down to 16 MB in a copy of the page: the old renderer sent 686 pictures to the graphics
card in some 15 seconds of the first battle, the new one 6.

The user saw the bar at the bottom of the battle screen flicker after some time in a battle. It could not be
reproduced: the first battle was recorded frame by frame from start to berserk, with messages, menus, running out of
power and attacks, also at 1920 x 1088 and on a computer slowed down 20 times, and the bar stayed whole. That battle has
only 30 to 40 MB of finer pictures on screen and about 160 MB in use after five minutes, so the old limit of 256 MB
was probably not the cause. They are drawn with smaller copies (mipmaps), so they stay calm at
480 x 272 too. The sampler that does this must be taken off again before the finished frame is copied to the
page (`GeGl::present`): the frame has no smaller copies, and the whole screen turns black otherwise.

The cause was found on 20 December 2026 and it is not the pictures. The small gauge that floats over a unit
(`gauge00.hpt` to `gauge02.hpt`, drawn at `0x15d514`) sets its own scissor, and when the gauge is within nine lines of
the bottom edge the program clamps it to 448 lines, the height of the PS2 screen, instead of 272. The renderer took the
scissor as the height of the framebuffer: the front buffer grew over the back buffer that follows it in memory, every
second frame was then drawn into the front buffer's picture 272 lines down, and the 32 lines that no longer fit in its 512 were lost. From then
on the bottom of the screen showed line 239 smeared downwards on every second frame, until the picture size was changed.
Two changes: `ge.cpp` cuts the scissor at the far corner of the drawing region as the PSP does, and `ge_gl.cpp` takes the
surface that starts at a framebuffer's address before one that merely reaches over it, and never one in which the draw
would not fit. (The first turned out to do nothing here: the game's scissor routine, 0x18c4d0, sets the region along with
the scissor. See "Blurred and shaking after a while in a battle" below.) Checked on the title screen in headless
Chrome with a scissor of 448 lines forced once: with the old code the copyright line was missing in 8 of 14 captured
frames, with either change alone and with both in none. Not seen in a battle: no gauge was brought to the bottom
edge there.

Of the 687 words in the third part, 633 are set again and 54 are only enlarged. Those are mainly the small
EVA-0x, ANGEL and J.A. labels on the unit icons, the slanted CONVENIENCE STORE, the DESK, INFO and BTH tags, VOICE,
EVA TOKYO-3 and the NEON GENESIS EVANGELIONS logo letters. The builder prints the full list.

Seen in the running game on 19 December 2026: title menu, scenario list, a story card, the first battle (at all four
picture sizes), the room display with its action list, the main menu, Status, Relations and Secret Info.
From the title to the first battle a frame took 16.7 ms on average with the pack and without it, and none
took longer than 40 ms. Not seen in the game: the staff credits, the battle results, the training screens,
the headquarters monitor and most of the 434 cards. They were only compared with the game's own pictures.

#### Blurred and shaking after a while in a battle

Reported by the user on 22 December 2026: after some fighting the picture looks blurred and shakes, in 3D scenes, on the map
and in 2D alike, and a screenshot does not show it. Same gauge, same edge, what the changes above had left. The gauge
comes with a hit, 47 lines below the Eva. Once it touched the bottom edge, the front buffer still grew to 448 lines, over
the first 176 of the back buffer behind it. From then on both held the same lines, and every draw into one had them
copied into the other by way of the PSP's memory, at PSP size. The next frame drew over that, but a finished picture that
is shown for two refreshes (whenever too little moves for a picture between) was the coarse one in the second: the top
176 lines turned coarse and sharp again, about 12 times a second in the battle and at almost every refresh on the map and
in its menu, until the picture size was changed. The copying took time as well: 8.9 ms of processor time a frame
instead of 2.2 at 1920 x 1088.

| Change | File |
|---|---|
| A draw into a buffer that the display has shown ends at its line 271, whatever scissor and region say (`Ge::screen_buffer`, told by `sceDisplaySetFrameBuf`) | `ge.cpp`, `kernel.cpp` |
| A surface does not grow over the next one of its layout if the two are too large to be one (`GeGl::room_below`) | `ge_gl.cpp` |

`work/pacing/bottom_edge.mjs` brings it about in a minute: it shows the gauge in the first battle while a message is open,
slides it over the bottom edge, hides it again and compares every refresh with the two before.

```sh
node work/pacing/bottom_edge.mjs http://127.0.0.1:8613/index.html?direct [folder for pictures]
```

Refreshes in which the upper 11 of the 17 strips of 16 lines took turns, in 3 s after it (the lower 6 hardly ever did):

| Where | Before | Now |
|---|---|---|
| Battle, a message open | 37 of 177, 8.9 ms a frame | 0 of 179, 2.2 ms; also with either change alone |
| Living room in 3D | 19 of 151, 13.5 ms | 0 of 126 |
| Tokyo-3 map | 132 of 173, 5.9 ms | 0 of 156, 1.1 ms |
| The menu over the map | 159 of 178, 5.9 ms | 0 of 178, 1.8 ms |

Outside the battle the tall scissor was written into the game's drawing lists (`work/pacing/tall_scissor.js`) instead of
brought about by a gauge. On the new page a fight of four and a half minutes, watched picture by picture, left nothing
behind either. Short runs over the whole height during attacks look like the game's own shaking. Lines 96 to 111 alone
also took turns for two spells of a few seconds: too narrow for this fault, which covers 176 lines, and not looked into.

The dark band across the top of the battle screen is not a fault: it is part of the gauge's picture (`wk_ue02`, 80% black), on
the Japanese disc too.

### Finer drawings: in the browser port

Every other picture with a drawing in it (stills, briefing portraits, backgrounds, the title logo, the Angels
and Evas, battle maps, room and character textures) was enlarged to twice its size with waifu2x
(`work/waifu2x`, waifu2x-ncnn-vulkan 20250915). No game file is changed; the pictures are the part `art` of the pack.

```bash
/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 -I tools/build_hd_art.py <USRDIR> work/waifu2x/waifu2x-ncnn-vulkan-20250915-macos build/hd_art_work build/hd_parts/art
```

Then join the parts as above. The builder has four stages (`export`, `enlarge`, `again`, `finish`) and a stage's name
at the end of the line runs only that one. `enlarge` is the slow one: 7 minutes on an M2. `build/hd_art_work` grows to
1.3 GB and was deleted afterwards. `build/report/hd_art.csv` lists every picture with the setting used and how much of
its fine detail it kept.

How a picture is made. waifu2x doubles it once with its model for drawings (`models-cunet`). Colours are then pulled
back to the original's, since waifu2x shifts them slightly. Textures that repeat get a border of their own opposite
edge first, so their seams still meet. Transparency is enlarged on its own: soft edges by waifu2x, hard masks as a
smooth outline.
Since 25 December 2026 a cut-out that would lose more than 4% of its solid pixels that way keeps its lines of one pixel
(measured without the border of a picture that repeats):
its outline is made of the mask at twice the size with only the corners of steps cut (`outline()` and `stepped()` in the
builder). Of 241 cut-outs these are 13, which had lost 4 to 24%: netting, grating, the rungs of masts, stems and grass.

A cut-out (plant, tree, sign: solid or clear in the game's own picture) is drawn solid from half on and leaves nothing
below that, where a draw in a room or battle writes depth (`is_cut_out` and `u_tex_cut_out` in `ge_gl.cpp`). Otherwise its
smooth edge blends with the black screen before the wall behind it is drawn, which gave plants and trees a dark outline.
Left out are sheets that are less than a twentieth clear, and sheets where a square of 8 x 8 would lose two fifths of its solid
texels (six at least): chains, rods, netting, thin stems, pylons and lattice would fall apart into dashes. The first rule had only
a limit for the whole sheet and one for squares of 16 x 16, and broke the chains of the laundry hanger in Rei's flat (`rei_70`) and
the rods of the shelves in the Mini-Mart (`c_81`). 136 of the 3,421 pictures pass now, 239 did before.

| Noise removal | Pictures | Used for |
|---|---|---|
| Medium (`-n 2`) | 2,288 | everything that keeps at least 95% of its fine detail with it |
| None (`-n -1`) | 197 | the rest: 76 room textures such as walls, floors and asphalt, 56 stills, 43 battle textures and effects, 22 others |
| Interpolated, without waifu2x | 2 | the street tree and the hedge of the battles, whose leaves waifu2x turns into worm shapes (`LEAVES` in the builder) |
| Not enlarged | 36 | leaves, gravel, rock and TV static, which waifu2x turns into worm shapes; a pixel mesh, a gauge and a debugging font (`ALONE` in the builder) |

The first version (four times the size, strong noise removal for 1,616 pictures) looked too smooth and was replaced on
19 December 2026. Strong noise removal was as much to blame as the size: it wipes out film grain, scan lines and wood
grain at twice the size too. Fine detail kept, measured after shrinking the picture back to the game's size, for the
2,431 pictures that have enough of it to measure:

| | Four times, strong or medium | Twice, medium or none |
|---|---|---|
| Keep less than 95% | 692 | 6 |
| Keep less than 90% | 273 | 0 |

The disc holds 3,487 different pictures. 933 are in the other parts (`build_hd_faces.py` runs before this builder, which leaves out what other parts hold). Also left as they are: 9 that the game draws in
two palettes, 16 whose data begins another picture's data, and 6 of a single colour.

Index format (`tools/hd_pack.py`, `hd_textures.cpp`): `EVD2` with 64 bytes a picture adds hashes of the palette's
colours and transparency, and a flag. A picture drawn in other colours than the disc's keeps the game's own texture.
With the flag, pixels are stored as differences from their neighbours, which takes 0.64 bytes a pixel instead of 1.12.
The older `EVHD` (48 bytes) is still read. A finer picture repeats only if it stands for the whole game texture.

Seen in the running game on 19 December 2026 at twice the size: title, scenario list, stills of scenario 1 up to the
first battle, that battle, and Shinji's room, beside the same scenes with the older pack. Most of the 2,487 were only
compared by program with the game's own, not seen in the game.

Speed, M2, title to first battle at 1920 x 1088: 16.69 ms a frame on average and no frame over 40 ms, as without the
pack. The first run in a new browser process has about 14 frames of 40 to 150 ms, at the same points and as long
without the pack, probably while the browser compiles the game.

### 3D rooms at full size: in the browser port

Until 19 December 2026 the rooms looked coarse at every picture size, and were a blur at 480 x 272. They were drawn at
full size all along, then covered by the game's own blur effect.

How the game blurs a room, every frame:

1. It shrinks the finished picture to 128 x 64.
2. It reads the PSP's depth buffer as a 16-bit palette picture (through the memory mirror at 0x04600000). The palette
   turns distance into strength: 94% for the farthest 1.5% of the depth range, 71% for the next 1.5%, 6% for the rest.
   With a menu or a conversation open it is 94% everywhere.
3. It draws the small copy over the room at that strength.

Two faults in `psp-web-recomp/profile/host/ge.cpp` and `ge_gl.cpp`, both fixed:

| Fault | Fix |
|---|---|
| Depth stayed on the graphics card, so the game read zeros, took everything for far away and blurred the whole room | The renderer remembers at which address the game keeps each picture's depth, and does the palette lookup on the real depth at full size (`depth_at`, `colour_depth`). A block copy or a newer drawing over that memory ends it, and the old way is used |
| The 128 x 64 copy was kept at up to 512 x 256, so a wanted blur came out blocky | A copy at least 3 times smaller than its source is averaged to PSP size before it is drawn (`shrink`, `kBlurShrink`): only the part that is drawn, and not again until the source changes |

Rooms are now sharp up to 1920 x 1088. What the game wants blurred still is: far ends of corridors, the view outside,
and the room behind a menu or a conversation.

Seen on 19 December 2026 at 1920 x 1088: Shinji's room, the hallway and dining room of Misato's flat, the classroom and
the school corridor, Rei's hospital room, the action and main menus, a conversation, the town list, the first battle's map and lists.
Shinji's room, the hallway, the classroom and the corridor were compared at all four picture sizes. Not seen: an attack
scene in a battle, the NERV rooms.

Speed, M2, standing in Shinji's room at 1920 x 1088, 900 frames: 6 frames over 25 ms instead of 436, and 1.3 ms of
processor time a frame instead of 4.2, because nothing is read back from the graphics card any more. Title to first
battle is unchanged (16.69 ms a frame).

### Specular light: in the browser port

The renderer lit a vertex with emissive, ambient and diffuse light only. The game asks for more: it turns on the
separate specular colour (GE register 0x5E), gives its directional lights a specular colour of half their own, and
its 3D models a specular material unless their shininess is next to nothing. Since 20 December 2026 `ge.cpp` works it
out as the PSP does (the half vector is the direction to the light plus (0, 0, 1) in world space, whatever the view;
the cosine is raised to the material's power, register 0x5B) and `ge_gl.cpp` adds it after the texture, before fog.
Without the separate colour it goes into the vertex colour. A light of the third kind (diffuse raised to the power)
is handled too; the game was not seen to use one. A change of a light's colour alone now also renews the light
setup, which the renderer used to miss until some other light register changed.

Seen in Shinji's room (scenario 2), the same frame with and without: only pixels with specular light differ and all
are brighter, by 22 of 255 at most in that view, on the metal chair and on Shinji's shirt and trousers; walls, floor
and bed have no specular material and stay as they were ([the difference, eight times
stronger](output/playwright/graphics-review/specular-difference.png)). About one lit vertex in six gets some. The
graphics thread took 0.8 to 0.9 ms a frame with and without. Not looked at: battles and the hangar, where the lights
are brighter. A directional light whose direction is (0, 0, 0) gave no diffuse light, and the room has such a light;
since 25 December 2026 that direction counts as (0, 0, 1), and so does a normal without length.

### Speed of the renderer: in the browser port

Processor time a frame in milliseconds, without the graphics card: seven recorded scenes played through the renderer
before and after the changes of the evening of 19 December 2026, taking turns, at 3x (1440 x 816) on an M2.

| Scene | Before | After |
|---|---|---|
| Scenario menu | 0.254 | 0.099 |
| Conversation | 0.036 | 0.026 |
| System menu over a room | 0.302 | 0.250 |
| Entering Shinji's room | 0.463 | 0.385 |
| Walking in it | 0.509 | 0.440 |
| Opening of scenario 20, two parts | 0.056, 0.082 | 0.041, 0.067 |

- Finding out whether a texture had changed took nearly half of this time in the scenario menu and 12 to 19% in the rooms.
  `hash_bytes` in `ge.cpp` does it about six times as fast now. The packs of finer pictures and letters are listed by
  another hash, `hd_hash`, which the builders in `tools/` use too and which must stay as it is; it is worked out only for
  new contents.
- A texture is decoded row by row with its palette ready (`decode_texture`), and not at all when a sheet of finer letters
  is drawn instead. Only the palette entries a texture can reach count as its palette (`palette_hash`).
- Unpacking 57 of the finer pictures, 95 MB of pixels, takes 87 ms instead of 400 (`hd_unpack.cpp`). All 3,418 come out as
  before.

The finished frames were compared one by one at all four picture sizes. Menus, conversations and openings are the same to the
last pixel. Frames with a 3D room differ in a few pixels, and so do two runs of the old renderer.

### Frame pacing: in the browser port

The game has its own frame-rate switch (program + 0x2f78e0, set by the routine at 0x15b54): rooms, conversations,
battles and the menus opened from a room are drawn at 30 pictures a second, the title, the scenario list, the
Tokyo-3 and NERV maps, the endings and a few overlays at 60. In its 30 setting the routine that shows a picture
(0x4b8) waits for two of the PSP's 59.94 screen refreshes. The port runs those refreshes at full rate either way.
Three things were wrong around that and were put right on 20 December 2026.

| What | Before | Now |
|---|---|---|
| The FPS line in Settings | Counted the pictures the port handed to the browser, so it said 60 in a room where the game shows every picture twice. | `30 FPS · speed 100% · CPU 1.9 ms`: FPS is the pictures the game itself showed (`sceDisplaySetFrameBuf` calls), speed how many of the PSP's 59.94 refreshes a second the port got through. A slow machine shows in the speed, the game's own rate in the FPS. `Module.pspRate` holds both for a test. |
| How many of the PSP's refreshes run at each repaint of the browser (`web_frame` in `host/main.cpp`) | One for every 16.683 ms of the clock. A 60 Hz display repaints every 16.667 ms, so the count sat at its limit: a repaint that came a fraction of a millisecond late ran none and the next ran two, and a 30 FPS picture stayed for one or three repaints instead of two. At 120 Hz two repaints make 16.667 ms, short again. | `host/frame_pacer.hpp`. It goes by the time the browser gives the repaint itself (`document.timeline.currentTime`, the same as the callback's own time in Chrome), counts whole repaints, and takes a display within 1.5% of 59.94 Hz or of 1.5, 2, 2.5 ... times that as exactly that: one refresh a repaint at 60 Hz, one every second repaint at 120 Hz. The game then runs 0.1% fast on a 60.00 Hz display; the sound follows (the page's player already stretches by up to 1.8%). Other rates get the nearest even pattern (144 Hz: a 30 FPS picture stays 5, 5, 5, 5, 4 repaints). With `?timer` it goes by the clock alone, as before. |
| The graphics thread's loop (`GeWorker::thread_main`) | A timer the browser holds back by 4 ms each time; a picture or a list that arrived in such a gap lay there until it was over. | Messages the thread posts to itself, which was the `?timer` way already: it is all but always listening. |

Checked:

- `psp-web-recomp/scripts/test_pacer.cpp` (the command is in its first lines) replays two minutes on displays from 50 to
  240 Hz, with calls on time and up to 1.5 ms late, through the old count and the new. A 30 FPS game on a 60.00 Hz
  display with late calls: before, 55 pictures stayed one repaint and 62 three out of 3,566; now all stay two. On every
  display where an even pattern exists (59.94, 60, 90, 120, 180, 240 Hz) all pictures stay equally long, also when the
  pacer only has the late clock to go by.
- In the page, headless Chrome on an M2 at 3x, `?profile` (its line now ends with the pictures shown, the calls that
  ran 0, 1 and 2 refreshes, the display's measured rate, and how long after the repaint began the picture was drawn):
  title and scenario list 60 FPS, Shinji's room 30 FPS standing and walking (as the game draws it; see the next section for 60), speed 99 to 101%, every repaint one
  refresh. With the repaints replaced by a 120 Hz and a 144 Hz clock: 60 and 84 of them a second run nothing, 60 run one.
- The room's picture is drawn 3.1 to 3.6 ms after the repaint begins (7.4 to 10.7 at most); with the timer loop put back
  for comparison, 4.4 to 5.0 ms (7.7 to 13.2 at most).
- The sound queue holds 45 to 61 ms in the room with no dropouts (about 31 on average since 26 December 2026).

Left as it is:

- The game's own 30 FPS. Setting the switch to its 60 value in Shinji's room makes the game draw 60 pictures a second
  with processor time to spare (2.8 ms a frame), but Shinji then walks at a quarter to a ninth of his speed, so the game
  does not simply adjust for it. A 60 FPS room that way would need the places that read the switch (about 400) looked
  at. The 60 pictures a second come from the renderer instead (next section).
- (Until 21 December 2026 a picture was shown as soon as it was drawn. That is what made walking jerk; see "When a
  finished picture is shown" below.)
- Disc files still come in 256 KB pieces on first use. From the local server a piece takes about 1 ms. What the game itself
  waited at each file is shorter now (see "Shorter waits").
- (Until 26 December 2026 the game took no circle or triangle for some nine refreshes after a walk; see "Quicker answers".)

### 60 pictures a second: in the browser port

The game draws its rooms, events and battles 30 times a second and the title and some menus 60 times. With
**Settings > Frame rate** at **60 a second** (the start value; **As the game draws it** turns it off, and `?fps=30` or
`?fps=60` after the address chooses for one visit) the renderer draws one more picture between each two of the game's.
The game itself runs exactly as before: same speed, same input, same sound. The way is the Fate/EXTRA project's
(`/Users/h009/src/fateextra`, `web/src/ies/gpu/interp.mjs`, `docs/ge.md` "60 pictures a second"), done here inside
the port's own renderer.

How it works (`host/ge.cpp`, "Pictures between frames"):

- **Recording.** Between two pictures the game shows, the renderer notes every display list it ran (with the state
  of all its registers before the first) and, for every draw, the vertex address, vertex type, primitive, count and
  render target, for 3D draws the world, view, projection, texture and bone matrices, and for 2D draws the texture
  and every vertex as decoded (its place on the screen, texture coordinates and colour). It keeps this for the
  frame being drawn and for the one before.
- **The picture between.** The game finishes a frame, lets one refresh of the screen go by and shows the frame at the
  next. In the refresh it lets go by, the renderer runs the frame's display lists a second time out of the game's
  memory. Each 3D draw finds its counterpart in the frame before (one with the same vertex address,
  type, primitive and count; of several the one in the same place, else the nearest) and is drawn with every matrix halfway between the two. That picture is shown, and
  every buffer the frame drew into (the one it is in, and any it made a texture in or keeps for later frames) gets
  its own colours, depth and stencil back before the game goes on (`GeGl::keep_picture`, `restore_picture`, without copying
  since 26 December 2026: "Faster pictures"; a
  frame that drew into more than 8 buffers gets no picture between).
  So the screen shows frame, half-way picture, next frame. (Each of them is shown one refresh after it was asked for
  since 21 December 2026: "When a finished picture is shown" below.)
  A game frame that stays three or four refreshes gets a picture at each third or quarter.
- **2D** (text, windows, gauges, menus; added on the request "Do it for 2d stuff like menus etc too"). A 2D draw has
  no matrices: its vertices are places on the screen. It is drawn with places and colours halfway to its
  counterpart's if it only changed colour (a window fading in), slid as a whole by no more than 256 pixels (windows
  here come in at 150 to 210 pixels a frame), or changed shape with no corner going further than 32 pixels
  (Fate/EXTRA's limit; a gauge).
  - *Which draw is which.* The game writes its 2D vertices anew for every frame, one small draw for each letter
    (twice, for its shadow) and for each piece of a window, so neither the address nor the order says. The picture
    does: the counterpart is a draw of the frame before with the same vertex type, primitive, count, texture and
    texture coordinates. One in the same place is taken first; of several there, the one with the same colours, or
    else the nearest. For the rest every pair of like draws is a vote for
    the move it would be, and pairs are taken from the moves with most votes down (moves a pixel apart count
    together, since places are rounded). So the letters of a line that slides find their own places in it, and not
    the same letter elsewhere.
  - *Letters.* When a line of text is replaced, a word that is in both would fly from its old place to its new one.
    For a texture that 8 or more draws of a frame use, a slide is therefore taken only if at least 3 draws slid that
    way together and the draws from the texture on their rows, among them and up to 24 pixels beside them, nearly all
    came along. A draw from such a texture that is left over is still taken if it went the way such a line or a piece
    with a texture of its own went (the frames of a menu's tabs are one picture, each going with its text), or by
    itself over 32 pixels at most if no other draw shows its picture (a cursor) or it has no texture.
  - *A list that shifts.* When "Relive Happy Times" moves to where "Recall Hard Times" was, its "Re" is already in
    place there, and the first step pairs it with the wrong line's. The line takes such letters back: a draw drawn
    next to one of the line's, whose picture was where the line's move has it come from and was drawn there next to
    what one of the line's was. A counterpart goes to one draw only: the draw that had it is left without (its own
    line may take it back in turn), and it is never taken from a line that came along whole. A few letters that
    went some way together beside a larger line of theirs are not counted as a line.
  - *A draw that shows nothing* (every vertex clear, and blended by its alpha) is no draw's counterpart and has
    none. The list keeps such a line in the row beyond each end, with the text of its first or last entry: when the
    list shifts, that line would be taken for the one that stayed in place, and the real one, a row on, for a new
    one.
  - A 2D draw that fits none of this is drawn as the frame has it; a new letter is there in the picture between.
- **Left as the game drew it:** vertex positions of 3D draws, texture coordinates, and all other state. A 3D draw that
  went further than a limit in one frame (more than 1.0 in place or a turn of more than 60 degrees for a thing, 1.2 in
  a number of a bone's matrix: a warp or a switch of motion) is drawn where the frame has it, but seen from the camera
  halfway, like everything around it. If the view most draws use jumped, it is a cut and no picture is made: a turn of
  more than 60 degrees, or the eye going more than 1.0, or a turn of more than 15 degrees with the eye going more than
  0.35. A camera between two others is their turn halfway with the eye halfway, not the mean of the two matrices, which
  shrinks the picture in a wide turn. (These limits are from 21 December 2026; what was wrong with the ones before is
  in "When a finished picture is shown".) If nothing moved, none is needed. Finish and signal callbacks and
  block transfers are not repeated, and no picture is made of a frame that has a block transfer in it. If a draw
  of the second run is not the one noted there (the game is writing its next lists into that memory), the run stops,
  nothing is shown of it and the picture before stays ("changed" in the `?profile` line).
- **The game waits for it, once it is begun.** A picture between is drawn from lists and vertices in the game's
  memory, so the main thread does not run the game's next refresh while one is being drawn. One the graphics thread
  has not begun by then is given up instead (each request has a number; the main thread takes it back, and the
  graphics thread draws only a request that still stands): waiting for a thread that is behind would hold the game
  and its sound (`g_between.state` in `host/main.cpp`). Both only in a call in which a frame of the game is due: a
  display faster than the PSP's calls in between as well, and those calls leave the picture alone.
- The count at the top right is of pictures shown: 60 where pictures between are made, 30 where they are not
  (a screen on which nothing moves between two frames).

Checked in headless Chrome on an M2 at 3x (`work/pacing/between.mjs`, which reads the page's picture at every refresh
and the player's place from the game's memory; `?profile` now ends with the pictures between that were drawn, were
not needed or were left out, the 3D draws moved and held in them, and the 2D draws moved):

| Shinji's room | 30 | 60 |
| --- | --- | --- |
| Refreshes with a new picture, walking | 30 of 59 | 59 of 59 |
| Change from one refresh to the next, walking left (mean absolute colour difference) | 14.3, 0, 13.2, 0, 12.0, 0 ... | 8.6, 8.6, 8.0, 7.9, 7.2, 7.2 ... |
| Where Shinji stands after the same walk | -2.273, 5.920 | -2.273, 5.920 |
| Renderer's time a refresh | 1.3 to 1.6 ms | 3.1 to 3.4 ms |
| Processor time a refresh | 1.6 to 2.2 ms | 3.0 to 3.3 ms |
| Sound dropouts while walking | none | none |

Standing, about 140 of a frame's 2,750 3D draws move (the character breathing); walking with the camera following,
all of them, of which 24 in a second were over a limit and held. The pictures between were looked at beside the
frames (`between.mjs` keeps them with the difference to the picture before): whole pictures, nothing missing or torn.
The title and the scenario list are drawn 60 times a second by the game and get no pictures between. (The 60 column
is with 2D included; with 3D alone the renderer took 2.5 to 3.0 ms and the processor 2.6 to 3.2.)

2D, in Shinji's room (`work/pacing/between_menu.mjs`: the opening's text, the lists of actions in bed and standing,
the pause menu; it keeps the pictures around each key press). The game's step is now two even ones:

| Change from one refresh to the next | 30 | 60 |
| --- | --- | --- |
| A tab of a list sliding in (78, 47, 16 pixels a frame) | 2.04, 0, 1.61, 0, 1.38, 0 | 1.76, 1.34, 1.14, 1.32, 1.18, 1.18 |
| A list of actions fading away | 2.27, 0, 2.57, 0, 2.57, 0, 2.61, 0 | 1.04, 1.08, 1.08, 1.24, 1.23, 1.23, 1.23, 1.27 |
| The cursor going one row in a list (one frame in the game) | 4.53, 0 | 3.89, 3.72 |
| Processor time a refresh, a list open over the room | 1.7 to 2.2 ms | 2.7 to 3.5 ms |

The pictures between were looked at for each of these and for the text window sliding in (210, 150, 90, 30 pixels a
frame), a list folding up when an entry is chosen, the pause menu's list and the status screen's title sliding in:
frames and their text together, every line of text whole, nothing left behind or flown in. Three faults were seen on
the way and are what the rules above are for: a tab's text arriving a frame before its frame (it had paired with a
faded copy of the same words elsewhere on the screen), single letters of a line staying behind when a list shifts
(the "Re" above, the "G" of "Get Up From Bed" and "Gaze At Ceiling"), and the "i" of "Relations" going along with
"Secret Info" as that slid over it.

A review of the code afterwards (four findings, all of which held) and the checks for it found a fourth fault and
changed this:

- **A display faster than the PSP's** (120 Hz and up). The main thread took a picture between back, or waited for
  it, at every call of the browser's, whether a frame of the game was due or not. With every call made twice
  (`work/pacing/between_refresh.mjs`, which is what such a display does) 9 to 15 of the 30 pictures a second were
  made; with the test moved to where a frame is due, 30.
- **Line recovery** left the draw it took a counterpart from pointing at it, and the taker's old counterpart marked
  as used; both are cleared now, and a line that came along whole keeps what it has.
- **Lists that changed under a second run**: what had been drawn up to there was still shown. Now nothing is.
  In no run so far did a list change ("0 changed").
- **Only the colours of the frame's own buffer were put back.** Depth and stencil are too now, and so is every
  other buffer the frame drew into.
- **The fourth fault**, seen when going up in the list in bed from its fourth line: "Get Up From Bed" stood twice in
  the picture between, once where it had been and once where it went. The line that shows nothing (above) was the
  cause. `between_menu.mjs` now goes down and up that list three times before getting up; all six pictures between
  have every line once, whole and halfway.

A fifth fault was seen on a phone ("When loading 3d scenes the scene appears for a frame then the black fade starts",
2026-12-22). A place that has loaded lies under two black covers of the same size: one going from black to clear in five frames,
one black throughout. When the first is gone, the second is the only one left, and it was paired with the first one's last step: halfway
between alpha 51 and 255 the place showed through for one refresh, and then the real fade began. Now draws in the same place are
paired by their colours first. Every picture was recorded on two ways, from scenario 2's bedroom over the Tokyo-3 map
into a building, and scenario 1 into its first battle: before, one wrong picture on each (the place loading; a dark one in the
battle's opening, light 231, 95, 220); after, none. `between_menu.mjs` ran as before: lists, tabs and text windows, 60 a second.

Seen beside it, and not a matter of the pictures between: on the way through the bedroom's door the living room showed for one
frame, the bedroom for one more, and then the living room for good, at 30 as well. See "The camera at a door" below.

After these changes (the first four): walking in the room 57 to 59 of 59 refreshes new and the same end position (run before the
line that shows nothing was left out; in the three runs after it Shinji did not walk); the battle map 57
to 59 of 59 in six directions with all 3D draws moved; no cut, no "elsewhere" and no "changed" in any run;
processor time as before (room 2.6 to 3.7 ms, battle 3.8 to 5.3).

Scenario 1 from its start into the first battle (`work/pacing/between_battle.mjs`): on the opening's text screens
nothing moves most of the time and the count stays at 30; where a line fades or slides, pictures between are made
(4 to 15 in a second). The battle's map gets them all the time, at rest for its 2D markers. Moving over the map,
every refresh has a new picture (59 of 59 in five of the six directions tried, 58 in the sixth), each about as far
from the one before as the next (31.8, 32.0, 31.3, 31.5 ...), with all 4,700 to 8,300 3D draws of a frame moved,
none held and no cut taken for one;
processor time 3.9 to 4.8 ms a refresh (3.7 to 4.7 before 2D was added).

Not done, or to know:

- Sound: on the way from the title into the room (loading), the sound queue ran empty once in 1 of 6 runs at 30,
  and one to three times in 3 of 7 at 60; never in the room. Too few runs to say the two differ. The request
  numbers above were added after the run with three.
- Sound, scenario 1 into the first battle (six minutes, two loads): the queue ran empty once in the one run at 30
  (at the battle's load), and 2, 3, 5 and 8 times in four runs at 60, the others during the battle's title cards
  and at the first key on the map. So 60 has more of them there. The cause is not found: `?profile` now ends its
  line with the longest time a picture between took in the second (the game waits that long at most), which is 4
  to 7 ms in the battle; in one run 9 pictures took over 8 ms (30 at most, 18 of it the pairing of 9,400 draws) and
  none of them was near a dropout; another run had one of 61 ms.
- The scenes are not the same every run: Shinji is sometimes held by a line of Misato's and does not walk in
  `between.mjs`, the steps of `between_menu.mjs` after the list in bed land on different screens, and the battle's
  title cards are sometimes still up at the first key of `between_battle.mjs`. At 30 as well.
- 2D that still moves in the game's steps: text that is typed letter by letter (a new letter is there in the
  picture between, half a step early), a picture that scrolls inside its frame (its texture coordinates change), a
  piece that grows by more than 32 pixels in a frame, a jump of more than 256, and anything the rules for letters
  hold back (a lone letter or two that slide, a line that slides while the text beside it on its row changes).
- A cursor the game moves by a row in one frame is shown halfway for one refresh, with the list's lines halfway
  between their rows.
- The first time the blurred room behind a menu appears in a visit, up to four pictures between were skipped
  (the tab then moved in the game's steps); the same animation later in the visit had them all.
- Where only something that hardly shows moves in 2D, pictures between are made and counted though they look the
  same (the battle map at rest: the count reads 53 to 59 and the picture changes by less than 0.05).
- 2D was looked at in Shinji's room only: the lists of actions, the pause menu, the status screen's first page, the
  opening's text. Not looked at: the other pages of the pause menu, saving and loading, a battle's lists and gauges.
- A picture that a frame draws from itself over several frames (an afterimage that fades) is a step ahead in the
  picture between, and as the game left it afterwards (the buffer is put back). None was seen in the room or the
  battle.
- On a battery at 20% or less Chrome's Energy Saver gives a page 30 refreshes a second. Every refresh then has a
  picture of the game's and none between is made. `between.mjs` starts Chrome with a profile where it is off.
- Not played with it: an attack in a battle with its cut-in, and story events with 3D characters.
- Not built or run outside the browser (the native build's loop does not ask for the pictures).

### When a finished picture is shown: in the browser port

Walking jerked although the count said 60 (reported on 21 December 2026). The count is of pictures made; what the
display got was looked at with a trace of Chrome's compositor (`work/pacing/trace.mjs`, read by `trace_read.py`). Four
things were wrong:

| What | Before | Now |
|---|---|---|
| When a picture is handed to the browser | As soon as it was drawn, anywhere from 0.1 to 16.2 ms into a refresh. Chrome takes a canvas's picture for a refresh at a moment of its own, so some made the refresh they were for and some the next; about once a second one refresh had none. | `host/outbox.hpp`. A finished picture waits in a buffer and goes on the canvas at the refresh one PSP frame after the one it was asked for in. The graphics thread has the browser call it at each refresh (`requestAnimationFrame` in the worker) and does not wait for work past that moment while a picture is waiting (`GeWorker::refresh`, `set_waiting`). |
| Turns of the camera | When Shinji turns a corner the camera swings 10 to 40 degrees a frame about a spot. The test for a cut looked at the numbers of the view matrix, which change a lot then, so no pictures between were made and the swing ran at 30. | The test looks at how far the eye goes and how far it turns (`between_camera`). |
| A 3D draw that is held or new in a frame | Drawn from the frame's own camera, in front of a background seen from the camera halfway. | Drawn from the camera halfway as well. |
| Arms and legs of somebody who runs | Over the limit of 0.5 at some steps, so a leg was a frame ahead of the body. | The limit is 1.2 (0.5 to 0.8 was seen while running). |

**The price is one refresh of delay** (16.7 ms at 60 Hz): every picture is shown one refresh later than it could be
at best. Since 26 December 2026 menus do without it, and since that evening pulse checks and the two battles fought with circle at the right moment: `controls.js` says so (`atOnce` in what `frame()` returns), the page hands
that on with `pspweb_show_at_once()`, and the picture goes on the canvas as soon as it is finished. From a key press to the picture that shows the
cursor on its next row it took 64 ms on average before and 44 ms now (32 presses each, system menu in a room, headless Chrome at 60 Hz). Behind an open list 1 to 5 of 100
pictures stay for two refreshes; walking is as even as before (0/659/0). Mac and Windows never had this delay; Android had one of 25 ms in menus as well until that evening (see "Quicker answers"). If the thread gets no refreshes from the browser (a hidden tab, `?threads=0`) pictures go on the canvas directly, as before.

Measured on 21 December 2026 in headless Chrome on an M2 (60 Hz, 3x), the same route through the living room of
scenario 2 for 11 seconds, old and new build in turn, twice each, and once on the installed page:

| | Before | Now | Installed page |
|---|---|---|---|
| Refreshes with 0 / 1 / 2 new pictures | 5/642/2 and 3/648/0 | 0/657/0 and 0/657/0 | 0/656/0 |
| A picture comes after the refresh began | 0.1 to 15.7 ms | 0.1 to 5.0 ms, about 0.3 on average | 0.1 to 4.5 ms |
| Time between two pictures | 4.1 to 39.0 ms | 15.4 to 17.9 ms | 15.5 to 17.7 ms |

- With two more games running beside it: before 1/414/1 and 1/413/1, now 0/416/0 and 0/417/0 (an earlier state of the
  same change).
- A swing of nine frames at 8 to 26 degrees each: every refresh has a picture of its own, looked at one by one.
- `psp-web-recomp/scripts/test_outbox.cpp` (the command is in its first lines) replays two minutes on ten displays from
  50 to 240 Hz: every picture stays equally long wherever an even pattern exists, and is at most one refresh out
  elsewhere. None is late.
- Run again without a fault: the lists and pause menu, scenario 1 into the first battle, `?fps=30`, `?timer`,
  `?threads=0`, a page called at 120 and 144 Hz, saving and loading in two tabs, the start through `start.html`, and all
  four picture sizes changed while running. `between.mjs` ran too, but a line held Shinji and he did not walk in it.

To measure again (`work/pacing`): `node stay.mjs 9351 "http://127.0.0.1:8613/index.html?direct&profile&fps=60"` keeps a game open
in the living room (25 s to get there; stop it with Ctrl+C), `node trace.mjs 9351 /tmp/walk walk 11` walks and records, and
`python3 trace_read.py /tmp/walk.json` counts.

Not checked, or to know:

- Only in headless Chrome, not on the Mac's own screen, and no real 120 Hz display: there the refreshes were replayed
  (the test above) or the page's calls were faked while the graphics thread kept its real 60.
- A tab that is hidden and shown again: headless Chrome never hides one.
- A cut of the game's to a camera in the same spot that is turned by less than 60 degrees counts as a turn and gets one
  picture between. None was seen.

### The camera at a door

Since 22 December 2026 ("Fix the door glitch"). `tools/camera_cuts.py`, written in by `tools/add_scenarios.py`; its head has the addresses.

The floor is divided into zones with a camera each, and the game changed the camera at the first step into another zone. The stick
goes by the picture, so the next step then went another way. At the bedroom's door in scenario 2 that led back out of the zone: living
room, bedroom, living room, a frame each. This is in the game's own code, so a PSP should show it too; that was not tried.

Now the player has to be out of the camera's zone for 4 ticks in a row (`WAIT`) before the camera changes, a tenth of a second
later than before. Another room, a scene or anything else that sets the camera itself still does it at once.

Checked in headless Chrome. With the rule on, 5 ways out through the door in 3 runs (another starting point and side step each) and the
way back 4 times: one change of camera each time. With it switched off in the same build, 3 of 3 ways out flickered. Two walks of half a minute
through the flat, one of them on to another place: in the 154 ticks of waiting the player was in the picture every time. The
trip over the Tokyo-3 map, the first battle, and mouse and keys as before.

A first try, to change at once and then stay for half a second, was wrong: with the new camera on in the doorway, "up" led along the
wall, and the door could not be passed.

### The room camera turns smoothly

Since 25 December 2026 ("When moving around the characters move mostly smoothly but the background seems laggy"). `tools/steady_camera.py`,
written in by `tools/add_scenarios.py`; its head has the formula and the addresses.

The pictures themselves were not late: walking in the living room and in the classroom, every refresh had its own picture, and the
room moved in two equal halves for each of the game's frames. The unevenness was the game's own. It points the room camera at the
player anew on every tick, rigidly, so the player stands still in the picture and every small jerk of the walk shows in the room
behind: a step along a desk stopped the room for a frame, a step up tilted it by a degree at once, a turn changed its speed from one
frame to the next. This is in the game's own code, so a PSP should show it too; that was not tried.

Now the camera follows with a weight, about a ninth of a second behind the player, at most 10 degrees to the side and 4 in the tilt (7 and 3 until
26 December 2026: see the end of this section; the tables here are from before). So
the player moves a little off their usual place in the picture while walking and is back there a moment after stopping. Another camera, another room
or a scene is still shown at once. How strongly it is smoothed is my choice: `W`, `MOST` and `MOST_TILT` in the tool.
The controls are as they were, as the game takes "up" from where camera and player stand, not from where the camera looks.

Measured in headless Chrome at 1920x1088, 60 pictures a second. Both rows of a walk are from one recording: how the camera turned, and how the
old one would have (worked out from the places of camera and player; for recordings of the old build that gives its real turn exactly).
Counted is how often the room's speed to the side changes from one of the game's frames to the next, in pixels of the PSP's 480:

| Walk | Camera | by more than 3 | 6 | 12 | Sum | The room stops for one frame |
|---|---|---|---|---|---|---|
| Flat, there and back (426 frames) | old | 54 | 44 | 26 | 865 | 5 times |
| | new | 38 | 18 | 9 | 501 | 1 |
| School, classroom and corridor (242) | old | 28 | 13 | 4 | 315 | 1 |
| | new | 14 | 4 | 1 | 243 | 0 |

Most of the large ones that are left come where the player walks within about one and a half steps of the camera, which then has to swing round.
There the player's head may leave the picture, as it did before.

In a small room it brings less. A walk through Shinji's bedroom with a hard turn about every 0.8 seconds, the camera 0.4 to 2.8 away, 709 frames, played
in the app's engine on the Mac: jumps of more than 12 px went from 28 to 19, of more than 6 px stayed (38 and 39), and of more than 3 px
rose from 66 to 88, as one large jump becomes several small ones. Worked out from the same walk, `MOST` = 12 would leave 9, 24 and 108, with the player
up to 12 degrees off their place. Left at 7 then.

Played after the change without a fault: the flat with its bedroom door, the way over the map to the school, the classroom, Rei's scenario, "Another World"
and "Toji Again" from the start into their first rooms and a few steps there, and scenario 1 into the first battle. After a stop the camera is back at
exactly 10 degrees beside the player within half a second. The routine was also run in a small MIPS interpreter over
three recorded walks, across 0 degrees and for a half turn: within 0.012 degrees of the formula. The Android app has it since its build of 25 December 2026, 19:50.

**10 and 4 degrees since 26 December 2026.** A list the user brought said that the hard end switches the smoothing off in the middle of a walk, and that the camera's
place on its rail is not smoothed. The first is true: 242 of 1,481 walking ticks were at the 7 degrees, 346 at the 3. Four walks through the bedroom and the living room
(10,884 ticks, `work/camera_rules`) were recorded with the rigid camera and every rule worked out on them, since the way walked does not depend on where the camera looks:

| Changes of the room's speed, four walks together | side > 3 px | > 6 | > 12 | tilt > 1.5 px | > 3 | > 6 |
|---|---|---|---|---|---|---|
| 7 and 3 degrees, hard end | 1,197 | 691 | 415 | 1,310 | 566 | 288 |
| a soft end, 5 to 9 and 2 to 4 (suggested) | 1,266 | 727 | 402 | 1,333 | 622 | 286 |
| the place on the rail damped as well (suggested) | 1,218 | 693 | 415 | 1,310 | 566 | 288 |
| **10 and 4 degrees, hard end** | 1,222 | 647 | 357 | 1,299 | 548 | 256 |

So a soft end only makes several middling jumps of a large one, also as a pull that grows with the distance (400 settings
tried for the turn to the side, none better than the hard end in all numbers).
The game eases the camera along its rail by itself. What helps is room: with 10 and 4 there are 14 and 11 % fewer large jumps. It is a small gain; three quarters of the
large jumps come with the player less than one step from the camera, where it has to swing round. The player is up to 153 px from the middle of the picture instead of 128
(its edge is at 240). In the eight worst moments of a walk the player is as much in the picture as before.
The program itself, walked the same three ways, is within 0.003 degrees of the formula on 8,567 ticks. Two instructions differ in each of the two programs.

### Shorter waits: in the browser port

Since 21 December 2026 (asked for: "Can loading times be cut down as well?"). Reading was never what took the time: a file is there
after 0 to 30 ms. The game counted out time for the PSP's disc drive, and the page began to load the game only after the opening movie.

| What | Where |
|---|---|
| Files | `tools/short_waits.py`, written in by `tools/add_scenarios.py`. The one routine that loads files (0x62bcc) slept 2 ticks after opening each file and 4 after asking for its contents, 0.2 s a file in rooms and battles. Now it does not sleep after opening, which this port does at once, and 1 tick after asking. It still asks until the file is there, so a slow connection only takes longer |
| Black before the Tokyo-3 and NERV maps | The same tool. The game waited on black for the room's music to fade out, always 120 ticks (4 s), whatever length it was asked for. Now 30, the length the way out asks for |
| Empty pauses in scenario 1 | The same tool, `scenes()`, called by `tools/add_scenarios.py`; no file changes its size. The first scene (`event/tev0101.har`) showed only black for 1 s before the card "In the year 2015 A.D.", 1 s after it, and 2 s more with the background sound already running. The user had them removed. The card stays its 2 s |
| Empty pauses in every scene | `web/pauses.js`, asked for next ("remove from all from all scenarios where its just black with nothing"). See "Black pauses in scenes" below |
| After the opening movie | `prepareGame` in `web/start.js`. The game's frame is made while the title closes, out of sight, with `data-wait` naming the title's music, `bgm02.bin`. When the game opens that file it stands still (`g_waiting` in `profile/host/main.cpp`, `Module.pspWaitsAt` in `shell.html`) until the movie has ended or was skipped. Skipped before that point, it just runs on |

| Wait, headless Chrome on an M2, 21 December 2026 | Before | After |
|---|---|---|
| End of the movie, or Skip after 6 s, to the game's first picture | 2.9 and 3.1 s | 0.2 s |
| Game page opened by itself (`index.html`), to its first picture | 2.9 s on the first visit, 1.4 s after | 2.5 s and 0.95 s |
| "Go Out" to the Tokyo-3 map | 7.45 s, 4.4 of them black | 4.2 s, 1.1 black |
| Start of the first battle to its first line | 6.1 s | 3.5 to 3.7 s |
| ... and to the battle screen | 8.9 s | 6.0 to 6.1 s |
| Last line before the bedroom of scenario 2 to the room | 4.2 and 5.9 s | 3.8 and 4.4 s |
| Scenario 1 chosen, to the first line | 7.1 to 7.9 s | 3.6 to 3.8 s |
| Scenario 2 chosen, to the first line | 3.6 to 3.8 s | 3.3 to 3.8 s, and 1.7 s without the black pause |

A skip within the first two seconds or so of the movie comes before the game is ready and waits for the rest of it.
After the change the nine checks of `work/pacing` and `work/saves` were run on it (room, menu, battle, 30 pictures, `threads=0`, `timer`, 120 and
144 Hz, saving and loading in two tabs) without a fault. The music now fades along with the picture on the way to the map.
The NERV map uses the same routine and was not timed. Nothing was tried over a slow connection.

What is left is the game's own: the title's animation, the turning list of scenarios, fades, and pauses written into the scenes
(script command 0x90, milliseconds) that have something on the screen.

Building the English texts again brings the pauses in scenario 1 back. `tools/add_scenarios.py` takes them out; where only single
files are renewed, run `python3 -I tools/short_waits.py scenes psp-web-recomp/games/eva2psp/root/disc/PSP_GAME/USRDIR` after it.

Getting ready holds the start page up twice for about a third of a second. Begun 450 ms after Start Game is pressed, the first
time falls on the black after the title and the second before the first line of the song, one second in. The movie itself
does not lose pictures by it; it starts about 0.1 s later than before.

#### Black pauses in scenes

The 1,004 scene scripts hold 6,018 waits, and by the lists alone up to 2,400 of them, 45 minutes, could be black. Which ones are
cannot be told from the lists: a room may lie behind the scene, or the last line may still be open. So the port looks at the picture.
While the game is in such a wait (0x46734, called from the command's 0x43264), `web/pauses.js` has the runtime read back the pictures the
game shows (`pspweb_look_for_black`, `GeGl::look_at_picture`, `looked_black`). Eight in a row that are black from edge to edge end the wait, which takes
about 0.16 s. It does so by setting the ticks that are left, in the waiting task's saved registers, to 0. Nothing on the disc and
nothing in the program is changed, and building the texts again does not bring these pauses back.

What stays:

- Waits with anything on the screen: a card, a picture, a line, a room, an effect.
- Black in which a sound effect has just begun (command 0x92 since the last line or wait): doors, telephones, blows. Music that starts or
  stops does not count; it goes on over what follows.
- Fades, and the black while something loads.

Checked on 21 December 2026 with `work/pacing/pauses.mjs`, which plays any scene of `event/` in place of the first one of scenario 1 and
follows each wait. In 53 scenes, at least one of each group of scene files, played with the waits at full length (14 of them only for their first 75 s), 386 of 1,037
waits were found black, 370 s in all. In none of them did anything appear before the wait was over, and no black one was missed. Six of the scenes
played again with the waits ended: the same waits, 46 s of black down to 8. Scenes over rooms and in battles were not among them;
the picture decides there as well.

```sh
node work/pacing/pauses.mjs http://127.0.0.1:8613/index.html?direct <folder> watch cev0113   # or cut; writes a list and a sheet of pictures
```

`work/pacing/loads.mjs` plays through the waits (`map` or `battle`) and notes screens, sleeping tasks and sound, `start.mjs` times the
start of the page, `opening.mjs` the four ways out of the movie.

### Keeping the saves: in the browser port

The saves are kept in the browser's storage (IndexedDB), for the address you play from. Until 21 December 2026
Emscripten's IDBFS did that. It turns the storage into a copy of the page's own folder, and the page had it do so 300 ms
after a save. The page does it itself now (`storeSaves` and `readSaves` in `profile/web/shell.html`), in the same
database and the same form, so saves from before are read as they are.

| What happened | Before | Now |
|---|---|---|
| The game open in two tabs | A save in one tab deleted or rolled back what the other had saved since it was loaded. | A tab writes only what it changed itself and tells the others, which take it over. A save list that is open shows the new save too, and asks before writing over it. |
| The page closed right after a save | The save was gone if less than 300 ms had passed. | The write begins at once and takes 3.5 to 15 ms, 29 the first time. The browser asks before it closes the page meanwhile, and the way back to the title waits for it (`closeGame` in `web/start.js`). |
| Saves imported into a running game | The game kept its own list of open scenarios, and wrote it over the imported one when the next scenario opened. | `web/unlocks.js` joins the two, as the game does when it loads a save (0x7fe8): what is open or cleared in either is so in both. The scenarios are there at once, without a restart. |
| Storage that could not be read when the page started | The next save deleted everything in it. | A page deletes only what it has read or written before. It says that the saves could not be read, and why, and offers to try again or to play without them. |
| Storage that does not take a save, because it is full for instance | Only the browser's console said so. | The page says "Not stored" with the reason, and offers to export the saves, to try again or to go on. As long as a save is only in the page, the browser asks before it closes it. |

Since 2026-12-25 a save counts as stored only when it is on the disk (`durability: 'strict'`), so a power cut after that takes nothing.
What is left: a page that is not closed but killed, by a crash or a power cut, can still lose a save made in the 10 to
30 ms before, which is how long Chrome needs to fetch the largest file (536,032 bytes) from it.

Since 26 December 2026 reading, storing, deleting and importing run one after another (`inTurn()`), so a save that is deleted while it
is being stored stays deleted, and `Module.pspSavesStored` is done only when nothing is left to store. A ZIP file is checked as a whole
before anything of it is put in place (`readZip()`: both headers of every file, bounds, sizes, sums, names; at most 5,000 files and
64 MB), and then all of it is stored or nothing. The three apps check by the same rules. There a save's folder is made anew in
`.new` beside the others, flushed, and changed for the old one by renaming, on a thread of its own (`../eva2_android/native/save_files.cpp`);
the game's window stays at "saving" until the disk has it, and an app waits for it before it ends or starts again (`await_saves()`).

One save can be deleted: **Delete** in the list of saves, the Del key, or △ on a gamepad, with a question before it (`askDelete()` and
`deleteSave()` in `profile/web/shell.html`). The game is told the number the place had when it asked for the list, so a deletion does not
shift the ones after it.

Checked on 21 December 2026 in headless Chrome, each test with a browser profile of its own and the game served at
127.0.0.1:8613:

| Test | What it does |
|---|---|
| `work/saves/menu.mjs` | Through the game's own menus, with the game open in two tabs: one walks Shinji to the Tokyo-3 map and saves, the other loads that save and saves in a second place, then the first saves in a third. All three are in both tabs, in the storage, and offered after a new start. |
| `work/saves/storage.mjs` | Saves of the old way are read; two tabs save, delete and write over each other's saves, also at almost the same time; storage that is cleared, really full or cannot be read, with what the page says then; when the browser asks before closing. |
| `work/saves/closing.mjs` | Closes the page 0 to 1000 ms after a save, or goes back to the title: the save is stored in all 12 cases. |
| `work/saves/unlocks.mjs` | Imports saves twice, with a second tab open: what they open is open in both games at once, and stays when the next scenario opens. |

### The PSP's messages: in the browser port

A PSP game leaves some messages to the PSP itself (`sceUtilityMsgDialog`). This game has one function for all of them
(0x8fa0), which waits for the answer:

| Message | When |
|---|---|
| "Loading from the Memory Stick™ is not finished. Stop loading and continue the game?" | A save cannot be read, is damaged, or there is none. **No** is chosen first and leads back to the list of saves, **Yes** to the title. |
| "Load complete.", "Save complete." | Only if the PSP was put to sleep while its own list was open. That does not happen here. |
| No Memory Stick, no free space, "Delete other game data?", "Cancel the save?" and so on | The Memory Stick of this port is always there and has room, so these do not come up. |

Until 21 December 2026 the runtime answered "Yes" by itself and showed nothing: a save that could not be loaded led back
to the title without a word. Now `Module.pspMessage` in `shell.html` shows the text with Yes and No, or with OK, and hands
the answer to the game (`Kernel::message_choose` in `devices.cpp`). If there is no save at all, the page says "There is no
saved data." first, as the PSP does. The page's own messages about its storage use the same panel.

Messages and the list of saves take the arrow keys, the game's own keys and a gamepad. On a gamepad ○, the button on the
right, chooses and ✕, the one below, goes back, as in the game; until 21 December 2026 the list of saves had the two the
other way round. A button or key that is held since before a message came does not answer it.

`work/saves/messages.mjs` goes through this in the running game with a simulated gamepad, mouse and keys: no save, a damaged
one, Yes, No and back, and "Load complete." by giving the game the result a PSP gives after its sleep. Not checked: a real
gamepad.

### Lines and what reaches behind the camera: in the browser port

The renderer left out the PSP's line primitives until 21 December 2026. In this game the small map in a battle draws the
Angel's expected course with them, so its lines and circles were missing. `draw_line` in `ge.cpp` makes a line a strip
one PSP pixel wide, whatever the size of the picture.

What reaches behind the camera has to be cut off in front of it. Two limits count there, the scene's near plane and the
camera itself. The renderer took the smaller of the two distances as if it changed evenly along an edge, and so cut away
too much where an edge crossed both. `near_cut` finds each crossing by itself, for triangles and lines.

- In the game: the first battle's map beside the old build's. The processor time a frame stayed the same.
- Outside the game, pixel by pixel against the exact shapes: lines and strips of them, flat and shaded, in front of the
  camera, reaching behind it and wholly behind it. Of random triangles reaching behind the camera the old cut left out
  42% of the pixels (2,697,570 of 6,370,741), the new one 28 pixels.
- Not seen in the game: lines in a 3D scene (there are none in the openings, Shinji's room and the first battle), and a
  picture that the better cut changes. In the openings and the room the old cut took nothing away that is on the screen.

### Reverb: in the browser port

The game turns on the reverb of the PSP's sound library, type "space" at full volume, and sends its sounds there or not
one by one. Until 21 December 2026 the runtime accepted these calls and played everything dry. `profile/host/reverb.hpp`
is that reverb: the PlayStation's, as documented at psx-spx.consoledev.net, with what PPSSPP documents as different on
the PSP.

- In the 58 seconds from the title to Shinji's room it lies 8 to 11 dB under the direct sound (both recorded in the same
  run), never goes over the 16 bits, and fades for about 5 seconds when the title music ends. It takes 0.06 ms a frame.
- `scripts/test_reverb.cpp` compares all nine types with the formula: 0.5 of a step in 32,768 off at most. What a real
  PSP did (recorded in the pspautotests project) fits only when the sound goes in at a quarter of its level, as it does
  here.
- That the PSP does not turn the reverb upside down, as the PlayStation does, is known from PPSSPP's notes alone.
- The types room, echo and delay have other numbers on the PSP. This game uses none of them.
- All of this is measured. Nobody has listened to it yet.

### Mouse and keyboard: in the browser port

The game only knows a pad. `web/controls.js` lets the mouse play it without changing the program: every
frame it reads the game's memory, works out which screen is waiting for the player, where its rows are
and where its cursor stands, and presses the pad buttons that take the cursor to what was clicked.

| Where | Left button | Right button | Wheel |
|---|---|---|---|
| Menus and lists | click a row to choose it | back | moves the cursor, as far as the ends of the list |
| Story and messages | completes the text, then next line (the voice runs on until then); hold to hurry. Ctrl held down skips the text | back | |
| Walking about | click the floor to walk there, hold to steer, click a person to walk up, face them and open what can be said or done | actions (circle) | |
| Battle | click the ground to walk there, hold to steer, click the small map to open the large one | commands (circle) | |
| Large map | click a place to move the cursor, a unit to open it | back | |
| Pulse check | click a bar to press its button | cross | |
| "△ button: Press it." in Misato's tutorial | click anywhere | cross | |

These are the buttons to begin with; "Changing the controls" below says how they are changed. The middle button is triangle, the menu. Esc and B are cross, but where nothing is open (`menu` in a screen's
description: walking about, and the Tokyo-3 and NERV maps) it is triangle and opens the menu. The game does nothing
with cross in those places. What Esc stands for is settled when the key goes down, so holding it to close the menu does
not open it again. Backspace and Z are always cross, and in a battle so is Esc: triangle is the large map there.
In the title menu and the plain lists the cursor also follows the mouse.

How it knows the screen. The game runs its screens as cooperative tasks (list at `0x306814`). A task that
waits for the next frame has saved its registers, so the return address tells which loop it is in and the
registers hold that loop's variables. `SCREENS` in `controls.js` pairs address ranges with functions that
describe a screen: its rows, cursor, buttons, and for walking the camera and the player's place. A screen
that is not in the table still works: a click is circle, a right click cross and the wheel up and down.
Floor clicks are traced back through the game's own camera matrix.

The runtime asks the page for the pad right before every frame of the game (`Module.pspInput`, called by `web_frame()`
in `main.cpp`), not once per painted picture. What `controls.js` counts in frames is therefore the same on a 60 Hz and
on a 120 Hz display.

Presses are handed over one at a time. Each is held until the pad globals (`0x353e10`) show that the game
has read it, so none is lost or doubled at any frame rate.

**Presses that come too early** (26 December 2026; "Presses that come too early" in `controls.js`, `hear()` and `early()` in the apps'
`controls.cpp`). Until then only a mouse click waited for a menu; a key, a touch button or a gamepad's button went to the game at once, and what
the game was not looking at was gone:

| Where | What was lost | Why |
|---|---|---|
| Secret Info | Circle in the 22 frames after a direction (12 of 12 tries), a second direction 3 to 10 frames after the first (19 of 20) | The right list is taken away and made again for each subject, and circle does nothing without it. |
| All lists of plates: system menu, status pages, items, maps, OPTIONS | Presses while the list turns, and a direction while another button is still down | The list reads which directions are *down*, with a timer that starts anew only after it has looked once and seen no button. In a room it looks every second frame. |
| Everywhere | Two presses of a button before the game has read the first | They were kept as one bit. |

Now a menu's presses go into the queue in the order in which they were made (`strokes` from `shell.html`, or from the app's window), whatever they come from, and
each waits until the menu takes it (`takes()`). A list that stands still gets a press in the same frame as before. A button that is held goes on as held once
its press was read, so lists run on as ever. When another menu opens, what is left in the queue is dropped: an Enter too many must not choose something there.
That holds for the press on its way too, if the game has not read it yet. What a gamepad still holds when a panel closes counts again once it was let go.
While walking, in battles, in talks and in the timed checks everything still goes to the game at once. While the game fades from one screen to
the next it takes no presses, as on the PSP.

In a menu the direction keys press the D-pad alone. Until about 8 o'clock that day they pushed the stick as well while the key was down; the queue's press came
without it, so the stick followed a frame later, and the title screen, which looks at both, moved two rows for one press (30 to 300 ms: nearly every time). The plate
lists were not affected, which is why the first tests missed it. Measured after the repair, S, W and Down at five lengths: always one row. The files before it
are in `work/before_one_press/`.

To measure it: note `0x353e10` and the list's timer (`s3` of the waiting task at 0x1755a4) in every frame, and play the same presses slowly and
quickly. They have to end on the same row. The files as they were are in `work/before_early_presses/`, with a note on how to go back.

The game goes by how far the stick is pushed, whatever the direction: on its scale, where straight on and all the way is
127, it walks from 50 and runs from 115 (`0x353e2c`). Shift pushes it to 83 straight on and on a diagonal alike.

In a room the game itself ignored circle and triangle for about nine frames after walking stops (frames 2 to 9, every time) until
`tools/stop_walk.py` changed that on 26 December 2026 (see "Quicker answers"). `insist()`, which presses them again until the list is
open, four times at most, is only a safety net since then. A key still held by then does not choose the list's first row.

`profile/host/main.cpp` exports `pspweb_ram()`, where the game's memory starts; `shell.html` loads
`controls.js` if the page has one and falls back to the old keys if not, so other games using the template are
not affected. After an edit to `controls.js`, `./rebuild.sh` copies it (a few seconds) and a reload picks it up.
In the browser's console, `gameControls.inspect.screen()` shows how the current screen was read.

Checked in the running game on 2026-12-19, mostly with scripted mouse and key events and partly with the
browser tool's own clicks and key presses: title and scenario lists, story text, rooms (floor, people, action
list), the system menu with its status, items, relations, Secret Info and options pages, the Tokyo-3 map, saving
after an episode, and scenario 1's first battle up to the win. A click on
the floor goes round a desk in the way and gives up behind a wall. Among the classroom's desks nine of nine clicks
came as near to their target as steering there with the keys (0.03 to 0.28 units; Rei runs 0.165 a frame).

Esc as the menu key was checked the same day with scripted key events, on a freshly loaded page and on the Tokyo-3
map: tapped and held, from a room, right after and during walking, from the menu, the action list and Status. The NERV
map uses the same code (`FUN_000da40c`) and was not visited.

The pulse check's bars were tried on 2026-12-22, by touch. Not checked: a hand on a real
mouse and keyboard, which includes Esc in fullscreen.

Following a person who keeps walking away ends after 150 frames without getting nearer; that limit was added after
one such chase ran on for 7 seconds and has not been seen at work.

The button names along the top of the large battle map can be clicked since 2026-12-25. `hints()` in `web/controls.js` reads the
hint line's letters from the game's memory and works out where each name stands; the page draws the letters a little closer
than the game counts (`CLOSER`, 0.93).

#### Changing the controls

Every line of the Controls panel can be changed, on the title screen and in the game: click a key and press the new
key or mouse button, or turn the wheel. **+** adds one, up to three for an action, and **Remove** takes one away. A
change counts at once and is kept in the browser (`eva2-controls` in its local storage), apart from the saves and not
in their ZIP file. **Defaults** puts everything back and then offers **Undo**. `web/bindings.js` holds the table of the 24
actions and the panel; `controls.js` and the title screen ask it what a key does.

- A key does one thing. Giving it to another action swaps: the action that had it gets the key it replaces, and the
  panel says so. If there is nothing to swap, it loses the key, and the panel says that too.
- The four actions that depend on what the pointer is on (choose, walk, talk, hurry) may share a button, as they do
  to begin with. Each can also have a button or key of its own: walking can be on the right button, for instance.
- "✕ Cancel, or △" is the double meaning of Esc described above, and can be given to any key.
- The wheel cannot be used for what is held down (moving, walking slowly, hurrying) or for fullscreen and settings,
  nor Esc for fullscreen. Alt, Cmd, Caps Lock, F5, F11 and F12 stay with the browser.
- Ctrl is "Skip text": it runs through the text for as long as it is held and stops at a choice or when the player can act.
  It works like holding the mouse button ("hurry"), except that it is not tied to the pointer. While Ctrl has an action,
  a key of the game pressed together with it counts for the game; other combinations stay with the browser.
  Checked on 2026-12-20: it runs scenario 1 from its first line to the first battle in 54 seconds, stops as soon as it is
  let go and at a list of choices without choosing. Holding the mouse button takes 40, the same as before the change.
- Left and right Shift count as one key, and so do the two Ctrl keys and the two Enter keys.
- Keys are kept by their place on the keyboard and shown as they are printed, where the browser tells (Chrome, Edge).
- On the title screen's menu the arrow keys and Enter always work, whatever is set. Esc always closes a panel.
- The walkthrough and the Reference name the keys as they are set now. In `web/guide.js` a key is written in brackets,
  `[Enter]`, by its first name; `KEYS_IN_TEXT` in `start.js` says which action that is. The right mouse button is `[Right click]`.

A new action is a row in `COLUMNS` in `bindings.js` and a line in `BITS` in `controls.js`.

The game's own Options > D-Pad Behavior has two choices: "Move", and one that makes the D-pad press circle, cross, square and
triangle and leaves the directions to the stick. The page sends arrows on the D-pad, so the second choice closed every menu on "down", the
options too. Since 2026-12-24 it only counts while a gamepad's own D-pad was the last thing to send an arrow (`dpadChoice()` in
`controls.js`); keys, mouse, wheel, fingers and touch buttons work the same with either.

Checked on 20 December 2026 in headless Chrome with scripted mouse and key events, as the controls begin and with some
of them changed: the panel itself (changing, adding, swapping, removing, refusing, Defaults, Undo, kept after a reload,
used by keyboard alone), the title screen's menu and guide, the scenario list, a conversation, scenario 2's first room,
scenario 1's first battle with its commands and large map, the list of saves, and the width of a phone. A walk to the
pointer by key ends where one by mouse does (0.078 and 0.077 units from the place). In an app's browser a key was changed
and swapped as well. Not checked: hurrying on a key of its own, a hand on a real mouse with side buttons, a keyboard
that is not American, Safari and Firefox.

### Touch controls: in the browser port

The whole game can be played with the fingers, on a phone or tablet held sideways. Asked for on 2026-12-22, for landscape
only: a tablet held upright is asked to be turned.

On a phone (`phone` in `web/start.js`: a touch screen less than 600 wide) **Start Game** goes to fullscreen and to landscape by itself, on Android even if
the phone does not turn its screen (`fillPhone`). No browser on an iPhone lets a page do either. There, and on Android out of fullscreen, a phone held
upright gets the opening and the game turned by the page (`web/start.css`): only the frame around the game is turned, so the game sees a wide screen and
its touches need nothing. The browser's bars stay on an iPhone, unless the game was opened from the Home Screen; upright, it then begins below the clock, because
iOS keeps every touch up there for itself. Leaving fullscreen by touch no longer skips the opening.

The picture itself takes most touches. What lies over it is only what the screen at hand has a use for: a stick where
somebody can walk, and one or two buttons with words on them ("Act", "Menu", "Back"). On a long phone they stand in the
black beside the picture, on a tablet in the black below it. Where there is too little black for them, `picture()` in `web/touch.js`
makes the picture smaller and moves it aside, or up on a tablet, so that one strip is free for the buttons and the settings sign
(since 2026-12-25; with a mouse, and upright, the picture stays as it was). The whole pad has no room in a strip and lies on the picture. They come with the first touch and go with the first key
or movement of a mouse.

| Where | On the picture | Buttons |
|---|---|---|
| Menus and lists | tap a row to choose it, drag to scroll | ○ Select, ✕ Back |
| Story and messages | tap for the next line | Skip (hold it), ○ Next |
| Walking about, battle | tap the floor or a person; the stick stands wherever the thumb comes down on its side. Pushed a little it walks, all the way it runs | ○ Act, △ Menu, in a battle △ Map |
| Large map | tap a place or a unit | ○, ✕, △ and □ with the words along the map's top, Details and To UN only while there is something behind them |
| Planning map before a battle | tap a place to move the cursor there, tap the Eva or a UN unit to open the plan menu | ○ Plan, △ To UN, □ To Eva |
| Tutorial and Secret Info pages | | ○ Next, ✕ Back |
| Status | swipe to the sides for the next person | ○ Items, ✕ Back |
| Pulse check | tap a bar; its ends say "Tap" | none: the bars are the buttons |
| Convenience store | tap a row, drag to scroll | shelf: ○ Take, ✕ Back, △ Basket once there is something in it; basket: ○ Return, ✕ Back, △ Shelf |
| PRESS START | tap anywhere | ○ Start |
| Pauses in a story scene | | Skip, where the scene can be hurried |
| Attacks in a battle, staff roll | | Skip |
| Who comes along to a battle | tap a name, or the plate below them to go on | ○ Select |

A finger may miss a row or a person by 10 of the picture's 480 units. For 0.6 seconds after a screen has gone its buttons stay
where they are, so that they do not blink from one line to the next, and a second tap on a button that has just gone does
nothing to the picture. In a scene where nothing is waiting there are no buttons; a tap brings ○, ✕, △ and the stick for
four seconds.

**Touch**, on the title screen (Controls) and in the settings, has a list of what the fingers do and five choices: Buttons (as needed,
the whole pad of the PSP, none), Size, Visibility, the thumb that walks, and Vibration where the device has it. They are
kept in the browser as `eva2-touch`. The walkthrough speaks of taps on a touch screen (`forFingers` in `web/guide.js`).

| Part | Where |
|---|---|
| Stick, buttons, their places, the panel | `web/touch.js` and `web/touch.css`. `uses()` says which buttons a screen gets. |
| Fingers on the picture | `web/controls.js`, "Fingers on the picture". The screens of a battle that only a pad could tell apart have rows of their own in `SCREENS` since then. |
| The game page | `shell.html` starts `gameTouch` if the page has one. Other games with the template keep the old pad. |
| Test without a touch screen | `?touch` after the address of either page |
| Tests | `work/touch/`: `screens.mjs` (half a minute, every loop of the list below), `buttons.mjs` (plays scenario 1 with the buttons alone and notes what each screen shows), `battle.mjs` (its first battle), `pulse.mjs` (taps along the bars of a pulse check), `store.mjs` (shops in the convenience store) |

#### Screens that had no buttons

Told on 2026-12-23 ("on touch buttons are not showing in some places where they should"). A screen gets its buttons from the loop
of the program that waits for the player. A loop that is missing in `SCREENS` counts as a scene in which there is nothing to do,
and its buttons go after 0.6 seconds. So all loops that wait for a frame and read the pad, about 80 more than the list had, were
gone through. Most are the developers' own menus or cannot be reached. These were missing:

| Where | Waits at | Now |
|---|---|---|
| PRESS START | 0x18800 | Start |
| Pauses between the lines of a story scene | 0x4676c | Skip. Next stays for 0.6 seconds, or it would blink. |
| Lines of a scene that go on by themselves | 0x46820 | Next, Skip |
| Attacks: most of their animations | 0x13a890, 0x13aa3c, 0x1346b8, 0x1816e0 | Skip. The game wants ✕ down for four frames there, so a tap is held for longer (`last` in `controls.js`). |
| The tutorial's "○ button: Press it." | 0x107f60 | Press |
| Two battles with a loop of their own | 0x178534, 0x179e40 | stick, Act, Map |
| A battle that takes no orders yet, the chase after Jet Alone | 0x123ea8, 0x174198 | stick |
| The two battles with ○ at the right moment | 0x17f244, 0x17ffe0 | had Press, but not the stick, which turns the Eva in parts of them |
| Who comes along to a battle | 0x10ec70 | Select, and its rows can be tapped |
| What somebody thinks of the others (`ChooseFriend`) | 0xf042c | Back, and strokes up and down |
| Staff roll, and the scenario's title before it | 0x171ae8, 0x171b14, 0x1724ac | Skip (sends START, the only button that ends it), Next |
| The player walks somewhere by themselves | 0xa32dc | Menu, where the game opens it |

The files as they were are in `work/before_missing_buttons/`. The app for Android has the same list (`controls.cpp`).

One more turned up on 2026-12-25: in the convenience store △ goes from the shelf to the basket and back, and it had no button, so the
basket could not be opened by touch. The store waits in the loop of every list (0x175508), which was in `SCREENS`, but what △ does is a
routine whose address the list is given (list + 0x94), so the search of 23 December did not see it. Only three lists have one: shelf
(0xd792c), basket (0xd7d1c) and the travel maps (0xdb478). All routines that ask for △, □, L, R or START were gone through again, those that are only
handed over by address included, and scenarios 1 and 2 were played by touch for three minutes each. No other screen lacks a button.
The basket's button says "Return" because the picture's "Put Back" is wider than a button. Files as they were: `work/before_tap_signs/`.

#### Full screen on an iPhone

No browser on an iPhone lets a page fill the screen, Chrome and Firefox included; on an iPad and on Android it works. A page opened from the
Home Screen does fill it. So in Safari on an iPhone Start Game first shows how to add the game to the Home Screen, with
**Play in Safari** beside it, which is remembered (`eva2-in-safari`). The button for full screen on the title shows
the same. In Chrome on an iPhone the same panel says to open the address in Safari, with **Play in Chrome** beside it. Asked
for on 2026-12-22, for Safari and then for Chrome: in Firefox, Edge and others on an iPhone nothing is shown and there
is no such button (`inSafari` and `inChrome` in `web/start.js`). A page cannot add itself; Apple has no call for it. The hint also asks the browser
whether it can fill the screen, so it goes away by itself should Apple ever allow it.

The game on the Home Screen has its own storage. Saves made in Safari do not appear there; Export saves and Import saves
move them. `web/app.webmanifest` and the PNG icons in `web/title/` are for the Home Screen; `icon.ico` there is the icon of the browser tab.

A phone gets the game only over HTTPS: threads need a page that is isolated, and browsers allow that over plain HTTP only on
the machine itself. `serve.sh` alone is therefore not enough for a real phone on the same network.
`work/phone/serve_phone.py` is: the same pages over HTTPS, on the address of this Mac in the local network.

```sh
python3 work/phone/serve_phone.py "$(ipconfig getifaddr en0)" 8643   # then open https://<that address>:8643/ on the phone
```

Its certificate (`cert.pem` beside it) is its own, so the browser warns once; it is made for 192.168.0.26 and `<name of the Mac>.local` and
ends on 2027-03-23. Everyone in the same network can open the page. Checked on 2026-12-22 in Chrome from that address: isolated,
60 of 60 pictures in time.

#### Faults that only phones had

Found on 2026-12-22 with the port running in Safari on an iPhone for the first time ("i see the screen flickeirng"). The black
pictures came back the same day from a real phone ("i see black frames frequently on my phone on chrome in android"): the cure had been
switched on for Safari alone, on the guess that Chrome does not need it.

| Seen | Cause | Now |
|---|---|---|
| The game stood still, sooner or later | The graphics thread wakes itself with a message, and in Safari a worker's messages to itself pass through the page's main thread. When that was waiting for the graphics thread, neither went on. | A timer beside every message (`pspweb_ge_message_loop` in `ge_worker.cpp`) |
| Single black pictures: about one a second in Safari, one in two seconds in Chrome on Android | The browser shows a worker's canvas again without a new drawing, and it is empty then | The canvas keeps its last picture (`preserveDrawingBuffer` in `main.cpp`), in every browser. It costs nothing that could be measured in Chrome on the Mac: 60 of 60 pictures in time at 1440 x 816, each drawn after about 2 ms, with it and without |
| Words that came apart for one picture ("f irst") | A picture became due while the game was still handing over a line of text. What was there of it was drawn, and the rest laid out as a line of its own. | `writing_outside` in `ge_gl.cpp`: text on its way into another buffer than the one shown is left whole. For all browsers; none was counted in Chrome before either. |
| The buttons beside the picture did nothing in the start page's frame | An iPhone drops touches in a frame where only the window listens | `main` listens (`touch.js`) |
| The camera's cut-out over the upper button | An iPhone gives the same inset on both sides, so the inset does not say where the cut-out is | The button moves in as far as it must. The side comes from the way the phone is turned; an app opened from the Home Screen does not know it until the first turn and keeps clear on both sides. |
| A strip of nothing below the game on the Home Screen | A page that is lower than the screen gets a window lower by the status bar | `min-height` in `start.css` |

Checked on 2026-12-22. In the simulator (iPhone 16, iOS 18.5), in Safari and from the Home Screen: the hint, the title,
Select Scenario, skipping, scenario 2's first room (walking, a conversation, the menu, Settings and Touch, right thumb), scenario 1's opening film,
and the phone turned round. Recordings of the screen, counted by script:

| | Before | Now |
|---|---|---|
| Letters out of place on the scenario list | 15 of 600 pictures | 0 of 763 |
| Single black pictures | 7 of 353 (title) | 0 of 725 (room) and 0 of 1,068 (scenario 1's opening) |

In the Android emulator (Pixel 10 Pro, Android 17, Chrome 145), which draws in software here and is slow:

| | Before | Now |
|---|---|---|
| Single black pictures | 14 of 240 (title) | 0 of 165 (title) and 0 of 252 (scenario 1's opening) |

With nothing but the setting changed it was 14 of 240 against 0 of 228. The game's own fades to black between scenes are not counted. By touch
from the start page there: Start Game with full screen and the turn to landscape, the opening movie and its skip button, the
title, Select Scenario, and scenario 1's opening up to its second film scene; the emulator was too slow to go on to a room. With
its graphics on the Mac's own chip (`-gpu host`) the emulator shows only black, before and after; that is the emulator's.

In headless Chrome with touch events: scenario 1 into its first battle, a pulse check, rooms, lists and Status at the sizes of two phones; a
room and the menu at 1024 x 768, with buttons and without; 384 arrangements of size, thumb and buttons on phones and tablets and 864 with a cut-out,
none with a button over another or off the screen; the mouse and the keys at 1280 x 800 as before; and the hints with the names of eight
browsers on a computer, Android, iPad and iPhone: Safari and Chrome on an iPhone each get their own, the others none. Both fit from
320 x 460 to 852 x 393.

Not checked: Chrome itself on an iPhone (only its name was given, in Chrome on the Mac); a real phone or tablet by us (the user plays on an Android phone; which one, and whether the black pictures are gone there, is not known yet), and so speed, heat and sound there; rooms and battles on Android; its vibration; whether the
screen stays lit; a battle on the simulator; and from the code only, the two battles fought with circle alone, a skipped
attack, the pauses in a battle, and the lists of units and of orders on the large map.

### Scenarios that open while playing

Scenarios 1 to 4, 19 and 20 are always offered. The other fourteen open through the player's relations. The rule is the
program's own (file offset 0x9f98), read on 2026-12-20:

- interest at least 700 of 999 in both directions, and
- liking at least 700 in both directions, or at most 300 in both directions.

Interest is the horizontal value on the Relations charts and liking the vertical one. 18 opens when 1 to 17 are open.

| Character | Opens | Character | Opens |
|---|---|---|---|
| Misato | 5 | Kaji | 12 |
| Gendo | 6 | Hikari | 13 (Toji's) |
| Fuyutsuki | 7 | Kensuke | 14 |
| Ritsuko | 8 | Toji | 15 (Hikari's) |
| Maya | 9 | Kaworu | 16 |
| Hyuga | 10 | Pen Pen | 17 |
| Aoba | 11 | | |

On the PSP the game looks at this only when a scenario ends (0x83e4, 0x8624), not when you choose Save Data. In the
browser `web/unlocks.js` looks twice a second in daily life, battle and the minigame, and opens a scenario once the rule
has held on two looks. It sets the bit in the save header (`0x353e50` + 0x20) and in the title's copy of the clear
file (`0x2f214c` + 0x20), writes the game's own clear file (`ULJS00061_SYS/SECURE.BIN` and the two counts in its
`PARAM.SFO`) and shows the scenario's name over the picture for eight seconds. It only adds bits. The save slots and
the game being played are not touched. `scenarioUnlocks.reached()` in the browser's console lists what is reached.

Two effects of checking at once:

- Starting Scenario 1 opens 16, because Shinji and Kaworu start close, and starting Scenario 3 opens 6 (Rei and Gendo).
- Watch Mode on the title depends on any scenario other than 1 being open (0x8618), so it appears with the first of
  these and not only after an ending.

Seen in the game on 2026-12-20: 16 opening at the start of Scenario 1, still open after a reload and listed under
Select Scenario; 6 at the start of Scenario 3; 5, 13 and 15, the dislike case, the near misses and 18 after 17 with the
relation values written into memory; a save slot's four files unchanged by it, and loading that slot keeping what was open.
Not seen: one opening during a battle, and what a real ending adds to it.

### How the first battle is played (found while testing)

The stick or D-pad drives the Eva like a tank (up walks, left and right turn; the view turns with
it). ◎ opens a command menu (take a stance, A.T. Field, check the whole map, cut the cable); it
is program text and in English. The fight is scripted: when the angel reaches the Eva and
its sync ratio drops, Unit-01 goes berserk and wins on its own.

### The six serious faults of the full check

A full check on 2026-12-24 listed 153 faults (`../check_report/report.md`), six of them serious. The six were repaired the same day, in
the browser port only.

| Fault | Cause | Repair |
|---|---|---|
| HAYFLICK 0% on every Eva, so battles were too hard | The row 砲出現デモなし of `text/psp_program.csv` (p13440) was no text: its first two bytes were half of the number 300.0 at file offset 0x1d5804 | Row removed. "No Appear Demo" behind the number is written by its own row. |
| Losing to Tabris after another battle stopped the game | The fight has no city map, but the pointer to the last battle's map (0x32d7f8) still stood. The Japanese game stops there too | `tools/old_map.py` sets it to 0 at the start of that fight (0x11f700). All readers test for 0. |
| Scenarios 19 and 20 stopped before THE END | `game/staff.har` had no `titlee19` and `titlee20` | `tools/end_titles.py` draws them, `end_titles()` in `tools/add_scenarios.py` puts them in, `text/hd_cards.json` has their finer versions |
| Options > D-Pad Behavior locked the menus | The page sends arrows on the D-pad | `dpadChoice()` in `web/controls.js`, see "Changing the controls" |
| Long key names stopped the start | A hidden line overran its box | `ROOM` in `tools/key_names.py`, see "Key names in the game's text" |
| PILOT SELECT stopped with a long Confirm key | The label overran its box | The same table |

Checked in the running port on 2026-12-24. HAYFLICK: 13% at the start as in the Japanese memory dump, 7 and 40% at the ends of its range, taken
before armor and healing by itself, one battle fought to a win. Tabris: four defeats (three after other battles) up to the title, one
win, and battles after it. Endings: nine runs of 19 and four of 20, won and lost, and 18 and 2 beside them. D-pad: every input in the title, Options, a
room, the map and a battle, and a save made with the second choice. Key names: ten sets at the start, 13 at PILOT SELECT. Then the project's tests in
`work/{title,saves,touch,pacing}` (seven of them), the openings of 1, 19 and 20, the list with all 20 plates, a save and a load. The EBOOT differs from
the old one in ten words, all meant. Not checked: a real gamepad, Safari, Firefox and phones, sound by ear.

Left open: a few rare keys have wider names than `WIDEST` in `tools/font_spacing.py`. With the second D-pad choice, a gamepad's
D-pad held and an arrow key let go in the same moment show the program cross or circle as held for one frame, never as a new press; it had no
effect in some 4,000 random presses.

The app for Android was built again on 2026-12-24, after the medium faults (next section), with `tools/old_map.py`, the text row and the two cards. It has
`dpadChoice()` since 2026-12-25 (`dpad_choice()` in its `controls.cpp`, see "The app for Android").

The files as they were are in `work/before_six_repairs/` (833 MB, the built page included).

### The 25 medium faults of the full check

Repaired on 2026-12-24, with the hint line of the large battle map found on the way. The report says for each what was seen; here is where the repair sits.

| Fault | Repair |
|---|---|
| Another voice on an added page (519 spoken lines have one) | The byte 0x01 in front of the page mark, `tools/voice_pages.py`, `text/voice_marks.csv`, `--stop-voice-pages`, see "Voiced lines" |
| Pages missing, so a voice was never played (140 lines) | `text/edit_8_script.csv` |
| Sandalphon's check too easy | The row of `text/psp_program.csv` began inside the number 75.0 (0x1d77d4), as with HAYFLICK. `tools/build_program.py` stops at such a row now |
| Names of three pulse checks, `~`, Kozo, Ikari in Japanese signs | `PULSE`, `TILDE`, `NAMES` and `NAME_CODE` in `tools/build_program.py` |
| Ammo plate, stray plates in the scenario list, money, "me's", hint line of the battle maps | `tools/small_repairs.py`; its routines live where the unused one at 0x112c0c was |
| Wrong lines, briefing, "The 3 th Angel", OPERATOR box, weapon swap | `text/edit_7_script.csv`, `text/edit_7_program.csv` |
| MASS PROD plate, words of the battle report | `tools/draw_menus.py`, `tools/result_parts.py` |
| EPISODE numbers coarse | `stored()` in `tools/build_hd_faces.py`: the game rounds the width of 4-bit pictures up to 32 pixels, so 30 cards lay under keys it never asks for |
| Touch panel on an upright phone, page 17 of the guide | `web/touch.css`, `web/guide/talk.png` |
| iPhone silent after a call | `startSound()` in `profile/web/shell.html`, `web/title.js`, `goOn()` in `web/start.js`. Safari's state "interrupted" is resumed at the next press too |
| Android: sound, stick, confirm button | `../eva2_android/app/src/MainActivity.kt`, `Panels.kt` |

"They exist.", Rei's answer in her mind dive, has 11 letters and room for 7. It stands in the room that the save screen's texts leave
(0x1b117c, `LONGER` in `tools/build_program.py`). Fourteen more places followed with the small faults and seven with the words; 116 bytes are still free there.

Nine testers played the rebuilt game, the program was compared word for word with the one before, and the 1,390 files of the disc with those
of the build before. What they could not see: p39205 on screen, most of the 65 corrected lines, the talk with Tabris reached the game's own
way (BK001 was started by the battle's own routine), "my" in a news sentence that the player chooses, a real iPhone. The app: its panel
and gamepad code passed 137 checks on stand-ins, `native/tests/screens.cpp` finds 0 of 26 wrong, `check_apk` and `check_hd` 0 wrong; the app
itself has not been run, and `native/tests/compare.cpp` neither. `work/saves/unlocks.mjs` failed once in these tests: it waited only 4 seconds
for a page that opens a scenario within one, and a busy computer can stand still for longer. It waits up to 20 now. Small faults that were found
and left are in `../check_report/report.md`, "Found while testing the repairs".

The files as they were are in `work/before_medium_repairs/`.

### The small faults of the full check: the first six groups

Repaired on 2026-12-24, in the browser port only: 41 of the 122 small faults. The report marks each with what was seen; here is where the repair sits.

| Fault | Repair |
|---|---|
| "Talk To Them" instead of the name, "Look At ○○" | The game puts the name where a label has 受動者, which `text/psp_program.csv` turns into "Target". 24 labels have the word again (`text/edit_8_program.csv`), so a label with it may have 21 letters: `tools/build_program.py` measures them with the longest name. ○○ is "Them" |
| Choices and titles that were cut or took two rows | `text/edit_8_program.csv`, `text/edit_9_script.csv`. A row shows 24 letters |
| 196 wrong or clumsy lines, page marks of voiced lines | `text/edit_9_script.csv`, the 20 in the program in `text/edit_8_program.csv` |
| Several names for one thing | `text/edit_10_script.csv`, `text/edit_8_program.csv`, `web/guide.js`. Names that had no room moved (`LONGER` in `tools/build_program.py`) |
| The same on pictures: SPEAR, CHILD, DIRAC SEA, COMMANDER'S OFFICE, TOJI AGAIN, Moca, WEAPON BLDG | `tools/respace_cards.py`, `tools/draw_menus.py`, `build/event_pictures/art/15.png` |
| "km" cut in the finer picture | `repeat()` in `tools/build_hd_sheets.py` |
| Comma of the battle report too high | `DOWN` in `tools/result_parts.py`, `tools/build_hd_words.py` |
| A held key counted twice | `onKey()` in `profile/web/shell.html`: a repeat of a key that is not known as held is ignored, except for the four directions |
| Touch buttons: Back on tutorial pages, To Eva on the planning map | `uses()` in `web/touch.js`; the same in `../eva2_android/native/touchpad.cpp` |

**Costs.** Where the system repeats a held Ctrl (Windows, Linux), skipping text does not go on by itself after a message of the page or a lost focus;
Ctrl has to be pressed anew. The captions fill their store completely, so a longer one needs a shorter one elsewhere.

**Checked.** The build commands above, run in a copy, give the installed files byte for byte. Against the build before, 1,037 texts and 29 pictures
changed, all of them wanted, and no command of a scene. Six testers played the new build and no repair failed. The longest name was measured in
17 of the 19 different labels that take one. The tests in `work/{title,saves,touch,pacing}` pass, apart from `between_battle`, `room`, `sixty`, `trace` and `probe`, which were
not run; 59 to 61 pictures a second at 99 to 101% speed.

**Not checked.** About two thirds of the changed lines were only compared in the files. Many others were put on screen by setting the memory instead
of playing there. Safari, Firefox, a real phone and sound by ear. The app for Android has all this since 2026-12-25.

The small faults that were left, and what was noticed on the way, are in `../check_report/report.md`. The files as they were are in `work/before_small_repairs/`.

### The small faults of the full check: seven more groups

Repaired on 2026-12-25, in the browser port only: thirteen more of the 122 small faults. The last four rows came from a session of their own.

| Fault | Repair |
|---|---|
| Wide figures in battle messages | `MESSAGES` and `MINUTES` in `tools/columns.py`, row p39324 of `text/edit_9_program.csv` (see "Cards with columns") |
| Words on the yellow icons touch their frame | `dots()` in `tools/build_hd_sheets.py`: the word ends one pixel earlier |
| BATH plate without its left border | `needs()` in `tools/draw_menus.py`: the fifth plate begins at 193, not 192. The sheets `item00` and `status00` have new keys, so disc and pack go together |
| Dark outline of street trees and canteen plants, worm-shaped leaves | `is_cut_out()` in `profile/host/ge_gl.cpp`, `LEAVES` in `tools/build_hd_art.py` (see "Finer drawings") |
| No blank after "...", "analog pad" in two lessons | `text/edit_11_script.csv` |
| "Const" in the pulse check | `text/edit_9_program.csv` |
| "_USR0003" in the save list | `placeName()` in `profile/web/shell.html`; also for a place that another tab fills while the list is open |
| No voices in the openings of "Another World" and "Toji Again" | `VOICES` in `tools/add_scenarios.py` (see "PS2-only scenarios: in the menu") |
| Toji's plugsuit in other colours | `RECOLOURED` in `tools/build_hd_faces.py`; the two portraits are in the part `art` |
| One face for Kaworu in his battle | `PARTNER` in `tools/build_pictures.py` |
| J.A. chase names the wrong battery | `text/edit_10_program.csv` |

**Checked.** The build commands above, run from the clean disc in a copy, gave the installed files byte for byte. Against the build before, eight files
of the disc, 28 words of the program and six finer pictures changed, all of them wanted. In the running game: a battle to its win with its messages, both
values of the deployment question, five attack scenes, the canteen, the Status page and the item box, every icon of both maps, three pulse checks, both lessons,
the save list with keys, mouse and touch, a save of the page before loaded in the new one. In `work/{title,saves,touch}` everything that was run passes.

The last four were tried in a build of their own before: both openings with all recordings, both portraits, the J.A. line in its box, and Kaworu's faces,
which were only seen by turning him round by hand. In the installed build a fresh run of the commands gives the same files; the title, the first four
voices of "Toji Again" and one portrait were seen there.

**Not checked.** The testers were stopped on the user's word before they were done. Not seen in the game: PWR, WPN and DEF on the battle map, and all but seven of the 256 lines with a
new blank (they were read in the files). Not measured: the frame rate against the page before, in the canteen, the park and the first battle; one
test of a tester took 0.1 to 2.3 ms for a picture, once, when it is loaded. Not run: `between_menu`, `between_refresh`, `loads` and the tests behind them in
`work/pacing`. All of this was made up for later the same day, see "Made up for" below. The limits of `is_cut_out()` were tightened after the testers had stopped; the new ones were run over all pictures of the pack, not played.

**Made up for (later on 2026-12-25).** Rei's flat and the Mini-Mart are whole. PWR, WPN and DEF, 311 pages with a new blank and the opening of
"Another World" with all 14 recordings were seen and heard by their numbers. Frame rate in the park, the canteen and the first battle, old page against
new, two rounds each: no difference, the battle 60 a second with no picture late. In Shinji's room every refresh has a new picture. `loads`: first
battle, first line after 3.5 s; bedroom of scenario 2 after 1.5 s. `between_menu` and `between_refresh` press keys at fixed times that no longer
fit the game and never left the menu; the runs that count used copies that wait for the screen instead (not kept in the project).

The files as they were are in `work/before_seven_repairs/`, and before the last four in `work/before_four_repairs/`.

### The small faults of the full check: text boxes and layout

Repaired on 2026-12-25, in the browser port only: the fourteen faults of text boxes and layout. 68 of the 122 small ones are done now.

| Fault | Repair |
|---|---|
| Key names run together, or out of the plate, in D-Pad Behavior (two faults) | `text/edit_11_program.csv`: "Buttons", without key names |
| The figures of "4/4" do not match | `wide_count()` in `tools/info_pages.py`, used by `tools/build_english.py` |
| Yellow tabs thin and bold | `ONE` in `tools/build_hd_sheets.py` (`con00`, `status00`: bold), `btl_tag` in `tools/build_hd_words.py` (thin) |
| SYNC RATE 100 touches its label | `wk_st01` in `tools/draw_menus.py`: the label ends at 443, not 447 |
| Gap before ♪ | `SIGNS` in `tools/build_hd_font.py`, `layout_letters()` in `profile/host/ge_gl.cpp` (see "Finer letters") |
| Battle report lines, Kaworu's unison, two questions about Shinji's mother, Gendo's line, sword question | `text/edit_12_script.csv` |
| Marker beside "No" | `text/edit_11_program.csv`: "No" begins at 81 pixels |
| Large money sums in wide figures | p13641 to p13644 of `text/psp_program.csv` |
| A training line loses its feet | `study06` in `tools/result_parts.py` |

`build/hd/font.bin` was not built anew: only its ♪ was exchanged. A fresh build from the present program lacks six signs
of the installed one (ы円救沈開降) and has four others (健烹砲鼻); why was not looked into. On 25 December 2026 these four were added, and 本 and 語
for "日本語" in the Options, so it has 1,334 glyphs now; the others are as they were.

**Checked.** Against the build before: of 46,687 lines 9 changed, of the program 7 strings, of the finer pictures the sheets with the tabs and `wk_st01`, of
the letters ♪; all wanted, nothing else. In the running game: both choices of D-Pad Behavior, pages of Tutorial and Secret Info, the Status page and its
items, the store (sent into 0xd7280), OPERATOR and COMMANDER in battle, SYNC RATE with 100 set in memory, all 28 lines with ♪ and every new wording with the longest names in a test
scene, the first ten steps of the battle training (opened by its own routine, 0x124474). Pause menu and Status page, two
rounds with the page before and two with the new one: 60 a second at 99 to 101% speed, no picture repeated in the menu; about 18 refreshes stand still
while Status opens and 11 while it goes back to the menu, in both versions.

**Not checked.** The new wordings where they belong in the story; the tab PILOT on screen; the money sums in a talk. The question with
"Yes" and "No" cannot be seen: its screen (0xd5b38) is never called in this program, so its marker was only measured. The app for Android has all this since 2026-12-25 (see "The app for Android").

The files as they were are in `work/before_text_boxes/`, with a note on how to go back.

### The small faults of the full check: words

Repaired on 2026-12-25, in the browser port only: the eleven faults of words. 79 of the 122 small ones are done now.

| Fault | Repair |
|---|---|
| Pages end in the middle of a sentence or a name | `tools/page_breaks.py`, `text/edit_13_script.csv`; three rows of `text/voice_marks.csv` were not needed any more |
| Stray dashes, a sense turned round, Misato's scolding | `text/edit_13_script.csv`, `text/edit_12_program.csv` ("Forget that.") |
| "Enemy AT", the text of a drink | `text/edit_12_program.csv` |
| "Study", "Grn Tea", "H Mag", "1d ago" and three more time words | `text/edit_12_program.csv`, moved to longer places (`LONGER` in `tools/build_program.py`) |
| Memories like rough notes | `text/edit_12_program.csv`; `MEMORY_ENDS` in `tools/build_program.py` gives eight memories another second half, or none (the routine at 0x10ba58 leaves an empty one out without a blank) |
| Names of French and German keys | `plainName()` in `web/bindings.js` |
| Answers and moods with the same words, the makers' test line | right since rounds 9 and 11 |

Memories 1750 and above are never listed (0x10b3b8), so "Illegal map name" is left. The list cuts a row at 24 letters, as before.

**Checked.** Against the build before: of 46,687 lines 492 changed, 420 of them only in where a page ends, with the same words and as many
pages; of the program 49 strings; of the disc 30 files; every answer of `gameBindings` but `spell()` is the same for 98 inputs, 24 actions and four
keyboards. Of 10,324 page changes 10,086 stand after a sentence, 237 after a comma or before a joining word, one after a salutation; before it were
9,737, 122 and 477 in the middle of a phrase. In the running game: all 603 different new pages with the longest names in nine test scenes; the 311 changed lines with a
voice (200 different, 484 pages) with their recordings: 296 pages start their own, 168 added pages let the one before run on, 18 have none on the
disc, none is wrong, two were not reached (the end of IM1129, unchanged); the text of the drink;
the shelf of the store (sent into 0xd7280); the list of memories and the sentence of remembering, with records written into Shinji's memory (20 bytes each: time
in minutes, who, to whom, number at 14, weight at 18; the list is entered at 0x10bd1c, the action at 0x1027a0) and all four new time words; "Their A.T."
in a pulse check started by hand; key names with an imitated French and German keyboard map.

**Not checked.** The lines where they belong in the story; the nine "Forget that."; a real foreign keyboard. The app for Android has all this since 2026-12-25 (see "The app for Android").

The files as they were are in `work/before_words/`, with a note on how to go back.

### The sums in the store

Repaired on 2026-12-25 after a picture from the user, in the browser port only. It was not in the list of the full check.

| Was | Now |
|---|---|
| Figures as wide as kanji ("4 0 0 0", "0／1 3") | Ordinary ones that end in one column: `PATTERNS` in `tools/label_keys.py`, and the count in `tools/columns.py` (see "Cards with columns") |
| YEN and PCS squeezed into the room of one kanji, against the frame | Pieces of 28 pixels in the letters of FUNDS and TOTAL, 15 pixels further left: `con00` in `tools/draw_menus.py`, `WORDS` and `SUMS` in `tools/label_keys.py` |
| The line under the sums fell into dashes | Drawn in the sheet as part of TOTAL (`Picture.rule()`, `Fine.rule()`); its ten characters at 0x1c8314 are gone |
| TOTAL began a pixel right of FUNDS and LEFT | Cut out a pixel later |

The same change reaches the PRICE box, the vending machine and every card with numbers under each other.

**Checked.** Against the build before: of the program the strings, the seven instructions and the routine named above; of 3,422 finer pictures only
the two of this sheet; one text (p13635). The routine was run beside the old one in a small emulator with 60,000 texts. In the running game:
SHELF and BASKET, taking and putting back, a sum of nine figures and a shortfall (both set in memory), the vending machine, Eva & Pilot Info,
NERV General Info and the battle report. The store was opened by sending the waiting task into 0xd7280, not by walking there. Every sum ends at the same place, to a tenth of a pixel.

**Not checked.** The page without the finer pictures and letters; Weapon Info was only measured. The app for Android has all this since 2026-12-25 (see "The app for Android").

The files as they were are in `work/before_shop_numbers/`, with a note on how to go back. Picture: `build/pictures/translation/shop_sums.png`.

### The needs in the store and the money on Status > Items

Repaired on 2026-12-25, in the browser port only, right after the sums in the store; the user asked for both.

| Was | Now |
|---|---|
| HUNGER, THIRST and so on at the bottom of the store: "1 5" and "－－" | "15" and "--", ending in front of the arrow: `NEEDS` and `PATTERNS` in `tools/label_keys.py`. The panel of an item picked from the list of one's own things (0xd5d50) uses the same row |
| Status > Items: "4 0 0 0", and from 10,000 on with a kanji (万) in the sum | "4000", "12000": `MONEY` in `tools/label_keys.py`. 0xd0898 goes straight to its last call |
| YEN there squeezed against the frame, two pixels lower than the figures | As in the store: `status01` in `tools/draw_menus.py`; its piece is 28 pixels wide (`Picture.wider`) and stands at 335, not 352 |

`put_pictures.py in` leaves a picture alone that is neither the disc's nor the present English one. After a sheet is drawn again, take the
one before out first (`put_pictures.py out` with the old folder), or build the archive anew.

**Checked.** Against the build before: the program differs in the four texts and six instructions named above, `free.har` in `status01`, the pack in the
one finer picture of it; nothing else. In the running game: SHELF and BASKET with values up and down and with none, the Items page of Shinji, Asuka and
Rei with 4000, 0, 12000 and nine figures (the last three set in memory), and back to Status; the panel of the NERV Staff ID in the list of one's own things (opened by sending the waiting task into 0xd5d50).

**Not checked.** A need with three figures; it has room by its measures. The page without the finer pictures. The app for Android has all this since 2026-12-25 (see "The app for Android").

The files as they were are in `work/before_needs_and_items/`, with a note on how to go back. Picture: `build/pictures/translation/needs_and_items.png`.

### The small faults of the full check: pictures

Repaired on 2026-12-25, in the browser port only: the last fifteen faults of pictures and boxes. 94 of the 122 small ones are done now. Pictures that are
hard to redraw by script were left out at the user's wish.

| Fault | Repair |
|---|---|
| Contracts, moving truck, "promotion!", green screen, TOP SECRET, observatory, company form, station | `tools/mended.py`, called by `tools/refit_pictures.py`; on its own it makes the station and the form in `build/event_pictures` |
| Two training lines without their dark edge | `study()` in `tools/mended.py`; `EDGED` in `tools/build_hd_words.py` |
| Pink glow of the LIVE sign | `GLOWING` in `tools/build_hd_words.py` |
| Four cards thinner than their neighbours (`c0117t3`, `c0210t1`, `c0210t2`, `t0505t2`) | `AGAIN` in `tools/refit_pictures.py`, recipes in `text/hd_cards.json` |
| "OPEN ALL YEAF" | `shop()` in `tools/refit_pictures.py` |
| "Yuki Azuma" | `azuma()` in `tools/mended.py` |
| Shinji's hair on `ls01` and `ls20` | `DARK` in `tools/draw_signs.py`, then `tools/scenario_icons.py` for `ls20` |
| Pen Pen's portrait `f16_10` | `RECOLOURED` in `tools/build_hd_faces.py` |
| Nets, gratings, stems, rungs | `outline()` in `tools/build_hd_art.py` (see "Finer drawings") |
| Walls in Shinji's room | A light's direction, and a normal, without length count as (0, 0, 1) in `profile/host/ge.cpp` |
| Finer pictures or letters that fail to load | `run()` in `profile/host/hd_textures.cpp` asks for the two lists up to four times (after 0.5, 2 and 5 seconds); a single picture is asked for again after 2, 6 and 18 seconds, then every 30 |
| Twelve small Japanese signs | `tools/draw_more_signs.py`, folder `build/more_signs`, put in like the other folders |

```bash
$P -I tools/draw_more_signs.py build/report/pictures_japanese.csv build/english_pictures build/menu_pictures \
        psp-web-recomp/games/eva2psp/root/disc/PSP_GAME build/more_signs
python3 -I tools/put_pictures.py in build/more_signs $U                    # or out; P and U as above
```

**Still Japanese: thirteen pictures for an image generator.** `tools/pictures_to_paint.py <USRDIR> build/hd ../pictures_for_image_gen` writes them there:
as in the game, at twice the size, and with a numbered frame around each piece of writing; `LIST.md` says what each frame says in English. The finished
ones go into `finished/` under the same names. Putting them in is not written yet: take only what lies in the frames, for the small picture and the finer one.

**Checked.** Against the build before, 64 archives differ, only in the pictures meant; the pack holds 3,422 pictures (647 MB) and all unpack without a fault. Photographed in the running game and compared with the new files: 19 event pictures and cards (`../check_report/pictures/repaired-event-pictures.png`), the Mini-Mart and Hakone-Yumoto on the map of the city, the LIVE sign in an attack of the first battle. Shinji's room beside the old build: the wall whose light has no direction went from 176/153/109 to 192/172/132, the other walls, the boxes, the floor and the bed stayed within three steps. With the first two requests for the picture list, the first for the letters and the first three for pictures made to fail, the page had its lists 7 seconds later and all pictures after that; the old build asked once and stayed coarse. Of the thirteen cut-outs with thin lines the solid pixels lost went from 4 to 24% down to 0; the other 228 are as they were. One of the thirteen, the tree `pk10`, was seen in the park of scenario 2.

**Not checked.** In the running game: the other nets, gratings and stems, the observatory (its scene stops before it when started out of order), the white contract, the two training lines, `staff08`, the save pictures, `f16_10`, the Mini-Mart door and the box in the school corridor (`cl_79`); they were looked at in the files at a large size, and each has its finer picture under the right key. The frame rate was not measured; the changes in `ge.cpp` are three assignments. The app for Android has all this since 2026-12-25 (see "The app for Android").

The files as they were are in `work/before_pictures/`, with a note on how to go back.

### The small faults of the full check: the page, touch and sound

Repaired on 2026-12-25: 17 more, which makes 111 of the 122 small faults. The ten that only the app for Android had followed the same day (next section).
Left were the short dropouts of the sound while loading, repaired on 26 December 2026: the game's own code could run past its 12 ms a frame,
because the clock was only looked at between outer calls. It is looked at every 128 calls now, nested ones too (`check_slice` in `kernel.cpp`).

| Fault | Repair |
|---|---|
| Touch buttons on the picture | `picture()` and `place()` in `web/touch.js`, `web/touch.css` (see "Touch controls") |
| "Details" and "To UN" with nothing behind them | `battleMap()` in `web/controls.js` reports `details` (0x15c of the map's work area) and `un` (0xfc); `uses()` in `web/touch.js` leaves the button out |
| Whole pad: the drawn stick in lists and conversations | `down()` and `point()` in `web/touch.js`: in a list the stick sends arrows |
| Windows cut on an upright phone, an explanation over its box | `web/look.css`, the rows of the settings in `profile/web/shell.html` |
| Enter opened the settings again | `leaveControl` in `profile/web/shell.html` lets go of the settings sign too |
| Start screen and gamepad | `watchPads()` and `pressPad()` in `web/start.js`. A button still held when the game begins does not count there (`padQuiet`). Since 26 December 2026 `padQuiet` looks only at what a gamepad holds: it also counted the quick presses that `strikes()` in `web/controls.js` keeps until the game has read them, so fast presses from the first moment after the opening were ignored until a pause of half a second. Later that day it became a mask: each button counts again once it itself was let go, and the stick once it is back in the middle (`stickQuiet`). The three engines have the same rule (`quiet`, `stick_quiet`) |
| Names on the large map | `hints()` in `web/controls.js` (see "Mouse and keyboard") |
| "¥" for the backslash | `SIGNS` in `web/bindings.js` |
| Guide and changed mouse buttons | `[Right click]` in `web/guide.js`, `KEYS_IN_TEXT` in `web/start.js`; `forFingers` holds the same words |
| Five pictures of the guide, specks in the corners | `web/guide/{move,power,list,status,episode}.png`, `#scene img` in `web/start.css` |
| Two sounds in the opening of "Another World" | `tools/scene_sounds.py` turns the PS2's `STE_SE06.BIN` into the PSP's form, `bte_se57.bin` in `event/s006.har`; event kind 7 goes the way of battle scene 57 (`scene` in `tools/small_repairs.py`) |
| One save cannot be deleted; a crash after saving | `profile/web/shell.html` (see "Keeping the saves") |
| Picture lost, or no graphics at all | `profile/host/main.cpp`: `webglcontextlost` brings a message; without WebGL 2 the software renderer draws, and a note says so |

An address in new code needs a relocation entry when it is split over two instructions: the program is loaded at 0x08804000, and the low halves grow
by 0x4000. The first form of `scene` added 0x928 to the high half without one, and the game stopped in the opening of "Another World". It takes the
finished address from t1 now.

**Checked.** In headless Chrome, in the running game: every row of the table, at the sizes and in the ways the report names. The recording of the opening
has both sounds (likeness 0.98 and 0.95 with the PS2's own, against 0.13 and 0.16 anywhere else), and the one without the change has neither. The EBOOT differs from
the one before in five words. `work/saves/*.mjs`, `work/touch/screens.mjs` and `buttons.mjs` pass.

**Not checked.** A real phone, a real gamepad and its △ in the list of saves, Safari and Firefox, sound by ear, a battle drawn in software, a real reset of the graphics.

The files as they were are in `work/before_last_browser_faults/`, with a note on how to go back.

### The app for Android

Built again on 2026-12-25 from the program, disc files, finer pictures and host code as they are here, so it has every repair above that is not about the
page itself. What the page's scripts and shell do had to be written into the app by hand: D-Pad Behavior, the room for the touch buttons, "Details" and
"To UN", the drawn stick, a held key, Delete in the list of saves and "Slot 4". The ten faults that only the app had are repaired too. How it was tested, and
what only a phone can show, is in `../eva2_android/README.md`; each fault is in `../check_report/report.md`.

When `controls.js`, `touch.js`, `unlocks.js` or `pauses.js` change here, change their twins in `../eva2_android/native` and run its tests. When a host file changes
in a place that `../eva2_android/tools/carry_over.py` replaces, the app's build stops and names the place.

`picture()` and `place()` were compared with the app at 1,152 sizes and settings. That showed one small fault of the page: with the whole pad △ stands about
33 pixels too high, because `#pad .cancel:not([hidden])~.menu` in `web/touch.css` is stronger than `#pad[data-buttons=all] .menu`. Repaired on 26 December 2026.

Built once more later that day, with "Tap" in the pulse check and the store's buttons.

The app's files as they were, the old APK among them, are in `work/before_android_repairs/` (README.md and report.md there are this file and the report).

### Repairs after the audit of 26 December 2026

An audit by another tool named about 90 faults and wishes in the browser version and the three apps. Each was looked for in the code first; what was real was
repaired in all versions that had it. The files as they were, and the finished versions of that morning, are in `work/before_audit_repairs/`.

| Area | What changed | Where |
|---|---|---|
| Saves | Written as a whole or not at all, imports checked before they replace anything, one thing after another | "Keeping the saves"; `save_files.cpp`, `readZip()` |
| Scenarios | What could not be stored is tried again; importing two saves can open scenario 18 | `web/unlocks.js`, `story.cpp` |
| Gamepad after a message or panel | Each button and the stick count again once they were let go | `padQuiet` in `shell.html`, `quiet` in the engines |
| Sound | Dropouts while loading; noise | `kernel.cpp`, `sas.cpp` |
| Start page | The opening is waited for before it is played (WebKit skipped it), clicks during the menu's slide count, nothing scrolls sideways, title music not twice | `web/start.js`, `start.css`, `title.js` |
| Panels | I, J, K and L are arrows only if the player has set nothing for them | `SPARE_KEYS` in `shell.html`, `spare` in the apps |
| Copy for Cloudflare Pages | Public caching, a policy for scripts, smaller scripts, a list that failed is asked for again | `pages_build/README.md` |
| Apps | Their own README files | `../eva2_mac`, `../eva2_android`, `../eva2_windows` |

**Not faults.** The console's language is never asked for by the game, so that it always says English changes nothing. A held B on a gamepad does not press again and
again on Android. The graphics thread does not spin when idle, it sleeps 4 ms at a time.

**Left.** The waiting in `GeWorker::call` spins in the browser, where the main thread may not sleep. Finer pictures are loaded one after another, on a thread that nothing
waits for. The apps keep a second copy of the letters in memory (2.5 MB, 5.7 in Japanese). While the ordinary page loads it can show up to 157 %, because it counts
unpacked bytes against the packed length (`Content-Length` in `index.js`); the copy for Cloudflare counts right. The apps are not signed by a known maker.

### Even pictures: second repairs of 26 December 2026

Nine findings about pictures that come unevenly, from a list the user brought. One was already repaired that morning; the others are in all versions that had them. The files and
finished versions of before are in `work/before_even_pictures/`.

| What | Before | Now |
|---|---|---|
| A display that changes its rate (ProMotion, Android's displays, a window that goes to another monitor) | `FramePacer` counted refreshes with the length it knew, so the count proved that length right for ever: of 412 changes between 48 and 240 Hz 383 ended at a wrong rate. A game that missed refreshes could begin at a wrong one, too. | The times between calls are also looked at by themselves (`watch`, `seen`). All 412 changes are right, after 1.4 seconds at most; so is the rate with 10, 50 or 70 % of the refreshes missed. |
| One picture of the game's that takes three refreshes instead of two | The next one, in time again, got its picture between at a third of the way instead of half. | The period changes when two in a row are different (`DisplayState::changed` in `kernel.hpp`, for all versions). |
| Android: when a picture is to be shown | 25 ms from now, rounded up to refreshes: at 120 Hz exactly three, so a hair decided between three and four. | 23 ms, which is no whole number at any usual rate. The nearest is 90 Hz with 2.07; a rate measured 1 % wrong changes nothing at any of them. |
| Mac: pictures queued before the display | `drain()` left out three pictures every five seconds on a Mac where every picture waits for the display. | What the Windows app has (`eva2_mac/native/picture_queue.hpp`, one file for both): it tries once and sees that it was none. In ten made-up minutes 2 pictures instead of 360; a real queue is gone after half a second as before. |
| Browser: the graphics thread is busy when a refresh comes that has a picture to show | It began whatever came next. | A picture between frames begins after that refresh if it would run into it and there is time enough behind it (`Outbox::rather_after`). The game's own lists, which were the larger part, stop at a draw shortly before the refresh and go on after it (`Ge::set_pause`, `go_on`). |
| Several things drawn from the same vertices (`between_plan`) | Paired in the order of drawing. When one came into view or left it, all behind it were paired with their neighbour: on a walk through a room and the town (about 600 pictures) 9 pictures had 4 to 19 such draws, which stood still or were drawn at the wrong place for one refresh. | The one that stands where it stood, then the nearest. In the order of drawing only where that is the shorter way for all together, or for more than 4,096 pairs. On the same walk all of them have their own draw again; it takes 0.1 to 0.2 ms. |
| Finer pictures that go to the graphics card | Two in every refresh, also while a picture between was drawn. | None while one is drawn (`GeGl::drawing_between`). |
| Holding the button or a finger to steer | Shinji stopped at 0.12 from the place and set out again at the same 0.12, as the camera still came after him. | He sets out again at twice that. The same in `controls.js` and `controls.cpp`. |
| The apps read `SECURE.BIN` twice a second | Since that morning only when the file has changed (`Unlocks::read`). | Nothing to do. |

**Measured.** Browser, headless Chrome on an M2, a walk through the apartment, the page and the graphics thread both on a made-up display of 144 Hz, the change for the busy thread switched on and off every four
seconds in one run of 40 seconds: of the refreshes that had a picture to show, 12.5 % reached the thread more than 2 ms late without it (139 of 1,110) and 4.8 % with it (56 of 1,175). Most of the late ones came while other programs kept the Mac
busy; in the quiet last 16 seconds it was 12 of 480 without and none of 481 with it. On displays of 60, 75, 90, 100, 120 and 240 Hz `scripts/test_outbox.cpp` finds no such meeting of the two, with or without the change.

Not tried: a phone, a Windows PC, a real display with 120 or 144 Hz or one that changes its rate, a real change to fullscreen on the Mac.


### Faster pictures: 26 December 2026

Six suggestions for the renderer, from a list the user brought. Each was tried on ten recordings of the real game (2,784 pictures of the title, a story scene, rooms, a door
and the first battle) played through the old and the new renderer. The files and finished versions of before are in `work/before_faster_pictures/`.

| Suggestion | Done? | What was found |
|---|---|---|
| Textures looked at again for the picture between | Yes | It takes the texture its frame had (`BetweenFrame::epoch`). That was only 2.4 % of its time, but it is also more right: in 3 of the pictures the game was already writing over that memory. |
| One large buffer for the vertices of all draws, 16-bit indices | No | On the Mac's graphics layer every write into it waited for the graphics card: 28 ms for a picture instead of 1.3. The shorter indices changed nothing. |
| Flat tables in `between_plan` | Yes | `profile/host/round_table.hpp`: emptied by counting up a number, and nothing is allocated for a picture. |
| No copies of the frame's buffers for the picture between | Yes | The buffer's textures are laid aside and spare ones take their place (`GeGl::exchange`). What was in them is copied only when a draw needs it (`fetch_kept`), and the game nearly always clears first. |
| 3D points not worked out a second time | Partly | A draw that stands still keeps its points and light from the frame itself (`between_known_solid`), 75 to 100 % of all points. Working them out on the graphics card was not done: 2,200 to 4,500 draws with matrices of their own go out as about 80 today, and that would be lost. |
| The look for black pictures waits for the graphics card | Yes | The picture is copied as soon as it is drawn and looked at when the next frame begins. The answer comes when it did before in the browser, one frame later in the apps. |
| Sound through shared memory | No | Handing over a frame's sound takes 0.1 ms, without a dropout in 25 seconds. |
| Several finer pictures at once from the server | No | The copy for Cloudflare fetches four at a time ahead of the game already. With 40 ms delay and 50 Mbit/s, 89 of 90 were there when they were asked for. |

| For one picture between, at 2x on an M2 | Before | Now |
|---|---|---|
| Processor, walking in a room | 2.27 ms | 1.22 ms |
| Processor, moving in the battle | 1.65 ms | 1.03 ms |
| Graphics card, laying aside and putting back, room | 1.30 ms | 0.34 ms |
| The same at 4x | 3.50 ms | 0.74 ms |
| The same at 4x, battle | 1.38 ms | 0.01 ms |
| One look for black at 2x, room (not in every picture) | 1.55 ms, 6.3 at most | 0.17 ms, 0.9 at most |

The game's own frames take 1 to 2 % more processor work, for what the picture between uses again. In headless Chrome, old and new side by side, the graphics thread took 2.6 instead of 3.0 ms a refresh in
the bedroom and 2.3 instead of 2.8 in the battle, and the longest picture between of a second 2.9 instead of 4.3 ms there. Both ended the same 9 black waits of a story scene.

**The same pictures.** Without the finer pictures the graphics card repeats itself exactly, and then all 2,784 are the same to the last bit at 1x, 2x and 4x. With them a room differs in a few pixels, as two
runs of the old renderer do.

Not tried: a phone, a Windows PC, Safari and Firefox.

### Reusing scenery lighting across frames, 27 December 2026

The rooms and the first battle draw thousands of short triangle strips with only a few dozen lighting setups.
`Ge::reuse_lighting` in `psp-web-recomp/profile/host/ge.cpp` keeps the world positions, colours and texture coordinates
of unchanged scenery. It checks the world matrix, lighting, texture setup and vertex format for each run of strips,
then compares the source bytes of each strip. The game can rewrite vertices at the same address.
The camera and projection still apply on every draw. Indexed, weighted and morphing vertices skip this cache.

The cache shares the storage used for interpolation. It also works with interpolation off. A frame can keep up to
65,536 world-space vertices (3 MiB), with up to 1 MiB of source bytes and 512 runs. Larger draws take the ordinary path.
The renderer also reuses the last vertex layout, skips the index buffer for consecutive vertices and compares matrices
in a way the compiler can vectorize.

Mean CPU instructions per display refresh, in millions, for the renderer thread on an Apple M2. Each recording ran
twice through each build with HD textures, 2× resolution and interpolation on (`COUNT=i` in `work/renderer_replay`,
the `all` row). This measures the work of drawing, excluding the game logic and GPU time.

| Recording | Before | After | Reduction |
|---|---:|---:|---:|
| Bedroom walk | 21.31 | 15.12 | 29% |
| Living room walk | 21.39 | 15.19 | 29% |
| First battle, moving | 20.54 | 14.19 | 31% |
| Room menu | 17.10 | 12.33 | 28% |
| Story scene | 1.69 | 1.67 | 1% |

After the other tests finished, three more runs of each renderer in alternating order gave these median CPU times
per refresh, taking the middle result of the three. The bedroom walk went from 1.63 to 1.12 ms, the living room
from 1.62 to 1.20 ms and movement in battle from 1.31 to 0.97 ms. The times vary with the load on the Mac.

In headless Chrome on the same Mac, at a phone's window size and 3× resolution, both builds ran at about 60 FPS.
On one walk through the living room per build (`work/phone_sound/visit.mjs`, 12 seconds), the median of the
one-second GE readings after the first two seconds fell from 3.0 to 2.4 ms. Both had one audio underrun at startup
and none during the walk. No physical phone or Windows PC was tested.

Nine recordings, 2,544 pictures. With standard textures the pixel hashes matched at 2× with interpolation and at 1×
without it. With HD textures at 2× all recorded GPU input hashes matched. A repeat of the old build differed by up
to 73 pixels in a picture, and the new build by up to 72, out of 522,240. The replay check now stops if a recording
fails to play, and the room walk recording closes even when the walk ends early.

### Firefox stood still for good, 27 December 2026

A player in Firefox on a Steam Deck (desktop mode) said the game kept freezing in Misato's office. Firefox 162 on the Mac did the same: the page stopped for good with one
processor core at 100 %, in every run, at the latest in the third list opened in the Eva cage. Chrome and the apps do not have this fault.

**Cause.** Two threads waited for each other. Before the game goes on, the page's thread waits until the picture between has been drawn (`run_frames`). The graphics thread sometimes has to copy
a picture back from the graphics card for it. Firefox asks the page's thread each time whether a page may read its canvas, and that thread only answers when it is back in the browser. It never was.
Measured with `work/firefox_freeze/calls`, the page's thread held for a second: `readPixels` into memory and `getBufferSubData` wait for all of that second; `readPixels` into a buffer, `finish`,
`clientWaitSync` and `getError` do not wait. So reading through a buffer is no way out.

**Repair.** The graphics thread says when it is copying (`CopyingBack` in `ge_worker.hpp`). If a copy takes more than 2 ms, or the whole wait more than 100, `GeWorker::wait_while` gives up,
the page's thread goes back to the browser, and the frames that were due run a moment later (`web_held`). `GeWorker::call` still waits without end. In the browser only `sceGeSaveContext` uses it now,
which this game never calls; a game that does would need the same care.

| Firefox 162 on the Mac, no window | Before | Now |
|---|---|---|
| Lists and walking in the Eva cage | stood still in every run, by the third list | 30 rounds in two runs, no standstill |
| The same in Misato's office | not reached: it stood still on the way | 38 rounds, no standstill |
| Times the page's thread stepped back in the last 20 of those rounds | | 66 |

In Chrome with one game running it never stepped back in 14 rounds, and no picture was late. With pictures between off (Frame rate "As the game draws it" in the settings) the old version did not stand still either.
Not tried: Linux, a Steam Deck, Firefox on a phone. The changed files compile with the settings of all three apps, which were not built again. Tools: `work/firefox_freeze/`.
Online since 27 December 2026 (upload `4c69c19e`, the one before was `09115f24`), together with "Reusing scenery lighting across frames". Played there right after: Firefox 16 rounds in the
cage without a standstill, Chrome in the living room at 60 pictures a second. Not on GitHub yet.

### Memory that is no longer there, 27 December 2026

A player's report: on Windows, in English, the game crashed in the classroom at the start of episode 3 of scenario 1, and again there at the start of episode 4, each time right after the save at the end of the chapter
before. The crash itself was never seen here. The same way was played under two memory checkers instead, and they found two faults in the shared host code, which all versions have:

- `Kernel::exit_thread` (`profile/host/kernel.cpp`): when a handler for an interrupt, an alarm or the GE had finished, its thread was deleted and then looked at once more. Such a handler has the caller 0, and `thread(0)`
  means "the running thread", which was the deleted one. That happened with every picture. It goes well as long as the freed memory can still be read; if the system has taken the page back, the program ends there.
- `Atrac::run` (`profile/host/atrac.cpp`): the ATRAC3+ decoder looks up to 3 bytes past the frame it decodes and asks for 32 spare bytes, but got the last frame of a buffer without any. It is given a copy with that room now.
  On the Windows build this stopped the program about a second after the battle of episode 3 was won, before the save and episode 4.

Whether one of the two was the player's crash is not proven: with Windows' ordinary memory neither made the program fall under Wine. Both can only fall now and then, which fits the report.

**Checked:** the Windows test program with a guard that takes every freed block's pages away at once: episode 2, save, episode 3's classroom; and episode 3, battle (won by a test command), save, episode 4's classroom, with
random play there. Before the repairs it stopped at both places, after them nowhere. On the Mac the shared code under AddressSanitizer, with the graphics on one and on two threads, pictures in between and changing sizes. Of all 34,075 sounds on the disc (2.68 million
frames) not one is decoded differently. Not tried: a real Windows PC. The tools are in `work/memory_check`. Online since 27 December 2026, about 23:16 (upload `ceb3fe28`, the one before was `15cbeef4`), and in version 1.4 of the apps, built that night at 23:07 to 23:09 and released at 23:46.
Played before and after the upload in Chrome from the saves before episodes 3 and 4, 35 to 40 seconds each at 100 % speed, without an error.

The same evening a second opinion on that crash named more places. What was found of them, all repaired in the sources as well:

- **A picture between two frames from lists that were written over** (`ge.cpp`): they are played again from the game's memory, and the check that they are still the same came after their vertices had been read, and not at all
  between two draws. An address outside the memory throws `psprecomp::Error`, and on the graphics thread nobody caught that: the program was gone without a word. With other data written over the lists on purpose the old code
  ended that way at once; now 328 such lists were skipped. `go_on` catches it for every list, the replay stops at the first difference, and lists that call each other end at 64 deep. On Windows the game waits while such a
  picture is drawn, so nothing changes in the middle of one (in the browser it does not wait for ever). In about 65,000 frames of play in both classrooms (11,600 pictures between) no list had changed.
- **A disc file closed while it is read** (`io.cpp`): the end of the read looked up the file by its number, which could be another file's by then, or one of the memory stick (no disc file at all: a crash). Files have a serial
  now. Shown with a made-up case only; in the game it did not come up, with a slow disc either. A failed `sceIoOpenAsync` kept its number for good (61 of 100 tries, then none was left); it is free after the answer now.
- **Sorting distances that are no numbers** (`between_plan`): they count as furthest now. Not seen.
- The picture that is kept for copies was made anew at another size without noting it (`ge_gl.cpp`), and the Windows program leaves out `highp` before `sampler2D`, which only OpenGL ES asks for. Neither is a crash.

Not taken over: that the window's pixel format is set on the graphics thread is usual and no fault was found in it, and the shaders' link status is checked (`link`).

### Smoother motion: 26 December 2026

Four suggestions, from a list the user brought. The files of before are in `work/before_smoother_motion/`. The apps have them
since the builds of 16:54 to 16:56 that day.

| Suggestion | Done? | What was found |
|---|---|---|
| A soft end for the room camera, its place on the rail damped | Another way | Both were worked out on four recorded walks and bring nothing. More room does: 10 and 4 degrees instead of 7 and 3. See "The room camera turns smoothly". |
| The apps scale the picture without smoothing | It was so already | `GL_NEAREST` in `ge_gl.cpp` is for the browser, whose canvas is smoothed by the page. `carry_over.py` gives all three apps a sampler with `GL_LINEAR` for the picture that goes into the window. |
| Mac: old sound after a pause | It was so already | `forget()` in `eva2_mac/native/audio.cpp`, since 14:05 of the same day. |
| The apps read the disc on the game's thread | Yes, in all three | `eva2_android/native/disc_files.cpp` (below). |
| Pictures come unevenly on fast displays | Yes, Mac and Windows | `eva2_mac/native/even_spacing.hpp` (below). Android gives each picture its time already. |

**The disc.** A room asks for up to 5.4 MB in one read, a battle for 2.7. From memory that takes a few milliseconds; from a slow card or a hard disk longer than the sound that is kept waiting
(from 25 ms on a phone, from 33 on Mac and Windows). Now a thread of its own reads. The game's thread waits for it up to 4 ms in a frame, all reads together, which is enough for nearly all, and the game goes on in the same frame. What takes longer
is given to the game as the PSP's drive did: only the part that asked waits, and sound and picture go on. The kernel's side of that is what the browser version always used.
The real game without a window, into the bedroom and the living room, on a made-up disk of 100 MB/s with 10 ms for each access: the longest frames of the game's thread took 68, 62, 52, 37
and 33 ms, now one takes 16, before the title, and no other more than 12. Into the first battle: 61, 43, 31 and 26 ms before, 16 and 12 now. On fast storage no frame waited for the disc. (With 4 ms for each read instead of each frame one took 43.)
`eva2_android/native/tests/disc.cpp` tries late, failing and doubled reads and several in one frame, with the checkers for threads and for memory. On Windows a wait of 4 ms can take up to 16, as its clock is coarser.

**Fast displays.** The game's own picture is finished about 4 ms after its refresh, one between two of them after 5, one in twenty after 11 (M2, 4x). On a 60 Hz display that is always the same refresh. On a
faster one, or one that changes its rate, it is not, and pictures come too early or too late by chance. So on those every picture waits for the same moment, 1 ms after a refresh, so that all have a whole refresh to come in time:
the last refresh within 10 ms that leaves 3 ms before the game's next frame can begin. Below about 118 Hz there is no such refresh and nothing changes, nor does it in menus, where the answer to a key counts for more. Worked out with the times of 1,194 real pictures (`work/even_spacing`), gaps wrong by more than 2 ms and the time until a picture is seen:

| Display (4x) | as soon as finished | **now** | one PSP frame later (suggested) |
|---|---|---|---|
| 120 Hz | 36 %, 10.8 ms | 1 %, 16.7 ms | 0.3 %, 25.0 ms |
| 144 Hz | 38 %, 13.8 ms | 4 %, 16.9 ms | 0.4 %, 23.6 ms |
| 165 Hz | 41 %, 12.5 ms | 7 %, 14.7 ms | 0.6 %, 20.5 ms |
| 200 Hz | 53 %, 11.0 ms | 3 %, 16.8 ms | 0.4 %, 21.7 ms |
| 240 Hz | 62 %, 8.8 ms | 6 %, 12.7 ms | 0.4 %, 20.9 ms |
| VRR up to 120 Hz | 54 %, 6.4 ms | 7 %, 9.9 ms | 0.5 %, 17.0 ms |
| VRR up to 144 Hz | 54 %, 6.4 ms | 11 %, 8.7 ms | 0.4 %, 17.0 ms |
| 100 Hz (as before) | 17 %, 15.1 ms | 17 %, 15.1 ms | 0.4 %, 23.4 ms |

The Mac app asks its display for 60 refreshes a second; `CADisplayLink.duration` still gives the display's own shortest time (tried here with 30 asked of 60). Before Windows 10 version 1803 there is no timer
exact enough, and pictures go out as before.

Played in the browser with the new camera: scenario 2 from the bedroom to the map in English (twice) and in Japanese, scenario 1 as far as the episode title and into the first battle, without a fault; the walk takes as long as
in the build of before. The copy in `pages` was made anew and checked, not uploaded. `parts.cpp` under Wine: nothing wrong.

Not tried: a display with more than 60 Hz or with VRR, a real slow card or hard disk, a phone, a Windows PC.

### Quicker answers: 26 December 2026

Three suggestions, from a third list the user brought. The files of before are in `work/before_quicker_answers/`, the tests in `work/quicker_answers/`. The apps have them
since the builds of 16:54 to 16:56 that day.

| Suggestion | Done? | What was found |
|---|---|---|
| Menus and timing checks without the delay of the display | Yes, everywhere | Android told the system in menus too to show each picture 25 ms (at 60 Hz) after its refresh. The browser and, on fast displays, Mac and Windows left out menus but not the timing checks. |
| Less sound kept waiting | Yes, as far as it was found safe | Not simply 25 to 33 ms: that much less brings a gap every 20 to 100 seconds. The reserve now follows what was measured (below). The ring in shared memory was tried for the first list and brings nothing. |
| Circle and triangle right after a walk | Yes, in the game's program | `tools/stop_walk.py` (below). |

**At once.** One rule for all: `atOnce()` in `controls.js`, `Controls::at_once()` in the apps. It holds in menus, in the pulse checks (`timing`) and in the two battles fought with circle at the right moment (`strike`). Between two looks of
the game no known loop is waiting, so it stays for half a second. In a pulse check in the browser no picture waits for the next refresh now; before, all 60 a second did. That is one refresh, 16.7 ms at 60 Hz. The price is the one
menus have: now and then a picture stays for two refreshes. Walking and other battles are as before, on purpose. All nine taps on the three bars still send the right button.

**The sound.** Down to 50 ms (browser) and 33 ms (apps) everything is as before. Below that, to 25 ms at the least, half a frame at a time, and only if in the last ten seconds (apps: five) so much was left at the worst moment that
10 ms (5) would still have been. Where it runs out down there all the same, it never goes below the old value again. The page's own code run over recordings from the game, stretched to 3 to 12 minutes:

| Recording | waiting before | **now** | gaps before | **now** |
|---|---|---|---|---|
| Room to map | 47 ms | 31 ms | 0 | 0 |
| First battle | 48 ms | 31 ms | 0 | 0 |
| Story | 48 ms | 50 ms | 1 | 2 |
| Room to map, computer slowed four times | 48 ms | 48 ms | 1 | 1 |
| First battle, slowed four times | 64 ms | 64 ms | 10 | 10 |

(Waiting: average of the second half.) The apps' queue with made-up devices: 25 ms where a device takes 5 ms at a time, or 11 evenly; 33 ms where it takes 21, or 11 unevenly; a game that is late by 18 ms every eleven seconds costs one gap,
once. Android went to 25 ms before without looking; there it is safer now rather than quicker.

**33 ms instead of 25, later that evening.** On the Mac the one gap of the test came while 24 to 32 ms were waiting, and in the story recording 25 ms brought a gap more and the way back to 50. With 33 ms as the least the browser has as many
gaps as with 50 in all five recordings and, but for the two slowed ones, 30 to 31 ms waiting. In the apps nothing is left of the measured rule: 33 ms are their old least, so `audio.cpp` is the old one again (Android with 33 instead of 25). The browser
version has it since 17:40; the apps have it since their builds of 27 December 2026, which are the released ones. The files of before are in `work/before_sound_floor/`. `sound.cpp` (Mac, Android) runs without a fault, and the Windows file compiles.

**After a walk.** When the stick is let go the game plays the movement in which the person comes to a stand, and in that loop it did not look at the buttons. Now it does, as while standing and walking. Pressed 0 to 16 frames after a walk
in the game alone: before, frames 1 to 8 were lost, now every press opens its list after 21 frames (circle) or 19 to 20 (triangle), as from standing. In the browser, where the press used to be repeated: circle 460 to 560 ms before and 343 to
368 now, triangle 520 to 535 and 305 to 335, always with a single press. The person stands properly behind the list. The stick still counts only when the movement has ended.

Played in the browser: scenario 2 from the bedroom to the map in English and in Japanese, scenario 1 into the first battle and its first texts, a pulse check started by hand. The copy in `pages` was made anew and checked, not uploaded.
The apps' tests: `tests/sound.cpp` (Mac), `sound.cpp` and `presses.cpp` (Android), `parts.cpp` under Wine (76 right, none wrong) and `presses.mjs` for the browser's script.

Not tried: a phone, a Windows PC, the sound by ear, a pulse check that comes up in play, and the two battles with `strike`.

### Phones: crackling sound and late pictures, 26 December 2026

Reported from an Android phone at 3x and 60 pictures: the sound crackled in Firefox now and then and in Chrome very often, and in Chrome the game was
laggy too. No phone was at hand. The stand-ins: Chrome held on the Mac's slow cores (`taskpolicy`), the real Firefox set up as a phone, Safari's engine
as an iPhone, and real sound through the page's player with made-up bad supply (`work/phone_sound`).

**What was wrong**

- The player filled a gap with silence and cut the wave hard at both ends, and dropped surplus the same way. Each of these is a click.
- Its reserve came down again every ten seconds until the next gap, however often a device had shown that it needs more.
- It asked a phone for 44,100 Hz and the shortest delay. A phone's sound runs at 48,000.
- The game ran only when the browser called for a refresh of the display. On the slow cores Chrome left out up to six in a row while the page's thread was
  three quarters idle, so the game ran at 61 to 68 % of its speed and its sound ran dry. There the display's clock itself is slowed by macOS; whether a phone's Chrome does
  the same for the same reason is **not known**.
- In Chrome alone 100 to 190 MB were fetched ahead during play on Wi-Fi. Firefox does not say what line it is on, so there it was left out.

**What changed**

- *The player* (`WORKLET` in `profile/web/shell.html`) never cuts. Shortly before it would run dry it plays the last 5 to 20 ms once more, from where the wave looks the same, faded
  over 5 ms; surplus is left out the same way. Only after 50 ms without anything does it fade out, and in again. A second shortage within 90 seconds sets the least it goes down to.
  Computers keep 33 to 100 ms, phones have 67 to 150, their own rate and 40 ms of the browser's own delay (`latencyHint`).
- *Calls that do not come*: 6 ms after a refresh should have called, a timer runs the frame (`web_late` in `main.cpp`, `late()` in `frame_pacer.hpp`). A call that comes after all finds it counted.
- *Pictures between rest*: when a quarter of the pictures came late or never for two times two seconds, the game's own 30 a second are shown evenly for ten seconds, longer each time that was
  too short, 80 at most (`Rest`). A browser that gives the graphics thread no refreshes at all (Safari's engine in the test) does not count as late.
- With 30 pictures, by choice or by that rest, each is handed to the browser once and no longer twice.
- *Fetching ahead* on phones and tablets goes one by one with a rest after each while a game is played (`loader.js`).

**Measured**, old and new at the same time on the slow cores, 3x and 60:

| | speed before | now | dropouts in the visit before | now | in the room before | now |
|---|---|---|---|---|---|---|
| first | 61 % | 97 % | 92 | 2 | 31 | 0 |
| second | 63 % | 99 % | 103 | 4 | 34 | 0 |
| third, with the rest | 68 % | 98 % | 126 | 4 | 68 | 1 |

A later run beside another game had 13 (3 in the room), with the Mac swapping: single tasks of 300 to 1,100 ms, against which no reserve helps. Firefox as a phone: none. Chrome as a computer: 60 of 60 pictures
in time, never resting. A pure tone with gaps of 100 ms every two seconds, at 85 % speed, around a pause and at mute is bent by 0.0016 at most, where a cut makes 0.2 to 0.5
(`scripts/test_audio.mjs`). Pacing with up to 64 % of the calls missing: 60 frames a second at 60 to 144 Hz (`scripts/test_pacer.cpp`).

**The other suggestions.** That the compiled program is not kept was out of date, as was a least of 25 ms. `preserveDrawingBuffer` stays: without it Chrome on Android and Safari showed single black
pictures. What it costs on a phone can be seen there with `?keep=0` in the address, beside `?profile`. The messages of the graphics thread and its waiting cost next to nothing in the trace (0.13 of a core).

Online at eva.ayanami.date since the same evening (upload `7b269f7f`, the one before was `29a89732`), and played there as a phone: Chrome and Firefox at full speed, no dropout in the room.

**Changed again the same evening (20:29 to 20:32, not by the session that wrote the above), online since 27 December 2026, about 0:17** (upload `5f3674d6`, the one before was `7b269f7f`):

- *Phones play the sound another way*: `pushBuffered` in `shell.html` hands the browser pieces of 33 ms with 5 ms of overlap, about 100 ms ahead, and no longer uses the `WORKLET` above, which is for computers now.
  `?audio=worklet` and `?audio=buffer` choose. The `?profile` line ends with `[buffer]` when it is in use.
- *Chrome on Android draws on the page's own thread* (`?threads=1` brings the graphics thread back). Firefox keeps the graphics thread.
- `Rest` starts its count afresh after each rest.

Tried before the upload: a pure tone (`work/phone_sound/tone.mjs`) has no click, but the pieces hide no shortage: at 97 % speed it has eight gaps in 30 seconds, together 0.7 s. On the slow cores, side by side, both ways at full
speed: 20 shortages in the visit against 7 with the worklet, nearly all while loading; in the room 1 against 0. Online as a phone, Chrome: 6 in the visit, none in the room; Firefox: none in the room; Chrome as a computer: 60 of 60 in time.
For about a minute after the upload Cloudflare still gave one browser the page of before.

**The crackle was in the game's own sound, found on 27 December 2026.** The phone crackled with both players while `?profile` showed 0 underruns: neither player could hear of it. The guest's clock runs on real time within a frame, and
at the end of each frame `drain_audio` (`profile/host/devices.cpp`) handed over that frame's sound whether the game's sound thread had had its turn or not. On a slow device it had not: a hole of 0.2 to 2.7 ms, and the late buffer began later.
Now the mix hands over only what every stream has filled, waits up to 50 ms for the rest (the player's reserve covers that), and a late buffer goes exactly where the one before ended (`kAudioWait`, `flowing`).
`?profile` counts it: `sound buffers late` were rescued, `streams ended` were not.

| The game's sound before any player, in the room | Speed | Holes before | now |
|---|---|---|---|
| Chrome, processor slowed 5 times | 100 % | 230 in 12 s | 0 (236 late buffers rescued) |
| the same, slowed 10 times | about 70 % | not measured | 0, but 28 underruns: below full speed the player runs dry |
| Chrome at the Mac's own speed | 100 % | 2 in 15 s | not measured |

Firefox at the Mac's own speed had 95 late buffers in under half a minute, each a hole before. From the title through loading to the map (slowed 3 times) and into the first battle (as a computer): no hole with a hard edge, no faults.
Tests: `work/phone_sound/raw.mjs`, `whole.mjs`, `holes.py`, `steps.py`. `work/pacing/loads.mjs` no longer reaches the game since it lives in a frame. Way back: `work/before_sound_holes/`.
Online since 27 December 2026 (upload `0e844b8e`, the one before was `5f3674d6`). Checked there: Chrome slowed 5 times at full speed, 243 late buffers rescued, no hole; Firefox at full speed, 35 late buffers, none lost.
On the phone that had crackled it "seems fixed now" (its owner, 27 December 2026).

The files of before the first repairs are in `work/before_phone_sound/`. The apps have it since their builds of 27 December 2026; of the shared files `frame_pacer.hpp`, `outbox.hpp` and `ge_worker.*` changed; for the apps
they only count a little more and act as before.

## Not done

- The new translation (12,653 lines, 126 pages, 2,500 program strings) has not been proofread, and
  most of it has not been seen on screen. 13 pictures still hold Japanese, all small, cut off or
  incidental (see "English pictures from the PS2 version").
- Stills are untouched; of the 3D textures only those listed above were swapped. Portraits are
  finer in the browser port only (86 of 260 have no usable PS2 picture), and so are the letters. Other 2D pictures that
  are finer on the PS2 could go into the same pack; not done.
- The two PS2 scenarios: the sixteen 補完される心 starts are converted but not offered. The menu patch reuses the tail of the
  program's C++ unwind table, which only matters if a library routine throws.
- Saving and loading work in the port ("Save Data" in the menu of the Tokyo-3 map and of the NERV map;
  "LOAD DATA" on the title screen). The save the game offers at the end of an episode was reached on 2026-12-19
  after scenario 1's first battle; saving there works, and since 2026-12-24 loading that save has been tried too.
  Sound in the game page has been measured, the reverb included, and not listened to.
- The PPSSPP page (`ppsspp-web`) still loads the untouched Japanese disc image. No disc image with
  the English files has been built.
- No function has been read or named yet; the Ghidra dump holds the tables only (`none` = no
  pseudocode written). `tools/ghidra/decompile_at.sh` in the Fate project writes pseudocode for
  chosen addresses.
- REA did not start in this session, so Ghidra was run directly.

### Automatic picture size (browser version), 27 December 2026

**What it does.** *Picture size* begins with **Automatic**, and that is what holds unless a size was chosen by hand; a chosen one is never touched. The setting shows what was found, as in "Automatic (960×544)".
A browser says little about a device's graphics chip, so nothing is guessed: the game counts the pictures that come late or never. Phones begin at 960×544, computers at 1440×816, never above what the screen can show, and phones not
above 1440×816 (heat). What was found is remembered (`auto` in the page's settings), a size that proved too much for a day.

- A quarter of the pictures late for four seconds: one size smaller, until they come in time. If not even the smallest shows more of them, the size is not the reason: back, and for two minutes (then four, ...) left alone.
- Ten seconds in time after going down: the size before is tried again, since a scene may only have been loading.
- Twenty seconds in time otherwise: one size larger at a moment when nothing moves, or half a minute later. It stays after six good seconds. If not, it is tried again after five minutes, then ten, up to an hour.
- The pictures between (`Rest`) rest only when a smaller size can not help.

**Where.** `profile/host/auto_size.hpp` decides, `main.cpp` feeds it (`g_auto_size`, `pspweb_auto_size`), `shell.html` has the setting (`setScale`, `Module.pspSize`). OPTIONS uses the row the app for Android already had. `?profile` ends with
`size 2 (automatic, at most 3, 3 was too much)`.

**Repaired with it: late pictures were not counted where the page's own thread draws**, that is in Chrome on Android since 26 December 2026, so `Rest` never came there. `Outbox::direct`, `lost` and `overtaken` count them from the display's calls,
also for a browser that gives the graphics thread no refreshes.

**Tried** on this Mac: twelve made-up devices (`scripts/test_auto_size.cpp`); with `work/auto_size/sizes.mjs` Chrome as a fast phone (2 to 3 after 50 s), drawn in software (2 to 1 within 5 s, then 30 pictures a second), slowed 8 times (down, no help, back to 2),
as a computer (3 to 4), Safari's engine as an iPhone (stays at 2), Firefox as a phone (stays at 2 for the 45 s); a size chosen by hand stays; the setting in the page and in OPTIONS in both languages (`setting.mjs`); the map and the first
battle without faults or holes in the sound. **Not tried:** a real phone, a phone that gets hot. As it was before: `work/before_auto_size/`. Online since 27 December 2026.

**In the apps** since their builds of 27 December 2026, 1:48: the same `AutoSize`, fed by `../eva2_android/native/picture_size.hpp` with what the apps' own way to the display loses. The Mac and
Windows begin with four times the PSP's size and stop at what the largest screen can show; Android begins with twice, stops at three times (two with less than 3 GB of memory), and lost its older
"Automatic", which could only go down. What was found is kept, and a size that was too much is left alone for a day. As it was before: `work/before_auto_apps/`.

### The settings in the game's Options

**What it does.** OPTIONS, on the title screen and in the system menu, has the settings of the page or app between "D-Pad Behavior" and "Exit Options". It is
used like the rows above them: Enter opens the values, the arrows choose, Enter takes one. A row with one value does something at once.

| Row | Browser | Mac and Windows | Android |
|---|---|---|---|
| Language | yes | yes | yes |
| Picture Size | Automatic and four sizes | Automatic and four sizes | Automatic and four sizes |
| Frame Rate: 60 FPS, Original | yes | yes | yes |
| Full Screen | where the browser can | yes | no, it always is |
| Sound | yes | yes | yes |
| Show Speed | no | yes | yes |
| Controls | the list of keys | Settings > Controls | the touch controls in Settings |
| Export Saves, Import Saves | yes | yes | yes |
| Saves Folder | no | shows it in the Finder or Explorer | no |
| Check for Updates | no | yes | yes |
| Back to Title | when the game runs in the start page | yes | yes |

The settings are the same ones as in the row of buttons, the menus and the panels: a change in one place shows in the others at once. "Undo Changes And
Exit" puts them back too. During play, Language and Back to Title ask first, since the game starts again; the answer that keeps playing is the one Enter takes.

**How it works.** The screen's loop and its choice of a value are written anew in C (`tools/options_rows.c`), with the same calls and movements; the texts of all rows, in
both languages, are in `tools/options_rows.py`. The program and the page or app talk through 0x114 bytes at 0x08801000, below the program: which rows there
are, what they stand at, and up to eight choices the page has not read yet. `web/options.js` is the page's side,
`../eva2_android/native/options.hpp` that of the three apps. Where nobody writes to that memory, the screen has only its own rows. `gameOptions` in `shell.html` says what each row does.

A browser opens its list of files only after a real press, which a gamepad is not. Import then opens the settings with a note instead.

### In Japanese

**What it does.** The page and the apps open in the first language of the browser or the device that they know, English, Japanese or (since 27 December 2026) Spanish; any other gives English.
A choice made on the title screen, in the settings or in OPTIONS is stronger and is remembered (`language` in the page's settings). In Japanese the game is the
PSP game as it was sold, with this port's repairs, finer textures and rows, and the two PS2 scenarios with their text from the PS2 disc. The page, the guide, the
controls and all messages are Japanese as well. Saves are the same files: one made in English goes on in Japanese and the other way round. The name on a save
stays in the language it was written in.

**The program.** `tools/japanese.py program` sends the disc's own program through the same patches as the English one, so that every routine is at the
same address, and leaves out what is about English words (see its head). The two programs differ in texts and in some instructions. They are translated to C++
together: `generate.sh` gives the generator the second program with `--alternate`, and where an instruction differs the code asks `psprecomp::g_alternate_program`. Two
whole translations would have doubled the 56 MB of code.

**The files.** `root/EBOOT.JA.BIN`, `root/japanese.manifest` and `root/japanese/`, which holds only what is not the same in `root/disc` (655 files, 156 MB). `web/options.js` sends a request for one
of them there. An English player loads none of it, a Japanese one gets the program before the start. If that fails, the page offers to try again or to play in English.
**After any change in `root/disc`, run `tools/japanese.py disc` again**; `rebuild.sh` says so if it was forgotten.

**The words.** The page is written in English and `web/words.js` has the Japanese, looked up by the English sentence: `t('…')` in scripts, the texts of the HTML by themselves.
`gameWords.missing` in the console lists what has no translation. The guide is `web/guide.ja.js`, the logo `web/title.ja.png`. The apps have their own lists:
`../eva2_mac/app/ja.lproj` and `../eva2_android/app/src/Words.kt`.

**Not done.** The pictures of the guide show the English game. The hints on Status and in the store ("○ 所持アイテム") keep the PSP's button, while the
English ones show the player's key: the Japanese pieces have no room for a key's name. The pulse check shows the keys in both.

**Checked** on 25 December 2026, in Chrome without a window and in the Mac's test app: the languages a browser can ask for; the switch on the title screen, in the settings and in OPTIONS,
at the title and during play; every row; scenarios 1, 2, 19 and 20 begun in Japanese, the first battle's map, a room, the city map, Status, Relations, the store and the pulse check; the page on a
phone's size; an English save loaded in Japanese; every touch test of `work/touch` that this could change. Not checked: a whole scenario in Japanese, Safari,
Firefox and a real phone. Full Screen in OPTIONS was tried with Playwright's `chrome-headless-shell`, since Chrome without a window refuses it; in the Mac app it was not tried, because it would have covered the screen in use. The files as they were: `work/before_japanese`.

### In Spanish

**What it does.** The third language of OPTIONS, of the title screen and of the settings: the game's text, the page, the guide and all messages. It is translated from the
Japanese, with the English beside it for reference, into a neutral Spanish that leans to Latin America (ustedes, celular, enojado). The painted words are Spanish where one has to read them (**The pictures**, below);
the rest and the subtitles of the opening film are English. Saves are the same files in all three languages.

**The letters.** The game's text has one byte a letter and no accents. Fifteen signs that the Spanish text does not need stand for them (`tools/spanish_letters.py`):
`` ` ^ _ { } | ~ \ @ # < > [ ] = `` are á é í ó ú ñ ¿ ¡ ü Á É Í Ó Ú Ñ. The program's table from bytes to letters is changed, and `build/hd/font.spanish.bin` has their
pictures (`tools/build_hd_font.py --spanish`). `|` is ñ in the other two programs as well, for the word "Español".
A key can have such a sign on it, and the game's texts name the player's keys. `spell()` in `web/bindings.js` therefore gives the sign in the double width that Japanese text has
(`［`, `＜`, `｜`), which all three fonts hold, and in Spanish the letters Ñ, ¡, ¿ and the accented capitals as themselves; `CODES` in `web/controls.js` puts both in the game's
code. The Mac and Windows apps do the same in `Bindings.swift` and `bindings.cpp`, with the codes in the Mac app's `desk.cpp`, which both share; that is in their source since
27 December 2026 and in the built Spanish apps; the ordinary apps get it with their next build. `work/es/zeichen.mjs PORT LANGUAGE` shows the hint line of the battle map with the signs of any keyboard and the bytes the game gets.

**The program.** `root/EBOOT.ES.BIN` is the finished English program with other data (`tools/spanish_program.py`); its code is the same to the byte, so nothing is translated
to C++ for it. Texts that do not fit where the English ones are lie in a third segment behind the program. `tools/spanish_disc.py` writes the 609 files that differ to
`root/spanish/` with `root/spanish.manifest`; `web/options.js` sends requests there as for Japanese. The pictures come in after it; with them it is 639 files.

**The pictures.** The user wanted only the important ones: the menus, the battle screens, and the story and title cards. `tools/spanish_cards.py` sets the 416 cards from
`text/spanish_pictures_cards.txt` in the face of the patch, whose missing accents it makes itself; `tools/spanish_menus.py` draws the sheets of the menus and battles from
`text/spanish_pictures_menus.csv` with the recipes of the English ones. `tools/spanish_pictures.py` puts both into `root/spanish/` and joins their finer versions into
`build/hd/index.spanish.bin` and `pictures.spanish.pak`, which only the game in Spanish reads (`hd_textures.cpp`), so the ordinary apps do not carry them. **Left in English** on
purpose: signs and writing in drawings and photographs, the icons of the saves, the credits, writing on walls in the 3D rooms, collages, and the pictures of the guide.
Names of Angels and people are the same. On Status and in the store a key of the player's stands before a painted word; how long the Spanish words are is written beside the
English ones (`es` in `LABELS`, `web/controls.js`; `ends` in the Mac app's `KeyArt.swift`, `kEnds` in the Windows app's `keyart.cpp`), so change it there with the word.
The joining leaves out what the ordinary pack has already, picture for picture (two of 491: the word TUTORIAL and one card).
`tools/hd_pack.py --check build/hd spanish` checks the pack, `work/es/kanten.py` whether a letter runs over the edge of a piece the game cuts out of a sheet.

**The texts.** `text/spanish_script.csv` (34,341), `text/spanish_program.csv` (4,570), `text/spanish_own.csv` (tables with columns, by address), `text/spanish_save_screen.csv`,
`web/words.js` and `web/guide.es.js`. The first three are made; what to edit lies in `work/es`: `out/*.txt` has the answers as `number|text`, `in/*.txt` the Japanese and
English with the same numbers, `make_own.py` the tables, `GUIA.md` the rules and names. After a change there, or in `root/disc` or `root/EBOOT.BIN`:

```bash
R=psp-web-recomp/games/eva2psp/root
python3 -I tools/check_spanish.py d00                # the batch that was changed: lengths, codes, letters
python3 -I work/es/make_own.py && python3 -I tools/spanish_texts.py
python3 -I tools/spanish_disc.py text/spanish_script.csv $R build/report
python3 -I tools/spanish_program.py $R/EBOOT.BIN build/report text $R/EBOOT.ES.BIN
$P -I tools/build_hd_font.py --spanish $R/flash0/font/jpn0.pgf $R/EBOOT.ES.BIN build/hd
$P -I tools/spanish_cards.py                          # only after a change to the words of the pictures; with names, only those
$P -I tools/spanish_menus.py $R/disc/PSP_GAME/USRDIR build/spanish_menus build/hd_parts_spanish/menus
python3 -I tools/spanish_pictures.py $R build/hd build/spanish_cards build/spanish_menus     # always after spanish_disc.py, which leaves pictures out
./rebuild.sh
```

**The reading round** (27 December 2026, afternoon). Every one of the 38,911 texts, the guide, the page's messages and the painted words were read once more against the Japanese,
only for how the Spanish sounds; 1,542 texts, 63 on the page, 8 painted ones and 15 in tables changed. Mostly: word-for-word sentences, unclear "su", "Buen trabajo" as a greeting, two rows of dots in
a line, the past with "ha" for what is just over, halves of the memory list that did not join. In `work/es`: `LESEN.md` is the readers' brief, `lesen.py` makes the lists to read (`lesen/`),
`korr.py NAME` checks a list of corrections (`korr/NAME.txt`), `runde.txt` has the wording that crosses files, and `runde.py --write` puts all of it into `out/`, always starting from
`before_reading/`, the texts before the round. **After a later change in `out/` by hand, do not run `runde.py` again**: it would undo it. The rules it settled stand at the end of `GUIA.md`.
Looked at afterwards: scenarios 1 to 3 from their start, the first battle, the pause menu's pages, the shop, the six changed cards as drawn, all 60 pages of the guide on a wide
window and at a phone's size (`seite_es.mjs`, which finds text that runs out of its box), and a start in English and Japanese.

**Online** at eva.ayanami.date since 27 December 2026, about 13:54 (deployment 7c949797); with the texts of the reading round, the signs in key names and the packed list of pictures
since about 14:45 that day (deployment 737cc79e); with the Spanish apps under Downloads when the page is in Spanish since about 15:57 (deployment a7208ce8).

**The apps.** Spanish is a third language on the page only. For Mac, Windows and Android it is an app of its own, "Evangelion 2 Español", from the same source: `build_app.sh es` and
`build_apk.sh es`. **Built on 27 December 2026** as version 1.3, between 15:00 and 15:16 (the three READMEs say what was tested), and released on `v1.3` (`Evangelion2-ES.apk`,
`Evangelion2-ES.dmg`, `Evangelion2-ES-Setup.exe`). The ordinary apps stay English and Japanese; on the page, Downloads offers the Spanish apps when the page is in Spanish and the
ordinary apps in English and Japanese. So the programs count two languages in OPTIONS (`IN_APPS` in `tools/options_rows.py`), and the page raises that to three (`LANGUAGES` in `web/options.js`).

**Not carried over.** Lines and scenes that treat the fourteen-year-olds in a sexual way are not translated: about 240 lines have neutral wording instead
(`work/es/neutral2.txt`, `neutral3.txt`), and 221 lines of one kind of scene, which any two characters can play, are only "..." (`work/es/neutral.py`). The voices are the game's own and unchanged.

**Checked** on 27 December 2026 in Chrome without a window: every text by the checker (length, codes, letters); scenario 1 from its start into the first battle with its map, unit
and attack pages; scenarios 2, 19 and 20 from their start; a room, actions, a conversation, the city map, Status, Relations, Secret Info, Tutorial, Options, the store of saves; with
the Spanish pictures the title menu, all 20 rows of the scenario list, the cards at the start of scenario 1, the battle screens, the pages of the pause menu and the shop's shelf and basket; a
Spanish save loaded in Spanish and in English; the switch from English to Spanish in OPTIONS; the title page, menu, guide and controls; English and Japanese still start; the copy for Cloudflare Pages, made in a folder apart, compared file by file and played as far as the first room. Not
checked: a whole scenario, the later battles and the later cards in the game (only as drawn), the damage report after a battle and the ten sheets of the battle training (only piece by piece), the endings, a phone, Safari and Firefox. The files as they were: `work/es/before`.
