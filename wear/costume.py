"""Build the original Scrap Roll wearables and optional compact master.

Only the names and numeric rest transforms of the HEAD bone are read from the installed
human skeleton. No game shape, texture, collision, plugin record or NIF block is copied.
"""
import sys, os, struct, json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import kit, geometry, nif, models
from ba2 import BA2
from esm import recs,subs
from kit import V, I, P, MOD, put, save, sha

GAME=Path(os.environ.get('FALLOUT4_DATA',r'C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data'))
OUT=ROOT/'standalone/Data'
BASE=ROOT/'build/Data'
MESHES=OUT/'Meshes'/MOD/'Wear'
FILE=OUT/'ScrapRollCostume.esl'
HUMAN=0x13746
HATKW=0x12EEE8
CAP=0x800
ADDON=2
SLOTS={CAP:(30,46)}
NAMES={CAP:'Helmet'}
LABELS={CAP:'Scrap Roll Party Hat'}
BONES={CAP:'HEAD'}
SEGMENTS={CAP:2}
# Native rest coordinates relative to the origin of the designated bone.
FIT={CAP:(1.00,V(0.,0.,2.8))}

def bind_rig():
    archive=BA2(GAME/'Fallout4 - Meshes.ba2')
    try:
        src=nif.Nif(archive.get('meshes/actors/character/characterassets/skeleton.nif'))
    finally:
        archive.f.close()
    found={}
    def visit(idx,parent):
        if src.types[idx] not in ('NiNode','BSFadeNode','BSFlattenedBoneTree'):return
        b=src.b[idx]
        ni,nx=struct.unpack_from('<iI',b)
        offset=16+nx*4
        name=src.str[ni] if ni>=0 else ''
        xf=struct.unpack_from('<13f',b,offset)
        local=np.eye(4)
        local[:3,:3]=np.array(xf[3:12]).reshape(3,3)*xf[12]
        local[:3,3]=xf[:3]
        world=parent@local
        if name in BONES.values():
            # Remove floating point drift accumulated down the hierarchy.
            r=world[:3,:3]
            left,_,right=np.linalg.svd(r)
            world[:3,:3]=left@right
            assert abs(np.linalg.det(world[:3,:3])-1.)<1.e-6
            found[name]=world
        cnt=struct.unpack_from('<I',b,offset+56)[0]
        for j in struct.unpack_from('<'+'I'*cnt,b,offset+60):
            if j<len(src.b):visit(j,world)
    visit(0,np.eye(4))
    assert set(found)==set(BONES.values())
    assert 118.<found['HEAD'][2,3]<124.
    return found

def node(index,kids,transform,flags=14):
    return (P('<IIiI3f9ffiI',index,0,-1,flags,*transform[:3,3],*transform[:3,:3].flat,1.,-1,len(kids))+
            b''.join(P('<I',j) for j in kids))

def segments(nt,n):
    data=P('<III',nt,n,n)
    for i in range(n):
        data+=P('<IIiI',0,nt if i==n-1 else 0,-1,0)
    return data

