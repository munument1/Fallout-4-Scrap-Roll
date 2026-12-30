"""Inspect serialized FO4 geometry, shaders and texture dependencies. No game required."""
from kit import *
from materials import material_files, verify_dds
from models import GENERATORS
from functools import lru_cache
import sys

@lru_cache
def check_material(k):
    desc=json.loads((QA/'materials.json').read_text(encoding='utf8'))['materials'][k]
    if k.startswith("GameLand"):
        assert desc["runtime"]
        runtime=tuple(desc["maps"][s]["file"] for s in "dns")
        assert all(path.lower().endswith(".dds") and ".." not in path and
                   path.lower().startswith(("terrain/commonwealth/","landscape/","scraproll/"))
                   for path in runtime)
        assert tuple(RUNTIME_TEXTURES.setdefault(k,runtime))==runtime
    paths=material_files(k)
    assert sha(DATA/'Materials'/MOD/(k+'.bgsm'))==desc['bgsm']
    for s,rel in zip("dns",paths):
        expected=desc["maps"][s]
        assert expected["file"]==rel
        if expected.get("installed"):
            assert k.startswith("GameLand") and not rel.startswith(MOD+"/")
            continue
        data=verify_dds(DATA/"Textures"/rel,tuple(expected["size"]),71 if s=="d" else 83)
        assert data["sha256"]==expected["sha256"]
    return paths

def decode(name):
    path=DATA/'Meshes'/MOD/(name+'.nif')
    data=path.read_bytes()
    f=nif.Nif(data)
    assert f.write()==data and f.ver==0x14020007 and f.bs==130 and f.uv==12 and f.endian==1
    assert f.types[0]=='NiNode' and f.foot==P('<ii',1,0)
    assert f.str[0]==MOD+'_'+name and f.b[0][:16]==P('<IIiI',0,0,-1,14)
    assert struct.unpack_from('<i',f.b[0],68)[0]==-1
    n=struct.unpack_from('<I',f.b[0],72)[0]
    child=struct.unpack_from('<'+'i'*n,f.b[0],76)
    assert len(f.b[0])==76+4*n
    cursor=1
    for j in child:
        assert j==cursor and f.types[j:j+3]==['BSTriShape','BSLightingShaderProperty','BSShaderTextureSet']
        b,shader,tx=f.b[j:j+3]
        assert struct.unpack_from('<i',b,68)[0]==-1
        assert struct.unpack_from('<i',shader,40)[0]==j+2
        mat=f.str[struct.unpack_from('<I',shader,4)[0]]
        assert mat.startswith('Materials\\'+MOD+'\\') and mat.endswith('.bgsm')
        k=mat.split('\\')[-1][:-5]
        paths=check_material(k)
        cursor+=3
        descriptor=struct.unpack_from("<Q",b,100)[0]
        colorized=descriptor==((0x43b<<44)|0x7650408)
        stride=32 if colorized else 28
        assert colorized or descriptor==((0x41b<<44)|0x650407)
        assert struct.unpack_from('<iii',b,88)==(-1,j+1,-1)
        assert struct.unpack_from("<II",shader,16)==(0x80400301 if k=="HarborTown" else 0x80400201,0x21 if colorized else 1)
        if colorized:
            assert k.startswith(("Harbor","GameLand")) and k!="HarborWater"
        p=4
        assert struct.unpack_from('<I',tx)[0]==10
        native=[]
        for _ in range(10):
            length=struct.unpack_from('<I',tx,p)[0]
            p+=4
            native.append(tx[p:p+length].decode().replace('\\','/'))
            p+=length
        assert p==len(tx)
        assert [native[ix] for ix in (0,1,7)]==['Textures/'+path for path in paths]
        nt,nv,nb=struct.unpack_from('<IHI',b,108)
        assert nt>0 and nv>0 and len(b)==118+nb and nb==stride*nv+nt*6
        pos=np.ndarray((nv,3),'<f4',b,118,(stride,4)).astype(float)
        uv=np.ndarray((nv,2),'<f2',b,134,(stride,2)).astype(float)
        unit8=np.ndarray((nv,8),'u1',b,138,(stride,1)).astype(float)/127.5-1.
        u=np.c_[np.ndarray((nv,),'<f4',b,130,(stride,)),unit8[:,3],unit8[:,7]]
        v=unit8[:,4:7]
        normal=unit8[:,:3]
        if colorized:
            color=np.ndarray((nv,4),"u1",b,146,(stride,1))
            assert (color[:,3]==255).all() and color[:,:3].min()>0
        tri=np.ndarray((nt,3),'<u2',b,118+stride*nv)
        assert tri.max()<nv
        for arr in [pos,normal,uv,u,v]:assert np.isfinite(arr).all()
        center=np.array(struct.unpack_from('<3f',b,72))
        assert np.linalg.norm(pos-center,axis=1).max()<=struct.unpack_from('<f',b,84)[0]
        yield k,pos,uv,normal,u,v,tri
    assert cursor==len(f.b)==len(f.types)

