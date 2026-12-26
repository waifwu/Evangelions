"""Pair the pictures of the PSP disc with those of the PS2 disc and say how alike each pair looks.

  python3 -I pair_pictures.py [PSP USRDIR] [PS2 root] [out.csv] [only PSP paths starting with this]

Writes build/report/picture_pairs.csv, one line per PSP picture. Reads both discs, changes nothing.

How a PS2 partner is looked for, in this order:
  archive+name   same member name (without its ending) in the archive of the same name
                 (PS2 folder BTLDEMO is the PSP's btdemo); loose files pair by their path
  name           same member name anywhere on the PS2 disc
  look           the PS2 archive of the same name has no member names at all (its oldest archive
                 kind): the picture in it that looks most alike, kept only if it looks the same
With several candidates all are scored and the best one kept; 'candidates' says how many there were
and 'runner_up' the similarity of the best one that is not a plain copy of the winner (several PS2
pictures share a name: the expressions of one face, the same wall in other colours). A runner-up
within 0.01 of the winner means the choice between the two is not safe.

Names on the PS2 disc: its newer archives keep the member names not in the entries but in a table
in front of them (the entries hold blanks); that table is read here. Its oldest kind has none.

How alike: both pictures are laid over mid grey and reduced to 16 x 16 cells of mean colour.
  similarity   correlation of the two sets of cells, 1.0 = same picture (if a picture is one flat
               colour the correlation means nothing and 1 - difference/64 is used instead)
  difference   mean difference of the cells, 0..255
  verdict      'same' / 'similar' / 'different', from both numbers (limits in VERDICT below).
               'similar' is mostly the same scene with its colours or framing changed.
  alpha        'over black' if the pair only looks alike with both laid over black instead of
               grey (a PS2 picture with a clear background against a PSP one painted black there)
The PSP picture need not show the whole PS2 picture (a face cut from a full figure, a 4:3 picture
recomposed for 16:9). So for the larger pictures a straight-line fit is made for x and for y on
their own -- PS2 pixel = scale * PSP pixel + offset -- by sliding the brightness profile of the PSP
rows (columns) along that of the PS2 picture. The fit is kept only where it is clearly better than
laying the whole over the whole:  ps2_rect is the part of the PS2 picture that the PSP part
psp_rect shows (x0 y0 x1 y1). Fits of the same kind of picture scatter by about 3 pixels.
scale_x / scale_y are PS2 pixels per PSP pixel over that part: above 1 the PS2 picture is finer.
  resolution   'ps2 finer' if the PS2 picture has at least 1.2 times the pixels over the part shown
               (and is not coarser in either direction), 'ps2 coarser' the other way round,
               'about equal' in between, 'mixed' if finer one way and coarser the other.
ps2_key is '<archive>|<member name>|<index>' with the name as read here; scripts that list the PS2
disc without the name table (tools/picture_catalog.py) show a blank or garbage there, so join on
archive and index.
"""
import collections, csv, os, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'))
import hgpt, nge, psp_hgpt

PSP = '/tmp/scratchpad/ac/PSP_GAME/USRDIR'
PS2 = '/tmp/scratchpad/ps2'
OUT = os.path.join(HERE, '..', 'build', 'report', 'picture_pairs.csv')
N = 16                                                   # cells each way
GREY = 128
FOLDER = {'btldemo': 'btdemo'}                           # PS2 folder -> PSP folder
MOST = 80                                                # candidates scored at most


def verdict(sim, diff):
    """VERDICT: limits chosen from the spread of the scores and by looking at pairs near them."""
    if sim >= 0.90 and diff <= 16:
        return 'same'
    if sim >= 0.75 and diff <= 28:
        return 'similar'
    return 'different'


RANK = {'same': 2, 'similar': 1, 'different': 0}
stem = lambda name: name.lower().replace(' ', '').split('.')[0]


