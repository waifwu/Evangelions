#!/usr/bin/env python3
"""Shorter waits: the game counts out time for the PSP's disc drive, which this build does not have.

    python3 -I tools/short_waits.py <program>          list the changed instructions of a program
    python3 -I tools/short_waits.py scenes <USRDIR>    take the empty pauses out of the scenes in event/

Addresses are the program file's own, load address 0.  A tick is one turn of the game's own tasks: a thirtieth of a
second where it draws 30 pictures a second, a sixtieth where it draws 60.

  Files.  Every file goes through one routine (0x62bcc): it opens the file, sleeps 2 ticks, asks whether that is
  done, starts to read, sleeps 4 ticks, and asks again until it is.  In the browser the file is there after a few
  thousandths of a second, so nearly all of the 0.2 s is spent asleep, for each file, and a battle reads fifteen.
  Now it sleeps 1 tick for the read.  It still asks until the file is there, so a slow connection only takes longer.
  Opening is done at once in this port (sceIoOpenAsync in profile/host/io.cpp), so that sleep is left out: a sleep
  of 0 would take a tick too, so the call goes to a routine that only returns.

  Music before a map.  On the way out to the map of Tokyo-3 or of NERV the game darkens the picture and then waits,
  on black, until the music of the room has faded out, before it reads the first file of the map.  Whoever starts
  that fade (0x960cc) passes on how long it is to take, 30 ticks where the way out does it (0xa2c10), but the routine
  does not look at it and takes 120, which is 4 seconds.  Now it takes 30.

  Scenario 1.  Its first scene (event/tev0101.har) shows nothing but black for a second before the card "In the year
  2015 A.D.", for a second after it, and for two more once the background sound has begun.  Those three are gone;
  the card stays its 2 seconds, and the sound, which runs on under the announcement, begins with the picture.
"""
import os, struct, sys

OFF = 0x80                      # file offset of address 0
WAITS = {                       # address: (word before, word after)
    0x62c40: (0x0c01b934, 0x0c005802),      # jal 0x6e4d0        -> jal 0x16008, which only returns 0: no sleep after opening
    0x62c9c: (0x24040004, 0x24040001),      # addiu a0,zero,4    -> 1    ticks before asking whether it has been read
    0x960e0: (0x24050078, 0x2405001e),      # addiu a1,zero,120  -> 30   ticks the music of a room takes to fade out
}
WAIT = 0x90                     # the script command: milliseconds
SCENES = {                      # archive: {command of its script: (milliseconds before, after)}
    'tev0101.har': {1: (1000, 0), 5: (1000, 0), 7: (2000, 0)},
}


def patch(b):
    """Changes the program `b` (a bytearray). Refuses anything that is not the program it was written for."""
    for a, (old, new) in WAITS.items():
        assert struct.unpack_from('<I', b, a + OFF)[0] == old, 'unexpected code at %#x' % a
        struct.pack_into('<I', b, a + OFF, new)


def scenes(usrdir):
    """Shortens the waits of SCENES in the archives of event/, in place: no file changes its size."""
    for name, waits in SCENES.items():
        path = os.path.join(usrdir, 'event', name)
        b = bytearray(open(path, 'rb').read())
        base = b.index(b'.EVS')
        assert b.count(b'.EVS') == 1, 'more than one script in ' + name
        for k, (old, new) in waits.items():
            at = base + struct.unpack_from('<I', b, base + 8 + 4 * k)[0]
            command, size, now = struct.unpack_from('<HHI', b, at)
            assert (command, size) == (WAIT, 4) and now in (old, new), 'unexpected command %d in %s' % (k, name)
            struct.pack_into('<I', b, at + 4, new)
        open(path, 'wb').write(b)
        print('event/%s: %.1f s of empty pauses out' % (name, sum(old - new for old, new in waits.values()) / 1000))


if __name__ == '__main__' and sys.argv[1] == 'scenes':
    scenes(sys.argv[2])
elif __name__ == '__main__':
    program = open(sys.argv[1], 'rb').read()
    for a, (old, new) in WAITS.items():
        now = struct.unpack_from('<I', program, a + OFF)[0]
        print('%#x  %08x  %s' % (a, now, {old: 'as on the disc', new: 'changed'}.get(now, 'neither: another program?')))
