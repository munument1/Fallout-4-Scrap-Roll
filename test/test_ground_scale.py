"""Check the serialized visible Streetbed surfaces after a full board build.

Run python -B test/test_ground_scale.py. Reads only project files. The survey,
game and mesh generators are not used as sources of expected UV coordinates.
"""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys

os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
from nif import Nif
from kit import dds, seamless

DATA = ROOT / "build/Data"
# Independent of the generator's material and map transforms. The order is
# upper left, upper right, lower left and lower right on the source sheets.
REPEATS = {"HarborTarSeal": 640, "HarborFlagstone": 384,
           "HarborHerringbone": 96, "HarborFooting": 768}
BOARDS = {"City": (12288, -12288, .27734375), "Relief": (-8192, -12288, .1015625)}
PLAY = 12300.
VERTEX = np.dtype({"names": ["xyz", "uv"], "formats": [("<f4", 3), ("<f2", 2)],
                   "offsets": [0, 16], "itemsize": 28})


def read(path, digest):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == digest, f"Stale build or changed input {path.name}"
    return data


def strings(data, pos, count):
    for _ in range(count):
        size, = struct.unpack_from("<I", data, pos)
        pos += 4
        yield data[pos:pos+size].rstrip(b"\0").decode("utf8").replace("\\", "/")
        pos += size


def registration():
    """Match each source crop to the actual three DDS chains, material and shader."""
    trace = "art/harbor/prompts.json"
    provenance = json.loads((ROOT / trace).read_text("utf8"))
    report = json.loads((ROOT / "qa/materials.json").read_text("utf8"))
    extent = None
    for channel, suffix in zip("dns", ("", "Normal", "Specular")):
        key = "Streetbed" + suffix
        item = provenance[key]
        assert item["file"] == key+".png" and item["prompt"].strip()
        if channel != "d":
            assert item["input"] == "Streetbed.png", key
        source = f"art/harbor/{key}.png"
        detail = report["sources"][source]
        assert detail["trace"] == trace and detail["sha256"] == item["sha256"], source
        read(ROOT / source, item["sha256"])
        with Image.open(ROOT / source) as sheet:
            extent = extent or sheet.size
            assert sheet.size == extent == tuple(detail["size"]), source
            assert sheet.width == sheet.height and sheet.width >= 1024 and sheet.width % 2 == 0
            side = sheet.width // 2
            for n, name in enumerate(REPEATS):
                material = report["materials"][name]
                info = material["maps"][channel]
                x, y = n % 2, n // 2
                crop = (x*side+6, y*side+6, (x+1)*side-6, (y+1)*side-6)
                assert material["crop"] == [x, y] and tuple(info["window"]) == crop, (name, channel)
                assert info["source"] == source and info["file"] == f"ScrapRoll/{name}_{channel}.dds"
                fmt = 71 if channel == "d" else 83
                tile = sheet.crop(crop).convert("RGB").resize((512, 512), Image.Resampling.LANCZOS)
                raw = read(DATA / "Textures" / info["file"], info["sha256"])
                assert raw == dds(seamless(tile), fmt), f"Unregistered DDS {name} {channel}"
                if channel == "d":
                    path = DATA / "Materials/ScrapRoll" / (name+".bgsm")
                    bgsm = read(path, material["bgsm"])
                    assert struct.unpack_from("<4sII4f", bgsm) == (b"BGSM", 2, 3, 0., 0., 1., 1.)
                    assert list(strings(bgsm, 63, 3)) == [
                        f"ScrapRoll/{name}_{ch}.dds" for ch in "dns"], name
    print("Streetbed registration passed for 3 sheets, 4 materials and 12 DDS mip chains", flush=True)
    surface = report["materials"]["HarborOutcrop"]
    extent = None
    for channel,suffix in zip("dns", ("", "Normal", "Specular")):
        key = "Outcrop"+suffix
        item = provenance[key]
        assert item["file"]==key+".png" and item["prompt"].strip()
        if channel!="d":
            assert item["input"]=="Outcrop.png"
        source = "art/harbor/"+item["file"]
        info = surface["maps"][channel]
        assert info["source"]==source and info["file"]=="ScrapRoll/HarborOutcrop_"+channel+".dds"
        assert report["sources"][source]["sha256"]==item["sha256"]
        read(ROOT/source,item["sha256"])
        with Image.open(ROOT/source) as im:
            extent = extent or im.size
            assert im.size == extent == tuple(report["sources"][source]["size"])
            assert info["window"]==[0,0,*extent]
            tex = im.convert("RGB").resize((1024,1024), Image.Resampling.LANCZOS)
            data = read(DATA/"Textures"/info["file"],info["sha256"])
            assert data==dds(seamless(tex),71 if channel=="d" else 83)
    print("Outcrop registration passed for all 3 channels and their mipmaps",flush=True)


