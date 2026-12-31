"""Independent vector timeline inspector for the collector offering.
Run python -B test/collect/inspect_sky.py [frame numbers] after building.
No source geometry is used to render frames. Read only the resulting SWF.
"""
from pathlib import Path
from struct import unpack_from
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import hashlib

ROOT=Path(__file__).resolve().parents[2]/'build/collect/preview'
SUPERSAMPLE = 2
I=np.eye(3)


class Bits:
    def __init__(self,raw,p=0):
        self.raw=raw
        self.p=p*8

    def read(self,n,signed=False):
        if not n: return 0
        i=self.p>>3
        self.p+=n
        j=self.next()
        v=int.from_bytes(self.raw[i:j],'big')>>(j*8-self.p)&((1<<n)-1)
        return v-(1<<n) if signed and v>>(n-1) else v

    def next(self):
        return (self.p+7)>>3

    def matrix(self):
        if self.read(1):
            w=self.read(5)
            sx,sy=[self.read(w,True)/65536 for _ in range(2)]
        else:
            sx=sy=1.
        if self.read(1):
            w=self.read(5)
            r0,r1=[self.read(w,True)/65536 for _ in range(2)]
        else:
            r0=r1=0.
        w=self.read(5)
        x,y=[self.read(w,True)/20 for _ in range(2)]
        return np.array([[sx,r1,x],[r0,sy,y],[0.,0.,1.]])

    def rect(self):
        n=self.read(5)
        return [self.read(n,True)/20 for _ in range(4)]


def read_place(body,active,library):
    assert body[0] in (6,14)
    lane,key=unpack_from('<HH',body,1)
    assert key in library and lane not in active
    m=Bits(body,5)
    matrix=m.matrix()
    c=Bits(body,m.next())
    opacity=1.
    if body[0]&8:
        assert c.read(2)==1
        n=c.read(4)
        assert [c.read(n, True) for _ in range(3)]==[256]*3
        opacity=c.read(n,True)/256.
        assert 0<=opacity<=1
    assert c.next()==len(body)
    active[lane]=(key,matrix,opacity)


def decode_shape(body):
    b=Bits(body,2)
    bounds=b.rect()
    i=b.next()
    assert body[i]==1
    kind=body[i+1]
    i+=2
    if kind==0:
        color=np.array(list(body[i:i+4]),np.float32)
        gradient=None
        i+=4
    else:
        assert kind in (16,18)
        b=Bits(body,i)
        gradient=b.matrix()
        i=b.next()
        n=body[i]
        assert 2<=n<=8
        rows=np.frombuffer(body[i+1:i+1+n*5],np.uint8).reshape(n,5)
        color=np.zeros((256,4),np.float32)
        for j in range(4):
            color[:,j]=np.interp(np.arange(256),rows[:,0],rows[:,1+j])
        i+=1+n*5
    assert body[i:i+2]==b'\0\x10'
    p=Bits(body,i+2)
    rings=[]
    while True:
        if p.read(1):
            assert p.read(1)
            w=p.read(4)+2
            assert p.read(1)
            x+=p.read(w,True)
            y+=p.read(w,True)
            rings[-1].append((x/20,y/20))
        else:
            q=p.read(5)
            if q==0: break
            assert q==5
            w=p.read(5)
            x=p.read(w,True)
            y=p.read(w,True)
            assert p.read(1)
            rings.append([(x/20,y/20)])
    assert p.next()==len(body)
    for r in rings: assert len(r)>=4 and r[-1]==r[0]
    a,b,c,d=bounds
    return kind, np.array([[a,c],[a,d],[b,d],[b,c]]), [np.array(r) for r in rings],gradient,color


def tags(data,p=0):
    while p<len(data):
        head=unpack_from('<H',data,p)[0]
        p+=2
        kind,size=divmod(head,64)
        if size==63:
            size=unpack_from('<I',data,p)[0]
            p+=4
        assert p+size<=len(data)
        yield kind,data[p:p+size]
        p+=size
        if kind==0:
            assert p==len(data)
            return
    raise ValueError('Missing End tag')


