"""python3 work/es/such.py JAPANESE-REGEX [SPANISH-REGEX [-v]] [width]: texts whose Japanese and Spanish match"""
import sys,glob,os,re,json
sys.dont_write_bytecode=True
sys.path.insert(0,'tools'); import check_spanish as c
i=json.load(open('work/es/index.json')); a={}
for b in sorted({os.path.basename(f).split('.')[0] for f in glob.glob('work/es/out/*.txt')}): a.update(c.answers(b)[0])
j=re.compile(sys.argv[1]); s=re.compile(sys.argv[2],re.I) if len(sys.argv)>2 and sys.argv[2] else None; v='-v' in sys.argv
n=0
for k,x in i.items():
    if k in a and j.search(x['jp']) and (s is None or bool(s.search(a[k]))!=v):
        t=a[k].replace('\n',' '); m=s.search(t) if s and not v else None
        p=max(0,m.start()-60) if m else 0
        print(k,x['batch'],'|',t[p:p+int(os.environ.get('W',130))]); n+=1
print(n)