def surfaces(raw, origin, shades):
    """Decode generated full-precision BSTriShape positions and half-precision UVs."""
    mesh = Nif(raw)
    assert 'NiAlphaProperty' not in mesh.types
    for kind, shape in zip(mesh.types, mesh.b):
        if kind in ("NiNode", "BSTriShape"):
            # Lot placement comes from boards.json. A second transform here
            # would invalidate both projected repeat lengths and shared phase.
            assert struct.unpack_from("<I", shape, 4)[0] == 0
            assert struct.unpack_from("<13f", shape, 16) == (
                0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 1.), mesh.str[0]
        if kind != "BSTriShape":
            continue
        link, = struct.unpack_from("<i", shape, 92)
        assert mesh.types[link] == "BSLightingShaderProperty"
        shader = mesh.b[link]
        path = mesh.str[struct.unpack_from("<I", shader, 4)[0]].replace("\\", "/")
        name = Path(path).stem
        if name in REPEATS:
            assert path == f"Materials/ScrapRoll/{name}.bgsm"
            assert struct.unpack_from("<4f", shader, 24) == (0., 0., 1., 1.)
            index, = struct.unpack_from("<i", shader, 40)
            assert mesh.types[index] == "BSShaderTextureSet"
            slots = list(strings(mesh.b[index], 4, 10))
            assert [slots[j] for j in (0, 1, 7)] == [
                f"Textures/ScrapRoll/{name}_{ch}.dds" for ch in "dns"], name
        nt, nv, size = struct.unpack_from("<IHI", shape, 108)
        descriptor, = struct.unpack_from("<Q", shape, 100)
        colored = descriptor == (0x43B << 44) | 0x7650408
        assert colored or descriptor == (0x41B << 44) | 0x650407
        stride = 32 if colored else 28
        assert size == len(shape)-118 == nv*stride+nt*6
        assert struct.unpack_from("<i", shape, 96)[0] == -1
        if colored:
            assert name not in REPEATS and name not in {
                "HarborWater","HarborPaving","HarborAsphalt",
                "GameLandBrick","GameLandAsphalt"}
            assert struct.unpack_from("<II",shader,16) == (0x80400301 if name=="HarborTown" else 0x80400201,0x21)
            tints = np.ndarray((nv,4), "u1", shape, 146, (stride,1))
            assert (tints[:,3] == 255).all() and tints[:,:3].min() > 0
            shades.append((name, nt, int(tints[:,:3].min()), int(tints[:,:3].max()),
                           sha256(shape[100:]).hexdigest()))
        vertices = np.ndarray((nv,), VERTEX, shape, 118, (stride,))
        faces = np.frombuffer(shape, "<u2", 3*nt, 118+nv*stride).reshape(-1, 3)
        pts = vertices["xyz"].astype(float)[faces] + origin
        # Winding rejects downward decks and the vertical cuts around removable
        # lots. Work in XY, so a ramp's slope never lengthens its repeat.
        v = pts[:, 1:] - pts[:, :1]
        normal = np.cross(v[:, 0], v[:, 1])
        top = normal[:, 2] > .25*np.linalg.norm(normal, axis=1)
        top &= np.abs(pts[:, :, :2].mean(axis=1)).max(axis=1) <= PLAY
        if top.any():
            uv = vertices["uv"][faces[top]].astype(float) if name in REPEATS else None
            yield name, pts[top], uv


