# Looking for memory faults

For "Memory that is no longer there" in `../../README.md`. Run the scripts from an empty folder outside the project; they write only there.

- `mac_check.sh asan` (or `tsan`): `play_asan`, a player without a window that reads commands (`play.cpp`), with the shared host code of `eva2_mac/build/native/host` and the sound decoder under Apple's checker.
  `ASAN_OPTIONS=detect_container_overflow=0 ./play_asan <game folder> <folder for saves> [gl|threads] < commands`. Commands: `slot n` (place to save in, -1 declines), `choose n`, `wait n`, `pass n`, `read n seed slow others`,
  `next` (ends the day), `fdtest <disc file> <file on the stick>` (closes a file that is being read), `battle n seed`, `win`, `random n seed`, `say`, `quit`. With `threads`, `SCRIBBLE=n` writes over the lists of every n-th picture between, and `PACE=ms` keeps a pace.
  `glcheck.h` also checks what is handed to the graphics library.
- `windows_build.sh [name.exe]` after `eva2_windows/tools/build_app.sh test`: the Windows test program with more script commands (`make.py`: `title`, `pass s`, `where`, `next`, `win s`, `random s seed`) and a note at a crash with its
  place in the program. With `EXTRA="$PWD/guard.o"` every block of 200 bytes or more gets pages of its own that go away when it is freed (`guard.cpp`).
- `windows_go.sh name script [seconds] [program]` plays a script under Wine (`WINE`, `SAVES`, and `SOUND=1` for sound). A picture taken with `shot` needs another name than the log. Two at a time need a Wine folder (`prefix`) each: the one that is
  ended by its time limit takes the Wine server with it, and the other stands still from then on, which looks like a freeze of the game.
- `at3_all.cpp`: decodes every sound on the disc straight from the file and from a copy with room after it, and compares.
