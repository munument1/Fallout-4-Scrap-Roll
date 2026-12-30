"""Independent writer for little-endian, 64-bit, 2014.1 Havok spline clips.

The writer accepts only authored transform tracks. It has no game file input.
"""
from dataclasses import dataclass
from math import sqrt
from struct import pack, pack_into

# Public binary format identifiers, class layout checksums and string table.
CLASS_IDS = {
    'hkClass': 0x33D42383, 'hkClassMember': 0xB0EFA719,
    'hkClassEnum': 0x8A3609CF, 'hkClassEnumItem': 0xCE6F8A6C,
    'hkRootLevelContainer': 0x2772C11E, 'hkaAnimationContainer': 0x26859F4C,
    'hkaSplineCompressedAnimation': 0x8C3B5F7E, 'hkaDefaultAnimatedReferenceFrame': 0x60F8E0B8,
    'hkaAnimationBinding': 0x0FAF9150, 'hkMemoryResourceContainer': 0x1DE13A73,
}

def pad(b, multiple=16, fill=0):
    b.extend(bytes([fill])*(-len(b)%multiple))

def q40(q):
    """Pack three signed 12-bit components and identify the omitted component."""
    assert abs(sum(v*v for v in q)-1)<1e-6
    dominant=max(range(4),key=lambda i:abs(q[i]))
    bits=dominant<<36 | (q[dominant]<0)<<38
    values=[v for j,v in enumerate(q) if j!=dominant]
    for i,v in enumerate(values):
        n=round(2047*(sqrt(2)*v+1))
        assert 0<=n<=4094
        bits|=n<<(12*i)
    return int(bits).to_bytes(5,'little')

@dataclass(frozen=True)
class Track:
    bone: int
    position: tuple
    rotations: tuple

def block(tracks, times):
    """One compressed block, 16-bit translation precision and 40-bit rotations."""
    masks=bytearray()
    data=bytearray()
    for track in tracks:
        assert len(track.rotations)==len(times)
        xyz=track.position
        tmask=sum((abs(v)>1e-6)<<i for i,v in enumerate(xyz))
        for i,v in enumerate(xyz):
            if tmask & (1<<i):
                data.extend(pack('<f',v))
        samples=[q40(q) for q in track.rotations]
        if len(set(samples))==1:
            rmask=0x0F
            data.extend(samples[0])
        else:
            # Degree-one B-spline. Endpoint knots have multiplicity two.
            rmask=0xF0
            data.extend(pack('<HB',len(samples)-1,1))
            data.extend(bytes([0,*times,times[-1]]))
            data.extend(b''.join(samples))
        pad(data,4)
        masks.extend((0x45,tmask,rmask,0))
    blob=masks+data
    float_track_offset=len(blob)
    pad(blob)
    return blob,float_track_offset

def section(name,base,offsets):
    assert len(offsets)==6
    return pack('<19sB7I',name.encode(),255,base,*offsets)+bytes([255])*16

class Pack:
    def __init__(self):
        self.data=bytearray()
        self.virtual=[]
        self.locals=[]
        self.globals=[]

    def alloc(self,count,cls=None):
        pad(self.data)
        offset=len(self.data)
        if cls:
            self.virtual.append((offset,cls))
        self.data.extend(bytes(count))
        return offset

    def write(self,offset,fmt,*values):
        pack_into('<'+fmt,self.data,offset,*values)

    def string(self,ptr,s):
        raw=s.encode('ascii')+b'\0'
        at=self.alloc(len(raw))
        self.data[at:at+len(raw)]=raw
        self.locals.append((ptr,at))

    def array(self,ptr,n=0,stride=1):
        self.write(ptr+8,'II',n,n|0x80000000)
        if n:
            at=self.alloc(n*stride)
            self.locals.append((ptr,at))
            return at
        return None

    def finish(self):
        names=bytearray()
        offsets={}
        for name,signature in CLASS_IDS.items():
            names+=pack('<IB',signature,9)
            offsets[name]=len(names)
            names+=name.encode()+b'\0'
        pad(names,16,255)
        header=pack('<IIII4B5I16sIHH4I',0x57E0E057,0x10C0C010,0,11,8,1,0,1,3,2,0,0,
                    offsets['hkRootLevelContainer'],b'hk_2014.1.0-r1\0\xff',0,21,16,20,0,0,0)
        assert len(header)==80
        data=self.data
        pad(data)
        local=len(data)
        for start,target in self.locals:
            data+=pack('<II',start,target)
        pad(data,16,255)
        glob=len(data)
        for start,target in self.globals:
            data+=pack('<III',start,2,target)
        pad(data,16,255)
        virt=len(data)
        for start,cls in self.virtual:
            data+=pack('<III',start,0,offsets[cls])
        pad(data,16,255)
        end=len(data)
        h=header+section('__classnames__',272,[len(names)]*6)
        h+=section('__types__',272+len(names),[0]*6)
        h+=section('__data__',272+len(names),[local,glob,virt,end,end,end])
        return bytes(h+names+data)

def clip(tracks,times):
    assert list(times)==sorted(set(times)) and times[0]==0 and 1<=times[-1]<=255
    assert len(tracks)>0 and len(tracks)==len(set(t.bone for t in tracks))
    fps=30.
    n=len(tracks)
    duration=times[-1]/fps
    frames=times[-1]+1
    blob,foff=block(tracks,times)
    p=Pack()
    root=p.alloc(16,'hkRootLevelContainer')
    variants=p.array(root,2,24)
    p.string(variants,'Merged Animation Container')
    p.string(variants+8,'hkaAnimationContainer')
    p.string(variants+24,'Resource Data')
    p.string(variants+32,'hkMemoryResourceContainer')
    container=p.alloc(96,'hkaAnimationContainer')
    p.array(container+16)
    animated=p.array(container+32,1,8)
    bindings=p.array(container+48,1,8)
    p.array(container+64)
    p.array(container+80)
    a=p.alloc(176,'hkaSplineCompressedAnimation')
    p.write(a+16,'IfII',3,duration,n,0)
    annotations=p.array(a+40,n,24)
    # No game events, equipment commands or root motion.
    for j in range(n):
        p.string(annotations+j*24,'')
        p.array(annotations+j*24+8)
    p.write(a+56,'4I3f',frames,1,256,n*4,255/fps,fps/255,1/fps)
    p.write(p.array(a+88,1,4),'I',0)
    p.write(p.array(a+104,1,4),'I',foff)
    p.array(a+120)
    p.array(a+136)
    stream=p.array(a+152,len(blob))
    p.data[stream:stream+len(blob)]=blob
    reference=p.alloc(96,'hkaDefaultAnimatedReferenceFrame')
    p.write(reference+32,'9f',0.,0.,1.,0.,0.,1.,0.,0.,duration)
    p.array(reference+72,frames,16)
    binding=p.alloc(96,'hkaAnimationBinding')
    p.string(binding+16,'Root')
    bone_map=p.array(binding+32,n,2)
    p.write(bone_map,str(n)+'h',*(t.bone for t in tracks))
    p.array(binding+48)
    p.array(binding+64)
    resources=p.alloc(64,'hkMemoryResourceContainer')
    p.string(resources+16,'')
    p.array(resources+32)
    p.array(resources+48)
    p.globals=[(variants+16,container),(variants+40,resources),(animated,a),
               (bindings,binding),(a+32,reference),(binding+24,a)]
    return p.finish()
