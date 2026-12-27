# Pictures of the game every 1/60 s, finished as measured, on displays of several kinds: how unevenly they come
import math,random
F=1000/60
def load(n,s):
    r=[l.split()[1:] for l in open(f'seq/{n}.{s}')]; return [(k,float(v)) for k,v in r if float(v)>0]
def play(seq,T,vrr,hold,lead=1.0,step=2.0):
    # T: shortest time between two refreshes.  A fixed display shows at its next refresh, one that waits (vrr) at once, but not sooner than T after the last
    random.seed(1); shown=[]; last=-1e9
    for n,(k,done) in enumerate(seq):
        want=n*F; at=want if vrr else math.ceil(want/T-1e-6)*T             # the refresh it is asked for in
        ready=at+step*random.uniform(.6,1.4)+done; go=at+hold(T) if hold else 0
        out=max(ready,go)
        t=max(out+.3,last+T) if vrr else (math.floor((out+lead)/T)+1)*T
        if not vrr and t<=last+1e-6: t=last+T
        last=t; shown.append((t,want))
    gaps=[b[0]-a[0] for a,b in zip(shown,shown[1:])]; delay=sum(t-w for t,w in shown)/len(shown)
    # wrong: how far a gap is from the best this display can do (a whole number of refreshes nearest to the plan)
    ideal=[] 
    for a,b in zip(shown,shown[1:]): ideal.append(b[1]-a[1] if vrr else (math.ceil(b[1]/T-1e-6)-math.ceil(a[1]/T-1e-6))*T)
    off=[abs(g-i) for g,i in zip(gaps,ideal)]
    return sum(o>2 for o in off)/len(off)*100, sum(off)/len(off), delay
none=None
def kept(T): # handed_over_after() of eva2_mac/native/even_spacing.hpp
    k=int((min(int(1001/60/T+.02)*T-3,11)-1)/T); return k*T+1 if k>0 else 0
frame=lambda T:F
if __name__=='__main__':
    print('gaps between pictures that are wrong by more than 2 ms (%), mean error (ms), delay (ms)')
    for name,T,v in (('60 Hz',F,0),('100 Hz',10,0),('120 Hz',F/2,0),('144 Hz',1000/144,0),('165 Hz',1000/165,0),('200 Hz',5,0),('240 Hz',1000/240,0),('VRR to 120',F/2,1),('VRR to 144',1000/144,1),('VRR to 240',1000/240,1)):
        for s in (2,4):
            seq=sum((load(n,s) for n in('room_walk','living_walk','battle_move')),[])
            print(f'{name:11s} {s}x  now %5.1f%% %4.1f %5.1f   held %5.1f%% %4.1f %5.1f   a frame more %5.1f%% %4.1f %5.1f'%(*play(seq,T,v,none),*play(seq,T,v,kept),*play(seq,T,v,frame)))
