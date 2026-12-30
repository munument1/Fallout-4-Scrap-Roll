"""Orthographic inspection renders of compiled NIFs with packaged D/N/S maps. No game assets."""
from models_qa import *
from PIL import ImageDraw, ImageFont

@lru_cache
def tex(k):
    return [np.asarray(Image.open(DATA/'Textures'/path).convert('RGB')) for path in check_material(k)]

def nm(v):
    return v/np.maximum(1.e-9,np.linalg.norm(v,axis=-1,keepdims=True))

def preview(name,yaw=30.,elev=16.,w=500,h=500,ss=1.6,focus=None):
    W,H=round(w*ss),round(h*ss)
    eye=rz(yaw)@rx(elev)@Y
    right=unit(cross(Z,eye))
    up=cross(eye,right)
    view=np.stack([right,-up,eye])
    parts=list(decode(name))
    al=np.concatenate([p@view.T for k,p,*r in parts])
    center=(al.max(0)+al.min(0))*.5
    scale=.89*min(W/np.ptp(al[:,0]),H/np.ptp(al[:,1]))
    if focus is not None:
        target,world_width=focus
        center=np.asarray(target)@view.T
        scale=W/world_width
    depth=np.full((H,W),-1.e7)
    triangle=np.full((H,W),-1,'i4')
    vu=np.empty((H,W,2),'f4')
    rows=np.arange(W+H,dtype=float)
    groups=[]
    total=0
    for k,p,uv,n,u,v,tris in parts:
        screen=(p@view.T-center)*scale+V(W*.5,H*.5,0.)
        poly=screen[tris]
        area=np.cross(poly[:,1]-poly[:,0],poly[:,2]-poly[:,0])[:,2]
        indices=np.where(area<-.0001)[0]
        groups.append((k,np.c_[uv,n,u,v],tris))
        low=np.ceil(poly.min(1)).astype(int)
        high=np.floor(poly.max(1)).astype(int)+1
        if focus is not None:
            on_frame=(low[:,0]<W)&(low[:,1]<H)&(high[:,0]>0)&(high[:,1]>0)
            indices=indices[on_frame[indices]]
            low=np.maximum(0,low)
            high=np.minimum((W,H),high)
        for i in indices:
            x0,y0=low[i,:2];x1,y1=high[i,:2]
            if x0>=x1 or y0>=y1:continue
            o,a,b=poly[i]
            ax,ay,az=a-o
            bx,by,bz=b-o
            dx=rows[None,x0:x1]-o[0]
            dy=rows[y0:y1,None]-o[1]
            zbuf=depth[y0:y1,x0:x1]
            alpha=(dx*by-dy*bx)/area[i]
            beta=(ax*dy-ay*dx)/area[i]
            z=o[2]+alpha*az+beta*bz
            test=(alpha>=-1.e-7)&(beta>=-1.e-7)&(alpha+beta<=1.0000001)&(z>zbuf)
            if not test.any():continue
            zbuf[test]=z[test]
            triangle[y0:y1,x0:x1][test]=i+total
            sub=vu[y0:y1,x0:x1]
            sub[:,:,0][test]=alpha[test]
            sub[:,:,1][test]=beta[test]
        total+=len(tris)
    # Compact screen-space crevice term for inspecting sockets and the inside of cutouts.
    occlusion=np.zeros_like(depth)
    for rr in [.008,.026,.045]:
        r=rr*min(W,H)
        for t in np.linspace(0.,2*pi,8,endpoint=False):
            difference=np.roll(depth,(round(r*sin(t)),round(r*cos(t))),axis=(0,1))-depth
            occlusion+=np.clip(difference/r-.86,0.,1.)*np.clip(1.-difference/(r*4.),0.,1.)
    occlusion=np.clip(1.-occlusion*.047,.53,1.)
    key=unit(eye*.56+up*.88-right*.46)
    rim=unit(right*.78+up*.63-eye*.13)
    fill=unit(eye*.69-up*.54+right*.38)
    background=V(55,66,69)[None,None,:]-np.linspace(0.,21.,H)[:,None,None]
    rgb=np.broadcast_to(background,(H,W,3)).copy()
    total=0
    for k,attributes,tri in groups:
        y,x=np.where((triangle>=total)&(triangle<total+len(tri)))
        ids=triangle[y,x]-total
        total+=len(tri)
        if not len(ids):continue
        diffuse,bump,gloss=tex(k)
        th,tw=diffuse.shape[:2]
        for j in range(0,len(ids),72000):
            ix=x[j:j+72000]
            iy=y[j:j+72000]
            a,b,c=tri[ids[j:j+72000]].T
            coeff=vu[iy,ix]
            alpha,beta=coeff[:,0,None],coeff[:,1,None]
            verts=attributes[a]*(1.-alpha-beta)+attributes[b]*alpha+attributes[c]*beta
            tx=np.floor(verts[:,0]*tw).astype(int)%tw
            ty=np.floor(verts[:,1]*th).astype(int)%th
            base=diffuse[ty,tx].astype(float)
            slopes=(bump[ty,tx,:2].astype(float)-127.5)/127.5
            surface=gloss[ty,tx,:2].astype(float)/255.
            norm=nm(verts[:,2:5]+slopes[:,0,None]*verts[:,5:8]+slopes[:,1,None]*verts[:,8:11])
            def dp(v):return np.maximum((norm*v).sum(1),0.)
            diffuse_light=.54+.52*dp(key)+.24*dp(rim)+.11*dp(fill)
            reflective=surface[:,0]*(dp(unit(eye+key))**(4.+surface[:,1]*105.)*.85+
                         dp(unit(eye+rim))**(7.+surface[:,1]*74.)*.95)
            reflective+=.15*(1.-np.minimum(1.,dp(eye)))**3
            result=base*diffuse_light[:,None]+reflective[:,None]*V(196,201,211)
            rgb[iy,ix]=result*occlusion[iy,ix,None]
    img=Image.fromarray(np.rint(np.clip(rgb,0.,255.)).astype('uint8'))
    return img.resize((w,h),Image.Resampling.LANCZOS)

