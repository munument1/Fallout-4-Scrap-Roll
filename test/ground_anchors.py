"""Verify registered vehicle dimensions and tire contact on six pairs of streets.

Use python -B test/ground_anchors.py after building the yard and runtime meshes.
For the split developer build add --data build/Data --esp standalone/Data/ScrapRollYard.esp.
Use --json for machine-readable output. Optional --max-gap and --max-sink are
positive tolerances in local map units. The default reports both without
assuming that the present wheel clearances are correct.
"""
from __future__ import annotations

import argparse
from ground_reference import LOCATIONS, ROAD_WIDTH, VIEWS
from collections import defaultdict
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import struct
import sys

sys.dont_write_bytecode = True
os.environ["OPENBLAS_NUM_THREADS"] = os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from commonwealth_survey import DB, Survey
from nif import Nif
from harbor_materials import TILES

# World reference, nearby road reference. A surveyed road can be beside or
# beyond a car. Measuring the adjacent panel does not imply pavement contact.
REFS = {
    "street":   (0x1B5BCB, 0x08AE3B),
    "alley":    (0x153E4D, 0x0A94BD),
    "rural":    (0x02BD27, 0x02BD26),
    "exchange": (0x1C92CC, 0x0648CF),
    "fork":     (0x1C8B2B, 0x0AF93C),
    "south":    (0x1B6328, 0x128EF9),
}
BOARDS = {"City": (0x1000, 12288., -12288., .27734375),
          "Relief": (0x1300, -8192., -12288., .1015625)}
TILE = {v: k for k, v in TILES.items()}
SEA = 2.8
UNPACK = struct.unpack_from


def records(buf, start, end, cell=None):
    while start < end:
        kind, size, flags, fid = UNPACK("<4sIII", buf, start)
        if kind == b"GRUP":
            child = flags if fid in (6, 8, 9, 10) else cell
            yield from records(buf, start+24, start+size, child)
            start += size
            continue
        start += 24
        stop = start+size
        if kind in (b"STAT", b"REFR"):
            fields = {}
            while start < stop:
                key, length = UNPACK("<4sH", buf, start)
                start += 6
                fields[key] = buf[start:start+length]
                start += length
            assert start == stop
            yield kind, fid, flags, cell, fields
        start = stop
    assert start == end


@dataclass
class Placed:
    ref: int
    base: int
    path: str
    box: tuple
    origin: np.ndarray


def board_entries(data, esp=None):
    """Follow REFR.NAME to the actual stationary STAT, including Floor variants."""
    models, refs = {}, defaultdict(list)
    raw = (esp or data / "ScrapRollYard.esp").read_bytes()
    cells = {0x01000000+row[0]: name for name, row in BOARDS.items()}
    for kind, fid, flags, cell, fields in records(raw, 0, len(raw)):
        if kind == b"STAT":
            name = fields[b"MODL"].rstrip(b"\0").decode().replace("\\", "/")
            models[fid] = name, UNPACK("<6h", fields[b"OBND"])
        elif cell in cells:
            base, = UNPACK("<I", fields[b"NAME"])
            if base not in models:
                continue
            stage = cells[cell]
            path, box = models[base]
            if not path.startswith("ScrapRoll/Map"+stage):
                # A native Sedan/SportsCar would need a separate analysis.
                assert not any(k in path.lower() for k in ("sedan", "sportscar")), path
                continue
            assert b"XESP" not in fields and not flags & 0x800, path
            assert b"XSCL" not in fields or UNPACK("<f", fields[b"XSCL"]) == (1.,)
            datum = UNPACK("<6f", fields[b"DATA"])
            assert not any(datum[3:]), path
            refs[stage].append(Placed(fid, base, path, box, np.array(datum[:3])))
    assert refs.keys() == BOARDS.keys()
    return refs


