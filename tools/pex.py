"""Fallout 4 Papyrus 3.9 reader used by the door regression tests.
Only game signatures, our own compiled script, and call shapes are needed."""
import struct
class Id(str):pass
OPS="Nop IAdd FAdd ISub FSub IMul FMul IDiv FDiv IMod Not INeg FNeg Assign Cast CmpEq CmpLt CmpLte CmpGt CmpGte Jmp JmpT JmpF CallMethod CallParent CallStatic Return StrCat PropGet PropSet ArrayCreate ArrayLength ArrayGetElement ArraySetElement ArrayFindElement ArrayRFindElement Is StructCreate StructGet StructSet ArrayFindStruct ArrayRFindStruct ArrayAdd ArrayInsert ArrayRemoveLast ArrayRemove ArrayClear".split()
ARGS=[0]+[3]*9+[2]*5+[3]*5+[1,2,2,3,2,3,1,3,3,3,2,2,3,3,4,4,3,1,3,3,5,5,3,3,1,3,1]
class Pex:
    def read(self,fmt):
        x,=struct.unpack_from("<"+fmt,self.b,self.pos)
        self.pos+=struct.calcsize("<"+fmt)
        return x
    def skip(self,n):self.pos+=n
    def count(self):return range(self.read("H"))
    def text(self):
        n=self.read("H");s=self.b[self.pos:self.pos+n].decode('utf8','replace');self.pos+=n;return s
    def st(self):return self.strings[self.read("H")]
    def val(self):
        kind=self.read("B")
        if kind==0:return None
        if kind==1:return Id(self.st())
        if kind==2:return self.st()
        if kind in (3,4,5):return self.read({3:"i",4:"f",5:"?"}[kind])
        raise ValueError((kind,self.pos))
    def function(self):
        out=self.st();self.skip(7)
        params=[(self.st(),self.st()) for _ in self.count()]
        tmp=[(self.st(),self.st()) for _ in self.count()]
        code=[]
        for _ in self.count():
            op=self.read("B")
            args=[self.val() for i in range(ARGS[op])]
            if op in (23,24,25):args.extend(self.val() for i in range(self.val()))
            code.append((OPS[op],args))
        return out,params,tmp,code
    def __init__(self,b):
        self.b=b;self.pos=0
        assert self.read("I")==0xfa57c0de and self.read("B")==3 and self.read("B")==9 and self.read("H")==2
        self.time=self.read("Q");self.header=[self.text() for _ in range(3)]
        self.strings=[self.text() for _ in self.count()]
        if self.read("B"):
            self.skip(8)
            for fixed in (7,10,4):
                for _ in self.count():self.skip(fixed);self.skip(self.read("H")*2)
        self.flags=[(self.st(),self.read("B")) for _ in self.count()]
        assert self.read("H")==1
        self.name=self.st();self.skip(4)
        self.parent=self.st();self.skip(9)
        for _ in self.count():
            self.st()
            for j in self.count():self.skip(8);self.val();self.skip(3)
        self.variables={}
        for _ in self.count():
            name=self.st();t=self.st();self.skip(4);v=self.val();self.skip(1)
            self.variables[name]=(t,v)
        self.properties={}
        for _ in self.count():
            name=self.st();t=self.st();self.skip(6);flags=self.read("B")
            var=self.st() if flags&4 else None
            if var is None:
                if flags&1:self.function()
                if flags&2:self.function()
            self.properties[name]=(t,var)
        self.functions={}
        for _ in self.count():
            state=self.st()
            for j in self.count():
                name=self.st();self.functions[(state+'.' if state else '')+name]=self.function()
        assert self.pos==len(b),(self.name,self.pos,len(b))
