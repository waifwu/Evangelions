"""Enlarge the pictures with a drawing in them (stills, backgrounds, portraits, textures) to twice their size with waifu2x.

  <python with numpy> -I tools/build_hd_art.py <PSP USRDIR> <waifu2x folder> <work folder> <folder of part> [stage]

<waifu2x folder> is the unpacked release of nihui/waifu2x-ncnn-vulkan. The stages run one after another and
each leaves its files in <work folder>; with a stage's name only that one is run:

  export   every picture no other part has, colours and transparency apart (work/in, work/alpha)
  enlarge  twice the size with medium noise removal (work/two, work/alpha2)
  again    those that lost more than 5% of their fine detail, without noise removal (work/plain)
  finish   colours pulled back to the game's own, transparency put back, packed into <folder of part>,
           and work/detail.csv: how much of its fine detail every picture kept

Left out: pictures of one flat colour, pictures whose data the disc also uses with another palette, pictures
whose data is the beginning of another picture's (the port could take one for the other), and those in ALONE.
The trees and hedges in LEAVES get twice the size without waifu2x.

Four times the size and strong noise removal (-n 3) were tried first: film grain, scan lines and wood grain
were gone and the pictures looked too smooth. Strong does that at twice the size too.
"""
import collections, csv, os, pickle, shutil, subprocess, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check')]
import hd_pack, nge, psp_hgpt
from build_hd_faces import bleed, ge_hash, stored

ART = 'models-cunet'
SCALE = 2           # what one run of waifu2x gives
NOISE = 2           # its -n, -1 (none) to 3 (strong)
THIN = .04          # a cut-out that loses more of its solid pixels than this has lines one pixel wide
KEEP = .95          # a picture that keeps less of its fine detail is enlarged without noise removal
PAD = 16            # a texture that repeats gets this much of its other side around it, so no seam appears
WORKERS = 4


# ------------------------------------------------------------------ export
def pictures(path):
    raw = open(path, 'rb').read()
    try:
        entries = [(n.decode('latin1').strip(' \0'), d) for n, _, d in nge.har_read(raw)['entries']]
    except Exception:
        entries = [(os.path.basename(path), raw)]
    for name, d in entries:
        try:
            u = nge.unpack(d)
        except Exception:
            continue
        if u[:4] == b'HGPT':
            yield name, u


def scan(job):
    root, path = job
    out = []
    for name, u in pictures(os.path.join(root, path)):
        fmt, bw, data = stored(u)
        d = psp_hgpt.decode(u)
        out.append((ge_hash(data), len(data), fmt, bw, path, name, d['w'], d['h'], hd_pack.palette_hash(d['pal'])))
    return out


def starts(job):
    """hashes of the beginnings of a picture's data, at the lengths other pictures of its kind have"""
    root, path, name, lengths = job
    u = next(u for n, u in pictures(os.path.join(root, path)) if n == name)
    data = stored(u)[2]
    return [ge_hash(data[:n]) for n in lengths]


def repeats(a, axis):
    """does the picture go on at its other side?"""
    b = np.moveaxis(a.astype(float), axis, 0)
    edge, inside = np.abs(b[0] - b[-1]).mean(), np.abs(np.diff(b, axis=0)).mean((1, 2))
    return edge <= 1.5 * np.median(inside) + 1


