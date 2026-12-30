"""Run compiled lot, transfer, HUD, scoring, mount and LOD code in a local VM.

After building Arcade, run python -B test/yard_lots.py. Use --scripts to
exercise a separate compilation of Run, Drive, Lod and Lots.
No game process, installed game assets or user-specific paths are required.
"""
import argparse
from collections import namedtuple
import json
import math
from pathlib import Path

import mechanics as vm


# Independent of the title generator and ESP writer. Earth has no lot FLST.
Board = namedtuple("Board", "name cell region level first title")
BOARDS = {
    1: Board("City", 0x1000, 1, 1, 0x4000, "Boston Streets"),
    2: Board("Relief", 0x1300, 1, 2, 0x5000, "Greater Boston"),
    4: Board("HarborCity", 0x3001, 2, 1, 0x104000, "Far Harbor"),
    5: Board("HarborRelief", 0x3301, 2, 2, 0x105000, "The Island"),
    6: Board("NukaCity", 0x3601, 3, 1, 0x204000, "Nuka-Town USA"),
    7: Board("NukaRelief", 0x3901, 3, 2, 0x205000, "Nuka-World"),
}
COURSES = {1: (1, 2), 2: (4, 5), 3: (6, 7)}


class Marker:
    def __init__(self, active):
        self.active = active


class Lot:
    def __init__(self, base, cell, name, x, y):
        self.base, self.cell, self.name, self.x = base, cell, name, float(x)
        self.y = float(y)
        self.contacts = ((self.x, self.y),)
        self.id = base + 8192
        self.disabled = self.deleted = self.delayed = False
        self.hidden = self.shown = 0


