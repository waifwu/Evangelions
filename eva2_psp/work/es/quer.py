"""python3 -I work/es/quer.py PATTERN ...: texts (corrections of the reading round counted in) that match, with speaker and Japanese."""
import glob, os, re, sys
H=os.path.dirname(os.path.abspath(__file__)); L={}
for f in sorted(glob.glob(H+'/lesen/*.txt')):
    for l in open(f,encoding='utf-8'):
        if l[0].isdigit() and l.count('|')>2: k,w,j,e=l.rstrip('\n').split('|',3); L[k]=[os.path.basename(f)[:-4],w,j,e]
for f in glob.glob(H+'/korr/*.txt'):
    for l in open(f,encoding='utf-8'):
        k,_,t=l.rstrip('\n').partition('|')
        if k in L: L[k][3]=t
for p in sys.argv[1:]:
    r=re.compile(p); h=[k for k in L if r.search(L[k][3])]; print(f'=== {p}: {len(h)}')
    for k in h[:70]: b,w,j,e=L[k]; m=r.search(e); a=max(0,m.start()-70); print(f'{k} {b} {w[:20]} | {j[:80]} | {e[a:m.end()+90]}')