def write_out(job):
    root, work, r = job
    u = next(u for n, u in pictures(os.path.join(root, r['path'])) if n == r['name'] and ge_hash(stored(u)[2]) == r['hash'])
    d = psp_hgpt.decode(u)
    a = np.frombuffer(d['rgba'], np.uint8).reshape(d['h'], d['w'], 4)
    al = a[..., 3]
    if (np.ptp(a[..., :3][al > 0], 0).max() if (al > 0).any() else 0) < 4 and np.ptp(al) < 4:
        return None
    if al.max() == 0:
        return None
    r['alpha'] = 'none' if al.min() == 255 else 'soft' if ((al > 0) & (al < 255)).mean() >= .002 else 'hard'
    if r['alpha'] != 'none':
        a = bleed(a, 12)
    pow2 = not (d['w'] & (d['w'] - 1) or d['h'] & (d['h'] - 1))
    wrap = [pow2 and repeats(a, 0), pow2 and repeats(a, 1)]
    r['pad'] = PAD if any(wrap) else 0
    if r['pad']:
        for ax in (0, 1):
            p = [(0, 0)] * 3
            p[ax] = (PAD, PAD)
            a = np.pad(a, p, 'wrap' if wrap[ax] else 'edge')
    save(os.path.join(work, 'in', r['id'] + '.png'), a[..., :3])
    if r['alpha'] == 'soft':
        save(os.path.join(work, 'alpha', r['id'] + '.png'), np.repeat(a[..., 3:], 3, 2))
    np.save(os.path.join(work, 'own', r['id'] + '.npy'), a)
    return r


def save(path, rgb):
    h, w = rgb.shape[:2]
    psp_hgpt.png(path, w, h, np.dstack([rgb, np.full((h, w), 255, np.uint8)]).tobytes())


def export(root, work, part):
    parts = os.path.dirname(os.path.abspath(part))
    have = {r[0] for p in os.listdir(parts) if p != os.path.basename(os.path.abspath(part)) and os.path.exists(os.path.join(parts, p, 'index.bin'))
            for r in hd_pack.read(os.path.join(parts, p))}
    for d in ('in', 'alpha', 'own'):
        shutil.rmtree(os.path.join(work, d), ignore_errors=True)
        os.makedirs(os.path.join(work, d))
    files = sorted(os.path.relpath(os.path.join(d, f), root) for d, _, fs in os.walk(root) for f in fs if os.path.getsize(os.path.join(d, f)) < 200e6)
    with Pool(6) as pool:
        rows = [r for o in pool.imap(scan, [(root, f) for f in files], chunksize=8) for r in o]
        first, palettes = {}, collections.defaultdict(set)
        for r in rows:
            first.setdefault(r[0], r)
            palettes[r[0]].add(r[8])
        kinds = collections.defaultdict(set)
        for r in first.values():
            kinds[r[2:4]].add(r[1])
        longer = [(r, sorted(n for n in kinds[r[2:4]] if n < r[1])) for r in first.values()]
        longer = [(r, n) for r, n in longer if n]
        mixed = collections.defaultdict(list)
        for (r, _), hs in zip(longer, pool.imap(starts, [(root, r[4], r[5], n) for r, n in longer], chunksize=16)):
            for h in hs:
                if h in first:
                    mixed[h].append(r)
        left = [r for h, r in first.items() if h not in have]
        recolour = {r[0] for r in left if len(palettes[r[0]]) > 1}
        unclear = {r[0] for r in left if r[0] in mixed}
        for h in have & set(mixed):
            print('also the beginning of another picture, in another part:', first[h][4:6], [r[4:6] for r in mixed[h]][:3])
        todo = [dict(hash=r[0], length=r[1], format=r[2], width=r[3], path=r[4], name=r[5], w=r[6], h=r[7], palette=r[8], id='%016x' % r[0])
                for r in left if r[0] not in recolour | unclear]
        done = list(pool.imap(write_out, [(root, work, r) for r in todo], chunksize=8))
    kept = [r for r in done if r]
    pickle.dump(kept, open(os.path.join(work, 'list.pkl'), 'wb'))
    print('%d pictures on the disc, %d different, %d in other parts; left out: %d with two palettes, %d that begin another, %d flat; %d to enlarge (%.1f million pixels), %d with soft and %d with hard transparency, %d repeat' % (
        len(rows), len(first), len(have), len(recolour), len(unclear - recolour), len(done) - len(kept), len(kept), sum(r['w'] * r['h'] for r in kept) / 1e6,
        sum(r['alpha'] == 'soft' for r in kept), sum(r['alpha'] == 'hard' for r in kept), sum(r['pad'] > 0 for r in kept)))


