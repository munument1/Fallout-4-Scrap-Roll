import struct,zlib,os
def subs(b):
    q=0;big=None
    while q+6<=len(b):
        s=b[q:q+4];l=struct.unpack_from('<H',b,q+4)[0];q+=6
        if s==b'XXXX': big=struct.unpack_from('<I',b,q)[0];q+=l;continue
        if big is not None:l=big;big=None
        yield s.decode('latin1'),b[q:q+l];q+=l
def recs(path,want):
    with open(path,'rb') as f:
        h=f.read(24);f.seek(struct.unpack_from('<I',h,4)[0],1);size=os.path.getsize(path)
        while f.tell()<size:
            h=f.read(24)
            if len(h)<24:break
            n=struct.unpack_from('<I',h,4)[0];lab=h[8:12].decode('latin1')
            if lab not in want:f.seek(n-24,1);continue
            d=f.read(n-24);p=0
            while p<len(d):
                sig=d[p:p+4]
                if sig==b'GRUP':p+=24;continue
                ds,fl,fid=struct.unpack_from('<III',d,p+4);ver=struct.unpack_from('<H',d,p+20)[0];b=d[p+24:p+24+ds];p+=24+ds
                if fl&0x40000:b=zlib.decompress(b[4:])
                yield sig.decode(),fid,fl,ver,b
