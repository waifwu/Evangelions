import sys
s=sys.argv[1]; sys.argv=['x',f'cam/s{s}/walk.txt','420']; sys.path.insert(0,'cam')
from sim import *
new=[list(map(float,l.split())) for l in open(f'cam/n{s}/walk.txt')]
same=all(a.ex==b[6] and a.ez==b[7] and a.hx==b[8] and a.hz==b[9] for a,b in zip(ticks,new))
o=run(rule(10,10),rule(4,4)); e=[max(abs(wrap(b[4]/D-x[0])),abs(wrap(b[2]/D-x[1]))) for x,b in zip(o,new)]
print(s,'same way walked:',same,'; the game against the formula: at most %.3f degrees off, on %d of %d ticks over 0.05'%(max(e),sum(v>.05 for v in e),len(e)))
real=[(b[4]/D,b[2]/D,b[6],b[7],wrap(t.turn-b[4]/D),t.tilt-b[2]/D,t.cut) for t,b in zip(ticks,new)]
report('  old, by the formula',run(rule(7,7),rule(3,3)),(2,5)); report('  new, as the game turned',real,(2,5))
if s=='11':
    def worst(k,sg):
        best=[]
        for i in sorted(range(len(real)),key=lambda i:-sg*real[i][k]):
            if ticks[i].room in(2,5) and all(abs(i-j)>60 for j in best): best.append(i)
            if len(best)==2: break
        return best
    w=sorted(set(worst(4,1)+worst(4,-1)+worst(5,1)+worst(5,-1))); open('cam/shots','w').write(' '.join(map(str,w))); print('ticks to look at',[(i,round(real[i][4],1),round(real[i][5],1)) for i in w])