def geometry(boards, stage):
    """Count each stationary lot once. Only the original proxy supplies roof masks."""
    targets = defaultdict(list)
    covers, shades = [], []
    for key in boards["stages"][stage]["names"]:
        row = boards["models"][key]
        # A continuous bed under the cut terrain is never street pavement.
        if key == "MapReliefTidalBed":
            continue
        origin = np.asarray(row.get("origin", (0., 0., 0.)))
        primary = DATA / "Meshes/ScrapRoll" / (key+".nif")
        assert (DATA / row["file"]) == primary
        raw = read(primary, row["sha256"])
        plate = row.get("plate")
        primary_colors = []
        for material, xyz, uv in surfaces(raw, origin, primary_colors):
            # No installed meshes are opened. A custom proxy approximates the
            # roof footprint where the in-game lot uses installed references.
            covers.append(xyz.astype("f4"))
            if not plate and material in REPEATS:
                targets[material].append((xyz, uv))
        shades.extend(primary_colors)
        if plate:
            path = primary.with_name(plate+".nif")
            plate_colors = []
            for material, xyz, uv in surfaces(read(path, row["plate_sha256"]), origin, plate_colors):
                if material in REPEATS:
                    targets[material].append((xyz, uv))
            # A pickup switches its visible floor and proxy. Geometry, UVs
            # and color bytes must agree for each natural patch in the pair.
            assert sorted(plate_colors) == sorted(primary_colors),key
    count = sum(row[1] for row in shades)
    materials = set(row[0] for row in shades)
    assert count > 0 and {"HarborRidge", "HarborRock", "GameLandForest"} <= materials
    assert {"HarborOutcrop","HarborShoal"} <= materials
    assert any(k.startswith("GameLandL") for k in materials)
    assert any(row[2]<row[3] for row in shades)
    print(f"{stage}   opaque shaded faces {count}   materials {len(materials)}",flush=True)
    return targets, np.concatenate(covers)


def offsets(count):
    """Expand a vector of bin lengths into row IDs and offsets within each bin."""
    rows = np.repeat(np.arange(len(count)), count)
    local = np.arange(len(rows)) - (count.cumsum()-count)[rows]
    return rows, local


