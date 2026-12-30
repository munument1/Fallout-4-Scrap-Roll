"""Alternative single-batch sphere UVs. No changes to production meshes or texture files."""
from kit import *
from functools import lru_cache
from pathlib import Path
import sys

OUTPUT=ROOT/'build/Polar'
W,H=1774.,887.
LONGITUDES=72
RINGS=36
CAP=6

def disc(x,y,r,tilt=0.,scale=1.):
    return [(x+cos(a)*r,y+sin(a)*r*scale)for a in np.linspace(0.,2*pi,144,endpoint=False)]

# Object silhouettes are traced in the existing authored 1774-by-887 paintings.
# Each cap is a new UV island on the same BSTriShape and uses the same BGSM.
# Points are source image coordinates, left to right, top to bottom.
CUTS={
    'Salvage':[
        ('Fan',(317.,131.),27.,-82.,disc(317.,131.,126.)),
        ('Radio',(758.,615.),31.,24.,[
            (651,539),(776,530),(834,526),(849,529),(862,537),(872,552),
            (879,630),(880,662),(875,675),(860,681),(701,697),(677,697),
            (659,690),(647,673),(642,647),(641,585),(623,581),(615,569),(616,550),
            (624,542)])],
    'Furniture':[
        ('Refuse bin',(1153.,149.),28.,16.,[
            (1062,94),(1070,82),(1090,74),(1132,58),(1178,49),(1197,50),
            (1208,61),(1207,77),(1248,203),(1238,218),(1208,234),(1155,248),
            (1129,249),(1112,246),(1105,241),(1071,115),(1062,106)]),
        ('Armchair',(1219.,713.),32.,-95.,[
            (1065,690),(1068,675),(1087,654),(1120,636),(1164,634),(1192,558),
            (1208,536),(1228,531),(1258,537),(1326,568),(1359,588),(1369,609),
            (1362,631),(1337,687),(1324,721),(1333,729),(1336,752),(1324,778),
            (1304,821),(1282,844),(1261,852),(1190,833),(1090,804),(1068,785),
            (1066,758),(1075,732),(1098,703),(1100,690)])],
    'District':[
        ('Manhole cover',(860.,104.),27.,-25.,disc(860.,104.,60.)),
        ('Road slab',(882.,383.),31.,76.,[
            (751,367),(773,322),(800,288),(864,253),(928,240),(944,253),
            (942,270),(962,273),(977,302),(985,323),(1000,345),(1012,367),
            (1004,391),(999,420),(1010,450),(1004,487),(949,528),(906,523),
            (883,497),(835,496),(808,486),(780,503),(755,492),(744,465),
            (746,420),(762,399)])]
}

def arc_distance(angles,center,contour):
    """Ray intersection with an object boundary in the source image."""
    contour=np.asarray(contour,float)-np.asarray(center)
    q=contour[None,:,:]
    edge=np.roll(q,-1,axis=1)-q
    ray=np.stack((np.cos(angles),np.sin(angles)),axis=1)[:,None,:]
    def det2(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]
    den=det2(ray,edge)
    den=np.where(abs(den)<1.e-11,1.e-11,den)
    d=det2(q,edge)/den
    t=det2(q,ray)/den
    good=(d>0.)&(t>=-1.e-8)&(t<=1.00000001)
    result=np.min(np.where(good,d,np.inf),axis=1)
    assert np.all(np.isfinite(result))
    return result

def cap_data(pole,cut,theta):
    name,xy,spread,rotate,contour=cut
    phi=radians(rotate)-pole*theta
    pix=arc_distance(phi,xy,contour)
    # Smooth shape variations over a few meridians, keeping the silhouette in UV.
    filtered=(2.*pix+np.roll(pix,1)+np.roll(pix,-1))*.25
    ratio=filtered/np.mean(filtered)
    limit=np.clip(radians(spread)*ratio**.78,radians(24.6),radians(40.))
    offset=np.stack((np.cos(phi),np.sin(phi)),axis=1)
    return dict(label=name,center=np.array(xy),offset=offset,pixels=pix,limit=limit,
                density=np.mean(pix)/np.mean(limit),pole=pole)

