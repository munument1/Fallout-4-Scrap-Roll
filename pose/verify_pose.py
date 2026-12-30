"""Read-only checks of stock interface metadata and the newly authored loose clips."""
import hashlib
import json
import math
import mmap
import struct
import sys
import zlib
from pathlib import Path
import numpy as np
from build_pose import BASE, LOW_MALE, LOW_FEMALE, HIGH, SAMPLES, make, pose

sys.path.insert(0, str(BASE.parent/'travel'))
from survey import DATA, REC, BA2, fields
from pex import Pex

def u32(b,p):
    return struct.unpack_from('<I',b,p)[0]

def name(b,p):
    return b[p:b.index(b'\0',p)].decode('ascii')

def package(raw):
    assert len(raw)%16==0 and raw[:8]==bytes.fromhex("57e0e05710c0c010")
    assert u32(raw,12)==11 and raw[16:20]==bytes([8,1,0,1])
    assert name(raw,40)=='hk_2014.1.0-r1'
    section=64+int.from_bytes(raw[62:64],'little')
    classes=u32(raw,section+20)
    base,lo,gl,vi,fin,imports,end=struct.unpack_from('<7I',raw,section+148)
    assert 0<lo<=gl<=vi<=fin<=imports<=end and base+end==len(raw)
    links={}
    types={}
    for start,stop,fmt in [(lo,gl,'<II'),(gl,vi,'<III'),(vi,fin,'<III')]:
        size=struct.calcsize(fmt)
        data=raw[base+start:base+stop]
        for pos in range(0,len(data)-size+1,size):
            a,*target=struct.unpack_from(fmt,data,pos)
            if a==0xffffffff:
                assert data[pos:]==b'\xff'*(len(data)-pos)
                break
            assert 0<=a<lo
            if start==vi:
                assert target[0]==0
                cls=name(raw,classes+target[1])
                assert cls.startswith('hk') and a not in types
                types[a]=cls
            else:
                assert a not in links and 0<=target[-1]<lo
                if start==gl:
                    assert target[0]==2
                links[a]=target[-1]
    return raw[base:base+lo],types,links

def unpack_q(blob):
    val=int.from_bytes(blob,'little')
    assert not val>>39
    small=[(((val>>(i*12))&4095)-2047.)/(math.sqrt(2.)*2047.) for i in range(3)]
    long_sq=1-sum(x*x for x in small)
    assert long_sq>.245
    small.insert((val>>36)&3,(-1 if val>>38 else 1)*math.sqrt(long_sq))
    return small

