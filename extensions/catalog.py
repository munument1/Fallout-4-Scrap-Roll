"""Read selected Fallout 4 plugins in load order. Standard library only."""
from __future__ import annotations

import mmap
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

JUNK=frozenset({'MISC'})
ITEMS=frozenset('WEAP ARMO AMMO ALCH BOOK NOTE KEYM INGR'.split())
SCENERY=frozenset('STAT MSTT TREE FURN CONT ACTI SCOL FLOR DOOR'.split())
GROUPS=JUNK|ITEMS|SCENERY
HEADER=struct.Struct('<4sIII')
SUB=struct.Struct('<4sH')
U=struct.Struct('<I')
MAX_RECORD=128*1024*1024

class CatalogError(ValueError):
    pass

def _text(raw:bytes)->str:
    clean=raw.split(b'\0',1)[0]
    try:
        return clean.decode('utf-8')
    except UnicodeDecodeError:
        return clean.decode('cp1252',errors='replace')

def model_path(raw:bytes)->str:
    path=_text(raw).strip().replace('/','\\')
    if path.lower().startswith('meshes\\'):
        path=path[7:]
    if not path.lower().endswith('.nif') or any(ord(c)<32 for c in path):
        return ''
    if ':' in path or any(p in ('','.','..') for p in path.split('\\')):
        return ''
    return path

def entries(b:bytes):
    i=0
    while i<len(b):
        if len(b)-i<6:
            raise CatalogError('Truncated subrecord header')
        k,n=SUB.unpack_from(b,i)
        i+=6
        if k==b'XXXX':
            if n!=4 or len(b)-i<10:
                raise CatalogError('Invalid extended subrecord')
            n=U.unpack_from(b,i)[0]
            k=b[i+4:i+8]
            i+=10
        if n>len(b)-i:
            raise CatalogError('Subrecord outside its parent record')
        yield k,b[i:i+n]
        i+=n

def _path_key(name):
    if not name or any(c in name for c in ('/', '\\', ':', '\0')) or Path(name).suffix.lower() not in {'.esm','.esp','.esl'}:
        raise CatalogError(f'Expected one plugin filename, got {name!r}')
    return name.casefold()

def _roots(paths):
    if isinstance(paths,(str,Path)):
        paths=[paths]
    result=tuple(Path(p).expanduser().resolve() for p in paths)
    if not result or not all(d.is_dir() for d in result):
        raise CatalogError('Pass one or more existing Data directories')
    return result

@dataclass(frozen=True,slots=True)
class Source:
    file:Path
    masters:tuple[str,...]
    flags:int
    start:int

    @property
    def name(self):
        return self.file.name

    @property
    def light(self):
        return bool(self.flags&0x200) or self.file.suffix.casefold()=='.esl'

    def resolve(self,raw_id:int)->tuple[str,int]:
        """Map a disk FormID through this file's MAST slots. No runtime FE indices here."""
        slot,local=raw_id>>24,raw_id&0xffffff
        if slot>len(self.masters):
            raise CatalogError(f'{self.name}: unresolved FormID {raw_id:08X}')
        if slot==len(self.masters):
            if self.light and local>0xfff:
                raise CatalogError(f'{self.name}: new light-plugin ID {local:06X} exceeds 12 bits')
            return self.name,local
        return self.masters[slot],local

def _header(path):
    with path.open('rb') as f:
        header=f.read(24)
        if len(header)!=24:
            raise CatalogError(f'{path.name}: header too short')
        k,n,g,i=HEADER.unpack_from(header)
        if k!=b'TES4' or i or n>MAX_RECORD or g&0x40000:
            raise CatalogError(f'{path.name}: expected a Fallout 4 TES4 header')
        b=f.read(n)
        if len(b)!=n:
            raise CatalogError(f'{path.name}: short TES4 body')
    data=list(entries(b))
    if not any(k==b'HEDR' and len(v)==12 for k,v in data):
        raise CatalogError(f'{path.name}: missing HEDR')
    masters=tuple(_text(v) for k,v in data if k==b'MAST')
    if len(masters)>254 or len({_path_key(m) for m in masters})!=len(masters):
        raise CatalogError(f'{path.name}: invalid master table')
    return Source(path,masters,g,24+n)

def sources(data_dirs,plugins)->tuple[Source,...]:
    """Use explicit source order. Later Data directories take precedence."""
    files={}
    for folder in _roots(data_dirs):
        for file in folder.iterdir():
            if file.suffix.lower() in ('.esm','.esp','.esl') and file.is_file():
                files[file.name.casefold()]=file
    if isinstance(plugins,(str,Path)):
        plugins=[str(plugins)]
    order={}
    for plug in plugins:
        k=_path_key(str(plug))
        if k=='scraprollextras.esp' or k in order:
            raise CatalogError(f'Recursive or repeated input plugin {plug}')
        if k not in files:
            raise CatalogError(f'Missing selected plugin {plug}')
        order[k]=len(order)
    if not order:
        raise CatalogError('Select at least one source plugin')
    result=[]
    for k in order:
        s=_header(files[k])
        for master in s.masters:
            mk=master.casefold()
            if mk not in files:
                raise CatalogError(f'{s.name} requires missing {master}')
            if mk in order and order[mk]>=order[k]:
                raise CatalogError(f'List {master} before its dependent {s.name}')
        result.append(s)
    return tuple(result)

