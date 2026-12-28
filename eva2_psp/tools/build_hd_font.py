"""Build the finer letters for the browser port: hd/font.bin.

  <python with numpy> -I tools/build_hd_font.py <jpn0.pgf> <EBOOT.BIN> <output folder> [sample.png]
  <python with numpy> -I tools/build_hd_font.py --japanese <jpn0.pgf> <EBOOT.JA.BIN> <output folder> [sample.png]
  <python with numpy> -I tools/build_hd_font.py --spanish <jpn0.pgf> <EBOOT.ES.BIN> <output folder> [sample.png]

The third makes hd/font.spanish.bin: the first with the letters of tools/spanish_letters.py.  The other two have the ñ of
"Español" from there.  A capital with an accent is drawn lower than the others, or the accent would not fit into the cell.

The second makes hd/font.japanese.bin for the Japanese program (tools/japanese.py), with the characters of the original
script from the tables in text/.  That program steps and places its letters as it always did, so there the Latin letters
are fitted to the game's own pictures like all others.

(No numpy is installed for the system Python here; Blender's bundled Python has it:
/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13.  Needs macOS: the outlines come
from an installed font, drawn by tools/glyph_raster.swift.)

The game is not changed.  It keeps the letters in use on a sheet of 256 x 512 pixels, 4 bits each, in
cells of 20 x 20, filled from the PSP's system font (jpn0.pgf, a picture font 18 pixels high).  The
port's renderer (psp-web-recomp/profile/host/hd_font.cpp) looks every cell up here by a hash of its
pixels and draws from a sheet two, three or four times as fine, whichever the page's resolution is.  A
cell that is not listed is drawn from the game's own pixels, so nothing can go missing.

Printable ASCII uses a common size, baseline and the outline font's proportional advances.
The renderer needs the game's old steps too, to distinguish a word space from a letter.
Other characters are fitted to the original bitmap and keep their original placement.

font.bin = 'EVH2', count, length of the file, then 36 bytes per glyph (hash of the cell as 200
bytes, the left pixel in the low half, then offset and size for 2, 3 and 4 times, then the
original step and new advance as two uint16s in pixels and 1/64 pixels respectively, both
zero for non-ASCII but the few of SIGNS). Pictures are raw DEFLATE of one byte per pixel.
"""
import csv, os, re, struct, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import font_spacing, pgf, spanish_letters

FONT = 'HiraginoSans-W5'
CELL, SHOWN = 20, 19            # the game draws the first 19 rows and columns of a cell
SCALES = (2, 3, 4)
LATIN_FONT = 'HelveticaNeue-Medium'
EM, TRACKING = 17.5, 0.18
JAPANESE, SPANISH = ('--%s' % word in sys.argv for word in ('japanese', 'spanish'))
ACCENTED = {ord(c) for c in (spanish_letters.CODES if SPANISH else 'ñ')}       # letters the game knows by a byte below 0x80 too
LATIN = lambda code: code < 0x80 or code in ACCENTED
PADDING = 0.75                  # room for negative left bearings, removed by the renderer
WORST = 0.60                    # share of a picture's ink that may differ before it is left to the game
# Signs that stand right behind letters: the note after a sung word.  The letters end before the place the game gives it,
# so the renderer moves it up to them; the step of a whole cell tells it so.  They are drawn (columns, rows) further left and
# up than the game has them: the rows are those the letters are raised by.
SIGNS = {0x266a: (2, font_spacing.RAISE)}
BOX, PEN, FOOT = 24, 2, 18      # the working square: room around a letter, its pen column and foot line
FINE = 4                        # sub-pixels when comparing with the game's picture
MASK = (1 << 64) - 1


def cell_hash(data):
    """The renderer's hash (hd_textures.cpp, hash_data)."""
    h = 0x9E3779B97F4A7C15 ^ len(data)
    for (w,) in struct.iter_unpack('<Q', data):
        h = ((h ^ w) * 0xFF51AFD7ED558CCD) & MASK
        h ^= h >> 32
    return h