def shapes(data, obj):
    path = data / "Meshes" / obj.path
    assert path.resolve().is_relative_to((data / "Meshes/ScrapRoll").resolve())
    mesh = Nif(path.read_bytes())
    for typ, block in zip(mesh.types, mesh.b):
        if typ in ("NiNode", "BSTriShape"):
            assert UNPACK("<I", block, 4)[0] == 0, obj.path
            assert UNPACK("<13f", block, 16) == (
                0., 0., 0., 1., 0., 0., 0., 1., 0., 0., 0., 1., 1.), obj.path
        if typ != "BSTriShape":
            continue
        link, = UNPACK("<i", block, 92)
        assert link >= 0 and mesh.types[link] == "BSLightingShaderProperty", obj.path
        shader = mesh.b[link]
        name = Path(mesh.str[UNPACK("<I", shader, 4)[0]].replace("\\", "/")).stem
        descriptor, = UNPACK("<Q", block, 100)
        count, n, size = UNPACK("<IHI", block, 108)
        colored = descriptor == (0x43B << 44) | 0x7650408
        assert colored or descriptor == (0x41B << 44) | 0x650407, (name,hex(descriptor))
        stride = 32 if colored else 28
        assert size == count*6+n*stride == len(block)-118, name
        assert UNPACK("<i", block, 96)[0] == -1, name
        indices = np.frombuffer(block, "<u2", 3*count, 118+stride*n).reshape(-1, 3)
        xyz = np.ndarray((n, 3), "<f4", block, 118, (stride, 4))
        uv = np.ndarray((n, 2), "<f2", block, 134, (stride, 2))
        yield name, (xyz.astype(float)+obj.origin)[indices], uv[indices].astype(float)


def seam_count(data):
    """Count the actual visual periods in the compressed flagstone diffuse."""
    file = data / "Textures/ScrapRoll/HarborFlagstone_d.dds"
    with Image.open(file) as image:
        tile = np.asarray(image.convert("RGB"), dtype="f4").mean(2)
    periods = []
    for image in (tile, tile.T):
        median = np.median(image, axis=0)
        spectrum = abs(np.fft.rfft(median-median.mean()))
        periods.append(int(spectrum[1:11].argmax()) + 1)
    assert periods == [6, 6], periods
    return periods[0]


def panel(tri, axis, car, scale):
    """Find the road by both surveyed end midpoints. Width is measured from vertices."""
    if len(tri) < 2:
        return
    # Each four-corner strip is serialized as ABC and ACD.
    centers = (tri[:-1, 1, :2]+tri[:-1, 2, :2])*.5
    for j in np.flatnonzero(np.max(abs(centers-axis[1]), axis=1) < .01):
        points = np.asarray([*tri[j, :, :2], tri[j+1, -1, :2]])
        if np.max(abs((points[0]+points[3])*.5-axis[0])) > .01:
            continue
        if not np.allclose(tri[j, [0, 2]], tri[j+1, :2], atol=.001, rtol=0):
            continue
        # Ignore paired lanes, paint and narrow center lines.
        span = math.dist(points[1], points[2])/scale
        if span < 180.:
            continue
        edge = np.roll(points, -1, axis=0)-points
        p = car-points
        inside = np.all(edge[:, 0]*p[:, 1] >= edge[:, 1]*p[:, 0])
        along = np.clip(np.sum(p*edge, axis=1)/np.sum(edge*edge, axis=1), 0, 1)
        distance = np.linalg.norm(p-edge*along[:, None], axis=1).min()
        yield span, 0. if inside else float(distance/scale)


def automobile(tri, origin, basis, scale, length, width):
    """Match the first body seam, then measure serialized vertices directly.

    The footprint identifies the object without requiring a prescribed number
    of trim, hub or tire faces, or any particular height at the wheel corners.
    """
    local = (tri[:, :, :2]-origin) @ basis / scale
    frame = local * (1000./length, 366./width)
    seam = np.array([[-451.5, -144.5], [451.5, -144.5]])
    for first in np.flatnonzero(np.max(abs(frame[:, :2]-seam), axis=(1, 2)) < .06):
        fits = (np.abs(frame[first:]) <= (510., 185.)).all(axis=(1, 2))
        stop = first+(int(np.argmin(fits)) if not fits.all() else len(fits))
        assert stop-first >= 42, "Incomplete vehicle"
        raw = tri[first:stop].reshape(-1, 3)
        shape = frame[first:stop].reshape(-1, 2)
        length_xy, width_xy = np.ptp(local[first:stop].reshape(-1, 2), axis=0)
        # Measure heading on the long edge, not on the angular bodywork or lights.
        dx, dy = tri[first, 1, :2]-tri[first, 0, :2]
        yaw = math.degrees(math.atan2(dy, dx))
        measured = tri[first:first+8:2, 0, :2].mean(axis=0)
        assert np.linalg.norm(measured-origin) < .002, "Car center shifted"
        wheels = {}
        for side, sy in (("left", 180.), ("right", -180.)):
            for end, sx in (("rear", -302.), ("front", 305.)):
                subset = raw[(abs(shape-(sx, sy)) < .06).all(axis=1)]
                assert len(subset), (side, end, "missing tire contact")
                wheels[f"{end}-{side}"] = subset[subset[:, 2].argmin()]
        yield first, stop, yaw, length_xy, width_xy, wheels


