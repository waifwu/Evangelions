"""Does a letter on a Spanish sheet run over the edge of the piece the game cuts, more than on the English one?  kanten.py"""
import glob, os, sys
sys.dont_write_bytecode = True
E = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); sys.path.insert(0, os.path.join(E, 'tools'))
import numpy as np, psp_hgpt
def load(f):
    p = psp_hgpt.decode(open(f, 'rb').read())
    a = np.frombuffer(bytes(p['rgba']), np.uint8).reshape(p['h'], p['w'], 4).astype(int)
    return p, a[..., 3] * a[..., :3].max(2) > 110 * 110
def crossing(ink, r):
    """pixels of ink on both sides of each edge of rectangle r"""
    x, y, w, h = r; H, W = ink.shape; n = [0, 0, 0, 0]
    x1, y1 = min(x + w, W), min(y + h, H)
    if x > 0: n[0] = int((ink[y:y1, x - 1] & ink[y:y1, x]).sum())
    if x1 < W: n[1] = int((ink[y:y1, x1 - 1] & ink[y:y1, x1]).sum())
    if y > 0: n[2] = int((ink[y - 1, x:x1] & ink[y, x:x1]).sum())
    if y1 < H: n[3] = int((ink[y1 - 1, x:x1] & ink[y1, x:x1]).sum())
    return n
sheets = pieces = 0
for f in sorted(glob.glob(E + '/build/spanish_menus/*.es.hpt')):
    es, i = load(f); en, j = load(f.replace('.es.hpt', '.en.hpt'))
    if not es['parts']: print('no pieces:', os.path.basename(f)[:-7]); continue
    sheets += 1
    for k, r in enumerate(es['parts']):
        pieces += 1
        if not r[2] or not r[3]: continue
        a, b = crossing(i, r), crossing(j, en['parts'][k])
        if any(p > q + 1 for p, q in zip(a, b)): print(os.path.basename(f)[:-7], 'piece', k, r, 'Spanish', a, 'English', b, '(left right top bottom)')
print(sheets, 'sheets with', pieces, 'pieces')