class Raster:
    def __init__(self, program):
        self.p = subprocess.Popen([program], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def ask(self, *words):
        self.p.stdin.write((' '.join(str(w) for w in words) + '\n').encode())
        self.p.stdin.flush()

    def box(self, code, font=FONT):
        self.ask('B', font, code)
        line = self.p.stdout.readline().split()
        assert line, 'the drawing program stopped'
        return None if line == [b'none'] else [float(v) for v in line]

    def draw(self, code, sx, sy, x, foot, bold, n, k, font=FONT):
        """The outline on n x n pixels at k times the size; x, foot, sx, sy and bold are in the game's pixels."""
        self.ask('R', font, code, *(float(v) for v in (sx * k, sy * k, x * k, (n - foot) * k, bold * k)), n * k, n * k)
        raw = self.p.stdout.read(n * k * n * k)
        assert len(raw) == n * k * n * k, 'the drawing program stopped'
        return np.frombuffer(raw, np.uint8).reshape(n * k, n * k)


def game_picture(f, code):
    g = f.glyph(code, pixels=True)
    if g is None or not g['width'] or not g['height']:
        return None
    p = np.array(g['pixels'], float).reshape(g['height'], g['width']) / 255
    t = np.zeros((BOX, BOX))
    y, x = FOOT - g['top'], PEN + g['left']
    if y < 0 or x < 0 or y + g['height'] > BOX or x + g['width'] > BOX:
        return None
    t[y:y + g['height'], x:x + g['width']] = p
    return t


def foot_row(code):             # where the foot line of the finer letter is in a cell
    return 17 - font_spacing.RAISE if LATIN(code) and not JAPANESE else 17


def in_cell(t, code):           # as the game has it (0x64da4 as changed by font_spacing): it raises what is below 0x80 only, no accents
    y = FOOT - (foot_row(code) if code < 0x80 else 17)
    return t[y:y + CELL, PEN:PEN + CELL]


def game_cell(t, code):
    """The 200 bytes the game keeps for this character."""
    n = np.rint(in_cell(t, code) * 15).astype(np.uint8)
    return (n[:, 0::2] | n[:, 1::2] << 4).tobytes()


def extent(t):                  # the edges of the ink, to a part of a pixel
    c, r = t.max(0) / t.max(), t.max(1) / t.max()
    xs, ys = np.where(c > .1)[0], np.where(r > .1)[0]
    return [xs[0] + 1 - c[xs[0]], xs[-1] + c[xs[-1]], ys[0] + 1 - r[ys[0]], ys[-1] + r[ys[-1]]]


def placing(q, b):              # edges (left, right, top, bottom) and the outline's box -> sx, sy, x, foot
    sx, sy = (q[1] - q[0]) / (b[2] - b[0]), (q[3] - q[2]) / (b[3] - b[1])
    return sx, sy, q[0] - b[0] * sx, q[3] + b[1] * sy


def coarse(picture, k):
    n = picture.shape[0] // k
    return picture.reshape(n, k, n, k).mean((1, 3)) / 255


def fit(r, code, t, bold=0.0):
    """The edges at which the outline comes nearest to the game's picture -> (edges, share that differs, box)."""
    b = r.box(code)
    if b is None or b[2] <= b[0] or b[3] <= b[1]:
        return None
    cost = lambda q: float(((coarse(r.draw(code, *placing(q, b), bold, BOX, FINE), FINE) - t) ** 2).sum())
    q = extent(t)
    best, step = cost(q), .4
    while step > .04:
        moved = False
        for i in range(4):
            for d in (step, -step):
                z = list(q)
                z[i] += d
                if z[1] - z[0] < .5 or z[3] - z[2] < .5:
                    continue
                c = cost(z)
                if c < best - 1e-6:
                    q, best, moved = z, c, True
        if not moved:
            step /= 2
    return q, best / float((t ** 2).sum()), b


def characters(program):
    """Plain letters, the symbols, kana and Greek of JIS rows 1 to 6, and every double-byte character in a
    run of valid text in the program (its data holds some runs that only look like text; they cost little)."""
    found = set(range(0x21, 0x7f)) | ACCENTED
    for row in range(1, 7):
        for col in range(1, 95):
            try:
                text = bytes((row + 0xa0, col + 0xa0)).decode('euc_jp')
                found.add(ord(text.encode('shift_jis').decode('cp932')))
            except (UnicodeDecodeError, UnicodeEncodeError):
                pass
    found.update(range(0xff61, 0xffa0))
    for m in re.finditer(rb'(?:[\x20-\x7e\n]|[\x81-\x9f\xe0-\xea][\x40-\x7e\x80-\xfc]){3,}\x00', program):
        try:
            found.update(ord(c) for c in m.group()[:-1].decode('cp932') if ord(c) > 0x7e)
        except UnicodeDecodeError:
            pass
    if JAPANESE:                # the scripts on the disc, as they were taken out for the translation
        for table in 'psp_program.csv', 'psp_translation.csv':
            with open(os.path.join(HERE, '..', 'text', table), encoding='utf-8-sig', newline='') as rows:
                found.update(ord(c) for row in csv.DictReader(rows) for c in row['jp'] if c > ' ')
    return sorted(c for c in found if c < 0x10000 and c != 0x3000)


def write_png(path, a):
    h, w = a.shape
    part = lambda tag, d: struct.pack('>I', len(d)) + tag + d + struct.pack('>I', zlib.crc32(tag + d))
    with open(path, 'wb') as out:
        out.write(b'\x89PNG\r\n\x1a\n' + part(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0)) +
                  part(b'IDAT', zlib.compress(b''.join(b'\0' + row.tobytes() for row in a))) + part(b'IEND', b''))


