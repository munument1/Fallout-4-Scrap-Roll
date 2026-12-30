"""Offline DLC miniature checks. Pass --installed to inspect local ESMs too."""
from __future__ import annotations

import argparse
from collections import Counter
import math
from pathlib import Path
import struct
import sys
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import commonwealth_survey as esm
import dlc_landmarks as lm
import dlc_terrain
import nif


def _validate(data):
    xyz, uv, normals = data
    assert xyz.shape == normals.shape == (len(uv), 3, 3)
    assert xyz.size and uv.shape == (len(uv), 3, 2)
    assert all(np.isfinite(a).all() for a in data)
    positions = xyz.astype("f4").astype(float)
    edges = positions[:, 1:]-positions[:, :1]
    across = np.cross(edges[:, 0], edges[:, 1])
    length = np.linalg.norm(across, axis=1)
    assert length.min() > .001
    dot = np.sum(normals*(across/length[:, None])[:, None, :], axis=-1)
    assert dot.min() > .99
    half = uv.astype("f2").astype(float)
    assert half.min() >= 0. and half.max() <= 1.
    assert np.abs(np.linalg.det(np.diff(half, axis=1))).min() > 1.e-12
    cells = np.floor(half*(8,4))
    assert (cells == cells[:, :1]).all()


def _pack(model):
    expected = 0
    for mat, data in model.tris():
        assert mat == "HarborTown" and 0 < len(data[0]) <= 19000
        _validate(data)
        expected += len(data[0])
    raw = model.compile()
    shape = nif.Nif(raw)
    assert shape.write() == raw
    count = sum(struct.unpack_from("<I", b, 108)[0]
                for name, b in zip(shape.types, shape.b) if name == "BSTriShape")
    assert count == expected
    return count


def test_miniatures():
    for index, key in enumerate(lm._TITLES):
        site = lm._one(key, index, 1308., 1931., 876., 1238., -37., 1109.)
        totals = []
        for detail in (True, False):
            batch = lm._Town("MapExample", (1308.,1931.), .171, 4.7)
            lm.emit(batch, site, detail)
            xyz = batch.seal().data[0]
            assert abs(xyz[:, :, :2]).max() < 185.
            assert 120 < xyz[:, :, 2].max() < 227.
            totals.append(_pack(batch))
        assert 20 <= totals[1] <= totals[0] < 1900, (key, totals)


class _FlatLand:
    region = "Harbor"
    center = (1130., -380.)
    scale = .25

    @staticmethod
    def contains(x, y):
        return abs(x) < 12500 and abs(y) < 12500

    @staticmethod
    def height(x, y):
        return 147. if y > 6000 else 217.

    def wet(self, x, y):
        return self.height(x,y) < 160.

    def sample(self, x, y):
        return SimpleNamespace(wet=self.wet(x,y), height=self.height(x,y), water=160.)


def _placement(key, name, ref, x, y, yaw=0., shape=(-494,-301,0,494,301,689)):
    tr = (x, y, 198., 0., 0., -math.radians(yaw))
    kind = "roads" if key in ("pier", "street") else "buildings"
    return esm.Placement(ref, ref+100, 0, 0, 0, *tr, 1., esm._aabb(shape, tr, 1.),
                         name, "STAT", kind, key, "", shape)


