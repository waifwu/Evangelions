"""The pack of finer pictures the port draws from (psp-web-recomp/profile/host/hd_textures.cpp) in parts.

  python3 -I tools/hd_pack.py <parts folder> <pack folder>
  python3 -I tools/hd_pack.py --check <pack folder>          unpacks every picture and compares size and sum

With a last word 'spanish' it is index.spanish.bin and pictures.spanish.pak in the pack folder, the pictures with Spanish
words, which only the game in Spanish reads: tools/hd_pack.py build/hd_parts_spanish build/hd spanish

Every builder writes its own part, a folder with index.bin and pictures.pak in the pack's format; this
joins all parts under <parts folder> into the pack the page reads (build/hd). A picture that is in two
parts is taken from the part whose name sorts last. Other files in the pack folder are left alone.

index.bin = 'EVD2', count, then 64 bytes a picture: hash of the game's texture data, its length, GE
format, buffer width, offset and size in pictures.pak, width, height, sum of the bytes, kx, ky, ox, oy
(texel (u, v) of the game is at (u * kx + ox, v * ky + oy) in the finer picture), hash of the palette's
colours and of its transparency (0: any palette will do), flags, 0. The older 'EVHD' has the first 48 bytes.
pictures.pak = raw DEFLATE of RGBA rows, one after another. Flag 1: what is packed is not the picture but
its differences (see pack), which takes far less room for drawings and photographs. Flag 2: the page may draw
the whole picture itself (pulse_buttons.py). Bits 8 to 15: the number of a sheet the page may lay keys over (label_keys.py).
"""
import os, struct, sys, zlib

OLD, RECORD = '<QIHHIIHHI4f', '<QIHHIIHHI4f4I'
DIFFERENCES = 1
ANY = (0, 0)


def palette_hash(pal):
    """(colours, transparency) of a palette as stored on the disc, the way the port counts them (hd_textures.cpp)"""
    if pal is None:
        return ANY
    rgb = alpha = 0x811C9DC5
    for i in range(0, len(pal), 4):
        rgb = ((rgb ^ (pal[i] | pal[i + 1] << 8 | pal[i + 2] << 16)) * 0x01000193) & 0xFFFFFFFF
        alpha = ((alpha ^ min(255, pal[i + 3] * 2)) * 0x01000193) & 0xFFFFFFFF
    return rgb or 1, alpha or 1


def pack(rgba):
    """(packed bytes, sum of the bytes, flags) of an H x W x 4 array: red and blue less green, then every pixel
    less its left and upper neighbours, then all of one colour after another. Only runs are looked for:
    smaller than a full search on such data, and ten times as fast."""
    import numpy as np
    d = rgba.copy()
    d[..., 0] -= rgba[..., 1]
    d[..., 2] -= rgba[..., 1]
    e = d.copy()
    e[:, 1:] -= d[:, :-1]
    f = e.copy()
    f[1:] -= e[:-1]
    z = zlib.compressobj(6, zlib.DEFLATED, -15, 9, zlib.Z_RLE)
    return z.compress(f.transpose(2, 0, 1).tobytes()) + z.flush(), int(rgba.sum(dtype=np.uint64)) & 0xFFFFFFFF, DIFFERENCES


def unpack(data, r):
    """the RGBA bytes of the picture with record r"""
    raw = zlib.decompress(data, -15)
    if not r[15] & DIFFERENCES:
        return raw
    import numpy as np
    d = np.frombuffer(raw, np.uint8).reshape(4, r[7], r[6]).transpose(1, 2, 0)
    d = np.add.accumulate(np.add.accumulate(d, 0, np.uint8), 1, np.uint8)
    d[..., 0] += d[..., 1]
    d[..., 2] += d[..., 1]
    return d.tobytes()


class Writer:
    """a part written picture by picture; the old files stay until close()"""
    def __init__(self, folder, kind=''):
        os.makedirs(folder, exist_ok=True)
        self.folder, self.kind, self.at, self.recs = folder, kind, 0, {}
        self.pak = open(os.path.join(folder, 'pictures.new'), 'wb')

    def add(self, key, w, h, packed, place, palette=ANY):
        data, total, flags = packed
        assert key[0] not in self.recs, (key, w, h)
        self.recs[key[0]] = struct.pack(RECORD, *key, self.at, len(data), w, h, total, *place, *palette, flags, 0)
        self.pak.write(data)
        self.at += len(data)
        assert self.at < 1 << 32

    def close(self):
        self.pak.close()
        with open(os.path.join(self.folder, 'index.new'), 'wb') as f:
            f.write(b'EVD2' + struct.pack('<I', len(self.recs)) + b''.join(self.recs[h] for h in sorted(self.recs)))
        os.replace(os.path.join(self.folder, 'pictures.new'), os.path.join(self.folder, 'pictures%s.pak' % self.kind))
        os.replace(os.path.join(self.folder, 'index.new'), os.path.join(self.folder, 'index%s.bin' % self.kind))
        return len(self.recs), self.at


