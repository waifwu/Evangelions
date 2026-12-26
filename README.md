# Neon Genesis Evangelion 2, in English

*Evangelion 2: Another Cases* (PSP) recompiled to run in a browser and as an app for the Mac, Windows and
Android, in English, with finer pictures and with two scenarios and other material from the PS2 version. The PS2 version in the browser is here as well.

**The game is not in this repository.** It has the code, the translation and the tools. To build anything you need your
own discs.

| Folder | What it is |
|---|---|
| [eva2_psp](eva2_psp/README.md) | The main version: the PSP game in the browser. Translation, tools, pages and the changed engine |
| [eva2_psp/pages_build](eva2_psp/pages_build/README.md) | Makes the copy for Cloudflare Pages, which loads files ahead |
| [eva2_android](eva2_android/README.md) | The same game as an Android app |
| [eva2_mac](eva2_mac/README.md) | The same game as a Mac app |
| [eva2_windows](eva2_windows/README.md) | The same game as a Windows app |
| [eva2_recomp](eva2_recomp/README.md) | The PS2 version, recompiled for the browser (experimental) |
| [eva2_browser](eva2_browser/README.md) | The PS2 version in an emulator in the browser |
| [eva2_script](eva2_script/README.md) | The Japanese script of the PS2 version, and the checks and corrections of its translation |
| eva2_english_patch | The English patch for the PS2 disc |
| check_report | The full check of the English PSP version, with every fault found |
| pictures_for_image_gen | Pictures that still wait to be redrawn, with a list |

## What is left out

| Left out | Where it belongs | Where it comes from |
|---|---|---|
| Disc images | `eva2_psp/disc`, `eva2_browser/disc` | Your own discs: ULJS00061 (PSP), SLPS-25299 (PS2) |
| The PSP game's files and program | `eva2_psp/psp-web-recomp/games/eva2psp`, `eva2_psp/native` | Taken from the disc, see `eva2_psp/README.md` |
| The program translated to C++ | `eva2_psp/psp-web-recomp/profile/generated` | `eva2_psp/rebuild.sh --generate` |
| `PSPRecomp` | `eva2_psp/psp-web-recomp/PSPRecomp` | `eva2_psp/psp-web-recomp/scripts/setup.sh` |
| Opening movie | `eva2_psp/web/opening.mp4` | Converted from the PS2 disc, see `eva2_psp/README.md` |
| The finer pictures, packed | `eva2_psp/build/hd` | The `build_hd_*.py` tools and `tools/hd_pack.py` |
| The PS2 game's files and translated program | `eva2_recomp/ps2-web-recomp/games`, `generated` | Taken from the disc, see `eva2_recomp/README.md` |
| Finished builds | `eva2_psp/pages`, `build` in the folders of the apps | `eva2_psp/pages_build/make_pages.py`, `tools` in the same folders |
| The emulators | `eva2_browser/emulator`, `eva2_psp/ppsspp-web` | TabStationToo and the PPSSPP page named in the READMEs |

The notes were written along the way for one Mac, so some paths in them only exist there.

## From others

The recompilers are [psp-web-recomp](https://github.com/snuri00/psp-web-recomp) and ps2-web-recomp by Samir Nuri (MIT).
Both are here with the changes made for this game, their licenses beside them. *Evangelion 2* belongs to its owners;
this is an unofficial fan project.