def test_footprints_and_moorings():
    surface = _FlatLand()
    primary = _placement("house", "CoastHouse01", 1, 1110., -410., 90.,
                         (0,-480.,-128.,880.,327.,748.))
    duplicate = _placement("house", "CoastHouse01", 2, *primary.center[:2])
    pier = _placement("pier", "PierStr01", 3, 1230., 7170.)
    docked = _placement("boat", "BoatFishing01_Black", 4, 1230., 6750.)
    offshore = _placement("boat", "BoatFishing01_Red", 5, 8800., 6810.)
    ashore = _placement("boat", "BoatTug01", 6, 1210., 5975.)
    out = _placement("house", "CoastHouse02", 7, 12990., 2198.)
    street = _placement("street", "Road1Way01", 8, 2110., -1175., 27.)
    survey = lm.Survey(surface.region, (primary, duplicate, docked, offshore, ashore, out),
                       (), (pier,street), ())
    sites = lm.sites(survey, surface, surface.region)
    assert [q["ref"] for q in sites] == [1,4]
    assert np.allclose([sites[0]["x"], sites[0]["y"]], primary.center[:2])
    assert sites[0]["yaw"] == 90.
    context = dict(survey=survey, height=lambda x,y: 2.8 if surface.wet(x,y) else 17.)
    for detail in (False, True):
        items = list(lm.architecture(surface.region, surface, detailed=detail, **context))
        assert len(items) == 2
        home, boat = items
        assert home["z"] == 17.
        assert math.isclose(home["x"], (primary.center[0]-surface.center[0])*surface.scale)
        assert math.isclose(home["y"], (primary.center[1]-surface.center[1])*surface.scale)
        assert 0. < boat["data"][0][:,:,2].min() < 2.8
        for item in items:
            _validate(item["data"])
        batches = list(lm.roads(surface.region, surface, detailed=detail, **context))
        assert len(batches) == 2
        for model in batches:
            _pack(model)


def installed(region, data):
    """Exercise real layouts without building an ESP or writing any mesh."""
    terrain = dlc_terrain.load(region, data)
    survey = lm.load(region, data)
    sites = lm.sites(survey, terrain, region)
    refs = [q["ref"] for q in sites]
    assert len(set(refs)) == len(refs) and 90 < len(sites) <= 1100
    assert all(terrain.contains(q["x"], q["y"]) for q in sites)
    present = Counter(q["key"] for q in sites)
    assert not any(lm._conflict(q,r) for i,q in enumerate(sites) for r in sites[:i])
    must_have = ({"light","observatory","hotel","wing","resort","screen","bunker"}
                 if region == "Harbor" else {"wheel","castle","needle","gate","treehouse",
                                             "mount","market","frontier","tram","manor"})
    assert not must_have-present.keys(), must_have-present.keys()
    by_ref = {p.ref:p for p in survey.buildings}
    for q in sites:
        p = by_ref.get(q["ref"])
        if p is not None:
            assert np.allclose(p.center[:2], (q["x"],q["y"]), atol=.0001)
        if q["key"] == "boat":
            assert terrain.wet(q["x"],q["y"]) and lm._dock(p,survey,terrain)
    for detail in (True, False):
        args = dict(detailed=detail, survey=survey)
        total, order = 0, []
        for item in lm.architecture(region, terrain, **args):
            xyz, _, _ = item["data"]
            _validate(item["data"])
            assert xyz[:,:,2].min() > 0
            assert abs(xyz[:,:,:2]).max() < 12800
            total += len(xyz)
            order.append(item["ref"])
        assert order == refs
        routes = {}
        for model in lm.roads(region, terrain, **args):
            routes[model.name] = 0
            for mat, values in model.tris():
                _validate(values)
                assert mat == "HarborTown" and len(values[0]) <= 19000
                routes[model.name] += len(values[0])
        assert any(name.endswith("Roads") for name in routes)
        assert any(name.endswith("Docks") for name in routes)
        if region == "Nuka":
            assert all(any(name.endswith(key) for name in routes) for key in ("Monorail", "Coaster"))
        overall = total+sum(routes.values())
        assert overall <= (420000 if detail else 170000)
        print(region, "near" if detail else "far", len(order), "sites,", present["boat"],
              "boats,", total, "building triangles,", overall, "including roads", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", action="store_true", help="Also survey the local expansions")
    parser.add_argument("--data", type=Path, help="Fallout 4 Data folder")
    args = parser.parse_args()
    test_miniatures()
    test_footprints_and_moorings()
    print("Synthetic layouts, NIF conversion and half-precision UVs passed.", flush=True)
    if args.installed:
        for name in ("Harbor","Nuka"):
            installed(name, args.data)