def build_skin(item,rig):
    name=NAMES[item]
    bone=BONES[item]
    bind=rig[bone]
    origin=rig['HEAD'][:3,3]
    center=bind[:3,3]
    frame=bind[:3,:3]
    # Native clothing vertices are relative to the rest head, including clothes for the chest.
    to_bone=frame.T
    offset=to_bone@(origin-center)
    scale,fit=FIT[item]
    model=models.GENERATORS[name]()
    skinned_name='SR'+name
    names=[f'BASE meshes\\{MOD}\\Wear\\{name}.nif','',bone]
    types=['NiNode','NiNode']
    blocks=[b'',node(2,(),bind)]
    kids=[1]
    def text(s):
        if s not in names:names.append(s)
        return names.index(s)
    def add(typ,data):
        types.append(typ);blocks.append(data)
    for i,(k,(p,uv,n)) in enumerate(model.tris()):
        q=len(blocks)
        kids.append(q)
        s=scale*p+fit+center-origin
        # Build all buffers from the original authored shape rather than transplanting a game block.
        body=geometry.loops(s,uv,n,text(f'{skinned_name}:{i}'),q+3,full=False)
        nt,nv,size=struct.unpack_from('<IHI',body,108)
        assert nt==len(p) and size==nv*20+nt*6,(name,k,len(p),nt,size)
        verts=np.ndarray((nv,3),'<f2',body,118,(20,2)).astype(float)
        pos=verts@to_bone.T+offset
        sphere_center=(pos.max(0)+pos.min(0))*.5
        radius=np.linalg.norm(pos-sphere_center,axis=1).max()+.15
        # Half positions, UV, normal, tangent and skin weights. One rigid bone with weight 1.
        old=np.frombuffer(body,'u1',nv*20,118).reshape(nv,20)
        raw=np.zeros((nv,32),'u1')
        raw[:,:20]=old
        raw[:,20:32]=np.frombuffer(P('<4e4B',1.,0.,0.,0.,0,0,0,0),'u1')
        tris=body[118+20*nv:]
        head=bytearray(body[:118])
        struct.pack_into('<4fiiiQ',head,72,0.,0.,0.,0.,q+1,q+3,-1,0x5B00050430208)
        struct.pack_into('<I',head,114,nv*32+nt*6)
        add('BSSubIndexTriShape',bytes(head)+raw.tobytes()+tris+segments(nt,SEGMENTS[item]))
        add('BSSkin::Instance',P('<5I',0,q+2,1,1,0))
        add('BSSkin::BoneData',P('<I17f',1,*sphere_center,radius,*to_bone.flat,*offset,1.))
        shader=bytearray(kit.shader(text(f'Materials\\{MOD}\\{k}.bgsm'),1,q+4))
        struct.pack_into('<II',shader,16,0x80400203,1)
        add('BSLightingShaderProperty',bytes(shader))
        add('BSShaderTextureSet',kit.textures(k))
    blocks[0]=node(0,kids,np.eye(4),0x80000e)
    f=object.__new__(nif.Nif)
    f.head=b'Gamebryo File Format, Version 20.2.0.7\n'
    f.ver=0x14020007;f.endian=1;f.uv=12;f.bs=130
    f.exp=[b'Party1Noodle\0',b'\0',b'\0',b'\0']
    f.types=types;f.str=names;f.b=blocks;f.foot=P('<ii',1,0)
    return f.write()

def z(value):
    return value.encode('utf8')+b'\0'

def sub(label,data):
    return P('<4sH',label.encode(),len(data))+data

def record(label,form,data,flags=0):
    return P('<4s5I',label.encode(),len(data),flags,form,0,131)+data

def group(label,data):
    return P('<4sI4sIII',b'GRUP',len(data)+24,label.encode(),0,0,0)+data

def form(id):return 0x01000000|id

def slot_mask(item):
    return sum(1<<(slot-30) for slot in SLOTS[item])

def armo(item):
    name=NAMES[item]
    bounds=models.GENERATORS[name]().bounds()
    data=sub('EDID',z('SRWear'+name))
    data+=sub('OBND',P('<6h',*bounds))
    data+=sub('FULL',z(LABELS[item]))
    data+=sub('MOD2',z(f'{MOD}\\Wear\\{name}GO.nif'))
    data+=sub('BOD2',P('<I',slot_mask(item)))
    data+=sub('RNAM',P('<I',HUMAN))
    if item==CAP:
        data+=sub('KSIZ',P('<I',1))+sub('KWDA',P('<I',HATKW))
    data+=sub('DESC',b'\0')
    data+=sub('INDX',P('<H',0))+sub('MODL',P('<I',form(item+ADDON)))
    data+=sub('DATA',P('<IfI',0,0.,0))
    data+=sub('FNAM',P('<II',0,0))
    return record('ARMO',form(item),data)

def arma(item):
    name=NAMES[item]
    data=sub('EDID',z('SRWearAA'+name))
    data+=sub('BOD2',P('<I',slot_mask(item)))
    data+=sub('RNAM',P('<I',HUMAN))
    data+=sub('DNAM',P('<8Bf',0,0,0,0,2 if item==CAP else 0,0,0,23 if item==CAP else 0,0.))
    for sex in (2,3):
        data+=sub('MOD'+str(sex),z(f'{MOD}\\Wear\\{name}.nif'))
        # No facebones companion is needed for a rigid one-bone attachment.
    return record('ARMA',form(item+ADDON),data)

