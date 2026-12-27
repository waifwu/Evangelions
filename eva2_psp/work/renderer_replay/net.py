import json,sys,collections
for f in sys.argv[1:]:
    d=json.load(open(f)); x=d['xhr']; kinds=collections.Counter(k for _,k,*_ in x)
    req=sorted((e for e in x if e[1]=='xhr'), key=lambda e:e[3])
    fetched={}
    for e in x:
        if e[1]=='fetch': fetched[e[2]]=e[3]+e[4]
    print(f, dict(kinds), 'marks', [(round(t,1),m) for t,m in d['marks']][3:])
    dur=[e[4] for e in req]; s=sorted(dur)
    if not s: continue
    miss=[e for e in req if e[2] not in fetched or fetched[e[2]]>e[3]]
    print('  asked by the picture thread', len(req), 'median ms', s[len(s)//2], 'p90', s[int(len(s)*.9)], 'max', s[-1], 'sum s', round(sum(s)/1000,2), '| not there yet:', len(miss), 'sum s', round(sum(e[4] for e in miss)/1000,2))
    # busy stretches: requests following each other within 150 ms
    runs=[]; 
    for e in req:
        if runs and e[3]-runs[-1][1]<150: runs[-1][1]=max(runs[-1][1],e[3]+e[4]); runs[-1][2]+=1; runs[-1][3]+=e[4]
        else: runs.append([e[3],e[3]+e[4],1,e[4]])
    for r in sorted(runs,key=lambda r:r[0]-r[1])[:8]: print('   stretch at %.1f s: %.2f s long, %d pictures, waiting for the line %.2f s'%(r[0]/1000,(r[1]-r[0])/1000,r[2],r[3]/1000))
