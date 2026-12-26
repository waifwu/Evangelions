#!/usr/bin/env python3
"""Files as one: make_pack.py <folder> <pack> [only|but <folder in it>]. A ZIP file in which nothing is compressed, so
that native/platform_files.cpp can read each one in place. Links in the folder are followed."""
import os, struct, sys, zlib
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
files = sorted(Path(at) / name for at, _, names in os.walk(root, followlinks=True) for name in names if not name.startswith('.'))
if len(sys.argv) > 4:
    files = [f for f in files if (f.relative_to(root).parts[0] == sys.argv[4]) == (sys.argv[3] == 'only')]
if not files:
    sys.exit(f'{root} is empty')
part = out.with_suffix('.part')
listing = []
with part.open('wb') as pack:
    for path in files:
        name = path.relative_to(root).as_posix().encode()
        at, size, crc = pack.tell(), path.stat().st_size, 0
        fill = -(at + 30 + len(name) + 4) % 16  # what is read as it lies there begins at an even place
        extra = struct.pack('<HH', 0xE2E2, fill) + bytes(fill)
        pack.seek(at + 30 + len(name) + len(extra))
        with path.open('rb') as source:
            while block := source.read(1 << 22):
                crc = zlib.crc32(block, crc)
                pack.write(block)
        end = pack.tell()
        if end - at - 30 - len(name) - len(extra) != size:
            sys.exit(f'{path} changed meanwhile')
        pack.seek(at)
        pack.write(struct.pack('<IHHHHHIIIHH', 0x04034B50, 20, 0x800, 0, 0, 0x21, crc, size, size, len(name), len(extra)) + name + extra)
        pack.seek(end)
        listing.append(struct.pack('<IHHHHHHIIIHHHHHII', 0x02014B50, 20, 20, 0x800, 0, 0, 0x21, crc, size, size, len(name), 0, 0, 0, 0, 0, at) + name)
    start = pack.tell()
    whole = b''.join(listing)
    if start + len(whole) >= 1 << 32 or len(listing) >= 0xFFFF:
        sys.exit('too much for a ZIP file of this kind')
    pack.write(whole + struct.pack('<IHHHHIIH', 0x06054B50, 0, 0, len(listing), len(listing), len(whole), start, 0))
part.replace(out)
print(f'{out}: {len(listing)} files, {out.stat().st_size / 1e6:.0f} MB')
