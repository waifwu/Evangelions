"""Build the pack of finer portraits for the browser port from the PS2 figures.

  <python with numpy> -I tools/build_hd_faces.py <PS2 disc> <pristine PSP disc> <output folder> <report csv> [fNN_MM ...]

(No numpy is installed for the system Python here; Blender's bundled Python has it:
/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13)

The PSP game is not changed. The port's renderer (psp-web-recomp/profile/host/hd_textures.cpp)
looks every texture the game binds up in the pack by a hash of its data and, on a hit, draws
from the pack's picture instead; texture coordinates stay in the game's own texels.

A PSP portrait archive face/fNN_MM.har holds the face (282 x 320) and a sheet (160 x 180) with
three mouths and three pairs of eyes; the sheet's table says where each lies on the sheet and,
in its last record, where mouths and eyes go on the face. The PS2 archive FACE/FNN_MM_1.HAR
holds the whole figure (384 x 672) and its own sheet (210 x 240) with the same kind of table.
Measured here for every archive (see the report): the PSP face is the top 471 rows or so of the
PS2 figure, made smaller by about 1.355 across and 1.469 down; and a PSP mouth or eye picture
is not the PS2 one made smaller but a piece cut from the smaller figure with that part laid on.

So the pack gets, for each archive:
  face   the PS2 figure's top rows as they are, with the measured mapping
  sheet  for each of the six parts, the same piece cut from the PS2 figure with the PS2 part
         laid on, at the face's density (moved by a fraction of a pixel, cubic)

Pack: index.bin = 'EVHD', count, then 48 bytes a picture (hash of the PSP texture data, its
length, GE format, buffer width, offset and size in pictures.pak, width, height, sum of the
bytes, kx, ky, ox, oy); pictures.pak = raw DEFLATE of RGBA rows, one after another.
"""
import csv, os, struct, sys, zlib
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'))
import hgpt, nge, psp_hgpt

U = 'PSP_GAME/USRDIR'
MASK = (1 << 64) - 1
ACCEPT = 4.0        # mean difference (0..255) above which a pair is not taken as the same picture
# Toji in the plugsuit of Unit-03: the PSP's suit is blue-grey with a bright blue front, the PS2's dark teal with a navy one.
# The rest is alike, so the pair stays below ACCEPT.  tools/build_hd_art.py enlarges the PSP's own pictures instead.
RECOLOURED = {'f13_10', 'f13_11', 'f16_10'}


def ge_hash(data):
    """The port's texture hash (hd_textures.cpp, hash_data)."""
    n = len(data)
    h = 0x9E3779B97F4A7C15 ^ n
    for (w,) in struct.iter_unpack('<Q', data[:n - n % 8]):
        h = ((h ^ w) * 0xFF51AFD7ED558CCD) & MASK
        h ^= h >> 32
    for b in data[n - n % 8:]:
        h = ((h ^ b) * 0x100000001B3) & MASK
    return h


