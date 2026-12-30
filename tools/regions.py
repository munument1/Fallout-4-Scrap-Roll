"""Build the F8 region list and guarded Papyrus routes from one data file."""
import json
import math
from pathlib import Path
import re

DEFAULT=Path(__file__).resolve().parents[1]/'travel/regions.json'
BASE=('Commonwealth','Far Harbor','Nuka-World','The Castle')
CODES=(3,10,11,13)
PAGE=6
MAX=PAGE*12
RESERVED_PLUGINS = frozenset(("scraproll.esp", "scraprollarcade.esp", "scraprollyard.esp",
                              "scraprollextras.esp", "scraprollatlas.esp",
                              "scraprollcostume.esl", "scraprollquiet.esl"))

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError(f'Duplicate key {k!r}')
        result[k]=v
    return result

def read(path=DEFAULT):
    data=json.loads(Path(path).read_text('utf8'),object_pairs_hook=unique)
    return validate(data)

def validate(data):
    if not isinstance(data,list) or len(data)>MAX:raise ValueError('Expected a list of at most 72 regions')
    labels={k.casefold() for k in (*BASE,'Keep rolling','Resume map','More regions','Back','Next')}
    seen=set()
    result=[]
    for i,row in enumerate(data,5):
        if not isinstance(row,dict) or not {'label','plugin','marker','world'}<=set(row)<={
                'label','plugin','marker','world','offset','heading'}:raise ValueError(f'Unexpected region fields at {i-5}')
        label,plugin=row["label"],row["plugin"]
        if not (type(label)==str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .,'&()_-]{0,26}",label)
                and label.strip()==label and label.casefold() not in labels):
            raise ValueError(f'Invalid, duplicate or reserved label {label!r}')
        labels.add(label.casefold())
        if not (type(plugin)==str and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 _+.'()-]{0,105}\.(esm|esp|esl)",plugin,re.I | re.ASCII)
                and '..' not in plugin and plugin.casefold() not in RESERVED_PLUGINS):
            raise ValueError(f'Invalid plugin {plugin!r}')
        def form(key):
            val=row[key]
            if not (isinstance(val,str) and re.fullmatch('[a-fA-F0-9]{1,6}',val) and int(val,16)>0):
                raise ValueError('Expected a nonzero local hexadecimal FormID for '+key)
            if plugin.lower().endswith('.esl') and int(val,16)>0xfff:raise ValueError('Light plugin ID exceeds 12 bits')
            return int(val,16)
        marker,world=form('marker'),form('world')
        token=(plugin.casefold(),marker)
        if marker==world or token in seen:raise ValueError('Identical marker and world or duplicate marker')
        seen.add(token)
        xyz=row.get("offset",[0,0,0])
        yaw=row.get("heading",-1)
        if not isinstance(xyz,list) or len(xyz)!=3 or not all(type(v) in (int,float) and abs(v)<=384
                and math.isfinite(v) for v in xyz) or type(yaw) not in (int,float) or not (yaw==-1 or 0<=yaw<360 and round(yaw,4)<360):
            raise ValueError('Expected three offsets within 384 units and a heading of -1 or [0,360) at four decimal places')
        result.append(dict(label=label,plugin=plugin,marker=marker,world=world,vector=(*xyz,yaw),code=i))
    return result

def menus(msg,records):
    for level in range(2):
        options=["Keep rolling",*BASE[:3],"Resume map" if level else BASE[3]]
        if records:options.append("More regions")
        msg(0x83B+level,"Travel"+str(level),"SCRAP ROLL      REGION TRAVEL\n\nChoose a destination. Keep your size and score.",options)
    for page,j in enumerate(range(0,len(records),PAGE)):
        options=["Back"]+[x["label"] for x in records[j:j+PAGE]]
        if j+PAGE<len(records):options.append('Next')
        msg(0x870+page,'ExtraRegions'+str(page),"SCRAP ROLL      MORE REGIONS\n\nChoose an installed region.",options)

def blocks(records):
    lookup=[]
    names=[]
    actions=[]
    for i,(label,slot) in enumerate(zip(BASE,CODES),1):
        name="If" if i==1 else "ElseIf"
        names.append(f'    {name} number == {i}\n        Return "{label}"')
        actions.append(f'    {name} number == {i}\n        Return Jump({slot}, true, diameter)')
    for r in records:
        i=r['code']
        label=r['label']
        addon=i-1
        plugin=r['plugin']
        key=f"0x{r['marker']:06X}"
        world=f"0x{r['world']:06X}"
        vector=", ".join(f"{v:.4f}" for v in r["vector"])
        lookup.append(f'    ElseIf addon == {addon}\n        If Game.IsPluginInstalled("{plugin}")\n'
                      f'            Return Game.GetFormFromFile(fid, "{plugin}")\n        EndIf')
        names.append(f'    ElseIf number == {i}\n        Return "{label}"')
        actions.append(f'    ElseIf number == {i}\n'
                       f'        Return RegionalLanding({key}, {world}, {addon}, {vector})')
    return {'EXTRA_LOOKUP':'\n'.join(lookup),'REGION_NAMES':'\n'.join(names),
            'REGION_GO':'\n'.join(actions),'ADDITIONS':str(len(records))}