def build_esl():
    data=sub('HEDR',P('<fII',1.,4,0x803))
    data+=sub('CNAM',z('Party1Noodle'))
    data+=sub('SNAM',z('Scrap Roll party hat with live player face.'))
    data+=sub('MAST',z('Fallout4.esm'))+sub('DATA',bytes(8))
    return (record('TES4',0,data,0x201)+group('ARMO',armo(CAP))+
            group('ARMA',arma(CAP)))

def verify_skin(item,data,rig,assets=None):
    # A clean Collector checkout has no legacy build/Data tree. Check the
    # actual package inputs in memory, retaining the standalone disk check.
    def present(relative):
        if assets is None:
            return (BASE/relative).is_file()
        return bool(assets.get(relative.replace('\\', '/')))
    src=models.GENERATORS[NAMES[item]]()
    authored=list(src.tris())
    n=nif.Nif(data)
    assert n.write()==data and n.foot==P('<ii',1,0)
    assert n.types[:2]==['NiNode','NiNode']
    assert n.types[2:]==['BSSubIndexTriShape','BSSkin::Instance','BSSkin::BoneData','BSLightingShaderProperty','BSShaderTextureSet']*len(authored)
    assert n.str[struct.unpack_from('<I',n.b[1])[0]]==BONES[item]
    kids=struct.unpack_from('<I',n.b[0],72)[0]
    assert struct.unpack_from('<'+'I'*kids,n.b[0],76)==(1,*range(2,len(n.b),5))
    source_bone=rig[BONES[item]]
    bind=np.eye(4)
    bind[:3,:3]=np.array(struct.unpack_from('<9f',n.b[1],28)).reshape(3,3)
    bind[:3,3]=struct.unpack_from('<3f',n.b[1],16)
    assert np.allclose(bind,source_bone,atol=1.e-5)
    scale,fit=FIT[item]
    all_positions=[]
    total=0
    err=0.
    max_move_err=0.
    slots=[]
    for i,(mat,(orig,uv,nrm)) in enumerate(authored):
        q=2+5*i
        b,skin,bd,shader,tx=n.b[q:q+5]
        assert struct.unpack_from('<iiiQ',b,88)==(q+1,q+3,-1,0x5B00050430208)
        assert struct.unpack('<5I',skin)==(0,q+2,1,1,0)
        assert struct.unpack_from('<I',bd)[0]==1 and len(bd)==72
        v=np.array(struct.unpack_from('<17f',bd,4))
        mat3=v[4:13].reshape(3,3)
        trans=v[13:16]
        assert abs(v[16]-1.)<1.e-5
        assert struct.unpack_from('<I',shader,40)[0]==q+4
        assert struct.unpack_from('<I',shader,16)[0]&2
        path=n.str[struct.unpack_from('<I',shader,4)[0]]
        assert path==f'Materials\\{MOD}\\{mat}.bgsm' and present(path)
        assert tx==kit.textures(mat)
        for path in kit.maps(mat):assert present('Textures/'+path)
        nt,nv,sz=struct.unpack_from('<IHI',b,108)
        assert sz==32*nv+6*nt and nt==len(orig)
        total+=nt
        slots.append(mat)
        assert b[118+sz:]==segments(nt,SEGMENTS[item])
        p=np.ndarray((nv,3),'<f2',b,118,(32,2)).astype(float)
        tex=np.ndarray((nv,2),'<f2',b,126,(32,2)).astype(float)
        weights=np.ndarray((nv,4),'<f2',b,138,(32,2)).astype(float)
        joints=np.ndarray((nv,4),'u1',b,146,(32,1))
        idx=np.ndarray((nt,3),'<u2',b,118+32*nv)
        assert np.isfinite(p).all() and np.isfinite(tex).all() and idx.max()<nv
        assert np.all(weights==[1.,0.,0.,0.]) and not joints.any()
        local=p@mat3.T+trans
        assert np.max(np.linalg.norm(local-v[:3],axis=1))<v[3]
        rest=local@bind[:3,:3].T+bind[:3,3]
        expected=orig*scale+fit+source_bone[:3,3]
        err=max(err,float(np.max(np.linalg.norm(rest[idx]-expected,axis=2))))
        assert err<.025,err
        all_positions.append(rest)
        # Exercise arbitrary yaw, pitch and roll using decoded weights and inverse bind.
        for rotation in (kit.rz(63.)@kit.ry(31.),kit.rx(-45.)@kit.rz(-77.)):
            world_basis=rotation@bind[:3,:3]
            shifted=V(17.,-5.,55.)
            moved=local@world_basis.T+shifted
            want=(orig*scale+fit)@rotation.T+shifted
            max_move_err=max(max_move_err,float(np.max(np.linalg.norm(moved[idx]-want,axis=2))))
            assert max_move_err<.025
    all_positions=np.concatenate(all_positions)
    return {'bone':BONES[item],'slots':SLOTS[item],'triangles':total,'materials':slots,
            'rest_bounds':np.round([all_positions.min(0),all_positions.max(0)],4).tolist(),
            'max_bind_error':round(err,6),'max_pose_error':round(max_move_err,6),
            'sha256':sha(data)}

