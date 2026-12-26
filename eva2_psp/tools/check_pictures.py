"""Check tools/psp_hgpt.py against every picture of the PSP disc and write sample PNGs.

  python3 -I check_pictures.py [extracted USRDIR folder] [folder for the sample PNGs]

Prints counts only. Reads the disc, writes nothing but the samples.
  exact     encode(**decode(x)) == x                (everything decode returns is put back)
  plain     encode(w, h, bits, index, pal, head) == x, i.e. rebuilt from the picture alone, the
            padding outside w x h written as zeros. Where that differs from the disc, the padding
            of the original was not zero; then decode(plain) must equal decode(x) in every pixel.
"""
import collections, os, struct, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nge, psp_hgpt

ROOT = '/tmp/scratchpad/ac/PSP_GAME/USRDIR'
OUT = os.path.join(HERE, '..', 'build', 'pictures', 'samples')

SAMPLES = [                                              # one of each variant, from different folders and sizes
    ('game/title.har|title00.hpt|3', 'title'),
    ('game/title.har|scn00.hpt|7', 'menu_scenarios'),
    ('face/f01_01.har|f01_01_1.hpt|0', 'face_282x320'),
    ('btface/p01.har|p01_31_1.zpt|0', 'battle_face'),
    ('btl/b2event.har|fs_21_01.zpt|50', 'face_32bit'),
    ('event/a000.har|a000_01a.zpt|1', 'event_8bit'),
    ('event/a000.har|a002_51.zpt|10', 'event_4bit'),
    ('game/subtitle.har|st_x01.hpt|50', 'subtitle_4bit'),
    ('map/mansion.har|m_wall01.hpt|0', 'map_texture'),
    ('map/map10.har|fm010a.hpt|1', 'map_512x448'),
    ('chara/aoba00.har|aoba00.hpt|0', 'chara_texture'),
    ('btdemo/angel.har|04_mune.hpt|265', 'btdemo_texture'),
    ('im/im020001.zpt||0', 'im_480x272'),
    ('free/status.har|scn_l04.hpt|3', 'free_status'),
    ('btl/btl2d.har|btl_unit.hpt|8', 'btl_parts'),
]


def pictures(root):
    """(key, unpacked bytes) of every HGPT picture; key = '<folder>/<file>|<member name>|<index>'."""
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
                        yield rel + '|' + nge.entry_name(e) + '|' + str(i), u
            else:
                u = nge.unpack(b)
                if u[:4] == b'HGPT':
                    yield rel + '||0', u


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else ROOT
    out = sys.argv[2] if len(sys.argv) > 2 else OUT
    os.makedirs(out, exist_ok=True)
    want = dict(SAMPLES)
    c = collections.Counter()
    variants, folders, failed, heads = collections.Counter(), collections.Counter(), [], collections.Counter()
    rects_outside = 0
    for key, u in pictures(root):
        c['pictures'] += 1
        folders[key.split('/')[0]] += 1
        try:
            d = psp_hgpt.decode(u)
        except Exception as x:
            failed.append((key, repr(x)))
            continue
        c['decoded'] += 1
        variants[d['bits']] += 1
        heads['long header (table of parts)' if len(d['head']) > 16 else 'short header'] += 1
        assert len(d['rgba']) == d['w'] * d['h'] * 4
        for x, y, w, h in d['parts']:
            if x + w > d['w'] or y + h > d['h']:
                rects_outside += 1
        if psp_hgpt.encode(**d) == u:
            c['exact'] += 1
        if d['bits'] == 32:
            plain = psp_hgpt.encode(d['w'], d['h'], 32, rgba=d['rgba'], head=d['head'])
        else:
            plain = psp_hgpt.encode(d['w'], d['h'], d['bits'], index=d['index'], pal=d['pal'], head=d['head'])
        if plain == u:
            c['plain identical'] += 1
        else:
            c['plain differs (padding of the original not zero)'] += 1
            e = psp_hgpt.decode(plain)
            same = all(e[k] == d[k] for k in ('w', 'h', 'bits', 'rgba', 'index', 'pal', 'head', 'tw', 'th', 'parts'))
            c['  of those, decode(plain) == decode(original)' if same else '  of those, DIFFERENT PICTURE'] += 1
            if len(plain) == len(u):
                c['  of those, same length as the original'] += 1
        if len(d['head']) == 16 and d['head'] == psp_hgpt.make_head():
            c['short header rebuilt by make_head'] += 1
        elif len(d['head']) > 16:
            name = d['head'][20:28]
            made = psp_hgpt.make_head(d['parts'], name, d['bits'])
            c['long header rebuilt by make_head' if made == d['head'] else 'long header NOT rebuilt by make_head'] += 1
        if key in want:
            psp_hgpt.png(os.path.join(out, want[key] + '.png'), d['w'], d['h'], d['rgba'], back=(48, 64, 96))
            c['samples written'] += 1
    made = 0                                             # pictures made from nothing, at sizes the disc does not have
    for w, h in ((1, 1), (17, 9), (33, 40), (200, 100), (482, 272), (512, 448), (640, 480)):
        for bits in (8, 4, 32):
            n = 256 if bits == 8 else 16
            if bits == 32:
                rgba = bytes((x * 7 + y * 3 + k * 50) & 0xfe if k == 3 else (x * 5 + y * 11 + k * 40) & 255 for y in range(h) for x in range(w) for k in range(4))
                e = psp_hgpt.decode(psp_hgpt.encode(w, h, 32, rgba=rgba))
                ok = e['rgba'] == rgba
            else:
                index = bytes((x * 3 + y * 5) % n for y in range(h) for x in range(w))
                pal = bytes((i * 37 + k * 11) & 127 for i in range(n) for k in range(4))
                u = psp_hgpt.encode(w, h, bits, index=index, pal=pal)
                e = psp_hgpt.decode(u)
                ok = e['index'] == index and e['pal'] == pal and psp_hgpt.encode(**e) == u
            ok = ok and (e['w'], e['h'], e['bits']) == (w, h, bits)
            made += ok
            c['made-up pictures that come back unchanged' if ok else 'made-up pictures that come back CHANGED'] += 1
    print('root', root)
    for k, v in c.items():
        print(f'{v:6d}  {k}')
    print('by variant (bits a pixel):', dict(sorted(variants.items())))
    print('by header:', dict(heads))
    print('rectangles of part tables that reach outside the picture:', rects_outside)
    print('by folder:', dict(sorted(folders.items())))
    print('decode errors:', len(failed))
    for f in failed[:20]:
        print('   ', f)
    return 0 if not failed and c['exact'] == c['pictures'] else 1


if __name__ == '__main__':
    sys.exit(main())
