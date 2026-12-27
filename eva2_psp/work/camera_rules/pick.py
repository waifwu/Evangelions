import sys; sys.argv=['x','cam/walk.txt','420']
sys.path.insert(0,'cam')
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from scan import *
mov=[i for i in range(1,len(ticks)-1) if not ticks[i].cut and math.hypot(ticks[i].hx-ticks[i-1].hx,ticks[i].hz-ticks[i-1].hz)>1e-4]
def px(o): # the player's place in the picture, from its middle
    x=sorted(abs(420*math.tan(R(10.0+e[4]*s))) for e in o for s in(1,)); return x[int(.95*len(x))],x[-1]
print('SIDE >3 >6 >12 most sum squares off95 offmost | walking ticks held at the end | player from the middle: 95 %, most (edge 240)')
for n,f in [('rigid',rigid),('now 7',rule(7,7))]+[(f'end {m}',rule(m,m)) for m in(8,9,10,11,12)]+[(f'W .5 end {m}',rule(m,m,.5)) for m in(9,10,12)]+[('pull(.6,9,.04) end 10',pull(.6,9,.04,10)),('pull(.6,10,.04) end 12',pull(.6,10,.04,12))]:
    o=run(f,rigid); m=max(abs(x[4]) for x in o); print(f'{n:26s}',' '.join(f'{x:6.1f}' for x in score(o,0)),'|',sum(abs(abs(o[i][4])-m)<.01 for i in mov) if m else '-','| %.0f %.0f'%px(o))
print('TILT >1.5 >3 >6 most sum squares off95 offmost')
for n,f in [('rigid',rigid),('now 3',rule(3,3)),('end 3.5',rule(3.5,3.5)),('end 4',rule(4,4)),('pull(.6,2,.1) end 3.5',pull(.6,2,.1,3.5)),('pull(.6,3,.1) end 4',pull(.6,3,.1,4)),('pull(.6,2,.1) end 4',pull(.6,2,.1,4))]:
    o=run(rigid,f); m=max(abs(x[5]) for x in o); print(f'{n:26s}',' '.join(f'{x:6.1f}' for x in score(o,1)),'|',sum(abs(abs(o[i][5])-m)<.01 for i in mov) if m else '-')