def _decode(f,start,end,flags):
    b=f[start:end]
    if not flags&0x40000:
        return b
    if len(b)<4 or U.unpack_from(b)[0]>MAX_RECORD:
        raise CatalogError('Invalid compressed record length')
    expected=U.unpack_from(b)[0]
    d=zlib.decompressobj()
    out=d.decompress(b[4:],expected+1)
    if len(out)!=expected or not d.eof or d.unused_data:
        raise CatalogError('Compressed record size mismatch')
    return out

def walk(src:Source,groups,signatures):
    """Yield selected records without reading unrelated top-level groups."""
    allowed={s.encode('ascii') for s in groups}
    wanted={s.encode('ascii') for s in signatures}
    with src.file.open('rb') as handle,mmap.mmap(handle.fileno(),0,access=mmap.ACCESS_READ) as f:
        def visit(p,end,depth):
            if depth>20:
                raise CatalogError(f'{src.name}: excessive nested groups')
            while p<end:
                if p+24>end:
                    raise CatalogError(f'{src.name}: truncated record at {p}')
                k,n,g,i=HEADER.unpack_from(f,p)
                nxt=p+n+(0 if k==b'GRUP' else 24)
                if not p+24<=nxt<=end:
                    raise CatalogError(f'{src.name}: malformed size at {p}')
                if k==b'GRUP':
                    if depth or U.pack(g) in allowed:
                        yield from visit(p+24,nxt,depth+1)
                elif k in wanted:
                    if n>MAX_RECORD:
                        raise CatalogError(f'{src.name}: record too large')
                    yield k.decode(),i,g,_decode(f,p+24,nxt,g)
                p=nxt
        yield from visit(src.start,len(f),0)

@dataclass(frozen=True,slots=True)
class Record:
    plugin:str
    form_id:int
    group:str
    edid:str
    file:Path
    obnd:tuple[int,int,int,int,int,int]|None
    modl:str
    flags:int
    has_vmad:bool
    has_full:bool
    has_cvpa:bool
    raw_id:int
    risk_fields:tuple[str,...]
    keyword_ids:tuple[tuple[str,int],...]

def _form(src,kind,i,flags,raw,owner,local):
    data=dict(entries(raw))
    bounds=data.get(b'OBND',b'')
    obnd=struct.unpack('<6h',bounds) if len(bounds)==12 else None
    ground=(b'MOD2',b'MOD4') if kind=='ARMO' else (b'MODL',)
    model=next((m for name in ground if (m:=model_path(data.get(name,b'')))), '')
    full=data.get(b'FULL',b'')
    has_full=bool(len(full)==4 and any(full)) if src.flags&0x80 else bool(full.strip(b'\0 \t\r\n'))
    comps=data.get(b'CVPA',b'')
    cvpa=bool(comps and len(comps)%8==0 and all(
        ref and 0<n<100000 for ref,n in struct.iter_unpack('<Ii',comps)))
    keywords=data.get(b'KWDA',b'')
    kw=tuple(src.resolve(id) for (id,) in struct.iter_unpack('<I',keywords) if id) if len(keywords)%4==0 else ()
    risk={tag.decode() for tag in (b'VMAD',b'DEST',b'YNAM',b'ETYP',b'INAM',b'TNAM',b'XNAM') if tag in data}
    if kind=='BOOK' and data.get(b'DNAM',b'')[:1] not in (b'',b'\0'):
        risk.add('book_effect')
    if kind=='NOTE' and data.get(b'DNAM',b'')[:1] not in (b'',b'\0',b'\1'):
        risk.add('interactive_note')
    if len(keywords)%4:
        risk.add('malformed_keywords')
    return Record(owner,local,kind,_text(data.get(b'EDID',b'')),src.file,obnd,model,flags,
                  b'VMAD' in data,has_full,cvpa,i,tuple(sorted(risk)),kw)

def winning_records(source_files,groups=GROUPS):
    selected={s.name.casefold():s for s in source_files}
    result={}
    for src in source_files:
        for sig,num,flags,raw in walk(src,groups,groups):
            owner,local=src.resolve(num)
            host=selected.get(owner.casefold())
            if host is None:
                continue
            if host.light and local>0xfff:
                raise CatalogError(f'{owner}: light master reference exceeds 12 bits')
            key=(host.name,local)
            if flags&0x20:
                result.pop(key,None)
                continue
            if key in result and result[key].group!=sig:
                raise CatalogError(f'{owner}:{local:06X} changes record type')
            if local:
                result[key]=_form(src,sig,num,flags,raw,host.name,local)
    return tuple(result.values())

def iter_records(data_dirs,plugins,groups=GROUPS)->Iterator[Record]:
    """Unscreened winning bases owned by selected plugins, including unnamed scenery."""
    yield from winning_records(sources(data_dirs,plugins),frozenset(groups))