def projected_hits(xy, faces):
    """Interpolate all upward faces under the tire, including raised paving."""
    for mat, triangles, tex in faces:
        a, b, c = triangles.transpose(1, 0, 2)
        ux, uy, uz = (b-a).T
        vx, vy, vz = (c-a).T
        x, y = (xy-a[:, :2]).T
        det = ux*vy-uy*vx
        u, v = x*vy-y*vx, ux*y-uy*x
        hit = (det > .001) & (u >= -1.e-5) & (v >= -1.e-5) & (u+v <= det+1.e-5)
        for i in np.flatnonzero(hit):
            h = a[i, 2]+(u[i]*uz[i]+v[i]*vz[i])/det[i]
            label = mat
            if mat == "HarborTown":
                key = np.floor(tex[i].mean(axis=0)*(8, 4)).astype(int)
                label = "Harbor"+TILE[tuple(key)]
            yield float(h), label


def support(hits, ref_z):
    """Separate the low shelf from its visible road. Reject water and rooftops.

    The six anchors are dry land. Their street and curb layers are at most
    eight map units above terrain. While measuring, do not snap to a possible
    high cross-street, ceiling or the fallback bed under the removable land.
    """
    dry = sorted((z, mat) for z, mat in hits if SEA+.001 < z <= ref_z+8.
                 and mat not in {"HarborWater", "HarborShoal"})
    if not dry:
        raise ValueError("No dry support")
    base = dry[0][0]
    z, mat = max(row for row in dry if row[0] <= base+8.)
    return z, mat, base


def exclusions(data, stage, entries):
    """Probe open water and two stacked decks over a real ground-level road."""
    _, cx, cy, scale = BOARDS[stage]
    points = (np.array([(49000., -38000.), (20416., -27700.)])-(cx, cy))*scale
    water, road = [], []
    for obj in entries:
        for p, hits in zip(points, (water, road)):
            if (np.all(obj.box[:2]+obj.origin[:2] <= p)
                    and np.all(obj.box[3:5]+obj.origin[:2] >= p)):
                hits.extend(projected_hits(p, shapes(data, obj)))
    assert any(abs(z-SEA) < .001 and name in ("HarborWater", "HarborShoal")
               for z, name in water), water
    try:
        support(water, SEA)
    except ValueError:
        pass
    else:
        raise AssertionError((stage, "Water accepted as support", water))
    z, mat, ground = support(road, 10.)
    decks = sorted(h for h, name in road if h > z+25. and name != "HarborAmber")
    assert mat in ("HarborTarSeal", "HarborAsphalt") and z > ground, road
    assert len(decks) >= 2 and decks[-1]-decks[0] > 25., road
    return dict(water_levels=sorted(h for h, _ in water), land_z=ground,
                road_z=z, excluded_decks=decks)


