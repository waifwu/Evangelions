import sys,io,contextlib
f=sys.argv[1]; sys.argv=['x',f,'420']; sys.path.insert(0,'cam')
with contextlib.redirect_stdout(io.StringIO()):
    from scorer import *
now=run(rule(7,7),rule(3,3))
for n,o in(('now',now),('soft end 5..9 / 2..4',run(rule(5,9),rule(2,4))),('its own place damped, W .6',run(rule(7,7),rule(3,3),.6)),('10 / 4',run(rule(10,10),rule(4,4)))):
    a,b=score(o,0),score(o,1); print(f'{f[4:7]} {n:28s} side >3 {a[0]:4d} >6 {a[1]:4d} >12 {a[2]:4d} sum {a[4]:6.0f} | tilt >1.5 {b[0]:4d} >3 {b[1]:4d} >6 {b[2]:4d} sum {b[4]:6.0f}')