def stored(u):
    """(GE format, buffer width, texture data as the game hands it to the GE) of a PSP picture."""
    q = struct.unpack_from('<H', u, 4)[0]
    assert u[q:q + 2] == b'pp' and u[q + 16:q + 19] == b'ppd'
    code = struct.unpack_from('<H', u, q + 2)[0]
    tw, th = struct.unpack_from('<HH', u, q + 28)
    if code == 0x13:
        return 5, tw, u[q + 48:q + 48 + tw * th]
    if code == 0x14:                                       # rows are filled up to 16 bytes, 32 pixels, and the game (0x1bbc) gives the GE that width
        row = (tw // 2 + 15) // 16 * 16
        return 4, row * 2, u[q + 48:q + 48 + row * th]
    return 3, tw, u[q + 48:q + 48 + tw * th * 4]


def area(n_out, lo, hi, n_in):
    """Weights (n_out x n_in): output i is the mean of the input over [lo + i * step, lo + (i + 1) * step)."""
    w = np.zeros((n_out, n_in))
    step = (hi - lo) / n_out
    for i in range(n_out):
        a, b = lo + i * step, lo + (i + 1) * step
        for j in range(max(0, int(np.floor(a))), min(n_in, int(np.ceil(b)))):
            w[i, j] = max(0.0, min(b, j + 1) - max(a, j))
        s = w[i].sum()
        if s:
            w[i] /= s
    return w


def premul(a):
    b = a.astype(float)
    b[..., :3] *= b[..., 3:4] / 255.0
    return b


def shrink(q, shape, x0, x1, y0, y1):
    wy, wx = area(shape[0], y0, y1, q.shape[0]), area(shape[1], x0, x1, q.shape[1])
    return np.stack([wy @ q[..., c] @ wx.T for c in range(q.shape[2])], axis=2)


def fit(p, q, start=None):
    """Where the PSP face p lies on the PS2 figure q: (x0, x1, y0, y1, mean difference).
    'start' is a first guess (x0, x1, y0, y1); the usual place if left out."""
    lum = lambda a: np.stack([a[..., :3].mean(axis=2), a[..., 3]], axis=2)
    p2, q2 = lum(p), lum(q)
    cur = list(start) if start else [1.0, 383.0, 1.0, 471.0]
    err = lambda t: np.abs(shrink(q2, p2.shape, *t) - p2).mean()
    e = err(cur)
    for step in (2.0, 1.0, 0.25):
        for _ in range(16):
            moved = False
            for k in range(4):
                for d in (-step, step):
                    t = list(cur)
                    t[k] += d
                    if t[0] < -4 or t[1] > q.shape[1] + 4 or t[2] < -4 or t[3] > q.shape[0]:
                        continue
                    e2 = err(t)
                    if e2 < e - 1e-6:
                        cur, e, moved = t, e2, True
            if not moved:
                break
    return cur + [float(np.abs(shrink(q, p.shape, *cur) - p).mean())]


def cubic(t):
    """Catmull-Rom weights for the four samples around a position t in [0, 1) past the second."""
    return np.array([(-t ** 3 + 2 * t ** 2 - t) / 2, (3 * t ** 3 - 5 * t ** 2 + 2) / 2,
                     (-3 * t ** 3 + 4 * t ** 2 + t) / 2, (t ** 3 - t ** 2) / 2])


def sample(img, xs, ys):
    """img (premultiplied float, H x W x 4) at pixel-centre positions xs (across) and ys (down), cubic."""
    def axis(pos, n):
        base = np.floor(pos).astype(int)
        w = np.stack([cubic(t) for t in pos - base])              # len x 4
        idx = np.clip(base[:, None] + np.arange(-1, 3)[None, :], 0, n - 1)
        return idx, w
    ix, wx = axis(np.asarray(xs, float), img.shape[1])
    iy, wy = axis(np.asarray(ys, float), img.shape[0])
    rows = (img[iy] * wy[:, :, None, None]).sum(axis=1)           # len(ys) x W x 4
    return (rows[:, ix] * wx[None, :, :, None]).sum(axis=2)       # len(ys) x len(xs) x 4


def unpremul(a):
    out = np.zeros(a.shape, np.uint8)
    alpha = np.clip(a[..., 3], 0, 255)
    safe = np.where(alpha > 0, alpha, 1.0)
    out[..., :3] = np.clip(np.rint(a[..., :3] * 255.0 / safe[..., None]), 0, 255)
    out[..., 3] = np.rint(alpha)
    return out


def bleed(img, rounds=3):
    """Give see-through pixels next to the picture its colour (alpha stays 0), so that smoothing
    at the outline does not mix in black."""
    img = img.copy()
    known = img[..., 3] > 0
    for _ in range(rounds):
        acc = np.zeros(img.shape[:2] + (3,))
        n = np.zeros(img.shape[:2])
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(known, (dy, dx), (0, 1))
            c = np.roll(img[..., :3], (dy, dx), (0, 1)).astype(float)
            if dy == 1: k[0] = False
            if dy == -1: k[-1] = False
            if dx == 1: k[:, 0] = False
            if dx == -1: k[:, -1] = False
            acc += c * k[..., None]
            n += k
        fill = ~known & (n > 0)
        img[fill, :3] = np.rint(acc[fill] / n[fill][:, None])
        known = known | fill
    img[~known, :3] = 0
    return img


def soften(img):
    """A figure whose outline is hard (alpha only 0 or 255) gets a one-pixel soft edge, so that the
    outline does not show steps when the picture is drawn larger. Call after bleed()."""
    a = img[..., 3].astype(float)
    if np.count_nonzero((a > 0) & (a < 255)) > a.size // 500:
        return img
    pad = np.pad(a, 1, mode='edge')
    rows = (pad[:-2] + 2 * pad[1:-1] + pad[2:]) / 4
    img = img.copy()
    img[..., 3] = np.rint((rows[:, :-2] + 2 * rows[:, 1:-1] + rows[:, 2:]) / 4)
    return img


def build(args):
    name, ps2, psp, start = args
    src_path = os.path.join(ps2, 'FACE', name.upper() + '_1.HAR')
    if not os.path.exists(src_path):
        return name, 'no PS2 archive of this name', None
    if name in RECOLOURED:
        return name, 'the PSP has other colours', None
    old = nge.har_read(open(os.path.join(psp, U, 'face', name + '.har'), 'rb').read())
    src = nge.har_read(open(src_path, 'rb').read())
    if len(old['entries']) != 2 or len(src['entries']) != 2:
        return name, 'not two pictures (PSP %d, PS2 %d)' % (len(old['entries']), len(src['entries'])), None
    pu = [nge.unpack(e[2]) for e in old['entries']]
    qu = [nge.unpack(e[2]) for e in src['entries']]
    pf, ps = (psp_hgpt.decode(u) for u in pu)
    qf, qs = (hgpt.decode(u) for u in qu)
    if pf is None or ps is None or qf is None or qs is None:
        return name, 'a picture could not be read', None
    if (pf['w'], pf['h']) != (282, 320) or (qf['w'], qf['h']) != (384, 672):
        return name, 'face is %d x %d on the PSP, %d x %d on the PS2' % (pf['w'], pf['h'], qf['w'], qf['h']), None
    arr = lambda d: np.frombuffer(d['rgba'], np.uint8).reshape(d['h'], d['w'], 4)
    pfa, psa, qfa, qsa = arr(pf), arr(ps), arr(qf), arr(qs)
    x0, x1, y0, y1, e = fit(premul(pfa), premul(qfa))
    if e > ACCEPT and start:
        x0, x1, y0, y1, e = fit(premul(pfa), premul(qfa), start)
    if e > ACCEPT:
        return name, 'the faces differ (mean difference %.1f)' % e, None
    kx, ky = (x1 - x0) / 282.0, (y1 - y0) / 320.0
    out = []
    rows = min(672, int(np.ceil(y1)) + 2)
    # (Where the PSP face reaches a pixel or two past the PS2 figure's side, the renderer repeats
    # the figure's last column, which is see-through.)
    out.append((pu[0], soften(bleed(qfa[:rows])), kx, ky, x0, y0))
    note = ''
    pt = ps['parts']
    q, flag, n = struct.unpack_from('<HHH', qu[1], 4)
    qt = [struct.unpack_from('<4H', qu[1], 28 + 8 * i) for i in range(n)] if flag == 1 else []
    if len(pt) == 7 and len(qt) == 8 and qt[0] == (0, 0, qs['w'], qs['h']):
        qt = qt[1:]
        w_out, h_out = int(np.ceil(ps['w'] * kx)) + 2, int(np.ceil(ps['h'] * ky)) + 2
        sheet = np.zeros((h_out, w_out, 4), np.uint8)
        worst = 0.0
        order = []
        for k in range(6):
            x, y, w, h = pt[k]
            fx, fy = pt[6][:2] if k < 3 else pt[6][2:]
            FX, FY = qt[6][:2] if k < 3 else qt[6][2:]
            # The three frames of a kind are not always in the same order on the two discs:
            # take the PS2 frame this PSP part shows.
            best = None
            for j in (range(3) if k < 3 else range(3, 6)):
                X, Y, W, H = qt[j]
                c = qfa.copy()
                hh, ww = min(H, 672 - FY), min(W, 384 - FX)
                c[FY:FY + hh, FX:FX + ww] = qsa[Y:Y + hh, X:X + ww]
                c = premul(c)
                d = float(np.abs(shrink(c, (h, w), x0 + fx * kx, x0 + (fx + w) * kx, y0 + fy * ky, y0 + (fy + h) * ky)
                                 - premul(psa[y:y + h, x:x + w])).mean())
                if best is None or d < best[0]:
                    best = (d, j, c)
            worst = max(worst, best[0])
            order.append(best[1])
            comp = best[2]
            # sheet pixel (m, n), centre (m + .5, n + .5), is PSP sheet point ((m + .5) / kx, (n + .5) / ky),
            # which is face point (.. - x + fx, .. - y + fy), which is PS2 point x0 + that * kx.
            m0, m1 = max(0, int(np.floor(x * kx)) - 1), min(w_out, int(np.ceil((x + w) * kx)) + 1)
            n0, n1 = max(0, int(np.floor(y * ky)) - 1), min(h_out, int(np.ceil((y + h) * ky)) + 1)
            xs = np.arange(m0, m1) + 0.5 + (fx - x) * kx + x0 - 0.5
            ys = np.arange(n0, n1) + 0.5 + (fy - y) * ky + y0 - 0.5
            sheet[n0:n1, m0:m1] = unpremul(sample(comp, xs, ys))
        if worst > 2 * ACCEPT:
            note = 'sheet left as it is: a part differs (mean difference %.1f)' % worst
        else:
            out.append((pu[1], sheet, kx, ky, 0.0, 0.0))
            note = 'parts differ by at most %.1f' % worst + ('' if order == list(range(6)) else '; PS2 frames used: %s' % ' '.join(map(str, order)))
    else:
        note = 'sheet left as it is: %d PSP parts, %d PS2 records' % (len(pt), len(qt))
    packed = []
    for u, img, kx_, ky_, ox, oy in out:
        fmt, bufw, data = stored(u)
        raw = np.ascontiguousarray(img).tobytes()
        c = zlib.compressobj(9, zlib.DEFLATED, -15)
        packed.append((ge_hash(data), len(data), fmt, bufw, c.compress(raw) + c.flush(), img.shape[1], img.shape[0],
                       sum(raw) & 0xffffffff, kx_, ky_, ox, oy))
    return name, '', (packed, (x0, x1, y0, y1, e, kx, ky, rows, note))


def main():
    ps2, psp, out, report = sys.argv[1:5]
    only = set(sys.argv[5:])
    names = sorted(f[:-4] for f in os.listdir(os.path.join(psp, U, 'face')) if f.endswith('.har'))
    start = {}
    pairs = os.path.join(os.path.dirname(report), 'picture_pairs.csv')
    if os.path.exists(pairs):                      # where an earlier pairing by content found the face
        for r in csv.DictReader(open(pairs, encoding='utf-8')):
            if r['psp_key'].startswith('face/') and r['psp_key'].endswith('|0') and r['ps2_rect'] and r['psp_rect'] == '0 0 282 320':
                x, y, w, h = map(float, r['ps2_rect'].split())
                start[r['psp_key'][5:].split('.har')[0]] = (x, x + w, y, y + h)
    jobs = [(n, ps2, psp, start.get(n)) for n in names if not only or n in only]
    with Pool(min(8, os.cpu_count() or 1)) as pool:
        results = pool.map(build, jobs, chunksize=4)
    os.makedirs(out, exist_ok=True)
    index, rows, seen = [], [], {}
    with open(os.path.join(out, 'pictures.pak'), 'wb') as pak:
        for name, why, got in results:
            if got is None:
                rows.append((name, 'left as it is', why) + ('',) * 9)
                continue
            packed, (x0, x1, y0, y1, e, kx, ky, n_rows, note) = got
            for h, length, fmt, bufw, data, w, hgt, check, kx_, ky_, ox, oy in packed:
                if h in seen:
                    continue                      # the same PSP picture again: one replacement serves both
                seen[h] = name
                index.append(struct.pack('<QIHHIIHHI4f', h, length, fmt, bufw, pak.tell(), len(data), w, hgt, check, kx_, ky_, ox, oy))
                pak.write(data)
            rows.append((name, 'face and sheet' if len(packed) == 2 else 'face only', note, '%.2f' % x0, '%.2f' % x1, '%.2f' % y0,
                         '%.2f' % y1, '%.2f' % e, '%.4f' % kx, '%.4f' % ky, n_rows, len(packed)))
    with open(os.path.join(out, 'index.bin'), 'wb') as f:
        f.write(b'EVHD' + struct.pack('<I', len(index)) + b''.join(index))
    os.makedirs(os.path.dirname(report), exist_ok=True)
    with open(report, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(('archive', 'result', 'note', 'PS2 x0', 'PS2 x1', 'PS2 y0', 'PS2 y1', 'face difference', 'kx', 'ky', 'PS2 rows used', 'pictures'))
        w.writerows(rows)
    import collections
    print(collections.Counter(r[1] for r in rows), len(index), 'pictures,', os.path.getsize(os.path.join(out, 'pictures.pak')), 'bytes')
    for why, n in collections.Counter(r[2].split(' (')[0] for r in rows if r[1] == 'left as it is').most_common(10):
        print('   ', n, why)


if __name__ == '__main__':
    main()
