#!/usr/bin/env python3
"""The pictures of "shot" in a script as PNG files, each beside the raw one, which goes: png.py <file.raw>..."""
import struct, sys, zlib
from pathlib import Path

for name in sys.argv[1:]:
    raw = Path(name).read_bytes()
    w, h = struct.unpack('<ii', raw[:8])
    rows = b''
    lines = []
    for y in range(h - 1, -1, -1):
        row = raw[8 + y * w * 4:8 + (y + 1) * w * 4]
        rgb = bytearray(w * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = row[0::4], row[1::4], row[2::4]
        lines.append(b'\0' + bytes(rgb))
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    Path(name).with_suffix('.png').write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(b''.join(lines), 3)) + chunk(b'IEND', b''))
    Path(name).unlink()