def write(folder, entries):
    """entries: ((hash, length, format, buffer width), width, height, RGBA bytes, (kx, ky, ox, oy))"""
    out = Writer(folder)
    for key, w, h, rgba, place in sorted(entries, key=lambda e: e[0]):
        assert len(rgba) == w * h * 4, (key, w, h)
        z = zlib.compressobj(9, zlib.DEFLATED, -15)
        out.add(key, w, h, (z.compress(rgba) + z.flush(), sum(rgba) & 0xFFFFFFFF, 0), place)
    return out.close()


def read(folder, kind=''):
    raw = open(os.path.join(folder, 'index%s.bin' % kind), 'rb').read()
    n, = struct.unpack_from('<I', raw, 4)
    if raw[:4] == b'EVHD':
        assert len(raw) == 8 + 48 * n
        return [struct.unpack_from(OLD, raw, 8 + 48 * i) + (0, 0, 0, 0) for i in range(n)]
    assert raw[:4] == b'EVD2' and len(raw) == 8 + 64 * n
    return [struct.unpack_from(RECORD, raw, 8 + 64 * i) for i in range(n)]


def copy(out, source, r):
    """picture r of an open pictures.pak into a Writer"""
    source.seek(r[4])
    out.add(r[:4], r[6], r[7], (source.read(r[5]), r[8], r[15]), r[9:13], r[13:15])


def update(folder, entries):
    """as write, but the part's other pictures stay (for building a few sheets again)"""
    entries = list(entries)
    new, old = {e[0][0] for e in entries}, read(folder) if os.path.exists(os.path.join(folder, 'index.bin')) else []
    out = Writer(folder)
    if old:
        with open(os.path.join(folder, 'pictures.pak'), 'rb') as source:
            for r in old:
                if r[0] not in new:
                    copy(out, source, r)
    for key, w, h, rgba, place in entries:
        z = zlib.compressobj(9, zlib.DEFLATED, -15)
        out.add(key, w, h, (z.compress(rgba) + z.flush(), sum(rgba) & 0xFFFFFFFF, 0), place)
    return out.close()


def join(parts, out, kind=''):
    chosen = {}
    for p in sorted(os.listdir(parts)):
        if os.path.exists(os.path.join(parts, p, 'index.bin')):
            for r in read(os.path.join(parts, p)):
                chosen[r[0]] = p, r
    if kind:                               # what the ordinary pack has already, picture for picture; the game reads both
        plain = {r[0]: r[6:15] for r in read(out)}
        both = [k for k, (_, r) in chosen.items() if plain.get(k) == r[6:15]]
        for k in both:
            del chosen[k]
        print('%d left out, the same as in the ordinary pack' % len(both))
    files = {p: open(os.path.join(parts, p, 'pictures.pak'), 'rb') for p in {p for p, _ in chosen.values()}}
    made = Writer(out, kind)               # finished beside the old files, so the page never reads a half-written pack
    for p, r in sorted(chosen.values(), key=lambda c: (c[0], c[1][4])):
        copy(made, files[p], r)
    n, at = made.close()
    count = {}
    for p, _ in chosen.values():
        count[p] = count.get(p, 0) + 1
    print('%d pictures, %.1f MB:' % (n, at / 1e6), ', '.join('%s %d' % c for c in sorted(count.items())))


def sound(job):
    path, rows = job
    bad = 0
    with open(path, 'rb') as pak:
        for r in rows:
            pak.seek(r[4])
            rgba = unpack(pak.read(r[5]), r)
            bad += len(rgba) != r[6] * r[7] * 4 or sum(rgba) & 0xFFFFFFFF != r[8]
    return bad


def check(folder, kind=''):
    from multiprocessing import Pool
    recs, path = read(folder, kind), os.path.join(folder, 'pictures%s.pak' % kind)
    with Pool(6) as pool:
        bad = sum(pool.imap_unordered(sound, [(path, recs[i::200]) for i in range(200)]))
    whole = max(r[4] + r[5] for r in recs) == os.path.getsize(path)
    print('%d pictures, %d damaged, file length %s, largest %d x %d, %.0f MB unpacked' % (len(recs), bad, 'right' if whole else 'WRONG', *max(((r[6], r[7]) for r in recs), key=lambda q: q[0] * q[1]), sum(r[6] * r[7] * 4 for r in recs) / 1e6))
    sys.exit(bool(bad) or not whole)


if __name__ == '__main__':
    kind = '.spanish' if sys.argv[-1] == 'spanish' else ''
    args = sys.argv[1:-1] if kind else sys.argv[1:]
    if len(args) != 2:
        sys.exit(__doc__)
    check(args[1], kind) if args[0] == '--check' else join(*args, kind)
