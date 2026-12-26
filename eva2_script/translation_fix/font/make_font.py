#!/usr/bin/env python3
"""Give the game's two fonts clearer Latin letters.

usage: make_font.py build <font file> <english disc files> <work folder> [font file for the small font]
       make_font.py apply <work folder> <extracted disc folder> [disc image]
       make_font.py undo  <work folder> <extracted disc folder> [disc image]

The game keeps its fonts in SYS/MINCHO.HFT (22 x 22 pixels a character, used for dialogue and
menus) and SYS/GOTHIC.HFT (16 x 16, used on the save screens). Both are Japanese fonts: every
character, Latin letters too, is stored as a full-width cell. The game draws a one-byte character
by squeezing its cell to half the width, which turns the letters' thin strokes into faint
half-pixel lines with wide gaps between them.

build draws the characters 0x21 to 0x7E of <font file> (a monospaced font works best, because the
game gives every character the same room) so that they come out right after that squeeze: each
letter fills the cell from side to side at twice its final width, with the same baseline and
capital height as the letters it replaces. Only those 94 glyphs change; kana, kanji and the
full-width letters and digits stay as they are, and so does the size of both files. The small font can be
given a heavier weight of its own, which reads better at that size. It writes
the new files to <work folder>/new and pictures of the new letters next to them. It needs the
Swift compiler that comes with Xcode's command line tools, for glyphs.swift.

The files in new/ were made from JetBrains Mono, SemiBold for the large font and Bold for the
small one (SIL Open Font License 1.1, which allows this), the copies that come with Android Studio:

  make_font.py build <fonts>/JetBrainsMono-SemiBold.ttf <english disc files> . <fonts>/JetBrainsMono-Bold.ttf

apply copies the new files into an extracted disc folder (the kind scripts/vdisc.py makes) and, if
given, writes the same bytes into the disc image. The files it replaces are kept in
<work folder>/original, and undo puts them back. Neither depends on what else was changed in the
folder before or after.
"""
import hashlib, math, os, re, shutil, struct, subprocess, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import hft
from fix_english import layout, image_md5

SS = 8                                                   # samples a pixel when drawing
# cell, em width (so that the font's 0.6 em advance is the whole cell), em height (x-height and
# capitals on whole rows), rows above the baseline, how many rows deep the font's descenders are
# at that size and the rows they are pressed into.
# The save screens draw the small font at half height as well as half width, which blurs every
# row into its neighbours: a stroke one row thick nearly vanishes there (a capital E read as C).
# So its letters are made as tall as the cell allows, which makes their bars two rows thick,
# and the baseline sits a row higher so that the descenders stay on rows that screen shows.
SIZES = {'MINCHO.HFT': dict(cell=22, em_x=22 / 0.6, em_y=21.8, base=18, below=4, room=4),
         'GOTHIC.HFT': dict(cell=16, em_x=16 / 0.6, em_y=16.44, base=13, below=3.5, room=2)}


def file_md5(path):
    return hashlib.md5(open(path, 'rb').read()).hexdigest()


def png(path, w, h, px):
    raw = b''.join(b'\0' + bytes(px[y * w:(y + 1) * w]) for y in range(h))
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def cover(cell, w, h, dx, base, below, room):
    """Share of each pixel that is inked, the drawing moved dx samples to the right and its part
    below the baseline pressed from <below> rows into <room>."""
    out = []
    for y in range(h):
        if y < base:
            a, z = y * SS, (y + 1) * SS
        else:
            a, z = base * SS + int((y - base) * below * SS / room), base * SS + int((y + 1 - base) * below * SS / room)
        rows = cell[a:z]
        line = []
        for x in range(w):
            lo, hi = max(x * SS - dx, 0), min((x + 1) * SS - dx, w * SS)
            line.append(sum(sum(r[lo:hi]) for r in rows) / (255 * SS * len(rows)) if hi > lo and rows else 0)
        out.append(line)
    return out


