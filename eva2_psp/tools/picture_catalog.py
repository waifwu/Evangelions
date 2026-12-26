"""Catalogue pictures of both discs: piccat.py <ps2 root> <psp root> <out.json>"""
import os, sys, json, struct, zlib, collections
sys.path.insert(0, '/Users/h009/Desktop/Evangelion 2/eva2_script/image_check')
sys.dont_write_bytecode = True
import hgpt
def pics(root, strip):
    out = {}
    kinds = collections.Counter()
    for dp, dn, fn in os.walk(root):
        for f in sorted(fn):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).lower()
            if rel.startswith(strip): rel = rel[len(strip):]
            ext = os.path.splitext(f)[1].lower()
            if ext not in ('.har', '.zpt'): continue
            b = open(p, 'rb').read()
            mem = list(hgpt.members(b)) if b[:4] == b'HGAR' else [(0, '', b)]
            for i, name, d in mem:
                u = hgpt.unpack(d)
                kinds[u[:4]] += 1
                if u[:4] != b'HGPT': continue
                q = struct.unpack_from('<H', u, 4)[0]
                tag = u[q:q + 2]
                fmt, w, h = struct.unpack_from('<HHH', u, q + 2)
                out[rel + '|' + name.lower() + '|' + str(i)] = dict(w=w, h=h, fmt=fmt, n=len(u), head=u[:q + 24].hex())
    return out, kinds
a, ka = pics(sys.argv[1], '')
b, kb = pics(sys.argv[2], 'psp_game/usrdir/')
print('ps2 kinds', ka.most_common(12)); print('psp kinds', kb.most_common(12))
json.dump({'ps2': a, 'psp': b}, open(sys.argv[3], 'w'))
print(len(a), len(b))
