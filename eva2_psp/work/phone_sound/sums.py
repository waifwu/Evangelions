import json,re,sys
for n in sys.argv[1:]:
    d=json.load(open(n+'.json')); room=[m[0] for m in d['marks'] if m[1]=='living room']; room=room[0]+1 if room else 1e9
    rows=[]
    for s in d['secs']:
        t=s[3]; g=lambda p: [int(x) for x in re.search(p,t).groups()]
        rows.append((s[0],s[1],s[2],*g(r'on the display (\d+), (\d+) late, (\d+) skipped'),*(g(r'(\d+) underruns') if 'underruns' in t else [0]),*g(r'pictures (\d+) in (\d+) frames'),'resting' in t, *( [int(x) for x in re.search(r'repeated (\d+) ms',t).groups()] if 'repeated' in t else [0])))
    r=[x for x in rows if x[0]>room]; m=lambda i: sum(x[i] for x in r)/max(len(r),1)
    print(f'{n:14} lines {len(r)} speed {m(2):.3f} slowest {min(x[2] for x in r):.2f} | shown {m(3):.0f} late {m(4):.1f} skipped {m(5):.1f} | dropouts in all {rows[-1][6]}, in the room {r[-1][6]-r[0][6]} | resting in {sum(x[9] for x in r)} of {len(r)} | repeated in the room {r[-1][10]-r[0][10]} ms')