def context(data, stage, entries, placement, road):
    _, cx, cy, scale = BOARDS[stage]
    c, s = math.cos(placement.rz), -math.sin(placement.rz)
    basis = np.array([[c, -s], [s, c]])
    car = (np.array(placement.center[:2])-(cx, cy))*scale
    length, width, _ = placement.dimensions
    box = road.bounds
    y = .5*(box[1]+box[4])
    axis = (np.array([road.transform(x, y, 0.)[:2] for x in box[::3]])-(cx, cy))*scale
    limits = np.array([car, *axis])
    lo, hi = limits.min(axis=0)-1800*scale, limits.max(axis=0)+1800*scale
    vehicles, roads, surfaces, lengths = [], [], [], []
    for obj in entries:
        if obj.path.endswith("TidalBed.nif"):
            continue
        if np.any(obj.box[:2]+obj.origin[:2] > hi) or np.any(obj.box[3:5]+obj.origin[:2] < lo):
            continue
        for name, tri, uv in shapes(data, obj):
            if name in ("HarborWater", "HarborShoal"):
                continue
            if name in ("HarborTarSeal", "HarborAsphalt"):
                roads.extend(panel(tri, axis, car, scale))
            # Retain triangles touching the wheel neighborhood, even where a
            # long segment starts well outside the displayed field of view.
            mask = (np.abs(tri[:, :, :2].mean(1)-car) <=
                    length*.75*scale+np.ptp(tri[:, :, :2], axis=1)).all(axis=1)
            if name == "HarborFlagstone":
                dp = np.linalg.norm(tri[:, 1, :2]-tri[:, 0, :2], axis=1)
                du = np.linalg.norm(uv[:, 1]-uv[:, 0], axis=1)
                visible = (du > .04) & (dp > 1.)
                lengths.extend(dp[visible]/du[visible]/scale)
            if not mask.any():
                continue
            if name == "HarborTown" and "Lot" in obj.path:
                for a, b, yaw, w, d, tires in automobile(tri, car, basis, scale, length, width):
                    vehicles.append((obj, yaw, w, d, tires))
                    mask[a:b] = False
            if mask.any():
                surfaces.append((name, tri[mask], uv[mask]))
    assert len(vehicles) == 1, (stage, placement.edid, "cars", len(vehicles))
    assert len(roads) == 1, (stage, road.edid, "road panels", roads)
    return vehicles[0], roads[0], surfaces, lengths, car


def inspect(data, stage, entries, site, survey):
    tag, x, y, city_z, relief_z, w, d = site
    ref, road_ref = REFS[tag]
    anchor, road = survey.get(ref), survey.get(road_ref)
    assert not anchor.disabled and not road.disabled
    assert math.dist(anchor.center[:2], (x, y)) < .00001 and (w, d) == anchor.dimensions[:2]
    scale = BOARDS[stage][-1]
    z = city_z if stage == "City" else relief_z
    vehicle, track, surfaces, lengths, car = context(data, stage, entries, anchor, road)
    obj, yaw, long, wide, tires = vehicle
    assert abs((yaw-anchor.yaw+180.) % 360.-180.) < .002, (tag, yaw, anchor.yaw)
    center, mat, ground = support(projected_hits(car, surfaces), z)
    samples = {}
    for key, p in tires.items():
        h, top, land = support(projected_hits(p[:2], surfaces), z)
        samples[key] = dict(xyz=p.tolist(), material=top, land_z=land, top_z=h,
                            gap=float(p[2]-h), native_gap=float((p[2]-h)/scale))
    return dict(stage=stage, tag=tag, ref=f"{ref:08X}", source=anchor.edid,
                base=f"{anchor.base:08X}", native_center=anchor.center[:2],
                source_euler_rad=[anchor.rx, anchor.ry, anchor.rz],
                yaw_deg=yaw, lot_ref=f"{obj.ref:08X}", stat=f"{obj.base:08X}",
                model=obj.path, obnd=[w, d], native_size=[long, wide],
                map_size=[long*scale, wide*scale], nominal_slabs=w/64,
                visible_slabs=long/64, camera_target_base_z=z,
                wheel_mean_z=float(np.mean([p[2] for p in tires.values()])),
                center_xy=car.tolist(), center_land=ground, center_top=center, material=mat,
                road_ref=f"{road_ref:08X}", road_name=road.edid,
                road_xy_width=track[0], road_xy_distance=track[1], wheels=samples), lengths


