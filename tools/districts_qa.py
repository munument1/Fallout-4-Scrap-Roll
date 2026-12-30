"""Round-trip and preview the staged district NIFs, using the shared material bank."""
import sys
sys.dont_write_bytecode=True
from kit import *
from PIL import ImageDraw, ImageFont
from unittest.mock import patch
import models_qa
import models_preview

OUT=ROOT/'build/Districts'

class AssetRoot:
    """Resolve only the mesh folder from the city staging directory."""
    def __truediv__(self,kind):
        return (OUT if kind=='Meshes' else DATA)/kind

def closure(model,meshes):
    """Check each serialized ring against the supplied boundary, including islands."""
    terrain=model.info['terrain_triangles_by_material']
    faces={}
    for k,p,uv,n,u,v,t in meshes:
        if k in terrain:faces[k]=p[t[:terrain[k]]]
    xyz=np.concatenate(list(faces.values()))
    points,ix=np.unique(xyz.reshape(-1,3),axis=0,return_inverse=True)
    ix=ix.reshape(-1,3)
    edges=np.vstack((ix[:,[0,1]],ix[:,[1,2]],ix[:,[2,0]]))
    pairs,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    assert np.all(counts==2) and len(np.unique(edges,axis=0))==len(edges)
    data=json.loads((ROOT/model.info['source']).read_text(encoding='utf8'))
    rings=data['rings_m']
    assert len(points)-len(pairs)+len(xyz)==2*len(rings)
    src=np.concatenate(rings)
    center=(src.max(0)+src.min(0))*.5
    units=model.info['metres_per_model_unit']
    p0=points[points[:,2]==0.,:2]
    assert len(p0)==len(src)
    target=(src-center)/units
    def sort_xy(a):return a[np.lexsort((a[:,1],a[:,0]))]
    err=np.linalg.norm(sort_xy(p0)-sort_xy(target),axis=1)
    assert err.max()<.0001
    p=faces['Enamel']
    n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
    assert (n[:,2]>0.).all()
    area=n[:,2].sum()*.5*units**2
    rel=abs(area/model.info['land_area_m2']-1.)
    assert rel<.00001
    return dict(closed_extrusions=len(rings),open_edges=0,terrain_triangles=len(xyz),
                maximum_vertex_error_m=round(float(err.max()*units),7),
                area_relative_error=float(rel),source_center_local_xy=(-center/units).tolist(),
                anchors_local_xyz={k:[*((np.array(xy)-center)/units).tolist(),model.info['local_ground_z']]
                                   for k,xy in data['anchors_m'].items()})

def inspect(model):
    name=model.name
    path=OUT/'Meshes'/MOD/(name+'.nif')
    f=nif.Nif(path.read_bytes())
    identity=P('<3f9ff',0.,0.,0.,*I.flatten(),1.)
    for j in [0,*range(1,len(f.b),3)]:
        assert f.b[j][16:68]==identity
        assert struct.unpack_from('<i',f.b[j],68)[0]==-1
    # Scope the staging directory and frozen generator to this inspection.
    # The shared inspector validates BGSM and DDS references in build/Data.
    with patch.object(models_qa,'DATA',AssetRoot()),patch.object(models_qa,'GENERATORS',{name:lambda:model}):
        row=models_qa.check(name)
        if name=='BostonLand':
            row['boundary_verification']=closure(model,list(models_qa.decode(name)))
    p0,p1=np.array(row['bounds'])
    assert np.max(np.abs((p0+p1)[:2]))<.001 and abs(p0[2])<.001
    assert 300<=max(row['dimensions'][:2])<=430
    assert row['authored']==row['triangles'] and row['draws']<=10
    row['design']=model.info
    return row

def font(bold,height):
    for path in ('C:/Windows/Fonts/'+('arialbd.ttf' if bold else 'arial.ttf'),
                 'DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf'):
        try:return ImageFont.truetype(path,height)
        except OSError:pass
    return ImageFont.load_default()

def preview(report,reverse=False):
    shots=[(29,26),(142,32),(34,30),(37,51),(36,30),(37,35),
           (146,32),(149,23),(148,47),(145,37),(154,41),(180,58)]
    w,h,label,cols= (412,333,45,3) if reverse else (536,414,47,3)
    img=Image.new('RGB',(cols*w,4*(h+label)),(23,34,38))
    pen=ImageDraw.Draw(img)
    bold=font(True,19)
    small=font(False,15)
    with patch.object(models_qa,'DATA',AssetRoot()):
        for i,(name,row)in enumerate(report['models'].items()):
            x=i%cols*w;y=i//cols*(h+label)
            yaw,elev=shots[i]
            if reverse:yaw=(yaw+166)%360;elev=24 if i!=11 else 44
            tile=models_preview.preview(name,yaw,elev,w,h,1.58)
            img.paste(tile,(x,y))
            pen.text((x+17,y+h+10),name,font=bold,fill=(244,230,201))
            pen.text((x+w-17,y+h+12),f"{row['triangles']:,} tris   /   {yaw}°  {elev}°",
                     font=small,fill=(177,207,204),anchor='ra')
            print(f'{name:<15} view {yaw:3} / {elev:2}',flush=True)
    img.save(QA/('districts-reverse.png' if reverse else 'districts.png'))

def render(report):
    preview(report)
    preview(report,True)
    with patch.object(models_qa,'DATA',AssetRoot()):
        img=models_preview.preview('BostonLand',180.,89.9999,1392,1010,1.7)
        img.save(QA/'districts-boston.png')
        atlas=Image.new('RGB',(1224,4*342),(20,37,42))
        for i,n in enumerate(report['models']):
            tile=models_preview.preview(n,180.,89.999,408,342,1.51)
            atlas.paste(tile,(i%3*408,i//3*342))
        atlas.save(QA/'districts-plan.png')