# ---------------------------------------------------------------- pixels to planes
def planes_indexed(index, pal):
    """An indexed PSP picture -> (planes, colours used, planes over black or None).
    planes: r, g, b bytes, one per pixel, the picture laid over grey; the second set, laid over
    black, is only made if the picture has transparency."""
    t = [bytearray(256) for _ in range(3)]
    raw = [bytearray(256) for _ in range(3)]
    used = set(index)
    clear = False
    for i in range(len(pal) // 4):
        a = min(255, pal[4 * i + 3] * 2)
        clear = clear or (i in used and a < 250)
        for k in range(3):
            t[k][i] = (pal[4 * i + k] * a + GREY * (255 - a)) // 255
            raw[k][i] = pal[4 * i + k] * a // 255
    return ([index.translate(bytes(x)) for x in t], len(set(pal[4 * i:4 * i + 4] for i in used)),
            [index.translate(bytes(x)) for x in raw] if clear else None)


def planes_rgba(rgba):
    """The same from r g b a bytes (alpha 0..255)."""
    a = rgba[3::4]
    raw = [rgba[0::4], rgba[1::4], rgba[2::4]]
    if a.count(255) == len(a):
        n = len(set(zip(*raw))) if len(a) <= 70000 else len(set(zip(raw[0][::7], raw[1][::7], raw[2][::7])))
        return raw, n, None
    chunks = [rgba[i:i + 4] for i in range(0, len(rgba), 4)]
    uniq = set(chunks)
    out, black = [], []
    for k in range(3):
        t = {c: (c[k] * c[3] + GREY * (255 - c[3])) // 255 for c in uniq}
        out.append(bytes(map(t.__getitem__, chunks)))
        t = {c: c[k] * c[3] // 255 for c in uniq}
        black.append(bytes(map(t.__getitem__, chunks)))
    return out, len(uniq), black


def cells(px, w, h, x0=0, y0=0, x1=None, y1=None, n=N):
    """Mean colour of n x n cells of the part x0..x1, y0..y1: 3 * n * n numbers, 0..255."""
    x1, y1 = w if x1 is None else x1, h if y1 is None else y1
    xs = [x0 + (x1 - x0) * i // n for i in range(n + 1)]
    ys = [y0 + (y1 - y0) * i // n for i in range(n + 1)]
    out = []
    for p in px:
        for j in range(n):
            ya, yb = ys[j], max(ys[j] + 1, ys[j + 1])
            if yb - ya == 1:
                row = p[ya * w:ya * w + w]
                col = list(row)
            else:                                        # add the rows up as big numbers, 4 bytes a pixel
                total = 0
                for y in range(ya, yb):
                    wide = bytearray(4 * w)
                    wide[0::4] = p[y * w:y * w + w]
                    total += int.from_bytes(wide, 'little')
                col = struct.unpack('<%dI' % w, total.to_bytes(4 * w, 'little'))
            for i in range(n):
                xa, xb = xs[i], max(xs[i] + 1, xs[i + 1])
                out.append(sum(col[xa:xb]) / ((xb - xa) * (yb - ya)))
    return out


def alike(a, b):
    """-> (similarity, difference) of two sets of cells."""
    n = len(a)
    diff = sum(map(abs, map(float.__sub__, a, b))) / n
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a) / n
    vb = sum((x - mb) ** 2 for x in b) / n
    if va < 9 or vb < 9:
        return max(0.0, 1 - diff / 64), diff
    cov = sum((x - ma) * (y - mb) for x, y in zip(a, b)) / n
    return cov / (va * vb) ** 0.5, diff


def luminance(px):
    """One plane to fit with: here simply green, the plane that carries most of the brightness."""
    return px[1]


def rows(p, w, h, xa, xb):
    return [sum(p[y * w + xa:y * w + xb]) / (xb - xa) for y in range(h)]


def cols(p, w, h, ya, yb):
    return [sum(p[ya * w + x:yb * w:w]) / (yb - ya) for x in range(w)]


def fit(P, R, samples=24):
    """PS2 position = a * PSP position + b, from two brightness profiles. -> (error, a, b, share covered)
    The error is 1 - correlation, so that a picture made lighter or darker still fits. The fit is only
    kept where it is clearly better than laying the whole over the whole."""
    n1, n2 = len(P), len(R)
    k = max(1, n1 // samples)
    m = n1 // k
    pv = [sum(P[s * k:(s + 1) * k]) / k for s in range(m)]
    C = [0.0]
    for v in R:
        C.append(C[-1] + v)
    need = max(2, int(m * 0.6))

    def err(a, b):                                       # 1 - correlation of the two profiles where they overlap
        xs, ys, ak = [], [], a * k
        for s in range(m):
            lo = int(a * s * k + b + 0.5)
            hi = int(a * s * k + b + ak + 0.5)
            if hi <= lo:
                hi = lo + 1
            if lo < 0 or hi > n2:
                continue
            xs.append(pv[s])
            ys.append((C[hi] - C[lo]) / (hi - lo))
        cnt = len(xs)
        if cnt < need:
            return None
        mx, my = sum(xs) / cnt, sum(ys) / cnt
        vx = sum((x - mx) ** 2 for x in xs)
        vy = sum((y - my) ** 2 for y in ys)
        if vx < cnt * 4 or vy < cnt * 4:                 # a flat stretch says nothing about position
            return None
        cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        return 1 - cov / (vx * vy) ** 0.5 + 0.3 * (1 - cnt / m)

    a0 = n2 / n1
    step = max(1.0, n2 / 48)
    found = []
    for j in range(-15, 6):
        a = a0 * 1.05 ** j
        b = -0.4 * a * n1
        while b <= n2 - 0.6 * a * n1:
            e = err(a, b)
            if e is not None:
                found.append((e, a, b))
            b += step
    if not found:
        return None
    found.sort()
    best = found[0]
    starts = [found[0]] + [f for f in found[1:12] if abs(f[1] / found[0][1] - 1) > 0.08 or abs(f[2] - found[0][2]) > 3 * step][:1]
    for e0, a0_, b0 in starts:
        cur = (e0, a0_, b0)
        for ratio, bs in ((1.0125, step / 4), (1.003, max(0.25, step / 16))):
            c = cur
            for j in range(-4, 5):
                a = cur[1] * ratio ** j
                for i in range(-4, 5):
                    b = cur[2] + i * bs
                    e = err(a, b)
                    if e is not None and e < c[0]:
                        c = (e, a, b)
            cur = c
        if cur[0] < best[0]:
            best = cur
    e, a, b = best
    plain = err(n2 / n1, 0.0)                            # the whole against the whole
    if plain is not None and not (e < 0.6 * plain and plain - e > 0.02):
        e, a, b = plain, n2 / n1, 0.0                    # the fit is not clearly better: keep the whole
    lo, hi = max(0.0, -b / a), min(float(n1), (n2 - b) / a)
    return e, a, b, (hi - lo) / n1


# ---------------------------------------------------------------- the two discs
class Pic:
    __slots__ = ('key', 'w', 'h', 'bits', 'colours', 'parts', 'cells', 'raw', 'where', 'name', 'arc')


def psp_pictures(root):
    for dp, dn, fn in os.walk(root):
        dn.sort()
        for f in sorted(fn):
            if os.path.splitext(f)[1].lower() not in ('.har', '.zpt'):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).lower()
            b = open(p, 'rb').read()
            if b[:4] == b'HGAR':
                for i, e in enumerate(nge.har_read(b)['entries']):
                    u = nge.unpack(e[2])
                    if u[:4] == b'HGPT':
                        yield rel, nge.entry_name(e), i, u
            else:
                u = nge.unpack(b)
                if u[:4] == b'HGPT':
                    yield rel, '', 0, u


def ps2_names(b):
    """Member names of a PS2 archive: from the entries (kind 1), from the table in front (kind 3), none (kind 0)."""
    version, n = struct.unpack_from('<HH', b, 4)
    offs = struct.unpack_from('<%dI' % n, b, 8)
    if version == 1:
        return [b[o:o + 12].decode('latin1').replace(' ', '').rstrip('.\0').lower() for o in offs]
    if version == 3:
        names, at = [''] * n, 8 + 4 * n + 8 * n
        try:
            for _ in range(n):
                i = struct.unpack_from('<I', b, at)[0]
                s = b[at + 4:b.index(b'\0', at + 4)]
                if i < n and at < offs[0]:
                    names[i] = s.decode('latin1').lower()
                at += 4 + (len(s) + 4) // 4 * 4
        except (ValueError, struct.error):
            pass
        return names
    return [''] * n


def ps2_pictures(root):
    """(archive path, member name, index, archive kind, bytes as stored, file) of every entry that may be a picture."""
    for dp, dn, fn in os.walk(root):
        dn.sort()
        for f in sorted(fn):
            if os.path.splitext(f)[1].lower() not in ('.har', '.zpt'):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).lower()
            b = open(p, 'rb').read()
            if b[:4] == b'HGAR':
                version, n = struct.unpack_from('<HH', b, 4)
                names = ps2_names(b)
                for i in range(n):
                    o = struct.unpack_from('<I', b, 8 + 4 * i)[0]
                    size = struct.unpack_from('<I', b, o + 16)[0]
                    yield rel, names[i], i, version, b[o + 20:o + 20 + size], p
            else:
                yield rel, '', 0, -1, b, p


def ps2_decode(d):
    u = hgpt.unpack(d)
    if u[:4] not in (b'HGPT', b'HGMT'):
        return None
    return hgpt.decode(u)


def main():
    psp_root = sys.argv[1] if len(sys.argv) > 1 else PSP
    ps2_root = sys.argv[2] if len(sys.argv) > 2 else PS2
    out = sys.argv[3] if len(sys.argv) > 3 else OUT
    only = sys.argv[4] if len(sys.argv) > 4 else ''
    os.makedirs(os.path.dirname(out), exist_ok=True)
    log = lambda *a: print(*a, file=sys.stderr, flush=True)

    # every PS2 picture once: size, cells
    two, by_arc_name, by_name, nameless, raw2 = [], collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list), {}
    failed = 0
    for rel, name, i, version, d, path in ps2_pictures(ps2_root):
        try:
            x = ps2_decode(d)
        except Exception:
            failed += 1
            continue
        if not x:
            continue
        p = Pic()
        folder, _, rest = rel.partition('/')
        p.arc = FOLDER.get(folder, folder) + '/' + rest
        p.key, p.name, p.w, p.h, p.bits = '%s|%s|%d' % (rel, name, i), name, x['w'], x['h'], x['bits']
        px, p.colours, raw = planes_rgba(x['rgba'])
        p.cells = cells(px, p.w, p.h)
        p.raw = cells(raw, p.w, p.h) if raw else None
        p.where = (path, i)
        two.append(p)
        if version == 0:
            nameless[p.arc].append(p)
        else:
            by_arc_name[(p.arc, stem(name))].append(p)
            if name:
                by_name[stem(name)].append(p)
        if len(two) % 1000 == 0:
            log('ps2', len(two))
    log('ps2 pictures', len(two), 'could not be read', failed, 'in archives without names', sum(map(len, nameless.values())))

    held = collections.OrderedDict()                     # planes of a few PS2 pictures, for the fits

    def ps2_planes(p):
        if p.key not in held:
            path, i = p.where
            b = open(path, 'rb').read()
            if b[:4] == b'HGAR':
                o = struct.unpack_from('<I', b, 8 + 4 * i)[0]
                b = b[o + 20:o + 20 + struct.unpack_from('<I', b, o + 16)[0]]
            got = planes_rgba(ps2_decode(b)['rgba'])
            held[p.key] = (got[0], got[2] or got[0])
            while len(held) > 12:
                held.popitem(last=False)
        return held[p.key]

    head = ['psp_key', 'psp_w', 'psp_h', 'psp_bits', 'psp_colours', 'psp_parts',
            'ps2_key', 'ps2_w', 'ps2_h', 'ps2_bits', 'ps2_colours', 'found_by', 'candidates',
            'similarity', 'difference', 'runner_up', 'verdict', 'ps2_rect', 'psp_rect', 'scale_x', 'scale_y', 'resolution', 'alpha']
    count = 0
    with open(out, 'w', newline='') as f:
        wr = csv.writer(f)
        wr.writerow(head)
        for rel, name, i, u in psp_pictures(psp_root):
            if not rel.startswith(only):
                continue
            count += 1
            if count % 500 == 0:
                log('psp', count)
            d = psp_hgpt.decode(u)
            w, h = d['w'], d['h']
            if d['bits'] == 32:
                px, colours, raw = planes_rgba(d['rgba'])
            else:
                px, colours, raw = planes_indexed(d['index'], d['pal'])
            mine = cells(px, w, h)
            mine_raw = cells(raw, w, h) if raw else None
            line = ['%s|%s|%d' % (rel, name, i), w, h, d['bits'], colours, len(d['parts'])]

            def score(c):                                # -> (similarity, difference, laid over black)
                a = alike(mine, c.cells) + (False,)
                if mine_raw or c.raw:
                    b = alike(mine_raw or mine, c.raw or c.cells) + (True,)
                    if (RANK[verdict(b[0], b[1])], b[0]) > (RANK[verdict(a[0], a[1])], a[0] + 0.02):
                        return b
                return a

            def best_of(cands):
                """-> (similarity, difference, candidate, laid over black, runner-up's similarity or None).
                The runner-up is the best candidate that is not a copy of the winner. If it comes close,
                the leading ones are scored again on cells half the size before one is chosen."""
                key = lambda s: (RANK[verdict(s[0][0], s[0][1])], s[0][0], -s[0][1], -s[1])
                scored = sorted(((score(c), n) for n, c in enumerate(cands[:MOST])), key=key, reverse=True)
                lead = [scored[0]]                       # the leading candidates that differ from each other
                for sc in scored[1:]:
                    if len(lead) < 4 and all(cands[sc[1]].cells != cands[l[1]].cells for l in lead):
                        lead.append(sc)
                (sim, diff, plain), n = lead[0]
                if len(lead) == 1:
                    return sim, diff, cands[n], plain, None
                second = lead[1][0][0]
                if sim - second < 0.03 and not plain and min(w, h) >= 2 * N:
                    fine = cells(px, w, h, n=2 * N)
                    again = sorted(((alike(fine, cells(ps2_planes(cands[m])[0], cands[m].w, cands[m].h, n=2 * N)), m, sc) for sc, m in lead),
                                   key=lambda t: (t[0][0], -t[0][1]), reverse=True)
                    (sim, diff, plain), n = again[0][2], again[0][1]
                    second = min(again[1][0][0] + sim - again[0][0][0], sim)   # as far below as on the finer cells
                return sim, diff, cands[n], plain, second

            how, cands = 'archive+name', by_arc_name.get((rel, stem(name)), [])
            pick = best_of(cands) if cands else None
            total = len(cands)
            if (not pick or verdict(pick[0], pick[1]) != 'same') and name:
                more = [c for c in by_name.get(stem(name), []) if c not in cands]
                if more:
                    other = best_of(more)
                    total += len(more)
                    if not pick or (RANK[verdict(other[0], other[1])], other[0]) > (RANK[verdict(pick[0], pick[1])], pick[0]):
                        pick, how = other, 'name'
            if not pick and nameless.get(rel):
                other = best_of(nameless[rel])
                if verdict(other[0], other[1]) == 'same':
                    pick, how, total = other, 'look', len(nameless[rel])
            if not pick:
                wr.writerow(line + ['', '', '', '', '', 'none', 0, '', '', '', 'no partner', '', '', '', '', '', ''])
                continue
            sim, diff, c, plain, second = pick
            rect2, rect1, sx, sy = (0, 0, c.w, c.h), (0, 0, w, h), c.w / w, c.h / h
            big = max(w, h) >= 200 and max(c.w, c.h) >= 200
            if min(w, h, c.w, c.h) >= 48 and (big or verdict(sim, diff) != 'same') and (w, h) != (c.w, c.h):
                try:
                    p1, p2 = (raw or px) if plain else px, ps2_planes(c)[1 if plain else 0]
                    got = refit(p1, w, h, p2, c.w, c.h)
                    if got and got != ((0, 0, w, h), (0, 0, c.w, c.h)):
                        s2, d2 = alike(cells(p1, w, h, *got[0]), cells(p2, c.w, c.h, *got[1]))
                        if s2 > sim - 0.03 and verdict(s2, d2) != 'different':   # clearly better along a line; the cells must agree
                            sim, diff, rect1, rect2 = s2, d2, got[0], got[1]
                            sx = (rect2[2] - rect2[0]) / (rect1[2] - rect1[0])
                            sy = (rect2[3] - rect2[1]) / (rect1[3] - rect1[1])
                except Exception as x:
                    log('fit failed', line[0], repr(x))
            v = verdict(sim, diff)
            area = sx * sy
            res = '' if v == 'different' else 'ps2 finer' if area >= 1.2 and min(sx, sy) > 0.97 else 'ps2 coarser' if area <= 1 / 1.2 and max(sx, sy) < 1.03 else 'about equal' if 1 / 1.2 < area < 1.2 else 'mixed'
            wr.writerow(line + [c.key, c.w, c.h, c.bits, c.colours, how, total, '%.3f' % sim, '%.1f' % diff,
                                '' if second is None else '%.3f' % second, v,
                                '%d %d %d %d' % rect2, '%d %d %d %d' % rect1, '%.3f' % sx, '%.3f' % sy, res, 'over black' if plain else ''])
    log('written', out, count)


def refit(px, w, h, qx, w2, h2):
    """-> (PSP rect, PS2 rect) from fitting y, then x inside that, then y again; None if nothing fits.
    Where a direction cannot be fitted (flat profile) the whole is laid over the whole in it."""
    L1, L2 = luminance(px), luminance(qx)
    fy = fit(rows(L1, w, h, 0, w), rows(L2, w2, h2, 0, w2)) or (9.0, h2 / h, 0.0, 1.0)

    def span(f, n1, n2):                                 # the PSP range that falls inside the PS2 picture, and its PS2 range
        e, a, b, share = f
        lo, hi = max(0, int(-b / a + 0.999)), min(n1, int((n2 - b) / a))
        return lo, hi, max(0, int(a * lo + b + 0.5)), min(n2, int(a * hi + b + 0.5))

    y0, y1, v0, v1 = span(fy, h, h2)
    if y1 - y0 < 8 or v1 - v0 < 8:
        return None
    fx = fit(cols(L1, w, h, y0, y1), cols(L2, w2, h2, v0, v1)) or (9.0, w2 / w, 0.0, 1.0)
    x0, x1, u0, u1 = span(fx, w, w2)
    if x1 - x0 < 8 or u1 - u0 < 8:
        return None
    fy2 = fit(rows(L1, w, h, x0, x1), rows(L2, w2, h2, u0, u1))
    if fy2 and fy2[0] <= fy[0]:
        y0, y1, v0, v1 = span(fy2, h, h2)
        if y1 - y0 < 8 or v1 - v0 < 8:
            return None
    snap = lambda lo, hi, n: (0 if lo <= n * 0.012 else lo, n if hi >= n * 0.988 else hi)
    x0, x1 = snap(x0, x1, w)
    y0, y1 = snap(y0, y1, h)
    u0, u1 = snap(u0, u1, w2)
    v0, v1 = snap(v0, v1, h2)
    return (x0, y0, x1, y1), (u0, v0, u1, v1)


if __name__ == '__main__':
    main()
