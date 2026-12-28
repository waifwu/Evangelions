import struct,csv,collections,sys
csv.field_size_limit(10**9)
sys.path.insert(0,'tools')
import add_scenarios as A
def load(path): return open(path,'rb').read()
def relocs(b):
    """-> words: {address: target}, code: {target: [(hi,lo)]}; addresses with load address 0"""
    segs=[struct.unpack_from('<8I',b,struct.unpack_from('<I',b,28)[0]+32*i) for i in range(struct.unpack_from('<H',b,44)[0])]
    base=[s[2] for s in segs]
    off=lambda a: a+0x80
    u=lambda a: struct.unpack_from('<I',b,off(a))[0]
    shoff,=struct.unpack_from('<I',b,0x20); n,=struct.unpack_from('<H',b,0x30)
    words={}; code=collections.defaultdict(list); jumps=0
    for i in range(n):
        h=struct.unpack_from('<10I',b,shoff+40*i)
        if h[1] not in (9,0x700000a0): continue
        rows=[struct.unpack_from('<II',b,h[4]+8*k) for k in range(h[5]//8)]
        his=[]
        for r,(o,info) in enumerate(rows):
            t,ob,ab=info&0xff,info>>8&0xff,info>>16&0xff
            at=o+base[ob]
            if t==2: words[at]=u(at)+base[ab]
            elif t==5:
                if his and his[-1][2]: his=[]
                his.append([at,ab,False])
            elif t==6:
                lo=u(at)&0xffff; lo=lo-0x10000 if lo&0x8000 else lo
                for x in his:
                    x[2]=True
                    code[((u(x[0])&0xffff)<<16)+lo+base[ab]].append((x[0],at))
    return words,code
if __name__=='__main__':
    b=load('psp-web-recomp/games/eva2psp/root/EBOOT.BIN')
    words,code=relocs(b)
    print(len(words),len(code))
    into=collections.defaultdict(list)
    for a,t in words.items(): into[t].append(a)
    rows=list(csv.DictReader(open('build/report/program_english.csv',encoding='utf-8-sig')))
    c=collections.Counter(); ex=collections.defaultdict(list)
    for r in rows:
        a=int(r['offset'],16)-0x80
        k=('data' if a in into else '')+('code' if a in code else '')
        c[k or 'none']+=1; ex[k or 'none'].append((hex(a),r['text'][:30],r['room']))
    print(c)
    for k in ex: print(k,ex[k][:3],ex[k][len(ex[k])//2:len(ex[k])//2+25])
