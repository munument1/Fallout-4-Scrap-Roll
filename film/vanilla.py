"""Reads models of the base game from the installed archives for the pictures of the trailer. What it writes stays in build/ and is never shared.
python -B film/vanilla.py [name ...]"""
import io
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from ba2 import BA2
from nif import Nif

DATA = Path("C:/Program Files (x86)/Steam/steamapps/common/Fallout 4/Data"); OUT = ROOT/"build/film/vanilla"
MODELS = {k: v for line in """
can setdressing/rubble/prewartincan01 | bulb setdressing/lightfixtures/prewarlightbulb01 | fan setdressing/building/prewardeskfanoffice01 | bear setdressing/teddybear/toyteddybearclean01
cone setdressing/construction/trafficcone01 | cola props/nukacolabottlefullprewar | flamingo setdressing/flamingo/lawnflamingopw01 | toytruck props/toytruck_prewar01 | toaster props/prewar_toaster
globe setdressing/building/globe01_prewar | desklamp setdressing/lightfixtures/desklamp02_prewar | cup setdressing/kitchen/prewarcoffeecup01 | pin setdressing/sportsequipment/bowlingpin01 | basketball setdressing/sportsequipment/basketball01
tricycle setdressing/tricycle/tricyclepw | wrench weapons/pipewrench/pipewrench | clock setdressing/alarmclock/alarmclock | typewriter props/typewriter/typewriter | cart setdressing/shoppingcart/shoppingcart
horse props/giddyupbuttercup/buttercup | bobble setdressing/bobbleheads/luck | bobble2 setdressing/bobbleheads/charisma | bobble3 setdressing/bobbleheads/strength
van vehicles/automotive/vaulttecvan_prewar_01 | minicar vehicles/automotive/minicar01 | flea vehicles/automotive/fusionflea01 | sports vehicles/automotive/sportscar01 | sedan vehicles/automotive/sedan01 | pickup vehicles/automotive/pickuptruck01
coupe vehicles/automotive/coupe02_postwar | wagon vehicles/automotive/stationwagon03_postwar | motorcycle setdressing/vehicles/motorcycle/motorcycle_clean | eyebot actors/eyebot/characterassets/eyebot
machine setdressing/nukacolamachine/nukacolamachine02static | streetlamp setdressing/streetlamps/streetlamp01
""".strip().splitlines() for part in line.split("|") for k, v in [part.split()]}


class Textures:
    def __init__(t):
        t.at = {}
        for p in sorted(DATA.glob("Fallout4 - Textures*.ba2")):
            with open(p, "rb") as h:
                _, _, _, n, names = struct.unpack("<4sI4sIQ", h.read(24)); rows = []
                for _ in range(n): q = struct.unpack("<I4sIBBHHHBBBB", h.read(24)); rows.append((q, [struct.unpack("<QIIHHI", h.read(24)) for _ in range(q[4])]))
                h.seek(names)
                for row in rows: t.at[h.read(struct.unpack("<H", h.read(2))[0]).decode("latin1").lower().replace("/", "\\")] = (p, *row)

    def get(t, name, most=1024):
        key = "textures\\" + name.lower().replace("/", "\\").removeprefix("textures\\").replace(".tga", ".dds")
        if key not in t.at: key = next(k for k in t.at if k.endswith("\\" + key.rsplit("\\", 1)[-1]))          # some models name a file without its folder
        p, q, chunks = t.at[key]
        with open(p, "rb") as h:
            off, packed, size, *_ = chunks[0]; h.seek(off); d = zlib.decompress(h.read(packed)) if packed else h.read(size)
        if q[9] in (87, 91): return Image.frombytes("RGBA", (q[7], q[6]), d[:q[6]*q[7]*4], "raw", "BGRA")      # not compressed, as the palettes are
        head = struct.pack("<4s7I44x", b"DDS ", 124, 0x1007, q[6], q[7], 0, 0, 1) + struct.pack("<2I4s5I", 32, 4, b"DX10", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x1000, 0, 0, 0, 0) + struct.pack("<5I", q[9], 3, 0, 1, 0)
        im = Image.open(io.BytesIO(head + d)).convert("RGBA"); im.thumbnail((most, most)); return im


def bgsm(d):
    """Diffuse picture, palette (or none), palette row, alpha test."""
    assert d[:4] == b"BGSM"; q, names = 63, []
    while len(names) < 9 and q + 4 <= len(d):
        n, = struct.unpack_from("<I", d, q)
        if n > 260: break
        names.append(d[q + 4:q + 4 + n].split(b"\0")[0].decode("latin1")); q += 4 + n
    return names[0], names[3] if d[62] else "", struct.unpack_from("<f", d, len(d) - 5)[0], bool(d[42])


