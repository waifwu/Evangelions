"""look.py <out.png> <scale> <columns> <number or number:jp> ...   a sheet of pictures as they are on the disc."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib
out, scale, columns = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
items = []
for a in sys.argv[4:]:
    n, _, side = a.partition(':')
    p = lib.picture(int(n), lib.JP if side == 'jp' else lib.EN)
    items.append((p.w, p.h, p.rgba))
lib.stack(out, items, scale, columns=columns)
