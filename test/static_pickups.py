"""Offline regression for the compiled static pickup and restoration code.

Run python -B test/static_pickups.py against the staged Arcade scripts. Add
--psc to select build/PSC/ScrapRollRun.pex and the matching ScrapRollData.pex.
The shared mechanics harness provides the Arcade forms and Papyrus interpreter.
This test never reads a game installation or writes files. Live references,
world streaming, collisions and the scheduling of other scripts are simulated.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mechanics as core


@dataclass(frozen=True)
class Site:
    placed: int
    base: int
    cell: int
    position: tuple[float, float, float]
    contact: tuple[float, float, float]
    scale: float
    grade: int
    item: str


# Explicit installed placement data, independent of the quest and survey files.
# The maple's trunk and the bottom of the mesh can differ substantially.
COMMONWEALTH = 0x3C
SITES = (
    Site(0x2368F, 0x4A071, 0xDD5F, (-77326.5547, 89093.1562, 7709.6572),
         (-77344., 89089., 7790.), 1.06, 13, "Tree"),
    Site(0x2C6A9, 0x4A076, 0xDD9F, (-69139.2109, 77845.9844, 7195.9907),
         (-69136., 77846., 7225.), .94, 13, "Tree"),
    Site(0x1B2BC, 0x183D03, 0xDE5E, (-39054.184, 56664.098, 3887.28),
         (-39054.184, 56664.098, 3887.39), 1., 8, "DriveInSpeaker"),
    Site(0x1B2B8, 0x183D03, 0xDE3D, (-38961.574, 58736.035, 3887.28),
         (-38961.574, 58736.035, 3888.), 1., 8, "DriveInSpeaker"),
    Site(0x1B2B9, 0x183D03, 0xDE3D, (-39430.223, 59198.395, 3867.313),
         (-39430.223, 59198.395, 3871.221), 1., 8, "DriveInSpeaker"),
    Site(0x1B2BA, 0x183D03, 0xDE3D, (-38046.402, 57772.711, 3887.28),
         (-38046.402, 57772.711, 3891.969), 1., 8, "DriveInSpeaker"),
    Site(0x193E99, 0x18CD4, 0xDABF, (55210.219, 48860.055, 788.367),
         (55210.219, 48860.055, 805.012), .97, 8, "MetalBarrelStatic01"),
    Site(0x15A033, 0x18CD4, 0xDA2A, (29103.303, 66576.211, 2153.682),
         (29103.303, 66576.211, 2174.987), 1., 8, "MetalBarrelStatic01"),
)


class Placed(core.Ref):
    def __init__(self, slot, site):
        super().__init__(site.base)
        self.slot, self.site = slot, site
        self.xyz = list(map(core.f32, site.position))
        self.scale = core.f32(site.scale)
        self.loaded = True
        self.flags = set()


class World(core.Sim):
    """Only the eight in-memory placement objects respond to Disable or Enable."""
    def __init__(self, slot, grade=None, orb=False):
        self.refs = {s.placed: Placed(i, s) for i, s in enumerate(SITES)}
        self.missing = set()
        self.lookups = []
        self.changes = []
        self.on_disable = ""
        self.on_measure = ""
        self.fail_restore = 0
        self.retry_waits = 0
        self.live_world = COMMONWEALTH
        self.slot = slot
        self.site = SITES[slot]
        self.target = self.refs[self.site.placed]
        super().__init__()
        self.reset(self.site.grade if grade is None else grade, orb=orb)
        self.move_to(slot)
        assert self.state["borrowed"] == [None]*len(SITES)
        assert self.state["claimedSolid"] == [False]*len(SITES)

    def move_to(self, slot):
        self.slot, self.site = slot, SITES[slot]
        self.target = self.refs[self.site.placed]
        x, y, z = map(core.f32, self.site.contact)
        self.position = x, y, z
        self.state.update(activeWorld=COMMONWEALTH, activeCell=self.site.cell,
                          yard=False, indoor=False, rx=x, ry=y, px=x, py=y, pz=z,
                          floorZ=z, rz=z+self.state["radius"]+.6)

    def static(self, cls, fn, args):
        if cls.lower() == "math" and fn.lower() == "abs":
            return core.f32(abs(args[0]))
        if cls.lower() == "utility" and fn == "Wait" and math.isclose(args[0], .08, abs_tol=1e-6):
            self.retry_waits += 1
        if cls.lower() == "game" and fn == "GetForm":
            if args[0] in self.missing:
                return None
            if args[0] in self.refs:
                self.lookups.append(args[0])
                return self.refs[args[0]]
        return super().static(cls, fn, args)

    def method(self, obj, fn, args):
        if obj == 0x14 and fn == "GetWorldSpace":
            return self.live_world
        if not isinstance(obj, Placed):
            return super().method(obj, fn, args)
        if fn == "IsDeleted":
            return obj.deleted
        assert not obj.deleted, (fn, "accessed deleted placement")
        if fn == "IsDisabled":
            return obj.disabled
        if fn == "Is3DLoaded":
            return obj.loaded
        if fn in ("GetActorOwner", "GetActorRefOwner", "GetFactionOwner", "GetContainer"):
            return 0x14 if fn in obj.flags else None
        if fn in ("IsQuestItem", "IsActivationBlocked"):
            return fn in obj.flags
        if fn == "GetBaseObject":
            return obj.form
        if fn == "GetScale":
            if self.on_measure == "phase":
                self.state["phase"] = 4
            if self.on_measure == "generation":
                self.state["generation"] += 1
            if self.on_measure == "full":
                self.state["nextOut"] = 1
            if self.on_measure == "already_disabled":
                obj.disabled = True
            return obj.scale
        if fn == "GetFormID":
            return obj.site.placed
        if fn == "GetWorldSpace":
            return COMMONWEALTH
        if fn == "GetParentCell":
            return obj.site.cell
        if fn in ("GetPositionX", "GetPositionY", "GetPositionZ"):
            return obj.xyz["XYZ".index(fn[-1])]
        if fn == "GetDistance" and args == [0x14]:
            return core.f32(math.dist(obj.xyz, self.position))
        if fn in ("Disable", "DisableNoWait"):
            assert args == [False] and not obj.disabled and obj.loaded
            assert self.state["borrowed"][obj.slot] is obj
            self.changes.append(("take", obj.slot))
            obj.disabled = self.on_disable != "fail"
            if self.on_disable == "phase":
                self.state["phase"] = 4
            if self.on_disable == "generation":
                self.state["generation"] += 1
            return
        if fn in ("Enable", "EnableNoWait"):
            assert args == [False] and obj.disabled
            assert self.state["borrowed"][obj.slot] is obj
            if self.fail_restore:
                self.fail_restore -= 1
                self.changes.append(("busy", obj.slot))
                return
            self.changes.append(("restore", obj.slot))
            obj.disabled = False
            return
        raise AssertionError((obj.site, fn, args))

    def encounter(self, old=None, generation=None):
        v = self.state
        self.run("Landscape", v["generation"] if generation is None else generation,
                 *(old if old is not None else (v["rx"], v["ry"])))

    def reject(self, reason, old=None, generation=None):
        v = self.state
        before = (v["nextIn"], v["inbox"][:], self.target.disabled)
        self.encounter(old, generation)
        assert not self.changes and not any(v["borrowed"]), (self.slot, reason, self.changes)
        assert before == (v["nextIn"], v["inbox"], self.target.disabled)
        assert not any(v["claimedSolid"])
        assert not v["groveTaken"] and not v["resourcesTaken"] and not v["restoredCount"]

    def acquired(self, at=0):
        v = self.state
        assert self.changes == [("take", self.slot)], (self.site, self.changes)
        assert v["nextIn"] == (at+1) % len(v["inbox"])
        assert v["inbox"][at] == core.INDEX[self.site.item]
        assert v["borrowed"][self.slot] is self.target and self.target.disabled
        assert sum(bool(x) for x in v["borrowed"]) == 1
        assert v["claimedSolid"][self.slot] and sum(v["claimedSolid"]) == 1
        assert v["groveTaken"] == int(self.slot < 2)
        assert v["resourcesTaken"] == int(self.slot >= 2)
        assert not self.inventory and not v["earned"]


def guards(slot):
    site = SITES[slot]
    cases = 0
    for grade in (0, site.grade-1):
        World(slot, grade).reject("undersized")
        cases += 1
    for field, value in (("yard", True), ("indoor", True), ("activeWorld", 0xF94),
                         ("activeWorld", None), ("phase", 4), ("phase", 7),
                         ("pz", site.contact[2]-180.), ("pz", site.contact[2]+400.)):
        sim = World(slot)
        sim.state[field] = value
        sim.reject(field)
        cases += 1
    sim = World(slot)
    sim.reject("stale worker", generation=sim.state["generation"]+1)
    sim.state["nextIn"] = len(sim.state["inbox"])-1
    sim.reject("full queue")
    cases += 2
    for field, value in (("disabled", True), ("deleted", True), ("loaded", False),
                         ("form", site.base+1), ("scale", site.scale-.027), ("scale", site.scale+.027)):
        sim = World(slot)
        setattr(sim.target, field, value)
        sim.reject(field)
        cases += 1
    for field in ("GetActorOwner", "GetActorRefOwner", "GetFactionOwner", "IsQuestItem",
                  "IsActivationBlocked"):
        sim = World(slot)
        sim.target.flags.add(field)
        sim.reject(field)
        cases += 1
    for axis in range(3):
        for sign in (-1, 1):
            sim = World(slot)
            sim.target.xyz[axis] += sign*3.1
            sim.reject("altered position")
            cases += 1
    sim = World(slot)
    sim.missing.add(site.placed)
    sim.reject("missing placement")
    for live in (None, 0xF94):
        sim = World(slot)
        sim.live_world = live
        sim.reject("pilot changed world, cached activeWorld still Commonwealth")
    cases += 3
    for flag in ("phase", "generation", "full", "already_disabled"):
        sim = World(slot)
        sim.on_measure = flag
        sim.encounter()
        v = sim.state
        assert not sim.changes and not v["nextIn"]
        assert not any(v["borrowed"]) and not any(v["claimedSolid"])
        sim.run("RestoreLandscape")
        assert sim.target.disabled == (flag == "already_disabled")
        cases += 1
    return cases


def lifecycle(slot):
    sim = World(slot)
    v = sim.state
    sim.encounter()
    sim.acquired()
    sim.encounter()
    sim.acquired()
    sim.run("RestoreLandscape")
    sim.run("RestoreLandscape")
    assert sim.changes == [("take", slot), ("restore", slot)] and not sim.target.disabled
    assert v["restoredCount"] == 1 and not any(v["borrowed"])
    assert v["claimedSolid"][slot]
    # A route transition can restore the scenery before the round ends.
    # Advance the worker generation and try to claim that exact placement again.
    v["generation"] += 1
    v.update(nextIn=0, nextOut=0)
    sim.encounter()
    assert sim.changes == [("take", slot), ("restore", slot)]
    assert v["nextIn"] == 0 and not any(v["borrowed"])
    sim.reset(sim.site.grade)
    sim.move_to(slot)
    sim.changes.clear()
    assert not any(v["claimedSolid"]) and not v["restoredCount"]
    sim.encounter()
    sim.acquired()
    for sign in (-1, 1):
        retry = World(slot)
        retry.target.scale = core.f32(retry.site.scale+sign*.024)
        retry.target.xyz = [core.f32(q+sign*2.9) for q in retry.target.xyz]
        retry.encounter()
        retry.acquired()
    for case in ("deleted", "external_restore"):
        retry = World(slot)
        retry.encounter()
        retry.acquired()
        if case == "deleted":
            retry.target.deleted = True
        else:
            retry.target.disabled = False
        retry.run("RestoreLandscape")
        assert not retry.state["restoredCount"] and not any(retry.state["borrowed"])
        assert retry.changes == [("take", slot)]
    for case in ("generation", "phase", "fail"):
        retry = World(slot)
        retry.on_disable = case
        retry.encounter()
        expected = [("take", slot)]
        if case != "fail":
            expected.append(("restore", slot))
        assert retry.changes == expected and not retry.target.disabled
        assert not any(retry.state["borrowed"]) and not retry.state["nextIn"]
        assert not any(retry.state["claimedSolid"])
        assert not retry.state["groveTaken"] and not retry.state["resourcesTaken"]
        retry.state["phase"] = 6
        retry.on_disable = ""
        retry.changes.clear()
        retry.encounter()
        retry.acquired()


def sweep(slot):
    sim = World(slot, orb=True)
    v = sim.state
    x, y, z = sim.site.contact
    # Both endpoints lie well outside the pickup radius. Only a segment test
    # can reach the target. Use the actual worker and cross the queue boundary.
    dx, dy = (v["radius"]+72.)*.6, (v["radius"]+72.)*.8
    v["rx"], v["ry"] = x-dx, y-dy
    v["pathSample"][:3] = [x+dx, y+dy, z+v["radius"]+.6]
    v["pathSample"][8] = z
    at = len(v["inbox"])-1
    v.update(nextIn=at, nextOut=at)
    sim.stop_wait = .033
    sim.run("ScanField", v["generation"])
    assert not v["workScan"]
    sim.acquired(at)
    sim.stop_wait = .025
    sim.run("Collect", v["generation"])
    assert not v["workAttach"] and v["nextOut"] == 0 and v["collected"] == 1
    assert v["diameter"] > v["initialM"] and v["kept"][0] == core.INDEX[sim.site.item]
    assert v["pieces"][0].model == core.MODELS[core.INDEX[sim.site.item]]
    assert not sim.inventory and not v["wrong"]
    sim.run("ClearField", False)
    assert v["restoredCount"] == 1 and not sim.target.disabled and not any(v["borrowed"])
    assert sim.plays == sim.stops and not sim.effects
    sim.move_to(slot)
    sim.encounter()
    assert v["claimedSolid"][slot] and v["nextIn"] == v["nextOut"] and not any(v["borrowed"])
    for a, b in (((x+dx, y+dy), (x+dx*2, y+dy*2)),
                 ((x-dx, y+dy*2), (x+dx, y+dy*2)),
                 ((x-dx*2, y-dy*2), (x-dx, y-dy))):
        miss = World(slot)
        miss.state.update(rx=b[0], ry=b[1])
        miss.reject("miss outside segment", old=a)


def boundaries(slot):
    x,y,z = SITES[slot].contact
    r = World(slot).state["radius"]
    extent = r+(16.,22.,13.,13.,13.,13.,22.,22.)[slot]
    for sign in (-1,1):
        # Contact limits in XY, and the two distinct vertical gates.
        for distance, accepted in ((extent-.25,True), (extent+.25,False)):
            sim = World(slot)
            sim.state["rx"] = core.f32(x+distance*sign)
            if accepted:
                sim.encounter()
                sim.acquired()
            else:
                sim.reject("horizontal clearance")
        limit = 100.+r*.33 if sign>0 else 65.
        for distance, accepted in ((limit-.25,True),(limit+.25,False)):
            sim = World(slot)
            sim.state["pz"] = core.f32(z+distance*sign)
            if accepted:
                sim.encounter()
                sim.acquired()
            else:
                sim.reject("vertical clearance")
        # A discontinuity at 800 units must not harvest intervening scenery.
        for width in (799.,800.,801.):
            sim = World(slot)
            sim.state["rx"] = core.f32(x+sign*width*.5)
            old = (core.f32(x-sign*width*.5),core.f32(y))
            if width<800:
                sim.encounter(old)
                sim.acquired()
            else:
                sim.reject("discontinuous movement",old=old)


def restore_failures(slot):
    # The same reference can become available on the second or third attempt.
    # A cancelled pickup still needs cleanup, without a score or a claimed bit.
    for failed in (1, 2, 3):
        for cancel in (False, True):
            sim = World(slot)
            v = sim.state
            sim.fail_restore = failed
            if cancel:
                sim.on_disable = "generation"
            sim.encounter()
            if not cancel:
                sim.acquired()
                sim.run("RestoreLandscape")
            assert not sim.fail_restore and sim.retry_waits == min(failed, 2)
            assert v["nextIn"] == v["borrowedCount"] == int(not cancel)
            assert v["claimedSolid"][slot] == (not cancel)
            if failed == 3:
                assert sim.target.disabled and v["borrowed"][slot] is sim.target
                assert v["restoredCount"] == 0
                # The next cleanup gets a fresh attempt. No second pickup
                # should be generated while the target is still outstanding.
                sim.encounter()
                assert sim.changes == [("take", slot)] + [("busy", slot)]*3
                sim.run("RestoreLandscape")
            assert not sim.target.disabled and not any(v["borrowed"])
            assert sim.changes == [("take", slot)] + [("busy", slot)]*failed + [("restore", slot)]
            assert v["restoredCount"] == int(not cancel), (slot, failed, cancel, v["restoredCount"])
            sim.run("RestoreLandscape")
            assert sim.changes.count(("restore", slot)) == 1
    # Preserve the reference across two unsuccessful cleanups and a reset.
    sim = World(slot)
    v = sim.state
    sim.encounter()
    sim.acquired()
    sim.fail_restore = 9
    sim.run("ClearField", False)
    assert sim.fail_restore == 6 and sim.target.disabled
    sim.run("ClearField", True)
    assert sim.fail_restore == 3 and sim.target.disabled
    sim.run("ResetBoard")
    assert not sim.fail_restore and v["borrowed"][slot] is sim.target and sim.target.disabled
    assert not v["claimedSolid"][slot] and not v["borrowedCount"]
    sim.run("RestoreLandscape")
    assert not sim.target.disabled and not any(v["borrowed"])
    assert sim.changes.count(("restore", slot)) == 1
    assert sim.retry_waits == 6


def verify_group():
    """Each ID remains independently claimable even when several share a base."""
    sim = World(0, grade=13)
    v = sim.state
    for slot in range(len(SITES)):
        sim.move_to(slot)
        sim.encounter()
        assert v["borrowed"][slot] is sim.target and sim.target.disabled
        assert v["inbox"][slot] == core.INDEX[sim.site.item]
    assert all(v["claimedSolid"]) and v["nextIn"] == 8
    assert v["groveTaken"] == 2 and v["resourcesTaken"] == 6
    sim.run("ClearField", True)
    assert v["restoredCount"] == 8 and not any(v["borrowed"])
    assert all(not r.deleted and not r.disabled for r in sim.refs.values())
    assert Counter(sim.changes) == Counter((op, i) for op in ("take", "restore") for i in range(8))
    # An empty route outside all reviewed regions must not look up placements.
    sim.reset(17)
    v.update(rx=1200., ry=-1500., nextIn=0, nextOut=0)
    sim.changes.clear()
    sim.lookups.clear()
    sim.reject("unrelated exterior")
    assert not sim.lookups
    # Missing state during startup must neither claim objects nor block an
    # earlier pending restoration. Do not credit that restoration to a new run.
    sim.move_to(0)
    v["borrowed"] = None
    sim.encounter()
    sim.run("RestoreLandscape")
    assert not sim.changes and not sim.lookups
    v["claimedSolid"] = None
    v["borrowed"] = [sim.target]+[None]*(len(SITES)-1)
    sim.target.disabled = True
    sim.encounter()
    sim.run("RestoreLandscape")
    assert not v["restoredCount"] and sim.changes == [("restore", 0)]
    assert not any(v["borrowed"]) and not sim.target.disabled


def mixed_cleanup():
    # A failed first slot must not prevent restoration of the other seven.
    sim = World(0, grade=13)
    v = sim.state
    for slot in range(len(SITES)):
        sim.move_to(slot)
        sim.encounter()
    sim.live_world = 0xF94
    v.update(phase=4, activeWorld=0xF94)
    sim.fail_restore = 3
    sim.run("RestoreLandscape")
    assert v["restoredCount"] == len(SITES)-1
    assert [i for i,x in enumerate(v["borrowed"]) if x] == [0]
    assert [x.slot for x in sim.refs.values() if x.disabled] == [0]
    sim.run("RestoreLandscape")
    assert v["restoredCount"] == len(SITES)
    assert not any(v["borrowed"]) and all(v["claimedSolid"])
    assert not any(x.disabled for x in sim.refs.values())
    assert all(sim.changes.count(("restore",i)) == 1 for i in range(len(SITES)))


def verify(psc=False):
    folder = core.ARCADE / "Scripts"
    if psc:
        p = core.ROOT / "build/PSC"
        candidates = [d for d in (p, p/"Scripts") if (d/"ScrapRollRun.pex").is_file()]
        if not candidates:
            raise FileNotFoundError("No quest bytecode under build/PSC")
        folder = max(candidates, key=lambda d: (d/"ScrapRollRun.pex").stat().st_mtime_ns)
    files = {kind: folder/f"ScrapRoll{kind}.pex" for kind in ("Run", "Data")}
    if psc and not files["Data"].is_file():
        files["Data"] = core.FILES["Data"]
    raw = {k: f.read_bytes() for k, f in files.items()}
    run, data = (core.Pex(raw[k]) for k in ("Run", "Data"))
    for fn, count in (("Landscape", 3), ("MarkSolid", 13), ("RestoreLandscape", 0), ("GiveBack", 2)):
        assert fn in run.functions and len(run.functions[fn][1]) == count, (fn, "Stale quest PEX", files["Run"])
    assert len({r.placed for r in SITES}) == len(SITES) == 8
    counts = Counter()
    with patch.object(core, "RUN", run), patch.object(core, "DATA", data):
        for slot, site in enumerate(SITES):
            assert core.CAT[core.INDEX[site.item]]["tier"] == site.grade
            counts["blocked"] += guards(slot)
            lifecycle(slot)
            sweep(slot)
            boundaries(slot)
            restore_failures(slot)
            counts["swept_and_scored"] += 1
            counts["segment_misses"] += 3
            counts["xy_and_z_boundary_cases"] += 8
            counts["sweep_cutoff_cases"] += 6
            counts["temporary_restore_failures"] += 4
            counts["deferred_restorations"] += 3
            counts["failed_or_cancelled"] += 3
            counts["placements"] += 1
            counts["same_round_reentry_denied"] += 1
            counts["next_round_claimed"] += 1
        verify_group()
        counts["batch_restored"] = len(SITES)
        mixed_cleanup()
        counts["pending_slot_does_not_block_others"] = True
    for k, f in files.items():
        assert f.read_bytes() == raw[k], f"{f} changed while running"
    return {"scope": "Compiled Papyrus, simulated placements and world calls, no game launch.",
            "scripts": {k: f.relative_to(core.ROOT).as_posix() for k, f in files.items()},
            "sha256": {files[k].name: sha256(b).hexdigest() for k, b in raw.items()},
            "checks": dict(counts)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--psc", action="store_true", help="Use the intermediate Run and Data PEX in build/PSC")
    print(json.dumps(verify(parser.parse_args().psc), indent=2))
