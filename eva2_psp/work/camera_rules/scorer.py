import sys
sys.path.insert(0,'cam')
from sim import *
def pull(w0,e0,g,most):
    # the spring gets stiffer the further the camera is behind, with the hard end only as a last stop
    def f(e,v):
        a=abs(e); w=w0+max(0,a-e0)*g; v=(v+w*w*e)/(1+w)**2; lag=e-v
        return v if abs(lag)<=most else e-(most if lag>0 else -most)
    return f
def score(o,axis):
    s=speed(o); j=[abs(s[i][axis]-s[i-1][axis]) for i in range(1,len(s)) if s[i] and s[i-1]]
    lag=sorted(abs(x[4+axis]) for x in o)
    a,b=((6,12) if axis==0 else (3,6))
    return sum(x>a/2 for x in j),sum(x>a for x in j),sum(x>b for x in j),max(j),sum(j),sum(x*x for x in j)/100,lag[int(.95*len(lag))],lag[-1]
def show(n,s): print(f'{n:32s} '+' '.join(f'{x:6.1f}' if isinstance(x,float) else f'{x:5d}' for x in s))
none=rule(0,0)
print('side: >3 >6 >12 most sum squares off95 offmost')
show('rigid',score(run(rigid,rigid),0)); show('now',score(run(rule(7,7),rigid),0))
