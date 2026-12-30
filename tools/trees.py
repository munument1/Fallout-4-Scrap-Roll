"""Original forked deadwood props. No animation, game models, leaf cards or physics."""
from kit import *
import random
import sys

SIZE["Bark"]=82.
def norm(a):
    return a/np.maximum(1.e-11,np.linalg.norm(a,axis=-1,keepdims=True))

def direction(a):
    return V(cos(a),sin(a),0.)

def bent(t,around):
    return unit(around-t*(t@around))

class Wood:
    def __init__(self,name,seed):
        self.m=Model(name)
        self.rng=random.Random(seed)
        self.rand=self.rng.uniform
        self.m.sweeps=[]
        self.stats={}

    def limb(self,controls,sides,kind='limb',jag=0.,base=False):
        """Sweep closed fluted sections in a minimally rotating frame along the path."""
        self.m.sweeps.append((kind,sides,len(controls)))
        self.stats[kind]=self.stats.get(kind,0)+1
        c=np.asarray(controls,float)
        p=c[:,:3]
        r=c[:,3]
        d=np.diff(p,axis=0)
        dist=np.r_[0.,np.cumsum(np.linalg.norm(d,axis=1))]
        f=norm(d)
        t=np.vstack((f[0],norm(f[:-1]+f[1:]),f[-1]))
        if base:t[0]=Z
        a=np.arange(sides)*2*pi/sides
        s=self.rand(-pi,pi)
        b=self.rand(-pi,pi)
        side=bent(t[0],X if abs(t[0,0])<.75 else Y)
        points=[]
        vecs=[]
        rings=[]
        for i,(pos,radius,tangent) in enumerate(zip(p,r,t)):
            side=bent(tangent,side)
            v=cross(tangent,side)
            ang=a+s+min(2.,dist[i]/92.)*.32
            axis=np.outer(np.cos(ang),side)+np.outer(np.sin(ang),v)
            flute=.076*np.sin(ang*3.+b+.006*dist[i])+.050*np.cos(ang*2.-b)
            if sides>=9:flute+=.066*np.sin(ang*5.+s)+.045*np.cos(ang*6.+.03*dist[i])
            if kind=='trunk':flute+=.122*np.cos(ang*7.+b)*max(0.,1.-dist[i]/63.)
            w=radius*(1.+flute)
            off=axis*w[:,None]
            ring=pos+off
            if i==len(p)-1 and jag:
                ring+=np.outer([jag*self.rand(-.48,1.) for _ in a],tangent)
            points.append(ring)
            vecs.append(axis)
            rings.append(np.column_stack((off@side,off@v)))
        points=np.asarray(points)
        vecs=np.asarray(vecs)
        g=np.diff(points,axis=0)
        along=np.concatenate((g[:1],norm(g[1:])+norm(g[:-1]),g[-1:]))
        across=np.roll(points,-1,axis=1)-np.roll(points,1,axis=1)
        normals=norm(np.cross(across,along))
        # Soften bark lobes while keeping tips smooth under oblique light.
        normals=norm(.73*normals+.27*vecs)
        self.m.begin()
        # Arc length in V follows the branch continuously, even around sharp elbows.
        # A narrow trunk seam is tucked behind each limb's initial angular phase.
        if kind=='trunk':width=SIZE['Bark']/sides
        else:width=2.*pi*float(np.mean(r))/sides
        for i in range(len(p)-1):
            for j in range(sides):
                k=(j+1)%sides
                lo,hi=dist[i:i+2]
                uv=V((width*j,lo),(width*(j+1),lo),(width*(j+1),hi),(width*j,hi))
                ix=([i,i,i+1,i+1],[j,k,k,j])
                quad=points[ix]
                n=normals[ix]
                self.m.face("Bark",quad,uv,n)
        for i,order in ((0,-1),(-1,1)):
            tip=p[i].copy()
            if i==-1 and jag:tip+=t[i]*.17*jag
            for j in range(sides):
                k=(j+order)%sides
                self.m.face("Bark",V(tip,points[i,j],points[i,k]),V((0.,0.),rings[i][j],rings[i][k]))
        return c

    def foot(self,rb):
        # Irregular buttress roots start inside the flared trunk, then shoulder into soil.
        for i in range(8):
            theta=2*pi*i/8+self.rand(-.22,.22)
            a=direction(theta)
            b=cross(Z,a)
            size=rb*self.rand(.32,.51)
            reach=rb*self.rand(1.55,2.33)
            offset=self.rand(-.27,.27)*reach
            path=[]
            for u,h,s,side in [(.19,1.13,.79,.0),(.39,.66,1.,.15),(.59,.412,.79,.63),(.81,.241,.45,.89),(1.,.085,.11,1.)]:
                v=reach*u*a+offset*side*b+Z*(h*rb)
                path.append((*v,size*s))
            self.limb(path,8,'root')

    def fork(self,root,aim,length,radius,twig=False,cone=False,dead=False):
        # Curvature reacts to gravity then turns toward the light at the thinner tips.
        u=unit(aim)
        side=bent(u,Y if abs(u[1])<.8 else X)
        side=unit(side*cos(.67)+cross(u,side)*sin(.67))
        bend=self.rand(-.35,.35)
        lift=self.rand(-.38,.22) if cone else self.rand(.13,.58)
        p=root
        path=[(*p,radius)]
        levels=[(.47,.71),(.79,.47 if dead else .35),(1.,.37 if dead else .15)] if twig else [(.29,.82),(.53,.65),(.79,.53 if dead else .39),(1.,.48 if dead else .22)]
        last=0.
        for t,width in levels:
            delta=unit(u+side*(self.rand(-.18,.18)+bend*sin(t*4.2))+Z*(lift*t+self.rand(-.13,.13)))
            p=p+length*(t-last)*delta
            path.append((*p,max(.23,radius*width)))
            last=t
        c=self.limb(path,4 if twig else 6,'twig' if twig else 'fork',radius*.34 if dead else 0.)
        if not twig and not dead:
            for j,turn in [(2,self.rand(-1.19,-.42)),(3,self.rand(.48,1.34))]:
                if j==3 and self.rng.random()>.65:continue
                aim=rz(degrees(turn))@u+Z*self.rand(-.60,.38)
                if abs(aim[2])>.84:aim+=direction(self.rand(-pi,pi))*.62
                self.fork(c[j,:3],aim,length*self.rand(.34,.58),c[j,3]*.69,True,cone)
        return c

    def done(self,height):
        # Exact nominal height, base on the origin, preserving the natural crown offset.
        limits=np.vstack([p for p,uv,n in self.m.parts["Bark"]])
        assert limits[:,2].min()>=-.001,limits[:,2].min()
        scale=height/limits[:,2].max()
        for p,uv,n in self.m.parts["Bark"]:p*=scale
        self.m.organs=self.stats
        return self.m