def shapes(n):
    """Every drawn shape with the place of its parents worked in."""
    def frame(b): ex, = struct.unpack_from("<I", b, 4); q = 16 + 4*ex; return q, np.array(struct.unpack_from("<9f", b, q + 12)).reshape(3, 3)*struct.unpack_from("<f", b, q + 48)[0], np.array(struct.unpack_from("<3f", b, q))

    def walk(i, M, t):
        b, kind = n.b[i], n.types[i]
        if kind in ("NiNode", "BSFadeNode", "BSLeafAnimNode", "NiSwitchNode", "BSValueNode", "BSOrderedNode"):
            q, R, o = frame(b); M, t = M@R, M@o + t; q += 56; count, = struct.unpack_from("<I", b, q)
            kids = struct.unpack_from(f"<{count}i", b, q + 4)
            for k in kids[:1] if kind == "NiSwitchNode" else kids:
                if k >= 0: yield from walk(k, M, t)
        elif kind in ("BSTriShape", "BSMeshLODTriShape", "BSSubIndexTriShape"):
            q, R, o = frame(b); M, t = M@R, M@o + t; q += 72; _, shader, alpha = struct.unpack_from("<3i", b, q); desc, tri, count, size = struct.unpack_from("<QIHI", b, q + 12); q += 30
            if not size or struct.unpack_from("<I", b, 4 + 4 + 4*struct.unpack_from("<I", b, 4)[0] + 4)[0] & 1: return
            w = (desc & 15)*4; v = np.frombuffer(b, "u1", w*count, q).reshape(count, w); f = np.frombuffer(b, "<u2", tri*3, q + w*count).reshape(-1, 3)
            p = v[:, :12].copy().view("<f4") if desc >> 54 & 1 else v[:, :6].copy().view("<f2").astype("f4"); u = (desc >> 8 & 15)*4; uv = v[:, u:u + 4].copy().view("<f2").astype("f4")
            k = (desc >> 16 & 15)*4; N = v[:, k:k + 3].astype("f4")/127.5 - 1; c = (desc >> 24 & 15)*4; color = v[:, c:c + 4] if desc >> 49 & 1 else None
            yield shader, alpha, p@M.T + t, uv, N@M.T, f.astype("i4"), color
    yield from walk(0, np.eye(3), np.zeros(3))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); meshes, materials, textures = BA2(DATA/"Fallout4 - Meshes.ba2"), BA2(DATA/"Fallout4 - Materials.ba2"), Textures(); written = {}
    for name in sys.argv[1:] or MODELS:
        n = Nif(meshes.get("meshes\\" + MODELS[name].replace("/", "\\") + ".nif")); data, info = {}, []
        for shader, alpha, p, uv, N, f, color in shapes(n):
            kind, b = n.types[shader], n.b[shader]; at, = struct.unpack_from("<i", b, 4 if kind == "BSLightingShaderProperty" else 0); label = n.str[at] if at >= 0 else ""; file = "materials\\" + label.lower().replace("/", "\\").split("materials\\")[-1]
            glass = "glass" in file; entry = {"glass": glass, "cut": False, "picture": None}
            if kind != "BSLightingShaderProperty" and not glass or "decal" in file: continue
            if not glass:
                if file.endswith(".bgsm") and file in materials.ix: picture, palette, row, entry["cut"] = bgsm(materials.get(file))
                else:
                    s = next((k for k in range(shader + 1, min(shader + 3, len(n.types))) if n.types[k] == "BSShaderTextureSet"), None)
                    if s is None: print("  ", name, "leaves out", label); continue
                    l, = struct.unpack_from("<I", n.b[s], 4); picture, palette, row = n.b[s][8:8 + l].decode("latin1"), "", 0.
                key = f"{picture}|{palette}|{row:.3f}".lower()
                if key not in written:
                    im = textures.get(picture)
                    if palette:
                        lut = np.asarray(textures.get(palette, 4096).convert("RGB")); a = np.asarray(im).copy(); y = min(lut.shape[0] - 1, int(row*lut.shape[0])); a[..., :3] = lut[y, (a[..., 1].astype(int)*(lut.shape[1] - 1)//255)]; im = Image.fromarray(a)
                    written[key] = f"t{len(written):03d}_{name}.png"; im.save(OUT/written[key])
                entry["picture"] = written[key]
            i = len(info); info.append(entry); data |= {f"p{i}": p.astype("f4"), f"u{i}": uv, f"n{i}": N, f"f{i}": f}
        np.savez(OUT/f"{name}.npz", info=json.dumps(info), **data); all_ = np.concatenate([data[f"p{i}"] for i in range(len(info))]); print(name, len(info), "parts", sum(len(data[f"f{i}"]) for i in range(len(info))), "triangles, size", np.round(all_.max(0) - all_.min(0)).astype(int).tolist())
