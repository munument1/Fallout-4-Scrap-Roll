"""Read the yard's installed metadata and inspect generated plugin bytes in memory."""
from pathlib import Path
import mmap
import re
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from survey import DATA, ROOT, REC, SUB, fields, key
from ba2 import BA2
from nif import Nif

def number(data):
    return int.from_bytes(data, "little")

def rows(f, pos, end, tags, selected):
    """Read only top-level master groups used by the yard builder."""
    while pos < end:
        sig, sz, flags, uid = REC.unpack_from(f, pos)
        if sig == b"GRUP":
            if uid == 0 and flags.to_bytes(4, "little") in tags:
                yield from rows(f, pos+24, pos+sz, tags, selected)
            pos += sz
            continue
        p = pos
        pos += sz + 24
        if sig not in tags or (flags & 32) or uid not in selected:
            continue
        b = f[p+24:pos]
        if flags & 0x40000:
            b = zlib.decompress(b[4:])
        yield sig.decode(), uid, dict(fields(b))

def data(tags, selected):
    with (DATA/"Fallout4.esm").open("rb") as h, mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ) as f:
        yield from rows(f,REC.unpack_from(f)[1]+24,len(f),{s.encode() for s in tags},selected)

def text(d,t):
    return d.get(t,b"").rstrip(b"\0").decode("latin1")

def check_model_name(model):
    """Require a relative model filename, preserving its exact archive spelling."""
    assert isinstance(model,str) and model.lower().endswith(".nif") and len(model)<260
    parts=model.split("/")
    assert parts[0].casefold() not in {"meshes","precombined","data"}, model
    for part in parts:
        assert re.fullmatch(r"[A-Za-z0-9_ .()-]+",part) and part==part.strip(" ."), model
        assert not re.fullmatch(r"(?i:aux|nul|prn|con|lpt[1-9]|com[1-9])",part.partition(".")[0]), model

def check_sources(models,inventory=None):
    """Resolve instance models and bounds against locally installed master metadata."""
    if not __debug__:
        raise RuntimeError("Assertions required for the yard audit")
    if not any(row.get("instances") for row in models.values()):
        return 0
    if inventory is None:
        import harbor_buildings
        inventory=harbor_buildings.load(DATA)
    count=0
    for mesh,row in models.items():
        for item in row.get("instances",()):
            source=item["source"]
            original=inventory.get(source)
            assert original is not None, (mesh,source)
            check_model_name(item["model"])
            assert item["model"] in (original.model,*original.lod), (mesh,source,item["model"])
            if "near" in item:
                check_model_name(item["near"])
                assert item["near"] == original.model, (mesh,source,"unexpected close model")
                slots=getattr(original,"lod_slots",original.lod)
                last=next((p for p in reversed(slots)
                           if p and p.casefold()!=original.model.casefold()),None)
                assert item["model"] == last, (mesh,source,"unexpected distant slot")
            assert tuple(item["box"])==original.bounds, (mesh,source,item["box"])
            count+=1
    return count

def check_enable_parent(items,parent,*,wrapper=False):
    """Only a same-state XESP link may hide the visuals when a lot is collected."""
    assert len(items) in (3,4) and items[1][0]==b"XESP" and len(items[1][1])==8
    target,flags=struct.unpack("<II",items[1][1])
    assert target==parent and flags in (0,2), (key(target),key(parent),flags)
    if wrapper:
        assert flags==0, (key(target),"LOD enable parent must have no flags")
    return items[1]

def inspect_plugin(blob):
    """Index our uncompressed, single-master ESP without losing repeated LNAMs.

    Unlike the installed master reader above, the yard writer only emits plain
    16-bit subrecord lengths. Check every boundary, including any trailing bytes.
    Paths contain (group kind, label) pairs from the root down to each record.
    """
    if not __debug__:
        raise RuntimeError("Assertions required for the yard audit")
    records={}
    groups=[]
    # Generated records use form version 131 with zeroed revision metadata.
    record_tail=struct.pack("<IHH",0,131,0)
    group_tail=bytes(8)
    def visit(pos,end,path=()):
        while pos<end:
            assert pos+24<=end, ("short record header",pos)
            tag,size,flags,uid=REC.unpack_from(blob,pos)
            if tag==b"GRUP":
                assert 24<=size<=end-pos and len(path)<5, ("invalid group",pos)
                assert blob[pos+16:pos+24]==group_tail, ("group metadata",pos)
                child=path+((uid,flags),)
                groups.append(child)
                visit(pos+24,pos+size,child)
                pos+=size
                continue
            assert uid not in records and (uid==0 or uid>>24==1), key(uid)
            assert (uid==0)==(pos==0) and (uid==0)==(tag==b"TES4")
            assert blob[pos+16:pos+24]==record_tail, key(uid)
            pos+=24
            stop=pos+size
            assert stop<=end and not flags&0x40000, key(uid)
            values=[]
            while pos<stop:
                assert pos+SUB.size<=stop, ("short subrecord header",key(uid))
                field,n=SUB.unpack_from(blob,pos)
                pos+=SUB.size
                assert field!=b"XXXX" and pos+n<=stop, (key(uid),field)
                values.append((field,blob[pos:pos+n]))
                pos+=n
            records[uid]=(tag,flags,path,tuple(values))
        assert pos==end
    visit(0,len(blob))
    assert 0 in records
    return records,groups
