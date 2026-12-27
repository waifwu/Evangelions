import json,sys,collections
for n in sys.argv[1:]:
    d=json.load(open('/tmp/scratchpad/phone/'+n+'.json')); ev=d['events']
    names={};proc={}
    for e in ev:
        if e['name']=='thread_name': names[(e['pid'],e['tid'])]=e['args']['name']
        if e['name']=='process_name': proc[e['pid']]=e['args']['name']
    x=[e for e in ev if e.get('ph')=='X' and e['ts']>0]; t1=max(e['ts'] for e in x); a,b=t1-22e6,t1-3e6
    top=collections.defaultdict(list)
    for e in x:
        if a<=e['ts']<b: top[(e['pid'],e['tid'])].append(e)
    print('==',n,'19 s in the room; share of time each thread had something running')
    rows=[]
    for k,es in top.items():
        es.sort(key=lambda e:(e['ts'],-e.get('dur',0))); end=0; busy=0; cpu=0; by=collections.Counter()
        for e in es:
            if e['ts']>=end: busy+=e.get('dur',0); cpu+=e.get('tdur',0); end=e['ts']+e.get('dur',0)
            by[e['name']]+=e.get('dur',0)
        rows.append((busy/(b-a),cpu/(b-a),proc.get(k[0]),names.get(k,'?'),[(q,round(v/(b-a),2)) for q,v in by.most_common(5)]))
    for r in sorted(rows,key=lambda r:-r[0])[:12]: print('  busy %.2f cpu %.2f %s / %s  %s'%r)
    main=[k for k in top if names.get(k)=='CrRendererMain' and len(top[k])>2000]
    for k in main:
        f=sorted(e['ts'] for e in top[k] if e['name']=='FireAnimationFrame'); 
        if len(f)>20:
            g=[(q-p)/1000 for p,q in zip(f,f[1:])]; h=collections.Counter(round(v/16.67) for v in g); print('  picture calls on',k,len(f)/19,'a second; gaps in refreshes',dict(sorted(h.items())))
    s=[e for e in x if 'erializ' in e['name']]; print('  serialize events',[(e['name'],round(e.get('dur',0)/1000),names.get((e['pid'],e['tid']))) for e in s][:6])