def check(name):
    path=DATA/'Meshes'/MOD/(name+'.nif')
    source=GENERATORS[name]()
    assert source.compile()==path.read_bytes(), f"{name} does not match the model generator"
    authored={}
    for k,(p,_,_) in source.tris():
        authored[k]=authored.get(k,0)+len(p)
    draws=0
    stats={}
    xyz=[]
    for k,p,uv,n,u,v,t in decode(name):
        xyz.append(p)
        delta=p[t[:,1:]]-p[t[:,:1]]
        face=np.cross(delta[:,0],delta[:,1])
        length=np.linalg.norm(face,axis=1)
        winding=np.einsum('nij,nj->ni',n[t],face/length[:,None])
        d=uv[t[:,1:]]-uv[t[:,:1]]
        weights=np.abs(np.linalg.det(d))
        assert (weights>1e-12).all() and length.min()>1e-3 and winding.min()>.19
        for q in (n,u,v):assert np.abs(np.linalg.norm(q,axis=1)-1.).max()<.011
        for a,b in [(n,u),(n,v),(u,v)]:assert np.abs((a*b).sum(axis=1)).max()<.015
        scale=np.sqrt(length/weights)
        draws+=1
        previous=stats.get(k,{})
        stats[k]=dict(authored=authored[k],serialized=len(t)+previous.get('serialized',0),
                      vertices=len(p)+previous.get('vertices',0),min_normal_dot=min(previous.get('min_normal_dot',1.),round(float(winding.min()),4)),
                      units_per_uv_p10_median_p90=np.round(np.percentile(scale,[10,50,90]),2).tolist())
    a=np.concatenate(xyz)
    radius=float(np.linalg.norm(a,axis=1).max())
    bottom=a.min(0)
    top=a.max(0)
    if name in ('Core','Salvage','Furniture','District'):assert 16.<radius<17.51
    if name in ('Road','Rubble','Worker','WorkerB','Lift','Walker','Skyline','Roach','Mole','Car','House','Tower','Lamp'):assert abs(bottom[2])<.01
    source_count=sum(authored.values())
    final_count=sum(r['serialized'] for r in stats.values())
    print(f"{name:<10} {source_count:5d} authored {final_count:5d} serialized {draws} draws | {np.round(top-bottom,2)}",flush=True)
    if source_count!=final_count:print("   Filtered",[(k,q['authored']-q['serialized']) for k,q in stats.items() if q['authored']!=q['serialized']])
    return dict(file='Meshes/'+MOD+'/'+name+'.nif',sha256=sha(path),size_bytes=path.stat().st_size,
                bounds=np.round([bottom,top],3).tolist(),dimensions=np.round(top-bottom,3).tolist(),
                max_radius_from_origin=round(radius,4),authored=source_count,triangles=final_count,
                draws=draws,materials=stats)

def helmet_coverage():
    """The green front is a continuous folded surface behind the existing face."""
    from models import DRUM_TRIANGLES
    group=next(decode('Helmet'))
    key,p,_,_,_,_,triangles=group
    assert key=='Green'
    tri=p[triangles[:DRUM_TRIANGLES]]
    vertices,ids=np.unique(np.round(tri.reshape(-1,3),4),axis=0,return_inverse=True)
    ids=ids.reshape(-1,3)
    directed=np.vstack([ids[:,[0,1]],ids[:,[1,2]],ids[:,[2,0]]])
    edges,counts=np.unique(np.sort(directed,axis=1),axis=0,return_counts=True)
    assert np.all(counts==2) and len(edges)==len(np.unique(directed,axis=0))//2
    assert len(vertices)-len(edges)+len(tri)==2
    return {"method":"Welded closed-surface test for the solid green cylinder including the recessed front and both ends.",
            "body_triangles":len(tri),"body_vertices":len(vertices),"body_edges":len(edges),"open_edges":0,
            "scope":"Static mesh closure. See wear/live-face.json for numeric depth checks against installed player head shapes."}

