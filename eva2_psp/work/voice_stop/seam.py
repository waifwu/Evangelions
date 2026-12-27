import array,sys
import os; S=os.environ.get('OUT','.')+'/'
tot={}
for n in sys.argv[1:]:
    v=array.array('h',open(S+n+'.ch2.s16','rb').read()); on=array.array('h',open(S+n+'.ch3.s16','rb').read()); N=len(v)
    first=next(i for i in range(N) if on[i])%512; runs=[]; start=None
    for k in range(first,N-512,512):
        if on[k] and start is None: start=k
        if start is not None and not on[k]: runs.append((start,k)); start=None
    bend=lambda k: abs(v[k]-2*v[k-1]+v[k-2])
    for s,e in runs:
        if e-s<4096: continue
        tr=lambda x: int(x)  # the game divides towards zero
        same=all(v[e-512+i]==tr(v[e-1024+i]*(511-i)/512) for i in range(512))
        f=e-512 if n.startswith('old') else e-1536
        rest=sorted(bend(j) for j in range(f-300,f+300) if j not in(f,f+1)); near=rest[-1]
        faded=max(map(abs,v[e-16:e]))
        print(f"{n} voice from {s/44100:5.1f} s: loud before {max(map(abs,v[f-512:f])):5d} | step where the fade begins {v[f-1]:6d} -> {v[f]:6d}, bend {bend(f):5d}, strongest around {near:5d} {'<-- CLICK' if bend(f)>1.5*near and bend(f)>100 else ''} | last piece is the one before, faded: {'yes, exactly' if same else 'no'} | level at the end {faded}")
