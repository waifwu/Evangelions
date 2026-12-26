"""Check the pack of finer pictures against the PSP's own pictures, the way the port draws them.

  <python with numpy> -I tools/check_hd_pack.py <pristine PSP disc> <pack folder> [before/after png folder]

For every PSP portrait archive whose pictures are in the pack: draw the replacement at the PSP
picture's size with the pack's mapping (a PSP texel (u, v) is at (u * kx + ox, v * ky + oy) in the
replacement, the formula in hd_textures.cpp / ge_gl.cpp) and compare with the PSP picture: the whole
face, and on the sheet each of the six parts. Prints the worst and the mean differences (0..255).
With a third argument, writes before/after pictures of a few faces at three times the PSP size,
which is the size the browser port draws at.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_hd_faces as B, hd_pack, nge, psp_hgpt


def bilinear(img, w, h, x0, x1, y0, y1):
    """img (float, premultiplied) over [x0, x1) x [y0, y1) drawn w x h with smoothing, edge clamped."""
    xs = x0 + (np.arange(w) + 0.5) * (x1 - x0) / w - 0.5
    ys = y0 + (np.arange(h) + 0.5) * (y1 - y0) / h - 0.5
    xi, yi = np.floor(xs).astype(int), np.floor(ys).astype(int)
    fx, fy = (xs - xi)[None, :, None], (ys - yi)[:, None, None]
    cx = lambda i: np.clip(i, 0, img.shape[1] - 1)
    cy = lambda i: np.clip(i, 0, img.shape[0] - 1)
    a, b = img[cy(yi)][:, cx(xi)], img[cy(yi)][:, cx(xi + 1)]
    c, d = img[cy(yi + 1)][:, cx(xi)], img[cy(yi + 1)][:, cx(xi + 1)]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def main():
    psp, pack = sys.argv[1:3]
    shots = sys.argv[3] if len(sys.argv) > 3 else None
    pak = open(os.path.join(pack, 'pictures.pak'), 'rb')
    entries = {}
    for e in hd_pack.read(pack):
        entries[e[0]] = e
    faces, parts, used = [], [], set()
    names = sorted(f[:-4] for f in os.listdir(os.path.join(psp, B.U, 'face')) if f.endswith('.har'))
    for name in names:
        a = nge.har_read(open(os.path.join(psp, B.U, 'face', name + '.har'), 'rb').read())
        pics = [nge.unpack(e[2]) for e in a['entries']]
        for k, u in enumerate(pics):
            d = psp_hgpt.decode(u)
            if d is None:
                continue
            fmt, bufw, data = B.stored(u)
            e = entries.get(B.ge_hash(data))
            if e is None:
                continue
            assert (e[1], e[2], e[3]) == (len(data), fmt, bufw)
            used.add(e[0])
            w, h, kx, ky, ox, oy = e[6], e[7], e[9], e[10], e[11], e[12]
            pak.seek(e[4])
            rep = B.premul(np.frombuffer(hd_pack.unpack(pak.read(e[5]), e), np.uint8).reshape(h, w, 4))
            own = B.premul(np.frombuffer(d['rgba'], np.uint8).reshape(d['h'], d['w'], 4))
            rects = [(0, 0, d['w'], d['h'])] if k == 0 else d['parts'][:6]
            for x, y, rw, rh in rects:
                drawn = B.shrink(rep, (rh, rw), x * kx + ox, (x + rw) * kx + ox, y * ky + oy, (y + rh) * ky + oy)
                (faces if k == 0 else parts).append((float(np.abs(drawn - own[y:y + rh, x:x + rw]).mean()), name))
            if shots and k == 0 and name in ('f01_03', 'f04_01', 'f06_05', 'f02_01', 'f03_01'):
                os.makedirs(shots, exist_ok=True)
                before = bilinear(own, 846, 960, 0, 282, 0, 320)
                after = bilinear(rep, 846, 960, ox, 282 * kx + ox, oy, 320 * ky + oy)
                both = np.concatenate([before, np.zeros((960, 12, 4)), after], axis=1)
                back = np.array([70.0, 90.0, 120.0])
                rgb = both[..., :3] + back * (1 - both[..., 3:4] / 255.0)
                out = np.concatenate([np.clip(np.rint(rgb), 0, 255), np.full(both.shape[:2] + (1,), 255.0)], axis=2).astype(np.uint8)
                psp_hgpt.png(os.path.join(shots, name + '_before_after.png'), out.shape[1], out.shape[0], out.tobytes())
    faces.sort(); parts.sort()
    print('pictures in the pack:', len(entries), '; reached from the PSP face archives:', len(used))
    print('faces  %d: mean difference %.2f, worst %.2f (%s)' % (len(faces), sum(f[0] for f in faces) / len(faces), faces[-1][0], faces[-1][1]))
    print('parts  %d: mean difference %.2f, worst %.2f (%s)' % (len(parts), sum(f[0] for f in parts) / len(parts), parts[-1][0], parts[-1][1]))


if __name__ == '__main__':
    main()
