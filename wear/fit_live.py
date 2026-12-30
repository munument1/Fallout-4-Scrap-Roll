"""Measure live-face clearance privately against installed base head shapes.
Nothing from the game is extracted. Only scalar margins and counts are recorded.
"""
from costume import *

def hat_surface():
    f=nif.Nif((MESHES/'Helmet.nif').read_bytes())
    b=f.b[2]
    nt,nv,sz=struct.unpack_from('<IHI',b,108)
    p=np.ndarray((nv,3),'<f2',b,118,(32,2)).astype(float)
    t=np.ndarray((nt,3),'<u2',b,118+32*nv)
    return p[t[:models.DRUM_TRIANGLES]]

def front(samples,shell):
    # Rasterize +Y depth at each measured X/Z sample.
    depth=np.full(len(samples),-1e6)
    for a,b,d in shell:
        u,v=b-a,d-a
        det=u[0]*v[2]-u[2]*v[0]
        if abs(det)<1.e-10:continue
        dx=samples[:,0]-a[0]
        dz=samples[:,2]-a[2]
        alpha=(dx*v[2]-dz*v[0])/det
        beta=(dz*u[0]-dx*u[2])/det
        hit=(alpha>=-1.e-6)&(beta>=-1.e-6)&(alpha+beta<=1.000001)
        depth[hit]=np.maximum(depth[hit],a[1]+alpha[hit]*u[1]+beta[hit]*v[1])
    assert np.all(depth>-500.)
    return depth

def samples(archive,name):
    n=nif.Nif(archive.get('meshes/actors/character/characterassets/'+name+'.nif'))
    xyz=[]
    for kind,b in zip(n.types,n.b):
        if kind not in ('BSTriShape','BSSubIndexTriShape'):continue
        ofs=4*struct.unpack_from('<I',b,4)[0]
        nt,nv,size=struct.unpack_from('<IHI',b,108+ofs)
        stride=(size-6*nt)//nv
        desc=struct.unpack_from('<Q',b,100+ofs)[0]
        fmt='<f4' if desc&(1<<54) else '<f2'
        xyz.append(np.ndarray((nv,3),fmt,b,118+ofs,(stride,np.dtype(fmt).itemsize)).astype(float))
    return np.vstack(xyz)

def test():
    shell=hat_surface()
    archive=BA2(GAME/'Fallout4 - Meshes.ba2')
    report={'scope':'Numeric depth tests using local base heads. No exported game geometry. Character presets, expressions, additional equipment and custom face meshes can change fit.'}
    for sex in ('male','female'):
        head=samples(archive,'base'+sex+'head')
        eyes=samples(archive,'faceparts/'+sex+'eyes')
        crown=samples(archive,'faceparts/'+sex+'headrear')
        x,y,z=head.T
        tests={'eyes':eyes,'nose':head[(abs(x)<.85)&(z>-.8)&(z<2.0)&(y>8.)],
               'mouth':head[(abs(x)<2.3)&(z>-4.)&(z<-.81)&(y>6.6)],
               'chin':head[(abs(x)<1.45)&(z>-6.3)&(z<-4.)&(y>6.)],
               'cheeks':head[(abs(x)>2.75)&(abs(x)<4.75)&(z>-2.5)&(z<1.9)&(y>5.25)],
               'forehead':head[(abs(x)<3.6)&(z>4.)&(z<7.)&(y>5.8)],
               'ears':head[abs(x)>5.91],'crown':crown[crown[:,2]>7.]}
        out={}
        for key,points in tests.items():
            gap=points[:,1]-front(points,shell)
            assert len(gap)>0
            if key in ('ears','crown'):assert gap.max()<0.,(sex,key,gap.max())
            else:assert gap.min()>0.,(sex,key,gap.min())
            out[key]=dict(samples=len(gap),visible=int((gap>0.).sum()),min_margin=round(float(gap.min()),3),max_margin=round(float(gap.max()),3))
        report[sex]=out
        print(sex,out)
    archive.f.close()
    save(ROOT/'wear/live-face.json',report)
if __name__=='__main__':test()
