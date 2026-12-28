import re, subprocess, sys
sys.argv=['x']; exec(open('quer.py',encoding='utf-8').read().split('for p in sys.argv')[0])
r=re.compile(r"(?<![\wáéíóúñ])(he|has|ha|hemos|han|He|Has|Ha|Hemos|Han) (?:(?:me|te|se|lo|la|ya|no) )?(\w+(?:ado|ido|ído|to|cho|so))(?![\wáéíóúñ])")
keep=re.compile(r"nunca|siempre|últimamente|Últimamente|jamás|alguna vez|todavía|aún|hasta ahora|desde|cada vez|toda la vida|Nunca|Jamás|muchas veces|estos días|este tiempo|poco a poco")
n=0
for k,(b,w,j,e) in L.items():
    m=r.search(e)
    if m and not keep.search(e): n+=1; print(f'{k} {b} {w[:14]}|{j[max(0,0):70]}|{e[max(0,m.start()-60):m.end()+50]}')
print(n)