def tree():
    """A wind-battered oak with a low fork and asymmetrical reaching scaffold limbs."""
    w=Wood("Tree",6748)
    w.foot(26.2)
    stem=w.limb([(0,0,0,30),(0,0,13,26),(-1,-2,32,22),(-7,-3,59,20),(-9,-1,81,18),
            (-5,2,100,19),(3,1,122,17),(10,0,139,15.6),(10,-3,156,14.2),
            (4,-5,180,12.2),(-6,-3,201,11.),(-9,1,222,9.6),(-22,3,242,8.3),
            (-28,7,265,6.3),(-23,12,284,5.3),(-22,14,307,4.),(-17,10,321,2.9),
            (-19,13,337,1.1)],16,'trunk',1.8,True)
    # Major forks are hand shaped in three axes so the crown reads in the round.
    limbs=[
       [(-5,2,100,15.),(-29,9,115,13.),(-43,15,139,11.1),(-68,18,147,9.3),
        (-86,14,156,9.),(-101,12,173,7.3),(-120,18,177,5.5),(-137,29,182,4.),
        (-160,32,196,2.3),(-172,27,210,.9)],
       [(-67,18,148,8.5),(-75,11,169,7.4),(-75,8,191,6.2),(-86,4,215,5.6),
        (-85,8,233,4.3),(-92,17,254,3.5),(-108,19,269,2.3),(-110,26,282,.85)],
       [(6,1,128,13.7),(24,16,143,11.5),(43,21,154,10.3),(63,18,171,9.5),
        (81,20,173,8.1),(103,18,185,6.45),(124,10,182,5.2),(144,12,193,4.),
        (151,12,205,2.62),(170,20,213,.88)],
       [(62,18,171,8.35),(70,22,191,7.5),(74,30,213,5.75),(82,30,223,4.8),
        (98,35,235,3.8),(110,29,254,3.36),(125,28,265,2.),(131,24,281,.82)],
       [(8,-3,150,11.5),(21,-20,161,10.8),(24,-43,169,9.),(32,-57,188,8.2),
        (34,-74,198,6.5),(32,-96,206,5.3),(40,-119,212,4.4),(57,-135,231,2.8),(52,-145,246,1.2)],
       [(-6,-3,201,9.),(-18,-21,214,7.8),(-27,-45,214,6.5),(-43,-67,224,5.7),
        (-51,-76,247,4.3),(-66,-82,254,3.2),(-82,-99,272,2.2),(-100,-102,277,.81)],
       [(8,-2,163,10.4),(11,18,183,9.3),(4,45,191,8.3),(9,61,205,7.3),
        (17,76,212,6.5),(27,93,231,5.4),(32,121,247,4.),(40,137,264,2.4),(39,148,282,.92)],
       [(-43,15,139,8.8),(-50,30,154,7.65),(-56,50,163,6.5),(-74,70,167,5.15),
        (-86,97,171,4.2),(-93,107,188,3.2),(-109,123,196,1.65),(-118,139,218,.74)],
       [(-8,1,217,8.2),(10,-2,230,7.34),(22,-1,243,6.3),(36,-4,244,5.84),
        (47,-9,263,4.6),(60,-4,276,3.2),(64,-11,291,2.8),(76,-8,312,.91)],
       [(-22,3,244,6.2),(-39,2,252,5.3),(-57,4,272,4.2),(-63,12,295,3.55),
        (-70,25,305,2.3),(-78,28,319,.90)],
       [(-27,7,264,5.2),(-24,24,275,4.5),(-34,43,285,3.9),(-43,59,288,3.2),
        (-56,65,302,2.2),(-55,80,317,.78)]]
    for i,path in enumerate(limbs):
        c=w.limb(path,10 if i in (0,2,4,6) else 8)
        for j in range(2,len(c)-1):
            if w.rng.random()<.21:continue
            t=unit(c[j+1,:3]-c[j-1,:3])
            outward=unit(c[j,:3]*V(1,1,0))
            theta=(1 if (i+j)%2 else -1)*w.rand(.58,1.21)
            aim=rz(degrees(theta))@(t*.63+outward*.47)+Z*w.rand(-.47,.56)
            length=w.rand(38.,64.)*min(1.,max(.32,(348.-c[j,2])/58.))
            rad=min(4.6,c[j,3]*w.rand(.51,.79))
            snapped=w.rng.random()<.19
            w.fork(c[j,:3],aim,length*(.52 if snapped else 1.),rad,dead=snapped)
    for j in (10,12,14,15,16):
        reach=(342.-stem[j,2])*.68
        w.fork(stem[j,:3],direction(j*2.4)+Z*.67,min(46.,reach),.55*stem[j,3])
    # Broken stubs and low burls keep the trunk from reading as a smooth pipe.
    for j,a,reach in ((3,3.76,23.),(4,1.17,37.),(5,-.58,55.),(8,-2.5,39.),(11,2.4,28.)):
        t=direction(a)
        p=stem[j,:3]
        r=stem[j,3]
        end=p+t*reach+Z*(reach*.49)
        w.limb([(*p,.60*r),(*(p*.56+end*.44),.49*r),(*end,.28*r)],9,'stump',r*.32)
    return w.done(340.)