def inspection_record(report):
    mats=json.loads((QA/'materials.json').read_text(encoding='utf8'))['materials']
    dat={k:sum(v['bytes'] for v in row['maps'].values()) for k,row in mats.items()}
    rows=[
        '# Scrap Roll mesh inspection', '',
        'This report covers offline checks of the shipped Fallout 4 NIF, BGSM and DDS files. It does not measure game frame rates or in-game fit.', '',
        'All meshes are original procedural models. The local NVIDIA SimReady index returned no matching magnetic salvage ball, hollow wearable cylinder, party hat, flight-suited human, road fragment, beetle, digging animal, dirigible, office district, 1950s wagon, corner shop, tower or curbside lamp. Its wheeled forklifts and workshop service cranes have different silhouettes from the two-legged salvage rig. No external model was imported.', '',
        'Each model uses one NiNode with a static BSTriShape per material. The files contain no physics, animation, parent-node binding or collision. World pieces and workers begin at Z=0. Characters face +Y and the airship points along +X.', '',
        '## Geometry', '',
        '| File | X × Y × Z | Source triangles | NIF triangles | Material batches | 8 copies, triangles |',
        '| --- | --- | ---: | ---: | ---: | ---: |']
    for name,stat in report['models'].items():
        dims=' × '.join(f'{d:.2f}' for d in stat['dimensions'])
        rows.append(f"| {name}.nif | {dims} | {stat['authored']:,} | {stat['triangles']:,} | {stat['draws']} | {8*stat['triangles']:,} |")
    mask=report['helmet_coverage']
    rows.extend(['',
        'The eight-copy column illustrates repeated geometry cost. It is independent of the runtime object budget. Only one collector shell is intended to display at a time.',
        '',
        '## Inspection results','',
        '- Serialized block references and root, indices, vertex bounds, finite UVs, nonzero UV area, normals, winding, normalized tangent frames, material paths, texture slots and all mip levels pass the offline checks.',
        f"- The green cylinder has {mask['open_edges']} open edges. Its continuous front folds behind the player's own face. No face is built into the hat. The standalone inventory model is shown without a player.",
        f"- The {len(mats)} material sets contain {len(mats)*3} DDS files occupying {sum(dat.values()):,} bytes with headers and mips. The Rose crop reuses a salmon-colored patch from the Furniture source and costs {dat['Rose']:,} bytes instead of referencing a separate {dat['Furniture']:,}-byte panorama for one prop.",
        '- Color uses BC1. Normal and specular maps use BC5. Textures come from matched GPT ImageGen source triples. Gold, Asphalt and Concrete reuse the retained American Roads new_site atlas, with hashes checked against its source manifest.',
        '- Source images and channel hashes are listed in materials.json. The per-batch UV statistics, draw counts, triangle counts, exact extents and file hashes appear in models.json.',
        '',
        '## Reproduction','',
        'Run these commands from the Scrap Roll directory with Python 3.14, NumPy and Pillow. The script reads the sibling american-roads/src/art directory for the retained surface atlas. The preview script also uses the Windows Arial fonts.', '',
        '```powershell',
        'python tools/materials.py',
        'python tools/models.py',
        'python tools/models_qa.py',
        'python tools/models_preview.py',
        '```','',
        'The overview and close views read the compiled meshes and DDS maps. They use a software inspection light and an orthographic camera. Final shading and lighting depend on the game.', ''])
    put(QA/'models-summary.md','\n'.join(rows))

if __name__=='__main__':
    report={"verification":"Static file inspection only. No game process, physics or NPC data. All art is original. Each file is a single NiNode with material batches and no collision, animation or parent-node extra data.",
            "units":"Fallout 4 native world units. Character models face +Y, upright +Z. UV scale is expressed in world units per complete image cycle.",
            "models":{}}
    for name in sys.argv[1:] or GENERATORS:report['models'][name]=check(name)
    if not sys.argv[1:]:
        report['helmet_coverage']=helmet_coverage()
        print('Helmet coverage',report['helmet_coverage'],flush=True)
        save(QA/'models.json',report)
        inspection_record(report)
