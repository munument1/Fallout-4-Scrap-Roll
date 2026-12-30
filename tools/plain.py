"""Build the five round Fallout 4 display meshes in one pass with make().

Dependencies are Python 3.14, NumPy and Pillow, plus this project's kit.py,
geometry.py, nif.py, models.py and polar.py. No game installation, preview
renderer or additional geometry libraries are needed for the production build.
Run python tools/polar.py --render separately for the optional UV comparison.
"""
from functools import lru_cache
from kit import Model,X,SIZE,put,sha,save,QA,ROOT
from models import ell
from nif import Nif
import struct
import numpy as np

RADII={'Core':16.,'CoreLarge':64.,'Salvage':64.,'Furniture':64.,'District':128.}
COLOR=(134.5/512,195.5/512)

@lru_cache(maxsize=4)
def reference(skin):
    """The original 16-unit Core and the old UV layout for comparison only."""
    m=Model(skin)
    mat="Orange" if skin=="Core" else skin
    old=SIZE[mat]
    try:
        SIZE[mat]=1
        ell(m,mat,X*0,16.,72,36,photo=True)
    finally:SIZE[mat]=old
    nif=Nif(m.compile())
    assert nif.types==['NiNode','BSTriShape','BSLightingShaderProperty','BSShaderTextureSet']
    shape=bytearray(nif.b[1])
    offset=struct.calcsize("<IIiI3f9ffi4f3iQ")
    nt,nv,length=struct.unpack_from('<IHI',shape,offset)
    assert nt==5040 and nv*28+nt*6==length==len(shape)-offset-10
    surface=np.ndarray((nv,3),'<f4',buffer=shape,offset=offset+10,strides=(28,4))
    norm=np.linalg.norm(surface,axis=1)
    assert float(np.max(np.abs(norm-16)))<.00001
    uv=np.ndarray((nv,2),'<f2',buffer=shape,offset=offset+26,strides=(28,2))
    if skin=="Core":
        # Use one color sample of the already authored orange enamel. Tangents use the original
        # analytic sphere parameterization. No painted pattern, trim, rivets or relief survives.
        uv[:]=COLOR
        assert np.unique(uv,axis=0).shape[0]==1
    else:
        assert np.ptp(uv[:,0])>=0.99 and np.ptp(uv[:,1])>=0.99
    nif.b[1]=bytes(shape)
    b=nif.write()
    assert Nif(b).write()==b
    return b

def sphere(skin):
    """Return one production NIF and the metrics verified on its final buffer."""
    radius=RADII[skin]
    plain=skin in ('Core','CoreLarge')
    mat='Orange' if plain else skin
    if plain:
        data=reference('Core')
    else:
        from polar import compact_sphere
        data=compact_sphere(skin)
    f=Nif(data)
    assert f.types==['NiNode','BSTriShape','BSLightingShaderProperty','BSShaderTextureSet']
    if skin=='CoreLarge':
        f.str[0]='ScrapRoll_CoreLarge'
        f.str[f.str.index('Core:0')]='CoreLarge:0'
    assert f.str[0]=='ScrapRoll_'+skin
    assert 'Materials\\ScrapRoll\\'+mat+'.bgsm' in f.str
    assert struct.unpack_from('<iIi',f.b[0],68)==(-1,1,1)
    identity=(0.,0.,0.,1.,0.,0.,0.,1.,0.,0.,0.,1.,1.)
    assert struct.unpack_from('<13f',f.b[0],16)==identity
    shape=bytearray(f.b[1])
    assert struct.unpack_from('<13f',shape,16)==identity
    assert struct.unpack_from('<i',shape,68)[0]==-1
    nt,nv,size=struct.unpack_from('<IHI',shape,108)
    assert nt==5040 and size==len(shape)-118==28*nv+6*nt
    p=np.ndarray((nv,3),'<f4',shape,118,(28,4))
    uv=np.ndarray((nv,2),'<f2',shape,134,(28,2))
    bounds=np.ndarray((4,),'<f4',shape,72)
    # Bake only the positions and the local bounding sphere. The transforms,
    # UVs, normal and tangent frames and the triangle indices stay unchanged.
    if radius!=16.:
        p*=radius/16.
        bounds*=radius/16.
    r=np.linalg.norm(p.astype(float),axis=1)
    assert np.max(np.abs(r-radius))<1.e-5
    assert np.linalg.norm(p-bounds[:3],axis=1).max()<=bounds[3]
    assert radius<bounds[3]<radius+.41
    assert np.max(abs(bounds[:3]))<1.e-6
    count=len(np.unique(uv,axis=0))
    if plain:
        assert count==1 and np.all(uv==np.array(COLOR,'<f2'))
    else:
        assert count>2500 and np.all(np.isfinite(uv))
        assert len(np.unique(uv[p[:,2]==radius],axis=0))==1
        assert len(np.unique(uv[p[:,2]==-radius],axis=0))==1
    f.b[1]=bytes(shape)
    b=f.write()
    assert Nif(b).write()==b
    if skin=='Core':assert b==data
    return b,dict(skin=skin,material=mat,vertices=nv,triangles=nt,batches=1,
                  radius=[float(r.min()),float(r.max())],nativeRadius=radius,
                  boundingSphere=bounds.tolist(),rootScale=1.,uniqueUV=count,
                  projection='solid color' if plain else 'conformal belt with two object outlines',
                  sha256=sha(b))

def make():
    out=ROOT/'build/Spheres'
    records=[]
    for name in RADII:
        b,report=sphere(name)
        put(out/(name+'.nif'),b)
        records.append(report)
    save(QA/'smooth-spheres.json',records)
    return out

if __name__=='__main__':
    print(make())
