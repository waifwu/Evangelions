"""lib.py: shared pieces for redraw.py and its helpers. Reads the game data, never writes it."""
import csv, os, struct, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'image_check'))
import hgpt, hgput

ROOT = os.path.join(HERE, '..', '..', 'eva2_recomp', 'ps2-web-recomp', 'games', 'eva2')
JP, EN = os.path.join(ROOT, 'data', 'files'), os.path.join(ROOT, 'data-english', 'files')
PICS = {int(r['number']): r for r in csv.DictReader(open(os.path.join(HERE, '..', 'image_check', 'pictures.csv'), encoding='utf-8'))}
_places, _files = None, {}


def places(number):
    """Every (file, entry) on the disc that holds this picture."""
    global _places
    if _places is None:
        _places = {}
        for c in csv.DictReader(open(os.path.join(HERE, '..', 'image_check', 'catalog.csv'), encoding='utf-8')):
            _places.setdefault(c['jp'], []).append((c['file'], int(c['entry'])))
    return _places[PICS[number]['jp']]


def stored(root, file, entry):
    """A member as stored (packed or not); a file that is not an archive is its own member 0."""
    key = (root, file)
    if key not in _files:
        b = open(os.path.join(root, file), 'rb').read()
        _files[key] = {i: d for i, n, d in hgpt.members(b)} if b[:4] == b'HGAR' else {0: b}
    return _files[key][entry]


def picture(number, root=EN):
    r = PICS[number]
    return hgput.Picture(hgpt.unpack(stored(root, r['file'], int(r['entry']))))


def flat(w, h, rgba, back=(64, 64, 96)):
    """RGB rows of the picture over a plain colour."""
    out = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            r, g, b, a = rgba[4 * (y * w + x):4 * (y * w + x) + 4]
            row += bytes(((r * a + back[0] * (255 - a)) // 255, (g * a + back[1] * (255 - a)) // 255, (b * a + back[2] * (255 - a)) // 255))
        out.append(bytes(row))
    return out


def write_png(path, w, h, rows):
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def stack(path, items, scale=1, gap=6, back=(64, 64, 96), columns=1):
    """One PNG of several (w, h, rgba) pictures, in columns, each enlarged by scale."""
    cells = []
    for w, h, rgba in items:
        rows = flat(w, h, rgba, back)
        if scale > 1:
            rows = [b''.join(r[3 * x:3 * x + 3] * scale for x in range(w)) for r in rows for _ in range(scale)]
        cells.append((w * scale, h * scale, rows))
    cols = [cells[i::columns] for i in range(columns)]
    widths = [max(c[0] for c in col) if col else 0 for col in cols]
    W = sum(widths) + gap * (columns + 1)
    H = max(sum(c[1] + gap for c in col) for col in cols) + gap
    canvas = [bytearray(bytes(back) * W) for _ in range(H)]
    x0 = gap
    for col, cw in zip(cols, widths):
        y0 = gap
        for w, h, rows in col:
            for y, r in enumerate(rows):
                canvas[y0 + y][3 * x0:3 * (x0 + w)] = r
            y0 += h + gap
        x0 += cw + gap
    write_png(path, W, H, canvas)


def read_png(path):
    """(w, h, RGBA bytes) of an 8-bit RGBA or RGB PNG that is not interlaced."""
    b = open(path, 'rb').read()
    assert b[:8] == b'\x89PNG\r\n\x1a\n', path
    w, h, depth, kind, _, _, interlace = struct.unpack_from('>IIBBBBB', b, 16)
    assert depth == 8 and kind in (2, 6) and not interlace, (path, depth, kind, interlace)
    p, data = 8, b''
    while p < len(b):
        n, t = struct.unpack_from('>I4s', b, p)
        if t == b'IDAT':
            data += b[p + 8:p + 8 + n]
        p += 12 + n
    raw, bpp = zlib.decompress(data), 4 if kind == 6 else 3
    stride, out, prev, i = w * bpp, bytearray(), bytearray(w * bpp), 0
    for y in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        if f == 1:
            for x in range(bpp, stride):
                line[x] = (line[x] + line[x - bpp]) & 255
        elif f == 2:
            line = bytearray((a + c) & 255 for a, c in zip(line, prev))
        elif f == 3:
            for x in range(stride):
                line[x] = (line[x] + (((line[x - bpp] if x >= bpp else 0) + prev[x]) >> 1)) & 255
        elif f == 4:
            for x in range(stride):
                a, c, d = (line[x - bpp] if x >= bpp else 0), prev[x], (prev[x - bpp] if x >= bpp else 0)
                pa, pb, pc = abs(c - d), abs(a - d), abs(a + c - 2 * d)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else (c if pb <= pc else d))) & 255
        else:
            assert f == 0, (path, 'filter', f)
        out += line
        prev = line
    if kind == 2:
        rgba = bytearray(b'\xff' * (w * h * 4))
        rgba[0::4], rgba[1::4], rgba[2::4] = out[0::3], out[1::3], out[2::3]
        out = rgba
    return w, h, bytes(out)