# ------------------------------------------------------------------ waifu2x
def waifu(tool, src, dst, noise):
    """twice the size; only what is not there yet, so a stopped run can go on"""
    os.makedirs(dst, exist_ok=True)
    names = {f for f in os.listdir(src) if f.endswith('.png')}
    todo = sorted(names - set(os.listdir(dst)))
    if todo:
        part = dst + '.todo'
        shutil.rmtree(part, ignore_errors=True)
        os.makedirs(part)
        for f in todo:
            os.link(os.path.join(src, f), os.path.join(part, f))
        fresh = dst + '.new'
        shutil.rmtree(fresh, ignore_errors=True)
        os.makedirs(fresh)
        r = subprocess.run([os.path.join(tool, 'waifu2x-ncnn-vulkan'), '-i', part, '-o', fresh, '-m', os.path.join(tool, ART), '-n', str(noise), '-s', '2'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        assert r.returncode == 0, r.stderr[-2000:]
        for f in os.listdir(fresh):
            os.replace(os.path.join(fresh, f), os.path.join(dst, f))
        shutil.rmtree(part)
        os.rmdir(fresh)
    missing = names - set(os.listdir(dst))
    assert not missing, (dst, len(missing), sorted(missing)[:5])
    print(os.path.basename(dst), len(names), flush=True)


def enlarge(tool, work):
    waifu(tool, os.path.join(work, 'in'), os.path.join(work, 'two'), NOISE)
    waifu(tool, os.path.join(work, 'alpha'), os.path.join(work, 'alpha2'), -1)


# ------------------------------------------------------------------ pixels
def load(path, shape):
    """an RGB picture waifu2x wrote, as floats"""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(*shape, 3).astype(np.float32)


def mean(c, k):
    h, w = c.shape[0] // k, c.shape[1] // k
    return c.reshape(h, k, w, k, -1).mean((1, 3))


def blur(a, s):
    r = max(1, int(3 * s))
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * s * s)).astype(np.float32)
    k /= k.sum()
    for ax in (0, 1):
        n = a.shape[ax]
        p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(3)], 'edge')
        a = sum(v * (p[i:i + n] if ax == 0 else p[:, i:i + n]) for i, v in enumerate(k))
    return a


def smooth(a, f=SCALE):
    for ax in (0, 1):
        n = a.shape[ax]
        p = ((np.arange(n * f) + .5) / f - .5).clip(0, n - 1)
        i = p.astype(int)
        j, t = np.minimum(i + 1, n - 1), (p - i).astype(np.float32)
        t = t[:, None, None] if ax == 0 else t[None, :, None]
        a = a.take(i, ax) * (1 - t) + a.take(j, ax) * t
    return a


def stepped(m):
    """twice the size of a mask that is only on or off, corners of steps cut: a line one pixel wide stays as wide"""
    e = np.pad(m, 1, 'edge')
    p, up, left, right, down = e[1:-1, 1:-1], e[:-2, 1:-1], e[1:-1, :-2], e[1:-1, 2:], e[2:, 1:-1]
    out = np.empty((m.shape[0] * 2, m.shape[1] * 2), bool)
    out[::2, ::2] = np.where((left == up) & (left != down) & (up != right), up, p)
    out[::2, 1::2] = np.where((up == right) & (up != left) & (right != down), right, p)
    out[1::2, ::2] = np.where((down == left) & (down != right) & (left != up), left, p)
    out[1::2, 1::2] = np.where((right == down) & (right != up) & (down != left), down, p)
    return out


