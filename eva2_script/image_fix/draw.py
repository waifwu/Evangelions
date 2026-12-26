"""draw.py: the drawing steps redraw.py is written in. Pictures are (w, h, bytearray of RGBA)."""
import json, os, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
LETTER = os.path.join(HERE, 'bin', 'letter')


def letter(w, h, items):
    """The lettering alone on a clear picture of this size, and the box each item covers."""
    if not os.path.exists(LETTER):
        subprocess.run(['swiftc', '-O', os.path.join(HERE, 'letter.swift'), '-o', LETTER], check=True)
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, 'o.raw')
        json.dump([dict(out=out, w=w, h=h, items=items)], open(os.path.join(d, 'j.json'), 'w'))
        r = subprocess.run([LETTER, os.path.join(d, 'j.json')], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit('letter: ' + r.stderr)
        return bytearray(open(out, 'rb').read()), json.loads(r.stdout.strip().splitlines()[0])


def over(base, top, w, h, box=None):
    """top laid over base (both RGBA, straight alpha), in place; box limits where."""
    x0, y0, x1, y1 = box or (0, 0, w, h)
    for y in range(max(0, y0), min(h, y1)):
        for x in range(max(0, x0), min(w, x1)):
            i = 4 * (y * w + x)
            a = top[i + 3]
            if a == 0:
                continue
            if a == 255:
                base[i:i + 4] = top[i:i + 4]
                continue
            b = base[i + 3]
            oa = a * 255 + b * (255 - a)                  # out alpha * 255
            for k in range(3):
                base[i + k] = (top[i + k] * a * 255 + base[i + k] * b * (255 - a) + oa // 2) // oa
            base[i + 3] = (oa + 127) // 255


def fill(pic, w, box, colour):
    x0, y0, x1, y1 = box
    row = bytes(colour) * (x1 - x0)
    for y in range(y0, y1):
        pic[4 * (y * w + x0):4 * (y * w + x1)] = row


def copy(src, sw, box, dst, dw, at):
    """The box of src pasted into dst with its top left corner at `at`."""
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        d = 4 * ((at[1] + y - y0) * dw + at[0])
        dst[d:d + 4 * (x1 - x0)] = src[4 * (y * sw + x0):4 * (y * sw + x1)]


def ink(pic, w, h, box=None, back=None):
    """The smallest box holding every pixel that differs from back (default: the top left pixel)."""
    x0, y0, x1, y1 = box or (0, 0, w, h)
    back = bytes(back) if back else bytes(pic[4 * (y0 * w + x0):4 * (y0 * w + x0) + 4])
    xs, ys = [], []
    for y in range(y0, y1):
        row = pic[4 * (y * w + x0):4 * (y * w + x1)]
        hit = [x for x in range(x1 - x0) if row[4 * x:4 * x + 4] != back]
        if hit:
            ys.append(y)
            xs += (hit[0] + x0, hit[-1] + x0)
    return (min(xs), min(ys), max(xs) + 1, max(ys) + 1) if xs else None
