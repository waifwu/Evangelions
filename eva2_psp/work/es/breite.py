# python3 -I work/es/breite.py BATCH FROM TO [limit]: widest line of the Spanish and the English in pixels of 20 px letters
import sys
sys.path[:0]=['tools','work/es']
import zeig, spanish_letters as L, font_spacing
L.widths(); px=lambda s: font_spacing.pixels(s,20)
b,x,y=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); lim=int(sys.argv[4]) if len(sys.argv)>4 else 0
en={}
for l in open('work/es/in/%s.txt'%b,encoding='utf-8'):
    p=l.rstrip('\n').split('|')
    if len(p)>4 and p[0].isdigit(): en[int(p[0])]=p[3] if len(p)==4 else p[-1]
for l in open('work/es/in/%s.txt'%b,encoding='utf-8'):
    p=l.rstrip('\n').split('|')
    if p[0].isdigit(): en[int(p[0])]=p[-1]
rows=[]
for k,s,t,j in zeig.lines(b):
    if k is None or not x<=k<=y: continue
    code=lambda q: q
    try: w=max(px(L.encode(q).decode('cp932') if hasattr(L,'encode') else q) for q in t.split('/') )
    except Exception as e: w=max(px(q) for q in t.split('/'))
    rows.append((w,max(px(q) for q in en.get(k,'').split('\\n')),k,t,en.get(k,'')))
for r in sorted(rows,reverse=True):
    if r[0]>=lim: print(*r,sep=' | ')