def outline(own, pad=0):
    """a cut-out's mask at twice the size, as a smooth outline instead of steps. Nets, fences, blades of grass: a line
    one pixel wide would be lost in that, so where many are, the outline is made of a mask that keeps them. pad: a border
    around the picture, which does not count when the lost pixels are measured"""
    a = ((blur(smooth(own), .8 * SCALE) / 255 - .5) * 3 + .5).clip(0, 1) * 255
    solid = own > 127
    inside = np.s_[pad:solid.shape[0] - pad, pad:solid.shape[1] - pad]
    if (solid & (mean(a, SCALE) < 127.5))[inside].sum() > THIN * solid[inside].sum():
        a = ((blur(stepped(solid[..., 0]).astype(np.float32)[..., None], .7) - .5) * 3 + .5).clip(0, 1) * 255
    return a


# Leaves, gravel, rock, static: waifu2x makes worms of them at every strength. No figure tells them from map
# lines or shop shelves, which come out well, so they were picked by eye. The last three are patterns of single
# pixels: a mesh and a gauge that change colour, and a debugging font that gets specks.
ALONE = {
    'btdemo/bmap.har': 'k_61 k_71 k_73 geo_04 geo_78 geo_80 geo_81', 'btdemo/angel.har': 't_74 t_75', 'map/x_24.har': 'c_06',
    'map/x_48.har': 'y05', 'map/x_49.har': 'pk01', 'map/x_50.har': 'y03 y05', 'map/mapobj49.har': 'pk14 pk53',
    'map/mapobj24.har': 'se01 se02 se03 se04 se05 se06 se07 se08 se09 se10',
    'event/cev1210.har': 'f042_02a', 'event/levent.har': 'lelibg01 lelibg02 lelibg03 lelibg04 lelibg05 lelibg06',
    'map/mapobj10.har': 'alc_02', 'game/pulse.har': 'pulse01', 'game/system.har': 'dbgfont',
}


# The same worms on the street trees and the hedge of the battles, but these are cut out, and a finer picture is what
# the port draws without a dark outline (ge_gl.cpp, is_cut_out): so they are enlarged by plain interpolation.
LEAVES = {'btdemo/angel.har': 't_73', 'btdemo/bmap.har': 'ps_02'}


def alone(r, names=ALONE):
    return r['name'].split('.')[0].strip() in names.get(r['path'], '').split()


def interpolate(o):
    """twice the size with a Lanczos filter, and once what that lost of the game's own put back: softer than
    waifu2x, but the leaves keep their grain"""
    def twice(a):
        for ax in (0, 1):
            n = a.shape[ax]
            p = (np.arange(n * SCALE) + .5) / SCALE - .5
            i, out, whole = np.floor(p).astype(int), 0, 0
            for j in range(-2, 4):
                w = (np.sinc(p - i - j) * np.sinc((p - i - j) / 3) * (abs(p - i - j) < 3)).astype(np.float32)
                w = w[:, None, None] if ax == 0 else w[None, :, None]
                out, whole = out + a.take((i + j).clip(0, n - 1), ax) * w, whole + w
            a = out / whole
        return a
    c = twice(o)
    return c + twice(o - mean(c.clip(0, 255), SCALE))


def detail(a):
    return float(np.abs(blur(a, .5) - blur(a, 2)).max(2).mean())


def colours(work, folder, r):
    """(the game's own picture, the enlarged one in <folder> with its colours pulled back to it)"""
    own = np.load(os.path.join(work, 'own', r['id'] + '.npy'))
    o = own[..., :3].astype(np.float32)
    c = load(os.path.join(work, folder, r['id'] + '.png'), (o.shape[0] * SCALE, o.shape[1] * SCALE))
    return own, o, c + smooth(blur(o - mean(c, SCALE), 3))


# ------------------------------------------------------------------ again
def worn(job):
    work, r = job
    _, o, c = colours(work, 'two', r)
    q = r['pad']
    o, c = (a[q:a.shape[0] - q, q:a.shape[1] - q] for a in (o, mean(c.clip(0, 255), SCALE)))
    had = detail(o)
    return had > 1 and detail(c) < KEEP * had


