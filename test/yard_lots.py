"""Run the real lot, mount, scoring and LOD bytecode against a synthetic yard.

After building Arcade, run python -B test/yard_lots.py. Use --scripts to
exercise a separate compilation of Run, Drive, Lod and Lots.
No game process, installed game assets or user-specific paths are required.
"""
import argparse
import json
import math
from pathlib import Path

import mechanics as vm


class Marker:
    def __init__(self, active):
        self.active = active


class Lot:
    def __init__(self, base, cell, name, x):
        self.base, self.cell, self.name, self.x = base, cell, name, float(x)
        self.id = base + 8192
        self.disabled = self.deleted = self.delayed = False
        self.hidden = self.shown = 0


class Yard(vm.FieldSim):
    """Model persistent lots separately from the disposable orb children."""

    board_titles = {}
    frame_text = ""

    def __init__(self, lod, offset=0x34000000):
        self.lod, self.offset = lod, offset
        self.cells = {1: 0x1000, 2: 0x1300}
        self.lists = {offset + i: set() for i in (0x1A01, 0x1A02, 0x1A11, 0x1A12)}
        self.refs, self.pins, self.scored = {}, {}, []
        self.stage = 0
        self.plugin = True
        self.interrupt_read = False
        super().__init__()

    def enter(self, stage):
        self.stage = stage
        self.state.update(activeCell=self.cells.get(stage), mapLevel=stage, yard=bool(stage))

    def lot(self, index, x=0, *, paired=False, listed=True, pin=True, stage=None):
        stage = stage or self.stage
        base = self.offset + 0x3000 + stage*4096 + index
        name = self.board_titles.get(base-self.offset, f"Harbor block {index}")
        lot = Lot(base, self.cells[stage], name, x)
        self.refs[lot.id] = lot
        if listed:
            self.lists[self.offset + 0x1A00 + stage].add(base)
        if paired:
            self.lists[self.offset + 0x1A10 + stage].add(base)
            lot.near = self.refs[lot.id + 0x4000] = Marker(False)
            lot.far = self.refs[lot.id + 0x6000] = Marker(True)
        if pin:
            self.pins[base + 16384] = (360., 780., 62.) if index % 2 else (190., 200., 690.)
        return lot

    def static(self, cls, fn, args):
        cls = cls.lower()
        if cls == "scraprolllod":
            return self.execute(self.lod, fn, args)
        if cls == "scraprolllots":
            if self.interrupt_read:
                self.state["generation"] += 1
            return self.execute(self.titles, fn, args)
        if cls == "ui":
            if fn.lower() == "set":
                if args[1].endswith("_tf.text"):
                    self.frame_text = args[2]
                return True
            if fn.lower() == "get":
                return self.frame_text
        if cls == "scraprollroutes" and fn == "InMap":
            return args[0] == self.stage
        if cls == "game" and fn == "GetFormFromFile" and args[1] == "ScrapRollYard.esp":
            return self.offset + args[0] if self.plugin else None
        if cls == "game" and fn == "GetForm":
            fid = args[0]
            if fid in self.refs:
                return self.refs[fid]
            if 0x8000 <= fid - self.offset < 0xA000:
                return fid if fid in self.pins else None
        if cls == "math" and fn == "LogicalAnd":
            return args[0] & args[1]
        return super().static(cls, fn, args)

    def create_prop(self, form, node=None):
        if form in self.pins:
            assert node.startswith("SRPin7_")
            self.last_created = vm.Ref(form, node)
            return self.last_created
        return super().create_prop(form, node)

    def method(self, obj, fn, args):
        v = self.state
        if obj is self and fn in self.lod.functions:
            return self.execute(self.lod, fn, args)
        if fn == "GetName" and obj in self.pins:
            return ""
        if type(obj) is int and obj in self.lists:
            if fn == "GetSize":
                return len(self.lists[obj])
            if fn == "HasForm":
                return args[0] in self.lists[obj]
        if isinstance(obj, Marker):
            assert fn in ("EnableNoWait", "DisableNoWait") and args == [False]
            obj.active = fn == "EnableNoWait"
            return
        if isinstance(obj, Lot):
            if fn == "DisableNoWait":
                assert args == [False] and not obj.hidden
                obj.hidden += 1
                obj.disabled = not obj.delayed
                return
            if fn == "EnableNoWait":
                assert args == [False] and obj.hidden == 1 and not obj.shown
                obj.shown += 1
                obj.disabled = False
                return
            # The live game returned no usable STAT name on the City map.
            if fn == "GetDisplayName" and obj.base-self.offset in self.board_titles:
                return ""
            # Any attempted Delete on a persistent reference fails here.
            return {"GetFormID": obj.id, "GetBaseObject": obj.base, "GetDisplayName": obj.name,
                    "GetPositionX": obj.x, "GetPositionY": 0., "GetParentCell": obj.cell,
                    "IsDisabled": obj.disabled, "IsDeleted": obj.deleted}[fn]
        if fn == "FindAllReferencesOfType" and args[0] in self.lists:
            selector, reach = args
            stage_list = self.offset + 0x1A00 + self.stage
            assert obj is v["orb"] and selector in (stage_list, stage_list + 16)
            if selector == stage_list:
                # Deliberately inject stale entries to test the caller's validation.
                return self.nearby[:]
            return [lot for lot in self.nearby if lot.base in self.lists[selector]
                    and (lot.x-v["rx"])**2 + v["ry"]**2 + v["rz"]**2 <= reach**2]
        if isinstance(obj, vm.Ref) and obj.form in self.pins:
            dimensions = self.pins[obj.form]
            if fn in ("GetWidth", "GetLength", "GetHeight"):
                return dimensions[("GetWidth", "GetLength", "GetHeight").index(fn)]
            if fn == "AttachTo":
                orb, = args
                j = obj.slot
                assert obj.form == v["shellPins"][j] and obj.source is v["pivotRoot"]
                assert obj.parent is None and obj.effect is None and obj.node == f"SRPin7_{j}"
                scale = v["sizeOnPin"][j]
                expected = max(.01, scale*v["pivotRadius"]/v["radius"])
                assert math.isclose(obj.scales[-1] if obj.scales else 1., expected, rel_tol=1.e-6)
                w, d, h = dimensions
                assert max(w,d)*scale <= v["radius"]*.5701 and h*scale <= v["radius"]*.4501
                obj.parent = orb
                orb.children.add(obj)
                orb.attached += 1
                assert orb.balanced()
                return
        return super().method(obj, fn, args)

    def scan(self):
        self.run("ScanLots", self.state["generation"], 0., 0., 0., 0., 0.)

    def cycle(self, x):
        v = self.state
        v["fieldTicks"] = 0
        v["rx"] = v["pathSample"][0] = float(x)
        v["ry"] = v["pathSample"][1] = 0.
        v["rz"] = v["pathSample"][2] = v["radius"]
        self.stop_wait = .033
        self.run("ScanField", v["generation"])
        self.stop_wait = None

    def collect(self):
        v = self.state
        self.stop_wait = .025
        self.run("Collect", v["generation"])
        self.stop_wait = None
        assert v["nextIn"] == v["nextOut"] and not any(v["inboxPins"]) and not any(v["inboxTitles"])
        assert not v["wrong"] and not v["processingPin"]

    def detour(self, stage):
        self.run("ClearField", False)
        self.enter(stage)
        self.run("OpenLots")
        assert self.run("BuildOrb")

    def check_label(self, lot):
        v = self.state
        assert v["pickup"] == lot.name and v["lastWasLot"]
        v.update(panelOwned=True, panelChecked=True, overlayLast="", info="")
        assert self.run("Frame", 6) and self.frame_text.endswith("\n+ " + lot.name)
        self.run("ShowScore", True)
        assert "\nLast pickup    " + lot.name + "\n" in self.messages[-1]
        if lot.name != "Brick mill":
            assert "Brick mill" not in self.messages[-1] and "Brick mill" not in self.frame_text


