"""Run the shipped contact and steering bytecode against physical invariants."""
from mechanics import ROOT,Sim,Pex,DATA,CAT,INDEX,math,sys,f32,json,sha256
import numpy as np

f=ROOT/("build/PSC" if "--dev" in sys.argv else "build/Arcade/Scripts")/"ScrapRollMotion.pex"
MOTION=Pex(f.read_bytes())
class Motion(Sim):
    def __init__(self):
        self.state={}
    def static(self,cls,fn,args):
        if cls.lower()=="scraprollmotion":
            return self.execute(MOTION,fn,args)
        if cls.lower()=="math" and fn.lower() in ("atan","asin"):
            return f32(math.degrees(getattr(math,fn.lower())(*args)))
        return super().static(cls,fn,args)
    def step(self,x,y,target,dt=.06,z=0):
        self.x+=x*dt
        self.y+=y*dt
        self.execute(MOTION,"Step",[self.a,self.s,self.tips,self.piv,*self.axes,self.x,self.y,z,target,self.front,self.r,dt,self.tall])
        a=self.a
        assert abs(np.linalg.norm(a[18:22])-1)<0.00001
        assert all(math.isfinite(v) for v in a)
        assert 0 <= a[9] <= self.r*.7201
        assert abs(a[2]-self.r-.6-z-a[9])<.0002
        grip=corrected(self.front,self.r,a[9],self.tall)
        assert abs(a[0]-self.x-grip*a[3]-self.s[6])<.001
        assert abs(a[1]-self.y-grip*a[4]-self.s[7])<.001
        assert abs(a[3]**2+a[4]**2-1)<1.e-6
        self.check_rotation()
        return a.copy()
    def begin(self,r,heading=0):
        self.r=r
        self.tall=r>=12.5984
        self.front=r+.75
        self.tips=[0.]*20
        self.piv=[0.]*21
        self.axes=[self.execute(DATA,"Socket"+axis,[]) for axis in "XYZ"]
        self.x=self.y=0.
        self.a=[0.]*24
        self.s=[0.]*12
        self.a[3]=math.sin(math.radians(heading))
        self.a[4]=math.cos(math.radians(heading))
        self.execute(MOTION,'Start',[self.a,self.s,0,0,heading,self.front,r])
    def attach(self,edid,slot=0):
        meta=CAT[INDEX[edid]]
        c=meta['mount']
        self.piv[slot]=self.execute(DATA,"Pivot",[])[c]
        cap=self.r*(1+self.execute(DATA,"Limits",[])[c]-self.piv[slot])
        self.tips[slot]=min(meta['end'],cap)/self.r
    def check_rotation(self):
        a=self.a
        w,x,y,z=a[18:22]
        expected=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                           [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                           [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
        u,v,t=np.radians([-a[6],-a[16],-a[17]])
        cx,cy,cz=np.cos((u,v,t))
        sx,sy,sz=np.sin((u,v,t))
        actual=(np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]]) @ np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]) @ np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]]))
        assert np.max(np.abs(expected-actual))<.004,(expected,actual,a[6],a[16],a[17])
        # Check the physical lowest point at this orientation, including transformed attachment pivots.
        d=-expected[2]@np.array(self.axes)
        target=max(self.piv[20]*self.r,float(np.max(d*self.r*(np.array(self.piv[:20])+np.array(self.tips))))-self.r)
        assert a[9]+.026>=target,(a[9],target)

def fitted(r,up,raised):
    x,y,z=(2.285,9.081,17.709) if raised else (2.018,8.116,12.227)
    radial=max(0.,r*r-x*x-(z-r-.6-up)**2)
    front=y+math.sqrt(radial)-.07
    if r>20.:
        front=max(front,math.sqrt(max(0.,r*r-(22.-r-up)**2))+1.8)
    return front

def corrected(flat,r,up,raised):
    if up<=0 or r>=42. or flat<=0:return flat
    target=fitted(r,up,raised)
    maximum=min(4.2,.22*r)
    limited=max(min(flat,r+4.),flat-maximum,min(target,flat+maximum))
    strength=min(1.,(42.-r)/17.)
    return flat+(limited-flat)*strength