class Yard(vm.FieldSim):
    """Model persistent lots separately from the disposable orb children."""

    board_titles = {}
    frame_text = ""

    def __init__(self, lod, offset=0x34000000):
        offset += 0x79E000
        self.lod, self.offset = lod, offset
        self.cells = {i: spec.cell for i, spec in BOARDS.items()}
        self.cells[3] = 0x1600
        self.lists = {offset + 0x1A00+i: set() for i in (*BOARDS, 17, 18)}
        self.routes = []
        self.stages = {}
        self.refs, self.pins, self.scored = {}, {}, []
        self.stage = 0
        self.plugin = True
        self.interrupt_read = False
        super().__init__()
        self.plugins.update(("DLCCoast.esm", "DLCNukaWorld.esm"))

    def enter(self, stage):
        self.stage = stage
        spec = BOARDS.get(stage)
        region, level = (spec.region, spec.level) if spec else (1, stage)
        assert self.run("BoardID", level, region) == stage
        title = self.run("BoardLabel", level, region)
        assert title == (spec.title if spec else "Earth" if stage == 3 else "Scrap Yard")
        self.state.update(activeCell=self.cells.get(stage), mapLevel=level, visitedMap=level,
                          courseRegion=region, yard=bool(stage), site=title)

    def lot(self, index, x=0, y=0, *, paired=False, listed=True, pin=True, stage=None):
        stage = stage or self.stage
        base = self.offset + BOARDS[stage].first + index
        name = self.board_titles.get(base-self.offset, f"Harbor block {index}")
        lot = Lot(base, self.cells[stage], name, x, y)
        self.refs[lot.id] = lot
        if listed:
            self.lists[self.offset + 0x1A00 + stage].add(base)
        if paired:
            assert stage in (1,2)
            self.lists[self.offset + 0x1A10 + stage].add(base)
            lot.near = self.refs[lot.id + 0x4000] = Marker(False)
            lot.far = self.refs[lot.id + 0x6000] = Marker(True)
        if pin:
            self.pins[base + 16384] = (360., 780., 62.) if index % 2 else (190., 200., 690.)
        return lot

    def production(self, rows):
        """Model persistent bases, pins and every distinct guide/contact sample."""
        for board, items in rows.items():
            lots = self.stages[board] = {}
            for index, model in items.items():
                x, y, _ = model["origin"]
                paired = any("near" in i for i in model.get("instances", ()))
                lot = self.lot(index, x, y, stage=board, paired=paired)
                lot.contacts = tuple((float(p[0]),float(p[1])) for p in
                                     model["pickup"].get("contacts", [model["origin"]]))
                bounds = model.get("mounted",model)["box"]
                self.pins[lot.base + 16384] = tuple(float(bounds[j+3]-bounds[j]) for j in range(3))
                lots[lot.base-self.offset] = lot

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
        if cls == "scraprollroutes":
            if fn == "InMap":
                return args[0] == self.stage
            if fn == "ToMap":
                target, entry = args
                assert target in self.cells and entry == 0
                self.stage = target
                self.position = (-4372., -8500., 0.) if target == 3 else (0., -8500., 0.)
                self.routes.append(target)
                return True
        if cls == "game" and fn == "GetFormFromFile" and args[1] == "ScrapRoll.esp" and 0x79E000 <= args[0] < 0x7C0000:
            return self.offset + args[0] - 0x79E000 if self.plugin else None
        if cls == "game" and fn == "GetForm":
            fid = args[0]
            if fid in self.refs:
                return self.refs[fid]
            if any(start <= fid-self.offset < start+0x2000 for start in (0x8000,0x108000,0x208000)):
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
        if obj == 0x14 and fn == "IsDead":
            return False
        if obj == 0x14 and fn == "GetParentCell" and self.stage in self.cells:
            return self.cells[self.stage]
        if fn == "IsInterior" and obj in self.cells.values():
            return True
        # Leave the real field, travel, HUD and worker entry points in
        # place. The VM has no game menu stack for the transition movie.
        if obj is self and fn in ("BeginCover", "EndCover"):
            return
        if obj is self and fn == "Frame":
            return self.run(fn, *args)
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
                assert args == [False] and obj.hidden == obj.shown
                obj.hidden += 1
                obj.disabled = not obj.delayed
                return
            if fn == "EnableNoWait":
                assert args == [False] and obj.hidden == obj.shown+1
                obj.shown += 1
                obj.disabled = False
                return
            # The live game returned no usable STAT name on the City map.
            if fn == "GetDisplayName" and obj.base-self.offset in self.board_titles:
                return ""
            # Any attempted Delete on a persistent reference fails here.
            return {"GetFormID": obj.id, "GetBaseObject": obj.base, "GetDisplayName": obj.name,
                    "GetPositionX": obj.x, "GetPositionY": obj.y, "GetParentCell": obj.cell,
                    "IsDisabled": obj.disabled, "IsDeleted": obj.deleted}[fn]
        if fn == "FindAllReferencesOfType" and args[0] in self.lists:
            selector, reach = args
            stage_list = self.offset + 0x1A00 + self.stage
            assert obj is v["orb"] and selector in (stage_list, stage_list + 16)
            if selector == stage_list:
                # Deliberately inject stale entries to test the caller's validation.
                return self.nearby[:]
            return [lot for lot in self.nearby if lot.base in self.lists[selector]
                    and (lot.x-v["rx"])**2 + (lot.y-v["ry"])**2 + v["rz"]**2 <= reach**2]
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
        assert not any(v["inboxBoards"]) and not any(v["credit"])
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
    # local ID, including holes, as well as IDs just outside all ranges.
    Yard.board_titles = {}
    boards = json.loads((vm.ROOT/"qa/boards.json").read_text("utf8"))
    s = Yard(lod)
    rows = {}
    samples = 0
    for board, spec in BOARDS.items():
        stage = rows[board] = {}
        for mesh in boards["stages"][spec.name]["names"]:
            model = boards["models"][mesh]
            lot = model.get("pickup")
            if lot:
                key = spec.first + lot["index"]
                assert key not in Yard.board_titles
                stage[lot["index"]] = model
                Yard.board_titles[key] = lot["title"]
                contacts = lot.get("contacts", [model["origin"]])
                samples += len(contacts)
                xy = tuple(s.execute(s.titles, "Guide"+axis, [key]) for axis in "XY")
                assert math.dist(xy, contacts[0][:2]) < .002, (hex(key), xy, contacts[0])
                paired = any("near" in x for x in model.get("instances", ()))
                assert bool(s.execute(s.titles, "Paired", [key])) == paired
        # The guide iterates a dense range, including a partial last word.
        assert stage and sorted(stage) == list(range(len(stage)))
        assert s.execute(s.titles, "First", [board]) == spec.first
        assert s.execute(s.titles, "Size", [board]) == len(stage)
    for city, _ in COURSES.values():
        start = BOARDS[city].first
        for key in range(start-1, start+0x2001):
            expected = Yard.board_titles.get(key, "")
            actual = s.execute(s.titles, "Title", [key])
            assert actual == expected, (hex(key), actual, expected)
    print(f"Verified {len(Yard.board_titles)} titles, unused IDs and guide anchors from {samples} contacts")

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
    return rows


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
    assert v["nativeLots"] == s.offset + 0x1A00 + stage and v["yardOffset"] == s.offset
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


