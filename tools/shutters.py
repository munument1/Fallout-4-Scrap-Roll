"""Scaleform vector primitives used by the Collector offering timeline."""
import math
from struct import pack

def bits(n,v):
    assert n>=0 and -(1<<(max(n-1,0)))<=v<1<<n
    return format(v & ((1<<n)-1),'0'+str(n)+'b') if n else ''

def binary(s):
    return int(s+'0'*(-len(s)%8),2).to_bytes((len(s)+7)//8,'big')

def width(*v):
    return max(max(abs(i).bit_length()+1 for i in v),2)

def rect(*values):
    values=[round(20*p) for p in values]
    n=width(*values)
    return binary(bits(5,n)+''.join(bits(n,v)for v in values))

def tag(k,data=b''):
    n=len(data)
    return pack('<H',k*64+min(n,63))+(pack('<I',n) if n>=63 else b'')+data

def u(v):
    return pack('<H',v)

def shape(i,color,paths,alpha=255):
    # DefineShape3. All rings share the same fill and alternate winding.
    pts=[p for row in paths for p in row]
    xx,yy=zip(*pts)
    b=u(i)+rect(min(xx),max(xx),min(yy),max(yy))+b'\1\0'+color.to_bytes(3,'big')+bytes([alpha,0,0x10])
    stream=''
    for path in paths:
        q=[(round(x*20),round(y*20)) for x,y in path]
        x,y=q[0]
        n=width(x,y)
        stream+='000101'+bits(5,n)+bits(n,x)+bits(n,y)+'1'
        for nx,ny in q[1:]+[q[0]]:
            dx,dy=nx-x,ny-y
            if dx or dy:
                size=width(dx,dy)
                assert size<=17
                stream+='11'+bits(4,size-2)+'1'+bits(size,dx)+bits(size,dy)
            x,y=nx,ny
    return tag(32,b+binary(stream+'000000'))

def box(x,y,w,h):
    return [(x,y),(x+w,y),(x+w,y+h),(x,y+h)]

def disk(x,y,r,n=60):
    return [(x+r*math.cos(i*math.tau/n),y+r*math.sin(i*math.tau/n))for i in range(n)]

def off(depth):
    return tag(28,u(depth))

def curve(t):
    t=min(max(t,0.),1.)
    return t*t*(3-2*t)

def ellipse(x,y,w,h,n=22):
    return [(x+w*math.cos(i*math.tau/n),y+h*math.sin(i*math.tau/n))for i in range(n)]

def rounded(x,y,w,h,r):
    # Corners of an axis-aligned rounded rectangle, in screen coordinates.
    r=min(r,w*.49,h*.49)
    return [(cx+r*math.cos(a),cy+r*math.sin(a))
            for j,(cx,cy) in enumerate(((x+w-r,y+h-r),(x+r,y+h-r),(x+r,y+r),(x+w-r,y+r)))
            for a in ((j+i/4)*math.pi*.5 for i in range(5))]

def stroke(a,b,r):
    angle=math.atan2(b[1]-a[1],b[0]-a[0])
    return [(x+r*math.cos(t),y+r*math.sin(t)) for k,(x,y) in enumerate((b,a))
            for t in (angle+math.pi*(k-.5+j/6)for j in range(7))]

def flash(x,y,r):
    return [(x+r*u,y+r*v)for u,v in ((0,-1.17),(.23,-.22),(.85,0),(.23,.21),
                                        (0,1.17),(-.22,.22),(-.85,0),(-.23,-.22))]

def outline(points,pad):
    # Offset each edge in its outward normal direction. A miter limit keeps
    # the pointed fins and the scalloped cap teeth from developing spikes.
    edges=[]
    for i,(x,y) in enumerate(points):
        a,b=points[i-1]
        n=math.hypot(y-b,x-a)
        edges.append(((y-b)/n,(a-x)/n))
    if sum(points[i-1][0]*p[1]-points[i-1][1]*p[0] for i,p in enumerate(points))<0:
        pad=-pad
    path=[]
    for i,(x,y) in enumerate(points):
        a,b=edges[i]
        c,d=edges[(i+1)%len(points)]
        s=pad/max(.55,1+a*c+b*d)
        path.append((x+(a+c)*s,y+(b+d)*s))
    return path