def check_titles(lod):
    # Read the source independently of the generator. Verify every possible
    # local ID, including holes, as well as IDs just outside both ranges.
    Yard.board_titles = {}
    boards = json.loads((vm.ROOT/"qa/boards.json").read_text("utf8"))
    for stage, start in (("City", 0x4000), ("Relief", 0x5000)):
        for mesh in boards["stages"][stage]["names"]:
            lot = boards["models"][mesh].get("pickup")
            if lot:
                key = start + lot["index"]
                assert key not in Yard.board_titles
                Yard.board_titles[key] = lot["title"]
    s = Yard(lod)
    for key in range(0x3FFF, 0x6001):
        expected = Yard.board_titles.get(key, "")
        actual = s.execute(s.titles, "Title", [key])
        assert actual == expected, (hex(key), actual, expected)
    print(f"Verified {len(Yard.board_titles)} exact pickup titles and all unused IDs")

    # Replay the City entrance with the recorded load-order prefix. The
    # engine's empty names previously exposed the score bonus, "Brick mill".
    s = Yard(lod, 0x08000000)
    s.reset(18, orb=True)
    s.enter(1)
    route = [s.lot(i) for i in (419, 447, 448, 420) if 0x4000+i in Yard.board_titles]
    s.run("OpenLots")
    for lot in route:
        s.nearby = [lot]
        s.scan()
        s.collect()
        s.check_label(lot)
    s.run("ClearField", True)


