# Evangelion 2 in the browser

Runs your own disc (SLPS-25299) in TabStationToo, a browser build of the PCSX2 emulator. Everything
is served from this Mac to this Mac. Nothing is uploaded. The page does fetch disc cover pictures from
GitHub, using the disc's serial number.

## Play

1. Double-click `Play Evangelion 2.command`. A Terminal window opens, then Chrome.
2. First time only: click memory card slot 1 on the drawn console to plug in a card. If the game is
   already showing its yes/no memory card warning, plug the card in, then press L on "いいえ" (No).
3. Click the TV screen. That turns on sound and sends your keys to the game.

Keep the Terminal window open while you play. Close it to stop.

Always start from the launcher. It turns on an emulator setting that draws movies in software. Without
that setting, skipping the opening movie crashed the emulator in 3 of 8 tries. With it, 0 of 12.

If you ever see "The emulator stopped working", press Reload. Memory card saves and save states are kept.

## Keys

| PS2 | Keyboard |
|---|---|
| Circle (confirm) | L |
| Cross (cancel) | K |
| Triangle / Square | I / J |
| D-pad | Arrow keys |
| Left stick (walks the Eva on the battle map) | W A S D |
| Right stick | T F G H |
| Start / Select | Return / Backspace |
| L1, R1 | Q, E |
| L2, R2 | 1, 3 |
| L3, R3 | 2, 4 |
| Save state / load newest state | F1 / F3 |
| Give the keyboard back to the browser | Esc |

A USB or Bluetooth gamepad also works. Click a controller under the console to change its buttons.

## Saves

The game offers to save after each battle, and from the bottom option of the Tokyo-3 map. The first time,
it says the card is not formatted: choose はい (Yes, on the left) to format the blank card.

Memory cards and save states are stored by the browser, for the address `http://localhost:8127`.
Use the same browser each time. Clearing site data for that address deletes them, so save a copy to
disk now and then from the memory card menu or the STATE button.

## What is in this folder

| Item | What it is |
|---|---|
| `Play Evangelion 2.command` | The launcher |
| `disc/evangelion2.iso` | Your disc image, unpacked from your zip |
| `emulator/` | TabStationToo, unmodified, from its public site (GPL-3.0) |
| `serve.py` | TabStationToo's own local server, unmodified |

The BIOS is not copied here. The launcher reads it from `Downloads/ps2 bios usa`. If you move that
folder, change the `BIOS` line near the top of the launcher.

Do not put this folder online: it would share the game and the BIOS.

Emulator source: https://github.com/TabStationToo/TabStationToo
