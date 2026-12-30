"""Read only the ESM metadata needed to audit Scrap Roll. Never export meshes or script bodies."""
from functools import cache
import mmap
import os
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("FALLOUT4_DATA", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"))
sys.path.insert(0, str(ROOT / "tools"))
from ba2 import BA2

# File, menu title, direct heading, world, cell, map marker and (optional) required quest.
# Zero world means an interior. DLC IDs below are file-local, before a load-order remap.
STARTS = [
    ("Fallout4", "Sanctuary Hills", 0x6623E, 0x3C, 0, 0x72A48, 0),
    ("Fallout4", "Red Rocket", 0x1647E8, 0x3C, 0, 0x24FBE, 0),
    ("Fallout4", "Starlight Drive-In", 0xFBA50, 0x3C, 0, 0x24F95, 0),
    ("Fallout4", "Diamond City", 0x1CAD7, 0xF94, 0, 0x1CAD8, 0),
    ("Fallout4", "Goodneighbor", 0x22627, 0x54BD5, 0, 0x22628, 0),
    ("Fallout4", "Concord", 0x247313, 0x3C, 0, 0x82138, 0),
    ("Fallout4", "Boston Common", 0x78DB3, 0x3C, 0, 0x78DB2, 0),
    ("Fallout4", "The Institute", 0x16349A, 0, 0x2A199, 0x2B7CC, 0x229EC),
    ("DLCCoast", "Far Harbor", 0x01005C7C, 0x01000B0F, 0, 0x01005C7A, 0x01001B40),
    ("DLCNukaWorld", "Nuka-Town USA", 0x01049117, 0x0100290F, 0, 0x0102446D, 0x01000801),
    ("DLCNukaWorld", "Nuka-Town Market", 0x010557FE, 0x01053C58, 0, 0x010557ED, 0x01000801),
]
ORIGINAL_HEADINGS = {"Red Rocket":0x10C454, "Concord":0x6623B}
# The Castle's remote map-marker heading is on the approach road. Use the
# dedicated courtyard heading for the fixed start and the fourth F8 option.
CASTLE = 0x3E505
EXTRA = {
    "DLCNukaWorld": {0x01049116, 0x01054207, 0x010549F7},
    "Fallout4": {
        CASTLE, 0x2BCA5, 0xAB334, 0xE189, 0x237AC2,
        0x247309, *ORIGINAL_HEADINGS.values(), 0x5632D, 0x1992C, 0x12F822, 0x114670, 0x1CAD6, 0x1337EE, 0x1337F2, 0x184FD9,
        0x90E59, 0x76A38, 0xAE51C, 0x173ED9, 0x2BF21, 0x229E7, 0x43275, 0xBACFF,
        0x475DF, 0x4716C, 0x1D966, 0x1D810, 0x106D99, 0x98148, 0x2D587, 0x731A4, 0xBAFB0,
    }
}
REC = struct.Struct("<4sIII")
SUB = struct.Struct("<4sH")

def key(number):
    return f"{number:08X}"

def fields(data):
    pos = 0
    while pos + 6 <= len(data):
        tag, size = SUB.unpack_from(data, pos)
        pos += 6
        if tag == b"XXXX":
            size = struct.unpack_from("<I", data, pos)[0]
            tag = data[pos + 4:pos + 8]
            pos += 10
        assert pos + size <= len(data)
        yield tag, data[pos:pos + size]
        pos += size

@cache
def english(file):
    archive = BA2(DATA / (file + (" - Interface.ba2" if file == "Fallout4" else " - Main.ba2")))
    try:
        blob = archive.get("strings/" + file + "_en.strings")
    finally:
        archive.f.close()
    count = struct.unpack_from("<I", blob)[0]
    first = 8 + count * 8
    offsets = dict(struct.iter_unpack("<II", blob[8:first]))
    def read(i):
        if i not in offsets:
            return ""
        pos = first + offsets[i]
        return blob[pos:blob.find(bytes(1), pos)].decode("utf-8", "replace")
    return read

def readrows(f, pos, end, ids, world=0, cell=0):
    while pos < end:
        sig, size, flags, uid = REC.unpack_from(f, pos)
        if sig == b"GRUP":
            if uid or flags.to_bytes(4, "little") in (
                b"WRLD", b"CELL", b"QUST", b"LCTN", b"NPC_", b"RACE", b"MISC", b"STAT", b"MSTT"
            ):
                yield from readrows(f, pos+24, pos+size, ids, flags if uid == 1 else world, flags if uid == 6 else cell)
            pos += size
            continue
        pos += 24
        if uid in ids:
            payload = f[pos:pos+size]
            if flags & 0x40000:
                payload = zlib.decompress(payload[4:])
            items = list(fields(payload))
            d = dict(items)
            r = {
                "id": key(uid), "sig": sig.decode(), "e": d.get(b"EDID", b"")[:-1].decode("latin1"),
                "fl": hex(flags), "w": key(world), "c": key(cell),
                "full": int.from_bytes(d.get(b"FULL", b""), "little"),
            }
            if sig == b"CELL" and b"XCLC" in d:
                r["grid"] = struct.unpack_from("<ii", d[b"XCLC"])
            if sig == b"NAVM" and uid == 0x237AC2:
                # Retain only the support triangle at the courtyard landing.
                nav = d[b"NVNM"]
                version, _, space, y, x, count = struct.unpack_from("<IIIhhI", nav)
                assert (version, space, x, y) == (15, 0x3C, 11, -12)
                start = 20 + 12 * count
                assert struct.unpack_from("<I", nav, start)[0] > 967
                vertices = struct.unpack_from("<3H", nav, start + 4 + 21 * 967)
                assert max(vertices) < count
                r["support"] = [struct.unpack_from("<3f", nav, 20 + 12 * i) for i in vertices]
            if sig in (b"REFR", b"ACHR"):
                r["base"] = key(int.from_bytes(d[b"NAME"], "little"))
                r["p"] = [round(v, 4) for v in struct.unpack("<6f", d[b"DATA"])]
                for tag in (b"XESP", b"XLOC", b"VMAD", b"XTEL", b"XOWN"):
                    if tag in d:
                        r[tag.decode()] = key(int.from_bytes(d[tag][:4], "little"))
                if b"XTEL" in d:
                    r["to"] = [round(v, 4) for v in struct.unpack_from("<6f", d[b"XTEL"], 4)]
                    r["tail"] = d[b"XTEL"][28:].hex()
                if b"XMRK" in d:
                    r["links"] = [key(int.from_bytes(v[4:8], "little")) for k, v in items if k == b"XLKR"]
            if sig == b"NPC_":
                r["race"] = key(int.from_bytes(d[b"RNAM"], "little"))
                r["bounds"] = struct.unpack("<6h", d[b"OBND"])
            yield r
        pos += size

@cache
def records(file):
    from routes import ENTRIES
    wanted = set(EXTRA.get(file, ()))
    for name, title, *ids in STARTS:
        if name == file:
            wanted.update(ids)
    for name, title, cap, ext, interior, cell in ENTRIES:
        if name == file:
            wanted.update((ext, interior, cell))
    wanted.discard(0)
    with (DATA / (file + ".esm")).open("rb") as h, mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as f:
        first = REC.unpack_from(f)[1] + 24
        masters = [value[:-1].decode() for k, value in fields(f[24:first]) if k == b"MAST"]
        assert masters == ([] if file == "Fallout4" else ["Fallout4.esm"])
        result = {r["id"]: r for r in readrows(f, first, len(f), wanted)}
    assert set(result) == {key(x) for x in wanted}, set(key(x) for x in wanted) - set(result)
    for row in result.values():
        row["label"] = english(file)(row["full"])
    return result
