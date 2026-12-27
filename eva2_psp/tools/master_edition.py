""""master edition" in place of "another cases": what the drawing tools do not do by themselves.

    <Python with numpy> -I tools/master_edition.py fine                     the sharp subtitle, build/hd_parts/z_logo
    <Python with numpy> -I tools/master_edition.py japanese <port root>     the pictures of the Japanese game, root/japanese

The English pictures come from draw_menus.py (title12, title13) and draw_signs.py (staff18 and the icons), the sharp glow and
credits from build_hd_sheets.py and build_hd_words.py.

fine       takes the sharp subtitle out of the part z_logo, sets the lower line anew in the same white with the same dark edge and
           puts it back under the key of the small picture there is now. Its two dashes stay. Then tools/hd_pack.py, as always.
japanese   gives the same line to the title screen, its glow, the save icons, the disc's two pictures and the credits of the
           Japanese game; the rest of them stays as it was sold. tools/japanese.py does the same in its steps titles and disc.
"""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'eva2_script', 'image_check'), os.path.join(HERE, '..', '..', 'eva2_script', 'image_fix')]
import numpy as np
import draw_menus as M, draw_signs as S, hd_pack, psp_hgpt
BUILD = os.path.join(HERE, '..', 'build')
read = lambda *p: open(os.path.join(*p), 'rb').read()


def kept(folder, name, kind='jp'):
    """a picture the drawing tools keep, as it was (jp) or as it is now (en)"""
    n, = (f for f in os.listdir(os.path.join(BUILD, folder)) if f[4:].rsplit('.', 1)[0] == '%s.%s' % (name, kind))
    return read(BUILD, folder, n)


# ------------------------------------------------------------------ the sharp subtitle
EDGE, NAVY = 2.2, (4, 38, 120)                             # measured on the dashes


def fine():
    from build_hd_faces import ge_hash, stored
    from build_hd_sheets import SCALE
    part = os.path.join(BUILD, 'hd_parts', 'z_logo')
    records = hd_pack.read(part)
    (r,), others = [r for r in records if (r[6], r[7]) == (274 * SCALE, 46 * SCALE)], [r for r in records if (r[6], r[7]) != (274 * SCALE, 46 * SCALE)]
    with open(os.path.join(part, 'pictures.pak'), 'rb') as f:
        f.seek(r[4])
        a = np.frombuffer(hd_pack.unpack(f.read(r[5]), r), np.uint8).reshape(r[7], r[6], 4).copy()
    word, font, (x0, x1, base, cap) = M.EDITION
    l, _, right, _, c = M.ink(word, font)
    size, k, top = cap * SCALE / c, 4, 100                 # drawn 4 times as large again
    item = dict(text=word, font=font, size=size * k, color=[255] * 4, xscale=1., track=((x1 - x0) * SCALE - (right - l) * size) / (len(word) - 1) * k,
                x=(x0 * SCALE - l * size) * k, y=(base * SCALE - top) * k)
    h, w = a.shape[0] - top, a.shape[1]

    def cover(bold):
        raw, _ = M.draw.letter(w * k, h * k, [{**{n: v if isinstance(v, (str, list)) else float(v) for n, v in item.items()}, 'bold': float(bold * k)}])
        return np.frombuffer(bytes(raw), np.uint8).reshape(h, k, w, k, 4)[..., 3].mean((1, 3)) / 255
    letter, edge = cover(0), cover(EDGE)
    new = np.empty((h, w, 4))
    new[..., :3] = np.array(NAVY) + (255 - np.array(NAVY)) * (letter / np.maximum(edge, 1e-6)).clip(0, 1)[..., None]
    new[..., 3] = edge * 255
    left, end = 41 * SCALE, 232 * SCALE
    a[top:, left:end] = new.round().astype(np.uint8)[:, left:end]
    f, bufw, data = stored(kept('menu_pictures', 'title12', 'en'))
    with open(os.path.join(part, 'pictures.pak'), 'rb') as source:
        out = hd_pack.Writer(part)
        for o in others:
            hd_pack.copy(out, source, o)
        out.add((ge_hash(data), len(data), f, bufw), w, a.shape[0], hd_pack.pack(a), r[9:13], r[13:15])
        print('%d pictures, %d bytes' % out.close())
    psp_hgpt.png(os.path.join(part, 'title12.png'), w, a.shape[0], a.tobytes())


# ------------------------------------------------------------------ the Japanese game
def bytes_of(p):
    """draw_menus.stored, with the rectangles of the names if they moved"""
    new = M.stored(p)[0]
    return p.head + new[len(p.head):] if getattr(p, 'head', None) else new


def pictures():
    """{name in its archive: the picture}"""
    was, glow = kept('menu_pictures', 'title12'), kept('menu_pictures', 'title13')
    p = M.Picture(psp_hgpt.decode(was))
    before = p.c.copy()
    M.edition(p)
    after = p.c.copy()
    out = {'title12.hpt': bytes_of(p)}
    q = M.Picture(psp_hgpt.decode(glow))
    use = np.zeros((q.h, q.w), bool)
    use[:40] = True
    s, k = M.glow_of(before[..., 3] / 255, q.a[..., 3] / 255, use)
    al = np.clip(k * M.blur(after[..., 3] / 255, s), 0, 1)[..., None] * 255
    q.c[26:, 38:236] = np.repeat(al, 4, 2)[26:, 38:236]
    out['title13.hpt'] = bytes_of(q)
    c = M.Picture(psp_hgpt.decode(kept('sign_pictures', 'staff18')))
    c.head = None
    S.names(c, S.EDITION)
    out['staff18.hpt'] = bytes_of(c)
    for name, places in S.LOGO.items():
        i = object.__new__(M.Picture)
        i.a = S.png_read(kept('sign_pictures', name))
        i.c, (i.h, i.w) = M.premultiplied(i.a), i.a.shape[:2]
        S.laid_over(i, [(before, after, places[1])])
        out[name + '.png'] = S.png_write(i.c.clip(0, 255).round().astype(np.uint8))
    return out


def save(folder):
    for name, data in pictures().items():
        open(os.path.join(folder, name), 'wb').write(data)


def sizes(root):
    """the new sizes, in the list the page and the apps read"""
    path, lines = os.path.join(root, 'japanese.manifest'), []
    for line in open(path):
        kind, *rest = line.rstrip('\n').split(' ', 2)
        if kind == 'F' and os.path.exists(os.path.join(root, 'japanese', rest[1])):
            line = 'F %d %s\n' % (os.path.getsize(os.path.join(root, 'japanese', rest[1])), rest[1])
        lines.append(line)
    open(path, 'w').writelines(lines)


if __name__ == '__main__':
    if sys.argv[1:] == ['fine']:
        fine()
    elif len(sys.argv) == 3 and sys.argv[1] == 'japanese':
        import japanese
        titles = os.path.join(BUILD, 'scenarios', 'titles_japanese')
        save(titles)
        japanese.put_edition(os.path.join(sys.argv[2], 'japanese'), titles)
        sizes(sys.argv[2])
    else:
        sys.exit(__doc__)
