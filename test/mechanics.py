"""Offline regression tests for the shipped Scrap Roll Papyrus bytecode.

Run with python -B test/mechanics.py after building Arcade. The tests use real
quest, data and route functions. Engine objects, clock inputs, menus, HUD,
travel and 3D operations are simulated. No game installation is required.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import math
import operator
import struct
import sys

if not __debug__:
    raise RuntimeError("Run the tests without -O")

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from esm import recs, subs
from pex import Id, Pex
from nif import Nif

ARCADE = ROOT / "build/Arcade"
FILES = {s: ARCADE / f"Scripts/ScrapRoll{s}.pex" for s in ("Run", "Data", "Routes", "Drive", "Hud", "Motion")}
FILES.update(plugin=ARCADE / "ScrapRoll.esp", catalog=ROOT / "qa/arcade-catalog.json")
RAW = {k: path.read_bytes() for k, path in FILES.items()}
RUN, DATA, ROUTES, DRIVE = (Pex(RAW[k]) for k in ("Run", "Data", "Routes", "Drive"))
HUD_SCRIPT = Pex(RAW["Hud"])
MOTION_SCRIPT = Pex(RAW["Motion"])
CAT = json.loads(RAW["catalog"])
INDEX = {e["edid"]: i for i, e in enumerate(CAT)}
GATES = (.18, .26, .36, .50, .70, .92, 1.08, 1.26, 1.48, 1.72, 2, 2.4, 2.9, 3.5, 4.5, 6.5, 9, 12,
         24, 55, 110, 200, 370, 650, 1200, 2100, 3800, 6500, 10000, 16000, 28120)
QUOTA = (7, 8, 10, 10, 12, 10, 12, 12, 14, 12, 14, 14, 16, 18, 16, 18, 20,
         16, 14, 13, 12, 11, 10, 10, 10, 10, 10, 10, 10, 10, 1)
RANKS = ("TINY CUTLERY POCKET DESK TOOLBOX CRAWLERS KITCHEN WORKSHOP HEAVY "
         "BURROWERS FURNITURE STREET PEOPLE GROUND MACHINERY TIMBER BUILDINGS GIANTS ROWS BLOCKS "
         "RAILWAYS LANDMARKS AIRSHIPS TOWNS WATERFRONT DOWNTOWN PENINSULA BOROUGHS SKYLINE CITY BOSTON").split()
FINAL = len(GATES)-1
import pile
SKINS = [(0.,0x823,64.)]+[(float(gate),pile.FIRST+i,64.) for i,gate in enumerate(pile.GATES)]
BASE_RADII = {form: base for _, form, base in SKINS}
BUTTONS, LISTS, DISPLAY, DRIVERS = {}, {}, {}, {}
EFFECT_ART, ART_PATH = {}, {}
for kind, fid, _, _, payload in recs(FILES["plugin"], {"FLST", "MESG", "ACTI", "RFCT", "ARTO"}):
    local_id = fid & 0xFFFFFF
    if kind == "MESG":
        BUTTONS[local_id] = [v.rstrip(b"\0").decode("utf8") for k, v in subs(payload) if k == "ITXT"]
    elif kind == "FLST":
        LISTS[local_id] = [int.from_bytes(v, "little") for k, v in subs(payload) if k == "LNAM"]
    elif kind == "ACTI":
        fields = dict(subs(payload))
        DISPLAY[fid] = fields.get("MODL", b"").rstrip(b"\0").decode("ascii")
        DRIVERS[fid] = fields.get("VMAD", b"")
    elif kind == "RFCT":
        art, shader, flags = struct.unpack("<III", dict(subs(payload))["DATA"])
        assert not shader and flags == 4 and fid not in EFFECT_ART, hex(fid)
        EFFECT_ART[fid] = art
    elif kind == "ARTO":
        fields = dict(subs(payload))
        assert int.from_bytes(fields["DNAM"], "little") == 1 and fid not in ART_PATH, hex(fid)
        ART_PATH[fid] = fields["MODL"].rstrip(b"\0").decode("ascii")
MODELS, SAFE = LISTS[0x861], set(LISTS[0x860])
EFFECTS, PIN, PIVOT = LISTS[0x862], 0x824, 0x825
ORIGIN = "REF_ATTACH_NODE"
OPS = {
    "IAdd": operator.add, "ISub": operator.sub, "IMul": operator.mul, "IMod": operator.mod,
    "IDiv": lambda a, b: int(a/b), "FAdd": operator.add, "FSub": operator.sub,
    "FMul": operator.mul, "FDiv": operator.truediv, "CmpEq": operator.eq,
    "CmpLt": operator.lt, "CmpLte": operator.le, "CmpGt": operator.gt, "CmpGte": operator.ge,
    "StrCat": operator.add,
}
CALLS = Counter()


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def course_diameter(d):
    """Expected physical diameter in metres, computed independently of Papyrus."""
    return d if d <= 12. else 12. + 5.*(1. - (12./d)**.2)


def map_scale(v):
    if v["diameter"] <= 12.:
        return 1.
    return f32(v["radius"]/f32(f32(34.995625)*v["diameter"]))


def default(kind):
    return {"int": 0, "float": 0., "bool": False, "string": ""}.get(kind.lower())


def cast(kind, x):
    fn = {"int": int, "float": f32, "bool": bool, "string": str}.get(kind.lower())
    return fn(x) if fn else x


def check_index(array, index):
    assert isinstance(array, list) and 0 <= index < len(array), (index, len(array))


class Ref:
    """Only a test-owned reference may receive simulated placement or deletion."""
    def __init__(self, form, node=None):
        self.form = form
        self.node = node
        self.slot = int(node[5:].split("_")[-1]) if node and node != ORIGIN else None
        self.model = None if form == PIN else form
        self.effect = None
        self.distance = 0.
        self.scales = []
        self.source = self.parent = None
        self.origin = self.angle = self.spawn = self.attach_scale = self.mount_size = None
        self.map_scale = 1.
        self.deleted = self.disabled = False
        self.ready = self.pin_checked = False


class Orb(Ref):
    """Each sampled child is attached exactly once, or the placement failed."""
    def __init__(self, form):
        super().__init__(form)
        self.placements = self.attached = self.failed = self.retired = 0
        self.children = set()
        self.lock = None  # First native attachment, never a scored pickup.
        self.state = {k: default(t) if v is None else v for k, (t, v) in DRIVE.variables.items()}
        self.halts = 0

    def method(self, obj, fn, args):
        assert obj is self and fn in ("StartTimer", "CancelTimer", "StopTranslation")
        if fn == "StopTranslation":
            assert not self.state["enabled"]
            self.halts += 1

    def balanced(self):
        return (self.placements == self.attached + self.failed and
                self.attached == len(self.children) + self.retired and
                len({c.slot for c in self.children}) == len(self.children) and
                all(c.parent is self and not c.deleted for c in self.children))


class Sim:
    def __init__(self):
        self.state = {k: default(t) if v is None else v for k, (t, v) in RUN.variables.items()}
        self.now = 100.
        self.position = (31.5, -22., 49.25)
        self.yaw = 0.
        self.stop_wait = None
        self.messages, self.answers, self.transitions = [], [], []
        self.plugins = set()
        self.guide_movies = set()
        self.invalid = set()
        self.inventory = Counter()
        self.nearby = []
        self.accept_transfer = True
        self.random_end = 0
        self.random_item = None
        self.effects = {}
        self.scene = set()
        self.lock_checks = 0
        self.plays = self.stops = 0
        self.last_created = None
        self.run("Boot")

    def run(self, name, *args):
        return self.execute(RUN, name, args)

    def check_lock(self, orb):
        lock = self.state["originLock"]
        assert lock is orb.lock and lock in self.scene and lock.ready
        assert lock.parent is lock.source is orb and lock.spawn == orb.spawn
        assert lock.form == PIN and lock.node == ORIGIN and lock.slot is None
        assert lock not in orb.children and lock not in self.effects and not lock.effect
        assert not lock.disabled and not lock.deleted and not lock.scales

    def reset(self, grade, timed=False, orb=False):
        if self.state.get("props") is not None:
            self.run("ClearField", True)
        assert not self.scene and not self.effects and self.plays == self.stops
        self.plays = self.stops = 0
        self.state.update(initial=grade, initialM=f32(GATES[grade]), timed=timed,
                          phase=6, finishQueued=False, stamp=self.now, drive=None, orb=None)
        self.run("ResetBoard")
        # Simulate only the landing. Selection and routes are exercised separately.
        self.state["mapLevel"] = self.state["visitedMap"] = self.run("ScaleMap", f32(GATES[grade]))
        if orb:
            self.run("FitGrip")
            self.run("AnchorView")
            assert self.run("BuildOrb")

    def static(self, cls, fn, args):
        cls = cls.lower()
        if cls == "ui" and args and args[0] in {
            "ScrapRollStart", "ScrapRollHat", "ScrapRollDoor", "ScrapRollKeys", "ScrapRollTimedKeys"
        }:
            if fn == "IsMenuRegistered": return True
            if fn == "IsMenuOpen": return args[0] in self.guide_movies
            if fn == "OpenMenu":
                self.guide_movies.add(args[0])
                return True
            if fn == "CloseMenu":
                self.guide_movies.discard(args[0])
                return True
        if cls == "ui" and fn == "IsMenuOpen" and args == ["FaderMenu"]:
            return False
        if cls == "scraprollhud":
            return self.execute(HUD_SCRIPT, fn, args)
        if cls == "scraprolllabels" and fn == "Resolve":
            tag, category = args
            assert -24 <= tag <= -1 and category == "Scenery"
            return f"Map {-tag}"
        if cls in ("scraprolldata", "scraprollroutes"):
            return self.execute(DATA if cls == "scraprolldata" else ROUTES, fn, args)
        if cls == "game":
            if fn == "QuitToMainMenu":
                self.transitions.append((fn, tuple(args)))
                return
            if fn == "GetPlayer": return 0x14
            if fn == "GetForm":
                assert not -24 <= args[0] <= -1, "A map label is not a game form"
                return args[0]
            if fn == "GetFormFromFile": return args[0]
            if fn == "IsPluginInstalled": return args[0] in self.plugins
        if cls == "scraprollmotion":
            return self.execute(MOTION_SCRIPT, fn, args)
        if cls == "scraprolldrive" and fn in ("ReadBody","CanRide","BodyPivot","FitBody"):
            return self.execute(DRIVE, fn, args)
        if cls == "math" and fn.lower() == "logicaland": return args[0] & args[1]
        if cls == "math" and fn.lower() in ("asin", "atan"):
            return f32(math.degrees(getattr(math,fn.lower())(*args)))
        if cls == "math" and fn.lower() == "floor": return math.floor(args[0])
        if cls == "math" and fn.lower() == "abs":
            return abs(args[0])
        if cls == "math" and fn.lower() in ("sqrt", "pow"):
            return f32(getattr(math, fn.lower())(*args))
        if cls == "math" and fn.lower() in ("sin", "cos"):
            return f32(getattr(math, fn.lower())(math.radians(args[0])))
        if cls == "utility":
            if fn == "GetCurrentRealTime": return f32(self.now)
            if fn == "RandomInt":
                assert args[0] <= args[1]
                if self.random_item is not None:
                    assert args[0] <= self.random_item <= args[1], (args, self.random_item)
                    return self.random_item
                return args[self.random_end]
            if fn == "Wait":
                # A cancellation at a known yield lets a real worker execute one cycle.
                if self.stop_wait is not None and math.isclose(args[0], self.stop_wait, abs_tol=1e-6):
                    self.state["generation"] += 1
                return
        if cls == "debug" and fn in ("Notification", "MessageBox"):
            self.messages.append(args[0])
            return
        raise AssertionError((cls, fn, args))

    def method(self, obj, fn, args):
        if obj is self:
            if fn in ("StartTimer", "CancelTimer", "RegisterForKey", "RegisterForRemoteEvent",
                      "HideDisplay"):
                return
            if fn in ("BeginRun", "StopAll", "Frame"):
                self.transitions.append((fn, tuple(args)))
                return fn == "Frame"
            return self.run(fn, *args)
        assert obj is not None, (fn, args)
        if fn == "Show":
            expected, choice = self.answers.pop(0)
            assert obj == expected and 0 <= choice < len(BUTTONS[obj]), (obj, expected, choice)
            return choice
        if fn == "GetDisplayName":
            assert isinstance(obj, Ref) and obj in self.nearby and not obj.deleted
            return getattr(obj, "display_name", "")
        if fn == "GetName": return f"품목 {obj:08X}"
        if fn == "GetFormID": return obj
        if fn == "HasForm":
            assert obj == 0x860
            return args[0] in SAFE
        if fn == "GetAt":
            assert obj in (0x861, 0x862)
            check_index(LISTS[obj], args[0])
            return LISTS[obj][args[0]]
        if fn in ("Play", "Stop"):
            dest = args[0]
            assert obj in EFFECT_ART and dest.form == PIN and not (dest.deleted or dest.disabled)
            if fn == "Play":
                assert args[1:] == [-1., None] and dest.effect is None and dest not in self.effects
                if dest.node:
                    assert dest.parent is self.state["orb"] and dest.source is self.state["pivotRoot"]
                # Obtain the visible model via the effect's ARTO, independently of
                # the slot or pickup requested by the running Papyrus script.
                art = EFFECT_ART[obj]
                index = (art & 0xFFFFFF) - 0xC00
                check_index(MODELS, index)
                dest.model = MODELS[index]
                assert ART_PATH[art].lower() == DISPLAY[dest.model].lower()
                self.effects[dest] = dest.effect = obj
                self.plays += 1
            else:
                assert len(args) == 1 and dest.effect == obj == self.effects[dest]
                del self.effects[dest]
                dest.effect = None
                self.stops += 1
            return
        if fn == "HasDirectLOS":
            if fn in self.invalid: return False
            if obj == 0x14:
                assert args[1:] == ["", ""]
                return "PilotRay" not in self.invalid
            if obj is self.state["orb"]:
                assert args[1:] == ["", ""]
                return "BallRay" not in self.invalid
            assert isinstance(obj, Ref) and args == [0x14, "", "Head"]
            return "ReturnRay" not in self.invalid
        if fn in ("GetPositionX", "GetPositionY", "GetPositionZ", "GetAngleZ"):
            assert obj == 0x14
            return self.yaw if fn == "GetAngleZ" else self.position["XYZ".index(fn[-1])]
        if fn == "GetItemCount":
            assert obj == 0x14
            return self.inventory[args[0]]
        if fn == "AddItem":
            ref = args[0]
            assert obj == 0x14 and isinstance(ref, Ref) and ref.form in SAFE
            assert self.state["live"] and not self.state["timed"] and not self.state["yard"]
            assert ref in self.nearby and args[1:] == [1, True]
            if self.accept_transfer:
                self.inventory[ref.form] += 1
                self.nearby.remove(ref)
            return
        if fn == "PlaceAtMe":
            assert obj == 0x14 and args[1:] == [1, False, True, True]
            if args[0] in BASE_RADII:
                if "SpawnOrb" in self.invalid: return None
                child = Orb(args[0])
            elif args[0] == PIVOT:
                if "SpawnPivot" in self.invalid: return None
                child = Ref(PIVOT)
            else:
                child = self.create_prop(args[0])
                child.map_scale = map_scale(self.state)
            child.disabled = True
            self.scene.add(child)
            return child
        assert isinstance(obj, Ref) and not obj.deleted, (obj, fn)
        if fn == "FindAllReferencesOfType":
            assert obj is self.state["orb"] and args[0] == 0x860 and args[1] > 0
            return self.nearby[:]
        if fn.lower() == "getdistance":
            assert args[0] is self.state["orb"]
            return obj.distance
        if fn == "GetBaseObject": return obj.form
        if fn in ("IsDisabled", "IsDeleted", "IsActivationBlocked", "IsQuestItem",
                  "GetContainer", "GetActorOwner", "GetFactionOwner", "GetActorRefOwner"):
            return fn in self.invalid
        if fn == "Is3DLoaded":
            if obj.form == PIVOT and "PivotUnloaded" in self.invalid: return False
            if obj.node == ORIGIN and obj.form in BASE_RADII:
                if "LayerUnloaded" in self.invalid: return False
            elif obj.node == ORIGIN:
                assert obj.parent is not self.state["orb"] and obj is not self.state["originLock"]
                self.lock_checks += 1
                if "AbortLock" in self.invalid:
                    self.state["abort"] = True
                if "LockUnloaded" in self.invalid or ("DelayLock" in self.invalid and self.lock_checks <= 2):
                    return False
            obj.ready = fn not in self.invalid and not obj.disabled
            return obj.ready
        if fn == "HasNode":
            assert obj.form == PIVOT and args == ["SRPin0"] and obj.ready
            obj.pin_checked = "MissingPin" not in self.invalid
            return obj.pin_checked
        if fn == "PlaceAtNode":
            if isinstance(obj, Orb):
                # Native auto-attachment must sample the unrotated parent before
                # replacing the previous run's references or starting the drive.
                assert args == [ORIGIN, PIN, 1, False, False, True, True]
                assert obj is not self.state["orb"] and obj is not self.state["drive"]
                assert obj.ready and not obj.disabled and not obj.state["enabled"]
                assert obj.lock is None and not obj.placements and not obj.children
                assert obj.spawn == (obj.origin, obj.angle, obj.scales[0])
                basis, = (r for r in self.scene if r.form == PIVOT and r is not self.state["pivotRoot"])
                assert basis.pin_checked and basis.ready and basis.spawn[:2] == obj.spawn[:2]
                self.lock_checks = 0
                if "SpawnLock" in self.invalid: return None
                lock = obj.lock = Ref(PIN, ORIGIN)
                lock.parent = lock.source = obj
                lock.spawn = obj.spawn
                self.scene.add(lock)
                return lock
            assert obj is self.state["pivotRoot"] and obj.form == PIVOT and not obj.disabled
            assert args[2:] == [1, False, False, True, False]
            orb = self.state["orb"]
            assert isinstance(orb, Orb) and not orb.disabled and not orb.deleted
            self.check_lock(orb)
            assert obj.spawn == (obj.origin, obj.angle, obj.scales[0])
            assert obj.origin == orb.spawn[0] and obj.angle == orb.spawn[1] == (0., 0., 0.)
            assert obj.scales == [f32(self.state["pivotRadius"]/64.)]
            if args[0] == ORIGIN:
                assert pile.FIRST <= args[1] < pile.FIRST+len(pile.GATES)
                if "SpawnLayer" in self.invalid: return None
                layer = Ref(args[1], ORIGIN)
                layer.source = obj
                self.scene.add(layer)
                return layer
            assert args[0].startswith("SRPin")
            orb.placements += 1
            if fn in self.invalid:
                orb.failed += 1
                return None
            child = self.create_prop(args[1], args[0])
            child.source = obj
            self.scene.add(child)
            return child
        if fn == "AttachTo":
            orb, = args
            assert orb is self.state["orb"] and not orb.disabled and not orb.deleted
            assert obj.source is self.state["pivotRoot"] and obj.parent is None
            assert not obj.effect and not obj.disabled and obj not in orb.children
            if obj.node == ORIGIN:
                assert obj.form in BASE_RADII and len(obj.scales) == 1
                expected = self.state["pivotRadius"]/BASE_RADII[obj.form]
                assert math.isclose(obj.scales[0], expected, rel_tol=2.e-7)
                obj.parent, obj.attach_scale = orb, obj.scales[0]
                return
            # Only the scale present when AttachTo runs affects the initial
            # attachment. Later growth must not change this recorded sample.
            v = self.state
            item = v["kept"][obj.slot]
            scale = v["localScale"][item-256] if item >= 256 else f32(CAT[item]["scale"])
            obj.map_scale = map_scale(v)
            obj.mount_radius = v["radius"]
            obj.mount_size = f32(f32(scale*obj.map_scale)*v["sizeOnPin"][obj.slot])
            ratio = f32(v["pivotRadius"]/v["radius"])
            expected = max(f32(.01), f32(obj.mount_size*ratio))
            assert obj.scales == ([] if expected == 1. else [expected]), (item, obj.scales, expected)
            obj.parent = orb
            obj.attach_scale = obj.scales[-1] if obj.scales else 1.
            orb.children.add(obj)
            orb.attached += 1
            assert orb.balanced()
            return
        if fn == "SetScale":
            assert args[0] > 0 and math.isfinite(args[0])
            if obj.form == PIVOT:
                want = max(48., self.state["radius"])
                assert obj.disabled and not obj.scales and args[0] == f32(want/64.)
            if obj.node and obj.parent is None:
                assert not obj.scales and obj.effect is None
            obj.scales.append(args[0])
            return
        if fn == "SetPosition":
            if isinstance(obj, Orb) or obj.form == PIVOT:
                want = [self.state[k] for k in ("rx", "ry", "rz")]
                if obj.disabled:
                    assert obj.origin is None
                    if self.state["radius"] < 48.:
                        want[2] = f32(want[2]-112.)
                elif self.state["orb"] and self.state["phase"] == 6 and args == self.state["pathSample"][:3]:
                    self.check_lock(obj)
                    assert obj is not self.state["orb"] and not self.state["orb"].state["enabled"]
                    want = self.state["pathSample"][:3]
                else:
                    # A tiny-start parent moves out of the locked, hidden
                    # frame exactly once before the drive starts.
                    assert isinstance(obj, Orb) and self.state["radius"] < 48.
                    self.check_lock(obj)
                    assert obj.spawn[0] == obj.origin and obj.spawn[2] == .75
                    assert obj.scales == [.75, f32(self.state["radius"]/64.)]
                assert args == want, (args, want)
            obj.origin = tuple(args)
            return
        if fn == "SetAngle":
            if obj.form == PIVOT:
                assert obj.disabled and obj.angle is None
            if isinstance(obj, Orb) and not obj.disabled:
                self.check_lock(obj)
            obj.angle = tuple(args)
            return
        if fn == "EnableNoWait":
            assert obj.disabled and args == [False]
            obj.disabled = False
            if isinstance(obj, Orb) or obj.form == PIVOT:
                assert obj.spawn is None and obj.origin is not None and obj.angle == (0., 0., 0.)
                assert len(obj.scales) == 1
                obj.spawn = (obj.origin, obj.angle, obj.scales[0])
            return
        if fn == "DisableNoWait":
            assert obj.effect is None and obj not in self.effects
            obj.disabled = True
            return
        if fn == "Delete":
            assert obj.disabled and obj.effect is None and obj not in self.effects
            assert not isinstance(obj, Orb) or (obj.balanced() and not obj.children)
            if obj.node == ORIGIN and obj.form in BASE_RADII:
                assert obj.source.form == PIVOT and obj.slot is None
            elif obj.node == ORIGIN:
                assert obj is obj.parent.lock and not obj.parent.children
            elif obj.node:
                assert obj.parent is not None
                obj.parent.children.remove(obj)
                obj.parent.retired += 1
                assert obj.parent.balanced()
            self.scene.remove(obj)
            obj.deleted = True
            return
        if fn == "StopTranslation":
            assert isinstance(obj, Orb) and obj is not self.state["orb"]
            return
        if fn in ("Begin", "Tune", "Halt"):
            assert isinstance(obj, Orb)
            if fn != "Halt":
                self.check_lock(obj)
            Sim.execute(obj, DRIVE, fn, args)
            return
        raise AssertionError((obj, fn, args))

    def create_prop(self, form, node=None):
        assert form == PIN or (form in MODELS and (form & 0xFFFFFF) < 0x900), hex(form)
        self.last_created = Ref(form, node)
        if node:
            assert 0 <= self.last_created.slot < 20
        return self.last_created

    def execute(self, script, fn, given):
        out, params, local, code = script.functions[fn]
        assert len(params) == len(given), (script.name, fn, params, given)
        CALLS[(script.name, fn)] += 1
        types = dict(params + local)
        v = {k: default(t) for k, t in local}
        v.update((k, cast(t, x)) for (k, t), x in zip(params, given))
        v["self"] = self

        def read(arg):
            if not isinstance(arg, Id):
                return arg
            return v[arg] if arg in v else self.state[arg]

        pc = 0
        for _ in range(50000):
            if pc == len(code):
                assert out.lower() == "none"
                return
            assert 0 <= pc < len(code), (fn, pc)
            op, a = code[pc]
            dst = a[0]
            if op == "Return": return read(dst)
            if op in ("Jmp", "JmpT", "JmpF"):
                pc += a[-1] if op == "Jmp" or bool(read(dst)) == (op == "JmpT") else 1
                continue
            if op in ("CallStatic", "CallMethod"):
                args = [read(x) for x in a[3:]]
                dst = a[2]
                value = (self.static(a[0], a[1], args) if op == "CallStatic"
                         else self.method(read(a[1]), a[0], args))
            elif op == "Assign": value = read(a[1])
            elif op == "Not": value = not read(a[1])
            elif op in ("INeg", "FNeg"): value = -read(a[1])
            elif op == "Cast":
                kind = types[dst] if dst in types else script.variables[dst][0]
                value = cast(kind, read(a[1]))
            elif op == "ArrayCreate":
                size = read(a[1])
                assert 0 <= size <= 128, (fn, size)
                value = [default(types[dst][:-2])] * size
            elif op == "ArrayLength": value = len(read(a[1]))
            elif op == "ArraySetElement":
                array, idx = read(dst), read(a[1])
                check_index(array, idx)
                array[idx] = read(a[2])
                pc += 1
                continue
            elif op == "ArrayGetElement":
                array, idx = read(a[1]), read(a[2])
                check_index(array, idx)
                value = array[idx]
            elif op == "ArrayFindElement":
                dst = a[1]
                try:
                    value = read(a[0]).index(read(a[2]), read(a[3]))
                except ValueError:
                    value = -1
            elif op in OPS:
                value = OPS[op](read(a[1]), read(a[2]))
                if op.startswith("F"):
                    value = f32(value)
            else:
                raise AssertionError((fn, pc, op, a))
            assert dst in v or dst in self.state, (script.name, fn, dst)
            (v if dst in v else self.state)[dst] = value
            pc += 1
        raise AssertionError(("loop budget", script.name, fn, pc))


def test_data():
    sim = Sim()
    v = sim.state
    assert len(CAT) == len(MODELS) == len(set(MODELS)) == 244
    assert len({row["name"] for row in CAT}) == len(CAT)
    assert sorted(row["name"] for row in CAT if row["name"] < 0) == list(range(-24, 0))
    assert all(row["kind"] == "ART" for row in CAT if row["name"] < 0)
    assert [row["edid"] for row in CAT if row["tier"] == FINAL] == ["BostonLand"]
    assert CAT[INDEX["BostonLand"]]["name"] == -13
    for key, tier in (("Truck_Cheap01",17), ("Tower",21), ("Ballpark",21), ("Lift",22),
                      ("HarborPier",22), ("Skyline",28)):
        assert CAT[INDEX[key]]["tier"] == tier, key
    assert MODELS == [0x01000000 | row["model"] for row in CAT]
    for form, row in zip(MODELS, CAT):
        assert DISPLAY[form].lower() == row["path"].lower(), (form, row["edid"])
    assert len(SAFE) == len(LISTS[0x860]) == 200
    assert SAFE == {row["name"] for row in CAT if row["kind"] == "MISC"}
    assert sim.run("TierOf", INDEX["PoolBallCue"]) == 0
    for expected, base_id in (("DriveInSpeaker", 0x183D03), ("MetalBarrelStatic01", 0x18CD4)):
        idx = INDEX[expected]
        assert CAT[idx]["kind"] == "STAT" and CAT[idx]["name"] == base_id and base_id not in SAFE
        assert sim.run("TierOf", idx) == 8

    assert v["gates"] == [f32(x) for x in GATES] and v["ranks"] == RANKS
    assert len(v["gains"]) == len(GATES) == len(RANKS) == len(QUOTA) == 31
    assert v["records"] == [0]*len(GATES)
    bounds = [next(i for i, row in enumerate(CAT) if row["tier"] == t) for t in range(len(GATES))] + [len(CAT)]
    assert v["boundaries"] == bounds
    for t, q in enumerate(QUOTA):
        target = GATES[t+1] if t < FINAL else GATES[-1]*1.035
        expected = (target**3-GATES[t]**3)/q
        assert math.isclose(v["gains"][t], expected, rel_tol=5e-7), t
        assert all(row["tier"] == t for row in CAT[bounds[t]:bounds[t+1]])
    for field in ("tags", "levels", "slender", "lift", "span", "scales"):
        assert [len(v[field+s]) for s in ("", "B")] == [128, len(CAT)-128], field

    for table, key in (("Mounts", "mount"), ("Tips", "end")):
        first, second = (sim.execute(DATA, table+s, []) for s in ("", "B"))
        assert len(first) == 128 and len(second) == len(CAT)-128
        for row, value in zip(CAT, first+second, strict=True):
            assert value == f32(row[key]), (row["edid"], key, value, row[key])
    focus = {8: "Broom01", 11: "Lamp", 13: "Tree", 15: "Snag", 17: "Truck_Cheap01", 21: "Tower", 22: "Lift"}
    assert sim.execute(DATA, "Highlights", []) == [INDEX[focus[t]] if t in focus else -1 for t in range(len(GATES))]
    sim.reset(FINAL)
    for i, row in enumerate(CAT):
        assert sim.run("TagOf", i) == row["name"], i
        assert sim.run("TierOf", i) == row["tier"], i
        assert sim.run("MountType", i) == row["mount"], i
        assert sim.run("ItemTip", i) == f32(row["end"]), i
        for getter, expected in (("Longness", row["slim"]), ("HeightOf", row["floor"]*row["scale"]),
                                 ("SpanOf", row["span"]*row["scale"]), ("ScaleOf", row["scale"])):
            assert math.isclose(sim.run(getter, i), f32(expected), abs_tol=1e-6), (i, getter)
        v["grade"] = FINAL
        assert sim.run("LooseIndex", Ref(row["name"])) == (i if row["kind"] == "MISC" else -1), i
        threshold = GATES[row["tier"]]*(1.79 + 1.55*row["slim"])
        if 16 <= row["tier"] < FINAL:
            threshold = max(threshold, GATES[row["tier"]+1]*(1.36 + .34*row["slim"]))
        margin = max(.0001, threshold*1.e-6)  # Exceed one float32 step even at city scale.
        for step in (-margin, margin):
            v["diameter"] = f32(threshold+step)
            assert sim.run("Retired", i) == (step > 0), (i, threshold, step)
        sim.reset(row["tier"], orb=True)
        v["scheduled"] = 0 if row["tier"] == FINAL else 1
        sim.random_item = i
        assert sim.run("NextItem") == i, i
        assert sim.run("SpawnProp", 0) and v["objects"][0] == i, i
        prop = v["props"][0]
        factor = map_scale(v)
        assert math.isclose(factor, course_diameter(v["diameter"])/v["diameter"], rel_tol=5.e-7)
        if row["tier"]==FINAL:
            offset=.27*row["span"]*row["scale"]*factor+.6
            check_city_pose(prop, 0.)
            assert prop.origin[:2] == (-4372.,5543.)
            assert offset>abs(row["box"][1])*row["scale"]*factor*math.sin(math.radians(48))-.6
        else:
            offset=row["floor"]*row["scale"]*factor+.45
        assert math.isclose(prop.origin[2], v["fz"][0] + offset,
                            rel_tol=1.e-6, abs_tol=.0001), row["edid"]
        assert math.isclose(v["reach"][0], 3.2 + .18*row["span"]*row["scale"]*factor,
                            rel_tol=1.e-6), row["edid"]
        sim.random_item = None
        sim.run("ScoreItem", i)
        tag = row["name"]
        assert v["pickup"] == (f"Map {-tag}" if tag < 0 else f"품목 {tag:08X}"), i
        assert v["collected"] == 1 and v["won"] == (row["tier"] == FINAL)
        assert v["diameter"] > v["initialM"] and v["wrong"] == 0
        if v["style"]!=sim.run("MaterialId"):
            assert sim.run("ChangeSkin",sim.run("MaterialId"))
        sim.run("AttachItem", i)
        assert v["kept"][0] == i
        shell_ok(sim)
        check_orb(sim)
        if row["tier"]:
            sim.reset(row["tier"]-1)
            sim.run("ScoreItem", i)
            assert v["collected"] == 0 and v["wrong"] == 1 and v["initialM"] == v["diameter"]
            assert not v["won"] and not v["pickup"]
    sim.reset(FINAL)
    for condition in ("IsDisabled", "IsDeleted", "Is3DLoaded", "IsActivationBlocked",
                      "GetContainer", "IsQuestItem", "GetActorOwner", "GetFactionOwner",
                      "GetActorRefOwner", "HasDirectLOS"):
        sim.invalid = {condition}
        assert sim.run("LooseIndex", Ref(CAT[128]["name"])) == -1, condition
    sim.invalid.clear()
    sim.reset(5)
    assert sim.run("LooseIndex", Ref(CAT[128]["name"])) == -1
    assert sim.run("LooseIndex", None) == -1
    assert sim.run("LooseIndex", Ref(0xFFFFFFFF)) == -1
    # Exercise both inclusive bounds during all interleaved lower-tier rolls.
    seen = set()
    for tier in range(len(GATES)):
        v["grade"] = tier
        v["mapLevel"] = sim.run("ScaleMap", f32(GATES[tier]))
        if tier in focus:
            v["scheduled"] = 0
            assert sim.run("NextItem") == INDEX[focus[tier]]
        for tick in range(91):
            v["scheduled"] = tick
            for sim.random_end in (0, 1):
                i = sim.run("NextItem")
                seen.add(i)
                assert 0 <= CAT[i]["tier"] <= tier, (tier, i)
    assert all(i in seen for i in bounds[:-1]) and all(i-1 in seen for i in bounds[1:])
    return {"tiers": len(RANKS), "unique_forms": len(CAT), "safe_junk": len(SAFE), "map_labels": 24,
            "split": [len(v["tags"]), len(v["tagsB"])], "lookup_arrays": 8}


def effects_ok(sim):
    """A slot owns exactly one effect for stock art and none for custom meshes."""
    v = sim.state
    tracked = {}
    for attached, refs, indices, effects in (
        (True, v["pieces"], v["kept"], v["heldEffects"]),
        (False, v["props"], v["objects"], v["propEffects"]),
    ):
        assert len(refs) == len(indices) == len(effects) == (20 if attached else 16)
        for slot, (ref, item, effect) in enumerate(zip(refs, indices, effects)):
            if ref is None:
                assert effect is None
                continue
            assert not ref.deleted and not ref.disabled
            assert 0 <= item < len(CAT) and ref.model == MODELS[item]
            projected = CAT[item]["kind"] != "ART"
            assert ref.form == (PIN if projected else MODELS[item])
            assert effect == ref.effect == (EFFECTS[item] if projected else None)
            if effect is not None:
                assert ref not in tracked
                tracked[ref] = effect
            if attached:
                assert ref.node == pin_name(CAT[item]["mount"], slot)
                assert ref.source is v["pivotRoot"] and ref.parent is v["orb"]
                assert ref.mount_size == v["original"][slot]
            else:
                assert ref.node is ref.parent is ref.source is None
                assert (ref.scales[-1] if ref.scales else 1.) == f32(f32(CAT[item]["scale"])*ref.map_scale)
    assert tracked == sim.effects
    assert v["fxPlaced"] == sim.plays
    assert v["activeEffects"] == len(tracked) == sim.plays - sim.stops
    parts = {r for r in v["pieces"] + v["props"] if r}
    layer = v["skinLayer"]
    if v["orb"]:
        sim.check_lock(v["orb"])
        assert v["orb"].children == {r for r in v["pieces"] if r}
        if layer:
            assert layer not in parts and layer not in sim.effects and not layer.effect
            assert layer.parent is v["orb"] and layer.source is v["pivotRoot"]
            assert layer.node == ORIGIN and not layer.deleted and not layer.disabled
            parts.add(layer)
        assert sim.scene == parts | {v["orb"], v["pivotRoot"], v["originLock"]}
    else:
        assert not layer and not v["originLock"] and not v["pivotRoot"] and not v["pivotRadius"]
        assert sim.scene == parts


def shell_ok(sim):
    v = sim.state
    effects_ok(sim)
    assert 0 <= v["shellCount"] <= len(v["kept"]) == len(v["pieces"]) == 20
    assert v["shellCount"] == sum(i >= 0 for i in v["kept"])
    assert v["shellCount"] + v["sunk"] == v["collected"] and not v["lost"]
    for n, (item, child) in enumerate(zip(v["kept"], v["pieces"])):
        if item < 0:
            assert child is None and v["lever"][n] == 0
        else:
            assert child.slot == n and not child.deleted and child.model == MODELS[item]
            profile, fraction = CAT[item]["mount"], v["sizeOnPin"][n]
            # Rebuilding a larger parent changes the multiplier applied to an
            # unscaled model. The lever relative to the parent stays bounded.
            assert 0 < fraction and math.isfinite(fraction) and v["radOffset"][n] == v["pivots"][profile]
            # A retained child keeps its original projection until it is re-mounted.
            factor = child.map_scale
            assert v["original"][n] == f32(f32(f32(CAT[item]["scale"])*factor)*fraction)
            assert (child.scales[-1] if child.scales else 1.) == child.attach_scale
            expected_tip = f32(f32(f32(CAT[item]["end"])*factor)*fraction)
            assert v["lever"][n] == f32(expected_tip/child.mount_radius)
            assert math.isclose(v["lever"][n]*v["radius"], expected_tip*v["radius"]/child.mount_radius,
                                rel_tol=2.e-7)
            reach = v["radOffset"][n] + v["lever"][n]
            assert reach <= 1 + v["limits"][profile] + 1e-5, (item, reach)


def consume(sim, item):
    # A one-item queue uses the real worker, including material changes and AttachItem.
    v = sim.state
    assert v["nextOut"] == v["nextIn"] and v["looseItem"] == -1
    v["inbox"][v["nextIn"]] = item
    v["nextIn"] = (v["nextIn"]+1) % len(v["inbox"])
    sim.stop_wait = .025
    sim.run("Collect", v["generation"])
    assert not v["workAttach"] and not v["refreshing"] and v["nextOut"] == v["nextIn"]
    shell_ok(sim)
    check_orb(sim)


def check_orb(sim):
    v = sim.state
    assert v["orb"].balanced()
    sim.check_lock(v["orb"])
    pivot, orb = v["pivotRoot"], v["orb"]
    assert not pivot.disabled and not pivot.deleted and pivot.form == PIVOT
    assert pivot.origin == orb.spawn[0] and pivot.angle == orb.spawn[1] == (0., 0., 0.)
    assert pivot.spawn == (pivot.origin, pivot.angle, pivot.scales[0])
    assert pivot.scales == [f32(v["pivotRadius"]/64.)]
    assert not orb.halts and len([r for r in sim.scene if r.form == PIVOT]) == 1
    _, form, visible_base = next(s for s in reversed(SKINS) if v["diameter"] >= s[0])
    layer = v["skinLayer"]
    base = BASE_RADII[orb.form]
    assert len(v["radOffset"]) == 21 and v["radOffset"][20] == 0.
    assert form == v["style"],(form,v["style"],v["diameter"],v["grade"])
    if layer:
        assert layer.form == form and layer.parent is orb and layer.source is pivot
        assert orb.form == 0x823 and base == 64. and pile.FIRST <= form < pile.FIRST+len(pile.GATES)
        assert layer.scales == [layer.attach_scale]
        visible_radius = visible_base*layer.attach_scale*orb.scales[-1]/orb.spawn[2]
        assert math.isclose(visible_radius, v["radius"], rel_tol=1.e-6)
    else:
        assert orb.form == form
    assert math.isclose(orb.spawn[2]*base, v["pivotRadius"], rel_tol=1e-6)
    scale = v["orb"].scales[-1]
    actual = base * scale
    assert math.isclose(actual, v["radius"], rel_tol=1e-6), (form, actual, v["radius"], scale)
    assert math.isclose(actual*2/69.99125, course_diameter(v["diameter"]), rel_tol=1e-6)
    return scale


def pin_name(profile, slot):
    return f"SRPin{profile}_{slot}" if profile else f"SRPin{slot}"


def socket_nodes(model):
    """Return only connected sockets. String table entries can be orphaned."""
    root = model.b[0]
    count, = struct.unpack_from("<I", root, 72)
    children = struct.unpack_from(f"<{count}I", root, 76)
    assert count == len(set(children)) == 162
    assert children[0] == model.types.index("BSTriShape")
    assert struct.unpack_from("<f", root, 64)[0] == 1.
    result = {}
    for k in children[1:]:
        node = model.b[k]
        name = model.str[struct.unpack_from("<I", node)[0]]
        assert model.types[k] == "NiNode" and name not in result
        result[name] = node
    # Local origin, identity rotation and unit scale keep the first native
    # child at the center regardless of the visible model's base radius.
    center = result.pop(ORIGIN)
    assert struct.unpack_from("<3f9ff", center, 16) == (0,0,0, 1,0,0, 0,1,0, 0,0,1, 1)
    assert set(result) == {pin_name(i,j) for i in range(8) for j in range(20)}
    return result


def pivot_geometry(carrier):
    """A hidden carrier with the same connected frame as the 64-unit mesh."""
    pivot_id = 0x01000000 | PIVOT
    assert DISPLAY[pivot_id] == r"ScrapRoll\Pivot.nif" and not DRIVERS[pivot_id]
    for key, style in (("pivot", PIVOT), ("shell_823", 0x823)):
        FILES[key] = ARCADE / "Meshes" / DISPLAY[0x01000000 | style].replace("\\", "/")
        RAW[key] = FILES[key].read_bytes()
    pivot = Nif(RAW["pivot"])
    assert pivot.types[0] == "NiNode" and not any("bhk" in k.lower() for k in pivot.types)
    assert pivot.types.count("BSTriShape") == 1
    shape = pivot.b[pivot.types.index("BSTriShape")]
    assert shape == carrier.b[carrier.types.index("BSTriShape")]
    assert struct.unpack_from("<I", shape, 108)[0] == 8
    actual = socket_nodes(pivot)
    reference = socket_nodes(Nif(RAW["shell_823"]))
    assert all(node[16:68] == reference[name][16:68] for name, node in actual.items())
    return len(actual)


def pivot_failures(sim):
    """Exercise initial and replacement failures while retaining any old shell."""
    v = sim.state
    reasons = ("SpawnOrb", "SpawnPivot", "Is3DLoaded", "PivotUnloaded", "MissingPin",
               "SpawnLock", "LockUnloaded", "AbortLock")
    fields = ("orb", "drive", "pivotRoot", "pivotRadius", "originLock")
    for previous in (False, True):
        sim.reset(6, orb=previous)
        if previous:
            consume(sim, INDEX["Wrench02"])
            sim.stop_wait = None
        else:
            sim.run("FitGrip")
            sim.run("AnchorView")
        before = sim.scene.copy()
        old = tuple(v[k] for k in fields)
        for reason in reasons:
            sim.invalid = {reason}
            assert not sim.run("BuildOrb"), reason
            assert v["abort"] == (reason == "AbortLock")
            v["abort"] = False
            assert old == tuple(v[k] for k in fields)
            assert sim.scene == before and not any(r.disabled or r.deleted for r in before)
            if previous:
                assert v["drive"].state["enabled"] and not v["drive"].halts
            effects_ok(sim)
        sim.invalid = {"DelayLock"}
        # A worker generation change during 3D load must cancel the candidate
        # without replacing the active sphere. A simple delay must still work.
        sim.stop_wait = .025
        assert not sim.run("BuildOrb") and old == tuple(v[k] for k in fields)
        assert sim.scene == before
        sim.stop_wait = None
        assert sim.run("BuildOrb") and sim.lock_checks > 2
        sim.invalid.clear()
        check_orb(sim)
        assert all(r.deleted for r in before)
        sim.run("ClearField", True)
        assert not sim.scene and not sim.effects and v["originLock"] is None
    return 2*(len(reasons)+1)


def test_projection():
    sim = Sim()
    v = sim.state
    assert v["displayEffects"] == 0x862 and v["pinCarrier"] == PIN
    assert len(EFFECTS) == len(CAT) and set(EFFECTS) == set(EFFECT_ART)
    assert set(EFFECT_ART.values()) == set(ART_PATH)
    assert DISPLAY[0x01000000 | PIN] == r"ScrapRoll\Pin.nif"
    FILES["carrier"] = ARCADE / "Meshes/ScrapRoll/Pin.nif"
    RAW["carrier"] = FILES["carrier"].read_bytes()
    carrier = Nif(RAW["carrier"])
    assert carrier.types[0] == "NiNode" and not any("bhk" in k.lower() for k in carrier.types)
    assert carrier.types.count("BSTriShape") == 1
    triangles = struct.unpack_from("<I", carrier.b[1], 108)[0]
    assert triangles == 8
    sockets = pivot_geometry(carrier)
    assert "Seat" not in DRIVE.functions
    projected = 0
    for i, (model, fx, row) in enumerate(zip(MODELS, EFFECTS, CAT, strict=True)):
        assert fx == 0x01000D00 + i and EFFECT_ART[fx] == 0x01000C00 + i, i
        assert ART_PATH[EFFECT_ART[fx]].lower() == row["path"].lower(), i
        uses_effect = row["kind"] != "ART"
        assert uses_effect == (row["model"] >= 0x900), i
        assert sim.run("Projection", i, model) == (fx if uses_effect else None), i
        # The single ESP can occupy either a positive or a signed high slot.
        for slot in (7, 19, 0x7F, 0x80, 0xAF, 0xFD):
            signed_id = struct.unpack("<i", struct.pack("<I", slot << 24 | (model & 0xFFFFFF)))[0]
            assert sim.run("Projection", i, signed_id) == (fx if uses_effect else None), (i, slot)
        projected += uses_effect

    # Saturate both pools with stock art. Multiple references with the same
    # effect must stop independently, including during a cell transition.
    sim.reset(6, orb=True)
    fixed = v["pivotRoot"]
    lock = v["originLock"]
    assert not v["orb"].placements and not v["orb"].children and not sim.effects
    effects_ok(sim)
    start_radius = v["pivotRadius"]
    visible_start = v["radius"]
    assert start_radius == 48. > visible_start
    for _ in range(20):
        # Advance the reported motion sample independently of the parent frame.
        v["rx"] += 13.
        v["ry"] -= 7.
        v["pathSample"][6] += 23.
        consume(sim, INDEX["Wrench02"])
        assert v["pivotRoot"] is fixed and v["originLock"] is lock and v["pivotRadius"] == start_radius
        assert v["orb"].state["enabled"] and v["orb"].halts == 0
    for slot in range(16):
        v["scheduled"] = 0
        assert sim.run("SpawnProp", slot)
    shell_ok(sim)
    peak = v["activeEffects"]
    assert peak == 36
    assert len(sim.scene) == peak+3 and sum(r.form == PIN for r in sim.scene) == peak+1
    assert v["orb"].attached == 20 and v["radius"] > visible_start
    assert all(ref.attach_scale < ref.mount_size*(start_radius/visible_start) for ref in v["pieces"])
    old = v["pieces"] + v["props"]
    kept = v["kept"][:]
    sim.run("ClearField", False)
    effects_ok(sim)
    assert lock.deleted and fixed.deleted and all(child.deleted for child in old) and not sim.effects
    assert v["kept"] == kept and sim.run("BuildOrb")
    assert v["pivotRoot"] is not fixed and v["originLock"] is not lock
    assert v["pivotRadius"] == max(48., v["radius"])
    assert all(math.isclose(ref.attach_scale*v["radius"]/v["pivotRadius"], ref.mount_size, rel_tol=2.e-7)
               for ref in v["pieces"])
    assert v["orb"].angle[0] == v["pathSample"][6] and v["pivotRoot"].angle == (0., 0., 0.)
    shell_ok(sim)
    assert v["activeEffects"] == 20 and v["kept"] == kept
    sim.run("ClearField", True)
    effects_ok(sim)
    assert not sim.effects and sim.plays == sim.stops == peak + 20

    # Retire one distant prop while its neighbours still use the same effect.
    sim.reset(0, orb=True)
    sim.run("Seed", 16)
    v["yard"] = True
    stale = v["props"][2]
    v["fx"][2], v["fy"][2] = v["rx"] - 10000., v["ry"]
    sim.stop_wait = .12
    sim.run("Populate", v["generation"])
    assert stale.deleted and v["props"][2] is None and v["courseCount"] == 15
    assert v["activeEffects"] == 15 and sim.stops == 1
    assert sim.run("SpawnProp", 2) and v["activeEffects"] == 16
    shell_ok(sim)

    # A missing 3D node cannot leave a carrier or a running effect behind.
    sim.reset(0, orb=True)
    sim.invalid = {"Is3DLoaded"}
    assert not sim.run("SpawnProp", 0)
    failed_prop = sim.last_created
    assert failed_prop.form == PIN and failed_prop.deleted and not v["courseCount"]
    sim.run("AttachItem", INDEX["Lighter"])
    assert sim.last_created is not failed_prop and sim.last_created.deleted
    assert v["fxFailed"] == 2 and v["lost"] == 1 and not sim.plays
    assert v["orb"].attached == v["orb"].retired == 1 and v["orb"].balanced()
    assert not v["shellCount"] and v["sunk"] == 1 and v["kept"][0] == -1
    assert not v["lever"][0] and not v["sizeOnPin"][0] and not v["pieces"][0]
    effects_ok(sim)
    sim.run("ClearField", True)
    sim.invalid.clear()
    sim.reset(0, orb=True)
    sim.invalid = {"PlaceAtNode"}
    sim.run("AttachItem", INDEX["Lighter"])
    assert v["lost"] == 1 and v["orb"].balanced() and v["orb"].placements == 1
    assert v["orb"].failed == 1 and not v["orb"].children
    assert v["shellCount"] == 0 and v["sunk"] == 1 and v["kept"][0] == -1
    assert not v["lever"][0] and not v["sizeOnPin"][0] and not v["pieces"][0]
    effects_ok(sim)
    sim.invalid.clear()
    sim.run("AttachItem", INDEX["Lighter"])
    assert v["kept"][0] == INDEX["Lighter"] and v["orb"].attached == 1
    effects_ok(sim)
    sim.run("ClearField", True)
    sim.reset(0, orb=True)
    v["phase"] = 5
    sim.run("AttachItem", INDEX["Lighter"])
    assert v["pieces"][0] and v["orb"].balanced() and v["orb"].placements == 1
    assert v["orb"].attached == 1 and v["pieces"][0].source is v["pivotRoot"]
    sim.run("ClearField", True)

    # Two synthetic retained fractions straddle the minimum scale. Clamping
    # must affect only the rendering sample, never the stored contact length.
    wrench = INDEX["Wrench02"]
    for fraction in (.005, .025):
        sim.reset(6, orb=True)
        sim.run("ScoreItem", wrench)
        v["kept"][0], v["shellCount"], v["sizeOnPin"][0] = wrench, 1, f32(fraction)
        sim.run("Mount", 0, wrench)
        child = v["pieces"][0]
        assert child.mount_size == f32(fraction)
        assert (child.attach_scale == f32(.01)) == (fraction < .01)
        shell_ok(sim)
        sim.run("ClearField", True)
    failures = pivot_failures(sim)
    return {"carrier_triangles": triangles, "max_carrier_triangles": triangles*(peak+2),
            "pivot_sockets": sockets, "failed_builds_cleaned": failures,
            "first_child_before_motion": True, "scale_corrected_before_attach": True,
            "minimum_attachment_scale": .01,
            "rfct_to_arto": len(EFFECTS), "projected": projected, "direct": len(CAT)-projected,
            "peak_active": peak, "stopped_before_delete": True, "restored_after_travel": 20,
            "offscreen_slot_reused": True, "unloaded_carriers_discarded": 2,
            "failed_mount_released": True, "fixed_pivot_during_growth": True,
            "no_movement_pause_on_attachment": True}


def test_shells():
    """Check the live ACTI models against the assumptions of the running script."""
    sim = Sim()
    axes = [(0, 0, 1), (0, 0, 1), (0, 1, 0), (0, -1, 0), (-1, 0, 0),
            (0, -.695, -.719), (0, 0, 1), (0, 0, 1)]
    directions = list(zip(*(sim.execute(DATA, "Socket"+axis, []) for axis in "XYZ"), strict=True))
    assert len(directions) == 20 and len(set(directions)) == 20
    assert all(math.isclose(math.hypot(*point), 1., abs_tol=1e-6) for point in directions)
    pivots = sim.execute(DATA, "Pivot", [])
    limits = sim.execute(DATA, "Limits", [])
    assert len(axes) == len(pivots) == len(limits)
    assert all(0 < x <= 1 for x in pivots + limits)
    plain_uv = None
    summary = []
    # Include the smaller stationary beacon in the material and mesh checks.
    for n, (threshold, style, base) in enumerate([(None, 0x810, 16.), SKINS[0], (None,0x813,64.), (None,0x814,64.), (None,0x815,128.)]):
        form = 0x01000000 | style
        assert b"ScrapRollDrive" in DRIVERS[form], (hex(style), "missing driver")
        source = (ARCADE / "Meshes" / DISPLAY[form].replace("\\", "/")).resolve()
        assert source.is_relative_to((ARCADE / "Meshes").resolve())
        key = f"shell_{style:03X}"
        FILES[key] = source
        RAW[key] = source.read_bytes()
        model = Nif(RAW[key])
        assert model.types[0] == "NiNode" and model.types.count("BSTriShape") == 1
        shape = model.b[model.types.index("BSTriShape")]
        root_scale = struct.unpack_from("<f", model.b[0], 64)[0]
        shape_scale = struct.unpack_from("<f", shape, 64)[0]
        offset = struct.calcsize("<IIiI3f9ffi4f3iQ")
        triangles, vertices, length = struct.unpack_from("<IHI", shape, offset)
        assert vertices and triangles and length == 28*vertices + 6*triangles
        assert len(shape) == offset + 10 + length
        uv = set()
        for i in range(vertices):
            start = offset + 10 + i*28
            radius = math.hypot(*struct.unpack_from("<3f", shape, start))*shape_scale*root_scale
            assert math.isclose(radius, base, abs_tol=.0001), (form, i, radius, base)
            uv.add(shape[start+16:start+20])
        materials = [s for s in model.str if s.lower().endswith(".bgsm")]
        assert len(materials) == 1
        material = Path(materials[0].replace("\\", "/")).stem
        if n < 2:
            assert material == "Orange" and len(uv) == 1
            if n == 0:
                plain_uv = uv
            assert uv == plain_uv
        else:
            assert material == ("Salvage", "Furniture", "District")[n-2] and len(uv) > 1
        pins = socket_nodes(model)
        assert len(pins) == len(axes)*20
        # The displayed object and the Papyrus ground-support calculation
        # must use the same world direction for every mount and every socket.
        for mount, axis in enumerate(axes):
            unit = [a/math.hypot(*axis) for a in axis]
            for slot, direction in enumerate(directions):
                tag = pin_name(mount, slot)
                node = pins[tag]
                point = [x*root_scale/base for x in struct.unpack_from("<3f", node, 16)]
                assert math.dist(point, [x*pivots[mount] for x in direction]) < .00001, (style, tag)
                rows = [struct.unpack_from("<3f", node, 28+12*j) for j in range(3)]
                forward = [sum(a*b for a, b in zip(row, unit)) for row in rows]
                assert math.dist(forward, direction) < .00001, (style, tag, direction, forward)
        summary.append({"from_m": threshold, "form": hex(style), "mesh": source.name,
                        "material": material, "uv_samples": len(uv), "native_radius": base,
                        "mounts": len(pins)})
    covers=json.loads((ROOT/'qa/shells.json').read_text('utf8'))
    assert len(covers)==len(SKINS)-1
    for index, row in enumerate(covers):
        form=0x01000000+row["form"]
        assert not DRIVERS[form] and row["form"]==SKINS[index+1][1]
        source=ARCADE/"Meshes"/DISPLAY[form].replace("\\","/")
        assert source.stem==pile.label(index)
        from hashlib import sha256
        assert sha256(source.read_bytes()).hexdigest()==row["sha256"]
        assert row["exposed_tips"]>=pile.OBJECTS*.96 and row["max_scale_step_error"]<.11
        assert row["from_m"]==SKINS[index+1][0]
    return summary


def test_growth():
    sim = Sim()
    v = sim.state
    finish = GATES[-1]*1.035
    for t, q in enumerate(QUOTA):
        sim.reset(t)
        for n in range(q):
            before = v["diameter"]
            sim.run("ScoreItem", v["boundaries"][t])
            assert v["grade"] == min(t + int(n == q-1), FINAL), (t, n, v["diameter"])
            assert before < v["diameter"] and 0 <= v["progress"] <= 1
            assert math.isclose(v["radius"], course_diameter(v["diameter"])*34.995625, rel_tol=3.e-7)
            assert sim.run("MapScale") == map_scale(v)
            assert math.isfinite(v["armReach"]) and v["armReach"] > 0
        expected = GATES[t+1] if t < FINAL else finish
        assert math.isclose(v["diameter"], expected, rel_tol=1.e-6, abs_tol=5e-6)
        assert v["won"] == (t == FINAL)
    for n, (gate, new, _) in enumerate(SKINS[1:]):
        v["diameter"] = f32(gate-.01)
        assert sim.run("MaterialId") == SKINS[n][1]
        v["diameter"] = f32(gate)
        assert sim.run("MaterialId") == new
    for t in range(len(GATES)):
        sim.reset(t, orb=True)
        assert bool(v["skinLayer"]) == (v["diameter"]>=pile.GATES[0])
        assert v["pivotRadius"] == max(48., v["radius"])
        assert v["orb"].origin == (v["rx"], v["ry"], v["rz"])
        check_orb(sim)

    sim.reset(0, orb=True)
    v["nextIn"] = v["nextOut"] = 0
    changes = [v["style"]]
    reached = []
    for t, q in enumerate(QUOTA):
        v["mapLevel"] = sim.run("ScaleMap", v["diameter"])
        for _ in range(q):
            assert v["grade"] == t and not v["won"]
            old, old_pivot, layer = v["orb"], v["pivotRoot"], v["skinLayer"]
            consume(sim, v["boundaries"][t])
            if changes[-1] != v["style"]:
                changes.append(v["style"])
            assert old is v["orb"] and not old.deleted and not old.disabled
            assert old_pivot is v["pivotRoot"] and not old_pivot.deleted
            if layer is not v["skinLayer"]:
                assert v["skinLayer"] and (not layer or layer.deleted)
        reached.append(v["collected"])
    assert changes == sorted(set(changes)) and changes[0]==0x823 and changes[-1]==SKINS[-1][1]
    assert len(changes)>=len(SKINS)-3, changes
    assert v["collected"] == sum(QUOTA) == v["updates"] and not v["wrong"]
    assert v["won"] and v["finishQueued"] and v["info"] == "Boston collected!"
    assert INDEX["BostonLand"] in v["kept"] and math.isclose(v["diameter"], finish, rel_tol=2.e-6)
    return {"start_m": GATES[0], "same_tier_pickups": reached, "boston_gate_m": GATES[-1],
            "boston_m": round(v["diameter"], 2), "course_m": round(v["radius"]/34.995625, 3),
            "skins": [{"from_m": threshold, "model": hex(style), "base_radius": native}
                      for threshold, style, native in SKINS],
            "attached": v["shellCount"], "absorbed": v["sunk"]}


def test_map_scale():
    """Keep score gates independent of the bounded visual and contact radius."""
    sim = Sim()
    v = sim.state
    prior = 0.
    sizes = sorted(set(GATES) | {11.999, 12.001, 13., 649.99, 25000., 28119.99, 29104.2, 1.e6})
    for size in sizes:
        actual = sim.run("CourseDiameter", size)
        # At city scale the last logical centimetre can round to the same
        # physical float. Only the uncompressed size may unlock Boston.
        assert prior <= actual < 17. and math.isclose(actual, course_diameter(size), rel_tol=2.e-7)
        if size <= 12.:
            assert actual == f32(size)
        prior = actual

    # A 13 m giant is still in the first map tier. Even a stale grade alone
    # must not grant the city while its diameter requirement is unmet.
    boston = INDEX["BostonLand"]
    for grade, d in ((17,13.), (FINAL,13.), (FINAL,28119.99)):
        sim.reset(grade)
        v.update(diameter=f32(d), volume=f32(d**3))
        sim.run("ScoreItem", boston)
        assert not v["won"] and v["wrong"] == 1 and not v["collected"] and v["diameter"] == f32(d)
        if grade == 17:
            sim.run("ScoreItem", INDEX["Truck_Cheap01"])
            assert v["collected"] == 1 and v["diameter"] > d and not v["won"]
    sim.reset(28, orb=True)
    consume(sim, INDEX["Skyline"])
    assert not v["won"] and not v["finishQueued"]

    # Two city contacts can already be queued when a timed run reaches the
    # final tier. Score and mount only the first, then continue with other art.
    sim.reset(FINAL, timed=True, orb=True)
    v["inbox"][:2] = [boston, boston]
    v["nextIn"] = 2
    sim.stop_wait = .025
    sim.run("Collect", v["generation"])
    assert v["nextOut"] == 2 and v["won"] and not v["finishQueued"] and not v["wrong"]
    assert v["kept"].count(boston) == v["collected"] == v["orb"].attached == 1
    shell_ok(sim)
    for tick in range(28):
        v["scheduled"] = tick
        assert sim.run("NextItem") != boston
    consume(sim, INDEX["MetroCore"])
    assert v["collected"] == 2 and v["won"] and not v["finishQueued"]
    return {"course_samples": len(sizes), "course_limit_m": 17., "giant_13m_cannot_win": True,
            "skyline_is_not_boston": True, "queued_cities": 2, "cities_scored": 1}


def check_city_pose(tile, heading):
    # Independently apply native Rx(-x) Ry(-y) Rz(-z) to each local axis.
    x,y,z = (math.radians(-a) for a in tile.angle)
    def world(i,j,k):
        i,j = i*math.cos(z)-j*math.sin(z),i*math.sin(z)+j*math.cos(z)
        i,k = i*math.cos(y)+k*math.sin(y),k*math.cos(y)-i*math.sin(y)
        return i,j*math.cos(x)-k*math.sin(x),j*math.sin(x)+k*math.cos(x)
    h = math.radians(heading)
    si,co = math.sin(h),math.cos(h)
    tilt = math.radians(48.)
    up,fwd = math.sin(tilt),math.cos(tilt)
    assert math.dist(world(1,0,0),(co,-si,0.)) < .00001, (heading,tile.angle)
    assert math.dist(world(0,1,0),(si*fwd,co*fwd,up)) < .00001
    assert math.dist(world(0,0,1),(-si*up,-co*up,fwd)) < .00001
    row = CAT[INDEX["BostonLand"]]
    box = row["box"]
    lowest = min(world(x1,y1,z1)[2] for x1 in box[::3] for y1 in box[1::3] for z1 in box[2::3])
    assert .27*row["span"]+lowest>0., (heading,lowest)


def test_city_approach():
    """The last objective replaces stale traffic. U-turns, re-entry and duplicate sweeps are safe."""
    sim = Sim()
    sim.reset(FINAL-1, orb=True)
    v = sim.state
    v.update(yard=True,stepX=0.,stepY=1.,yaw=0.)
    sim.run("Seed", 8)
    assert v["courseCount"]==5
    old = [p for p in v["props"] if p]
    n=0
    orig=old[0]
    before=v["reach"][n]
    v.update(diameter=24000., radius=f32(34.995625*course_diameter(24000.)))
    factor=sim.run("MapScale")
    sim.run("RefreshScale",n,factor,v["generation"])
    assert v["courseCount"]==5 and v["props"][0] is orig and orig.scales[-1]<orig.scales[0]
    assert v["fieldScale"][0]==factor and v["reach"][n]<before
    v.update(grade=FINAL,diameter=f32(GATES[-1]),volume=f32(GATES[-1]**3),
             radius=f32(34.995625*course_diameter(GATES[-1])))
    boston=INDEX["BostonLand"]
    def only_city():
        assert v["courseCount"]==sum(x is not None for x in v["props"])==1
        j=next(i for i,x in enumerate(v["props"]) if x)
        assert v["objects"][j]==boston
        check_city_pose(v["props"][j],0.)
        assert (v["fx"][j], v["fy"][j]) == (-4372.,5543.)
        return v["props"][j]
    sim.run("PrepareFinal",v["generation"])
    a=only_city()
    assert all(p.deleted for p in old)
    sim.run("PrepareFinal",v["generation"])
    assert a is only_city()
    v.update(stepY=-1.,yaw=180.)
    sim.run("PrepareFinal",v["generation"])
    b=only_city()
    assert b is a and not a.deleted
    sim.run("ClearField",False)
    v.update(nextSpawn=0)
    sim.run("Seed",8)
    c=only_city()
    assert b.deleted and c is not b
    for heading in range(360):
        sim.run("FaceCity", c, float(heading))
        check_city_pose(c, heading)
    sim.run("FaceCity", c, 180.)
    # Cross the footprint in one sweep. No respawn while the contact is queued.
    j=v["props"].index(c)
    v.update(pathSample=[v["fx"][j],v["fy"][j],v["radius"]+.6,0.,-1.,180.,0.,1.,0.]+[0.]*18)
    sim.stop_wait=.033
    sim.run("ScanField",v["generation"])
    assert c.deleted and v["cityQueued"] and v["courseCount"]==0 and v["nextIn"]==1
    sim.run("PrepareFinal",v["generation"])
    assert v["courseCount"]==0
    sim.run("ClearField",False)
    v.update(nextSpawn=0)
    sim.run("Seed",8)
    assert not v["courseCount"]
    sim.run("ClearField",True)
    assert not v["cityQueued"]
    sim.reset(FINAL,orb=True)
    assert CAT[boston]["mount"]==7
    # In local space the camera-facing direction changes as the ball rotates.
    for heading in (0,53,90,180,276):
        u=math.sin(math.radians(heading))
        y=math.cos(math.radians(heading))
        v.update(stepX=u,stepY=y)
        for axis in (1,2,3):
            for angle in (0,38,91,173,239,321):
                co,si=math.cos(math.radians(angle)),math.sin(math.radians(angle))
                rot=[math.cos(math.radians(angle/2)),0.,0.,0.]
                rot[axis]=math.sin(math.radians(angle/2))
                v["pathSample"][18:22]=rot
                slot=sim.run("CitySlot")
                d=[v["sockets"+k][slot] for k in "XYZ"]
                q=axis%3
                r=(axis+1)%3
                d[q],d[r]=co*d[q]-si*d[r],si*d[q]+co*d[r]
                assert -.82*(d[0]*u+d[1]*y)+.57*d[2] > .79
    consume(sim,boston)
    assert v["won"] and v["kept"].count(boston)==1
    sim.run("ClearField", True)
    assert not sim.scene and not sim.effects
    return {"previous_props":len(old),"approach_targets":1,"camera_orientations":90,"upright_city_headings":360,
            "turn_recovery":True,"loaded_target":True,"duplicate_prevented":True,"scale_refresh":True}


def test_map_contacts():
    """A fixed number of side plots can be picked up with a single swept contact."""
    sim = Sim()
    v = sim.state
    portals = [(24.,1), (650.,2), (16000.,3)]
    for size, level in portals:
        assert sim.run("ScaleMap", f32(size-.01)) == level-1
        assert sim.run("ScaleMap", f32(size)) == level
    contacts = 0
    for grade in range(18,29):
        for slot in (0,1,2):
            sim.reset(grade,orb=True)
            v.update(yard=True, stepX=0., stepY=1., yaw=0., blockSlot=0, nextSpawn=0, courseCount=0)
            sim.run("Seed",8)
            assert len(v["props"])==16 and v["courseCount"]==12 and v["blockSlot"]==0
            assert len(set(zip(v["fx"][:12],v["fy"][:12])))==12
            assert all(v["fy"][j]==v["fy"][j-j%3] for j in range(12))
            assert all((v["fx"][j+1]<v["rx"]-2*v["radius"] and v["fx"][j+2]>v["rx"]+2*v["radius"])
                       for j in range(0,12,3))
            assert all(v["fz"][j]==13. for j in range(12))
            target=v["props"][slot]
            assert v["objects"][slot]!=INDEX["BostonLand"]
            v.update(pathSample=[v["fx"][slot],v["fy"][slot],v["radius"]+.6,0.,1.,0.,0.,1.,0.]+[0.]*18)
            sim.stop_wait=.033
            sim.run("ScanField",v["generation"])
            assert target.deleted and not v["props"][slot]
            assert v["courseCount"]==11 and v["nextIn"]==1 and v["inbox"][0]==v["objects"][slot]
            assert v["acceptedHits"]==1
            contacts+=1
    # Leaving Earth prevents Boston collection until the player returns.
    sim.reset(FINAL,orb=True)
    v.update(yard=False,mapLevel=0)
    boston=INDEX["BostonLand"]
    assert sim.run("NextItem")!=boston and not sim.run("Grow",boston) and not v["won"]
    assert sim.run("RouteNote").strip()=="F8  Resume map"
    v.update(yard=True,mapLevel=3,stepX=0.,stepY=1.)
    for x,y,expected in ((-4372.,0.,"Straight ahead"),(-4372.,6000.,"Turn back"),
                         (-6000.,0.,"Turn right"),(-2000.,0.,"Turn left")):
        v.update(rx=x,ry=y)
        assert sim.run("RouteNote").strip()==expected
    assert sim.run("NextItem")==boston and sim.run("Grow",boston) and v["won"]
    return {"portals":len(portals),"sweeps":contacts,"rows":4,"slots":16,"fixed_boston":True}


def test_skin_layers():
    """Swap a single independent visual layer and keep every live socket."""
    sim=Sim()
    v=sim.state
    sim.reset(18,orb=True)
    for _ in range(20):
        consume(sim, v["boundaries"][17])
    assert v["skinLayer"] and v["shellCount"]==20
    main=(v["orb"],v["pivotRoot"],v["originLock"])
    attached=v["pieces"].copy()
    for gate,next_model,_ in SKINS[1:]:
        if gate<=v["diameter"]:
            continue
        before=sim.scene.copy()
        layer=v["skinLayer"]
        sim.stop_wait=None
        for reason in ("SpawnLayer","LayerUnloaded"):
            sim.invalid={reason}
            assert not sim.run("ChangeSkin",next_model)
            assert sim.scene==before and v["skinLayer"] is layer and not layer.deleted
        sim.invalid.clear()
        v["diameter"]=f32(gate)
        v["radius"]=f32(34.995625*course_diameter(v["diameter"]))
        sim.method(v["orb"],"SetScale",[f32(v["radius"]/64.)])
        assert sim.run("ChangeSkin",next_model)
        assert layer.deleted and len(sim.scene)==len(before)
        assert main==(v["orb"],v["pivotRoot"],v["originLock"])
        assert v["pieces"]==attached and all(not item.deleted for item in attached)
        assert v["radOffset"][20]==0. and v["style"]==next_model
        check_orb(sim)
    sim.run("ClearField",False)
    assert not sim.scene and not v["skinLayer"]
    v["radius"]=f32(34.995625*course_diameter(v["diameter"]))
    assert sim.run("BuildOrb") and v["skinLayer"]
    check_orb(sim)
    shell_ok(sim)
    sim.run("ClearField",True)
    assert not sim.scene
    return {"slots":20,"unaffected_children":20,"kept_previous_on_failure":True,
            "unloaded_layer_discarded":True,"single_shell_after_travel":True}


def test_district_retention():
    """A skin change should not strip every miniature at a wide tier boundary."""
    sim = Sim()
    v = sim.state
    transitions = {}
    clearances = {}
    for t in range(16, FINAL):
        sim.reset(t, orb=True)
        first = v["boundaries"][t]
        last = v["boundaries"][t+1]
        for iid in range(first, last):
            v["diameter"] = f32(GATES[t+1]*1.08)
            assert sim.run("BurialStep", iid) == 0, (t, iid)
            arm = sim.run("MountType", iid)
            tip = sim.run("ItemTip", iid) / (34.995625*v["diameter"])
            # Test a late pickup using its actual support profile. A retained
            # horizontal model on a rod mount could be entirely buried.
            exposed = min(v["pivots"][arm]+tip-1.02, v["limits"][arm]-.02)
            assert exposed > .09, (CAT[iid]["edid"], arm, exposed)
            clearances[CAT[iid]["edid"]] = round(exposed, 4)
        sim.reset(t, orb=True)
        for n in range(QUOTA[t]):
            consume(sim, first+(n % (last-first)))
        assert v["grade"] == t+1
        ids = v["kept"][:]
        sim.stop_wait = .15
        for _ in range(22):
            sim.run("Surface", v["generation"])
        assert v["kept"] == ids and 0 < v["shellCount"] <= 20
        assert v["shellCount"] == QUOTA[t] and not any(v["burial"])
        for slot, iid in enumerate(ids):
            if iid < 0:
                continue
            assert v["pieces"][slot] and not v["pieces"][slot].deleted
            if CAT[iid]["name"]<0 and CAT[iid]["mount"]==7:
                assert v["radOffset"][slot] == 1.0
        transitions[str(t+1)] = v["shellCount"]
        shell_ok(sim)
    for tag in ("RowHouses", "CityBlock", "OldTown", "MetroCore", "BostonLand"):
        assert CAT[INDEX[tag]]["mount"] == 7
    return {"remaining_at_next_tier": transitions, "full_size_through": 1.08,
            "minimum_radial_clearance": clearances}


def test_same_model_batches():
    """Mounted duplicates should leave in waves even if all share one size."""
    sim = Sim()
    v = sim.state
    low, steps = {}, {}
    largest_drop = 0
    for tier in range(16, FINAL-1):
        sim.reset(tier, orb=True)
        iid = v["boundaries"][tier]
        new = v["boundaries"][tier+1]
        for _ in range(QUOTA[tier]):
            consume(sim, iid)
        assert v["grade"]==tier+1
        last = v["shellCount"]
        sizes = [last]
        left = [v["kept"].count(iid)]
        for _ in range(QUOTA[tier+1]):
            consume(sim,new)
            sim.stop_wait = .15
            for tick in range(21):
                stamp = v["sunk"],v["reduced"]
                sim.run("Surface",v["generation"])
                if stamp == (v["sunk"],v["reduced"]):break
            shell_ok(sim)
            sizes.append(v["shellCount"])
            left.append(v["kept"].count(iid))
            largest_drop = max(largest_drop,last-sizes[-1])
            last=sizes[-1]
            assert all(0<=n<=20 for n in sizes)
        assert v["grade"]==tier+2
        assert min(sizes)>=8,(tier,sizes,left)
        low[tier]=min(sizes)
        if tier in (17,18,19): steps[tier]=dict(shell=sizes,previous=left)
    # Check all shapes, including the long peninsula and the tower.
    # Each of 11 distinct tickets must retire separately even when the
    # shape already had a late floor. No cutoff may precede its old lifetime.
    distinct = {}
    for tier in range(16, FINAL-1):
        sim.reset(tier, orb=True)
        a,b,c = GATES[tier:tier+3]
        span=c-b
        for iid in range(v["boundaries"][tier],v["boundaries"][tier+1]):
            bias=sim.run("Longness",iid)
            base=max(a*(1.79+1.55*bias), b*(1.36+.34*bias))
            first=max(base,b+span*(.56+.19*bias))
            for step in range(12):
                v["diameter"]=f32(first+span*.055*(step-.5))
                marks=[sim.run("WearStep",iid,n) for n in range(1,12)]
                assert marks.count(3)==step,(tier,iid,step,marks)
                assert first+span*.55 < 1.18*c
            distinct[CAT[iid]["edid"]]=11
    ids = (INDEX["Truck_Cheap01"],INDEX["RowHouses"],INDEX["CityBlock"])
    for tier,iid in enumerate(ids,17):
        sim.reset(tier,orb=True)
        v["diameter"]=f32(GATES[tier+1]+.65*(GATES[tier+2]-GATES[tier+1]))
        marks=[sim.run("WearStep",iid,n) for n in range(1,12)]
        assert set(marks)=={0,1,2,3},(tier,marks)
        assert marks==[sim.run("WearStep",iid,n+11) for n in range(1,12)]
        assert sim.run("BurialStep",iid)==sim.run("WearStep",iid,-1)
    assert steps[17]["shell"][4]>=14 and steps[17]["previous"][4]>=10,steps[17]
    assert largest_drop<=5,(largest_drop,steps)
    return {"minimum_shell_by_tier":low,"sample_counts":steps,"largest_drop":largest_drop,
            "distinct_deadlines":distinct}


def test_retention():
    sim = Sim()
    v = sim.state
    wrench, tray = INDEX["Wrench02"], INDEX["CafeteriaTray"]
    bowl, tiny = INDEX["Bowl_03_Glass"], INDEX["Lighter"]
    assert sim.run("SpanOf", wrench) == sim.run("SpanOf", tray) == 36.
    assert sim.run("Longness", wrench) > sim.run("Longness", tray)
    assert sim.run("Importance", wrench) > sim.run("Importance", tray)
    sim.reset(6, orb=True)
    for item in [wrench, tray]*10:
        consume(sim, item)
    before = (v["kept"][:], v["age"][:], v["pieces"][:])
    for item in [tiny]*48 + [bowl]*25:
        # Also test small objects that are still eligible for display.
        assert sim.run("Retired", item) == (item == tiny)
        assert sim.run("PickSlot", item) == -1
        consume(sim, item)
    assert before == (v["kept"], v["age"], v["pieces"])
    assert v["shellCount"] == 20 and v["sunk"] == 73
    assert sim.run("PickSlot", wrench) == 1  # oldest of the weaker trays
    consume(sim, wrench)
    assert v["kept"][1] == wrench and before[2][1].deleted

    # At 3.5 m all twenty old children and their effects must stay in place.
    # A former size-only change blocked the pickup worker during a full rebuild.
    sim.reset(12, orb=True)
    for _ in range(20):
        consume(sim, INDEX["Lamp"])
    kept, ages, old_children = v["kept"][:], v["age"][:], v["pieces"][:]
    assert v["style"] == 0x823
    parent, anchor, pivot = v["orb"], v["originLock"], v["pivotRoot"]
    effects = v["heldEffects"][:]
    scales = v["original"][:]
    for _ in range(5):
        previous_diameter = v["diameter"]
        consume(sim, INDEX["FloorJackGarage01"])
        assert previous_diameter < v["diameter"] < previous_diameter + .05
        if v["diameter"] >= 3.50:
            break
    assert previous_diameter < 3.50 <= v["diameter"]
    assert v["style"] == 0x823 and all(not o.deleted for o in old_children)
    assert (parent, anchor, pivot) == (v["orb"], v["originLock"], v["pivotRoot"])
    assert kept == v["kept"] and ages == v["age"] and scales == v["original"]
    assert v["pieces"] == old_children and v["heldEffects"] == effects

    # A similarly sized but less elongated item cannot buy a slot with age alone.
    sim.reset(6, orb=True)
    for _ in range(20):
        consume(sim, wrench)
    assert not sim.run("Retired", tray) and sim.run("PickSlot", tray) == -1

    # A lower-tier offer with a higher raw span and importance still cannot displace a stepladder.
    sim.reset(9, orb=True)
    ladder, rod = INDEX["StepLadderClosedSmall"], INDEX["FishingRod"]
    for _ in range(20):
        consume(sim, ladder)
    assert sim.run("SpanOf", rod) > sim.run("SpanOf", ladder)
    assert sim.run("Importance", rod) > sim.run("Importance", ladder)
    assert not sim.run("Retired", rod) and sim.run("PickSlot", rod) == -1

    # Same span and tier isolate shape as the reason for a longer lifetime.
    sim.reset(6, orb=True)
    consume(sim, wrench)
    consume(sim, tray)
    saved, removed = v["pieces"][:2]
    # Each reduction swaps only the retiring child. The game ignores SetScale
    # after attachment, so the smaller scale must already exist on AttachTo.
    baseline = v["firstReach"][1]
    stamp = v["age"][1]
    sim.stop_wait = .15
    for stage, diameter, ratio in ((1, 1.60, .66), (2, 1.83, .29)):
        v["diameter"] = f32(diameter)
        v["radius"] = f32(v["diameter"] * f32(34.995625))
        old = v["pieces"][1]
        assert sim.run("BurialStep", tray) == stage
        assert sim.run("BurialStep", wrench) == 0
        sim.run("Surface", v["generation"])
        new = v["pieces"][1]
        assert old.deleted and old.disabled and new and not new.deleted and new is not old
        assert new.node == old.node and new.model == old.model
        assert new.attach_scale < old.attach_scale and v["age"][1] == stamp
        assert v["pieces"][0] is saved and not saved.deleted and v["burial"][:2] == [0, stage]
        clearance = baseline + v["radOffset"][1] - 1.02
        assert clearance>0.
        guard = min(.06, clearance*.35)
        after = v["lever"][1] + v["radOffset"][1] - 1.02
        assert math.isclose(after, guard+(clearance-guard)*ratio, rel_tol=2.e-5)
        assert math.isclose(baseline, v["firstReach"][1], rel_tol=1.e-6)
        assert v["reduced"] == stage
        shell_ok(sim)
        # Repeating the sweep cannot reduce a piece twice at the same size.
        sim.run("Surface", v["generation"])
        assert v["pieces"][1] is new and v["reduced"] == stage
    final = v["pieces"][1]
    v["diameter"] = 2.
    assert not sim.run("Retired", wrench) and sim.run("Retired", tray)
    sim.stop_wait = .15
    sim.run("Surface", v["generation"])
    assert v["pieces"][0] is saved and v["pieces"][1] is None and removed.deleted
    assert final.deleted and not saved.deleted and v["reduced"] == 2
    shell_ok(sim)
    v["diameter"] = 3.7
    sim.run("Surface", v["generation"])
    assert saved.deleted and v["shellCount"] == 0
    shell_ok(sim)
    return {"sockets": 20, "tiny_items": 48, "smaller_eligible_items": 25, "large_items_lost": 0,
            "staged_sizes": [.66,.29], "same_span": ["Wrench02", "CafeteriaTray"], "visible_at_2m": ["Wrench02"],
            "orange_unchanged_children": len(old_children), "lower_tier_offer_blocked": True}


def test_large_run():
    # 180 scheduled items at a synthetic one-per-second pace, starting at 12 m.
    # This records the largest scale requested, without assuming an engine-side limit.
    sim = Sim()
    sim.reset(17, timed=True, orb=True)
    sim.run("StartRolling")
    v = sim.state
    maximum = check_orb(sim)
    cities = 0
    for second in range(180):
        v["scheduled"] = second
        v["mapLevel"] = sim.run("ScaleMap", v["diameter"])
        prior = v["diameter"]
        item = sim.run("NextItem")
        if item == INDEX["BostonLand"]:
            assert prior >= GATES[FINAL] and not cities
            cities += 1
        consume(sim, item)
        assert v["diameter"] > prior and v["won"] == bool(cities)
        assert v["radius"] < 17.*34.995625
        maximum = max(maximum, check_orb(sim))
        sim.stop_wait = .15
        sim.run("Surface", v["generation"])
        shell_ok(sim)
        sim.stop_wait = .08
        sim.now += 1.
        sim.run("UpdateClock", v["generation"])
        assert v["clock"] == 179-second
        assert v["phase"] == (7 if second == 179 else 6)
    assert cities == 1 and v["won"]
    assert v["collected"] == 180 and v["personal"] == int(f32(f32(v["diameter"]*100)+f32(.50001)))
    return {"synthetic_pickups_per_second": 1, "start_m": 12, "count": v["collected"],
            "finish_m": round(v["diameter"], 3), "largest_requested_scale": round(maximum, 4),
            "boston_pickups": cities}


def test_trees():
    sim = Sim()
    v = sim.state
    trees = {}
    for label, form, grade in (("Tree", 0x04A071, 13), ("Snag", 0x1236B6, 15)):
        idx = INDEX[label]
        assert sim.run("TagOf", idx) == form and sim.run("TierOf", idx) == grade
        assert idx >= 128 and form not in SAFE
        assert CAT[idx]["mount"] == 1 and CAT[idx]["kind"] == "ART"
        assert math.isclose(CAT[idx]["end"], CAT[idx]["box"][5]*CAT[idx]["scale"])
        assert MODELS[idx] != form and sim.run("SpanOf", idx) > 0
        sim.reset(grade-1)
        sim.run("ScoreItem", idx)
        assert not v["collected"] and v["wrong"] == 1
        sim.reset(grade, orb=True)
        consume(sim, idx)
        assert v["pickup"] == f"품목 {form:08X}" and v["kept"][0] == idx
        assert v["pieces"][0].form == MODELS[idx] and v["diameter"] > v["initialM"]
        assert sim.run("LooseIndex", Ref(form)) == -1
        trees[label] = {"label_form": f"{form:06X}", "index": idx, "tier": grade,
                        "start_m": GATES[grade], "display_model": f"{MODELS[idx] & 0xFFFFFF:06X}"}
    return trees


def test_anchor():
    sim = Sim()
    v = sim.state
    # The Papyrus heading convention is clockwise from +Y, in degrees.
    headings = [(0., 0., 1.), (90., 1., 0.), (180., 0., -1.), (270., -1., 0.)]
    for t in range(len(GATES)):
        sim.reset(t)
        v["raised"] = GATES[t] >= .36
        sim.run("FitGrip")
        reach = sim.run("Front")
        assert math.isfinite(reach) and reach > 0
        for yard in (False, True):
            v["yard"] = yard
            for yaw, dx, dy in headings:
                sim.yaw = yaw
                sim.run("AnchorView")
                px, py, pz = sim.position
                z = 0. if yard else pz
                expected = [px+dx*reach, py+dy*reach, z+v["radius"]+.6, dx, dy, yaw]
                assert all(math.isclose(a, b, abs_tol=.0001) for a, b in zip(v["pathSample"], expected))
                assert len(v["pathSample"]) == 27
                assert v["pathSample"][26] == v["focusHeight"] == 0.
                assert v["floorZ"] == v["pathSample"][8] == z and v["trackDistance"] == 0
                assert math.isclose(v["rz"]-v["radius"], z+.6, abs_tol=.0001)
    return {"grades": len(GATES), "headings": len(headings), "yard_and_world": True}


def test_sweep():
    sim = Sim()
    sim.reset(0, orb=True)
    v = sim.state
    # Both endpoints are too far from the first pickup. Only the swept segment hits.
    hit, above_grade, miss = INDEX["PoolBall02"], INDEX["CoffeeCup01"], INDEX["Lighter"]
    assert CAT[hit]["tier"] == 0 and CAT[above_grade]["tier"] == 1
    fixtures = [(hit, 0., 0.), (above_grade, 0., 0.), (miss, 20., 0.), (miss, 0., 100.)]
    v.update(yard=True, rx=0., ry=0., rz=v["radius"]+.6, courseCount=0,
             pathSample=[100., 0., v["radius"]+.6, 1., 0., 90., 30., 1., 0.] + [0.]*18,
             nextOut=39, nextIn=39)
    for n, (item, y, z) in enumerate(fixtures):
        v["grade"] = CAT[item]["tier"]
        sim.random_item = item
        assert sim.run("SpawnProp", n) and v["objects"][n] == item
        v["fx"][n], v["fy"][n], v["fz"][n] = 50., y, z
    v["grade"], sim.random_item = 0, None
    effects_ok(sim)
    original = v["props"][:4]
    sim.stop_wait = .033
    sim.run("ScanField", v["generation"])
    assert v["nextIn"] == 0 and v["inbox"][39] == hit and v["courseCount"] == 3
    assert v["props"][0] is None and original[0].deleted and original[0].effect is None
    effects_ok(sim)
    assert original[1:] == v["props"][1:4] and not any(r.disabled for r in original[1:])
    sim.stop_wait = .025
    sim.run("Collect", v["generation"])
    assert v["nextOut"] == 0 and v["collected"] == 1 and v["kept"][0] == hit
    shell_ok(sim)
    # Sweep back across an eligible prop with a full queue. It must stay in the world.
    v["pathSample"][0] = 0.
    v["nextIn"], v["fy"][2] = 39, 0.
    sim.stop_wait = .033
    sim.run("ScanField", v["generation"])
    assert v["nextIn"] == 39 and v["courseCount"] == 3 and not original[2].deleted
    effects_ok(sim)
    return {"swept_hit": True, "over_grade_and_off_path_skipped": True,
            "queue_wrap": True, "queue_full_preserves_prop": True}


def test_native_sweep():
    """An item crossed between queries can score. A turn does not cut a corner."""
    class Crossing(Sim):
        def method(self,obj,fn,args):
            if isinstance(obj,Ref) and fn=='GetWorldSpace': return 0x3C
            if isinstance(obj,Ref) and obj.form in SAFE and fn in ("GetPositionX","GetPositionY","GetPositionZ"):
                return obj.origin["XYZ".index(fn[-1])]
            return super().method(obj,fn,args)
    sim=Crossing()
    sim.reset(8,orb=True)
    v=sim.state
    label=INDEX["TinCan02"]
    ref=Ref(CAT[label]["name"])
    witness=[0.]*7
    r=v["radius"]
    def path(points):
        v["traceHead"]=0
        for x,y,z in points:
            v.update(rx=x,ry=y,rz=z,px=x,py=y,pz=z-r)
            sim.run("TraceRoll")
    def probe(point,first=0):
        ref.origin=point
        ref.distance=math.dist(point,(v["rx"],v["ry"],v["rz"]))
        gap=sim.run("LooseGap",ref,first,v["traceHead"],witness)
        return sim.run("WithinPass",label,gap,witness)
    path([(0.,0.,r),(0.,180.,r),(180.,180.,r)])
    assert probe((0.,72.,1.)) and witness[1]>100.
    assert not probe((90.,90.,10.))
    assert not probe((0.,72.,1.),1)
    assert not probe((0.,72.,230.))
    assert sim.run("LooseWindow",0,3)>250.
    v.update(yard=False,indoor=False,mapLevel=0,activeWorld=0x3C)
    sim.invalid={"HasDirectLOS"}
    def no_ray(point,gap=-2.):
        ref.origin=point
        return sim.run("ContactIndex",ref,0,v["traceHead"],gap)
    assert no_ray((2.,72.,5.))==label
    assert sim.run("LooseIndex",ref)==-1
    assert no_ray((38.,72.,5.))==-1 and no_ray((3.,72.,60.))==-1
    assert no_ray((0.,72.,3.),8.)==-1 and no_ray((90.,90.,8.))==-1
    v["indoor"]=True
    assert no_ray((0.,72.,2.))==-1
    v.update(indoor=False,activeWorld=0x41)
    assert no_ray((0.,72.,2.))==-1
    v["activeWorld"]=0x3C
    sim.invalid.add("GetActorOwner")
    assert no_ray((0.,72.,2.))==-1
    sim.invalid.remove("GetActorOwner")
    v["traceSize"][0]=.18
    assert no_ray((0.,72.,2.))==-1 and v["footContacts"]==1
    sim.invalid.clear()
    assert not probe((0.,72.,1.))
    path([(0.,0.,r),(1600.,0.,r)])
    assert not probe((800.,0.,1.)) and sim.run("LooseWindow",0,2)==1280.
    path([(float(i*20),0.,r) for i in range(69)])
    assert probe((1200.,0.,1.),54) and not probe((160.,0.,1.),54)
    sim.run("ClearField",True)
    return {"between_queries":True,"no_corner_cut":True,"no_old_size_credit":True,
            "no_other_floor":True,"teleport_rejected":True,"ring_wrap":True,"foot_contact":True,
            "missed_sight_guards":["offset","elevation","corner","indoor","world","owned","undersized"]}


def test_street():
    # Papyrus controls the reference lifetime. Physics settling, LOS and scene
    # appearance are deliberately left to real game captures.
    class Street(Sim):
        def __init__(self):
            self.loans=[]
            super().__init__()
        def method(self,obj,fn,args):
            if obj == 0x866:
                if fn == "HasForm": return args[0] in self.loans
                if fn == "AddForm": self.loans.append(args[0]); return
                if fn == "GetSize": return len(self.loans)
                if fn == "GetAt": return self.loans[args[0]]
                if fn == "Revert": self.loans.clear(); return
            if obj == 0x14 and fn == "PlaceAtMe" and args[0] in SAFE:
                r=Ref(args[0])
                r.disabled=True
                self.scene.add(r)
                return r
            if isinstance(obj,Ref) and obj.form in SAFE:
                if fn == "BlockActivation": obj.blocked=args[0]; return
                if fn == "IsActivationBlocked": return getattr(obj,"blocked",False)
                if fn == "Disable": obj.disabled=True; return
                if fn == "IsDisabled": return obj.disabled
                if fn in ("GetPositionX","GetPositionY","GetPositionZ"): return obj.origin["XYZ".index(fn[-1])]
            return super().method(obj,fn,args)
    counts=[]
    for grade in range(6):
        sim=Street()
        sim.reset(grade,orb=True)
        v=sim.state
        v.update(yard=False,indoor=False,mapLevel=0)
        sim.run("SeedStarters")
        extras=[r for r in v["props"] if r]
        counts.append(len(extras))
        if grade==5:
            assert not extras and v["courseCount"]==0
            continue
        assert 5 <= len(extras) == v["courseCount"] <= 8
        assert all(r.form in SAFE and r.blocked and sim.run("LooseIndex",r)==-1 for r in extras)
        assert all(CAT[v["objects"][n]]["tier"] == grade for n,r in enumerate(v["props"]) if r)
        sim.stop_wait=.16
        sim.run("TendStarters",v["generation"])
        assert v["scattered"]==len(extras)
        v["rx"]+=640.
        sim.run("TendStarters",v["generation"])
        assert all(x.deleted for x in extras) and v["sweptAway"]==len(extras)
        assert v["courseCount"]==1
        v.update(grade=5,diameter=f32(.92))
        sim.run("TendStarters",v["generation"])
        assert not v["courseCount"] and not any(v["props"])
        sim.run("ClearField",True)
        assert not sim.scene
    for timed in (False,True):
        sim=Street()
        sim.reset(6,timed,orb=True)
        v=sim.state
        v.update(yard=False,indoor=False,mapLevel=0)
        r=Ref(CAT[INDEX["Bowl_03_Glass"]]["name"])
        r.display_name="유리 그릇"
        sim.nearby=[r]
        sim.stop_wait=.11
        sim.run("Salvage",v["generation"])
        assert v["looseLabel"]==r.display_name and v["earned"]==v["borrowedLoose"]==1
        assert r.disabled and not r.deleted and sim.loans==[r] and not sim.inventory
        sim.stop_wait=.025
        sim.run("Collect",v["generation"])
        assert v["pickup"]==r.display_name and v["collected"]==1
        sim.run("ClearField",False)
        assert r.disabled and sim.loans==[r]
        sim.run("ClearField",True)
        assert not sim.loans and not r.disabled and not r.deleted and not sim.inventory
    return {"starts":counts,"limit":8,"cutoff_m":.92,"stationary_refill":False,
            "borrow_restore":["Free Play","Time Attack"]}


def test_scavenge():
    sim = Sim()
    sim.reset(6, orb=True)
    v = sim.state
    item = INDEX["Bowl_03_Glass"]
    label = CAT[item]["name"]
    distant = Ref(label)
    distant.distance = 100.
    close = Ref(label)
    close.display_name = "보관하던 유리 그릇"
    for reverse in (True, False):
        for ball in (True, False):
            sim.invalid = {"PilotRay"}
            if not reverse: sim.invalid.add("ReturnRay")
            if not ball: sim.invalid.add("BallRay")
            assert sim.run("LooseIndex",close) == (item if reverse and ball else -1)
    sim.invalid = {"PilotRay", "GetActorOwner"}
    assert sim.run("LooseIndex",close) == -1
    sim.invalid.clear()
    sim.nearby = [Ref(CAT[INDEX["StepLadderClosedSmall"]]["name"]), distant, close]
    sim.stop_wait = .23

    def sweep():
        sim.run("Salvage", v["generation"])
        assert not v["workLoot"]

    # All modes leave the optional practice course inventory untouched.
    for live, timed, yard in ((False, False, True), (False, True, True), (True, False, True)):
        v.update(live=live, timed=timed, yard=yard)
        sweep()
    assert not sim.inventory and not v["scans"]
    v["yard"] = False
    sim.invalid = {"GetActorOwner"}
    sweep()
    assert not sim.inventory and v["looseItem"] == -1
    sim.invalid.clear()
    sim.accept_transfer = False
    sweep()
    assert not sim.inventory and v["looseItem"] == -1 and not v["earned"]
    sim.accept_transfer = True
    sweep()
    assert sim.inventory == {label: 1} and v["looseItem"] == item and v["earned"] == 1
    assert close not in sim.nearby and distant in sim.nearby
    sweep()
    assert sim.inventory == {label: 1} and v["scans"] == 3
    sim.stop_wait = .025
    sim.run("Collect", v["generation"])
    assert v["looseItem"] == -1 and v["collected"] == 1 and v["kept"][0] == item
    shell_ok(sim)
    assert v["pickup"] == close.display_name and not v["looseLabel"] and not v["processingLabel"]
    consume(sim,item)
    assert v["pickup"] == f"품목 {label:08X}" and v["earned"] == 1
    # Sixteen blocked or distant references must not starve the seventeenth.
    v.update(scans=0, looseItem=-1)
    sim.stop_wait = .23
    extra = Ref(label)
    sim.nearby = [distant]*16 + [extra]
    for _ in range(2):
        sweep()
        assert extra in sim.nearby and v["earned"] == 1
    sweep()
    assert v["earned"] == 2 and v["scans"] == 3 and extra not in sim.nearby
    assert v["looseItem"] == item and sim.inventory == {label: 2}
    return {"inventory": "simulated", "real_display_name": True, "transfer_confirmed_before_scoring": True,
            "dense_loot_slot_17": True, "head_and_ball_required_after_blocked_ray": True,
            "blocked_owned": True, "staged_yard_skipped": True, "duplicate_prevented": True}


class FieldSim(Sim):
    """Keep route and camera operations local while executing the real field lifecycle."""
    cancel_seed = interrupt_mount = False
    ghost = perk = False
    combat = True

    def static(self, cls, fn, args):
        if cls.lower() == "scraprollroutes":
            if fn == "Emergency": return True
            if fn == "InYard": return bool(self.cancel_seed)  # Only the practice course still seeds at 1.08 m.
        if cls.lower() == "game":
            if fn in ("ForceFirstPerson", "ForceThirdPerson", "UpdateThirdPerson", "SetGameSettingFloat"): return
            if fn == "GetCameraState": return 0
        if cls.lower() == "ui" and fn == "IsMenuOpen": return args[0]=="HUDMenu"
        if cls.lower() == "utility":
            if fn == "IsInMenuMode": return False
            if fn == "SetINIFloat": return
            if fn == "Wait" and self.cancel_seed and math.isclose(args[0], .075, abs_tol=1.e-6):
                assert self.state["phase"] == 4 and self.effects
                self.cancel_seed = False
                self.run("OnKeyDown", 117)
                assert not self.state["abort"] and not self.state["confirmExit"]
                self.state["abort"] = True  # independent internal teardown
        return super().static(cls, fn, args)

    def method(self, obj, fn, args):
        if obj == 0x14:
            if fn in ("Is3DLoaded", "IsWeaponDrawn"): return True
            if fn == "GetParentCell": return 0xDD5F
            if fn == "GetWorldSpace": return 0x3C
            if fn in ("SetScale", "ModValue", "StopCombatAlarm"): return
            if fn == "IsGhost": return self.ghost
            if fn == "SetGhost":
                self.ghost = args[0]
                return
            if fn == "IsInCombat": return self.combat
            if fn == "StopCombat":
                self.combat = False
                return
            if fn in ("HasPerk", "AddPerk", "RemovePerk"):
                assert args[0] == self.state["veil"]
                if fn == "HasPerk": return self.perk
                self.perk = fn == "AddPerk"
                return
        if obj == 0xDD5F and fn == "IsInterior": return False
        if obj is self and fn == "StopAll":
            return self.run(fn, *args)
        if obj is self and fn == "Mount" and self.interrupt_mount:
            self.run(fn, *args)
            self.interrupt_mount = False
            self.state["phase"] = 4
            self.state["generation"] += 1
            return
        if obj is self and fn == "ScoreItem":
            self.run(fn, *args)
            self.scored.append((args[0], self.state["pickup"]))
            return
        return super().method(obj, fn, args)


def test_hud_sync():
    """Run both HUD paths, including a simulated script yield during formatting."""
    class HUD(Sim):
        race = False
        line = ""
        def method(self, obj, fn, args):
            if obj is self and fn == "Frame": return self.run(fn, *args)
            return super().method(obj, fn, args)
        def static(self, cls, fn, args):
            if cls.lower() == "ui":
                if fn.lower() == "set":
                    if args[1].endswith("_tf.text"):
                        self.line = args[2]
                        self.draws.append(self.line)
                    return True
                if fn.lower() == "get": return self.line
            if cls.lower() == "scraprollhud":
                if fn == "LengthM":
                    if self.race:
                        self.state["collected"] += 1
                        self.state["diameter"] = f32(1.25)
                        self.race = False
                if fn == "Notify":
                    self.draws.append(args[2:])
            return super().static(cls, fn, args)
    hud = HUD()
    hud.reset(6)
    v = hud.state
    v.update(panelOwned=True, panelChecked=True, overlayLast="", info="", lastInfo="",
             pickup="Tin Can", collected=23, updates=23, noteCount=-1, noteNext=0.)
    hud.stop_wait = .12
    hud.draws = []
    def tick():
        hud.run("Scoreboard",v["generation"])
        assert not v["workHUD"]
    tick()
    assert len(hud.draws)==1 and "23 items" in hud.line and "+ Tin Can" in hud.line and "MAP 1:" not in hud.line
    hud.race = True
    tick()
    assert v["collected"]==24 and v["updates"]==23 and len(hud.draws)==1
    tick()
    assert len(hud.draws)==1 and v["noteCount"]==23
    v.update(updates=24,pickup="가위")
    tick()
    assert len(hud.draws)==2 and "24 items" in hud.line and "1.25 m" in hud.line and "+ 가위" in hud.line
    # Rendering overlaps a pickup on every pass. Each completed sample must
    # reach the display with matching name, count and diameter.
    for count in range(25,37):
        v.update(collected=count, updates=count, pickup=f"Item {count}", diameter=f32(1.+count/100.))
        hud.race = True
        tick()
        assert v["collected"]==count+1 and v["updates"]==count
        assert f"{count} items" in hud.line and hud.line.endswith(f"+ Item {count}")
        assert f"{1.+count/100.:.2f} m" in hud.line and v["noteCount"]==count
    assert len(hud.draws)==14
    v.update(panelOwned=False, collected=37,noteNext=0.)
    tick()
    assert len(hud.draws)==14
    v.update(updates=37,pickup="Glass")
    tick()
    assert hud.draws[-1]==[1.25,37,"Glass",""] and v["noteCount"]==37
    assert "1.25 m" in hud.messages[-1] and "+ Glass" in hud.messages[-1]
    # The projected course is always under 17 m. The HUD, result and personal
    # record must all show the much larger logical size, in the same units.
    samples = ((13., "13.00 m"), (999.25, "999.25 m"), (1000., "1.00 km"),
               (1004.9, "1.00 km"), (1005., "1.01 km"), (28120., "28.12 km"))
    for size, text in samples:
        assert hud.execute(HUD_SCRIPT, "LengthM", [size]) == text
        assert hud.execute(HUD_SCRIPT, "LengthCM", [round(size*100)]) == text
    v.update(panelOwned=True, overlayLast="", grade=FINAL, collected=38, updates=38,
             diameter=f32(GATES[-1]), pickup="보스턴", mapLevel=3, won=True)
    tick()
    assert "28.12 km" in hud.line and "Earth" in hud.line and "+ 보스턴" in hud.line
    denominator = int(GATES[-1]/course_diameter(GATES[-1])+.5)
    assert hud.line.splitlines()[0].endswith(f"MAP 1:{denominator}")
    hud.execute(HUD_SCRIPT, "ShowResult", [True,180,29104.2,sum(QUOTA),"BOSTON","Current location",
                                           2910420,180,False,16000.,False])
    result = hud.messages[-1]
    assert result.count("29.10 km") == 2 and "16.00 km" in result and "TIME ATTACK" in result
    assert "03:00" in result and f"{sum(QUOTA)} items" in result and "BOSTON" in result
    return {"partial_score_deferred": True, "localized_name": True, "notification_fallback": True,
            "consecutive_overlapping_updates": 12, "logical_km": True, "length_samples": len(samples)}


def test_camera():
    """Check the real Tune bytecode. Visual framing needs separate game captures."""
    class Camera(Sim):
        def static(self, cls, fn, args):
            if cls.lower() == "utility" and fn == "SetINIFloat":
                self.ini[args[0]] = args[1]
                return
            if cls.lower() == "game":
                if fn == "SetGameSettingFloat":
                    self.ini[args[0]] = args[1]
                    return
                if fn == "UpdateThirdPerson":
                    self.refreshed += 1
                    return
            if cls.lower() == "math" and fn.lower() == "abs": return abs(args[0])
            return super().static(cls, fn, args)

        def method(self, obj, fn, args):
            if obj == 0x14 and fn == "ModValue":
                assert args[0] == self.state["speedAV"]
                self.speed += args[1]
                return
            return super().method(obj, fn, args)

    cam = Camera()
    cam.reset(0)
    cam.ini, cam.refreshed, cam.speed = {}, 0, 0.
    v = cam.state
    v.update(changed=True, speedAV=0x2DA, pilot=0x14, abort=False, addedSpeed=0.)
    samples = []
    for grade, d in enumerate(GATES):
        cam.reset(grade)
        v.update(indoor=True, yard=True, mapLevel=0, focusHeight=0.)
        assert math.isclose(v["radius"], 34.995625*course_diameter(d), rel_tol=3.e-7)
        cam.run("Tune", True)
        z = cam.ini["fOverShoulderPosZ:Camera"]
        dist = cam.ini["fVanityModeMinDist:Camera"]
        jump = cam.ini["fJumpHeightMin"]
        assert 0 < dist < cam.ini["fVanityModeMaxDist:Camera"]
        assert 0 < z < dist and 0 < cam.speed <= 1090.001
        if d <= .92:
            assert math.isclose(z,6.4 + 1.51*v["radius"],abs_tol=1.e-4)
        if d >= 1.48:
            assert z > 3.2*v["radius"] and dist > 6.5*v["radius"]
        if d >= 3.5:
            assert z > 4.8*v["radius"] and dist > 7.5*v["radius"]
        if samples:
            assert all(a < b for a,b in zip(samples[-1][1:], (z,dist,jump)))
        samples.append((d,z,dist,jump))
        refreshed = cam.refreshed
        cam.run("Tune", False)
        assert refreshed == cam.refreshed, "Repeated a stationary camera update"
        v.update(yard=False)
        cam.run("Tune", True)
        assert cam.ini["fOverShoulderPosZ:Camera"] <= 80
        assert cam.ini["fVanityModeMinDist:Camera"] <= 235
        assert cam.ini["fJumpHeightMin"] == 585 and cam.speed <= 75.001
        v.update(indoor=False)
        cam.run("Tune", True)
        assert cam.ini["fOverShoulderPosZ:Camera"] == z
        assert cam.ini["fVanityModeMinDist:Camera"] == dist
        if d>=24:
            level=cam.run("ScaleMap",d)
            deck=(0.,768.,576.,0.)[level]
            far=cam.ini["fVanityModeMaxDist:Camera"]
            v.update(yard=True, indoor=True, mapLevel=level, focusHeight=deck)
            cam.run("Tune",True)
            close=cam.ini["fVanityModeMinDist:Camera"]
            assert math.isclose(close,.78*dist,rel_tol=1.e-6)
            assert close>6.*v["radius"] and cam.ini["fVanityModeMaxDist:Camera"]==far
            expected=v["radius"]+.78*(z-v["radius"])+.38*deck
            assert math.isclose(cam.ini["fOverShoulderPosZ:Camera"],expected,rel_tol=1.e-6)
            assert cam.ini["fJumpHeightMin"]==jump
            v.update(yard=False,indoor=False,mapLevel=0,focusHeight=0.)
    # Sweep the shoulders of the extra headroom curve, including its peak.
    # Widening the view must not increase movement speed or jump height.
    previous = (0., 0.)
    swept = sorted({r/4. for r in range(24, 2250)} |
                    {k+j for k in (32.5,62.5,64.,154.,264.,424.) for j in (-.001, .001)})
    for r in swept:
        v.update(indoor=False, yard=False, radius=f32(r))
        cam.run("Tune", True)
        h = cam.ini["fOverShoulderPosZ:Camera"]
        d = cam.ini["fVanityModeMinDist:Camera"]
        assert h > previous[0] and d > previous[1], (r,h,d,previous)
        previous = h,d
        base_dist = 51.+4.28*r+3.90*max(0.,r-32.5)
        original = base_dist + 8.18*max(0.,min((r-64.)*.32,(424.-r)*.40))
        extra = max(0.,min((r-32.5)*3.05,154.-r))
        assert math.isclose(d,original+extra,rel_tol=5.e-7,abs_tol=.00025),(r,d,original,extra)
        if 52. <= r <= 64.:
            assert d >= base_dist*1.17
        if 130. <= r <= 275.:
            assert d > base_dist*1.16
        assert abs(cam.ini["fJumpHeightMin"] - (1050.+2.10*r)) < .001
        assert abs(cam.speed-min(1090.,41.+3.05*r)) < .01
    v["abort"] = True
    refreshed = cam.refreshed
    cam.run("Tune", True)
    assert refreshed == cam.refreshed
    return {"grades": len(samples), "tiny_framing_unchanged_through_m": .92,
            "indoor_limits": True, "stopped_updates": True, "visual_check_required": True,
            "continuous_view_samples": len(swept)}


def test_recenter():
    """F7 commits on release only. Ignore a stale timer, duplicates and missing releases."""
    class View(Sim):
        def __init__(self):
            self.view=[]
            self.travel=[]
            self.waits=0
            self.scene_active=False
            self.cancel=False
            self.late=False
            super().__init__()
            self.reset(8,orb=True)
            self.state.update(phase=6,changed=True,busy=False,abort=False,closing=False,
                              pilot=0x14,elapsed=41.5,clock=139,timed=True)
        def static(self,cls,fn,args):
            if cls.lower()=="game":
                if fn in ("ForceFirstPerson","ForceThirdPerson","UpdateThirdPerson"):
                    self.view.append(fn)
                    return
                if fn=="GetCameraState":return 10 if self.late else 0
            if cls.lower()=="utility":
                if fn=="IsInMenuMode":return False
                if fn=="GetCurrentRealTime" and self.state["workView"]:
                    # Run the same expiry check as the scoreboard if the engine
                    # yields before publishing the new deadline.
                    if self.state["info"] and self.now>=self.state["infoTo"]:
                        self.state["info"]=""
                if fn=="Wait":
                    self.waits+=1
                    assert self.state["workView"]
                    if self.cancel:
                        self.state.update(phase=10,abort=True)
                        self.state["generation"]+=1
                    return
            return super().static(cls,fn,args)
        def method(self,obj,fn,args):
            if obj==0x14 and fn=="IsDead":return False
            if obj==0x14 and fn=="IsInScene":return self.scene_active
            if obj==0x14 and fn=="SetAngle":
                assert args==[10.,0.,self.yaw],args
                return
            if obj is self and fn=="ControlGuide":return  # Its own loop has separate overlay tests.
            if obj is self and fn=="Transit":
                self.travel.append(args)
                return
            return super().method(obj,fn,args)

    standard=["ForceFirstPerson","ForceThirdPerson","UpdateThirdPerson"]
    durations={"short":.14,"timer":1.15,"release":1.15,"threshold":1.0,"under":.999,
               "slow":.145,"lost":None,"retry":.18,"blocked":.15,"late":.2,"cancel":.1,
               "already":.12,"idle":.1,"busy":.12,"during":1.23,"aborting":1.20,
               "other_run":1.4,"unarmed":1.3,"fast":.065,"invalid":-1.0,"hold_busy_view":1.3}
    for mode,seconds in durations.items():
        v=View()
        v.yaw=113.5
        d=v.state
        if mode=="blocked":v.scene_active=True
        if mode in ("already","hold_busy_view"):d["workView"]=True
        if mode=="cancel":v.cancel=True
        if mode=="late":v.late=True
        if mode=="idle":d["phase"]=0
        if mode=="busy":d["busy"]=True
        def snapshot():
            return (d["clock"],d["elapsed"],d["diameter"],d["collected"],d["orb"],d["shellCount"],
                    tuple(d["kept"]),tuple(d["age"]),d["grade"],d["yard"])
        original=snapshot()
        if mode not in ("fast","unarmed"):v.run("OnKeyDown",118)
        if mode=="other_run":d["generation"]+=1
        if mode in ("timer","slow","lost","retry"):
            v.now+=1.37
            v.run("OnTimer",11)
            assert not v.travel and not v.view,mode
        if mode=="during":d["busy"]=True
        if mode=="aborting":d["abort"]=True
        if mode=="retry":v.run("OnKeyDown",118)
        if seconds is not None:
            v.run("OnKeyUp",118,seconds)
            v.run("OnKeyUp",118,1.8)
        v.run("OnTimer",11)
        assert snapshot()==original and d["emergency"]==(mode=="lost"),mode
        assert d["workView"]==(mode in ("already","hold_busy_view"))
        assert v.view==(standard if mode in ("short","late","slow","under","retry","fast") else standard[:2] if mode=="cancel" else []),mode
        assert [list(row) for row in v.travel]==([[True,True]] if mode in ("timer","release","threshold") else []),mode
        if mode in ("short","fast","slow","under","release","timer","threshold","retry","late"):
            assert abs(d["keyTime"]-seconds)<.0001 and d["keyHits"]==1,mode
        if mode=="late":assert v.waits==6
        if mode=="short":assert d["info"]=="View reset. Hold F7 to escape."
    return {"modes":len(durations),"release_required":True,"tap_keeps_round":True,"hold_once":True,"cancel_to_third_person":True}


def test_takeoff():
    """Only lead measured vertical motion. Late frames and a transfer stay on the actual Z."""
    sim=Sim.__new__(Sim)
    sim.state={}
    def lead(foot,previous,base,dt,r=6.3):
        return sim.execute(MOTION_SCRIPT,"JumpLead",[float(foot),float(previous),float(base),dt,r])
    assert lead(2.,0.,0.,.15)==0.
    assert 0.<lead(7.,0.,0.,.15)<=14.701
    assert 25.<lead(15.,0.,0.,.15)<32.
    assert 40.<lead(40.,0.,0.,.15)<lead(40.,0.,0.,.15,553.)<=88.
    for base in (-6100.,0.,1378.):
        for dt in (.016,.03,.06,.12,.22,.27,1.0):
            assert lead(base,base,base,dt)==0
            assert lead(base+1.5,base,base,dt)==0
            assert lead(base+30,base+30,base,dt)==0
            assert lead(base+290,base,base,dt)==0
            assert lead(base+375,base+374,base,dt)==0
            assert lead(base-10,base+10,base,dt)==0
            assert lead(base+245,base+345,base,dt)<=0
            if .026<=dt<=.265:
                assert lead(base+55,base,base,dt)>0
                assert lead(base+12,base+110,base,dt)==-12.
            else:
                assert lead(base+55,base,base,dt)==0
        for speed in (455.,590.,705.):
            for dt in (.05,.083,.12,.16,.192):
                t=0.; prior=base
                while t < 1.7:
                    t+=dt
                    z=base+max(0.,speed*t-470.*t*t)
                    adjust=lead(z,prior,base,dt)
                    assert -106.001<=adjust<=88.001 and z+adjust>=base-.002
                    if z==base:assert adjust==0.
                    prior=z
    assert "FollowJump" not in DRIVE.functions
    return {"grounded_and_blocked":True,"jump_curves":45,"applies_to_visible_height_only":True,
            "remote_warp_and_late_frames_ignored":True}


def test_wait_view():
    class View(FieldSim):
        def __init__(self, loading=0, covered=0, scene=False, linked=True, respond=True):
            super().__init__()
            self.loading=loading
            self.covered=covered
            self.scene_active=scene
            self.linked=linked
            self.respond=respond
            self.ticks=0
            self.calls=[]
        def method(self,obj,fn,args):
            if obj==0x14 and fn=="IsInScene": return self.scene_active
            if obj==0xDD5F and fn=="IsAttached": return self.linked
            return super().method(obj,fn,args)
        def static(self, cls, fn, args):
            if cls.lower()=="ui" and fn=="IsMenuOpen":
                return {"LoadingMenu":self.ticks<self.loading, "HUDMenu":True,
                        "FaderMenu":self.ticks<self.covered}[args[0]]
            if cls.lower()=="utility" and fn=="Wait":
                self.ticks+=1
                return
            if cls.lower()=="game" and fn=="FadeOutGame":
                assert self.ticks>=self.loading+31 and self.linked and not self.scene_active
                assert args==[False,True,0.,1.,False]
                self.calls.append(self.ticks)
                if self.respond:self.covered=self.ticks+5
                return
            return super().static(cls,fn,args)
    v=View(8,20)
    assert v.run("WaitForView",True,False) and not v.calls and v.ticks==20
    v=View(60,400)
    assert v.run("WaitForView",True,False) and v.calls==[91] and v.ticks==96
    for v,route in ((View(300,400),True),(View(0,400,True),True),(View(0,400,False,False),True),
                    (View(0,400),False)):
        assert not v.run("WaitForView",route,False) and not v.calls and v.ticks==215
    v=View(0,400,respond=False)
    assert not v.run("WaitForView",True,False) and len(v.calls)==1
    v=View(0,400)
    v.state["abort"]=True
    assert not v.run("WaitForView",True,False) and not v.calls and not v.ticks
    assert v.run("WaitForView",True,True) and v.calls==[31]
    # A street fade that starts after arrival has the same safety checks.
    for flags,expected in (({},1), ({"busy":True},0), ({"confirmExit":True},0),
                           ({"coverOpen":True},0), ({"activeCell":0xEB},0),
                           ({"finishQueued":True},0), ({"yard":True},0)):
        v=View(0,400)
        v.ticks=32
        v.state.update(phase=6,activeCell=0xDD5F,yard=False,busy=False,abort=False)
        v.state.update(flags)
        g=v.state["generation"]
        for now in (100.,101.,102.99):
            v.run("CoveredStreet",g,now)
            assert not v.calls
        for now in (103.,104.,110.):v.run("CoveredStreet",g,now)
        assert len(v.calls)==expected,(flags,v.calls)
        v.ticks=500
        if expected:
            assert v.run("CoveredStreet",g,111.)
            assert not v.run("CoveredStreet",g,112.)
    for v in (View(60,400),View(0,400,True),View(0,400,False,False)):
        v.ticks=32
        v.state.update(phase=6,activeCell=0xDD5F,yard=False,busy=False,abort=False)
        for now in (100.,105.):v.run("CoveredStreet",v.state["generation"],now)
        assert not v.calls
    return {"street_fade":True,"deferred_fade":True,"no_change_during_loading_or_scene":True,
            "request_limit":1,"confirmation_timeout":True,"return_while_stopping":True}


def test_supervision():
    """Simulate a rejected route, repeated combat and a late stadium trigger."""
    class Watch(FieldSim):
        def __init__(self):
            super().__init__()
            self.reset(0)
            self.state.update(changed=True, pilot=0x14, activeWorld=0x3C, activeCell=0xDD5F,
                              cameraSize=.18, busy=False, yard=False, indoor=False, pz=0.)
            self.stops = self.probes = self.sleeps = self.stop_requests = 0
            self.allow_stop = 1
            self.status = []

        def static(self, cls, fn, args):
            if cls.lower() == "scraprollarcade" and fn == "Prepare":
                self.probes += 1
                assert self.status
                return self.status.pop(0)
            if cls.lower() == "utility" and fn == "Wait" and math.isclose(args[0],.38,abs_tol=1.e-6):
                self.sleeps += 1
                assert self.sleeps <= 2
                if self.sleeps == 1:
                    # Protection was removed externally. A rejected route
                    # must not terminate the worker that can restore it.
                    self.ghost = self.perk = False
                else:
                    self.state["generation"] += 1
            return super().static(cls,fn,args)

        def method(self, obj, fn, args):
            if obj == 0x14 and fn == "IsDead": return False
            if obj == 0x14 and fn == "StopCombat":
                self.stop_requests += 1
                if self.stop_requests >= self.allow_stop:
                    self.combat = False
                return
            if obj is self and fn == "StopAll":
                self.stops += 1
                return
            return super().method(obj,fn,args)

    for yard in (False, True):
        guard = Watch()
        guard.state.update(yard=yard, busy=True, indoor=True, activeCell=0xABCD,
                           pz=-200. if yard else 88.)
        guard.allow_stop = 2
        guard.run("Supervise",guard.state["generation"])
        assert guard.sleeps == 2 and guard.ghost and guard.perk
        assert guard.stop_requests == 2 and not guard.stops and not guard.combat
    guard = Watch()
    guard.allow_stop = 4
    guard.run("Supervise",guard.state["generation"])
    assert guard.stop_requests == 3 and guard.stops == 1 and guard.combat
    assert "Stealth protection lost" in guard.messages[-1]
    gate = Watch()
    gate.state["activeWorld"] = 0xF94
    gate.status = [False, True]
    assert gate.run("CheckEvents", True) and gate.probes == 2
    gate.status = [False, False]
    gate.run("Supervise",gate.state["generation"])
    assert gate.stops == 1 and gate.probes == 4 and "Stadium" in gate.messages[-1]
    exterior = Watch()
    exterior.status = [False]
    assert exterior.run("CheckEvents", True) and not exterior.probes
    assert exterior.run("CheckEvents", False) and exterior.probes == 1
    return {"overlapping_route_cases": 2, "restored_on_next_cycle": True,
            "combat_attempts_before_stop": 3, "stadium_recheck": True,
            "unverified_stadium_stopped": True}


def test_field_queue():
    pending = [INDEX[name] for name in ("CoffeePot01", "CafeteriaTray", "Hammer01")]
    bowl, waiting = INDEX["Bowl_03_Glass"], INDEX["Wrench01"]
    for cancel in (False, True):
        sim = FieldSim()
        sim.reset(6, orb=True)
        sim.scored = []
        v = sim.state
        consume(sim, INDEX["Wrench02"])
        old = v["pieces"][0]
        # Interrupt after scoring but before the surface is free for a mount.
        v.update(live=True, yard=True, nextIn=38, nextOut=37, rendering=True)
        v["inbox"][37] = waiting
        sim.stop_wait = .025
        sim.run("Collect", v["generation"])
        v["rendering"] = False
        assert v["collected"] == 2 and v["shellCount"] == 1
        sim.scored.clear()
        # Cross the end of the ring with three hits from a single sweep.
        for i, item in enumerate(pending):
            sim.random_item = item
            assert sim.run("SpawnProp", i)
            v["fx"][i], v["fy"][i] = v["rx"], v["ry"]
        sim.random_item = None
        sim.stop_wait = .033
        sim.run("ScanField", v["generation"])
        v["yard"] = False
        # Inventory transfer is complete, but the localized name and score
        # are still waiting for Collect alongside the course hits.
        loose = Ref(CAT[bowl]["name"])
        loose.display_name = "보관하던 유리 그릇"
        sim.nearby = [loose]
        sim.stop_wait = .23
        sim.run("Salvage", v["generation"])
        sim.stop_wait = None

        def check_pending():
            assert v["nextIn"] == 1 and v["nextOut"] == 38
            assert [v["inbox"][i] for i in (38, 39, 0)] == pending
            assert v["looseItem"] == bowl and v["looseLabel"] == loose.display_name
            assert v["processingItem"] == waiting and v["collected"] == 2 and not sim.scored

        check_pending()
        sim.cancel_seed = cancel
        v["changed"] = True
        sim.run("Transit", True, True)
        assert sim.ghost == sim.perk == (not cancel) and not sim.combat
        assert old.deleted and sim.inventory == {loose.form: 1} and v["earned"] == 1
        if cancel:
            assert not sim.cancel_seed and v["phase"] == 0 and not v["busy"]
            assert v["nextIn"] == v["nextOut"] and v["looseItem"] == -1
            assert not v["looseLabel"] and not v["processingLabel"] and v["processingItem"] == -1
            assert not sim.scene and not sim.effects and sim.plays == sim.stops
            sim.reset(6, orb=True)
            assert v["nextIn"] == v["nextOut"] and v["collected"] == 0
        else:
            assert v["phase"] == 6 and not v["abort"] and not v["yard"] and v["courseCount"] == 0
            check_pending()
            effects_ok(sim)
        sim.stop_wait = .025
        for _ in range(2):
            sim.run("Collect", v["generation"])
        expected = [(bowl, loose.display_name)] + [(i, f"품목 {CAT[i]['name']:08X}") for i in pending]
        assert sim.scored == ([] if cancel else expected)
        assert v["collected"] == (0 if cancel else 6) and v["nextIn"] == v["nextOut"]
        if not cancel:
            assert v["kept"][:6] == [INDEX["Wrench02"], waiting, bowl, *pending]
        assert v["looseItem"] == v["processingItem"] == -1 and not v["looseLabel"]
        assert sim.inventory == {loose.form: 1}
        shell_ok(sim)
        if not cancel:
            # Interrupt a skin swap after its first new mount. Every old effect
            # must stop, and the next field must still mount all six pieces.
            retired, kept = v["pieces"][:6], v["kept"][:]
            sim.interrupt_mount = True
            assert not sim.run("BuildOrb") and not sim.interrupt_mount
            assert all(r.deleted and not r.effect for r in retired)
            assert v["kept"] == kept and v["orb"].attached == 1
            effects_ok(sim)
            sim.run("PauseWorkers")
            sim.run("ClearField", False)
            assert sim.run("BuildOrb") and v["kept"] == kept and v["orb"].attached == 6
            shell_ok(sim)
        else:
            # A stray F6 cannot cancel a countdown. Internal cancellation must still clean up.
            v.update(phase=5,abort=False)
            sim.run("OnKeyDown", 117)
            assert not v["abort"] and not v["confirmExit"]
            v["abort"]=True
            sim.run("StartRolling")
            assert v["phase"] == 0 and not sim.scene
        sim.run("ClearField", True)
        effects_ok(sim)
    return {"course_hits": len(pending), "pending_inventory": 1, "queue_wrap": True,
            "scored_before_mount": 1, "score_once_after_travel": True, "f6_during_seed_ignored": True,
            "f6_before_start_ignored": True, "next_round_empty": True, "interrupted_swap_restored": 6}


def test_tiny_rolloff():
    """First identical props retire on independent pickup numbers, even when queued."""
    sim = Sim()
    sim.reset(0, orb=True)
    v = sim.state
    ball, chalk = INDEX["PoolBall02"], INDEX["Chalk01"]
    assert sim.run("TierOf", ball) == sim.run("TierOf", chalk) == 0
    assert sim.run("Longness", ball) == 0 and sim.run("Longness", chalk) > .9
    ends = []
    for order in range(1, 12):
        lo, hi = .30, .48
        for _ in range(12):
            v["diameter"] = f32((lo + hi) / 2)
            if sim.run("WearStep", ball, order) < 3:
                lo = v["diameter"]
            else:
                hi = v["diameter"]
        ends.append(round(lo * 1000))
        v["diameter"] = f32(.575)
        assert sim.run("WearStep", chalk, order) < 3
    assert len(set(ends)) == 11 and (min(ends), max(ends)) == (322, 463)
    sim.reset(0, orb=True)
    v["inbox"][:17] = [ball] * 17
    v.update(nextIn=17, acceptedHits=17, live=True)
    sim.stop_wait = .025
    sim.run("Collect", v["generation"])
    assert .325 < v["diameter"] < .326 and v["collected"] == v["earlyCredits"] == 17
    assert v["nextIn"] == v["nextOut"] and not any(v["credit"])
    assert [a for a in v["age"] if a] == [n for n in range(1, 18) if n != 11]
    shell_ok(sim)
    counts = []
    sim.stop_wait = .15
    for d, expected in [(.331139, 16), (.365, 11), (.401, 9), (.440, 4), (.465, 0)]:
        v["diameter"] = f32(d)
        for _ in range(30):
            sim.run("Surface", v["generation"])
        shell_ok(sim)
        assert v["shellCount"] == expected and v["sunk"] == 17 - expected
        for n, item in enumerate(v["kept"]):
            if item >= 0:
                assert v["burial"][n] == sim.run("WearStep", item, v["age"][n]) < 3
        counts.append([d, expected])
    return {"retirement_mm": sorted(ends), "queued": 17, "metres_and_visible": counts}


def test_score_cutoff():
    """Count once at pickup, even with slower visual mounts or a world transfer."""
    def queued(v, items):
        for item in items:
            i=v["nextIn"]
            assert (i+1)%40!=v["nextOut"] and not v["credit"][i]
            v["inbox"][i]=item
            v["nextIn"]=(i+1)%40
            v["acceptedHits"]+=1

    def empty(v):
        assert v["nextOut"]==v["nextIn"] and not any(v["credit"])
        assert v["processingItem"]==v["looseItem"]==-1 and not v["processingAt"]
        assert v["updates"]==v["collected"]==v["acceptedHits"]+v["earned"]-v["ignoredCities"]
        assert v["shellCount"]+v["sunk"]==v["collected"]
        assert v["wrong"]==v["lost"]==v["fxFailed"]==0

    # At 180 s a Full run had these 19 contacts queued behind pickup 109.
    # IDs 291..296 were temporary shelf slots. The displayed volume in the
    # snapshot has six decimal places, so only cm precision is material here.
    sim=Sim()
    sim.reset(6,timed=True)
    sim.run("StartRolling")
    v=sim.state
    v["shelfTier"]=[0]*64
    v["shelfTier"][35:41]=[4,5,3,5,5,4]
    v.update(nextIn=29,nextOut=29,initial=0,collected=109,updates=109,acceptedHits=109,
             diameter=f32(1.133245),volume=f32(1.455361),sunk=88,shellCount=20,processingItem=114)
    replay=[122,291,292,83,90,124,124,293,124,110,294,124,124,295,124,124,296,124,149]
    queued(v,replay)
    sim.now+=180.
    sim.run("UpdateClock",v["generation"])
    empty(v)
    assert v["phase"]==7 and v["clock"]==0 and v["nextOut"]==8
    assert v["collected"]==128 and v["resultCredits"]==19 and v["earlyCredits"]==0
    assert v["personal"]==v["records"][0]==131 and abs(v["diameter"]-1.31450)<.00001
    assert v["pickup"]==f"품목 {CAT[149]['name']:08X}"
    replay_m=v["diameter"]
    sim.run("SettleScore")
    empty(v)
    assert v["collected"]==128
    sim.reset(0,timed=True)
    assert not v["resultCredits"] and not v["acceptedHits"] and v["personal"]==131

    # Same swept segment just before, exactly on and just after the time limit.
    # Keep the clock worker idle so this probes the gap between HUD ticks.
    for delta,ok in ((179.875,True),(180.,False),(180.125,False)):
        sim=Sim()
        sim.reset(0,timed=True,orb=True)
        sim.run("StartRolling")
        v=sim.state
        v.update(yard=True,rx=0.,ry=0.,rz=v["radius"]+.6,courseCount=0,
                 pathSample=[100.,0.,v["radius"]+.6,1.,0.,90.,30.,1.,0.]+[0.]*18)
        sim.random_item=INDEX["PoolBall02"]
        assert sim.run("SpawnProp",0)
        v["fx"][0],v["fy"][0],v["fz"][0]=50.,0.,0.
        obj=v["props"][0]
        sim.now=v["stamp"]+delta
        sim.stop_wait=.033
        sim.run("ScanField",v["generation"])
        assert v["acceptedHits"]==int(ok) and bool(obj.deleted)==ok
        sim.now=v["stamp"]+180.25
        sim.run("UpdateClock",v["generation"])
        empty(v)
        assert v["collected"]==v["resultCredits"]==int(ok)
        assert v["phase"]==7 and v["elapsed"]==180.

    # A batch can be counted before the first mount gets a chance to run.
    # Test both ends of the ring, a half-full queue and the maximum 39 entries.
    for n in (1,3,4,6,19,39):
        for first in (0,37,39):
            sim=Sim()
            sim.reset(6,timed=True,orb=True)
            sim.run("StartRolling")
            v=sim.state
            v.update(nextOut=first,nextIn=first,rendering=True)
            items=([INDEX["Wrench02"],INDEX["CafeteriaTray"]]*20)[:n]
            queued(v,items)
            sim.stop_wait=.025
            sim.run("Collect",v["generation"])
            v["rendering"]=False
            paid=n if n>=4 else 1
            assert v["collected"]==paid and v["earlyCredits"]==(n if n>=4 else 0)
            assert v["processingAt"]==1 and v["processingItem"]==items[0]
            assert v["pickup"]==f"품목 {CAT[items[paid-1]]['name']:08X}"
            assert not v["shellCount"] and sum(bool(x) for x in v["credit"])==paid-1
            if n<39:
                queued(v,[INDEX["Bowl_03_Glass"]])
            sim.now=v["stamp"]+180.
            sim.run("UpdateClock",v["generation"])
            empty(v)
            assert v["collected"]==min(n+1,39)
            assert v["resultCredits"]==v["collected"]-paid
            assert v["phase"]==7
            sim.run("SettleScore")
            empty(v)

    # Real route code, simulated engine objects. Mount all six objects after a
    # transfer, keeping pickup indices instead of using the end-of-batch count.
    sim=FieldSim()
    sim.reset(6,orb=True)
    v=sim.state
    v.update(nextIn=37,nextOut=37,rendering=True,changed=True)
    pending=[INDEX["Wrench02"],INDEX["CafeteriaTray"]]*3
    queued(v,pending)
    sim.stop_wait=.025
    sim.run("Collect",v["generation"])
    v["rendering"]=False
    assert v["collected"]==6 and v["processingAt"]==1 and not v["shellCount"]
    sim.stop_wait=None
    sim.run("Transit",True,True)
    assert v["phase"]==6 and v["collected"]==6 and v["processingAt"]==1
    sim.stop_wait=.025
    sim.run("Collect",v["generation"])
    empty(v)
    assert v["age"][:6]==list(range(1,7)) and v["kept"][:6]==pending
    assert v["earlyCredits"]==6 and v["resultCredits"]==0
    shell_ok(sim)
    sim.run("ClearField",True)
    effects_ok(sim)

    # One last loose object has already transferred on a manual Scavenge finish.
    sim=Sim()
    sim.reset(6)
    v=sim.state
    v.update(live=True,earned=1,looseItem=INDEX["Bowl_03_Glass"],looseLabel="Personal bowl")
    sim.run("Finish")
    empty(v)
    assert v["pickup"]=="Personal bowl" and v["resultCredits"]==1 and v["phase"]==7

    # A unique city can also be waiting behind credited skyline pieces.
    for turns in range(3):
        sim=Sim()
        sim.reset(FINAL,timed=True,orb=True)
        v=sim.state
        city=INDEX["BostonLand"]
        model=INDEX["MetroCore"]
        queued(v,[model]*4+[city,city,model])
        sim.run("CreditWaiting",v["generation"])
        assert v["collected"]==4 and not v["won"]
        # The duplicate yields once. End while the next model is still waiting,
        # then exercise the same sequence with a second worker slice as well.
        for turn in range(turns):
            sim.stop_wait=.025
            sim.run("Collect",v["generation"])
            assert v["kept"].count(city)==1 and v["won"]
            assert v["collected"]==5+turn
            shell_ok(sim)
        sim.run("Finish")
        empty(v)
        assert v["collected"]==6 and v["won"] and v["ignoredCities"]==1
        assert v["resultCredits"]==2-turns
    return {"prior_count":109,"queued_at_zero":len(replay),"replay_count":128,"replay_m":replay_m,
            "cutoff_seconds":[179.875,180.,180.125],"ring_cases":18,"maximum_pending":39,
            "original_numbers_after_transfer":6,"late_loose_item":1,"duplicate_city_cases":3}


def test_clock():
    class ShortFade(Sim):
        dark=False
        def static(self, cls, fn, args):
            if cls.lower()=="ui" and fn=="IsMenuOpen" and args==["FaderMenu"]:
                return self.dark
            return super().static(cls,fn,args)
    trial=ShortFade()
    trial.stop_wait=.08
    trial.reset(0,timed=True)
    trial.run("StartRolling")
    state=trial.state
    state["yard"]=False
    pivot=trial.now
    for delta,dark,credited in ((1.,False,1.),(28.,True,1.),(29.,True,1.),(30.,False,1.),(31.,False,2.)):
        trial.now=pivot+delta
        trial.dark=dark
        trial.run("UpdateClock",state["generation"])
        assert state["elapsed"]==credited and state["clock"]==180-int(credited)
    sim = Sim()
    v = sim.state
    for size, notice in [(.18,""), (8.999,""), (9.,"Towns only"), (11.999,"Towns only"),
                         (12.,"Towns only"), (13.,"Towns only"), (23.99,"Towns only"), (24.,"F8  Resume map"), (649.99,"F8  Resume map"),
                         (650.,"F8  Resume map"), (25000.,"F8  Resume map")]:
        v["diameter"] = size
        assert sim.run("RouteNote").strip() == notice
    sim.stop_wait = .08
    sim.reset(0)
    sim.run("StartRolling")
    start = sim.now
    for elapsed, expected in ((.4, 0), (60.8, 60), (181.1, 181)):
        sim.now = start + elapsed
        sim.run("UpdateClock", v["generation"])
        assert v["clock"] == expected and v["phase"] == 6
    for t in range(len(GATES)):
        sim.reset(t, timed=True)
        sim.run("StartRolling")
        start = sim.now
        assert v["personal"] == 0 and v["clock"] == 180 and not v["finishQueued"]
        sim.run("ScoreItem", v["boundaries"][t])
        best = int(f32(f32(v["diameter"]*100)+f32(.50001)))
        old = v["records"][:]
        sim.now += 10
        sim.run("UpdateClock", v["generation"]-1)
        assert v["clock"] == 180 and v["elapsed"] == 0
        for elapsed, expected in ((.5, 180), (1., 179), (60., 120), (179.75, 1), (180., 0)):
            sim.now = start + elapsed
            sim.run("UpdateClock", v["generation"])
            assert v["clock"] == expected and v["phase"] == (7 if expected == 0 else 6)
        old[t] = best
        assert v["elapsed"] == 180 and v["records"] == old and v["personal"] == best
        assert "TIME ATTACK    03:00" in sim.messages[-2] and "Play again" in sim.messages[-1]
        # The next attempt is smaller. Its result cannot erase the previous best.
        sim.reset(t, timed=True)
        assert v["personal"] == best
        sim.run("StartRolling")
        sim.now += 202.75
        sim.run("UpdateClock", v["generation"])
        assert v["phase"] == 7 and v["clock"] == 0 and v["elapsed"] == 180
        assert v["records"] == old and v["personal"] == best
    sim.reset(FINAL, timed=True, orb=True)
    sim.run("StartRolling")
    consume(sim, INDEX["BostonLand"])
    assert v["won"] and not v["finishQueued"]
    sim.stop_wait = .08
    sim.now += 1.
    sim.run("UpdateClock", v["generation"])
    assert v["clock"] == 179 and v["phase"] == 6
    sim.reset(FINAL, timed=False, orb=True)
    sim.run("StartRolling")
    consume(sim, INDEX["BostonLand"])
    sim.run("UpdateClock", v["generation"])
    assert v["phase"] == 7 and v["records"] == old and v["personal"] == 0

    # A rejected route can hold busy for the first Finish call. The same clock
    # worker must retry once the request releases it instead of exiting at zero.
    class BusyClock(Sim):
        def static(self, cls, fn, args):
            if cls.lower() == "utility" and fn == "Wait" and math.isclose(args[0], .08, abs_tol=1.e-6):
                assert self.state["busy"] and self.state["finishQueued"] and self.state["clock"] == 0
                self.state["busy"] = False
            return super().static(cls, fn, args)

    retry = BusyClock()
    retry.reset(0, timed=True)
    retry.run("StartRolling")
    retry.state["busy"] = True
    retry.now += 180.
    retry.run("UpdateClock", retry.state["generation"])
    assert retry.state["phase"] == 7 and retry.state["records"][0] == 18
    assert "TIME ATTACK    03:00" in retry.messages[-2] and "Play again" in retry.messages[-1]
    return {"limit_s": 180, "separate_best_slots": len(old), "free_play_exceeds_limit": True,
            "boston_ends_free_play_only": True, "late_tick_clamped": True, "busy_finish_retried": True}


def test_yard_replay():
    class Replay(Sim):
        def __init__(self):
            super().__init__()
            self.state.update(changed=True, yard=True, place=13, pilot=0x14)
            self.in_yard = self.loaded = self.controls = True
            self.blocked = None
            self.turns = []
        def static(self, cls, fn, args):
            if cls.lower() == "scraprollroutes" and fn == "InYard":return self.in_yard
            if cls.lower() == "game" and fn == "IsMovementControlsEnabled":return self.controls
            if cls.lower() == "game" and fn == "IsVATSPlaybackActive":return self.blocked == fn
            return super().static(cls,fn,args)
        def method(self, obj, fn, args):
            if obj == 0x14:
                assert fn not in ("MoveTo","SetPosition")
                if fn == "GetParentCell":return 0x800
                if fn == "Is3DLoaded":return self.loaded
                if fn in ("IsDead","IsInScene","IsUnconscious","IsBleedingOut"):return self.blocked == fn
                if fn == "GetSitState":return int(self.blocked == fn)
                if fn == "SetAngle":
                    assert args[:2]==[0.,0.]
                    self.turns.append(args[2])
                    return
            if obj == 0x800 and fn == "IsAttached":return self.loaded
            return super().method(obj,fn,args)
    s=Replay()
    for flag,value in (("changed",False),("yard",False),("place",0),("place",12)):
        old=s.state[flag]
        s.state[flag]=value
        assert not s.run("YardReplay")
        s.state[flag]=old
    for flag in ("in_yard","loaded"):
        setattr(s,flag,False)
        assert not s.run("YardReplay")
        setattr(s,flag,True)
    for x,y,z in ((0,0,-140),(0,0,400),(12277,0,2),(0,-12277,0)):
        s.position=(x,y,z)
        assert not s.run("YardReplay")
    for x in (-12276,-3200,0,800,12276):
        for y in (-12276,-7000,0,7000,12276):
            s.position=(x,y,0)
            assert s.run("YardReplay") and s.run("FaceYard")
            expected=math.degrees(math.atan2(-x,-y))%360 if x or y else 0.
            assert abs(s.turns[-1]-expected)<.001
    for name in ("IsDead","IsInScene","IsBleedingOut","IsUnconscious","GetSitState","IsVATSPlaybackActive",None):
        s.blocked=name
        s.controls=name is not None
        assert not s.run("FaceYard")
    assert len(s.turns)==25
    return {"deck_points":25,"guard_cases":7,"ineligible":10,"actor_moves":0}


def test_home_return():
    """Use the actual ReturnHome and Landed bytecode with overlapping towns."""
    gate, town, room, room2 = 0xE079, 0x54BE9, 0x1E66, 0x2263E
    worlds = {gate:0x3C, town:0x54BD5, room:None, room2:None}
    class Home(Sim):
        def __init__(self, source, expected, arrives):
            super().__init__()
            self.target = expected
            self.cell = source
            self.state.update(home=Ref(0x34), homeWorld=worlds[expected],
                              homeInterior=None if worlds[expected] else expected)
            self.waits = self.moves = self.setpos = 0
            self.distance = 0.
            self.arrives = arrives
            self.blocked = False
            self.scene_end = None

        def static(self, cls, fn, args):
            if cls.lower()=="utility" and fn=="Wait":
                self.waits += 1
                if self.waits == self.scene_end: self.blocked = False
                if self.waits == self.arrives: self.cell = self.target
            return super().static(cls, fn, args)

        def method(self, obj, fn, args):
            if obj == 0x14 or obj is self.state.get("home"):
                if fn in ("GetPositionX", "GetPositionY", "GetPositionZ"):
                    return (20344., -11920., 607.)[("GetPositionX","GetPositionY","GetPositionZ").index(fn)]
                if fn == "GetParentCell": return self.cell if obj==0x14 else self.target
                if fn == "GetWorldSpace": return worlds[self.cell]
                if fn.lower() == "getdistance": return self.distance
                if fn == "Is3DLoaded": return True
                if fn == "IsDeleted" or fn == "IsDead": return False
                if fn == "IsInScene": return self.blocked
                if fn == "MoveTo":
                    assert obj==0x14 and args[0] is self.state["home"]
                    self.moves += 1
                    return
                if fn == "SetPosition":
                    assert obj==0x14 and args[:2] == [20344., -11920.]
                    self.setpos += 1
                    return
                if fn == "GetAngleZ": return 90.
                if fn == "SetAngle": return
            if obj in worlds:
                if fn == "IsInterior": return worlds[obj] is None
                if fn == "IsAttached": return True
            return super().method(obj, fn, args)

    for origin, target in ((town,gate), (gate,town), (room2,room), (gate,room), (room,town)):
        returning = Home(origin, target, 4)
        assert returning.run("ReturnHome")
        assert (returning.waits,returning.moves,returning.setpos)==(4,1,0)
        failed = Home(origin, target, 100)
        assert not failed.run("ReturnHome")
        assert (failed.waits,failed.moves,failed.setpos)==(45,1,0)
    same = Home(gate,gate,0)
    assert same.run("ReturnHome") and same.moves==0 and same.setpos==1
    far_room = Home(room,room,0)
    far_room.distance = 20644.
    assert far_room.run("ReturnHome") and not far_room.moves and far_room.setpos == 1
    far_exterior = Home(gate,gate,0)
    far_exterior.distance = 5204.
    assert far_exterior.run("ReturnHome") and far_exterior.moves == 1 and not far_exterior.setpos
    scene = Home(town,gate,1)
    scene.blocked = True
    assert not scene.run("ReturnHome") and not scene.moves and not scene.setpos
    assert scene.waits == 25
    brief = Home(town,gate,7)
    brief.blocked, brief.scene_end = True, 4
    assert brief.run("ReturnHome") and brief.moves == 1 and brief.waits == 7
    return {"overlapping_locations":5,"same_cell_without_warp":True,
            "far_room_without_warp": True, "far_exterior_keeps_streaming": True,
            "bounded_wait":45,"warp_retries":0,"scene_guard":True,
            "scene_limit":25,"brief_scene_returned":True}


def test_door_key():
    """Execute the rolling input and route handling. Only world changes are stubbed."""
    class Near(FieldSim):
        paused=False
        denied=0
        allowed=0
        def __init__(self):
            self.bound=[]
            self.visits=[]
            self.probes=[]
            super().__init__()
            self.state.update(phase=6,diameter=f32(1.),generation=8,collected=12)
        def static(self,cls,fn,args):
            if cls.lower()=="utility" and fn=="IsInMenuMode":return self.paused
            if cls.lower()=="scraprollroutes":
                if fn=="Contact":
                    assert self.state["busy"] and self.state["phase"]==6
                    self.probes.append(tuple(args))
                    return self.denied if args[1] else self.allowed
                if fn=="FollowContact":
                    assert args==[self.allowed,self.state["diameter"]]
                    assert self.state["phase"]==4 and self.state["busy"]
                    self.visits.append(args[0])
                    return True
                assert fn=="NameForRoute",fn
            return super().static(cls,fn,args)
        def method(self,obj,fn,args):
            if obj is self:
                if fn=="RegisterForKey":
                    self.bound.append(args[0])
                    return
                if fn in ("PauseWorkers","HideDisplay","LoadDisplay","ClearField"):
                    assert self.state["phase"]==4 and self.allowed!=0
                    return
                if fn=="ReadyField":return args[0]
                if fn=="StartRolling":
                    self.state.update(phase=6,busy=False)
                    return
            assert fn not in ("Activate","StartConversation","EnableActivate"),fn
            return super().method(obj,fn,args)
    s=Near()
    assert s.bound.count(69)==1 and 113 not in s.bound
    for flag in ("busy","confirmExit","abort","closing","workView","finishQueued","returningToMenu"):
        s.state[flag]=True
        s.run("OnKeyDown",69)
        s.state[flag]=False
    s.paused=True
    s.run("OnKeyDown",69)
    s.paused=False
    s.run("OnKeyDown",113)
    assert not s.probes and not s.visits
    for size,reported,text in ((1.,0,"No door nearby."),(2.9,10,"Too big. The Third Rail"),
                               (1.72,112,"Too big. Nuka-Town Market"),(9.,0,"Towns only.")):
        s.state.update(diameter=f32(size),info="")
        s.denied=reported
        s.run("OnKeyDown",69)
        assert s.state["info"].startswith(text),s.state["info"]
        assert not s.state["busy"] and s.state["phase"]==6
        assert s.state["collected"]==12 and s.state["generation"]==8 and not s.visits
    s.state.update(diameter=f32(.18))
    for target in (10,-10,100):
        s.allowed=target
        s.run("OnKeyDown",69)
        assert s.state["key"]==69 and s.state["phase"]==6 and not s.state["busy"]
    assert s.visits==[10,-10,100]
    last=len(s.probes)
    s.state.update(mapLevel=1,info="")
    s.run("OnKeyDown",69)
    assert len(s.probes)==last and s.state["info"].startswith("F8")
    return {"key":"E","interior":True,"town_exit":True,"size_feedback":True,
            "off_route_stays_put":True,"modal_guard":True,"miniature_hint":"F8"}


def test_missing_choice():
    """A missing menu never travels or quits. A real menu may stay open."""
    class Missing(FieldSim):
        visible=False
        paused=False
        late=None
        def static(self,cls,fn,args):
            if cls.lower()=="scraprollroutes" and fn=="ExtraCount":return 0
            if cls.lower()=="utility" and fn=="IsInMenuMode":return self.paused
            if cls.lower()=="ui" and fn=="IsMenuOpen" and args==["MessageBoxMenu"]:return self.visible
            return super().static(cls,fn,args)
        def method(self,obj,fn,args):
            if fn=="Show" and obj in (0x83B,0x83C,0x836,0x837):
                ticket=self.state["pendingChoice"]
                assert ticket>=5000
                if self.late:
                    self.run('OnTimer',self.late)
                    assert self.state["pendingChoice"]==ticket
                for self.visible,self.paused in ((True,False),(False,True),(True,True)):
                    self.now+=10.
                    self.run("OnTimer",ticket)
                    assert self.state["pendingChoice"]==ticket and self.state["confirmExit"]
                self.visible=self.paused=False
                self.now+=10.
                self.run("OnTimer",ticket)
                self.late=ticket
                assert not self.state["pendingChoice"] and not self.state["confirmExit"]
                assert self.state["stamp"]==self.now
                return 1
            if obj is self and fn in ("TravelRegion","LeaveForMenu","CloseScore"):
                raise AssertionError("A late modal answer took effect")
            return super().method(obj,fn,args)
    sim=Missing()
    for index,(phase,code) in enumerate(((6,119),(6,117),(7,117),(6,119)),1):
        sim.state.update(phase=phase,busy=False,confirmExit=False,abort=False,closing=False,diameter=270.)
        sim.run("OnKeyDown",code)
        assert not sim.state["busy"] and not sim.state["returningToMenu"]
        assert sim.state["phase"]==phase and sim.state["choiceRetries"]==index
    return {"late_answers_ignored":4,"deliberate_pauses":12}


def test_vault_hat():
    """The gate scene can play during free movement in the Vault 111 airlock."""
    item=0xFE001800
    class Gate(FieldSim):
        def __init__(self):
            super().__init__()
            self.stand=Ref(0x826)
            self.scene.add(self.stand)
            self.state.update(openingStep=4,phase=0,pilot=0x14,busy=False,helmet=item,
                              hatStand=self.stand,hatOffered=True,hatTaken=False,hatPrompt=False)
            self.equipped=False
            self.scene_playing=True
            self.deny=None
        def static(self,cls,fn,args):
            if cls.lower()=="game" and fn=="IsMovementControlsEnabled":return self.deny!="movement"
            if cls.lower()=="game" and fn=="IsVATSPlaybackActive":return self.deny=="vats"
            if cls.lower()=="utility" and fn=="IsInMenuMode":return self.deny=="menu"
            return super().static(cls,fn,args)
        def method(self,obj,fn,args):
            if obj==0x14:
                if fn=="GetParentCell":return 0xDD5F if self.deny=="cell" else 0x16D8
                if fn.lower()=="getdistance":return 225.01 if self.deny=="distance" else 183.39
                if fn=="Is3DLoaded":return self.deny!="unloaded"
                if fn=="IsDead":return self.deny=="dead"
                if fn=="IsInPowerArmor":return self.deny=="armor"
                if fn=="GetSitState":return 3 if self.deny=="chair" else 0
                if fn=="IsInScene":return self.scene_playing
                if fn=="IsEquipped":
                    assert args==[item]
                    return self.equipped
                if fn=="AddItem":
                    assert args==[item,1,True]
                    self.inventory[item]+=1
                    return
                if fn=="EquipItem":
                    assert args[:3]==[item,False,True] and self.inventory[item]==1
                    self.equipped=self.deny!="equip"
                    return
            return super().method(obj,fn,args)
    for code in (69,13):
        for blocked in ("distance","unloaded","dead","armor","chair","cell","movement","menu","vats"):
            sim=Gate()
            sim.deny=blocked
            sim.run("OfferPartyHat")
            sim.run("OnKeyDown",code)
            assert not sim.inventory and not sim.equipped and not sim.stand.deleted
            assert not sim.state["hatPrompt"] and not sim.state["takingHat"]
        sim=Gate()
        assert not sim.run("CanBegin")
        sim.run("OfferPartyHat")
        assert sim.state["hatPrompt"] and not sim.inventory and sim.guide_movies=={"ScrapRollHat"}
        sim.deny="distance"
        sim.run("OfferPartyHat")
        assert not sim.state["hatPrompt"] and not sim.guide_movies
        sim.deny=None
        sim.run("OfferPartyHat")
        assert sim.guide_movies=={"ScrapRollHat"}
        sim.deny="equip"
        sim.run("OnKeyDown",code)
        assert not sim.stand.deleted and sim.inventory[item]==1 and not sim.equipped and not sim.guide_movies
        sim.deny=None
        for _ in range(2):sim.run("OnKeyDown",code)
        assert sim.equipped and sim.inventory[item]==1 and sim.stand.deleted
        assert sim.state["hatTaken"] and sim.state["outfitOn"] and not sim.state["takingHat"]
        assert not sim.state["hatStand"] and not sim.run("CanBegin")
    return {"keys":2,"blocked":18,"retry":2,"scene_active":True}


def test_surface_retry():
    """An elevator scene can reclaim control between the check and placement."""
    class Landing(Sim):
        def __init__(self):
            self.timers=[]
            self.checks=self.placed=0
            self.orbs=[]
            self.ready=True
            super().__init__()
            self.timers.clear()
            self.position=(-88744.,90515.,8963.)
            self.state.update(openingStep=4,phase=0,pilot=0x14,busy=False)
        def static(self,cls,fn,args):
            if cls.lower()=="game" and fn=="IsMovementControlsEnabled":return True
            if cls.lower()=="game" and fn=="IsVATSPlaybackActive":return False
            if cls.lower()=="utility" and fn=="IsInMenuMode":return False
            return super().static(cls,fn,args)
        def method(self,obj,fn,args):
            if obj is self:
                if fn=="Installed":return True
                if fn=="LoadDisplay":return
                if fn=="StartTimer":
                    self.timers.append(args[1])
                    return
            if obj==0x1CC2A and fn=="IsStageDone":return self.ready and args[0] in (6,10)
            if obj==0x14:
                if fn=="GetParentCell":return 0xDEAD
                if fn=="GetWorldSpace":return 0x3C
                if fn=="Is3DLoaded":return True
                if fn=="IsInScene":
                    self.checks+=1
                    return self.checks==2
                if fn in ("IsDead","IsInPowerArmor"):return False
                if fn=="GetSitState":return 0
                if fn=="PlaceAtMe":
                    self.placed+=1
                    if self.placed==1:return None
                    self.orbs.append(Ref(0x810))
                    return self.orbs[-1]
            if obj in self.orbs and fn in ("SetScale","SetPosition","SetAngle","EnableNoWait"):
                if fn=="SetPosition":assert args==[-88518.,90385.,9030.]
                return
            return super().method(obj,fn,args)
    s=Landing()
    s.ready=False
    s.run("WatchStart")
    assert s.state["openingStep"]==4 and not s.placed and s.timers==[1]
    s.ready=True
    s.checks=0
    s.timers.clear()
    for attempts in (0,1):
        s.run("WatchStart")
        assert s.placed==attempts and not s.state["vaultSeen"] and not s.state["busy"]
        assert s.state["phase"]==0 and not s.state["beacon"] and s.timers==[1]
        s.timers.clear()
    s.run("WatchStart")
    assert s.state["phase"]==1 and s.state["openingStep"]==5 and s.state["vaultSeen"]
    assert s.placed==2 and s.state["beacon"] is s.orbs[0] and s.timers==[2]
    s.run("WatchStart")
    assert len(s.orbs)==1 and s.timers==[2]
    print("Surface retry passed for a late scene and one failed placement. One idle ball.")


def test_vault_path():
    """Check the scope of the two locks and prevent a proximity or early F6 start."""
    class Vault(FieldSim):
        def __init__(self):
            super().__init__()
            self.refs={0xA77B4:0xE4610,0xA6C09:0x3B,0xA6C08:0x4D9C1,0xA1693:0x244EE}
            self.disabled=set()
            self.locked={0xA6C08,0xA1693}
            self.blocked=set(self.locked)
            self.opened=set()
            self.zone=0x16D8
            self.approach=40.
        def method(self,obj,fn,args):
            if isinstance(obj,int) and obj in self.refs:
                if fn=="IsDeleted":return False
                if fn=="Is3DLoaded":return True
                if fn=="GetBaseObject":return self.refs[obj]
                if fn=="GetParentCell":return self.zone
                if fn=="IsDisabled":return obj in self.disabled
                if fn=="IsActivationBlocked":return obj in self.blocked
                if fn=="IsLocked":return obj in self.locked
                if fn=="GetOpenState":return 1 if obj in self.opened else 3
                if fn=="Disable":
                    assert obj in (0xA77B4,0xA6C09) and args==[False]
                    return self.disabled.add(obj)
                if fn in ("BlockActivation","Lock","SetOpen"):
                    assert obj in (0xA6C08,0xA1693)
                    if fn=="BlockActivation":
                        assert args==[False,False]
                        return self.blocked.discard(obj)
                    if fn=="Lock":
                        assert args==[False,False]
                        return self.locked.remove(obj)
                    assert obj not in self.locked and obj not in self.blocked and args==[True]
                    return self.opened.add(obj)
            if obj is self and fn in ("Summon","Menu"):
                self.transitions.append((fn,tuple(args)))
                return
            if obj==0x14 and fn.lower()=="getdistance":return self.approach
            if obj is self.state["beacon"] and fn=="Is3DLoaded":return True
            return super().method(obj,fn,args)
    test=Vault()
    for _ in range(2):assert test.run("ClearVaultPath")
    assert test.disabled=={0xA77B4,0xA6C09}
    assert test.opened=={0xA6C08,0xA1693} and not test.blocked and not test.locked
    trial=Vault()
    trial.zone=0xDEAD
    trial.refs[0xA77B4]=0xDEAD
    assert not trial.run("ClearVaultPath") and not trial.opened and 0xA77B4 not in trial.disabled
    for step in range(1,5):
        test.state.update(phase=0,openingStep=step)
        test.run("OnKeyDown",117)
        assert not test.transitions
    test.state.update(phase=1,openingStep=5,beacon=Ref(0x810),busy=False)
    test.run("Contact")
    assert not test.transitions and test.state["phase"]==1
    for code in (69,13):
        assert test.guide_movies=={"ScrapRollStart"}
        test.approach=246.
        test.run("Contact")
        assert not test.guide_movies
        test.run("OnKeyDown",code)
        assert not test.transitions
        test.approach=138.
        test.run("Contact")
        assert test.guide_movies=={"ScrapRollStart"}
        test.run("OnKeyDown",code)
        assert test.transitions.pop()==("Menu",())
    test.run("HideGuides")
    assert not test.guide_movies
    for timed,card in ((False,"ScrapRollKeys"),(True,"ScrapRollTimedKeys")):
        test.state.update(phase=6,timed=timed,yard=True)
        test.stop_wait=.24
        test.run("ControlGuide",test.state["generation"])
        assert test.guide_movies=={card}
        test.run("SetPrompt","ScrapRollDoor")
        assert test.guide_movies=={card,"ScrapRollDoor"}
        test.run("HideGuides")
        assert not test.guide_movies
    print("Vault 111 verified two doors, two marker groups, one explicit start and the F6 guard")


def test_dedicated():
    """Execute the real prompt, scoring and cleanup bytecode against mock engine calls."""
    class Session(FieldSim):
        editor=locked=blocked=False
        running=True
        stages={(0x1ED86,15),(0x160147,2025)}
        clock_pause=0
        menu_calls=0
        def static(self,cls,fn,args):
            if cls.lower()=="ui" and fn=="IsMenuOpen" and args==["LooksMenu"]:return self.editor
            if cls.lower()=="game":
                if fn=="IsMovementControlsEnabled":return not self.blocked
                if fn=="QuitToMainMenu":
                    assert self.state["returningToMenu"] and not self.state["changed"]
                    assert not self.scene and not self.effects and not self.state["activeEffects"]
                    assert self.state["phase"]==0 and not self.state["confirmExit"]
                    self.menu_calls+=1
                    return
            return super().static(cls,fn,args)
        def method(self,obj,fn,args):
            if obj in (0x1ED86,0x160147):
                if fn=="IsRunning":return self.running
                if fn=="IsStageDone":return (obj,args[0]) in self.stages
            if obj==0x14 and fn=="GetSitState":return int(self.locked)
            if fn=="Show" and obj in (0x836,0x837):
                assert self.state["busy"] and self.state["confirmExit"]
                # Extra key events cannot close, restart or travel through the modal.
                for code in (13,117,118,69,113,32):
                    self.run("OnKeyDown",code)
                assert not self.run("AcceptingContacts")
                self.now+=13.6
                self.clock_pause+=1
            if obj is self and fn=="ReturnHome":raise AssertionError("Loaded a home cell on quit")
            if obj is self and fn=="Summon":
                assert args==[False]
                self.transitions.append((fn,()))
                return
            return super().method(obj,fn,args)
    sim=Session()
    assert BUTTONS[0x836]==["No, keep playing","Yes, end round"]
    assert BUTTONS[0x837]==["No, go back","Yes, main menu"]
    valid=lambda:sim.run("MirrorReady",0x1ED86,0x160147)
    assert valid()
    for prop in ("editor","locked","blocked","running"):
        before=getattr(sim,prop)
        setattr(sim,prop,not before)
        assert not valid()
        setattr(sim,prop,before)
    stages=sim.stages
    for set_ in (set(),{(0x1ED86,15)},{(0x160147,2025)},stages|{(0x1ED86,30)}):
        sim.stages=set_
        assert not valid()
    for p in range(11):
        for lock in (True,False):
            if (p in (0,6,7) and not lock) or p==0:continue
            sim.state.update(phase=p,busy=lock,abort=False)
            sim.run("OnKeyDown",117)
            assert not sim.state["abort"] and sim.state["phase"]==p and not sim.transitions
    sim.state.update(phase=0,busy=False)
    sim.run("OnKeyDown",117)
    assert sim.transitions==[("Summon",())]
    for mode in range(3):
        sim=Session()
        sim.scored=[]
        sim.reset(0,timed=mode==1,orb=True)
        v=sim.state
        v.update(live=mode==2,changed=True,elapsed=37.38,clock=143 if mode==1 else 37,
                 home=Ref(9),site="Boston Common")
        consume(sim,v["boundaries"][0])
        sim.scene.add(v["home"])
        if mode==1:v["personal"]=v["records"][0]=45
        sim.answers=[(0x836,0),(0x836,1)]
        saved={k:v[k] for k in ("phase","generation","diameter","collected","clock","elapsed","orb","personal")}
        sim.run("OnKeyDown",117)
        assert all(v[k]==n for k,n in saved.items()) and sim.menu_calls==0
        assert not v["confirmExit"] and not v["busy"] and not sim.messages
        assert math.isclose(v["stamp"],sim.now,abs_tol=.00001)
        sim.now+=1.01
        sim.stop_wait=.08
        sim.run("UpdateClock",v["generation"])
        assert int(v["elapsed"])==38 and v["clock"]==(142 if mode==1 else 38)
        sim.stop_wait=None
        v.update(nextIn=1,nextOut=0)
        v["inbox"][0]=v["boundaries"][0]
        sim.run("OnKeyDown",117)
        assert not sim.answers and sim.menu_calls==1 and sim.clock_pause==2
        result=next(m for m in sim.messages if "SCRAP ROLL" in m)
        assert all(s in result for s in ("00:38","Boston Common","2 items","main menu"))
        assert ("EARLY FINISH" in result)==(mode==1) and "Best" not in result
        assert v["records"][0]==(45 if mode==1 else 0)
        sim.run("OnKeyDown",117)
        assert sim.menu_calls==1
    sim=Session()
    sim.reset(0)
    sim.run("Finish")
    sim.answers=[(0x837,0),(0x837,1)]
    sim.run("OnKeyDown",117)
    assert sim.menu_calls==0 and sim.state["phase"]==7
    sim.run("OnKeyDown",117)
    assert sim.menu_calls==1 and not sim.answers
    assert sum("SCRAP ROLL" in line for line in sim.messages)==1
    return {"mirror_guards":8,"idle_summon":True,"modes":3,"modal_keys_ignored":5,
            "confirmation_time_ignored":True,"no_partial_record":True,
            "scored_pending_contact":True,"quit_without_home_load":True,"menu_after_result":True}


def test_selection():
    sim = Sim()
    v = sim.state
    starts = [0, 3, 5, 8, 9, 11, 12]
    sizes = BUTTONS[0x831][:-1]
    assert len(starts) == len(set(starts)) == len(sizes) == 7
    assert sizes[-1].endswith("People") and GATES[starts[-1]]==2.9
    assert not ({0x832,0x835,0x838,0x839,0x83a} & BUTTONS.keys())
    for text, grade in zip(sizes, starts, strict=True):
        number, unit = text.split()[:2]
        metres = float(number)*{"m":1, "km":1000}[unit]
        assert math.isclose(metres,GATES[grade]), (text,grade)
    assert BUTTONS[0x830] == ["Free Play", "Time Attack", "Scavenge", "Main Menu"]
    assert BUTTONS[0x833][:2] == ["Here", "Scrap Yard"]
    labels = BUTTONS[0x833][:1] + BUTTONS[0x833][2:7] + BUTTONS[0x834][:7] + ["Scrap Yard"]
    labels[0] = "Current location"

    def menu(answers, cancelled=False):
        v.update(phase=1, abort=False, busy=False, returningToMenu=False, site="")
        sim.messages.clear()
        sim.answers = answers
        sim.transitions.clear()
        sim.run("Menu")
        assert not sim.answers and sim.transitions == ([("StopAll", ()),("QuitToMainMenu", ())] if cancelled else [("BeginRun", ())])
        assert v["returningToMenu"] == cancelled and not v["abort"]
        if not cancelled:
            assert v["phase"] == 4

    total = refused = 0
    for coast, nuka in ((False, False), (True, False), (False, True), (True, True)):
        sim.plugins = {name for name, on in (("DLCCoast.esm", coast), ("DLCNukaWorld.esm", nuka)) if on}
        for mode in range(3):
            for n, grade in enumerate(starts):
                size = [(0x831, n)]
                for site in range(14):
                    if site == 13:
                        route = [(0x833, 1)]
                    elif site < 6:
                        route = [(0x833, 0 if site == 0 else site+1)]
                    else:
                        route = [(0x833, 7), (0x834, site-6)]
                    diameter = GATES[grade]
                    blocked = ((site == 10 and not coast) or (site in (11, 12) and not nuka)
                               or (site in (4, 5, 10, 11) and diameter >= 650.)
                               or (site == 8 and diameter >= 9.)
                               or (site == 12 and diameter > 1.60)
                               or (site == 9 and diameter > 1.30))
                    if blocked:
                        route.append((0x833, 1))  # re-prompt, then choose the yard
                    menu([(0x830, mode)] + size + route)
                    assert v["timed"] == (mode == 1) and v["live"] == (mode == 2)
                    assert v["initial"] == grade and v["initialM"] == f32(GATES[grade])
                    assert len(sim.messages) == int(blocked), (grade, site, sim.messages)
                    chosen = 13 if blocked else site
                    assert v["place"] == chosen and v["site"] == labels[chosen], (site, v["site"])
                    total += 1
                    refused += int(blocked)
    back = {k: BUTTONS[k].index("Back") for k in (0x831, 0x833, 0x834)}
    menu([(0x830, 1), (0x831, 0), (0x833, 7),
          (0x834, back[0x834]), (0x833, back[0x833]), (0x831, back[0x831]),
          (0x830, 3), (0x837, 0), (0x830, 3), (0x837, 1)], cancelled=True)
    return {"modes": 3, "starting_diameters_m": [GATES[i] for i in starts], "locations": len(labels), "map_landings": 0,
            "dlc_combinations": 4, "cases": total, "blocked_and_reprompted": refused, "back_cancel": True}


def check_actor_trace(scene_type, template):
    """Compare late actor queries to the individual legs recorded on the drive."""
    sim = scene_type()
    sim.reset(12, orb=True)
    s = sim.state
    identity = (1., 0., 0., 0.)
    quarter = (.5, .5, .5, .5)
    r = s["radius"] + 18.

    def trace(points):
        s.update(traceHead=0, traceStart=0, traceEnd=0)
        for x, y, z, q in points:
            s.update(rx=x, ry=y, rz=z)
            s["pathSample"][:3] = (x, y, z)
            s["pathSample"][18:22] = q
            sim.run("TraceRoll")
        s["traceEnd"] = s["traceHead"]
        return (*points[0][:3], *points[-1][:3])

    def frame(x, y):
        return sim.run("BodyFrame", x, y, 0., 18., 128., *chord)

    def entry(hit, a, b, contact):
        # Seven bisections find the first intersecting endpoint within 1/128
        # of a leg. Test the stored quaternion at the returned position.
        assert hit and len(hit) == 7
        length = math.dist(a[:3], b[:3])
        t = math.dist(a[:3], hit[:3])/length
        assert 0 <= t <= 1 and contact-1.e-5 <= t <= contact+1./128.+1.e-5, hit
        assert math.dist(hit[:3], [x+(y-x)*t for x,y in zip(a[:3], b[:3])]) < 1.e-4
        sign = -1 if sum(x*y for x,y in zip(a[3], b[3])) < 0 else 1
        q = [(1.-t)*x + sign*t*y for x,y in zip(a[3], b[3])]
        assert abs(math.hypot(*hit[3:])-1.) < 1.e-6
        assert math.dist(hit[3:], [x/math.hypot(*q) for x in q]) < 1.e-6
        return (t-contact)*length

    a, b, c = (-320., 0., 64., identity), (320., 0., 64., quarter), (320., 640., 64., (0.,0.,1.,0.))
    chord = trace([a, b, c])
    assert sim.run("BodyHit", *chord, 0., 320., 0., 18., 128., s["radius"])
    assert frame(0., 320.) is None
    hit = frame(60., 31.)
    first = entry(hit, a, b, (380.-math.sqrt(r*r-31.*31.))/640.)
    second = entry(frame(320., 420.), b, c, (420.-r)/640.)
    # A receipt found after the bend still stores the first contact's pose.
    body = Ref(template["GetLeveledActorBase"])
    sim.sources[body] = dict(template, GetPositionX=60., GetPositionY=31.)
    sim.run("TestBody", body, s["generation"], *chord)
    assert s["actorSources"][0] is body and s["actorSeen"] == 1
    assert [s["pose"+k][0] for k in "WXYZ"] == [hit[3], -hit[4], -hit[5], -hit[6]]
    # Once a search consumes the trace, an idle pass sees only the last point.
    s["traceStart"] = s["traceEnd"]
    assert frame(60., 31.) is None and frame(320., 640.) == [*c[:3], *c[3]]
    chord = trace([a, (0., 0., 420., quarter), b])
    assert sim.run("BodyHit", *chord, 0., 0., 0., 18., 128., s["radius"])
    assert frame(0., 0.) is None
    top = (0., 0., 320., quarter)
    ground = (0., 0., 64., identity)
    chord = trace([top, ground])
    entry(frame(0., 0.), top, ground, (320.-128.-s["radius"])/256.)
    # A snap between cells must ignore everything along the old chord.
    # Contact at the new position still uses the destination rotation.
    destination = (3000., 0., 64., quarter)
    trace([(-3000., 0., 64., identity), destination])
    chord = (*destination[:3], *destination[:3])
    assert frame(0., 0.) is None and frame(-3000., 0.) is None
    assert frame(3000., 0.) == [*destination[:3], *quarter]
    chord = trace([ground]*65)
    assert s["traceHead"] == 1 and frame(0., 0.) == [*ground[:3], *identity]
    assert frame(r+1., 0.) is None
    # At t = 1/2 the two signed copies of this nonidentity orientation
    # cancel unless the interpolator follows the short quaternion arc.
    p = (-240., 0., 64., quarter)
    q = (240., 0., 64., tuple(-v for v in quarter))
    chord = trace([p, q])
    antipodal = frame(r-.001, 0.)
    entry(antipodal, p, q, (240.-.001)/480.)
    assert antipodal == [0., 0., 64., *quarter]

    # Slot 63 to slot 0 is a continuous segment across the circular buffer.
    points = [((i-63)*320., 0., 64., identity if i < 64 else quarter) for i in range(68)]
    chord = trace(points)
    assert s["traceHead"] == 68 and len(s["tracePosX"]) == 64
    assert frame(points[2][0], 0.) is None
    assert frame(points[15][0], 0.) is not None
    s["traceStart"] = 64
    assert frame(points[62][0], 0.) is None
    entry(frame(130., 0.), points[63], points[64], (130.-r)/320.)
    assert frame(points[-1][0], 0.) is not None
    return dict(bend_chord_rejected=True, first_contact_error_units=[round(first,4), round(second,4)],
                delayed_pose=True, jump_cleared=True, discontinuity_skipped=True,
                stationary_samples=1, antipodal=True, wrapped_frames=68)


def check_actor_grace(scene_type, template):
    """An early roach follows tier wear. A later one uses its pickup diameter."""
    limits = []
    for grade, limit in ((5, .92*(1.79+1.55*.55)), (12, 2.9*1.45), (14, .92*4.9)):
        sim = scene_type()
        sim.reset(grade, orb=True)
        s = sim.state
        at = s["diameter"]
        center = (0., 0., 32.)
        s.update(rx=0., ry=0., rz=32.)
        s["pathSample"][:3] = center
        sim.run("TraceRoll")
        s["traceEnd"] = s["traceHead"]
        body = Ref(0x475DF)
        sim.sources[body] = dict(template, GetRace=0x4716C, GetLeveledActorBase=body.form,
                                 GetWidth=32., GetLength=64., GetHeight=35.)
        sim.run("TestBody", body, s["generation"], *center, *center)
        assert s["actorFirstSize"][0] == at == f32(GATES[grade])
        assert s["actorGrades"][0] == 5 and sim.run("PickSlot", 384) == 0
        s["diameter"] = f32(at+.001)
        sim.run("ScanActors", s["generation"])
        assert s["inbox"][0] == 384 and s["actorFirstSize"][0] == at
        for step, cut in enumerate((.81, .93, 1.)):
            if limit*cut <= at:
                continue
            for delta, expected in ((-.001, step), (.001, step+1)):
                s["diameter"] = f32(limit*cut+delta)
                assert sim.run("WearStep", 384, 1) == expected, (grade, cut, delta)
                assert sim.run("Retired", 384) == (expected == 3)
        assert s["actorFirstSize"][0] == at and sim.run("PickSlot", 384) == -1
        limits.append(round(limit, 5))
    return dict(roach_limits_m=limits, preserved_while_queued=True)


def check_actor_spacing(scene_type, template):
    """Rotate a contact onto the same patch of ball for two or three actors."""
    class Holder(Ref):
        pass

    class BodyScene(scene_type):
        # Exercise DisplayBody's live, created actor path. Only the temporary
        # attachment holder can receive position, rotation and scale writes.
        def method(self, obj, fn, args):
            if obj == 0x14 and fn == "GetParentCell":
                return 42
            if obj in self.sources:
                if fn == "SetRestrained":
                    assert obj.restrained != args[0]
                    obj.restrained = args[0]
                    return True
                if fn == "PlaceAtMe":
                    assert args == [PIVOT, 1, False, True, True] and obj.restrained
                    holder = Holder(PIVOT)
                    holder.disabled, holder.source = True, obj
                    self.scene.add(holder)
                    return holder
                if fn == "AttachTo":
                    holder, = args
                    assert holder.source is obj and holder.ready and obj.parent is None
                    assert holder.origin == tuple(self.sources[obj]["GetPosition"+k] for k in "XYZ")
                    assert holder.angle == (0., 0., 0.)
                    obj.parent = holder
                    return
            if obj is self.state.get("pivotRoot") and fn in ("GetPositionX", "GetPositionY", "GetPositionZ"):
                return obj.origin["XYZ".index(fn[-1])]
            if isinstance(obj, Holder):
                assert obj in self.scene and not obj.deleted
                if fn in ("SetPosition", "SetAngle"):
                    assert obj.parent is None and all(map(math.isfinite, args))
                    setattr(obj, "origin" if fn == "SetPosition" else "angle", tuple(args))
                    return
                if fn == "EnableNoWait":
                    assert obj.disabled and args == [False]
                    obj.disabled = False
                    return
                if fn == "SetScale":
                    assert not obj.scales and args[0] > 0 and not obj.parent
                    obj.scales.append(args[0])
                    return
                if fn == "AttachTo":
                    assert obj.source.parent is obj and not obj.parent and args == [self.state["orb"]]
                    obj.parent = args[0]
                    return
                if fn == "Delete":
                    assert obj.source.parent is obj and not obj.source.restrained
                    obj.source.parent = None
            return super().method(obj, fn, args)

    def unit(v):
        length = math.hypot(*v)
        return tuple(x/length for x in v)

    def dot(a, b):
        return sum(x*y for x, y in zip(a, b, strict=True))

    def cross(a, b):
        return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

    def rotate(q, v):
        t = tuple(2*x for x in cross(q[1:], v))
        return tuple(a+q[0]*b+c for a, b, c in zip(v, t, cross(q[1:], t)))

    def placed(angle, v):
        # Native Euler convention Rx(-x) Ry(-y) Rz(-z).
        p = list(v)
        for i, j, a in ((0, 1, angle[2]), (2, 0, angle[1]), (1, 2, angle[0])):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            p[i], p[j] = c*p[i]+s*p[j], c*p[j]-s*p[i]
        return p

    identity = (1., 0., 0., 0.)
    cases = [((1., 0., 0.), [identity]*2),
             ((0., 0., 1.), [(0., 1., 0., 0.)]*3),
             ((0., 0., -1.), [unit((1., 0., 1., 0.))]*3),
             (unit((3., -2., 1.)), [identity, unit((1., 1., 0., 0.)), unit((3., 1., -2., 4.))])]
    angles, alignments, errors = [], [], []
    for target, frames in cases:
        sim = BodyScene()
        sim.reset(12, orb=True)
        s = sim.state
        center = tuple(s["r"+k] for k in "xyz")
        radius = s["radius"]
        stock = list(zip(*(s["stock"+k] for k in "XYZ"), strict=True))
        normals = []
        def support(direction):
            # Rotate this local direction to world down and sample the live arms.
            x, y, z = unit(direction)
            q = unit((1.-z, -y, x, 0.)) if z < .99999999 else (0., 1., 0., 0.)
            sample = s["pathSample"][:]
            sample[18:22] = map(f32, q)
            return sim.execute(MOTION_SCRIPT, "Support", [sample, radius, s["lever"], s["radOffset"],
                                                        s["socketsX"], s["socketsY"], s["socketsZ"]])
        for ix, q in enumerate(frames):
            s["pathSample"][18:22] = map(f32, q)
            world = rotate(q, target)
            # The third contact is a low crawler. Its feet sit closer to its center.
            high, thick, span = (35., 24., 64.) if ix == 2 else (128., 18., 128.)
            middle = high*(.32 if ix == 2 else .5)
            x, y, z = (f32(a+90.*b) for a, b in zip(center, world))
            body = Ref(0x1D966 if ix == 2 else template["GetLeveledActorBase"])
            body.restrained = False
            row = sim.sources[body] = dict(template, GetFormID=0x10100+ix, GetLeveledActorBase=body.form,
                IsCreated=True, IsAIEnabled=True, GetParentCell=42, GetAngleZ=37.+ix*53.,
                GetPositionX=x, GetPositionY=y, GetPositionZ=f32(z-middle))
            if ix == 2:
                row.update(GetRace=0x1D810, GetWidth=32., GetLength=64., GetHeight=high)
            sim.run("TestBody", body, s["generation"], *center, *center)
            sim.run("ScanActors", s["generation"])
            item = s["inbox"][ix]
            assert item == 384+ix and s["actorSources"][ix] is body
            sim.run("AttachItem", item)
            slot = s["kept"].index(item)
            holder = s["pieces"][slot]
            assert body.parent is holder and holder.parent is s["orb"]
            normal = tuple(s["normal"+k][ix] for k in "UVH")
            errors.append(abs(math.hypot(*normal)-1.))
            assert errors[-1] < 2.e-6
            if not normals:
                assert math.dist(normal, target) < 2.e-6
            for prev in normals:
                cosine = dot(unit(prev), unit(normal))
                assert cosine < .82, (prev, normal)
                angles.append(math.degrees(math.acos(cosine)))
            normals.append(normal)
            assert tuple(s["sockets"+k][slot] for k in "XYZ") == normal
            assert math.dist(normal, stock[slot]) > .05 and s["radOffset"][slot] == 1.
            assert .039999 <= s["lever"][slot] == s["bodyRise"][ix] <= .460001
            assert math.isclose(support(normal), radius*s["lever"][slot], abs_tol=.0003)
            assert abs(support(tuple(-v for v in normal))) < .0003
            # Both the stored inverse quaternion and actual holder angles must
            # preserve the source's right, forward and up axes at pickup time.
            pose = tuple(s["pose"+k][ix] for k in "WXYZ")
            assert abs(math.hypot(*pose)-1.) < 2.e-6 and s["bodyYaw"][ix] == row["GetAngleZ"]
            for axis in ((1.,0.,0.), (0.,1.,0.), (0.,0.,1.)):
                v = placed((0., 0., row["GetAngleZ"]), axis)
                for local in (rotate(pose, v), placed(holder.angle, v)):
                    alignments.append(dot(v, rotate(q, local)))
                    assert abs(1.-alignments[-1]) < 2.e-6
            fit = min(1., 1.04*radius/span)
            assert math.isclose((holder.scales or [1.])[0], fit, rel_tol=2.e-6)
            up = placed(holder.angle, (0.,0.,1.))
            exposure = 0. if ix == 2 else .52*thick*fit
            midpoint = [(a-b+middle*fit*u)/radius for a,b,u in zip(holder.origin, center, up)]
            assert math.dist(midpoint, [t*(1.+exposure/radius) for t in normal]) < 5.e-6
        assert s["actorMounts"] == s["actorLive"] == len(frames)
        sim.run("ClearField", True)
        assert list(zip(*(s["sockets"+k] for k in "XYZ"), strict=True)) == stock
        assert not any(s["lever"]) and all(abs(support(n)) < .0003 for n in normals)
        assert s["actorReleases"] == len(frames) and not sim.ledger and not sim.hidden and not sim.scene
        assert all(not (r.parent or r.restrained or r.deleted or r.disabled) for r in sim.sources)
    return dict(groups=len(cases), mounts=sum(len(group) for _, group in cases),
                pairs=len(angles), min_separation_deg=round(min(angles), 4),
                max_normal_error=round(max(errors), 9), min_pose_dot=round(min(alignments), 8),
                directional_support=True, sockets_restored=True)


def test_actor_contacts():
    """Exercise live receipt IDs, body gates and transfer on real compiled calls."""
    class Scene(Sim):
        def __init__(self):
            self.ledger=[]
            self.sources={}
            self.hidden=set()
            super().__init__()
        def method(self,obj,fn,args):
            if obj==0x864:
                if fn=="HasForm":return args[0] in self.ledger
                if fn=="AddForm":
                    assert args[0] not in self.ledger
                    self.ledger.append(args[0])
                    return
                if fn=="GetSize":return len(self.ledger)
                if fn=="GetAt":return self.ledger[args[0]]
                if fn=="Revert":
                    self.ledger.clear()
                    return
            if isinstance(obj, Ref) and obj in self.sources:
                row=self.sources[obj]
                if fn=="SetAlpha":
                    if args[0]==0:self.hidden.add(obj)
                    else:self.hidden.discard(obj)
                    return
                if fn in row:return row[fn]
                raise AssertionError(("Unexpected original actor modification",fn,args))
            return super().method(obj,fn,args)
    sim=Scene()
    sim.reset(12,orb=True)
    s=sim.state
    assert s["actorBridge"]==1 and len(LISTS[0x863])==31
    assert not LISTS[0x864] and not LISTS[0x865]
    assert not {"Walker","Worker","WorkerB","Roach","Mole"} & set(INDEX)
    assert {0x811,0x812,0x816,0x817,0x81a}.isdisjoint(m&0xffffff for m in MODELS)
    for race,span,gate in [(0x4716c,64,.92),(0x1d810,64,1.72),(0x13746,128,2.9),
                           (0xABCD,192,4.35),(0x2ABC12,24,.54375)]:
        for scale in (.4,1.,1.5,3.):
            assert math.isclose(sim.run("BodyGate",race,float(span),scale),gate*scale,rel_tol=1e-6)
    for race,gate,low,high in [(0x4716c,.92,.50,1.15),(0x1d810,1.72,.90,1.20),(0x13746,2.90,.90,1.10)]:
        for size in (low,(low+high)/2,high):
            assert math.isclose(sim.run("BodyGate",race,64.,size),gate,rel_tol=1e-6)
        for size in (low-.01,high+.01):
            assert math.isclose(sim.run("BodyGate",race,64.,size),gate*size,rel_tol=1e-6)
    for height in (2.,65.,180.):
        assert sim.run("BodyHit",-220.,0.,height,220.,0.,height,0.,19.,0.,6.,190.,14.)
        assert not sim.run("BodyHit",-220.,0.,height,220.,0.,height,0.,25.,0.,6.,190.,14.)
    assert not sim.run("BodyHit",-220.,0.,30.,220.,0.,30.,0.,0.,80.,6.,190.,14.)
    assert sim.run("BodyHit",0.,0.,-110.,0.,0.,300.,0.,0.,80.,6.,90.,14.)
    # The closest XY approach misses both caps. Oblique travel still makes contact.
    for a,b in [(270.,198.),(-142.,-70.)]:
        for first,last in [(a,b),(b,a)]:
            assert sim.run("BodyHit",-65.,0.,first,65.,0.,last,0.,0.,0.,18.,128.,101.5)
            assert not sim.run("BodyHit",-65.,55.,first,65.,55.,last,0.,0.,0.,18.,128.,101.5)
    s.update(rx=0.,ry=0.,rz=101.,stepX=0.,stepY=1.,pathSample=[0.]*26)
    s["pathSample"][18]=1.
    ref=Ref(0x1C88A5)
    sim.sources[ref]=dict(IsDisabled=False,IsDeleted=False,Is3DLoaded=True,GetValue=0.,
        GetScale=1.,GetWidth=44.,GetLength=28.,GetHeight=128.,GetRace=0x13746,IsDead=False,
        GetPositionX=0.,GetPositionY=0.,GetPositionZ=0.,GetDisplayName="정착민",GetFormID=0x0012BCDE,
        GetLeveledActorBase=0x1C88A5,GetAngleZ=82.,IsSneaking=True,IsWeaponDrawn=False)
    def touch():
        sim.run("TestBody",ref,s["generation"],-180.,0.,101.,180.,0.,101.)
    for key,value in (("IsDisabled",True),("IsDeleted",True),("Is3DLoaded",False),("GetValue",1.),("GetScale",1.5)):
        prev=sim.sources[ref][key]
        sim.sources[ref][key]=value
        touch()
        sim.sources[ref][key]=prev
    assert not s["actorSeen"]
    touch()
    touch()
    assert s["actorSeen"]==1 and s["actorSources"].count(ref)==1
    sim.run("ScanActors",s["generation"])
    idx=s["inbox"][0]
    assert idx==384 and sim.run("TierOf",idx)==12 and sim.run("SpanOf",idx)==128.
    assert s["actorHits"]==s["acceptedHits"]==1 and s["inboxTitles"][0]=="정착민"
    assert s["actorCrouch"][0] and math.isclose(s["bodyYaw"][0],82.)
    sim.run("ClearActors",False)
    assert s["actorSources"][0] is ref and s["inbox"][0]==idx and s["actorGrades"][0]==12
    s["actorBodies"][0]=ref
    sim.run("ConfirmBody",idx)
    sim.run("ReleaseBody",idx,False)
    assert s["actorSources"][0] is ref and sim.ledger==[ref] and ref in sim.hidden
    sim.run("ReleaseBody",idx,True)
    assert not any(s["actorSources"]) and not any(s["actorBases"])
    touch()
    assert s["actorSeen"]==1 and s["actorHits"]==1
    sim.run("ClearActors",True)
    assert not sim.hidden and not sim.ledger and not ref.deleted and not ref.disabled
    template=sim.sources[ref]
    assert sim.run("CellActorKey",0)==0x1000 and sim.run("CellActorKey",385)==0x1181
    assert sim.run("CellActorKey",-1)==sim.run("CellActorKey",0xf000)==0
    for k in (-1,254):assert sim.run("WorldActorKey",k,0.,0.)==0
    for x in (-524289.,524288.):
        assert sim.run("WorldActorKey",3,x,0.)==sim.run("WorldActorKey",3,0.,x)==0
    positions=[-524288.,-4096.5,-4096.,-.5,0.,4095.5,4096.,524287.]
    for world in (0,2,9,253):
        for x in positions:
            for y in positions:
                expected=(world+1)*65536+(math.floor(x/4096)+128)*256+math.floor(y/4096)+128
                assert sim.run("WorldActorKey",world,x,y)==expected
    return {"zone_keys":266,"gates":35,"collision_cases":16,"duplicate_filter":True,"transfer_retained":True,
            "original_restored":True,"spacing":check_actor_spacing(Scene,template),
            "trace":check_actor_trace(Scene,template),"growth_grace":check_actor_grace(Scene,template)}


def main():
    checks = {}
    for fn in (test_data, test_actor_contacts, test_projection, test_shells, test_growth, test_map_scale, test_skin_layers, test_city_approach, test_map_contacts,
               test_retention, test_district_retention, test_same_model_batches, test_large_run,
               test_trees, test_anchor, test_sweep,
               test_native_sweep, test_street, test_scavenge, test_camera, test_recenter, test_hud_sync, test_takeoff, test_wait_view, test_supervision, test_field_queue, test_tiny_rolloff, test_score_cutoff, test_clock, test_yard_replay, test_home_return, test_selection, test_vault_path, test_surface_retry, test_vault_hat, test_door_key, test_missing_choice, test_dedicated):
        checks[fn.__name__[5:]] = fn()
    assert all(path.read_bytes() == RAW[k] for k, path in FILES.items()), "Build changed mid-test. Rerun."
    report = {
        "method": "Offline Papyrus bytecode execution with simulated engine calls",
        "scope": "Logic only. No game, rendering, physics, disk saves or wall-clock scheduling.",
        "sha256": {path.name: sha256(RAW[k]).hexdigest() for k, path in FILES.items()},
        "checks": checks,
        "functions_executed": {script.name: sorted(fn for name, fn in CALLS if name == script.name)
                               for script in (RUN, DATA, ROUTES, DRIVE, HUD_SCRIPT, MOTION_SCRIPT)},
    }
    body = json.dumps(report, indent=2) + "\n"
    target = ROOT / "qa/mechanics.json"
    if not target.exists() or target.read_text("utf8") != body:
        target.write_text(body, encoding="utf8", newline="\n")
    print(json.dumps(checks, indent=2))


if __name__ == "__main__":
    main()
