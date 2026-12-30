"""Build the internal permit link input and the runtime script for ScrapRoll.esp."""
import hashlib
import json
import mmap
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import zlib

from build import API, CAPRICA, HERE, ROOT, Pex, clean, declarations
from survey import DATA, REC, fields, key

OUT = ROOT / "standalone/Data"
NAME = "ScrapRollArcade"
PLAN = json.loads((HERE / "arcade_targets.json").read_text("utf-8"))
EXTRA_API = {**API, "Form":"GetFormID", "FormList":"GetAt GetSize",
             "Game":API["Game"]+" GetFormFromFile IsPluginInstalled",
             "ObjectReference":API["ObjectReference"]+" GetBaseObject Disable DisableNoWait Lock SetOpen GetOpenState IsLocked Is3DLoaded"}
ALLOWED_BASES = {"0003251C":"DefaultSetStageTrigger", "0003251F":"DefaultSetStageTriggerPlayerOnly",
                 "000CB1D0":"DefaultSetStageTriggerMultiActor", "000057FE":"DefaultStartQuestTrigger",
                 "00077A88":"DExtMainGateDoorAnim01"}
IDS = [x["id"] for x in PLAN]
PERSISTENT = [r["id"] for r in PLAN if r["op"] == "quiet" and r["persistent"]]

def sha(b):
    return hashlib.sha256(b).hexdigest()

def source(f, start, end, wanted):
    while start < end:
        sig, size, flags, fid = REC.unpack_from(f, start)
        if sig == b"GRUP":
            if (fid == 0 and flags.to_bytes(4,"little") not in (b"WRLD",b"CELL",b"ACTI",b"DOOR") or
                fid == 1 and flags not in (0x3C,0xF94,0x54BD5)):
                start += size
                continue
            yield from source(f,start+24,start+size,wanted)
            start += size
            continue
        stop = start+24+size
        if fid in wanted:
            body = f[start+24:stop]
            if flags & 0x40000:
                body = zlib.decompress(body[4:])
            yield key(fid), sig, flags, dict(fields(body)), sha(f[start:stop])
        start = stop

def verify_source():
    if not __debug__:
        raise RuntimeError("This generator requires verification assertions.")
    assert len(PLAN) == 20 and len(set(IDS)) == 20 and len(PERSISTENT) == 8
    assert PERSISTENT == IDS[:8] and IDS[-1] == "00077A87"
    assert [r["quest"] for r in PLAN[:5]] == ["000190BC"] * 5
    assert [r["stage"] for r in PLAN[:5]] == [1,2,3,40,90]
    wanted = {int(x,16) for x in IDS+list(ALLOWED_BASES)}
    with (DATA/"Fallout4.esm").open("rb") as h, mmap.mmap(h.fileno(),0,access=mmap.ACCESS_READ) as f:
        rows = {k:(sig,flags,d,hash_) for k,sig,flags,d,hash_ in source(f,REC.unpack_from(f)[1]+24,len(f),wanted)}
    assert set(rows) == set(IDS+list(ALLOWED_BASES))
    for base, edid in ALLOWED_BASES.items():
        sig, flags, d, digest = rows[base]
        assert d[b"EDID"][:-1].decode() == edid
        if base == "00077A88":
            assert sig == b"DOOR" and b"VMAD" not in d
        else:
            assert sig == b"ACTI" and b"MODL" not in d
    for t in PLAN:
        sig, flags, d, digest = rows[t["id"]]
        assert sig == b"REFR" and not flags & 0x820
        assert digest == t["sha256"], f"Unexpected master data for {t['id']}. Review the reference before rebuilding."
        assert bool(flags & 0x400) == t["persistent"] and d.get(b"EDID",b"")[:-1].decode() == t["edid"]
        assert key(int.from_bytes(d[b"NAME"],"little")) == t["base"] and t["base"] in ALLOWED_BASES
        if t["op"] == "gate":
            assert t["base"] == "00077A88" and set(d) == {b"EDID",b"NAME",b"XLOC",b"DATA"}
        else:
            assert t["op"] == "quiet" and t["base"] != "00077A88"
            assert set(d) - {b"EDID",b"XLYR"} == {b"VMAD", b"NAME", b"XPRM", b"DATA"}
            assert struct.pack("<I",int(t["quest"],16)) in d[b"VMAD"]
            if t["stage"]:
                assert b"StageToSet\x03\x01"+struct.pack("<I",t["stage"]) in d[b"VMAD"]
    return rows