def report(row):
    u, v = row["native_size"]
    x, y = row["map_size"]
    print(f"{row['stage']} {row['tag']}  {row['source']} {row['ref']}  "
          f"yaw {row['yaw_deg']:.4f}  lot {row['lot_ref']}  {row['model']}\n"
          f"  L/W native {u:.3f}/{v:.3f}  map {x:.3f}/{y:.3f}  "
          f"nominal/visible pavers {row['nominal_slabs']:.3f}/{row['visible_slabs']:.3f}\n"
          f"  {row['road_name']} {row['road_ref']}  width {row['road_xy_width']:.3f}  "
          f"off panel {row['road_xy_distance']:.3f} native units  "
          f"mean wheel Z {row['wheel_mean_z']:.5f}  camera datum {row['camera_target_base_z']:.5f}")
    for key, p in row["wheels"].items():
        print(f"    {key:<12} {p['material']:<19}  land {p['land_z']:7.3f}  "
              f"top {p['top_z']:7.3f}  wheel {p['xyz'][2]:7.3f}  gap {p['gap']:+7.4f}")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, default=ROOT / "build/Arcade")
    cli.add_argument("--esp", type=Path, help="Explicit local yard plugin for a split build")
    cli.add_argument("--json", action="store_true")
    cli.add_argument("--max-gap", type=float)
    cli.add_argument("--max-sink", type=float)
    cli.add_argument("--max-size-diff", type=float,
                     help="Largest allowed change in native length or width between boards")
    opts = cli.parse_args()
    if not __debug__:
        raise SystemExit("Run without -O")
    # A raised top wins. Neither submerged geometry nor water is dry support.
    assert support([(2., "stone"), (3., "HarborWater"), (5., "land"),
                    (7., "paving"), (30., "overpass")], 6.) == (7., "paving", 5.)
    try:
        support([(1.24, "HarborWater"), (2.8, "HarborShoal"), (2.2, "stone")], 4.)
    except ValueError:
        pass
    else:
        raise AssertionError("Submerged geometry selected")
    data = opts.data.resolve()
    assert data.is_relative_to((ROOT/"build").resolve()), "Use a local project build"
    esp = (opts.esp or data / "ScrapRollYard.esp").resolve()
    assert esp.name == "ScrapRollYard.esp" and (
        esp.is_relative_to((ROOT/"build").resolve())
        or esp == (ROOT/"standalone/Data/ScrapRollYard.esp").resolve())
    entries = board_entries(data, esp)
    period = seam_count(data)
    rows, repeats, probes, differences = [], {}, {}, {}
    ranges = {key: math.dist(*value) for key, value in VIEWS.items()}
    coords = LOCATIONS
    assert set(REFS) == set(ROAD_WIDTH) == {row[0] for row in coords} and len(coords) == len(REFS)
    with Survey(DB) as survey:
        for stage in BOARDS:
            pitches = []
            probes[stage] = exclusions(data, stage, entries[stage])
            for location in coords:
                row, values = inspect(data, stage, entries[stage], location, survey)
                row["eye_to_aim"] = {key: v*BOARDS[stage][-1] for key, v in ranges.items()
                                     if key == "same" or row["tag"] in ("street", "alley", "rural")}
                rows.append(row)
                pitches.extend(values)
                if not opts.json:
                    report(row)
            repeats[stage] = float(np.median(pitches)/period)
            assert abs(repeats[stage]-64.) < .1
    for tag in REFS:
        a, b = [r for r in rows if r["tag"] == tag]
        assert abs(a["road_xy_width"] - b["road_xy_width"]) < .01
        assert abs(a["road_xy_width"] - ROAD_WIDTH[tag]) < .01, tag
        for row in (a, b):
            assert abs(row["camera_target_base_z"] - row["wheel_mean_z"]) < .01, tag
        assert abs(a["road_xy_distance"] - b["road_xy_distance"]) < .01
        differences[tag] = [float(x-y) for x, y in zip(a["native_size"], b["native_size"])]
    offsets = np.array([wheel["gap"] for r in rows for wheel in r["wheels"].values()])
    max_diff = float(np.max(np.abs(list(differences.values()))))
    summary = dict(slab_native=repeats, controls=probes, eye_to_aim_native=ranges,
                   max_size_difference=max_diff, wheels=len(offsets), min_gap=offsets.min(),
                   max_gap=offsets.max(), rms=float(np.sqrt(np.mean(offsets**2))))
    if opts.json:
        print(json.dumps(dict(summary=summary, city_minus_relief=differences, samples=rows), indent=2))
    else:
        print("Local map-unit gap is positive above the pavement and negative inside it.")
        print(json.dumps(summary))
    if opts.max_gap is not None and offsets.max() > opts.max_gap:
        raise SystemExit("Wheel above the specified gap tolerance")
    if opts.max_sink is not None and -offsets.min() > opts.max_sink:
        raise SystemExit("Wheel exceeds the specified sink tolerance")
    if opts.max_size_diff is not None and max_diff > opts.max_size_diff:
        raise SystemExit("Vehicle dimensions differ between boards")


if __name__ == "__main__":
    main()
