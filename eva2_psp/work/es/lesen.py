"""Writes work/es/lesen/NAME.txt: the finished Spanish beside the Japanese, for the reading round.

NUMBER|speaker or kind|Japanese|Spanish     a text that may be changed
=|speaker|Spanish                            context: stands elsewhere, or is fixed on purpose
"""
import json, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '..', 'tools'))
import check_spanish as c
index = json.load(open(os.path.join(H, 'index.json'), encoding='utf-8'))
names = sorted({v['batch'] for v in index.values()}); es = {}
for n in names:
    g, bad = c.answers(n); assert not bad, bad[:3]; es.update(g)
fixed = {l.split('|')[0] for f in ('neutral2.txt', 'neutral3.txt', 'out/d19.z.txt') for l in open(os.path.join(H, f), encoding='utf-8') if l[0].isdigit()}
row = lambda t: t.strip('\n').replace('\n', '\\n').replace('\x16', '\\x16')
key = lambda s: re.sub(r'[\s　]', '', s)
byjp = {}
for k, v in index.items(): byjp.setdefault(key(v['jp']), k)
size = {}
for n in names:
    out, lost = [], 0
    for l in open(os.path.join(H, 'in', n + '.txt'), encoding='utf-8'):
        l = l.rstrip('\n')
        if not l or l[0] == '#': out.append(l); continue
        if l.count('|') < 2: out.append(l); continue
        head, who, jp = l.split('|')[:3]
        if head.isdigit():
            if es[head].strip() == '-': continue
            if head in fixed: out.append('=|%s|%s' % (who, row(es[head])))
            else: out.append('%s|%s|%s|%s' % (head, who, jp, row(es[head])))
        elif head == '=':
            k = byjp.get(key(jp.replace('\\n', '')))
            if k is None: lost += 1
            else: out.append('=|%s|%s' % (who, row(es[k])))
        else: out.append(l)
    t = '\n'.join(out) + '\n'; open(os.path.join(H, 'lesen', n + '.txt'), 'w', encoding='utf-8').write(t)
    jp = len(re.findall(r'[぀-ヿ一-鿿　-〿＀-￯]', t)); size[n] = (sum(x[:1].isdigit() for x in out), int(jp * 0.95 + (len(t) - jp) / 3.3), lost)
for n, s in size.items(): print(n, *s, end=' ; ')
print(); print('tokens about', sum(s[1] for s in size.values()), 'texts', sum(s[0] for s in size.values()))