def fit(cell, w, h, base, below, room):
    """Cut the grey drawing down to black and white. Of the sideways shifts under one screen pixel,
    take the one that leaves the fewest half-covered pixels and the fewest edges that fall inside
    a screen pixel (a pair of columns), so stems come out even and sharp."""
    best = None
    for dx in range(-SS + 1, SS + 1):
        c = cover(cell, w, h, dx, base, below, room)
        soft = sum(min(v, 1 - v) for r in c for v in r)
        soft += 0.35 * sum(abs((r[x] >= 0.5) - (r[x + 1] >= 0.5)) for r in c for x in range(0, w - 1, 2))
        soft += 0.02 * abs(dx)
        if best is None or soft < best[0]:
            best = (soft, c)
    return [[1 if v >= 0.5 else 0 for v in r] for r in best[1]]


def sheet(path, glyphs, per=32, scale=3):
    h, w = len(glyphs[0]), len(glyphs[0][0])
    rows = (len(glyphs) + per - 1) // per
    W, H = per * (w + 1) * scale, rows * (h + 1) * scale
    px = bytearray(b'\x30' * (W * H))
    for i, g in enumerate(glyphs):
        cx, cy = (i % per) * (w + 1) * scale, (i // per) * (h + 1) * scale
        for y in range(h):
            for x in range(w):
                for dy in range(scale):
                    o = (cy + y * scale + dy) * W + cx + x * scale
                    px[o:o + scale] = bytes([255 if g[y][x] else 0]) * scale
    png(path, W, H, px)


def sample(path, fonts, lines, zoom=3):
    """The lines as the game shows them, once per font: cells squeezed to half width, then the
    picture widened to 4:3 as on screen."""
    blocks = []
    for glyphs in fonts:
        h, half = len(glyphs[0]), len(glyphs[0][0]) // 2
        fb = [[0.0] * (max(map(len, lines)) * half + 8) for _ in range(len(lines) * (h + 4) + 6)]
        for li, text in enumerate(lines):
            for ci, ch in enumerate(text):
                g = glyphs[ord(ch) - 0x20]
                for y in range(h):
                    for x in range(half):
                        fb[4 + li * (h + 4) + y][4 + ci * half + x] = (g[y][2 * x] + g[y][2 * x + 1]) / 2
        blocks.append(fb)
    W = max(len(b[0]) for b in blocks)
    rows = [r + [0.0] * (W - len(r)) for b in blocks for r in b + [[0.4] * len(b[0])]]
    H, sx, sy = len(rows), 1.25 * zoom, 480 / 448 * zoom
    OW, OH = int(W * sx), int(H * sy)
    px = bytearray(OW * OH)
    for oy in range(OH):
        fy = min(H - 1.001, max(0, (oy + 0.5) / sy - 0.5)); y0 = int(fy); ty = fy - y0
        ra, rb = rows[y0], rows[y0 + 1]
        for ox in range(OW):
            fx = min(W - 1.001, max(0, (ox + 0.5) / sx - 0.5)); x0 = int(fx); tx = fx - x0
            v = (ra[x0] * (1 - tx) + ra[x0 + 1] * tx) * (1 - ty) + (rb[x0] * (1 - tx) + rb[x0 + 1] * tx) * ty
            px[oy * OW + ox] = int(20 + 200 * v)
    png(path, OW, OH, px)


def build(FONT, DISC, WORK, SMALL=None):
    os.makedirs(os.path.join(WORK, 'build'), exist_ok=True)
    os.makedirs(os.path.join(WORK, 'new', 'SYS'), exist_ok=True)
    tool = os.path.join(WORK, 'build', 'glyphs')
    src = os.path.join(HERE, 'glyphs.swift')
    if not os.path.exists(tool) or os.path.getmtime(tool) < os.path.getmtime(src):
        subprocess.run(['swiftc', '-O', src, '-o', tool], check=True)
    for name, s in SIZES.items():
        old = hft.read(os.path.join(DISC, 'SYS', name))
        c = s['cell']
        assert (old['w'], old['h']) == (c, c), name
        raw = os.path.join(WORK, 'build', name + '.raw')
        tall = s['base'] + math.ceil(s['below'])
        note = subprocess.run([tool, SMALL if SMALL and name == 'GOTHIC.HFT' else FONT, str(c), str(tall), repr(s['em_x']), repr(s['em_y']), str(s['base']), str(SS), raw],
                              check=True, capture_output=True, text=True).stdout.strip().split('\n')[-1]
        b = open(raw, 'rb').read()
        W, H = c * SS, tall * SS
        assert len(b) == 94 * W * H
        new = [fit([b[g * W * H + y * W: g * W * H + (y + 1) * W] for y in range(H)], c, c, s['base'], s['below'], s['room'])
               for g in range(94)]
        before = old['glyphs'][:95]
        old['glyphs'][1:95] = new
        out = os.path.join(WORK, 'new', 'SYS', name)
        hft.write(out, old)
        assert os.path.getsize(out) == os.path.getsize(os.path.join(DISC, 'SYS', name))
        sheet(os.path.join(WORK, name[:-4].lower() + '_letters.png'), old['glyphs'][:95], 32, 3 if c > 16 else 4)
        sample(os.path.join(WORK, name[:-4].lower() + '_before_after.png'), [before, old['glyphs'][:95]],
               ["I'll do it. I will pilot it!", 'Sync rate 41.3%, A.T. Field OK?', '(Wait...) The quick brown fox, jumps'])
        print(f'{name}: 94 glyphs redrawn; {note}')


def swap(WORK, DISC, IMAGE, undo):
    names = sorted(SIZES)
    src = 'original' if undo else 'new'
    _, pieces = layout(DISC)
    state = set()
    for name in names:
        live = file_md5(os.path.join(DISC, 'files', 'SYS', name))
        new = file_md5(os.path.join(WORK, 'new', 'SYS', name))
        keep = os.path.join(WORK, 'original', 'SYS', name)
        if not undo and live != new and not os.path.exists(keep):
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            shutil.copyfile(os.path.join(DISC, 'files', 'SYS', name), keep)
        old = file_md5(keep)
        assert live in (old, new), name + ' in the folder is neither the kept original nor the new font'
        state.add(live == (old if undo else new))
        assert os.path.getsize(os.path.join(WORK, src, 'SYS', name)) == pieces['files/SYS/' + name][1]
    if state == {True}:
        sys.exit('nothing to do: the folder already holds these files')
    if IMAGE:
        stated = re.search(r'(?m)^md5 (\w+)$', open(os.path.join(DISC, 'layout.txt')).read()).group(1)
        assert file_md5(IMAGE) == stated, IMAGE + ' is not the image this folder stands for'
        with open(IMAGE, 'r+b') as image:
            for name in names:
                image.seek(pieces['files/SYS/' + name][0])
                image.write(open(os.path.join(WORK, src, 'SYS', name), 'rb').read())
    for name in names:
        tmp = os.path.join(DISC, 'files', 'SYS', name) + '.new'
        shutil.copyfile(os.path.join(WORK, src, 'SYS', name), tmp)
        os.replace(tmp, os.path.join(DISC, 'files', 'SYS', name))
    digest = image_md5(DISC)
    path = os.path.join(DISC, 'layout.txt')
    text = re.sub(r'(?m)^md5 \w+$', 'md5 ' + digest, open(path).read())
    open(path, 'w').write(text)
    print(f'{len(names)} font files {"put back" if undo else "replaced"} in {DISC}; the image it stands for now has md5 {digest}')
    if IMAGE:
        got = file_md5(IMAGE)
        print(f'{IMAGE}: md5 {got}', '(the same image)' if got == digest else '(DIFFERENT from the folder)')


if __name__ == '__main__':
    if len(sys.argv) in (5, 6) and sys.argv[1] == 'build':
        build(*sys.argv[2:])
    elif len(sys.argv) in (4, 5) and sys.argv[1] in ('apply', 'undo'):
        swap(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) == 5 else None, sys.argv[1] == 'undo')
    else:
        sys.exit(__doc__)
