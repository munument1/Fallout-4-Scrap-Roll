"""Compare mounted miniatures with the original Boston survey and full-color shell materials.

Run with python -B test/test_pin_assets.py after assembling the maps. Use
--staged after tools/arcade.py to check which variants reach the game.
"""
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys

os.environ['OPENBLAS_NUM_THREADS']=os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'tools'))
from nif import Nif
from kit import dds,seamless

DATA=ROOT/'build/Data'
MESHES=Path('Meshes/ScrapRoll')


def materials():
    report=json.loads((ROOT/'qa/materials.json').read_text('utf8'))
    for tag,stem in zip(('Salvage','Furniture','District'),('junk','yard','block')):
        for c in 'dns':
            info=report['materials'][tag]['maps'][c]
            src='art/'+stem+'_'+c+'.png'
            raw=ROOT/src
            assert info['source']==src
            assert sha256(raw.read_bytes()).hexdigest()==report['sources'][src]['sha256']
            region=tuple(report['materials'][tag]['crop'])
            with Image.open(raw) as im:
                assert region==(0,0,*im.size)
                if c=='d':
                    rgb=np.asarray(im.convert('RGB'),float)
                    # Full-color input with dark recesses and bright exposed
                    # metal. Wrecks are rusty so blue need not be dominant.
                    assert rgb.std(axis=(0,1)).min()>45 and np.ptp(rgb)>200
                sampled=im.crop(region).convert('RGB')
            mip=seamless(sampled.resize((2048,1024),Image.Resampling.LANCZOS))
            dest=Path('Textures/ScrapRoll')/(tag+'_'+c+'.dds')
            data=(DATA/dest).read_bytes()
            assert data==dds(mip,71 if c=='d' else 83)
            assert info['mips']==12 and info['sha256']==sha256(data).hexdigest()
            if '--staged' in sys.argv:
                assert data==(ROOT/'build/Arcade'/dest).read_bytes()
    print("Three full-color shells, nine response and color maps, all mip levels verified")


def decode(name,digest):
    data=(DATA/MESHES/(name+'.nif')).read_bytes()
    assert sha256(data).hexdigest()==digest
    mesh=Nif(data)
    assert mesh.str[0]=='ScrapRoll_'+name
    pieces=defaultdict(list)
    for kind,b in zip(mesh.types,mesh.b):
        assert kind in ('NiNode','BSTriShape','BSLightingShaderProperty','BSShaderTextureSet')
        if kind!='BSTriShape':
            continue
        assert struct.unpack_from('<13f',b,16)==(0.,0.,0.,1.,0.,0.,0.,1.,0.,0.,0.,1.,1.)
        ident,=struct.unpack_from('<i',b,92)
        mat=Path(mesh.str[struct.unpack_from('<I',mesh.b[ident],4)[0]].replace('\\','/')).stem
        nt,nv,total=struct.unpack_from('<IHI',b,108)
        stride,rem=divmod(total-nt*6,nv)
        assert not rem and stride in (28,32)
        ij=np.frombuffer(b,dtype='<u2',offset=118+nv*stride,count=nt*3)
        pos=np.ndarray((nv,3),'<f4',b,118,(stride,4))[ij]
        uv=np.ndarray((nv,2),'<u2',b,134,(stride,2))[ij]
        col=np.ndarray((nv,4),'u1',b,146,(stride,1))[ij] if stride==32 else np.empty((3*nt,0),'u1')
        pieces[mat].append((pos,uv,col))
    return {key:tuple(np.concatenate(a) for a in zip(*rows)) for key,rows in pieces.items()}


def elevation(bounds):
    a,b,c,d,e,f=bounds
    return min(.45,.57*max(0,f-c)/max(1,d-a,e-b))


