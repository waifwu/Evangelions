import sys,glob,os,re
sys.path.insert(0,'tools'); import check_spanish as c
def lines(b):
    a=c.answers(b)[0]
    for l in open('work/es/in/%s.txt'%b,encoding='utf-8'):
        if l.startswith('#'): yield None,l.strip(),'',''; continue
        p=l.rstrip('\n').split('|')
        if len(p)>3 and p[0].isdigit(): yield int(p[0]),p[1],a.get(p[0],'?').replace('\n','/'),p[2]
if __name__=='__main__':
    b,x,y=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); n=int(sys.argv[4]) if len(sys.argv)>4 else 150; head=''
    for k,s,t,j in lines(b):
        if k is None: head=s; continue
        if x<=k<=y and t not in ('...','…'):
            if head: print(head); head=''
            print(k,s.replace('>anyone','>*'),'|',t[:n])
