import struct
class Nif:
    def __init__(s,b):
        s.raw=b; i=b.index(b'\n')+1; s.head=b[:i]
        s.ver,s.endian,s.uv,s.nb,s.bs=struct.unpack_from('<IBIII',b,i); i+=17
        s.exp=[]
        for _ in range(4 if s.bs>=130 else 3):
            l=b[i]; s.exp.append(b[i+1:i+1+l]); i+=1+l
        n,=struct.unpack_from('<H',b,i); i+=2; T=[]
        for _ in range(n):
            l,=struct.unpack_from('<I',b,i); T.append(b[i+4:i+4+l].decode()); i+=4+l
        ti=struct.unpack_from(f'<{s.nb}H',b,i); i+=2*s.nb
        sz=struct.unpack_from(f'<{s.nb}I',b,i); i+=4*s.nb
        ns,mx=struct.unpack_from('<II',b,i); i+=8; s.str=[]
        for _ in range(ns):
            l,=struct.unpack_from('<I',b,i); s.str.append(b[i+4:i+4+l].decode('latin1')); i+=4+l
        ng,=struct.unpack_from('<I',b,i); i+=4+4*ng
        s.types=[T[k&0x7fff] for k in ti]; s.b=[]
        for z in sz: s.b.append(b[i:i+z]); i+=z
        s.foot=b[i:]
    def write(s):
        T=list(dict.fromkeys(s.types)); o=bytearray(s.head)+struct.pack('<IBIII',s.ver,s.endian,s.uv,len(s.b),s.bs)
        for e in s.exp:o+=bytes([len(e)])+e
        o+=struct.pack('<H',len(T))
        for t in T:o+=struct.pack('<I',len(t))+t.encode()
        o+=b''.join(struct.pack('<H',T.index(t)) for t in s.types)+b''.join(struct.pack('<I',len(x)) for x in s.b)
        o+=struct.pack('<II',len(s.str),max(map(len,s.str)))
        for t in s.str:o+=struct.pack('<I',len(t))+t.encode('latin1')
        return bytes(o+struct.pack('<I',0)+b''.join(s.b)+s.foot)
