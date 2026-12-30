"""Build a local reference-only ScrapRollExtras.esp and matching developer manifest."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import zlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CORE=ROOT/'qa/catalog.json'
if not CORE.is_file():
    CORE=HERE/'core_ids.json'
if not __package__:
    sys.path.insert(0,str(ROOT))
from extensions import actor_zones
from extensions.catalog import CatalogError, GROUPS, HEADER, SUB, U, entries, sources, winning_records, _roots
from extensions.screen import MeshIndex, prepare, canonical

NAME='ScrapRollExtras.esp'
LISTS=((0x800,'junk','ScrapRollExtraJunk'),(0x801,'blocked','ScrapRollExtraBlocked'),
       (0x802,'items','ScrapRollExtraItems'),(0x803,'scenery','ScrapRollExtraScenery'),
       (0x804,'display','ScrapRollExtraDisplay'),(0x805,'actors','ScrapRollExtraActors'),
       (0x806,'leveled','ScrapRollExtraLeveled'),(0x807,'worlds','ActorWorlds'),
       (0x808,'cells','ActorCells'))
# This order is shared with the Atlas and the runtime visual row lookup.
MODELS=('junk','items','scenery','display')
ACTOR_LISTS={'NPC_':'actors','LVLN':'leveled'}
PLAYER=('fallout4.esm',0x7)

def field(tag,data):
    if len(data)>65535:raise CatalogError('Subrecord size overflow')
    return SUB.pack(tag.encode('ascii'),len(data))+data
def z(s):
    return s.encode('utf-8')+b'\0'
def record(tag,num,payload):
    return struct.pack('<4sIIIIHH',tag.encode('ascii'),len(payload),0,num,0,131,0)+payload

def form_lists(rows):
    """Yield root and location FLSTs by increasing local ID."""
    for num,kind,name in LISTS:
        yield num,kind,name,rows[kind]
    zones=rows['zones']
    if set(zones)!={'step','interiors','exteriors'} or zones['step']!=actor_zones.STEP:
        raise CatalogError('Invalid actor zone schema')
    if len(zones['interiors'])!=len(rows['cells']) or len(rows['cells'])>0xF000 or len(rows['worlds'])>254:
        raise CatalogError('Invalid actor zone dimensions')
    actors=rows['actors']+rows['leveled']

    def members(indices):
        if not isinstance(indices,list) or not indices or any(type(i)!=int or not 0<=i<len(actors) for i in indices):
            raise CatalogError('Invalid actor zone membership')
        return [actors[i] for i in indices]

    for i,indices in enumerate(zones['interiors']):
        yield 0x1000+i,None,'ActiveCell'+str(i),members(indices)
    seen=set()
    previous=0
    for entry in zones['exteriors']:
        if not isinstance(entry,list) or len(entry)!=4:
            raise CatalogError('Invalid exterior actor zone')
        w,x,y,indices=entry
        if (any(type(i)!=int for i in (w,x,y)) or not 0<=w<len(rows['worlds'])
                or not -128<=x<=127 or not -128<=y<=127):
            raise CatalogError('Actor zone outside representable grid')
        num=(w+1)*65536+(x+128)*256+y+128
        if num<=previous:
            raise CatalogError('Duplicate or unordered actor zone')
        previous=num
        seen.add(w)
        name=f'ActiveWorld{w}X{x}Y{y}'.replace('-','M')
        yield num,None,name,members(indices)
    if len(seen)!=len(rows['worlds']):
        raise CatalogError('Unreferenced actor world')

def generate(masters,rows):
    if not 1<=len(masters)<=253:
        raise CatalogError('Need 1 to 253 source masters to write an ordinary ESP')
    index={name:i for i,name in enumerate(masters)}
    if len(index)!=len(masters):raise CatalogError('Duplicate master name')
    children=bytearray()
    for count,(num,_,edid,forms) in enumerate(form_lists(rows),1):
        refs=bytearray(field('EDID',z(edid)))
        for r in forms:
            number=r['form_id']
            if not 0<number<=0xffffff:
                raise CatalogError(f'Invalid local ID {number}')
            refs+=field('LNAM',U.pack(index[r['plugin']]<<24|number))
        children+=record('FLST',len(masters)<<24|num,refs)
    body=field('HEDR',struct.pack('<fII',1.,count+1,num+1))+field('CNAM',z('Party1Noodle'))
    body+=field('SNAM',z('Local Scrap Roll form lists. Scenery and display models are proxy-only.'))
    for master in masters:
        body+=field('MAST',z(master))+field('DATA',bytes(8))
    return record('TES4',0,body)+struct.pack('<4sI4sIII',b'GRUP',len(children)+24,b'FLST',0,0,0)+children

def verify(raw,manifest):
    def require(test,why):
        if not test:raise CatalogError('Output check failed: '+why)
    require(len(raw)>=72,'file size')
    typ,n,fl,uid=HEADER.unpack_from(raw)
    require((typ,fl,uid)==(b'TES4',0,0),'header type and flags')
    h=list(entries(raw[24:24+n]))
    require(manifest['schema']==3,'sidecar schema')
    masters=[x[:-1].decode('utf-8') for k,x in h if k==b'MAST']
    require(masters==manifest['masters'],'MAST order')
    rank={name:i for i,name in enumerate(masters)}
    require(manifest['lists']=={key:i for i,key,_ in LISTS},'list ID table')
    require(manifest['counts']=={key:len(manifest[key]) for _,key,_ in LISTS},'list counts')
    p=24+n
    tag,total,label,group=struct.unpack_from('<4sI4sI',raw,p)
    require((tag,total,label,group)==(b'GRUP',len(raw)-p,b'FLST',0),'single top-level FLST group')
    p+=24
    used=set()
    searchable=set()
    for count,(num,category,name,forms) in enumerate(form_lists(manifest),1):
        tag,n,fl,uid=HEADER.unpack_from(raw,p)
        require((tag,fl,uid)==(b'FLST',0,(len(masters)<<24)|num),'FLST identity')
        values=list(entries(raw[p+24:p+24+n]))
        require(values[0]==(b'EDID',z(name)),'list EDID')
        ids=[]
        for tag,ref in values[1:]:
            require(tag==b'LNAM' and len(ref)==4,'LNAM only')
            value=U.unpack(ref)[0]
            require(value>>24<len(masters),'master remap')
            ids.append((masters[value>>24],value&0xffffff))
        require(ids==[(r['plugin'],r['form_id']) for r in forms],'sidecar parity '+name)
        require(len(ids)==len(set(ids)),'duplicate entry')
        if category in ACTOR_LISTS.values() or category in ('worlds','cells',None):
            require(all(set(r)=={'plugin','form_id'} for r in forms),'actor identity fields')
            require(all(i and (owner.casefold(),i)!=PLAYER for owner,i in ids),'invalid actor or player base')
            require(ids==sorted(ids,key=lambda x:(rank[x[0]],x[1])),'actor list order')
        if category is None:
            require(ids and searchable.issuperset(ids),'unknown actor in zone')
        else:
            require(used.isdisjoint(ids),'overlap between root form lists')
            used.update(ids)
            if category in ACTOR_LISTS.values():
                searchable.update(ids)
        p+=24+n
    require(struct.unpack('<fII',h[0][1])==(1.,count+1,num+1),'header counts')
    require(p==len(raw),'unverified trailing records')

def as_zip(esp):
    target=io.BytesIO()
    with ZipFile(target,'w') as archive:
        info=ZipInfo(NAME,(2025,1,1,0,0,0))
        info.compress_type=ZIP_DEFLATED
        info.external_attr=0o100644<<16
        archive.writestr(info,esp)
    raw=target.getvalue()
    with ZipFile(io.BytesIO(raw)) as archive:
        if archive.namelist()!=[NAME] or archive.read(NAME)!=esp:
            raise CatalogError('Archive verification failed')
    return raw

def external_row(r):
    return {'plugin':r.plugin,'form_id':r.form_id,'group':r.group,'edid':r.edid,
            'obnd':list(r.obnd),'modl':r.modl,'has_full':r.has_full}

def actor_lists(inputs,rank):
    """Index all selectable actor bases, including leveled and scripted spawns.

    Search by the original owner's form ID even when a later plugin overrides
    the base. Model screening and inventory limits apply only to visual rows.
    """
    result={key:[] for key in ACTOR_LISTS.values()}
    bases=winning_records(inputs,ACTOR_LISTS)
    for base in sorted(bases,key=lambda r:(rank[r.plugin],r.form_id)):
        if (base.plugin.casefold(),base.form_id)==PLAYER:
            continue
        result[ACTOR_LISTS[base.group]].append({'plugin':base.plugin,'form_id':base.form_id})
    return result

def core_ids(file):
    doc=json.loads(Path(file).read_text('utf-8-sig'))
    ids={int(r['form'],16) for r in doc['items']}
    if not ids or len(ids)!=doc['accepted'] or not all(0<i<=0xffffff for i in ids):
        raise CatalogError('Expected a complete qa/catalog.json')
    return ids

def build(data_dirs,plugins,*,catalog=CORE,limits=None):
    dirs=_roots(data_dirs)
    inputs=sources(dirs,plugins)
    core=core_ids(catalog)
    meshes=MeshIndex(dirs,inputs)
    candidates=winning_records(inputs,GROUPS)
    groups,blocked,exclusions,checks,donors=prepare(inputs,candidates,core,meshes)
    rank={s.name:i for i,s in enumerate(inputs)}
    trunc={}
    rows={}
    for k,v in groups.items():
        v.sort(key=lambda r:(rank[r.plugin],r.form_id))
        limit=(limits or {}).get(k)
        if limit is not None and limit<0:raise CatalogError('Limits must be nonnegative')
        rows[k]=[external_row(r) for r in v[:limit]]
        trunc[k]=len(v)-len(rows[k])
    active={(r['plugin'].casefold(),r['form_id']) for k in ('junk','items') for r in rows[k]}
    refs=[(p,n) for p,n,base in blocked if base in active]
    rows['blocked']=[{'plugin':p,'form_id':n} for p,n in sorted(refs,key=lambda v:(rank[v[0]],v[1]))]
    rows.update(actor_lists(inputs,rank))
    rows['worlds'],rows['cells'],zones=actor_zones.layout(inputs,rows['actors']+rows['leveled'])
    used={r['plugin'] for records in rows.values() for r in records}
    if not any(rows[k] for k in MODELS):
        raise CatalogError('No eligible models found. Verify the selected plugins, archive files and loose Meshes paths.')
    masters=[s.name for s in inputs if s.name in used]
    display_sources={str(i):{'plugin':d.plugin,'form_id':d.form_id,'group':d.group,'edid':d.edid}
        for i,r in enumerate(rows['display']) if (d:=donors.get(canonical(r['plugin'],r['form_id'])))}
    manifest={'schema':3,'selected':[s.name for s in inputs],'masters':masters,'zones':zones,
        'light_masters':[s.name for s in inputs if s.name in used and s.light],
        'lists':{k:num for num,k,_ in LISTS},**rows,
        'counts':{k:len(v) for k,v in rows.items()},'covered_core_ids':len(core),
        'by_type':dict(sorted(Counter(r['group'] for k in groups for r in rows[k]).items())),
        'display_sources':display_sources,
        'display_by_type':dict(sorted(Counter(r['group'] for r in rows['display']).items())),
        'excluded':exclusions,'truncated':trunc,'placement_checks':checks,
        'policy':'Scenery and display are visual-only. Actor and leveled lists are for reference searches. Runtime availability and quest checks still apply.'}
    light=set(manifest['light_masters'])
    for name,records in rows.items():
        for r in records:
            if r['plugin'] in light and not 0<r['form_id']<=4095:
                raise CatalogError('A selected light plugin exceeds 12 bits')
            if name!='blocked' and r['plugin'].casefold()=='fallout4.esm' and r['form_id'] in core:
                raise CatalogError('Overlap with the core catalog')
    raw=generate(masters,manifest)
    verify(raw,manifest)
    archive=as_zip(raw)
    manifest['esp_sha256']=hashlib.sha256(raw).hexdigest()
    manifest['zip_sha256']=hashlib.sha256(archive).hexdigest()
    return archive,manifest

def safe_output(out,roots):
    out=Path(out).resolve()
    protected=[*_roots(roots),ROOT/'build',ROOT/'standalone']
    if any(out==p or p in out.parents for p in protected):
        raise CatalogError('Use a separate output folder outside all game Data and core build folders')
    for suffix in ('.zip','.json'):
        target=out/(Path(NAME).stem+suffix)
        if target.is_symlink() or (target.exists() and target.stat().st_nlink>1):
            raise CatalogError('Refusing linked output files')
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',action='append',required=True,metavar='DIR',help='Data or mod root, repeated lowest to highest priority')
    parser.add_argument('--plugin',action='append',required=True,metavar='NAME',help='One selected plugin filename, repeated in load order')
    parser.add_argument('--out',type=Path,default=HERE/'out',help='Output directory for one ZIP and one JSON sidecar')
    parser.add_argument('--catalog',type=Path,default=CORE,help='Core whitelist for duplicate exclusion')
    for k in MODELS:
        parser.add_argument('--max-'+k,type=int,default=None,help='Optional cap for small test builds')
    args=parser.parse_args()
    try:
        out=safe_output(args.out,args.data)
        limits={k:getattr(args,'max_'+k) for k in MODELS}
        archive,manifest=build(args.data,args.plugin,catalog=args.catalog,limits=limits)
        text=json.dumps(manifest,ensure_ascii=False,separators=(',',':'))+'\n'
        out.mkdir(exist_ok=True,parents=True)
        (out/'ScrapRollExtras.zip').write_bytes(archive)
        (out/'ScrapRollExtras.json').write_text(text,encoding='utf-8')
        print('Generated',out/'ScrapRollExtras.zip',manifest['counts'])
        print('Verified',manifest['esp_sha256'],manifest['by_type'])
    except (OSError,ValueError,KeyError,struct.error,zlib.error) as exc:
        parser.error(str(exc))
if __name__=='__main__':
    main()
