"""Lettering for the finer text pictures: any line as a large mask, placed in a box with exact averaging.

Two faces are used on the cards. Those drawn here are Times New Roman. Those of the PS2 English patch
are set in a heavier face that is not on this Mac; its letters were taken from the patch's own cards
(text/hd_letters.npz: each letter averaged over up to twelve cards, 640 rows to a capital, with the
widths, gaps and kerning measured over 468 lines).
"""
import json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import draw

LETTERS = os.path.join(HERE, '..', 'text', 'hd_letters.npz')
_face = None


def face():
    global _face
    if _face is None:
        z = np.load(LETTERS)
        info = json.loads(str(z['info']))
        for c, g in info['glyphs'].items():
            g['mask'] = z['g%04x' % ord(c)].astype(np.float32) / 255
        _face = info
    return _face


def blur(a, s):
    """Gaussian by two passes; a is a mask that is 0 at its border."""
    r = int(3 * s)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * s * s))
    k /= k.sum()
    f = lambda v: np.convolve(v, k, 'same')
    return np.apply_along_axis(f, 0, np.apply_along_axis(f, 1, a))


def thicken(M, r):
    """every stroke r pixels wider on each side, corners rounded"""
    M = np.pad(M, r)
    n, w = np.zeros_like(M), M.shape[1]
    for dy in range(-r, r + 1, 2):
        k = int(round((r * r - dy * dy) ** .5))
        S = np.pad(np.roll(M, dy, 0) > .5, ((0, 0), (k + 1, k))).cumsum(1)
        n = np.maximum(n, S[:, 2 * k + 1:] > S[:, :w])
    return n.astype(np.float32)


def patch_line(text, track=0.0, weight=0.0):
    """A line in the patch's face -> (mask, margin). weight > 0 thickens the strokes a little; from 1 on
    it is the number of pixels added on each side, at 640 to a capital."""
    F = face()
    C, G = F['cap'], F['glyphs']
    x, put, prev, gap = 0.0, [], None, False
    for c in text:
        if c == '\u2019' and c not in G:
            c = "'"
        if c == ' ':
            x += F['space'] + track
            gap = True
            continue
        g = G[c]
        if prev is not None:
            x += G[prev]['rsb'] + g['lsb'] + track + (0 if gap else F['kern'].get(prev + c, 0))
        put.append((x, g))
        x += g['w']
        prev, gap = c, False
    top, bottom = max(g['top'] for _, g in put), min(g['bottom'] for _, g in put)
    left, m = min(a for a, _ in put), F['margin']
    M = np.zeros((int(round((top - bottom) * C)) + 2 * m, int(round((x - left) * C)) + 2 * m), np.float32)
    for a, g in put:
        X, Y = int(round((a - left) * C)), int(round((top - g['top']) * C))
        k = g['mask'][:M.shape[0] - Y, :M.shape[1] - X]
        M[Y:Y + k.shape[0], X:X + k.shape[1]] = np.maximum(M[Y:Y + k.shape[0], X:X + k.shape[1]], k)
    if weight >= 1:
        M = thicken(M, int(weight))                        # the margin now holds the added width
    elif weight:
        M = np.clip((blur(M, 12.0) - (0.5 - weight)) * 14 + 0.5, 0, 1)
    return M, m


def font_line(text, font, bold, width, height, track=0.0):
    """A line in an installed font, stretched to width x height pixels -> (mask, margin)."""
    m = 32
    top, _ = draw.letter(width + 2 * m, height + 2 * m, [dict(text=text, font=font, size=200, color=[255] * 4, bold=bold, track=200 * track,
                                                              box=[float(m), float(m), float(m + width), float(m + height)])])
    return np.frombuffer(bytes(top), np.uint8).reshape(height + 2 * m, width + 2 * m, 4)[..., 3].astype(float) / 255, m


def integral(M):
    I = np.zeros((M.shape[0] + 1, M.shape[1] + 1))
    I[1:, 1:] = M.cumsum(0, dtype=float).cumsum(1)
    return I


def place(I, m, box, w, h):
    """How much of each of w x h pixels a mask covers when its ink (the mask less its margin m) fills
    the box. I is the mask's integral picture."""
    Mw, Mh = I.shape[1] - 1 - 2 * m, I.shape[0] - 1 - 2 * m
    x = np.clip((np.arange(w + 1) - box[0]) / (box[2] - box[0]) * Mw + m, 0, I.shape[1] - 1.001)
    y = np.clip((np.arange(h + 1) - box[1]) / (box[3] - box[1]) * Mh + m, 0, I.shape[0] - 1.001)
    xi, yi = x.astype(int), y.astype(int)
    fx, fy = x - xi, (y - yi)[:, None]
    r = I[yi] * (1 - fy) + I[yi + 1] * fy
    c = r[:, xi] * (1 - fx) + r[:, xi + 1] * fx
    return np.diff(np.diff(c, axis=0), axis=1) * (box[2] - box[0]) * (box[3] - box[1]) / (Mw * Mh)


def letter(c, weight=0.0, seen={}):
    """(integral picture, margin) of one letter of the patch's face."""
    if (c, weight) not in seen:
        M, m = patch_line(c, 0, weight)
        seen[c, weight] = integral(M), m
    return seen[c, weight]


def line(spec, scale, w, h):
    """One line of a card's recipe on a canvas of w x h game pixels, drawn 'scale' times as large."""
    turned = spec.get('turn')
    x0, y0, x1, y1 = spec['region']
    cw, ch = (y1 - y0, x1 - x0) if turned else (x1 - x0, y1 - y0)
    b = spec['box']
    if 'letters' in spec:                                      # each letter at its own place
        c = sum(place(*letter(a, spec.get('weight', 0)), [v * scale for v in q], cw * scale, ch * scale) for a, *q in spec['letters'])
        M = None
    elif spec['font'] == 'patch':
        M, m = patch_line(spec['text'], spec.get('track', 0), spec.get('weight', 0))
    else:
        f = max(4, 2 * scale)
        M, m = font_line(spec['text'], spec['font'], spec['bold'] * f, round((b[2] - b[0]) * f), round((b[3] - b[1]) * f))
    if M is not None:
        c = place(integral(M), m, [v * scale for v in b], cw * scale, ch * scale)
    if turned:
        c = np.rot90(c, -1)
    c = np.clip(c, 0, 1)
    out = np.zeros((h * scale, w * scale))
    out[y0 * scale:y1 * scale, x0 * scale:x1 * scale] = c
    return out