def snag():
    """A weather-flagged snag. Short blunt lower spurs give way to a tapered dry crown."""
    w=Wood("Snag",1376)
    w.foot(23.)
    levels=[(0,0,0,25.5),(0,0,12,21.),(1,0,27,17.6),(1,2,47,16.),
            (-3,3,85,14.6),(-6,4,124,14.),(-7,2,161,13.6),(-5,0,197,12.8),
            (0,-4,232,12.),(2,-11,264,11.5),(8,-12,303,10.6),(16,-9,338,9.6),
            (20,-5,365,8.6),(22,1,396,7.7),(19,4,417,7.),(22,10,444,6.2),
            (27,13,474,5.7),(34,12,496,4.7),(39,10,510,4.),(37,10,527,3.4),(40,8,542,2.9)]
    c=w.limb(levels,14,'trunk',6.,True)
    # A lightning-split crown with one longer upright spear.
    for a,h in ((.2,9.),(2.1,14.2),(4.5,7.1)):
        u=direction(a)
        p=c[-2,:3]
        w.limb([(*(p+u),1.68),(*(c[-1,:3]+u*1.85),1.43),
                (*(c[-1,:3]+u*3.1+Z*h),.32)],5,'splinter')
    for i in range(33):
        z=67.+i*14.33+w.rand(-4.,4.)
        p=V(*(np.interp(z,c[:,2],c[:,j]) for j in range(3)))
        r=np.interp(z,c[:,2],c[:,3])
        a=i*2.399+w.rand(-.28,.28)
        u=direction(a)
        v=cross(Z,u)
        dead=i<7 or (i%8==3)
        rad=r*w.rand(.36,.53)
        reach=(100.-.171*max(0.,z-221.))*w.rand(.76,1.14)
        if dead:
            reach=r*w.rand(1.65,4.56)
            v=unit(u+Z*w.rand(-.47,.36))
            w.limb([(*p,rad),(*(p+v*reach*.60),rad*.76),
                 (*(p+v*reach+Z*reach*.11),rad*.58)],7,'stump',rad*.88)
            continue
        arch=w.rand(-.18,.32)
        wind=w.rand(-.17,.22)
        path=[]
        for t,sh in [(0.,1.),(.19,.87),(.41,.74),(.64,.54),(.82,.37),(1.,.16)]:
            h=(arch+.27*min(1.,z/365.))*t-.33*sin(pi*.94*t)
            if z>387.:h+=.22*t
            if t==0.:h=0.
            bend=v*(wind*sin(pi*t)+w.rand(-.042,.042))*t
            gust=X*(t*t*.094)
            point=p+reach*(u*t+Z*h+bend+gust)
            path.append((*point,rad*sh))
        shoot=w.limb(path,7)
        for j in (2,3,4):
            if w.rng.random()<.13:continue
            flip=(-1.)**(i+j)
            aim=u*.64+v*flip*w.rand(.47,.93)+Z*w.rand(-.37,.56)+X*.11
            w.fork(shoot[j,:3],aim,reach*w.rand(.29,.57),shoot[j,3]*.71,
                twig=j==4 or i%2==0,cone=True,dead=w.rng.random()<.16)
    return w.done(550.)