def inspect_clip(raw,high):
    b,typ,ptr=package(raw)
    assert len(typ)==6 and typ[0]=='hkRootLevelContainer'
    by_type={t:k for k,t in typ.items()}
    a=by_type['hkaSplineCompressedAnimation']
    binding=by_type['hkaAnimationBinding']
    ref=by_type['hkaDefaultAnimatedReferenceFrame']
    container=by_type['hkaAnimationContainer']
    assert ptr[ptr[container+32]]==ptr[binding+24]==a and ptr[a+32]==ref
    assert ptr[ptr[container+48]]==binding and name(b,ptr[binding+16])=='Root'
    kind,duration,n,nfloat=struct.unpack_from('<IfII',b,a+16)
    assert (kind,duration,nfloat)==(3,2.,0) and b[binding+80]==0
    assert u32(b,a+48)==u32(b,binding+40)==n
    ids=struct.unpack_from(f'<{n}h',b,ptr[binding+32])
    assert sorted(set(ids))==list(ids)
    assert not any(i in ids for i in (0,1,2,3,4,5,6,7,8,25,46,47,78,79,94))
    assert 19 in ids and 26 in ids and 11 in ids
    frames,blocks,limit,mask=struct.unpack_from('<4I',b,a+56)
    assert (frames,blocks,limit,mask)==(61,1,256,n*4)
    assert u32(b,ref+80)==frames and not any(b[ptr[ref+72]:ptr[ref+72]+frames*16])
    for j in range(n):
        offset=ptr[a+40]+24*j
        assert name(b,ptr[offset])=='' and u32(b,offset+16)==0
    stream=ptr[a+152]
    size=u32(b,a+160)
    assert u32(b,ptr[a+88])==0 and size%16==0
    data=b[stream:stream+size]
    p=mask
    solutions=[pose(t/60.,high)[0] for t in SAMPLES]
    dynamic=[]
    largest_error=0.
    for j,bone in enumerate(ids):
        mode,t,r,s=struct.unpack_from('4B',data,4*j)
        assert mode==0x45 and t<8 and r in (0x0F,0xF0) and not s
        xyz=[0.]*3
        for k in range(3):
            if t & (1<<k):
                xyz[k]=struct.unpack_from('<f',data,p)[0]
                p+=4
        assert np.allclose(xyz,solutions[0][bone][0],atol=.0001)
        if r==0xF0:
            dynamic.append(bone)
            nk,degree=struct.unpack_from('<HB',data,p)
            p+=3
            assert degree==1 and nk==len(SAMPLES)-1
            knots=data[p:p+nk+degree+2]
            p+=len(knots)
            assert list(knots)==[0,*SAMPLES,60]
            samples=[unpack_q(data[q:q+5]) for q in range(p,p+5*(nk+1),5)]
            p+=5*(nk+1)
        else:
            samples=[unpack_q(data[p:p+5])]*len(SAMPLES)
            p+=5
        p=(p+3)&~3
        assert samples[0]==samples[-1]
        for j,(q,original) in enumerate(zip(samples,solutions)):
            error=math.degrees(2*math.acos(min(1.,abs(np.dot(q,original[bone][1])))))
            largest_error=max(largest_error,error)
            if j:
                assert np.dot(q,samples[j-1])>.995
    assert largest_error<.1
    assert p==u32(b,ptr[a+104]) and p<=size and not any(data[p:])
    assert set((10,11,15,16,19,21,22,26)).issubset(dynamic)
    return {'upper_body_tracks':n,'varying_bones':dynamic,'q40_max_error_degrees':round(largest_error,5),
            'root_translation':0,'event_count':0,'loop_duration':duration,
            'sha256':hashlib.sha256(raw).hexdigest()}

def stock_tags():
    # Check the exact two animation keywords, the human race link and graph paths in Fallout4.esm.
    targets={0x13746:'HumanRace',0x166729:'HumanRaceSubGraphData',0xE52D9:'AnimFlavorHoldingBaby',
             0x5F763:'AnimArchetypeScared',0x84486:'Female'}
    found={}
    with (DATA/'Fallout4.esm').open('rb') as h,mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ) as f:
        p=0
        while p<len(f):
            tag,size,flags,uid=REC.unpack_from(f,p)
            if tag==b'GRUP':
                if flags.to_bytes(4,'little') in (b'KYWD',b'RACE'):
                    q=p+24
                    while q<p+size:
                        kind,length,bits,record=REC.unpack_from(f,q)
                        if record in targets:
                            blob=f[q+24:q+24+length]
                            if bits&0x40000:
                                blob=zlib.decompress(blob[4:])
                            seq=list(fields(blob))
                            assert dict(seq)[b'EDID'].decode().strip('\0')==targets[record]
                            found[record]=seq
                        q+=24+length
                p+=size
            else:
                p+=24+size
    assert set(found)==set(targets)
    assert (b'SRAC',struct.pack('<I',0x166729)) in found[0x13746]
    variants=[(set(),[])]
    for tag,blob in found[0x166729]:
        if tag==b'SRAF':
            variants.append((set(),[]))
        if tag==b'SAKD':
            variants[-1][0].add(u32(blob,0))
        if tag in (b'SGNM',b'SAPT'):
            variants[-1][1].append(blob.rstrip(b'\0').decode('latin1').lower().replace('\\','/'))
    for keywords,graph,folder in [
            ({0xE52D9},'holdingbabymtwrappingbehavior',LOW_MALE.parent),
            ({0xE52D9,0x84486},'holdingbabymtwrappingbehavior',LOW_FEMALE.parent),
            ({0x5F763,0xE52D9},'holdingbabymtwrappingbehavior',HIGH.parent),
            ({0x5F763,0xE52D9,0x84486},'holdingbabymtwrappingbehavior',HIGH.parent)]:
        assert any(keys==keywords and names and names[0].endswith(graph+'.hkx') and
                   folder.as_posix().lower()[7:] in names for keys,names in variants)
    return {f'{i:08X}':n for i,n in targets.items()}