def verify(report,stage):
    folder=ROOT/'build/Arcade'/MESHES
    measured=[]
    total=walls=details=fractures=0
    for key in report['stages'][stage]['names']:
        row=report['models'][key]
        if 'pickup' not in row:continue
        stat=row.get('plate',key)
        visible=row.get('mounted')
        pin=visible['name'] if visible else key
        if '--staged' in sys.argv:
            assert sha256((folder/(stat+'.nif')).read_bytes()).hexdigest()==row.get('plate_sha256',row['sha256'])
            assert sha256((folder/(pin+'.nif')).read_bytes()).hexdigest()==(visible or row)['sha256']
            assert (folder/(key+'.nif')).exists()==(key in (pin,stat))
        original=elevation(row['box'])
        if not visible:
            measured.append((original,original))
            continue
        assert pin==key+'Pin' and pin!=stat
        factor=visible['vertical_scale']
        lift=visible['base_depth']+visible.get('deck_underside',0.)
        assert 1.<=factor<=2.15 and lift>=0.
        before=decode(key,row['sha256'])
        after=decode(pin,visible['sha256'])
        # Expand the indexed buffers so changes to vertex ordering cannot
        # mask a moved tire, a missing corner or a shifted alignment.
        for mat,(pos,uv,col) in before.items():
            moved,mapped,paint=after[mat]
            n=len(pos)
            assert np.array_equal(pos[:,:2],moved[:n,:2]),(key,mat,'XY')
            assert np.allclose(pos[:,2]*factor+lift,moved[:n,2],rtol=3.e-6,atol=.002),(key,mat,'Z')
            assert np.array_equal(uv,mapped[:n]) and np.array_equal(col,paint[:n]),(key,mat,'color or UV')
        pts=np.concatenate([a[0] for a in after.values()])
        assert np.isfinite(pts).all() and abs(pts[:,2].min())<=.002,key
        assert len(pts)==3*visible['triangles']
        assert visible['triangles']==row['triangles']+visible['geology']+visible['architecture']
        assert set(after)-set(before)<= {'HarborTown'}
        assert visible['draws']<=row['draws']+1
        if visible["base_depth"] and stage.endswith("Relief"):
            # A completed region now retains its full footprint, including
            # internal water cut-outs, walls and the reversed terrain floor.
            if row["triangles"]==2:
                assert visible["geology"]==18 and set(before)=={"HarborTown"} # standalone dock panel
            else:
                assert 0 < visible["geology"] <= row["triangles"]
                floor=visible.get("fracture_triangles",0)
                if floor:
                    block=after["HarborTown"][0].reshape(-1,3,3)[-visible["geology"]:]
                    bottom=block[:floor]
                    shell=block[floor:].reshape(-1,6,3)
                    assert len(shell)>0 and np.isfinite(block).all()
                    depth=shell[0,0,2]
                    assert depth>0 and np.ptp(bottom[:,:,2])>depth*.48, key
                    assert bottom[:,:,2].min()<.002 and bottom[:,:,2].max()<depth
                    assert np.allclose(shell[:,[0,3,5],2],depth,atol=.002)
                    assert np.array_equal(shell[:,0],shell[:,3])
                    assert np.array_equal(shell[:,2],shell[:,4])
                    # The cut and its cap meet at the same vertices, even
                    # along separately triangulated inland water edges.
                    underside={tuple(p) for p in bottom.reshape(-1,3)}
                    assert all(tuple(p) in underside for p in shell[:,1:3].reshape(-1,3)),key
                    fractures+=1
        else:
            assert visible["geology"]<=360
        assert visible["architecture"]<=400
        assert np.min(pts-visible['box'][:3])>=-.002 and np.min(visible['box'][3:]-pts)>=-.002
        modified=elevation(visible['box'])
        if visible['base_depth']:
            assert modified>.115,(key,modified)
            walls+=1
        if visible['architecture']:details+=1
        total+=1
        measured.append((original,modified))
    values=np.array(measured)
    if stage.endswith('Relief'):
        assert walls>=len(values)*.95 and (values[:,1]<.10).sum()<=.04*len(values)
        assert fractures>=len(values)*.95,(stage,fractures)
        assert np.median(values[:,1])>np.median(values[:,0])
    assert total==report['stages'][stage]['mount_count']
    if stage=='City':
        assert details>500
    elif stage=='Relief':
        assert details>len(values)*.45
    print(stage,dict(checked=len(measured),specialized=total,architecture=details,
                     fractured_bases=fractures,cut_edges=walls,median_normalized_heights=np.median(values,axis=0).round(4).tolist(),
                     under_one_tenth_radius=(values<.1).sum(0).tolist()))


if __name__=='__main__':
    if not __debug__:raise RuntimeError("Assertions required")
    materials()
    index=json.loads((ROOT/'qa/boards.json').read_text('utf8'))
    for level in index['stages']:
        if level!='Earth':verify(index,level)