def check_surveyed(lod, stage, offset, rows):
    """Run real coordinate and marker logic together with synthetic parents."""
    s = Yard(lod, offset)
    s.reset(18 if BOARDS[stage].level == 1 else 23, orb=True)
    s.enter(stage)
    v = s.state
    s.production({stage: rows[stage]})
    lots = s.stages[stage]
    paired = {key for key, lot in lots.items() if hasattr(lot, "near")}
    s.run("OpenLots")
    assert v["lotResults"] and v["lotKeys"] and bool(v["yardLod"]) == bool(paired)
    assert v["activeBoard"] == stage and v["boardGoal"] == len(lots) and v["boardProgress"] == 0
    generation = v["generation"]

    def active():
        ids = set()
        if not paired:
            return ids
        for i in range(3,35):
            key = v["lotKeys"][i]
            obj = v["yardLod"][i]
            if key:
                assert key in paired and key not in ids
                assert obj == lots[key] and not obj.disabled and obj.near.active and not obj.far.active
                ids.add(key)
            else:
                assert not obj
        for key in paired:
            lot = lots[key]
            assert lot.near.active == (key in ids)
            assert lot.far.active == (key not in ids and not lot.disabled)
        return ids

    def settle(x,y):
        if not paired:
            return set()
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
    assert settle(x0,y0) or not paired
    expected = set()
    for end in (-6600., -4350., -1850., 280., 2610., 4630., 6500.):
        r = v["radius"] * 1.28
        expected.update(k for k,lot in lots.items()
                        if any((x-x0)**2 + (max(y0,min(end,y))-y)**2 <= r*r for x,y in lot.contacts))
        s.run("ScanIndexed",v["generation"],x0,y0,0.,end-y0)
        observed = {k for k,lot in lots.items() if lot.disabled}
        assert observed == expected, (stage, end, r, expected-observed, observed-expected, v["phase"], v["acceptedHits"], v["grade"], v["generation"], generation)
        assert v["acceptedHits"] == len(expected)
        active()
        s.collect()
        assert v["boardTaken"][stage] == v["boardProgress"] == len(expected)
        settle(x0,end)
        y0 = end
    # The region maps have far fewer, much larger zones than the street
    # lots. Each distinct swept hit is checked against every sample above.
    assert len(expected) > (20 if stage == 1 else 0)
    assert (v["detailSwitches"] > 0) == bool(paired)
    settle(12000.,12000.)
    settle(x0,-8350.)
    s.run("ClearField", True)
    assert not v["lotKeys"] and not v["lotResults"]
    assert all(not lot.disabled and lot.shown == int(k in expected) for k,lot in lots.items())
    assert all(lots[k].far.active and not lots[k].near.active for k in paired)
    print(f"Stage {stage} surveyed course passed with {len(expected)} unique hits and {v['detailSwitches']} LOD changes")


