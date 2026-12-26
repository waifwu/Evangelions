"""sheets.py <pics folder> <list.csv> <out prefix> [cell width] [cell height] [columns] [rows]

Contact sheets of pictures for looking through many at once. list.csv has the columns number, side
(jp or en) and md5; each picture is drawn in a cell under its number, reduced to fit (never
enlarged past 2x). Reads the PNGs catalog.py writes.
"""
import csv, os, struct, sys, zlib
PICS, LIST, OUT = sys.argv[1:4]
CW, CH, COLS, ROWS = (list(map(int, sys.argv[4:8])) + [256, 224, 6, 5][len(sys.argv) - 4:])[:4]
DIGITS = ['111101101101111', '010110010010111', '111001111100111', '111001111001111', '101101111001001',
          '111100111001111', '111100111101111', '111001001001001', '111101111101111', '111101111001111']
LABEL = 18


def read_png(path):
    b = open(path, 'rb').read()
    w, h = struct.unpack_from('>II', b, 16)
    p, data = 8, b''
    while p < len(b):
        n, t = struct.unpack_from('>I4s', b, p)
        if t == b'IDAT':
            data += b[p + 8:p + 8 + n]
        p += 12 + n
    raw = zlib.decompress(data)
    return w, h, [raw[y * (w * 3 + 1) + 1:(y + 1) * (w * 3 + 1)] for y in range(h)]


def write_png(path, w, h, rows):
    raw = b''.join(b'\0' + bytes(r) for r in rows)
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def fit(w, h, rows, cw, ch):
    s = min(cw / w, ch / h, 2.0)
    if s >= 2:
        s = 2.0
    elif s >= 1:
        s = 1.0
    ow, oh = max(1, int(w * s)), max(1, int(h * s))
    out = []
    for oy in range(oh):
        if s >= 1:
            r = rows[int(oy / s)]
            out.append(b''.join(r[int(ox / s) * 3:int(ox / s) * 3 + 3] for ox in range(ow)))
        else:                                        # average the block of pixels each new pixel covers
            y0, y1 = int(oy / s), max(int(oy / s) + 1, min(h, int((oy + 1) / s)))
            line = bytearray()
            for ox in range(ow):
                x0, x1 = int(ox / s), max(int(ox / s) + 1, min(w, int((ox + 1) / s)))
                n = (y1 - y0) * (x1 - x0)
                for c in range(3):
                    line.append(sum(sum(rows[y][x0 * 3 + c:x1 * 3 + c:3]) for y in range(y0, y1)) // n)
            out.append(bytes(line))
    return ow, oh, out


items = list(csv.DictReader(open(LIST, encoding='utf-8')))
per = COLS * ROWS
for s in range(0, len(items), per):
    W, H = COLS * (CW + 4), ROWS * (CH + LABEL + 4)
    sheet = [bytearray(b'\x18\x18\x18' * W) for _ in range(H)]
    for k, it in enumerate(items[s:s + per]):
        cx, cy = (k % COLS) * (CW + 4) + 2, (k // COLS) * (CH + LABEL + 4) + 2
        for i, d in enumerate(str(it['number'])):                # the number, yellow, above the picture
            for j, bit in enumerate(DIGITS[int(d)]):
                if bit == '1':
                    for yy in range(3):
                        o = (cx + i * 12 + (j % 3) * 3) * 3
                        sheet[cy + 1 + (j // 3) * 3 + yy][o:o + 9] = b'\xff\xe0\x40' * 3
        w, h, rows = read_png(f"{PICS}/{it['side']}/{it['md5']}.png")
        ow, oh, small = fit(w, h, rows, CW, CH)
        for y in range(oh):
            o = cx * 3
            sheet[cy + LABEL + y][o:o + ow * 3] = small[y]
    name = f'{OUT}{s // per + 1:03d}.png'
    write_png(name, W, H, sheet)
print(len(items), 'pictures on', (len(items) + per - 1) // per, 'sheets')
