import json,sys,re
def med(v): v=sorted(v); return v[len(v)//2] if v else None
for f in sys.argv[1:]:
    d=json.load(open(f)); marks=d['marks']; b=d['began']
    P=[]
    for t,p in d['profiles']:
        g=re.search(r'GE ([\d.]+) on.*?\(GL ([\d.]+)\).*?draws (\d+).*?readbacks ([\d.]+)',p); w=re.search(r'between (\d+) drawn.*?([\d.]+) ms at most',p[p.index('| between'):] if '| between' in p else ''); u=re.search(r'(\d+) underruns',p); o=re.search(r'on the display (\d+), (\d+) late, (\d+) skipped',p)
        if g and w: P.append((t-b,float(g[1]),float(g[2]),int(w[1]),float(w[2]),int(u[1]) if u else None,tuple(map(int,o.groups())) if o else None))
    print(f, 'faults', d['faults'][1:4], 'black waits ended', d.get('ended'), 'underruns', P[-1][5] if P else None)
    M=[(t,m) for t,m in marks if m!='text']+[(1e9,'end')]
    for (a,m),(z,_) in zip(M,M[1:]):
        q=[p for p in P if a+1<p[0]<z+1]
        if q: print('   %-14s n %2d  GE ms a refresh %.2f (GL %.2f)  between %d a s, longest each second: median %.1f worst %.1f'%(m[:14],len(q),med([p[1] for p in q]),med([p[2] for p in q]),med([p[3] for p in q]),med([p[4] for p in q]),max(p[4] for p in q)))