def contact_tests():
    sim=Motion()
    cases=0
    for r in (6.299212,7.31,9.,11.99,12.598425,13.,15.11,17.728649,18.49,20.3,24.9,25.,26.,31.,41.99,42.,51.,365.):
        for high in (True,False):
            flat=fitted(r,0,high)
            for ratio in (0.,.001,.07,.16,.23,.37,.44,.56,.72):
                up=r*ratio
                raw=sim.execute(MOTION,'PalmDistance',[r,high,up])
                assert abs(fitted(r,up,high)-raw)<.0006,(r,up,high,raw)
                reach=sim.execute(MOTION,'LiftReach',[flat,r,up,high])
                assert abs(corrected(flat,r,up,high)-reach)<.0006
                assert abs(flat-reach)<=min(.22*r,4.2)+.001
                assert reach>=min(flat,r+4.)-.001
                cases+=1
    # A stationary prop lifting the ball must not turn the ball in response.
    r=17.728649
    sim.begin(r)
    sim.tall=True
    sim.front=fitted(r,0,True)
    sim.axes[0][0]=sim.axes[1][0]=0.
    sim.axes[2][0]=-1.
    sim.piv[0]=1.
    sim.tips[0]=6.67984/r
    q=list(sim.a[18:22])
    for _ in range(24):
        supported=sim.step(0,0,0)
        assert supported[18:22]==q and abs(supported[13])<1.e-7
    contact=fitted(r,6.67984,True)
    assert abs(supported[1]-contact)<.001 and supported[1]<sim.front-1.
    assert abs(supported[9]-6.67984)<.001
    sim.tips[0]=0.
    for _ in range(22):
        resting=sim.step(0,0,0)
        assert resting[18:22]==q and abs(resting[13])<1.e-7
    assert resting[9]==0 and abs(resting[1]-sim.front)<.001
    # A different radius can instead bring the top of a small ball closer to the palms.
    tiny=6.299212
    close=fitted(tiny,0,False)
    farther=sim.execute(MOTION,"LiftReach",[close,tiny,1.6,False])
    assert farther>close+.75
    return dict(palm_cases=cases,stationary_samples=46,flat=round(sim.front,5),
                lift=round(supported[9],5),held=round(supported[1],5),nominal_change=round(sim.front-contact,5))

def suite():
    sim=Motion()
    result={"shipped_code_sha256":sha256(f.read_bytes()).hexdigest(),"scope":"Compiled Papyrus with controlled player samples. No engine timing or collision simulation."}
    result["grip"]=contact_tests()
    rows=[]
    for radius in [6.30,34.995625*1.48,34.995625*6.50,420.]:
        sim.begin(radius)
        speed=(radius+16)*1.5
        for i in range(52): fwd=sim.step(0,speed,0)
        assert abs(fwd[13]-speed*180/math.pi/radius)<.8
        turn=sim.step(speed,0,90)
        assert 0<turn[11]<90 and turn[4]>.1
        turns=[sim.step(speed,0,90) for i in range(28)]
        assert abs(turns[-1][11])<.15
        brake=[sim.step(-speed,0,90) for i in range(28)]
        assert brake[0][13]>0 and brake[-1][13]<0
        reversing=next(i for i,row in enumerate(brake) if row[13]<0)
        for i in range(66):rest=sim.step(0,0,90)
        assert abs(rest[13])<.02 and abs(rest[14])<.02
        assert abs(rest[0]-sim.x-sim.front)<.03 and abs(rest[1]-sim.y)<.03
        for i in range(100):
            sim.step(math.sin(i)*speed,math.cos(i)*speed,(i*37)%360,[.016,.23,.07,.09,.15][i%5])
        rows.append(dict(radius=round(radius,2),turn_lag_at_60ms=round(turn[11],2),reversal_at_ms=(1+reversing)*60,
                         drift_peak=round(rest[12],3),stopped_velocity=round(rest[13],4)))
    assert rows[-1]["turn_lag_at_60ms"]>rows[0]["turn_lag_at_60ms"]
    assert rows[-1]["reversal_at_ms"]>rows[0]["reversal_at_ms"]
    result["steering"]=rows
    sim.begin(12,359)
    turn=sim.step(0,0,1)
    assert 0<=turn[11]<2
    sim.step(0,0,0)
    sim.x+=10000.0
    v=sim.step(0,0,0)
    assert abs(v[13])<0.01
    results=[]
    for item,r in [("Broom01",51.8),("Shovel01",52.),("Tree",122.5),("Snag",227.5),("Lamp",84.)]:
        sim.begin(r)
        sim.attach(item)
        frames=[sim.step(0,r*2,0,.053) for i in range(105)]
        peak=max(frames,key=lambda v:v[9])
        assert peak[9]>r*.32 and min(v[9] for v in frames)<.01
        base=[v[13] for v in frames[14:] if v[9]<.01]
        assert peak[13]<.81*max(base)
        sim.tips[0]=0.0
        for _ in range(26):faded=sim.step(0,0,0)
        assert faded[9]==0
        results.append(dict(item=item,peak_m=round(peak[9]/69.99125,3),peak_lift_ratio=round(peak[9]/r,3),
                            roll_dps_supported=round(peak[13],2),roll_dps_clear=round(max(base),2)))
    result["protrusions"]=results
    # Turning a mounted house to the same angle after growth must raise
    # the center in proportion to the actual mesh, including the new skin.
    sim.begin(322.)
    sim.piv[20]=.02
    clean=sim.step(0,0,0)
    assert abs(clean[9]-6.44)<.001
    sim.attach("House")
    seq=[sim.step(0,640,0) for _ in range(120)]
    tilted=max(seq,key=lambda row:row[9])
    support=lambda r:sim.execute(MOTION,"Support",[tilted,float(r),sim.tips,sim.piv,*sim.axes])
    small,big=support(322),support(420)
    assert small>32 and abs(big/small-420/322)<1.e-5
    result["expansion"]=dict(radii=[322,420],skin_clearance=round(clean[9],4),
                            house_lift=[round(small,4),round(big,4)])
    print(json.dumps(result,indent=1))
    (ROOT/"qa/motion.json").write_text(json.dumps(result,indent=2)+"\n","utf8")

if __name__=="__main__":suite()