def check_lots(lod, stage, offset):
    s = Yard(lod, offset)
    s.reset(18 if stage == 1 else 23, orb=True)
    s.enter(stage)
    v = s.state
    s.run("OpenLots")
    assert not v["nativeLots"]
    lots = [s.lot(i) for i in (0, 15, 16, 2047, 2048, 2050, 4095)]
    s.plugin = False
    s.run("OpenLots")
    assert not v["nativeLots"]
    s.plugin = True
    s.run("OpenLots")
    assert v["nativeLots"] == offset + 0x1A00 + stage and v["yardOffset"] == offset
    s.run("Populate", v["generation"])
    assert v["scheduled"] == 0

    rejected = [s.lot(20, stage=3-stage), s.lot(21), s.lot(22), s.lot(23), s.lot(24, pin=False),
                s.lot(25, listed=False), s.lot(26, x=2000), s.lot(27)]
    rejected[1].id = 0xFF002222
    rejected[2].disabled = rejected[3].deleted = True
    rejected[-1].cell = -2
    s.nearby = rejected
    s.scan()
    assert v["acceptedHits"] == 0 and not any(lot.hidden for lot in rejected)
    s.nearby = lots
    for flag in ("abort", "confirmExit", "finishQueued"):
        v[flag] = True
        s.scan()
        assert v["acceptedHits"] == 0
        v[flag] = False
    s.interrupt_read = True
    s.scan()
    s.interrupt_read = False
    assert v["acceptedHits"] == 0
    v["nextOut"], v["nextIn"] = 1, 0
    s.scan()
    assert v["acceptedHits"] == 0

    # Wrap, delay a disable and travel before the first award or mount.
    v["nextOut"] = v["nextIn"] = 38
    lots[0].delayed = True
    s.scan()
    s.scan()
    assert v["acceptedHits"] == 7 and v["nextIn"] == 5
    assert all(v["inboxPins"][(38+n)%40] == lot.base+16384 and lot.hidden == 1
               for n, lot in enumerate(lots))
    s.detour(0)
    assert not v["nativeLots"] and not any(lot.shown for lot in lots)
    s.collect()
    assert v["pickup"] == lots[-1].name and v["collected"] == v["earlyCredits"] == 7
    s.check_label(lots[-1])
    s.detour(stage)
    s.scan()
    assert v["acceptedHits"] == v["shellCount"] == 7
    for i, child in enumerate(v["pieces"]):
        if child:
            assert child.form == v["shellPins"][i] and child.form in s.pins and v["lever"][i] <= .45001

    # A swept contact is scored exactly once even if the visual waits for F8.
    ground = s.lot(30, x=1020)
    s.nearby = [ground]
    s.scan()
    assert not ground.hidden
    s.run("ScanLots", v["generation"], 0., 0., 1200., 0., 1440000.)
    v["rendering"] = True
    s.stop_wait = .025
    s.run("Collect", v["generation"])
    v["rendering"] = False
    assert v["processingPin"] == ground.base+16384 and v["collected"] == 8
    s.detour(stage)
    s.collect()
    assert v["pickup"] == ground.name and v["collected"] == 8 and v["shellPins"][7] == ground.base+16384
    s.check_label(ground)

    # Reusing a ring slot for a regular item must leave no lot label or pin.
    v["nextIn"], v["nextOut"] = 39, 38
    v["inbox"][38] = s.run("NextItem")
    s.collect()
    assert v["collected"] == 9 and v["pickup"] != lots[0].name and v["shellPins"][8] is None
    s.run("ShowScore", False)
    assert not v["lastWasLot"] and "Last pickup" not in s.messages[-1]
    for batch in range(3):
        s.nearby = [s.lot(50+batch*18+i) for i in range(18)]
        s.scan()
        s.collect()
        assert v["shellCount"] <= 20 and v["collected"] == 27+batch*18
    assert v["sunk"] > 0 and v["acceptedHits"] == 62

    s.nearby = [s.lot(150+i) for i in range(5)]
    s.scan()
    s.run("SettleScore")
    assert v["collected"] == 68 and v["pickup"] == s.nearby[-1].name
    s.check_label(s.nearby[-1])
    s.detour(3)
    s.run("ClearField", True)
    assert not s.scene and not s.effects and not any(v["shellPins"]) and not v["inboxPins"]
    assert sum(lot.shown for lot in s.refs.values()) == 67
    assert not any(lot.shown for lot in rejected)
    print(f"Stage {stage} passed with 67 lots restored, 68 scores and no leaked visuals")