class Circuit(Yard):
    """Run the shipped six-board course. Only the engine and worker scheduling are simulated."""

    def start(self):
        self.reset(18, orb=True)
        self.state.update(changed=True, busy=False)
        self.enter(1)
        self.run("OpenLots")
        self.goals = [0]*8
        self.taken = [0]*8
        self.arrive(1)

    def arrive(self, board):
        v = self.state
        assert v["phase"] == 6 and not v["busy"] and not v["confirmExit"]
        assert v["activeBoard"] == self.stage == board and v["activeCell"] == self.cells[board]
        if board == 3:
            assert not v["nativeLots"] and not v["lotResults"] and v["site"] == "Earth"
            assert v["mapLevel"] == v["visitedMap"] == 3 and v["courseRegion"] == 1
            assert v["courseCount"] == 5
        else:
            spec = BOARDS[board]
            self.goals[board] = len(self.stages[board])
            assert v["site"] == spec.title and v["courseRegion"] == spec.region
            assert v["mapLevel"] == v["visitedMap"] == spec.level
            assert v["nativeLots"] == self.offset+0x1A00+board and v["lotBase"] == spec.first
            assert not v["courseCount"]
            assert v["lotResults"] and v["activeFirst"] and not v["guideLot"]
            # Returning must preserve the claimed prefix even if the new
            # active board uses exactly the same lot indices.
            for key, lot in self.stages[board].items():
                assert bool(self.run("ClaimedLot", key)) == lot.disabled, (board, key)
        self.progress()

    def progress(self):
        v = self.state
        assert v["boardGoals"] == self.goals and v["boardGoal"] == self.goals[self.stage]
        assert v["boardTaken"] == self.taken, (v["boardTaken"], self.taken)
        assert v["boardProgress"] == self.taken[self.stage]
        assert v["collected"] == v["updates"] == sum(self.taken)
        assert not v["wrong"] and not v["lost"] and not v["won"]

    def f8(self, region, target):
        v = self.state
        count, visits = len(self.routes), v["regionVisits"]
        self.answers.append((0x83C, region))
        self.run("OnKeyDown", 119)
        assert not self.answers and self.routes[count:] == ([target] if region else [])
        assert v["regionVisits"] == visits + int(region in COURSES)
        assert not v["busy"] and not v["confirmExit"]
        if region:
            self.arrive(target)
        else:
            assert self.stage == target

    def supervise(self, target=None):
        v = self.state
        count, trips = len(self.routes), v["growthTrips"]
        self.stop_wait = .38
        self.run("Supervise", v["generation"])
        self.stop_wait = None
        assert self.routes[count:] == ([target] if target else [])
        assert v["growthTrips"] == trips + int(target is not None)
        assert not any(fn == "StopAll" for fn, _ in self.transitions)
        if target:
            self.arrive(target)

    def take(self, size, *, guided=False):
        """Enter real lots in ascending index order, without crediting the ring."""
        v = self.state
        first = BOARDS[self.stage].first + self.taken[self.stage]
        batch = [self.stages[self.stage][first+i] for i in range(size)]
        head, prior = v["nextIn"], v["acceptedHits"]
        if guided:
            assert size == 1 and v["guideLot"] == first
            self.run("ScanIndexed", v["generation"], v["guideX"], v["guideY"], 0., 0.)
        else:
            for lot in batch:
                self.run("TakeLot", lot, v["generation"])
        self.run("TakeLot", batch[0], v["generation"])  # duplicate report
        assert v["acceptedHits"] == prior+size and v["nextIn"] == (head+size)%40
        for i, lot in enumerate(batch):
            slot = (head+i)%40
            assert v["inboxBoards"][slot] == self.stage and v["inboxPins"][slot] == lot.base+16384
            assert v["inboxTitles"][slot] == lot.name and not v["credit"][slot]
            assert lot.disabled and not lot.deleted and lot.hidden == lot.shown+1
            assert self.run("ClaimedLot", first+i)
            if hasattr(lot, "near"):
                assert not lot.near.active and not lot.far.active
        self.progress()
        return batch

    def award(self, source, batch, *, hold=False):
        """Pause at the visual mount when requested. The real collector owns the score."""
        v = self.state
        prior = v["diameter"]
        if hold:
            v["rendering"] = True
            self.stop_wait = .025
            self.run("Collect", v["generation"])
            self.stop_wait = None
            v["rendering"] = False
            assert v["processingBoard"] == source and v["processingPin"] == batch[0].base+16384
            assert v["processingAt"] and sum(bool(n) for n in v["credit"]) == len(batch)-1
        else:
            self.collect()
            assert v["sunk"] + v["shellCount"] == v["acceptedHits"]
        self.taken[source] += len(batch)
        self.progress()
        assert v["pickup"] == batch[-1].name and v["lastWasLot"]
        cap = 650. if BOARDS[source].level == 1 else 16000.
        if self.taken[source] == self.goals[source] or prior >= cap:
            assert v["diameter"] == max(prior, cap)
        else:
            assert prior < v["diameter"] < cap

    def guide(self, complete=False):
        v = self.state
        board = self.stage
        name = "City" if BOARDS[board].level == 1 else "Regions"
        prefix = f"{name}  {self.taken[board]}/{self.goals[board]}"
        self.run("GuideTick")
        if complete:
            assert not v["guideLot"]
            hint = "F8  Commonwealth" if board in (5,7) else "Complete"
        else:
            # Last unclaimed lot, including a partial final word. A guide
            # pass can run to the end before restarting at the first word.
            if not v["guideLot"]:
                self.run("GuideTick")
            key = BOARDS[board].first+self.goals[board]-1
            assert v["guideLot"] == key and not self.run("ClaimedLot", key)
            x,y = v["guideX"], v["guideY"]
            assert math.dist((x,y), self.stages[board][key].contacts[0]) < .002
            for dx,dy,arrow in ((0,1800,"Ahead"),(1800,0,"Right"),(-1800,0,"Left"),(0,-1800,"Turn back")):
                v.update(rx=x-dx, ry=y-dy, stepX=0., stepY=1.)
                note = self.run("RouteNote")
                assert note.startswith(prefix + "    " + arrow + "  "), note
            v.update(rx=x, ry=y)
            hint = "Roll forward"
        expected = prefix + "   " + hint
        assert self.run("RouteNote") == expected
        v.update(panelOwned=True, panelChecked=True, overlayLast="", info="", guidePass=0)
        self.frame_text = ""
        self.stop_wait = .12
        self.run("Scoreboard", v["generation"])
        self.stop_wait = None
        assert not v["workHUD"] and v["noteCount"] == v["collected"]
        assert self.frame_text.splitlines()[2:3] == [expected], self.frame_text

    def finish(self, board, target):
        assert self.stage == board
        v = self.state
        spec = BOARDS[board]
        while self.goals[board] - self.taken[board] > 1:
            size = min(32, self.goals[board] - self.taken[board] - 1)
            self.award(board, self.take(size))
        assert self.run("CourseMap", 30000., spec.region) == spec.level and not self.run("Cleared", board)
        self.supervise()
        self.guide()
        last = self.take(1, guided=True)
        self.award(board, last, hold=True)
        assert self.run("Cleared", board)
        self.supervise()  # A scored but unmounted last item must not warp.
        self.collect()
        self.progress()
        self.check_label(last[0])
        self.guide(complete=True)
        assert all(lot.disabled for lot in self.stages[board].values())
        self.supervise(target)
        print(f"{spec.title}: {self.taken[board]}/{self.goals[board]} collected, "
              f"{v['diameter']:g} m, " + (f"auto travel to {v['site']}" if target else "F8 return"))

    def earth(self):
        """Collect the ordinary Earth props, then cross Boston's fixed gold ring."""
        v = self.state
        prior = v["collected"]
        assert self.stage == 3 and v["diameter"] == 16000.
        for _ in range(24):
            final = v["grade"] == vm.FINAL
            if final:
                self.run("PrepareFinal", v["generation"])
                assert v["courseCount"] == 1
            elif not v["courseCount"]:
                self.run("Seed", 1)
            slot = next(i for i, prop in enumerate(v["props"]) if prop)
            target = v["props"][slot]
            x, y = v["fx"][slot], v["fy"][slot]
            if final:
                assert (x, y) == (-4372., 5543.) and v["objects"][slot] == vm.INDEX["BostonLand"]
            before = v["collected"]
            v["pathSample"][:5] = [x, y, v["radius"]+.6, 0., 1.]
            self.stop_wait = .033
            self.run("ScanField", v["generation"])
            self.stop_wait = None
            assert target.deleted and v["cityQueued"] == final
            self.collect()
            assert v["collected"] > before and v["won"] == final and not v["lastWasLot"]
            assert v["boardTaken"] == self.taken and v["boardGoals"] == self.goals
            if final:
                break
        assert v["won"] and v["finishQueued"] and vm.INDEX["BostonLand"] in v["kept"]
        assert v["acceptedHits"] == v["collected"] == v["sunk"]+v["shellCount"]
        self.run("Finish")
        assert v["phase"] == 7 and "Boston collected!" in self.messages[-2]
        print(f"Earth passed with {v['collected']-prior} ordinary and final pickups, {v['collected']} overall")

    def restore(self):
        if self.state["phase"] == 7:
            # Press Enter on the actual results and return through the menu.
            self.answers.extend(((0x830, 0), (0x831, 0), (0x833, 0)))
            self.run("OnKeyDown", 13)
            assert not self.answers and self.transitions[-1] == ("BeginRun", ())
        else:
            self.run("ClearField", True)
        assert not self.scene and not self.effects and self.plays == self.stops
        for name in ("boardTaken", "boardGoals", "activeBoard", "boardProgress", "boardGoal",
                     "cityFirst", "cityLast", "reliefFirst", "reliefLast", "islandCity", "islandLand",
                     "parkCity", "parkLand", "activeFirst", "activeLast", "inboxBoards"):
            assert not self.state[name], name
        assert not any(self.state["shellPins"])
        for lots in self.stages.values():
            for lot in lots.values():
                assert lot.hidden == lot.shown and not lot.disabled and not lot.deleted
                if hasattr(lot, "near"):
                    assert not lot.near.active and lot.far.active


