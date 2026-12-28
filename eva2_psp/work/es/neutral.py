"""Writes work/es/out/d19.z.txt: "..." for the lines of batch d19 that were left out on purpose.

They belong to intimate scenes that any two characters can play, the 14-year-olds among them.  They are not translated;
the page marks stay, so that the game goes on.
"""
import json, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '..', 'tools'))
import check_spanish as c
out = os.path.join(H, 'out', 'd19.z.txt')
if os.path.isfile(out): os.remove(out)
there = c.answers('d19')[0]
with open(out, 'w', encoding='utf-8') as f:
    for k, v in json.load(open(os.path.join(H, 'index.json'), encoding='utf-8')).items():
        if v.get('batch') == 'd19' and k not in there:
            f.write('%s|...%s\n' % (k, ''.join(m + '...' for m in re.findall(r'\$[nm]|▽', v['jp']))))