def main():
    if JAPANESE or SPANISH:
        sys.argv.remove('--japanese' if JAPANESE else '--spanish')
    if len(sys.argv) not in (4, 5):
        sys.exit(__doc__)
    f, program = pgf.PGF(sys.argv[1]), open(sys.argv[2], 'rb').read()
    tool = os.path.join(tempfile.mkdtemp(prefix='glyph_raster_'), 'glyph_raster')
    subprocess.run(['swiftc', '-O', os.path.join(HERE, 'glyph_raster.swift'), '-o', tool], check=True)
    workers = min(6, os.cpu_count() or 1)
    pool = [Raster(tool) for _ in range(workers)]
    spread = lambda work, items: [x for part in ThreadPoolExecutor(workers).map(
        lambda i: [(item, work(pool[i], item)) for item in items[i::workers]], range(workers)) for x in part]

    codes = characters(program)
    pictures = {c: game_picture(f, c) for c in codes}
    no_game = [c for c in codes if pictures[c] is None]
    codes = [c for c in codes if pictures[c] is not None]
    letters = [c for c in codes if c < 0x80]
    latin = [] if JAPANESE else [c for c in codes if LATIN(c)]

    # As heavy as the game's: the line drawn along the outline that gives the letters the same ink.
    plain = [c for c in letters if chr(c).isalnum()]
    ink = sum(pictures[c].sum() for c in plain)
    lo, hi = 0.0, 0.8
    fits = dict(spread(lambda r, c: fit(r, c, pictures[c]), plain))
    for _ in range(8):
        bold = (lo + hi) / 2
        got = sum(v for _, v in spread(lambda r, c: coarse(r.draw(c, *placing(fits[c][0], fits[c][2]), bold, BOX, FINE), FINE).sum(), plain))
        lo, hi = (bold, hi) if got < ink else (lo, bold)
    bold = lo if lo > 0.01 else 0.0
    print('outline %s, line along it %.3f pixels' % (FONT, bold))

    other = [c for c in codes if c not in latin]
    fits = dict(spread(lambda r, c: fit(r, c, pictures[c], bold), other))
    places, left_out = {}, []
    for c in other:
        if fits[c] is None or fits[c][1] > WORST:
            left_out.append(c)
            continue
        q, _, b = fits[c]
        places[c] = placing(q, b)

    metrics = {}
    for c, (left, up) in ({} if JAPANESE else SIGNS).items():
        sx, sy, x, foot = places[c]
        places[c] = sx, sy, x - left, foot - up
        metrics[c] = CELL, CELL * 64
    scale = EM / 1000
    for c in latin:
        x0, y0, x1, y1, advance = pool[0].box(c, LATIN_FONT)
        assert 0 <= PADDING + x0 * scale < PADDING + x1 * scale <= SHOWN, chr(c)
        tall = min(scale, (foot_row(c) - 0.1) / y1) if c in ACCENTED else scale
        assert 0 <= foot_row(c) - y1 * tall < foot_row(c) - y0 * tall <= SHOWN, chr(c)
        places[c] = (scale, tall, PEN + PADDING, FOOT)
        step = spanish_letters.STEPS[CELL][chr(c)] if c in ACCENTED else font_spacing.STEPS[CELL][c - font_spacing.FIRST]
        metrics[c] = (step, round((advance * scale + TRACKING) * 64))

    def made(r, c):
        out = []
        font, stroke = (LATIN_FONT, 0.0) if c in metrics and LATIN(c) else (FONT, bold)
        for k in SCALES:
            # Drawn at four times the size wanted and averaged, with the game's cell cut out of the working square.
            n = r.draw(c, *places[c], stroke, BOX, k * 4, font).astype(float).reshape(BOX * k, 4, BOX * k, 4).mean((1, 3))
            y = (FOOT - foot_row(c)) * k
            out.append(np.rint(n[y:y + CELL * k, PEN * k:(PEN + CELL) * k]).astype(np.uint8))
        return out
    drawn = dict(spread(made, sorted(places)))
    cut = [chr(c) for c in latin if c in drawn and (drawn[c][2][SHOWN * 4:].max() > 40 or drawn[c][2][:, SHOWN * 4:].max() > 40)]
    assert not cut, 'letters cut off at the bottom or right: %s' % cut

    entries, body, seen = [], b'', {}
    for c in sorted(places):
        h = cell_hash(game_cell(pictures[c], c))
        if h in seen:                                           # the same picture for two characters
            continue
        seen[h] = c
        spots = []
        for p in drawn[c]:
            z = zlib.compressobj(9, zlib.DEFLATED, -15)
            z = z.compress(p.tobytes()) + z.flush()
            spots += [len(body), len(z)]
            body += z
        entries.append((h, spots))
    entry = struct.Struct('<Q6I2H')
    start = 12 + entry.size * len(entries)
    blob = struct.pack('<4sII', b'EVH2', len(entries), start + len(body)) + b''.join(
        entry.pack(h, *(v + start * (i % 2 == 0) for i, v in enumerate(s)),
                    *metrics.get(seen[h], (0, 0))) for h, s in entries) + body
    os.makedirs(sys.argv[3], exist_ok=True)
    path = os.path.join(sys.argv[3], 'font.japanese.bin' if JAPANESE else 'font.spanish.bin' if SPANISH else 'font.bin')
    open(path + '.new', 'wb').write(blob)

    # Read back, and compare each letter, made coarse again, with the game's.
    worst = []
    for i, (h, _) in enumerate(entries):
        got = entry.unpack_from(blob, 12 + entry.size * i)
        assert got[0] == h and got[7:] == metrics.get(seen[h], (0, 0))
        for k, (at, size) in zip(SCALES, zip(got[1:7:2], got[2:7:2])):
            raw = np.frombuffer(zlib.decompress(blob[at:at + size], -15), np.uint8).reshape(CELL * k, CELL * k)
            assert (raw == drawn[seen[h]][SCALES.index(k)]).all()
        t = in_cell(pictures[seen[h]], seen[h])
        worst.append((float(((coarse(raw.astype(float), k) - t) ** 2).sum() / (t ** 2).sum()), chr(seen[h])))
    assert JAPANESE or metrics[ord('i')][1] < metrics[ord('n')][1] < metrics[ord('W')][1]
    os.replace(path + '.new', path)
    worst.sort(reverse=True)
    print('%s: %d letters, %d bytes; %d characters have no picture in the game\'s font; left to the game: %s' % (
        path, len(entries), len(blob), len(no_game), ''.join(map(chr, left_out)) or 'none'))
    mean = lambda v: sum(v) / max(1, len(v))
    print('differs from the game\'s picture: letters %.1f%%, the rest %.1f%%; most: %s' % (
        100 * mean([v for v, c in worst if c < '\x80']), 100 * mean([v for v, c in worst if c >= '\x80']),
        ' '.join('%s %.0f%%' % (c, 100 * v) for v, c in worst[:16])))

    if len(sys.argv) == 5:                                      # the game's above, the finer below, at four times
        k, across, rows = 4, 24, []
        doubtful = sorted((c for c in places if c in fits), key=lambda c: -fits[c][1])[:72]
        show = latin + [0x20] * (-len(latin) % across) + doubtful + [c for c in places if 0x3041 <= c <= 0x30f6][:96]
        pictures[0x20], places = np.zeros((BOX, BOX)), dict(places)
        blank = np.zeros((CELL * k, CELL * k), np.uint8)
        for i in range(0, len(show), across):
            part = show[i:i + across]
            pad = [blank] * (across - len(part))
            rows.append(np.hstack([np.kron(np.rint(in_cell(pictures[c], c) * 255).astype(np.uint8), np.ones((k, k), np.uint8)) for c in part] + pad))
            rows.append(np.hstack([drawn[c][SCALES.index(k)] if c in drawn else blank for c in part] + pad))
        write_png(sys.argv[4], np.vstack(rows))
        print('%s: letters, then the 72 others that differ most, then kana' % sys.argv[4])


if __name__ == '__main__':
    main()