GENERATORS={"Tree":tree,"Snag":snag}

def contacts(model,p,t):
    """Check every sealed piece and trace each attachment back to the main trunk."""
    batch=[]
    n=0
    for role,sides,rings in model.sweeps:
        stop=n+2*sides*rings
        faces=p[t[n:stop]]
        n=stop
        raw,inds=np.unique(faces.reshape(-1,3),axis=0,return_inverse=True)
        a,b,c=inds.reshape(-1,3).T
        edges=np.vstack((np.c_[a,b],np.c_[b,c],np.c_[c,a]))
        u,counts=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
        assert (counts==2).all() and len(np.unique(edges,axis=0))==2*len(u)
        assert len(raw)-len(u)+len(faces)==2
        # The fan center of the first end cap is the embedded attachment origin.
        base=faces[-2*sides,0]
        batch.append((role,base,raw.min(0),raw.max(0),faces))
    assert n==len(t)
    known={i for i,part in enumerate(batch) if part[0]=='trunk'}
    assert len(known)==1
    while len(known)<len(batch):
        before=len(known)
        for i,(role,origin,*rest) in enumerate(batch):
            if i in known:continue
            for j in list(known):
                _,_,lo,hi,faces=batch[j]
                if np.any(origin<lo) or np.any(origin>hi):continue
                # Signed solid angles distinguish enclosed joints from merely nearby parts.
                a,b,c=norm(faces-origin).transpose(1,0,2)
                det=np.einsum('ij,ij->i',a,np.cross(b,c))
                den=1.+(a*b+b*c+c*a).sum(axis=1)
                turns=np.arctan2(det,den).sum()/(2*pi)
                if abs(turns)>.999:
                    known.add(i)
                    break
        assert len(known)>before,[(i,q[:2]) for i,q in enumerate(batch)if i not in known]
    return dict(closed_sweeps=len(batch),open_edges=0,attached_sweeps=len(known)-1,detached_sweeps=0,
                components=model.organs)