def build_model(name):
    m=Model(name)
    m.begin()
    m.phase=V(0.,0.)
    theta=np.arange(LONGITUDES)*2.*pi/LONGITUDES
    az=np.column_stack((np.cos(theta),np.sin(theta),np.zeros_like(theta)))
    north,south=[cap_data(side,cut,theta)for side,cut in zip((1,-1),CUTS[name])]
    xyz=[]
    belt_uv=[]
    top_uv=[]
    # Keep the original vertex count and equator. The two UV cuts move to the
    # perimeter of the objects. Position, normal and radius match on both sides.
    for j in range(RINGS+1):
        side=south if j<RINGS//2 else north
        idx=min(j,RINGS-j)
        limit=side['limit']
        frac=idx/CAP
        if idx<=CAP:
            rho=limit*frac
        else:
            goal=pi*idx/RINGS
            t=max(0.,(13-idx)/(13-CAP))
            rho=goal+(limit-pi*CAP/RINGS)*(t*t*(3.-2.*t))
        lat=side['pole']*(pi/2.-rho)
        if not idx:
            row=np.tile(Z*side['pole'],(LONGITUDES,1))
        else:
            row=az*np.cos(lat[:,None])+np.outer(np.sin(lat),Z)
        xyz.append(row)
        if idx>=CAP:
            # Conformal Mercator band. Unit scale at the equator. No singularity
            # because it stops at the two object silhouettes well before the poles.
            v=.5-np.arcsinh(np.tan(lat))/pi
            belt_uv.append(np.column_stack((np.arange(LONGITUDES+1)/LONGITUDES,np.r_[v,v[:1]])))
        else:belt_uv.append(None)
        if idx<=CAP:
            px=rho*side['density']
            px+=frac**2*(side['pixels']-limit*side['density'])
            q=(side['center']+side['offset']*px[:,None])/V(W,H)
            top_uv.append(np.vstack((q,q[:1])))
        else:top_uv.append(None)
    for j in range(RINGS):
        uv=top_uv if j<CAP or j>=RINGS-CAP else belt_uv
        for i in range(LONGITUDES):
            corners=[(j,i),(j,i+1),(j+1,i+1),(j+1,i)]
            if j==0:corners.pop(1)
            if j==RINGS-1:corners.pop()
            norm=np.array([xyz[v][u%LONGITUDES] for v,u in corners])
            coords=np.array([uv[v][u]for v,u in corners])
            m.face(name,norm*16.,coords*V(1.,-1.),norm)
    return m,north,south

@lru_cache
def decode(data):
    f=nif.Nif(data)
    assert f.write()==data
    assert f.types==['NiNode','BSTriShape','BSLightingShaderProperty','BSShaderTextureSet']
    assert struct.unpack_from('<iIi',f.b[0],68)==(-1,1,1)
    b=f.b[1]
    assert struct.unpack_from('<iii',b,88)==(-1,2,-1)
    nt,nv,nb=struct.unpack_from('<IHI',b,108)
    assert (nt,nb)==(5040,nv*28+nt*6)
    k=f.str[struct.unpack_from('<I',f.b[2],4)[0]]
    skin=k.split('\\')[-1][:-5]
    assert k=='Materials\\ScrapRoll\\'+skin+'.bgsm'
    assert f.b[3]==textures(skin)
    p=np.ndarray((nv,3),'<f4',b,118,(28,4)).astype(float)
    uv=np.ndarray((nv,2),'<f2',b,134,(28,2)).astype(float)
    frame=np.ndarray((nv,8),'u1',b,138,(28,1)).astype(float)/127.5-1.
    u=np.c_[np.ndarray((nv,),'<f4',b,130,(28,)),frame[:,3],frame[:,7]]
    v=frame[:,4:7]
    n=frame[:,:3]
    t=np.ndarray((nt,3),'<u2',b,118+28*nv)
    assert t.max()<nv
    return skin,p,uv,n,u,v,t

def smooth_frames(data):
    """Share one angle-weighted tangent at each unique position and UV pair."""
    f=nif.Nif(data)
    b=f.b[1]
    nt,nv,size=struct.unpack_from('<IHI',b,108)
    assert size==nv*28+nt*6
    raw=np.frombuffer(b,'u1',nv*28,118).reshape(nv,28)
    packed=np.column_stack((raw[:,:12],raw[:,16:20]))
    _,first,index=np.unique(packed,axis=0,return_index=True,return_inverse=True)
    old=np.frombuffer(b,'<u2',nt*3,118+28*nv).reshape(-1,3)
    idx=index.reshape(-1)[old]
    dst=raw[first].copy()
    pos=np.ndarray((len(dst),3),'<f4',dst,0,(28,4)).astype(float)
    uv=np.ndarray((len(dst),2),'<f2',dst,16,(28,2)).astype(float)
    def norm(q):
        return q/np.linalg.norm(q,axis=-1,keepdims=True)
    n=norm(pos)
    tri=pos[idx]
    d=uv[idx]
    delta=np.linalg.solve(d[:,1:]-d[:,:1],tri[:,1:]-tri[:,:1])
    ua=norm(delta[:,0])
    va=norm(delta[:,1])
    # Weight by corner angle so narrow polar triangles cannot bias the pole tangent.
    fwd=norm(np.roll(tri,-1,axis=1)-tri)
    rev=norm(np.roll(tri,1,axis=1)-tri)
    weights=np.arccos(np.clip(np.sum(fwd*rev,axis=2),-1.,1.))
    u=np.zeros_like(n)
    np.add.at(u,idx,weights[:,:,None]*ua[:,None,:])
    u=norm(u-n*np.sum(n*u,axis=1)[:,None])
    v=-np.cross(n,u)
    assert np.min(np.einsum('ijk,ik->ij',u[idx],ua))>.2
    assert np.min(np.einsum('ijk,ik->ij',v[idx],va))>.1
    dst[:,12:16]=np.ascontiguousarray(u[:,0],dtype='<f4').view('u1').reshape(-1,4)
    frame=np.column_stack((n,u[:,1],v,u[:,2]))
    dst[:,20:]=np.rint(np.clip((frame+1.)*127.5,0.,255.)).astype('u1')
    f.b[1]=b[:108]+P('<IHI',nt,len(dst),28*len(dst)+nt*6)+dst.tobytes()+idx.astype('<u2').tobytes()
    return f.write()

