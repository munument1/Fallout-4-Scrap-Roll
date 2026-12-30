"""Offline QA of the staged Scrap Roll building shaders.

Run python -B test/test_facade_shading.py with optional --json or
--require-receive. This inspects only build/Arcade. It never opens a game
installation, renders an image or writes a file. Edge alignment and the
normal-field orientation estimates are diagnostics, not proof of lighting.
"""
import argparse
from collections import Counter
from functools import lru_cache
import io
import json
import os
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import numpy as np
from PIL import Image

from esm import recs, subs
from harbor_materials import TILES
from nif import Nif

DATA = ROOT / "build/Arcade"
MAT = DATA / "Materials/ScrapRoll"
TEX = DATA / "Textures/ScrapRoll"
MESH = DATA / "Meshes/ScrapRoll"
unpack = struct.unpack_from


class Atlas:
    """Address one BC-compressed tile without decoding the whole 4K atlas."""
    def __init__(self, label, channel, cols=8, rows=4):
        self.path = TEX / (label+"_"+channel+".dds")
        self.cols, self.rows = cols, rows
        with self.path.open("rb") as file:
            self.header = file.read(148)
        assert self.header[:4] == b"DDS " and self.header[84:88] == b"DX10"
        h, w, mips = unpack("<II8xI", self.header, 12)
        self.fmt, resource, _, array_size = unpack("<4I", self.header, 128)
        assert self.fmt == (71 if channel == "d" else 83) and resource == 3 and array_size == 1
        self.blocksize = 8 if self.fmt == 71 else 16
        self.levels = []
        index = 148
        assert mips == max(w, h).bit_length()
        for _ in range(mips):
            self.levels.append((index, w, h))
            index += max(1, w//4)*max(1, h//4)*self.blocksize
            w, h = max(1, w//2), max(1, h//2)
        assert self.path.stat().st_size == index, self.path

    def read(self, level, x=0, y=0, whole=False):
        start, width, height = self.levels[level]
        w, h = (width, height) if whole else (width//self.cols, height//self.rows)
        assert whole or (w >= 4 and h >= 4 and w % 4 == h % 4 == 0)
        xstride = max(1, w//4)*self.blocksize
        ystride = max(1, width//4)*self.blocksize
        rows = max(1, h//4)
        out = bytearray(self.header)
        struct.pack_into("<III", out, 12, h, w, xstride*rows)
        struct.pack_into("<I", out, 28, 1)
        with self.path.open("rb") as file:
            for j in range(rows):
                file.seek(start+ystride*(y*rows+j)+x*xstride)
                out.extend(file.read(xstride))
        with Image.open(io.BytesIO(out)) as im:
            return np.asarray(im, dtype=np.float32)[:, :, :3 if self.fmt == 71 else 2]


def standardized(a):
    a = a-a.mean()
    return a/max(float(a.std()), 1.e-7)


def field_sign(n):
    # For an integrable small-slope field encoded with +V down, the two
    # mixed derivatives agree. An inverted channel reverses this statistic.
    # Painted forms, seams and compression also affect it.
    x, y = n.transpose(2, 0, 1)
    u = np.gradient(x, axis=0)[3:-3, 3:-3]
    v = np.gradient(y, axis=1)[3:-3, 3:-3]
    return round(float(np.mean(standardized(u)*standardized(v))), 4)


def edge_match(d, n):
    """Estimate alignment at mip 2. Albedo edges only approximate relief."""
    y, x = np.gradient(d.mean(axis=2))
    u, v = n.transpose(2, 0, 1)
    edge = standardized(np.hypot(x, y)[5:-5, 5:-5])
    detail = standardized(np.hypot(u-u.mean(), v-v.mean())[5:-5, 5:-5])
    cross = np.fft.rfft2(edge)*np.conj(np.fft.rfft2(detail))
    corr = np.fft.fftshift(np.fft.irfft2(cross, s=edge.shape))/edge.size
    mid = len(edge)//2
    window = corr[mid-6:mid+7, mid-6:mid+7]
    j, i = np.unravel_index(np.argmax(window), window.shape)
    return dict(aligned=round(float(window[6, 6]), 3), best=round(float(window[j, i]), 3),
                offset_texels=[4*(int(i)-6), 4*(int(j)-6)])


def atlas_check():
    diffuse, normal, spec = (Atlas("HarborTown", c) for c in "dns")
    assert set(TILES.values()) == {(x, y) for x in range(8) for y in range(4)}
    for atlas in (diffuse, normal, spec):
        assert atlas.levels[0][1:] == (4096, 2048) and len(atlas.levels) == 13
        # Below four pixels per swatch, one BC block spans multiple cells.
        for level in range(8, 13):
            assert np.isfinite(atlas.read(level, whole=True)).all()
    result = {}
    for name, (x, y) in TILES.items():
        rms, field = [], []
        for i in range(8):
            n = normal.read(i, x, y)
            if i == 0:
                mean = n.mean((0, 1))
                assert max(abs(mean-127.5)) < 50, name
                assert min(n.std((0, 1))) > 3, name
                clipped = np.mean(((n/127.5-1.)**2).sum(2) > 1.)
            if i in (0, 1):
                field.append(field_sign(n))
            if i == 2:
                d, s = diffuse.read(i, x, y), spec.read(i, x, y)
                assert d.std() > 1 and min(s.std((0, 1))) > .2, name
                match = edge_match(d, n)
                reflectance = s.mean((0, 1))
            rms.append(round(float(np.linalg.norm(n.std((0, 1)))/127.5), 4))
        assert rms[0] > .03 and rms[0] > rms[5] > 0., name
        result[name] = dict(normal_rg=mean.astype(float).round(1).tolist(),
                            spec_rg=reflectance.astype(float).round(1).tolist(),
                            rms_xy=rms, field=field, edge=match, outside_unit_disk=round(float(clipped), 5))
    references = {}
    for name in ("Orange", "Ivory", "District", "Enamel", "HarborFlagstone", "HarborTarSeal"):
        ref = Atlas(name, "n", 1, 1)
        # Compare at a similar density regardless of the original sheet size.
        i = max(0, ref.levels[0][1].bit_length()-10)
        references[name] = field_sign(ref.read(i))
    return result, references


def strings(buf, pos, n):
    values = []
    for _ in range(n):
        length, = unpack("<I", buf, pos)
        pos += 4
        name = buf[pos:pos+length]
        assert len(name) == length
        values.append(name.rstrip(b"\0").decode("utf8").replace("\\", "/"))
        pos += length
    return values, pos


@lru_cache(maxsize=None)
def material(name):
    assert name.isalnum() and name.isascii(), name
    b = (MAT / (name+".bgsm")).read_bytes()
    assert unpack("<4sII", b) == (b"BGSM", 2, 3), name
    assert unpack("<5f", b, 12) == (0., 0., 1., 1., 1.) and b[43:45] == b"\1\1"
    paths, end = strings(b, 63, 9)
    assert paths == [f"ScrapRoll/{name}_{c}.dds" for c in "dns"]+[""]*6, name
    q = b[end:]
    assert len(q) == 128 and q[64:69] == b"\x01\0\0\0\0"
    # The fixed-size v2 suffix includes the empty root-material string
    # and an optional emissive color, absent on these opaque materials.
    assert q[15] == 1 and q[70] == q[75] == 0, name
    strength, smoothness, fresnel = unpack("<3f", q, 28)
    assert min(strength, smoothness, fresnel) > 0 and q[80] == 1
    return paths[:3], (q[78], q[80]), (strength, smoothness, fresnel)


def batches(path, town=True):
    mesh = Nif(path.read_bytes())
    for kind, b in zip(mesh.types, mesh.b):
        if kind != "BSTriShape":
            continue
        shader_id, = unpack("<i", b, 92)
        assert mesh.types[shader_id] == "BSLightingShaderProperty"
        shader = mesh.b[shader_id]
        bgsm = mesh.str[unpack("<I", shader, 4)[0]].replace("\\", "/")
        label = Path(bgsm).stem
        if town and label != "HarborTown":
            continue
        assert bgsm == "Materials/ScrapRoll/"+label+".bgsm", bgsm
        texture_id, = unpack("<i", shader, 40)
        assert mesh.types[texture_id] == "BSShaderTextureSet"
        tex = mesh.b[texture_id]
        num, = unpack("<I", tex)
        slots, last = strings(tex, 4, num)
        paths, shadows, _ = material(label)
        assert last == len(tex) and num == 10
        assert [slots[i] for i in (0, 1, 7)] == ["Textures/"+name for name in paths], path
        assert unpack("<4f", shader, 24) == (0., 0., 1., 1.)
        a, bflags = unpack("<II", shader, 16)
        assert (a & 0x80000201) == 0x80000201 and not a & 0x1000, (path, hex(a))
        assert bflags & 1, (path, hex(bflags))
        assert shadows == (int(bool(a & 0x100)), int(bool(a & 0x200))), (path, hex(a), shadows)
        nt, nv, size = unpack("<IHI", b, 108)
        assert nt > 0 and nv > 0
        stride, extra = divmod(size-nt*6, nv)
        assert size == len(b)-118 and not extra and stride in (28, 32)
        assert unpack("<Q", b, 100)[0] == {28: (0x41b<<44)|0x650407, 32: (0x43b<<44)|0x7650408}[stride]
        assert bool(bflags & 32) == (stride == 32)
        xyz = np.ndarray((nv, 3), "<f4", b, 118, (stride, 4))
        uv = np.ndarray((nv, 2), "<f2", b, 134, (stride, 2)).astype(float)
        aux = np.ndarray((nv, 8), "u1", b, 138, (stride, 1)).astype(float)/127.5-1.
        n = aux[:, :3]
        # Same axes as the local polar.py and models_qa.py readers. Check
        # both against UV derivatives instead of trusting slot names.
        u = np.c_[np.ndarray((nv,), "<f4", b, 130, (stride,)), aux[:, 3], aux[:, 7]]
        v = aux[:, 4:7]
        faces = np.ndarray((nt, 3), "<u2", b, 118+stride*nv)
        assert faces.max() < nv and np.isfinite(uv).all() and np.isfinite(xyz).all()
        yield label, a, bflags, xyz, uv, n, u, v, faces


def unit(v):
    return v/np.linalg.norm(v, axis=-1, keepdims=True)


def dot(a, b):
    return (a*b).sum(axis=-1)


def sample_frames(arrays, tris, town):
    xyz, uv, n, u, v = arrays
    p = xyz[tris].astype(float)
    coords = uv[tris]
    a, b = (p[:, 1:]-p[:, :1]).transpose(1, 0, 2)
    du, dv = (coords[:, 1:]-coords[:, :1]).transpose(2, 0, 1)
    determinant = du[:, 0]*dv[:, 1]-du[:, 1]*dv[:, 0]
    assert np.isfinite(determinant).all() and np.all(abs(determinant) > 0.)
    sign = np.sign(determinant)
    geom = unit(np.cross(a, b))
    normals = unit(n[tris])
    tangent_u = u[tris]
    tangent_v = v[tris]
    fwd = (a*dv[:, 1:2]-b*dv[:, :1])*sign[:, None]
    expected = unit(fwd[:, None]-normals*dot(fwd[:, None], normals)[:, :, None])
    bt = unit(np.cross(normals, tangent_u))*sign[:, None, None]
    winding = dot(geom[:, None], normals)
    angle_u = dot(expected, unit(tangent_u))
    angle_v = dot(bt, unit(tangent_v))
    handed = dot(np.cross(tangent_u, tangent_v), normals)*sign[:, None]
    assert winding.min() > (.98 if town else .90)
    assert min(angle_u.min(), angle_v.min()) > .999 and handed.min() > .97
    margin = 1.
    if town:
        atlas = coords*(8., 4.)
        cell = np.floor(atlas.mean(1))
        assert np.all((cell >= 0) & (cell < (8, 4)))
        pad = atlas-cell[:, None]
        margin = min(pad.min(), 1-pad.max())
        assert margin > .015, "Atlas edge or crossing"
    return int((sign < 0).sum()), [winding.min(), angle_u.min(), angle_v.min(), handed.min(), margin]


def audit_meshes(files, town):
    total = negative = 0
    shaders, tags = Counter(), Counter()
    low = np.ones(5)
    for f in files:
        for tag, a, b, *arrays, faces in batches(f, town):
            for axis in arrays[2:]:
                assert np.max(abs(np.linalg.norm(axis, axis=1)-1.)) < .012, f
            shaders[f"{a:#010x}/{b:#x}"] += 1
            tags[tag] += len(faces)
            total += len(faces)
            for start in range(0, len(faces), 1024):
                try:
                    count, metrics = sample_frames(arrays, faces[start:start+1024], town)
                except AssertionError as exc:
                    raise AssertionError((f.name, tag, start, str(exc))) from exc
                negative += count
                low = np.minimum(low, metrics)
    assert total > 0
    return dict(draws=sum(shaders.values()), triangles=total, negative_uv=negative,
                materials=dict(tags), flags=dict(shaders), worst_dot=low[:4].round(6).tolist(),
                margin_texels=round(float(low[4]*512), 3) if town else None)


def changes_of_material():
    """Read the staged cell lighting and count rows using installed model paths."""
    table = {}
    files = {}
    refs = Counter()
    for kind, fid, _, _, data in recs(DATA/"ScrapRollYard.esp", {"CELL", "STAT"}):
        attrs = dict(subs(data))
        if kind == "STAT":
            model = attrs["MODL"].rstrip(b"\0").decode("utf8").replace("\\", "/")
            files[fid] = model.casefold().startswith("scraproll/")
        elif kind == "REFR":
            base, = unpack("<I", attrs["NAME"])
            if base in files:
                refs["custom" if files[base] else "external"] += 1
        elif kind == "CELL":
            name = attrs["EDID"].rstrip(b"\0").decode("ascii")
            b = attrs["XCLL"]
            assert len(b) == 136
            table[name] = dict(flags=hex(unpack("<H", attrs["DATA"])[0]),
                               ambient=list(b[:3]), direct=list(b[4:7]),
                               fog=list(unpack("<2f", b, 12)), directional=list(b[40:43]))
    assert {"ScrapRollCity01", "ScrapRollRelief01", "ScrapRollYard01"} <= table.keys()
    return dict(cells=table, references=dict(refs))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--require-receive", action="store_true",
                     help="Require matching receive-shadow bits on the HarborTown shader and BGSM.")
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    if not __debug__:
        raise SystemExit("Run without -O")
    cells, references = atlas_check()
    groups = {}
    for stage in ("City", "Relief"):
        for pin in (False, True):
            files = (p for p in MESH.glob(f"Map{stage}*.nif") if p.stem.endswith("Pin") == pin)
            groups[stage+(" pins" if pin else " field")] = audit_meshes(files, True)
    buildings = ("BrickMill", "Tower", "StateDome", "RowHouses")
    groups["Kit buildings"] = audit_meshes((MESH/(name+".nif") for name in buildings), False)
    _, flags, spec = material("HarborTown")
    yard = changes_of_material()
    report = dict(groups=groups, atlas=cells, reference_field=references,
                  receive=bool(flags[0]), cast=bool(flags[1]), specular=spec, yard=yard)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Offline HarborTown geometry and binding checks passed.")
        for name, group in groups.items():
            print(name, json.dumps(group))
        print("Shadow receive / cast", *flags, "Specular strength / smoothness / Fresnel", *spec)
        print("Staged cell values and reference counts", json.dumps(yard))
        print("Only original meshes and materials are inspected. Field signs and edge shifts are estimates.")
        print("Kit normal mixed-derivative correlations", references)
        print("Cell        normal RG    specular RG    RMS XY mips 0 / 4 / 5   field 0/1   edge correlation / offset")
        for name, row in cells.items():
            rms = row["rms_xy"]
            edge = row["edge"]
            print(f"{name:11} {str(row['normal_rg']):15} {str(row['spec_rg']):15} "
                  f"{rms[0]:.3f} {rms[4]:.3f} {rms[5]:.3f}  {str(row['field']):20} "
                  f"{edge['aligned']:.3f} / {edge['offset_texels']}")
        if not flags[0]:
            print("Warning. HarborTown receives no shadows by its material and shader flags.")
    if args.require_receive and not flags[0]:
        raise SystemExit("HarborTown is missing the requested receive-shadow bits.")


if __name__ == "__main__":
    main()