def check_pairs(lod):
    s = Yard(lod)
    s.reset(23, orb=True)
    v = s.state
    s.enter(1)
    a, b, c = s.lot(4095, 1180, paired=True), s.lot(21, paired=True), s.lot(67)
    s.nearby = [a, b, c]
    s.run("OpenLots")
    s.cycle(0)
    assert v["acceptedHits"] == 2 and b.disabled and c.disabled and not a.disabled
    assert a.near.active and not a.far.active and not b.near.active and not b.far.active
    s.collect()
    assert v["pickup"] == c.name
    s.check_label(c)
    s.cycle(1130)
    s.cycle(1130)
    assert not a.near.active and not a.far.active and a.disabled and v["acceptedHits"] == 3
    s.detour(0)
    s.collect()
    assert v["pickup"] == a.name
    s.detour(1)
    s.cycle(1150)
    assert v["acceptedHits"] == 3 and not a.near.active and not a.far.active

    d, e = s.lot(0, 20, stage=2, paired=True), s.lot(2960, 1300, stage=2, paired=True)
    s.detour(2)
    s.nearby = [d, e]
    s.cycle(0)
    s.collect()
    assert v["acceptedHits"] == v["collected"] == 4 and d.disabled
    assert not d.near.active and not d.far.active and e.near.active and not e.far.active
    s.detour(3)
    assert e.far.active and not e.near.active
    s.run("ClearField", True)
    assert all(lot.shown == 1 and not lot.disabled for lot in (a, b, c, d))
    assert all(lot.far.active and not lot.near.active for lot in (a, b, d, e))
    assert e.shown == 0
    print("Paired LOD, single lots, region detours and replay passed")