def plugin():
    def sub(name, value):
        return struct.pack("<4sH", name, len(value)) + value
    def rec(name, fid, body, flags=0):
        return struct.pack("<4sIIIIHH",name,len(body),flags,fid,0,131,0)+body
    head = sub(b"HEDR",struct.pack("<fII",1.0,2,0x801))
    head += sub(b"CNAM",b"Party1Noodle\x00")
    head += sub(b"SNAM",b"Scrap Roll dedicated new game only. Never load a campaign save.\x00")
    head += sub(b"MAST",b"Fallout4.esm\x00")+sub(b"DATA",bytes(8))
    forms = sub(b"EDID", b"ScrapRollArcadePermit\x00")
    forms += b"".join(sub(b"LNAM",struct.pack("<I",int(fid,16))) for fid in PERSISTENT)
    body = rec(b"FLST",0x01000800,forms)
    return rec(b"TES4",0,head)+struct.pack("<4sI4sIII",b"GRUP",len(body)+24,b"FLST",0,0,0)+body

def verify_plugin(data):
    sig, size, flags, uid = REC.unpack_from(data)
    assert sig == b"TES4" and uid == 0 and flags == 0
    off = size + 24
    d = dict(fields(data[24:off]))
    assert d[b"MAST"] == b"Fallout4.esm\x00" and struct.unpack("<fII",d[b"HEDR"]) == (1.,2,0x801)
    assert REC.unpack_from(data,off) == (b"GRUP",len(data)-off,int.from_bytes(b"FLST","little"),0)
    off += 24
    assert REC.unpack_from(data,off) == (b"FLST",len(data)-off-24,0,0x01000800)
    content = list(fields(data[off+24:]))
    assert content[0] == (b"EDID",b"ScrapRollArcadePermit\x00")
    assert content[1:] == [(b"LNAM",struct.pack("<I",int(fid,16))) for fid in PERSISTENT]

def script():
    code = (HERE/(NAME+".psc.in")).read_text("utf-8")
    rows = []
    for i,t in enumerate(PLAN[:-1]):
        rows.append(f'    refs[{i}] = 0x{t["id"]}')
        rows.append(f'    bases[{i}] = 0x{t["base"]}')
    return code.replace("@TARGETS@", "\n".join(rows))

def compile_arcade():
    with tempfile.TemporaryDirectory(dir=HERE, prefix="arcade-") as td:
        cwd = Path(td)
        declarations(cwd, EXTRA_API)
        shutil.copyfile(HERE/"ScrapRollTravel.psc",cwd/"ScrapRollTravel.psc")
        (cwd/(NAME+".psc")).write_text(script(), "utf-8")
        (cwd/"flags.flg").write_text("Flag Hidden 0\nFlag Conditional 1\n","utf-8")
        subprocess.run([str(CAPRICA.resolve()), "-g", "fallout4", "-r", "--final", "--enable-debug-info=0",
                        "-f", "flags.flg", "--async-read=0", "--async-write=0", NAME+".psc"],cwd=cwd,check=True)
        return clean((cwd/(NAME+".pex")).read_bytes(),NAME,("Prepare","Warp"))

def verify_pex(raw):
    p = Pex(raw)
    assert p.name == NAME and not p.variables and not p.properties
    assert set(p.functions) == {"Prepare","Warp"}
    calls = []
    plugin_calls = []
    for _,_,_,code in p.functions.values():
        for op,args in code:
            if op == "CallMethod":
                assert args[0] in "GetAt GetSize GetFormID IsDeleted GetBaseObject IsDisabled Disable DisableNoWait IsLocked Lock Is3DLoaded GetOpenState SetOpen".split()
                calls.append(str(args[0]))
            if op == "CallStatic":
                if args[0].lower() == "game" and args[1] in ("IsPluginInstalled", "GetFormFromFile"):
                    plugin_calls.append((str(args[1]), args[3:]))
                assert (args[0].lower(),args[1].lower()) in {
                    ("game","isplugininstalled"),("game","getformfromfile"),("game","getform"),
                    ("scraprolltravel","warp"),("scraprollarcade","prepare")}
    assert all(k in calls for k in ("Disable","DisableNoWait","Lock","SetOpen"))
    assert plugin_calls == [("IsPluginInstalled", ["ScrapRoll.esp"]),
                            ("GetFormFromFile", [0x1200, "ScrapRoll.esp"])]
    assignments = [(args[0],args[1],args[2]) for op,args in p.functions["Prepare"][3] if op=="ArraySetElement"]
    for i,row in enumerate(PLAN[:-1]):
        assert ("refs",i,int(row["id"],16)) in assignments and ("bases",i,int(row["base"],16)) in assignments
    assert len(assignments) == 38

def build():
    verify_source()
    esp = plugin()
    verify_plugin(esp)
    pex = compile_arcade()
    verify_pex(pex)
    (OUT/"Scripts").mkdir(parents=True,exist_ok=True)
    (OUT/(NAME+".esp")).write_bytes(esp)
    (OUT/"Scripts"/(NAME+".pex")).write_bytes(pex)
    print(f"{NAME}.esp {len(esp)} bytes, one new form list, zero overrides. {sha(esp)}")
    print(f"{NAME}.pex {len(pex)} bytes, {len(PLAN)-1} exact trigger candidates and one gate. {sha(pex)}")
if __name__ == "__main__":
    build()