def verify_plugin():
    blob=FILE.read_bytes()
    assert blob[:4]==b'TES4' and struct.unpack_from('<I',blob,8)[0]==0x201
    end=24+struct.unpack_from('<I',blob,4)[0]
    header=dict(subs(blob[24:end]))
    assert struct.unpack('<fII',header['HEDR'])==(1.,4,0x803)
    assert header['MAST']==b'Fallout4.esm\0'
    actual={fid:(kind,dict(subs(row))) for kind,fid,fl,ver,row in recs(FILE,('ARMO','ARMA'))}
    assert sorted(actual)==[form(CAP),form(CAP+ADDON)]
    for item in (CAP,):
        ak,armor=actual[form(item)]
        mk,addon=actual[form(item+ADDON)]
        assert ak=='ARMO' and mk=='ARMA'
        assert armor['BOD2']==addon['BOD2']==P('<I',slot_mask(item))
        assert armor['MODL']==P('<I',form(item+ADDON))
        assert armor['RNAM']==addon['RNAM']==P('<I',HUMAN)
        ground=(OUT/'Meshes'/armor['MOD2'][:-1].decode())
        assert ground.is_file() and 'BSSkin::Instance' not in nif.Nif(ground.read_bytes()).types
        assert armor['MOD2'] != addon['MOD2']
        for key in ('MOD2','MOD3'):
            assert (OUT/'Meshes'/addon[key][:-1].decode()).is_file()
        assert not {'MOD4','MOD5','MO2F','MO3F'}.intersection(addon)
    return sha(blob)

def build():
    rig=bind_rig()
    result={'scope':'Offline skinning and ESL checks. Actor fit and game rendering require a live test.',
            'plugin':FILE.name,'wearables':{}}
    pending=[]
    for item in (CAP,):
        data=build_skin(item,rig)
        check=verify_skin(item,data,rig)
        check.update(armor_id=hex(item),addon_id=hex(item+ADDON))
        result['wearables'][NAMES[item]]=check
        pending.append((MESHES/(NAMES[item]+'.nif'),data))
        # Inventory previews require a static model. Use precisely the same
        # closed shell, cone and flattened front as the skinned head version.
        preview=models.GENERATORS[NAMES[item]]().compile()
        pending.append((MESHES/(NAMES[item]+'GO.nif'),preview))
        check['inventory_model_sha256']=sha(preview)
        print(NAMES[item],check,flush=True)
    payload=build_esl()
    for path,data in pending:put(path,data)
    put(FILE,payload)
    result['plugin_sha256']=verify_plugin()
    save(ROOT/'wear/inspection.json',result)
    print('Verified',FILE.name,'hat only, ARMO 0x800 and ARMA 0x802')
if __name__=='__main__':
    build()