def check_circuit(lod, rows):
    s = Circuit(lod, -0x09000000)
    s.production(rows)
    s.start()
    v = s.state
    s.f8(0, 1)
    # Wrap the ring. F8 before credit must score only the source district.
    v["nextIn"] = v["nextOut"] = 38
    first = s.take(5)
    s.f8(2, 4)
    s.award(1, first)
    s.check_label(first[-1])
    # Move again after batch credit with a visual mount suspended. Append
    # fresh Nuka-Town hits behind the remaining Far Harbor credits.
    s.award(4, s.take(6), hold=True)
    s.f8(3, 6)
    s.award(6, s.take(3))
    s.f8(1, 1)
    s.finish(1, 2)
    region = s.take(3)
    s.f8(2, 4)
    s.award(2, region)
    s.finish(4, 5)
    s.award(5, s.take(4), hold=True)
    s.f8(3, 6)
    s.collect()
    s.progress()
    s.finish(6, 7)
    s.finish(7, None)
    s.f8(2, 5)
    s.finish(5, None)
    s.f8(1, 2)
    s.finish(2, 3)
    assert v["boardGoals"] == v["boardTaken"] and v["growthTrips"] == 4
    total = sum(map(len, rows.values()))
    assert v["collected"] == v["acceptedHits"] == v["sunk"] + v["shellCount"] == total
    s.f8(3, 7)
    s.guide(complete=True)
    s.f8(1, 3)
    s.earth()
    s.restore()
    assert all(lot.shown == 1 for group in s.stages.values() for lot in group.values())

    # Replay the same persistent parents. Settle a mixed pending ring
    # without running a single mount, as a result screen can do.
    s.start()
    s.take(2)
    s.f8(2, 4)
    last = s.take(1)[0]
    s.run("SettleScore")
    s.taken[1], s.taken[4] = 2, 1
    s.progress()
    assert v["resultCredits"] == v["sunk"] == 3 and not any(v["inboxBoards"])
    s.check_label(last)
    s.restore()
    assert last.shown == 2 and first[0].shown == first[1].shown == 2
    print(f"All {total} lots restored, replay and cross-map settlement passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scripts", type=Path, default=vm.ARCADE/"Scripts")
    scripts = parser.parse_args().scripts
    vm.RUN, vm.DRIVE, lod, Yard.titles = (vm.Pex((scripts/f"ScrapRoll{name}.pex").read_bytes())
                                        for name in ("Run", "Drive", "Lod", "Lots"))
    rows = check_titles(lod)
    check_lots(lod, 1, 0x34000000)
    check_lots(lod, 2, -0x09000000)
    check_pairs(lod)
    for board, spec in BOARDS.items():
        check_surveyed(lod, board, 0x34000000 if spec.level == 1 else -0x09000000, rows)
    check_circuit(lod, rows)


if __name__ == "__main__":
    main()
