import json,sys,glob
for n in sys.argv[1:]:
    log,last=json.load(open(n+'-sound.json')); ev=[log[i:i+4] for i in range(0,len(log),4)]
    s=sorted(e[2] for e in ev); gaps=[(b[3]-a[3]) for a,b in zip(ev,ev[1:])]
    print(n,len(ev),'deliveries; device',last[:2],last[2:],'; sizes',sorted({e[1] for e in ev})[:4]); print('  left before a delivery, ms: least',[round(x/44.1,1) for x in s[:5]],'1%',round(s[len(s)//100]/44.1,1),'median',round(s[len(s)//2]/44.1,1)); print('  ms between deliveries, longest',sorted(gaps)[-12:])
