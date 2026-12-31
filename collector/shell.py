"""One plain orange ball. Model effects only, never physical duplicate pickups."""
from __future__ import annotations
import struct
import buildkit as K
from buildkit import Nif, P, u, z, fields, SELF
from plain import sphere
from models import ell
from kit import Model
import contact

LIMIT=20

def sockets(raw,anchors):
    n=Nif(raw)
    assert n.types[0]=='NiNode'
    b=n.b[0]
    pos=struct.calcsize("<IIiI3f9ffi")
    count=struct.unpack_from("<I",b,pos)[0]
    assert len(b)==pos+4+count*4
    refs=b[pos+4:]
    for name,(x,y,h),mat in anchors:
        n.str.append(name)
        refs+=u(len(n.b))
        n.types.append('NiNode')
        n.b.append(P("<IIiI3f9ffiI",len(n.str)-1,0,-1,14,x,y,h,*mat,1,-1,0))
    n.b[0]=b[:pos]+u(len(refs)//4)+refs
    data=n.write()
    assert Nif(data).write()==data
    return data

def carrier_mesh(label='SRCollectorPort'):
    carrier=Model("Carrier")
    ell(carrier,"Orange",(0,0,0),(16.,16.,16.),4,2)
    n=Nif(carrier.compile())
    n.str[0]=label
    shape=bytearray(n.b[1])
    struct.pack_into('<f',shape,64,0.003125)
    n.b[1]=bytes(shape)
    return n.write()

def mesh():
    pin=carrier_mesh()
    pivot=("REF_ATTACH_NODE",(0,0,0),(1,0,0,0,1,0,0,0,1))
    anchors=[r for r in contact.pins(64.) if '_' not in r[0] or r[0].startswith(('SRPin6_','SRPin2_'))]
    return {'Meshes/ScrapRoll/Collector/'+k+'.nif':b for k,b in {
        'Ball':sockets(sphere('CoreLarge')[0],[pivot]),
        'Port':pin,
        'Frame':sockets(pin,anchors+[pivot])
    }.items()}

def make():
    files=mesh()
    folder="ScrapRoll\\Collector\\"
    pin=folder+'Port.nif'
    rows=[K.activate(0x810,'Roller',folder+'Ball.nif','SRCFollow',64),
          K.activate(0x811,'Socket',pin),
          K.activate(0x812,'Basis',folder+'Frame.nif'),
          ('CONT',0x813,fields(EDID=z("SRCCargoHold"),OBND=P('<6h',-1,-1,-1,1,1,1),
            FULL=z('Scrap Roll Cargo'),MODL=z(pin),MODT=P('<5I',4,0,0,0,0),DATA=P('<Bf',0,0.)),0)]
    # Each visual slot has an independent, mod-owned display record. No writes
    # to the model path of a player's item or to any record from a master.
    for i in range(LIMIT):
        rows += [
            ('ARTO',0x900+i,fields(EDID=z('SRCDisplay'+str(i)),
             OBND=P('<6h',-16,-16,-16,16,16,16),MODL=z(pin),
             MODT=P('<5I',4,0,0,0,0),DNAM=u(1)),0),
            ('RFCT',0x920+i,fields(EDID=z("SRCProject"+str(i)),
             DATA=P('<3I',SELF+0x900+i,0,4)),0)]
    return rows,files
