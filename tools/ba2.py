import struct,zlib,sys,re,pathlib
class BA2:
    def __init__(s,p):
        s.f=open(p,'rb'); m,v,t,n,off=struct.unpack('<4sI4sIQ',s.f.read(24)); s.v=v; s.t=t
        assert m==b'BTDX' and t==b'GNRL',(m,t)
        raw=s.f.read(36*n); s.e=[struct.unpack_from('<I4sIIQIII',raw,36*i) for i in range(n)]
        s.f.seek(off); s.names=[]
        for i in range(n):
            l,=struct.unpack('<H',s.f.read(2)); s.names.append(s.f.read(l).decode('latin1').replace('/','\\').lower())
        s.ix={a:i for i,a in enumerate(s.names)}
    def get(s,name):
        e=s.e[s.ix[name.lower().replace('/','\\')]]; s.f.seek(e[4]); return zlib.decompress(s.f.read(e[5])) if e[5] else s.f.read(e[6])