def decode(data):
    assert data[:4]==b'FWS\x0f' and unpack_from('<I',data,4)[0]==len(data)
    b=Bits(data,8)
    assert b.rect()==[0,1280,0,720]
    rate,count=unpack_from('<HH',data,b.next())
    assert rate==60*256 and count==253+720
    library={}
    active={}
    frames=[]
    for k,d in tags(data,b.next()+4):
        if k in (32,39):
            key=unpack_from('<H',d)[0]
            assert key not in library
            if k==32:
                library[key]=decode_shape(d)
            else:
                assert unpack_from('<H',d,2)[0]==1
                stack={}
                for sub,body in tags(d,4):
                    if sub==26: read_place(body,stack,library)
                    else: assert sub in (0,1)
                library[key]=list(stack.values())
        elif k==26:
            read_place(d,active,library)
        elif k==28:
            active.pop(unpack_from('<H',d)[0])
        elif k==1:
            frames.append([active[n] for n in sorted(active)])
        else:
            assert k in (0,9,69)
    assert count==len(frames)
    assert not frames[0] and all(not frame for frame in frames[252:])
    assert all(frame for frame in frames[2:250])
    print('Validated',len(library),'symbols',len(frames),'frames',len(data),'bytes',hashlib.sha256(data).hexdigest())
    return library,frames


def render(library,frame,s=SUPERSAMPLE):
    import cv2
    # Framebuffer prefilled with neutral grey gameplay to check transparency.
    h,w=720*s,1280*s
    dst=np.empty((h,w,3),np.float32)
    dst[:]=[95,105,100]

    def draw(layers,world,alpha):
        for key,m,a in layers:
            item=library[key]
            view=world@m
            fade=alpha*a
            if isinstance(item,list):
                draw(item,view,fade)
                continue
            kind,bounds,rings,gradient,color=item
            coords=bounds@view[:2,:2].T+view[:2,2]
            x0,y0=np.maximum(0,np.floor(coords.min(axis=0))-1).astype(int)
            x1,y1=np.minimum([w,h],np.ceil(coords.max(axis=0))+2).astype(int)
            if x1<=x0 or y1<=y0: continue
            patch=dst[y0:y1,x0:x1]
            contours=[np.rint((v@view[:2,:2].T+view[:2,2]-[x0,y0])*16).astype(np.int32) for v in rings]
            mask=np.zeros((y1-y0,x1-x0),np.uint8)
            cv2.fillPoly(mask,contours,255,shift=4)
            if kind:
                m=np.linalg.inv(view@gradient).astype('f')
                gx=np.arange(x0,x1,dtype='f')[None,:]
                gy=np.arange(y0,y1,dtype='f')[:,None]
                px=m[0,0]*gx+m[0,1]*gy+m[0,2]
                if kind==18:
                    py=m[1,0]*gx+m[1,1]*gy+m[1,2]
                    r=cv2.magnitude(px,py)*(255./819.2)
                else: r=(px+819.2)*(127.5/819.2)
                pix=color[np.clip(r,0.,255.).astype('u1')]
                blend=(pix[:,:,3]*mask*(fade/65025.))[:,:,None]
                patch+=(pix[:,:,:3]-patch)*blend
            elif len(rings)>12 and mask.size>100000:
                z=mask!=0
                patch[z]+=(color[:3]-patch[z])*(color[3]*fade/255)
            else:
                patch+=(color[:3]-patch)*(mask[:,:,None]*(fade*color[3]/65025.)).astype('f')
    draw(frame,np.diag([s,s,1.]),1.)
    canvas=np.clip(dst,0,255).astype('uint8')
    if s>1:
        canvas=cv2.resize(canvas,(1280,720),interpolation=cv2.INTER_AREA)
    return Image.fromarray(canvas)


if __name__=='__main__':
    lib,frames=decode((ROOT/'sky.swf').read_bytes())
    wanted=list(map(int,sys.argv[1:])) or [23,45,67,91,108,127,154,182,205,223,237,253]
    cols=min(3,len(wanted))
    sheet=Image.new('RGB',(432*cols,265*((len(wanted)+cols-1)//cols)),(17,22,39))
    draw=ImageDraw.Draw(sheet)
    for i,n in enumerate(wanted):
        img=render(lib,frames[n-1],2 if len(wanted)<5 else 1)
        img.save(ROOT/f'frame-{n:03}.png')
        print('Rendered',n,flush=True)
        x,y=432*(i%cols),265*(i//cols)
        sheet.paste(img.resize((432,243),Image.Resampling.LANCZOS),(x,y))
        draw.text((x+8,y+244),f'#{n}   {(n-1)/60:.2f}s',(190,229,246))
    if len(wanted)>1: sheet.save(ROOT/'preview.png')
