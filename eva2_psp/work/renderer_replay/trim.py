import struct,sys,os
for name in sys.argv[1:]:
    size=os.path.getsize(name); f=open(name,'r+b'); f.seek(4); n=struct.unpack('I',f.read(4))[0]; at=8+n+(34<<20); i=0
    while True:
        f.seek(at); h=f.read(24)
        if len(h)<24: break
        k,a,b,c,d,p=struct.unpack('6I',h)
        if k==99: print(name,'whole',i); at=None; break
        if at+24+p*4100>size: break
        at+=24+p*4100; i+=1
    if at is not None: f.truncate(at); f.seek(at); f.write(struct.pack('6I',99,0,0,0,0,0)); print(name,'trimmed after',i)