def build():
    from materials import add_bark
    import models_qa as qa
    d=json.loads((QA/'materials.json').read_text(encoding='utf8'))
    add_bark(d)
    save(QA/'materials.json',d)
    report={
        'scope':'Offline inspection of original collision-free decorative trees for the arcade course.',
        'origin':'No external meshes. Local NVIDIA SimReady catalog searched for tree, bark, oak, pine, wood_log and snag. No matching tree silhouettes.',
        'pivot':[0.,0.,0.],'units':'Fallout 4 world units, +Z up, origin under the trunk.',
        'trace':{'d_n':'Original GPT ImageGen sources in ../tulou/src/art, see bark.log and bark_d.txt and bark_n.txt.',
                 's':'Original matching GPT ImageGen bark_s.png in art, prompt in art/PROVENANCE.md.',
                 'processing':'Uncropped square channels, Lanczos to 1024 pixels, edge blend, DDS mipmaps, BC1 for albedo and BC5 for normal and specular.'},
        'material':d['materials']['Bark'],
        'sources':{path:record for path,record in d['sources'].items() if 'bark_' in path},
        'models':{}}
    for name,gen in GENERATORS.items():
        model=gen()
        put(DATA/'Meshes'/MOD/(name+'.nif'),model.compile())
        qa.GENERATORS[name]=gen
        result=qa.check(name)
        k,p,uv,normals,u,v,t=next(qa.decode(name))
        assert k=='Bark' and result['draws']==1 and result['authored']==result['triangles']
        assert p[:,2].min()==0. and p[:,2].max()=={'Tree':340.,'Snag':550.}[name]
        result['assembly']=contacts(model,p,t)
        result['triangles_8_instances']=8*len(t)
        report['models'][name]=result
        print(name,result['bounds'],result['assembly'],flush=True)
    save(QA/'trees.json',report)

if __name__=='__main__':
    build()
    if '--render' in sys.argv:
        import models_preview
        models_preview.sheet('trees',[('Tree',10,2),('Snag',-12,3),('Tree',97,15),('Snag',111,-5)],2,634,605,1.9)
        sheet=Image.new('RGB',(1344,1064),(28,38,42))
        for i,(name,yaw,elev,target,width) in enumerate([
            ('Tree',20,5,(0,0,38),142),('Snag',148,9,(0,0,31),125),
            ('Tree',-28,-8,(-5,2,127),164),('Snag',65,-12,(32,12,499),109)]):
            screen=models_preview.preview(name,yaw,elev,668,528,1.72,(target,width))
            sheet.paste(screen,((i%2)*676,(i//2)*536))
        sheet.save(QA/'trees-details.png')