class Visibility:
    """Vertical rays on a sparse XY grid. No display, game or render library."""

    def __init__(self, triangles):
        self.faces = triangles
        grid = np.floor(triangles[:, :, :2] / 192.).astype(int)
        low = grid.min(axis=1)
        size = grid.max(axis=1)-low+1
        face, i = offsets(size[:, 0]*size[:, 1])
        code = (low[face, 0] + i % size[face, 0]) + 512*(low[face, 1] + i // size[face, 0])
        order = np.argsort(code)
        self.code = code[order]
        self.lookup = face[order]

    def clear(self, samples):
        """Reject a sample when another projected face covers it from above."""
        u, v = np.floor(samples[:, :2].T / 192.).astype(int)
        begin = np.searchsorted(self.code, u+512*v)
        count = np.searchsorted(self.code, u+512*v, "right") - begin
        point, i = offsets(count)
        a, b, c = self.faces[self.lookup[begin[point]+i]].astype(float).transpose(1, 0, 2)
        x, y, z = (samples[point]-a).T
        dx, dy, dz = (b-a).T
        ex, ey, ez = (c-a).T
        det = dx*ey-dy*ex
        s, t = x*ey-y*ex, dx*y-dy*x
        # Allow less than a tenth of one scene unit for float32 rounding.
        covered = (s >= 0) & (t >= 0) & (s+t <= det) & (s*dz+t*ez > (z+.05)*det)
        return np.bincount(point[covered], minlength=len(samples)) == 0

    def weights(self, xyz):
        # Equal-area subdivision into four triangles including the middle one.
        bary = np.asarray([[4, 1, 1], [1, 4, 1], [1, 1, 4], [2, 2, 2]]) / 6.
        samples = (bary @ xyz).reshape(-1, 3)
        clear = np.concatenate([self.clear(samples[i:i+800])
                                for i in range(0, len(samples), 800)]).reshape(-1, 4)
        return clear.mean(axis=1), clear[:, 3]


def cross2(xy):
    q, r = (xy[:, 1:]-xy[:, :1]).transpose(1, 0, 2)
    return q[:, 0]*r[:, 1]-q[:, 1]*r[:, 0]


def quantiles(data, weight):
    order = np.argsort(data)
    cdf = np.cumsum(weight[order])
    return data[order[np.searchsorted(cdf, np.array([.1, .5, .9])*cdf[-1])]]


def measure(stage, name, parts, visibility):
    """Estimate native spans and check both axes and phase on visible top faces."""
    cx, cy, scale = BOARDS[stage]
    pitch = REPEATS[name]
    expected = pitch*scale
    xyz, uv = (np.concatenate(values) for values in zip(*parts))
    xy = xyz[:, :, :2]
    assert np.isfinite(xyz).all() and np.isfinite(uv).all()
    fraction, centre = visibility.weights(xyz)
    area2 = cross2(xy)
    weight = area2*.5*fraction
    total = weight.sum()
    if total <= 0:
        return ["no exposed top surface"]
    length = np.linalg.norm(xy-np.roll(xy, 1, axis=1), axis=2)
    longest = length.max(axis=1)
    # Very short altitudes can amplify a half-precision UV rounding step into
    # an arbitrarily large span. Reject by *position* only, and cap lost area.
    reliable = (area2/longest > np.maximum(.004*expected, .002*longest)) & (weight > 0)
    lost = weight[~reliable].sum()/total
    if not reliable.any():
        return ["no well-conditioned triangles"]
    # The distance from the centroid to the nearest edge is one third of
    # the shortest altitude. Favor open pavement away from the board rim.
    distance = np.linalg.norm(xy.mean(axis=1), axis=1)
    quality = area2/(3*longest) * fraction**2 / (1. + (distance/5500.)**2)
    best = np.argmax(quality*centre) if centre.any() else np.argmax(quality)
    x, y, z = xyz[best].mean(axis=0)
    xy, uv, weight = xy[reliable], uv[reliable], weight[reliable]
    # Recover projected lengths of one U and one V repeat independently.
    # UV gradients use the unwrapped triangle edges, never a shortest wrap.
    p, q = (xy[:, 1:]-xy[:, :1]).transpose(1, 0, 2)
    du, dv = (uv[:, 1]-uv[:, 0]).T
    eu, ev = (uv[:, 2]-uv[:, 0]).T
    det = du*ev-dv*eu
    if (det == 0).any():
        return ["collapsed texture coordinates"]
    span_u = np.linalg.norm(ev[:, None]*p-dv[:, None]*q, axis=1) / abs(det)
    span_v = np.linalg.norm(du[:, None]*q-eu[:, None]*p, axis=1) / abs(det)
    # Each face can subtract a different integer tile offset, constant for
    # all its corners. Check coordinate signs, origin and scale together.
    reference = (xy/scale+(cx, cy)) * (1., -1.) / pitch
    delta = uv-reference
    phase = np.abs(delta - np.rint(delta.mean(axis=1))[:, None, :])
    allowance = .0002 + .00050*np.maximum(1., np.abs(uv))
    aligned = (phase <= allowance).all(axis=(1, 2))
    sized = ((det < 0.) & (abs(span_u/expected-1) < .03) & (abs(span_v/expected-1) < .03))
    mean_u, mean_v = (np.average(span, weights=weight) for span in (span_u, span_v))
    low, median, high = quantiles(np.sqrt(span_u*span_v)/scale, weight)
    match = np.average(sized, weights=weight)
    locked = np.average(aligned, weights=weight)
    print(f"  {name:<19} {len(weight):5d} faces, exposed area {total:,.0f}, "
          f"thin {lost:.3%}, span OK {match:.3%}, phase OK {locked:.3%}\n"
          f"    map U/V {mean_u:.3f}/{mean_v:.3f} vs {expected:.3f}, "
          f"native U/V {mean_u/scale:.2f}/{mean_v/scale:.2f} vs {pitch}, "
          f"p10/50/90 {low:.2f}/{median:.2f}/{high:.2f}, "
          f"close-up XYZ ({x:.1f}, {y:.1f}, {z:.1f})", flush=True)
    errors = []
    if lost > .005:
        errors.append("too much ill-conditioned area")
    if not (match >= .995 and max(abs(mean_u/expected-1), abs(mean_v/expected-1)) <= .005):
        errors.append("wrong projected repeat length")
    if locked < .995:
        errors.append("UV phase does not match the Commonwealth origin")
    return errors


def check_stage(boards, stage):
    print(f"{stage}   map units per native unit {BOARDS[stage][2]}", flush=True)
    targets, occluders = geometry(boards, stage)
    visibility = Visibility(occluders)
    errors = []
    for name in REPEATS:
        issues = (measure(stage, name, targets[name], visibility)
                  if name in targets else ["missing material"])
        if issues:
            errors.append(f"{stage} {name} - " + ", ".join(issues))
    return errors


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    registration()
    boards = json.loads((ROOT / "qa/boards.json").read_text("utf8"))
    errors = []
    print("Projected XY area weights use four overhead samples per face and custom roof proxies.")
    for stage in BOARDS:
        errors.extend(check_stage(boards, stage))
    if errors:
        raise AssertionError("Streetbed scale checks failed\n" + "\n".join(errors))
    print("All eight map and material combinations passed.")


if __name__ == "__main__":
    main()