def check_surveyed(lod, stage, offset):
    """Run real coordinate and marker logic together with synthetic parents."""
    s = Yard(lod, offset)
    s.reset(18 if stage == 1 else 23, orb=True)
    s.enter(stage)
    v = s.state
    boards = json.loads((vm.ROOT/"qa/boards.json").read_text("utf8"))
    lots = {}
    paired = set()
    for mesh in boards["stages"][("City", "Relief")[stage-1]]["names"]:
        model = boards["models"][mesh]
        if not model.get("pickup"):
            continue
        i = model["pickup"]["index"]
        x,y,_ = model["origin"]
        dual = any("near" in instance for instance in model.get("instances", ()))
        lot = s.lot(i,x,paired=dual)
        lots[lot.base-offset] = (lot,x,y)
        if dual:
            paired.add(lot.base-offset)
    s.run("OpenLots")
    assert v["lotResults"] and v["lotKeys"] and v["yardLod"]
    generation = v["generation"]

    def active():
        ids = set()
        for i in range(3,35):
            key = v["lotKeys"][i]
            obj = v["yardLod"][i]
            if key:
                assert key in paired and key not in ids
                assert obj == lots[key][0] and not obj.disabled and obj.near.active and not obj.far.active
                ids.add(key)
            else:
                assert not obj
        for key in paired:
            lot = lots[key][0]
            assert lot.near.active == (key in ids)
            assert lot.far.active == (key not in ids and not lot.disabled)
        return ids

    def settle(x,y):
        for _ in range(72):
            moved = s.run("UpdateBuildings",v["generation"],float(x),float(y))
            assert 0 <= moved <= 2
            if not moved:
                return active()
        raise AssertionError("LOD work never settled")

    # A still ball must not eat the street at load time, even when it overlaps
    # a lot. Both tables must then survive a fast straight run and a re-entry.
    x0,y0 = 0.,-8350.
    v["rx"],v["ry"] = x0,y0
    v["px"],v["py"] = x0,-8500.
    sample = v["pathSample"]
    sample[0],sample[1],sample[22],sample[23] = x0,y0,x0,-8500.
    s.stop_wait = .033
    s.run("ScanField",generation)
    s.stop_wait = None
    assert not v["acceptedHits"]
    assert settle(x0,y0)
    expected = set()
    for end in (-6600., -4350., -1850., 280., 2610., 4630., 6500.):
        r = v["radius"] * 1.28
        expected.update(k for k,(_,x,y) in lots.items()
                        if (x-x0)**2 + (max(y0,min(end,y))-y)**2 <= r*r)
        s.run("ScanIndexed",v["generation"],x0,y0,0.,end-y0)
        observed = {k for k,(lot,_,_) in lots.items() if lot.disabled}
        assert observed == expected, (stage, end, r, expected-observed, observed-expected, v["phase"], v["acceptedHits"], v["grade"], v["generation"], generation)
        assert v["acceptedHits"] == len(expected)
        active()
        s.collect()
        settle(x0,end)
        y0 = end
    assert len(expected) > 20
    assert v["detailSwitches"] > 0
    settle(12000.,12000.)
    settle(x0,-8350.)
    s.run("ClearField", True)
    assert not v["lotKeys"] and not v["lotResults"]
    assert all(not lot.disabled and lot.shown == int(k in expected) for k,(lot,_,_) in lots.items())
    assert all(lots[k][0].far.active and not lots[k][0].near.active for k in paired)
    print(f"Stage {stage} surveyed course passed with {len(expected)} unique hits and {v['detailSwitches']} LOD changes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scripts", type=Path, default=vm.ARCADE/"Scripts")
    scripts = parser.parse_args().scripts
    vm.RUN, vm.DRIVE, lod, Yard.titles = (vm.Pex((scripts/f"ScrapRoll{name}.pex").read_bytes())
                                        for name in ("Run", "Drive", "Lod", "Lots"))
    check_titles(lod)
    check_lots(lod, 1, 0x34000000)
    check_lots(lod, 2, -0x09000000)
    check_pairs(lod)
    check_surveyed(lod, 1, 0x34000000)
    check_surveyed(lod, 2, -0x09000000)


if __name__ == "__main__":
    main()