def stock_interface():
    anim=BA2(DATA/'Fallout4 - Animations.ba2')
    misc=BA2(DATA/'Fallout4 - Misc.ba2')
    try:
        api=Pex(misc.get('Scripts/Actor.pex')).functions
        for fn in ('ChangeAnimFlavor','ChangeAnimArchetype'):
            returns,args,*_=api[fn]
            assert returns.lower()=='bool' and [t.lower() for n,t in args]==['keyword']
        assert not any(s in api for s in ('GetAnimFlavor','GetAnimArchetype'))
        b,types,ptr=package(anim.get('Meshes/Actors/Character/CharacterAssets/Skeleton.hkx'))
        rig=next(k for k,t in types.items() if t=='hkaSkeleton')
        assert u32(b,rig+48)==95
        chain={9:'Spine1',10:'Spine2',11:'Chest',12:'Neck',13:'Head',19:'LArm_Hand',26:'RArm_Hand'}
        for i,expected in chain.items():
            assert name(b,ptr[ptr[rig+40]+i*16])==expected
        b,types,ptr=package(anim.get('Meshes/Actors/Character/Behaviors/HoldingBabyMTWrappingBehavior.hkx'))
        graph=next(k for k,t in types.items() if t=='hkbBehaviorGraphStringData')
        generator=next(k for k,t in types.items() if t=='hkbClipGenerator')
        assert name(b,ptr[ptr[graph+64]])=='UpperBodyFeatheredSpine'
        assert b[generator+190]==1
        b,types,ptr=package(anim.get('Meshes/Actors/Character/Characters/RaiderCharacter.hkx'))
        table=next(k for k,t in types.items() if t=='hkbCharacterStringData')
        values=next(k for k,t in types.items() if t=='hkbVariableValueSet')
        for layer,w in [('UpperBodyFeatheredSpine',(0.,.33,.66,1.,1.)),('LowerBodyFeatheredSpine',(1.,.66,.33,0.,0.))]:
            j=next(i for i in range(u32(b,table+88)) if name(b,ptr[ptr[table+80]+8*i])==layer)
            which=u32(b,ptr[values+16]+4*j)
            obj=ptr[ptr[values+48]+8*which]
            assert types[obj]=='hkbBoneWeightArray'
            assert np.allclose(struct.unpack_from('<5f',b,ptr[obj+48]+4*9),w)
        for file in (LOW_MALE,LOW_FEMALE,HIGH):
            raw=anim.get(file.as_posix())
            b,types,ptr=package(raw)
            clip=next(k for k,t in types.items() if t=='hkaSplineCompressedAnimation')
            assert u32(b,clip+24)==95
    finally:
        anim.f.close()
        misc.f.close()


