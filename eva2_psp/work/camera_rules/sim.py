import math,sys
D=65536/360*256
rows=[list(map(float,l.split())) for l in open(sys.argv[1] if len(sys.argv)>1 else 'cam/walk.txt')]
F=float(sys.argv[2]) if len(sys.argv)>2 else 400.
R=math.radians
class T: pass
ticks=[]
for r in rows:
    t=T(); t.room=int(r[1]); t.tilt=(r[2]/D+180)%360-180; t.turn=r[4]/D; t.ex,t.ez,t.hx,t.hz=r[6:10]; t.ey=r[13]; ticks.append(t)
for a,b in zip(ticks,ticks[1:]): b.cut=abs(a.ex-b.ex)+abs(a.ez-b.ez)>1 or abs(a.hx-b.hx)+abs(a.hz-b.hz)>1
ticks[0].cut=True
W=.6
def rule(knee,most,w=W):
    def f(e,v):
        v=(v+w*w*e)/(1+w)**2; lag=e-v; s=1 if lag>0 else -1; a=abs(lag)
        if a>knee: a=most if most<=knee else knee+(most-knee)*(a-knee)/((most-knee)+(a-knee))
        return e-s*a
    return f
rigid=lambda e,v:e
def wrap(x): return (x+180)%360-180
def run(turnrule,tiltrule,eye=None,again=False):
    # eye: None as the game has it, else W of its own spring.  Returns per tick turn, tilt, eye and how far the player is off
    out=[]; u=v=0
    for t in ticks:
        if t.cut: th,ti,u,v=t.turn,t.tilt,0,0; x,z,vx,vz=t.ex,t.ez,0,0
        else:
            u=turnrule(wrap(t.turn-th),u); th+=u; v=tiltrule(t.tilt-ti,v); ti+=v
            if eye:
                k=(1+eye)**2; vx=(vx+eye*eye*(t.ex-x))/k; vz=(vz+eye*eye*(t.ez-z))/k; x+=vx; z+=vz
            else: x,z=t.ex,t.ez
        out.append((th,ti,x,z,wrap(t.turn-th),t.tilt-ti,t.cut))
    return out
def speed(o):
    # how far a thing 2 behind the player moves over the picture from one tick to the next, in the PSP's pixels
    s=[]
    for i,(a,b) in enumerate(zip(o,o[1:])):
        t=ticks[i]
        if b[6]: s.append(None); continue
        d=math.hypot(t.hx-a[2],t.hz-a[3])+2; ang=math.atan2(t.hx-a[2],t.hz-a[3]); qx,qz=a[2]+d*math.sin(ang),a[3]+d*math.cos(ang)
        was=wrap(math.degrees(math.atan2(qx-a[2],qz-a[3]))-a[0]*SIGN); now=wrap(math.degrees(math.atan2(qx-b[2],qz-b[3]))-b[0]*SIGN)
        s.append((F*R(wrap(now-was)),F*R(b[1]-a[1])))
    return s
# which way round the game counts its turn
SIGN=1
def corr(sg):
    n=0
    for a,b in zip(ticks,ticks[1:]):
        if b.cut: continue
        p=math.degrees(math.atan2(a.hx-a.ex,a.hz-a.ez)); q=math.degrees(math.atan2(b.hx-b.ex,b.hz-b.ez)); n+=abs(wrap(wrap(q-p)-sg*wrap(b.turn-a.turn)))
    return n
SIGN=min((1,-1),key=corr)
def report(name,o,rooms):
    s=speed(o); j=[[],[]]
    for i in range(1,len(s)):
        if s[i] is None or s[i-1] is None or ticks[i].room not in rooms: continue
        for k in(0,1): j[k].append(abs(s[i][k]-s[i-1][k]))
    lag=sorted(abs(x[4]) for x,t in zip(o,ticks) if t.room in rooms); tl=sorted(abs(x[5]) for x,t in zip(o,ticks) if t.room in rooms)
    c=lambda a,n:sum(x>n for x in a)
    print(f'{name:34s} side >3 {c(j[0],3):4d} >6 {c(j[0],6):4d} >12 {c(j[0],12):3d} sum {sum(j[0]):6.0f} | up >1.5 {c(j[1],1.5):4d} >3 {c(j[1],3):4d} sum {sum(j[1]):5.0f} | off side 95% {lag[int(.95*len(lag))]:4.1f} most {lag[-1]:4.1f}, tilt 95% {tl[int(.95*len(tl))]:4.1f} most {tl[-1]:4.1f}')
if __name__=='__main__':
    print('sign',SIGN,'ticks',len(ticks))
    for rooms,n in (((5,),'bedroom'),((2,),'living room')):
        print('---',n)
        report('rigid (the PSP)',run(rigid,rigid),rooms)
        report('now: 7 / 3 hard',run(rule(7,7),rule(3,3)),rooms)
        for k,m,kt,mt in ((5,9,2,4),(5,10,2,4),(5,12,2,4),(4,12,1.5,4.5),(5,14,2,5),(3,12,1,4)):
            report(f'soft {k}..{m} / {kt}..{mt}',run(rule(k,m),rule(kt,mt)),rooms)
        report('hard 12 / 4',run(rule(12,12),rule(4,4)),rooms)
        report('now + eye W .6',run(rule(7,7),rule(3,3),.6),rooms)
        report('now + eye W 1.2',run(rule(7,7),rule(3,3),1.2),rooms)
