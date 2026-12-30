"""Author a two-handed, front-facing rolling stance for a game-scale 0.17 player."""
from pathlib import Path
import hashlib
import json
from math import radians, degrees, atan2, cos, sin, pi, sqrt
import numpy as np
from pack import Track, clip

BASE = Path(__file__).resolve().parent
MT = Path('Meshes/Actors/Character/Animations/MT')
LOW_MALE = MT/'Neutral/HoldingBaby/PoseA_Idle1.hkx'
LOW_FEMALE = MT/'Confident/Female/HoldingBaby/PoseA_Idle1.hkx'
HIGH = MT/'Confident/Female/HoldingBaby/Scared/PoseA_Idle1.hkx'
SAMPLES=tuple(range(0,61,3))

def unit(v):
    return np.array(v)/np.linalg.norm(v)

def basis(x,up):
    x=unit(x)
    z=unit(np.cross(x,up))
    return np.stack([x,np.cross(z,x),z],axis=1)

def turn(axis,angle):
    i,j=(axis+1)%3,(axis+2)%3
    c,s=cos(radians(angle)),sin(radians(angle))
    r=np.eye(3)
    r[i,i]=r[j,j]=c
    r[i,j]=-s
    r[j,i]=s
    return r

def blend_pitch(base,target,weight):
    angle=radians(target-base)*.5
    return base+degrees(2*atan2(weight*sin(angle),1-weight+weight*cos(angle)))

def quat(m):
    a,b,c=m.diagonal()
    sizes=[1+a-b-c,1-a+b-c,1-a-b+c,1+a+b+c]
    i=int(np.argmax(sizes))
    v=[0.]*4
    v[i]=sqrt(sizes[i])*.5
    k=.25/v[i]
    if i==3:
        for u in range(3):
            v[u]=(m[(u+2)%3,(u+1)%3]-m[(u+1)%3,(u+2)%3])*k
    else:
        j,h=(i+1)%3,(i+2)%3
        v[j]=(m[i,j]+m[j,i])*k
        v[h]=(m[i,h]+m[h,i])*k
        v[3]=(m[h,j]-m[j,h])*k
    return tuple(unit(v))

def pose(t,high=False):
    # Independently designed joint angles. Positions use rounded game-unit bone lengths.
    # Local +X runs down each arm. World +Y is forward, +Z is up.
    beat=sin(t*2*pi)
    sway=sin(t*2*pi+0.7)
    entries={}
    orientation={1:turn(1,-90.)}
    location={1:np.array([0.,0.,69.])}
    def joint(i,parent,xyz,local,display=None):
        entries[i]=(tuple(xyz),quat(local))
        orientation[i]=orientation[parent]@(local if display is None else display)
        location[i]=location[parent]+orientation[parent]@np.array(xyz)
    # The weighted layer uses the stock first spine joint, then roughly one
    # third and two thirds of the next two rotations. The full clip can also
    # appear after movement. Limit total bend in both states. Keep the rest
    # pitch of 7 degrees only for the weighted forward-kinematics estimate.
    s1,s2,chest=(-11.0,6.0+beat*0.55,32.0+beat*0.42) if high else (-17.0,12.0+beat*0.55,55.0+beat*0.42)
    joint(9,1,(3.8,0,0),turn(2,s1),turn(2,7.))
    joint(10,9,(8.7,0,0),turn(2,s2),turn(2,blend_pitch(-10.,s2,1/3)))
    joint(11,10,(10.,0,0),turn(2,chest),turn(2,blend_pitch(1.,chest,2/3)))
    joint(12,11,(22.,-3.8,0),turn(2,1.-beat))
    joint(13,12,(8.2,0,0),turn(2,(-17. if high else -24.)-beat*.5))
    palms=[]
    for side,collar,hand,digits,twist in [(-1,14,19,48,42),(1,20,26,63,44)]:
        def point(deg,lateral):
            a=radians(deg)
            return basis((lateral*side,cos(a),-sin(a)),(0,sin(a),cos(a)))
        shoulder=basis((side*.77,(0.54 if high else 0.76),-0.45 if high else -0.64),(0,.94,.33))
        upper=point((12 if high else 60)-beat*.9+side*sway*.5,.18)
        fore=point((-2 if high else 45)-beat*1.8-side*sway*.9,-.04)
        wrist=point((-72 if high else -24)-beat,.015)
        joint(collar,11,(19.2,-.5,-side*1.7),orientation[11].T@shoulder)
        joint(collar+1,collar,(12.5,0,0),shoulder.T@upper)
        joint(collar+2,collar+1,(18.,0,0),upper.T@fore)
        joint(collar+3,collar+2,(6.15,0,0),turn(0,side*1.5))
        joint(collar+4,collar+3,(6.15,0,0),turn(0,side*1.5))
        joint(hand,collar+4,(6.15,0,0),orientation[collar+4].T@wrist)
        joint(twist,collar+1,(-.75,0,0),turn(0,side*2.))
        joint(twist+1,twist,(7.2,0,0),turn(0,-side))
        # Open hands, fingers only slightly curled over the sphere, with thumb opposition.
        for j,(x,y,z,a,b) in enumerate(((1.6,-1.3,1.9,3.6,2.4),(7.5,.4,2.3,3.,1.9),
                                      (7.6,.6,.5,3.1,2.2),(7.5,.35,-1.4,2.7,1.9),
                                      (6.6,-.35,-3.,2.2,1.7))):
            k=digits+j*3
            spread=(37.,8.,1.,-5.,-11.)[j]
            m=turn(1,side*spread)@turn(2,-12.-j)@turn(0,-side*56 if j==0 else side*(j-2)*3)
            joint(k,hand,(x,y,-side*z),m)
            joint(k+1,k,(a,0,0),turn(2,-16. if j==0 else -11.-j))
            joint(k+2,k+1,(b,0,0),turn(2,-8.-j))
        palms.append((location[hand]+wrist@np.array([4.,-1.2,0.]))*.17)
    return entries,palms

def make(high=False):
    poses=[pose(t/60.,high) for t in SAMPLES]
    tracks=[]
    for i in sorted(poses[0][0]):
        seq=[]
        for p,_ in poses:
            v=p[i][1]
            if seq and np.dot(seq[-1],v)<0:
                v=tuple(-x for x in v)
            seq.append(v)
        assert np.dot(seq[0],seq[-1])>.9999999
        tracks.append(Track(i,poses[0][0][i][0],tuple(seq)))
    raw=clip(tracks,SAMPLES)
    palms=np.array([p for _,p in poses])
    info={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'tracks':len(tracks),
          'sample_times':list(SAMPLES),'mean_right_palm':palms[:,1,:].mean(axis=0).round(3).tolist(),
          'min_right_palm':palms[:,1,:].min(axis=0).round(3).tolist(),
          'max_right_palm':palms[:,1,:].max(axis=0).round(3).tolist()}
    return raw,info

def build():
    if not __debug__:
        raise RuntimeError("Enable assertions to build the animation")
    report={}
    for high,folder,paths in [(False,'Data',(LOW_MALE,LOW_FEMALE)),(True,'OptionalTall/Data',(HIGH,))]:
        raw,meta=make(high)
        for path in paths:
            dest=BASE/folder/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists() or dest.read_bytes()!=raw:
                dest.write_bytes(raw)
            report[(Path(folder)/path).as_posix()]=meta
        print(folder,meta['bytes'],meta['tracks'],'tracks',meta['mean_right_palm'])
    (BASE/'pose.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    build()