def sheet(key,views,ncols,w=522,h=482,ss=1.55):
    caption=43
    nrows=ceil(len(views)/ncols)
    img=Image.new('RGB',(ncols*w,nrows*(h+caption)),(28,38,42))
    draw=ImageDraw.Draw(img)
    bold=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',19)
    body=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',15)
    for i,(name,yaw,elev) in enumerate(views):
        x=i%ncols*w;y=i//ncols*(h+caption)
        tile=preview(name,yaw,elev,w,h,ss)
        img.paste(tile,(x,y))
        draw.text((x+19,y+h+10),name,font=bold,fill=(244,229,202))
        draw.text((x+w-18,y+h+11),'NIF  /  %d°  %d°'%(yaw,elev),font=body,fill=(172,193,196),anchor='ra')
        print(name,yaw,elev,flush=True)
    img.save(QA/('models-'+key+'.png'))

VIEWS={
    'overview':([(s,*ang) for s,ang in zip(GENERATORS,[(46,21),(29,18),(44,30),(31,12),
        (22,3),(156,12),(36,37),(29,27),(27,9),(-23,6),(-19,20),(37,18),
        (-31,31),(136,44),(-42,21),(-46,18),(32,22),(-37,17),(-52,11)])]+[('Helmet',138.,4.)], 4, 430, 357, 1.65),
    'hat':([("Helmet",0,0),("Helmet",38,13),("Helmet",104,4),("Helmet",164,-9)],2,604,510,1.68),
    'spheres':([(s,ang,19.)for s in ('Core','Salvage','Furniture','District') for ang in (35.,-142.)],2,554,510,1.65),
    'pilots':([('Worker',8,7),('WorkerB',155,14),('Pack',180.,19.),('Pack',17.,11.)],2,588,536,1.65),
    'world':([('Road',-18.,40.),('Rubble',21.,34.),('Roach',34.,42.),('Mole',-29.,14.)],2,600,469,1.65),
    'course':([('Car',-39.,21.),('Car',133.,14.),('House',31.,18.),('House',-117.,30.),('Tower',28.,16.),('Lamp',-54.,11.)],2,568,478,1.68),
    'heavy':([('Lift',-19.,15.),('Lift',149.,-14.),('Walker',29.,9.),('Walker',155.,21.),('Skyline',-33.,29.),('Skyline',139.,39.)],2,570,469,1.65)
}
if __name__=='__main__':
    for name in sys.argv[1:] or VIEWS:sheet(name,*VIEWS[name])
