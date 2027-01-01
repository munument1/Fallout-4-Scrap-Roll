"""Small original single-plugin build helpers. All game paths are read-only."""
from __future__ import annotations

import os
import sys
import struct
import tempfile
import shutil
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
# Prefer the Collector catalog over any unrelated module with the same name.
sys.path.insert(0, str(HERE))
import pack_ba2
import pap
from pex import Pex
from nif import Nif

PLUGIN = 'ScrapRollCollector.esp'
MASTERS = ('Fallout4.esm','DLCRobot.esm','DLCworkshop01.esm','DLCCoast.esm',
           'DLCworkshop02.esm','DLCworkshop03.esm','DLCNukaWorld.esm')
SELF = len(MASTERS) << 24
OUT = ROOT / 'build/collect'
P = struct.pack

def u(i):
    return P('<I',i)

def z(s):
    return s.encode('utf-8')+b'\0'

def sub(key, data):
    return key.encode('ascii')+P('<H',len(data))+data

def fields(**values):
    return b''.join(sub(k,v) for k,v in values.items())

def rec(sig,form,body,flags=0):
    return P('<4sIIIIHH',sig.encode(),len(body),flags,form,0,131,0)+body

def vmad(name):
    return P('<HHHH',6,2,1,len(name))+name.encode('ascii')+P('<BH',0,0)

def quest(script, name='SRCCollector', local=0x800):
    return ('QUST',local,fields(EDID=z(name),VMAD=vmad(script),
             DNAM=bytes.fromhex("110100000000000000000000"),NEXT=b"",ANAM=u(0)),0)

def activate(local,name,model,script='',size=1):
    b=sub('EDID',z("SRC"+name))
    if script:
        b+=sub("VMAD",vmad(script))
    b+=fields(OBND=P("<6h",*([-size]*3+[size]*3)),MODL=z(model),
              MODT=P("<5I",4,0,0,0,0),PNAM=u(0x334ccc),FNAM=P("<H",0))
    return ("ACTI",local,b,0)

def message(local,name,body,*choices):
    d=fields(EDID=z("SRC"+name),DESC=z(body),INAM=u(0),DNAM=u(1))
    for c in choices:
        d+=sub("ITXT",z(c))
    return ('MESG',local,d,0)

def holding_cell(cell,ref,name,base,extras=()):
    """A room nobody can enter with one persistent container in it. Its contents are kept by the game's own saves.
    Extras are (signature, reference, base form) and wait there switched off."""
    body=fields(EDID=z(name),DATA=P('<H',1),LTMP=u(0x300E2),XCLW=P('<f',0))
    thing=rec('REFR',SELF+ref,fields(NAME=u(SELF+base),DATA=bytes(24)),0x400)
    thing+=b''.join(rec(sig,SELF+i,fields(NAME=u(form),DATA=bytes(24)),0xC00) for sig,i,form in extras)
    def group(label,kind,data):
        return P('<4sI4sIII',b'GRUP',24+len(data),label,kind,0,0)+data
    i=u(SELF+cell)
    inner=rec('CELL',SELF+cell,body)+group(i,6,group(i,8,thing))
    return group(u(cell%10),2,group(u(cell//10%10),3,inner)),(cell,ref,*(i for _,i,_ in extras))

def plugin(rows,cells=()):
    groups=defaultdict(list)
    seen=set()
    for sig,i,data,flags in rows:
        if not 0x800<=i<0x1000 or i in seen or len(sig)!=4:
            raise ValueError((sig,hex(i)))
        seen.add(i)
        groups[sig].append(rec(sig,SELF+i,data,flags))
    masterlist=b''.join(fields(MAST=z(m),DATA=bytes(8)) for m in MASTERS)
    rooms=b''
    for data,ids in cells:
        if seen&set(ids):
            raise ValueError(ids)
        seen|=set(ids)
        rooms+=data
    if rooms:
        groups['CELL']=[rooms]
    header=fields(HEDR=P('<fII',1.,len(seen)+len(groups)+4*len(cells),max(seen)+1),
                  CNAM=z('Party1Noodle'),SNAM=z('Scrap Roll Collector'))+masterlist
    r=rec("TES4",0,header,0x200)
    # Rooms last, as in the base game: a reference read before its base object becomes an empty thing.
    for key in sorted(groups, key=lambda k: (k == 'CELL', k)):
        body=b''.join(groups[key])
        r+=P("<4sI4sIII",b'GRUP',24+len(body),key.encode(),0,0,0)+body
    return r

def scripts(source, names, extra=None):
    old_api,old_paths=pap.API,pap.S
    try:
        pap.S=source
        pap.API=old_api.copy()
        for k,v in (extra or {}).items():
            pap.API[k]=' '.join(dict.fromkeys((old_api.get(k,'')+' '+v).split()))
        with tempfile.TemporaryDirectory() as t:
            d=Path(t)
            pap.compile_all(tuple(names),source=source,output=d)
            return {'Scripts/'+n+'.pex':(d/(n+'.pex')).read_bytes() for n in names}
    finally:
        pap.API, pap.S=old_api,old_paths

def package(rows,files,cells=()):
    result={PLUGIN:plugin(rows,cells)}
    for texture,kind in ((False,'Main'),(True,'Textures')):
        chosen={k:v for k,v in files.items() if k.startswith('Textures/')==texture}
        name=Path(PLUGIN).stem+' - '+kind+'.ba2'
        blob=pack_ba2.encode(chosen,textures=texture)
        if pack_ba2.decode(blob,textures=texture)!=chosen:
            raise ValueError('Archive readback '+name)
        result[name]=blob
    return result