def again(tool, work):
    rows = [r for r in pickle.load(open(os.path.join(work, 'list.pkl'), 'rb')) if not alone(r) and not alone(r, LEAVES)]
    with Pool(WORKERS) as pool:
        low = [r for r, yes in zip(rows, pool.imap(worn, [(work, r) for r in rows], chunksize=8)) if yes]
    for d in ('worn', 'plain'):
        shutil.rmtree(os.path.join(work, d), ignore_errors=True)
    os.makedirs(os.path.join(work, 'worn'))
    for r in low:
        os.link(os.path.join(work, 'in', r['id'] + '.png'), os.path.join(work, 'worn', r['id'] + '.png'))
    waifu(tool, os.path.join(work, 'worn'), os.path.join(work, 'plain'), -1)


# ------------------------------------------------------------------ finish
def finish_one(job):
    work, r = job
    how = 'none' if os.path.exists(os.path.join(work, 'plain', r['id'] + '.png')) else 'medium'
    own, o, c = colours(work, 'plain' if how == 'none' else 'two', r)
    if alone(r, LEAVES):
        how, c = 'interpolated', interpolate(o)
    h, w = own.shape[:2]
    a = np.full((h * SCALE, w * SCALE, 1), 255, np.float32)
    if r['alpha'] == 'soft':
        a = load(os.path.join(work, 'alpha2', r['id'] + '.png'), (h * SCALE, w * SCALE))[..., :1]
    elif r['alpha'] == 'hard':       # a mask that is only on or off: a smooth outline instead of steps
        a = outline(own[..., 3:].astype(np.float32), r['pad'])
    p = r['pad'] * SCALE
    rgba = np.concatenate([c, a], 2).round().clip(0, 255).astype(np.uint8)[p:h * SCALE - p, p:w * SCALE - p]
    assert rgba.shape == (r['h'] * SCALE, r['w'] * SCALE, 4)
    back = mean(rgba[..., :3].astype(np.float32), SCALE)
    q = r['pad']
    o = o[q:h - q, q:w - q]
    return r, hd_pack.pack(rgba), how, float(np.abs(back - o).mean()), detail(o), detail(back)


def finish(work, part):
    rows = pickle.load(open(os.path.join(work, 'list.pkl'), 'rb'))
    rows.sort(key=lambda r: (r['path'], r['name']))        # pictures of one scene lie together
    out, table = hd_pack.Writer(part), []
    with Pool(WORKERS) as pool:
        for r, packed, how, off, had, has in pool.imap(finish_one, [(work, r) for r in rows if not alone(r)], chunksize=2):
            out.add((r['hash'], r['length'], r['format'], r['width']), r['w'] * SCALE, r['h'] * SCALE, packed, (SCALE, SCALE, 0, 0), r['palette'])
            table.append(dict(id=r['id'], path=r['path'], name=r['name'], w=r['w'], h=r['h'], noise_removal=how, colour_error='%.2f' % off, detail='%.2f' % had, kept='%.0f%%' % (100 * has / had if had else 100)))
    n, size = out.close()
    table += [dict(id=r['id'], path=r['path'], name=r['name'], w=r['w'], h=r['h'], noise_removal='not enlarged') for r in rows if alone(r)]
    with open(os.path.join(work, 'detail.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, table[0], restval='')
        w.writeheader()
        w.writerows(table)
    far = sorted(table[:n], key=lambda t: -float(t['colour_error']))[:8]
    print('%d pictures, %.1f MB, %d left alone; farthest from the game\'s own:' % (n, size / 1e6, len(table) - n), ', '.join('%s %s %s' % (t['path'], t['name'], t['colour_error']) for t in far))


def main(argv):
    if len(argv) not in (5, 6):
        sys.exit(__doc__)
    root, tool, work, part = argv[1:5]
    os.makedirs(work, exist_ok=True)
    stages = dict(export=lambda: export(root, work, part), enlarge=lambda: enlarge(tool, work), again=lambda: again(tool, work), finish=lambda: finish(work, part))
    for name in argv[5:] or stages:
        stages[name]()


if __name__ == '__main__':
    main(sys.argv)
