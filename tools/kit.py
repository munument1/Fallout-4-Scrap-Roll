"""Local binary mesh helpers adapted from Party1Noodle's Commonwealth Gym and Old West tools."""
import numpy as np, struct, json, io, hashlib, math
import nif, geometry
from pathlib import Path
from math import *
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"build/Data"
QA=ROOT/"qa"
MOD="ScrapRoll"
P=struct.pack
def put(path,b):
    path.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(b,str): b=b.encode('utf8')
    if not path.exists() or path.read_bytes()!=b:
        tmp=path.with_name(path.name+'.new')
        tmp.write_bytes(b); tmp.replace(path)
    return path
def save(path,obj):return put(path,json.dumps(obj,ensure_ascii=False,indent=2,default=str)+'\n')
def sha(b):return hashlib.sha256(b if isinstance(b,bytes) else b.read_bytes()).hexdigest()
V=lambda *a:np.asarray(a,dtype=float)
I=np.eye(3)
X,Y,Z=I
SIDES=(-1,1)
def unit(v):
    d=float(v@v)
    if d<1.e-14:raise ValueError('degenerate direction')
    return v/sqrt(d)
def cross(a,b):
    return V(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def axes(x,y):
    x=unit(x);z=unit(cross(x,y))
    return np.column_stack((x,cross(z,x),z))
def rx(d):
    s,c=sin(radians(d)),cos(radians(d))
    return V((1,0,0),(0,c,-s),(0,s,c))
def ry(d):
    s,c=sin(radians(d)),cos(radians(d))
    return V((c,0,s),(0,1,0),(-s,0,c))
def rz(d):
    s,c=sin(radians(d)),cos(radians(d))
    return V((c,-s,0),(s,c,0),(0,0,1))
SIZE=dict(Enamel=48,Steel=37,Tread=55,Orange=40,Ivory=40,Visor=35,Flare=35,Salvage=1,Furniture=1,District=1,Asphalt=104,Concrete=92,Green=40,Gold=32,Rose=25)
RUNTIME_TEXTURES = {}
def maps(k):
    if k in RUNTIME_TEXTURES:
        return list(RUNTIME_TEXTURES[k])
    return [MOD+'/'+k+'_'+s+'.dds' for s in 'dns']
def bgsm(k):
    paths=maps(k)
    b=bytearray(63)
    struct.pack_into('<4sII5fBII',b,0,b'BGSM',2,3,0.,0.,1.,1.,1.,0,6,7)
    b[41]=128;b[43]=1;b[44]=1;struct.pack_into('<f',b,58,1.)
    for path in paths+['']*6:
        u=path.encode()+b'\0';b+=P('<I',len(u))+u
    q=bytearray(128);struct.pack_into('<f',q,2,2.)
    struct.pack_into('<fB12f',q,11,.30,1,1.,1.,1.,.9 if k=='Visor' else .77 if k=='Steel' else .55,1.,5.,*[-1.]*6)
    q[64]=1;struct.pack_into('<f',q,71,1.)
    q[78]=int(k=="HarborTown");q[80]=1;struct.pack_into('<3f',q,87,*([128/255]*3));struct.pack_into('<f',q,123,128/255)
    return bytes(b+q)
def shader(mat,empty,ts,tinted=False,receive=False):
    return P('<IIIiII4fi',0,mat,0,-1,0x80400301 if receive else 0x80400201,0x21 if tinted else 1,0,0,1,1,ts)+P('<4fII',0,0,0,1,empty,3)+P('<18f',1,0,1,1,1,1,.45,0,3.402823466e38,0,128/255,5,*([-1]*6))
def textures(k):
    names=['']*10
    for j,n in zip((0,1,7),maps(k)):names[j]='Textures\\'+n.replace('/','\\')
    return P('<I',10)+b''.join(P('<I',len(x))+x.encode() for x in names)
def dds(im,fmt):
    w,h=im.size;count=max(w,h).bit_length();blocks=[]
    for _ in range(count):
        buf=io.BytesIO();im.save(buf,'DDS',pixel_format='DXT1' if fmt==71 else 'BC5')
        blocks.append(buf.getvalue()[128 if fmt==71 else 148:])
        im=im.resize((max(1,im.width//2),max(1,im.height//2)),Image.Resampling.BOX)
    return P('<4s7I11x',b'DDS ',124,0xa1007,h,w,len(blocks[0]),0,count).ljust(76,b'\0')+P('<II4s5I5I5I',32,4,b'DX10',*([0]*5),0x401008,0,0,0,0,fmt,3,0,1,0)+b''.join(blocks)
def seamless(image):
    a=np.asarray(image,dtype=np.float32).copy()
    # Blend only the two outer margins on each axis of all three maps identically.
    # No unregistered texture detail may enter through this step.
    for axis in [0,1]:
        a=a.swapaxes(0,axis)
        for i in range(15):
            w=.5*(1.-i/15.)**2;u,v=a[i].copy(),a[-1-i].copy()
            a[i],a[-1-i]=(1-w)*u+w*v,(1-w)*v+w*u
        a=a.swapaxes(0,axis)
    return Image.fromarray(np.rint(a).astype('uint8'))
class Model:
    def __init__(self,name):
        self.name=name
        self.parts={};self.hits=[];self.serial=0
    def begin(self):
        self.serial+=1
        self.phase=V(self.serial*.217%1,self.serial*.381%1)
    def face(self,k,p,uv=None,norm=None):
        p=np.asarray(p,dtype=float)
        if norm is None:
            n=unit(cross(p[1]-p[0],p[2]-p[0]));norm=np.tile(n,(len(p),1))
        if uv is None:
            u=unit(p[1]-p[0]);v=cross(norm[0],u)
            uv=p@np.stack([u,v],axis=1)
        uv=np.array(uv)*V(1,-1)/SIZE[k]+self.phase
        uv-=np.floor(uv.mean(axis=0))
        self.parts.setdefault(k,[]).append((p,uv,np.asarray(norm)))
    def box(self,k,c,size,edge=.25,m=I,rad=0.):
        """Rounded corners, chamfered top and underside. Axis-aligned hull optional."""
        self.begin()
        c=np.array(c);w,d,h=V(*size)*.5;edge=min(edge,w*.38,d*.38,h*.55)
        rad=min(max(rad,1.7*edge,.04),w*.85,d*.85)
        n=4 if rad>=1.9 else 2 if rad>.65 else 1
        def contour(z,inset):
            pts=[]
            for j,(sx,sy)in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for t in range(n+1):
                    ang=(j+t/n)*pi*.5
                    pts.append((sx*(w-rad)+(rad-inset)*cos(ang),sy*(d-rad)+(rad-inset)*sin(ang),z))
            return np.array(pts)
        levels=[(-h,edge),(-h+edge,0),(h-edge,0),(h,edge)] if edge else [(-h,0),(h,0)]
        rings=[contour(z,i) for z,i in levels];side=np.cumsum(np.r_[0.,np.linalg.norm(np.roll(rings[1],-1,axis=0)-rings[1],axis=1)])
        for a,b in zip(rings,rings[1:]):
            for j in range(len(a)):
                q=(j+1)%len(a);vs=np.array((a[j],a[q],b[q],b[j]))
                self.face(k,c+vs@m.T,((side[j],a[j,2]),(side[j+1],a[q,2]),(side[j+1],b[q,2]),(side[j],b[j,2])))
        for ring in [rings[0][::-1],rings[-1]]:
            self.face(k,c+ring@m.T,ring[:,:2])
    def rod(self,k,a,b,r,n=16,bevel=.17,r2=None):
        self.begin()
        a=np.array(a,float);b=np.array(b,float);z=unit(b-a);length=np.linalg.norm(b-a)
        x=unit(cross(Y if abs(z[1])<.9 else X,z));y=cross(z,x)
        M=np.stack([x,y,z],axis=1)
        r2=r if r2 is None else r2
        t=min(r*.38,r2*.38,length*.27,bevel)
        profile=[(0.,r-t),(t,r),(length-t,r2),(length,r2-t)] if t>.0001 else [(0.,r),(length,r2)]
        theta=np.linspace(0,2*pi,n+1)
        ring=np.stack([np.cos(theta),np.sin(theta),np.zeros(n+1)],axis=1)
        rings=[a+z*h+ring@M.T*radius for h,radius in profile]
        # A single circumference for all rings prevents twisting at a taper.
        U=max(r,r2)*theta
        for ix,(lo,hi) in enumerate(zip(rings,rings[1:])):
            h0,r0=profile[ix];h1,r1=profile[ix+1]
            norm=(ring*(h1-h0)+Z*(r0-r1))@M.T
            norm=norm/np.linalg.norm(norm,axis=1,keepdims=True)
            for j in range(n):
                verts=[lo[j],lo[j+1],hi[j+1],hi[j]]
                self.face(k,verts,((U[j],h0),(U[j+1],h0),(U[j+1],h1),(U[j],h1)),None if n<=8 else norm[[j,j+1,j+1,j]])
        for j,s in ((0,-1),(-1,1)):
            self.face(k,rings[j][:-1][::s],ring[:-1,:2][::s]*profile[j][1])
    def spindle(self,k,center,axis,r,l,n=18,bevel=.15):
        v=unit(axis)*(.5*l);self.rod(k,center-v,center+v,r,n,bevel)
    def tris(self):
        for k,parts in self.parts.items():
            P0=[];UV=[];N=[]
            for p,uv,n in parts:
                indices=np.array([[0,j,j+1]for j in range(1,len(p)-1)])
                P0.append(p[indices]);UV.append(uv[indices]);N.append(n[indices])
            yield k,(np.concatenate(P0),np.concatenate(UV),np.concatenate(N))
    def bounds(self):
        a=np.concatenate([p for ps in self.parts.values()for p,_,_ in ps]+self.hits)
        return np.r_[np.floor(a.min(0)+.0001),np.ceil(a.max(0)-.0001)].astype(int).tolist()
    def compile(self):
        names=[MOD+'_'+self.name,'']
        def idx(word):
            if word not in names:names.append(word)
            return names.index(word)
        blocks=[];types=[]
        def add(typ,data):types.append(typ);blocks.append(data);return len(blocks)-1
        def node(name,coll,kids,extra=()):
            return (P('<II',name,len(extra))+b''.join(P('<i',x)for x in extra)+
                    P('<iI3f9ffiI',-1,0x0e,0,0,0,*I.flatten(),1.,coll,len(kids))+b''.join(P('<i',x)for x in kids))
        add('NiNode',b'');kids=[];extra=[]
        for j,(k,m) in enumerate(self.tris()):
            q=len(blocks);kids.append(q)
            key=idx(f'{self.name}:{j}')
            if m[2].shape[-1]==6 and np.all(m[2][:,:,3:]==1.):
                m=(m[0],m[1],m[2][:,:,:3])
            add('BSTriShape',geometry.loops(*m,key,q+1,full=True))
            add('BSLightingShaderProperty',shader(idx(f'Materials\\{MOD}\\{k}.bgsm'),1,q+2,m[2].shape[-1]==6,k=="HarborTown"))
            add('BSShaderTextureSet',textures(k))
        blocks[0]=node(0,-1,kids,extra)
        n=object.__new__(nif.Nif);n.head=b'Gamebryo File Format, Version 20.2.0.7\n'
        n.ver=0x14020007;n.endian=1;n.uv=12;n.bs=130
        n.exp=[b'Party1Noodle\0',b'\0',b'\0',b'\0'];n.types=types;n.str=names;n.b=blocks;n.foot=P('<ii',1,0)
        data=n.write();q=nif.Nif(data);assert q.write()==data
        return data
