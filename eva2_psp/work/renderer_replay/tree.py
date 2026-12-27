import re,sys
# inclusive samples per function on the main thread, only below `root` if given
f,root=sys.argv[1],sys.argv[2] if len(sys.argv)>2 else None
lines=open(f).read().split('Call graph:')[1].split('Total number in stack')[0].splitlines()
stack=[];inc={};total=0;main=False;self_={}
rows=[]
for l in lines:
    m=re.match(r'^([ +!:|]*)(\d+) (.*?)(?:  \(in .*)?$',l)
    if not m: continue
    d=len(m[1]);n=int(m[2]);name=re.sub(r'\(.*','',m[3].replace('(anonymous namespace)::','')).strip()
    if 'Thread_' in m[3]:
        main='main' in m[3] or 'com.apple.main' in l; stack=[]; continue
    if not main: continue
    while stack and stack[-1][0]>=d: stack.pop()
    names=[s[1] for s in stack]
    stack.append((d,name))
    if root and root not in name and not any(root in x for x in names): continue
    if root and root in name and not any(root in x for x in names): total+=n
    if name in names: continue
    inc[name]=inc.get(name,0)+n
if not root: total=max(inc.values())
print('total',total)
for k,v in sorted(inc.items(),key=lambda x:-x[1])[:int(sys.argv[3]) if len(sys.argv)>3 else 45]: print(f'{v:6d} {100*v/total:5.1f}%  {k[:110]}')
print('-- self')
stack=[];selfc={};main=False;prev=None
def flush(p):
    pass
seq=[]
for l in lines:
    m=re.match(r'^([ +!:|]*)(\d+) (.*?)(?:  \(in .*)?$',l)
    if not m: continue
    if 'Thread_' in m[3]: main='com.apple.main' in l; seq.append((0,0,'',False)); continue
    if main: seq.append((len(m[1]),int(m[2]),re.sub(r'\(.*','',m[3].replace('(anonymous namespace)::','')).strip(),True))
st=[]
def close(e):
    n=e[1]-e[3]
    if n>0 and (not root or root in e[2] or any(root in x[2] for x in st)): selfc[e[2]]=selfc.get(e[2],0)+n
for d,n,name,ok in seq+[(0,0,'',False)]:
    while st and st[-1][0]>=d: close(st.pop())
    if not ok: continue
    if st: st[-1][3]+=n
    st.append([d,n,name,0])
for k,v in sorted(selfc.items(),key=lambda x:-x[1])[:16]: print(f'{v:6d} {100*v/total:5.1f}%  {k[:90]}')
