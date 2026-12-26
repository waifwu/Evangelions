"""Put the pictures of one part of the finer-picture pack into another part.

  python3 -I tools/hd_add.py <part with the new pictures> <part> [old key ...]

A picture the part has already is replaced, the others stay byte for byte.  A picture that was
drawn anew has a new key; the 16 digits of the old one, given at the end, take the old picture out.  For renewing a few pictures without
making all of them again: tools/build_hd_art.py on a folder that holds only the archives they are in, into a part of
its own, then this, then tools/hd_pack.py as always.  waifu2x gives the same picture either way.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hd_pack


def add(source, part, gone=()):
    fresh, old = hd_pack.read(source), hd_pack.read(part)
    new, gone = {r[0] for r in fresh}, {int(k, 16) for k in gone}
    assert gone <= {r[0] for r in old} and not gone & new, 'keys that are not in the part, or are new'
    with open(os.path.join(source, 'pictures.pak'), 'rb') as a, open(os.path.join(part, 'pictures.pak'), 'rb') as b:
        out = hd_pack.Writer(part)
        for r in old:
            if r[0] not in new | gone:
                hd_pack.copy(out, b, r)
        for r in fresh:
            hd_pack.copy(out, a, r)
        n, size = out.close()
    print('%d pictures, %.1f MB; %d new, %d replaced, %d taken out' % (n, size / 1e6, len(new - {r[0] for r in old}), len(new & {r[0] for r in old}), len(gone)))


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    add(sys.argv[1], sys.argv[2], sys.argv[3:])
