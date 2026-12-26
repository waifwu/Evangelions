# Neon Genesis Evangelion 2, in English

*Evangelion 2: Another Cases* (PSP) recompiled to run in a browser and as an app for the Mac, Windows and
Android, in English, with finer pictures and with two scenarios and other material from the PS2 version.

**The game is not in this repository.** It has the code, the translation and the tools. To build anything you need your
own discs.

| Folder | What it is |
|---|---|
| [eva2_psp](eva2_psp/README.md) | The main version: the PSP game in the browser. Translation, tools, pages and the changed engine |
| [eva2_psp/pages_build](eva2_psp/pages_build/README.md) | Makes the copy for Cloudflare Pages, which loads files ahead |
| [eva2_android](eva2_android/README.md) | The same game as an Android app |
| [eva2_mac](eva2_mac/README.md) | The same game as a Mac app |
| [eva2_windows](eva2_windows/README.md) | The same game as a Windows app |
| eva2_script | Five files that the tools of `eva2_psp` read: the corrected English of the PS2 version, and code for its pictures and lettering |

## What is left out

| Left out | Where it belongs | Where it comes from |
|---|---|---|
| Disc images | `eva2_psp/disc` | Your own discs: ULJS00061 (PSP), SLPS-25299 (PS2) |
| The PSP game's files and program | `eva2_psp/psp-web-recomp/games/eva2psp`, `eva2_psp/native` | Taken from the disc, see `eva2_psp/README.md` |
| The program translated to C++ | `eva2_psp/psp-web-recomp/profile/generated` | `eva2_psp/rebuild.sh --generate` |
| `PSPRecomp` | `eva2_psp/psp-web-recomp/PSPRecomp` | `eva2_psp/psp-web-recomp/scripts/setup.sh` |
| Opening movie | `eva2_psp/web/opening.mp4` | Converted from the PS2 disc, see `eva2_psp/README.md` |
| The finer pictures, packed | `eva2_psp/build/hd` | The `build_hd_*.py` tools and `tools/hd_pack.py` |
| Finished builds | `eva2_psp/pages`, `build` in the folders of the apps | `eva2_psp/pages_build/make_pages.py`, `tools` in the same folders |
| The emulator | `eva2_psp/ppsspp-web` | The PPSSPP page named in `eva2_psp/README.md` |

The notes were written along the way for one Mac, so some paths in them only exist there. That goes for `eva2_recomp`, `check_report` and
`pictures_for_image_gen` too: they are not part of this edition.

## From others

The recompiler is [psp-web-recomp](https://github.com/snuri00/psp-web-recomp) by Samir Nuri (MIT). It is here with the
changes made for this game, its license beside it. *Evangelion 2* belongs to its owners;
this is an unofficial fan project.