def grip_range(palms, center):
    """Sample the authored arm chains at both ends of the torso blend.

    Hold the hips at the authored reference height. This only estimates the
    local pose, without leg movement, accessories or motion of the ball.
    """
    def rotate(q):
        x,y,z,w=q
        return np.array([
            [1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
            [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
            [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
    def spine(t,pose_turn,original,mask):
        a=math.radians(original)*.5
        base=np.array([0.,0.,math.sin(a),math.cos(a)])
        target=np.asarray(pose_turn)
        if np.dot(base,target)<0:target=-target
        q=base+(target-base)*(mask+(1-mask)*t)
        return rotate(q/np.linalg.norm(q))
    data={}
    upright=np.array([[0.,0.,-1.],[0.,1.,0.],[1.,0.,0.]])
    for high in (False,True):
        posture=[]
        error=[]
        height=[]
        for n in SAMPLES:
            tracks,_=pose(n/60.,high)
            for f in np.linspace(0,1,9):
                mat=upright
                pos=np.array([0.,0.,69.])
                for i,base,fraction in ((9,7.,0.),(10,-10.,.33),(11,1.,.66)):
                    p,q=tracks[i]
                    pos=pos+mat@p
                    mat=mat@spine(f,q,base,fraction)
                posture.append(math.degrees(math.atan2(mat[1,0],mat[2,0])))
                neck=pos+mat@tracks[12][0]
                height.append(neck[2]*.17)
                for chain in ((14,15,16,17,18,19),(20,21,22,23,24,26)):
                    p=pos
                    m=mat
                    for node in chain:
                        offset,q=tracks[node]
                        p=p+m@offset
                        m=m@rotate(q)
                    hand=(p+m@[4.,-1.2,0.])*.17
                    for dia in ((.36,.50,.92) if high else (.18,.21,.26,.36)):
                        r=dia*34.995625
                        contact=np.array([0.,center(r,palms[int(high)])-.07,r+.6])
                        error.append(abs(float(np.linalg.norm(hand-contact))-r))
        metrics={'max_error_units':float(max(error)), 'min_neck_units':float(min(height)),
                 'max_neck_units':float(max(height)), 'min_pitch':min(posture), 'max_pitch':max(posture),
                 'comparisons':len(error)}
        data["high" if high else "low"]={k:round(v,4) for k,v in metrics.items()}
        # Guard both graph states, not just the weighted pose. Without this
        # check a good-looking idle can still fold when the weighting changes.
        assert metrics['min_neck_units']>=18.0 and metrics['max_neck_units']-metrics['min_neck_units']<1.
        assert 10<metrics['min_pitch']<metrics['max_pitch']<56.
        assert metrics['max_error_units']<(1.2 if high else 1.85)
    import re
    source=(BASE.parent/'papyrus'/'ScrapRollRun.psc').read_text('utf8')
    motion=(BASE.parent/'papyrus'/'ScrapRollMotion.psc').read_text('utf8')
    section=motion.split('Function PalmDistance(')[1].split('EndFunction')[0]
    assert 'ScrapRollMotion.PalmDistance(shellRadius,raised,0.0)' in source
    numbers=[float(x) for x in re.findall(r'\bhand[XYZ]\s*=\s*([0-9.]+)',section)]
    assert len(numbers)==6 and np.allclose(np.asarray(numbers).reshape(2,3),palms,atol=.0001)
    assert 'diameter >= 0.36' in source
    switch=.36*34.995625
    step=abs(center(switch,palms[0])-center(switch,palms[1]))
    assert step<.16,step
    data['switch_m']=.36
    data['switch_delta_units']=round(step,5)
    return data

def test():
    if not __debug__:
        raise RuntimeError('Verification requires assertions')
    stock_interface()
    report={'scope':'Local master and animation interface metadata plus independent validation of new clips. No game launch.',
            'records':stock_tags(),'clips':{}}
    palms=[]
    for high,folder,paths in [(False,'Data',(LOW_MALE,LOW_FEMALE)),(True,'OptionalTall/Data',(HIGH,))]:
        expected,meta=make(high)
        palms.append(meta['mean_right_palm'])
        for file in paths:
            p=Path(folder)/file
            raw=(BASE/p).read_bytes()
            assert raw==expected
            record=inspect_clip(raw,high)
            assert record['sha256']==meta['sha256']
            report['clips'][p.as_posix()]=record
    def center(radius,palm):
        x,y,z=palm
        return y+math.sqrt(radius**2-x**2-(z-.6-radius)**2)
    lo,hi=9.,22.
    for _ in range(24):
        mid=(lo+hi)*.5
        if center(mid,palms[0])>center(mid,palms[1]):
            lo=mid
        else:
            hi=mid
    assert abs(center(mid,palms[0])-center(mid,palms[1]))<.001
    report['arm_blend']=grip_range(palms,center)
    report['predicted_contact']={'scale':.17,'base_offset':.6,'starting_radius':6.2992,
        'starting_center_y':round(center(6.2992,palms[0]),3),'matched_radius':round(mid,3),
        'matched_center_y':round(center(mid,palms[0]),3),'low_palm_xyz':palms[0],'tall_palm_xyz':palms[1]}
    (BASE/'verified.json').write_text(json.dumps(report,indent=2)+'\n','utf-8')
    print('PASS',len(report['clips']),'original animations, all track boundaries, neutral loop seams, stock graph paths and keyword references.')

if __name__=='__main__':
    test()