@lru_cache(maxsize=3)
def compact_sphere(name):
    """Production source at radius 16. No reference mesh or image rendering."""
    model,_,_=build_model(name)
    return smooth_frames(model.compile())

def metrics(data):
    k,p,uv,n,u,v,t=decode(data)
    radius=np.linalg.norm(p,axis=1)
    assert np.max(abs(radius-16.))<.00001
    for vec in (n,u,v):
        assert np.abs(np.linalg.norm(vec,axis=1)-1.).max()<.011
    for a,b in ((n,u),(n,v),(u,v)):
        assert abs((a*b).sum(1)).max()<.015
    pos=p[t]
    xyz=pos[:,1:]-pos[:,:1]
    cr=np.cross(xyz[:,0],xyz[:,1])
    area=np.linalg.norm(cr,axis=1)
    agreement=np.einsum('nij,nj->ni',n[t],cr/area[:,None])
    delta=(uv[t[:,1:]]-uv[t[:,:1]])*V(2048.,1024.)
    assert np.linalg.det(delta).max()<0. and agreement.min()>.98
    ratio=np.linalg.svd(np.linalg.solve(delta,xyz),compute_uv=False)
    stretch=ratio[:,0]/ratio[:,1]
    pole=abs(pos[:,:,2].mean(1))>16.*cos(radians(20.))
    equator=abs(pos[:,:,2].mean(1))<16.*sin(radians(10.))
    vertices,ids=np.unique(np.round(pos.reshape(-1,3),4),axis=0,return_inverse=True)
    a,b,c=ids.reshape(-1,3).T
    edges=np.vstack([np.c_[a,b],np.c_[b,c],np.c_[c,a]])
    welded,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert (counts==2).all() and len(vertices)-len(welded)+len(t)==2
    result=dict(skin=k,sha256=sha(data),vertices=len(p),triangles=len(t),batches=1,open_edges=0,
        radius=[float(radius.min()),float(radius.max())],
        min_normal_dot=round(float(agreement.min()),4),
        north_uv_points=len(np.unique(uv[p[:,2]==16.],axis=0)),
        south_uv_points=len(np.unique(uv[p[:,2]==-16.],axis=0)),
        uv_min=uv.min(0).tolist(),uv_max=uv.max(0).tolist())
    for key,region in [('sphere',stretch),('pole',stretch[pole]),('equator',stretch[equator])]:
        result[key+'_aspect_median_p95_peak']=np.round(np.percentile(region,[50.,95.,100.]),4).tolist()
    return result

def build():
    import plain
    out={'scope':'Offline NIF checks only. No art or material modifications. Production ball meshes untouched.',
         'method':'Mercator belt at unit equator scale and azimuthal caps. UV cuts follow existing object silhouettes.',
         'metric':'Texel anisotropy is the ratio of principal spacings in the triangle Jacobian, with 1.0 ideal. Pole region is within 20 degrees of either pole. Equator is within 10 degrees of latitude.',
         'skins':{}}
    for name in CUTS:
        old=plain.reference(name)
        model,north,south=build_model(name)
        data=smooth_frames(model.compile())
        base=metrics(old)
        stats=metrics(data)
        assert stats['north_uv_points']==stats['south_uv_points']==1
        assert stats['uv_min'][1]>=0 and stats['uv_max'][1]<=1.
        put(OUTPUT/(name+'.nif'),data)
        sections=[]
        for side in (north,south):
            rho=side['limit']
            sections.append(dict(object=side['label'],degrees=np.round(np.degrees([rho.min(),rho.max()]),2).tolist()))
        out['skins'][name]=dict(original=base,alternative=stats,caps=sections)
        print(name,'pole',base['pole_aspect_median_p95_peak'],'to',stats['pole_aspect_median_p95_peak'],
              'all',stats['sphere_aspect_median_p95_peak'],sections,flush=True)
    save(QA/'polar.json',out)
    return out

def render():
    from PIL import ImageDraw,ImageFont
    import plain
    import models_preview as preview
    atlas=Image.new('RGB',(1710,3*393),(35,42,43))
    font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',17)
    draw=ImageDraw.Draw(atlas)
    for j,name in enumerate(CUTS):
        sources=[plain.reference(name),(OUTPUT/(name+'.nif')).read_bytes()]
        for i,(title,pitch,version) in enumerate([
            ('Original',-50,0),('New',-50,1),('South',-89.99,1),('North',89.99,1),('Equator',0,1)]):
            k=sources[version]
            preview.decode=lambda label:[decode(k)]
            tile=preview.preview(name,-14.,pitch,342,352,1.32)
            atlas.paste(tile,(342*i,393*j))
            draw.text((342*i+17,393*j+357),name+'  /  '+title,font=font,fill=(250,232,205))
            print(name,title,flush=True)
        atlas.save(QA/'polar-preview.png')

if __name__=='__main__':
    build()
    if '--render' in sys.argv:render()
