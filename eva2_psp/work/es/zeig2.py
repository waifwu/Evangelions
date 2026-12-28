"""old, new and Japanese of the corrections of some batches, short: python3 -I zeig2.py NAME ... [every nth]"""
import sys
a=sys.argv[1:]; n=int(a.pop()) if a[-1].isdigit() else 1
for name in a:
    L={l.split('|')[0]:l.rstrip('\n').split('|',3) for l in open(f'lesen/{name}.txt',encoding='utf-8') if l[0].isdigit() and l.count('|')>2}
    for i,l in enumerate(open(f'korr/{name}.txt',encoding='utf-8')):
        k,_,t=l.rstrip('\n').partition('|')
        if i%n or not k: continue
        x=L[k]; print(f'{k} {x[1][:22]} | {x[2][:150]}\n  - {x[3][:260]}\n  + {t[:260]}')
