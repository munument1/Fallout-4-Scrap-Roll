"""Generate the all-Papyrus picker and room router from verified installed master data."""
from pathlib import Path
import math
import mmap
from functools import cache
import shutil
import subprocess
import tempfile

from build import HERE, ROOT, Pex, CAPRICA, OUTPUT, clean, declarations
from build_arcade import EXTRA_API, OUT, script as arcade_script, sha, verify_pex, verify_plugin
from routes import ENTRIES, generate
from survey import STARTS, CASTLE, records, key, readrows, REC, DATA

NAME = "ScrapRollRoutes"
STARLIGHT_SHIFT = (-94.0, -85.0, 8.0, 338.0)
CASTLE_SHIFT = (-64.0, 1088.0, 44.0, 0.0)
TOWN_LIMIT = 650  # Exclusive diameter in metres, shared by the picker, doors and notifications.
PSC = HERE / (NAME + ".psc")
PEX = OUT / "Scripts" / (NAME + ".pex")
ADDON = {"Fallout4":0, "DLCCoast":1, "DLCNukaWorld":2}
APIS = {**EXTRA_API, "ObjectReference":EXTRA_API["ObjectReference"]+
        " GetParentCell GetWorldSpace GetPositionX GetPositionY GetPositionZ",
        "Cell":"IsInterior IsAttached","WorldSpace":"", "Utility":"Wait","Debug":"Notification"}
FUNCTIONS = {"Count","Slot","Label","Lookup","Anchor","PairOpen","RangeSquared","Landed","MovePlayer",
             "Allowed","Jump","Go","GoAtSize","Escape","Emergency","Candidate","Nearest","NameForRoute","RouteLabel","Door",
             "Route","FollowRoute","RouteChoice","Contact","FindRoute","AtEntrance","FollowContact","UseRoute","MapCell","InMap","ToMap",
             "RegionName","RegionalLanding","Region","ExtraCount"}

def fid(n):
    return f"0x{int(n,16) & 0xFFFFFF:06X}" if isinstance(n,str) else f"0x{n & 0xFFFFFF:06X}"

def castle_landing():
    """Verify the heading and the open ground north of the roofed passage."""
    db = records("Fallout4")
    mark, heading, road = (db[key(i)] for i in (0x2BCA5, CASTLE, 0xAB334))
    assert mark["e"] == "CastleMapMarkerRef" and mark["label"] == "The Castle"
    assert mark["base"] == key(0x10) and road["id"] in mark["links"]
    assert heading["sig"] == "REFR" and heading["e"] == "DN133_TheCastleCourtyardFastTravelMarker"
    assert heading["base"] == key(0x34) and int(heading["fl"], 16) & 0xC20 == 0x400
    assert not {"XESP", "VMAD", "XLOC", "XOWN", "XTEL"} & heading.keys()
    assert heading["w"] == mark["w"] == road["w"] == key(0x3C)
    assert math.dist(heading["p"][:2], road["p"][:2]) > 7000.
    cell, nav = db[key(0xE189)], db[key(0x237AC2)]
    assert cell["e"] == "TheCastleExt" and nav["c"] == cell["id"] and nav["w"] == cell["w"] == key(0x3C)
    x,y,z = (heading["p"][i] + CASTLE_SHIFT[i] for i in range(3))
    assert cell["grid"] == (math.floor(x/4096), math.floor(y/4096)) == (11, -12)
    (ax,ay,az), (bx,by,bz), (cx,cy,cz) = nav["support"]
    det = (bx-ax)*(cy-ay) - (by-ay)*(cx-ax)
    u = ((x-ax)*(cy-ay) - (y-ay)*(cx-ax)) / det
    v = ((bx-ax)*(y-ay) - (by-ay)*(x-ax)) / det
    floor = az + u*(bz-az) + v*(cz-az)
    assert min(u, v, 1-u-v) > 0 and 8. < z-floor < 14.
    return (x, y, z, floor)

def delta(k, n):
    return f"{k} {'-' if n >= 0 else '+'} {abs(n):.4f}"

def choose(options, indent=4):
    space = " "*indent
    return "\n".join(space+("If " if i==0 else "ElseIf ")+cond+"\n"+
                     "\n".join(space+"    "+line for line in action.splitlines())
                     for i,(cond,action) in enumerate(options)) + "\n"+space+"EndIf"

# These markers supply coordinates only. Never activate a boat, monorail or quest trigger.
# Each mainland departure leads to the existing verified town landing in STARTS.
MAINLAND = {
    "DLCCoast": ((0x0100E290, "DLC03BoatActivatorCommonwealthRef", 2600., 520.),),
    "DLCNukaWorld": ((0x0100ADB6, "DLC04TransitCenterMapMarkerRef", 2400., 500.),
                     (0x0100ADB7, "DLC04TransitCenterMapMarkerHeadingRef", 1900., 500.)),
}

@cache
def departure_points(file):
    ids = {r[0] for r in MAINLAND[file]}
    with (DATA / (file + ".esm")).open("rb") as h, mmap.mmap(h.fileno(), 0, access=mmap.ACCESS_READ) as f:
        rows = {int(r["id"], 16): r for r in readrows(f, REC.unpack_from(f)[1]+24, len(f), ids)}
    assert ids == rows.keys()
    points = []
    for uid, edid, radius, z_range in MAINLAND[file]:
        r = rows[uid]
        assert r["sig"] == "REFR" and r["e"] == edid and r["w"] == "0000003C"
        assert not int(r["fl"], 16) & 0x820 and all(math.isfinite(v) for v in r["p"])
        points.append((*r["p"][:3], radius, z_range))
    return tuple(points)

def mainland_entry(file, dest, route):
    conditions = []
    for x, y, z, radius, z_range in departure_points(file):
        conditions.append(f'(RangeSquared({delta("x",x)}, {delta("y",y)}) <= {radius**2:.1f} '
                          f'&& z >= {z-z_range:.4f} && z <= {z+z_range:.4f})')
    return (f'If ({" || ".join(conditions)}) && Game.IsPluginInstalled("{file}.esm")\n'
            f'    If reportBlocked || Allowed({dest}, diameter)\n'
            f'        fallback = {route}\n    EndIf\nEndIf')

def market_exit():
    """Use the vanilla east landing without relying on the quest-controlled door."""
    db = records("DLCNukaWorld")
    heading = db["01049116"]
    outside, inside = db["01054207"], db["010549F7"]
    assert heading["base"] == "00000034" and heading["e"] == "DLC04ColaCarsMapMarkerHeadingRef"
    assert heading["w"] == outside["w"] == "0100290F" and inside["w"] == "01053C58"
    assert int(heading["fl"],16)&0xC20 == 0x400 and not set(heading)&{"XESP","VMAD","XLOC","XOWN"}
    assert outside["XTEL"] == inside["id"] and inside["XTEL"] == outside["id"]
    assert math.dist(inside["to"][:3],(2002.3896,-18717.9746,472.0185)) < .02
    # Step out of the doorway. Keep the return within the east market door's contact radius.
    landing = [inside["to"][0]+192.,inside["to"][1],inside["to"][2]+6.]
    assert math.dist(landing[:2],(478.,-18702.))<1800.
    assert all(math.floor(landing[i]/4096)==math.floor(heading["p"][i]/4096) for i in (0,1))
    delta = [landing[k]-heading["p"][k] for k in range(3)]
    return (f'MovePlayer({fid(heading["id"])}, 0x34, {fid(heading["w"])}, 0x000000, 2, true, '
            f'{delta[0]:.4f}, {delta[1]:.4f}, {delta[2]:.4f}, 110.0)')

def within(point, radius, height):
    """One contact disk around a gate, travel marker or an exterior landing."""
    x, y, z = point[:3]
    span = radius if isinstance(radius, str) else f"{radius*radius:.1f}"
    return (f'(z >= {z-height:.4f} && z <= {z+height:.4f} && '
            f'RangeSquared({delta("x",x)}, {delta("y",y)}) <= {span})')

def door_contact(number, cap, pair, outer, landing):
    # The Mole Rat Den, in particular, places the player away from the door
    # mesh. Test the two distinct points instead of widening every doorway.
    tests = []
    for x,y,z in (outer[:3],landing[:3]):
        tests.append(f"""If z >= {z-170.:.4f} && z <= {z+170.:.4f}
    dist = RangeSquared({delta("x",x)}, {delta("y",y)})
    If dist <= reach && dist < closest
        closest = dist
        best = {number}
    EndIf
EndIf""")
    # First identify the closest shape. Never select a second, more distant
    # door because the first one is locked, missing or below the required size.
    check = (f"best == {number}",
             f"If (reportBlocked || diameter <= {cap:.2f}) && {pair}\n"
             f"    Return {number}\nEndIf\nReturn 0")
    return tests,check

def contacts(doors):
    locations = {}
    for file, name, ref, world, cell, *_ in STARTS:
        if name in ("Goodneighbor","Diamond City","Far Harbor","Nuka-Town USA"):
            locations[(world,ADDON[file])] = records(file)[key(ref)]["p"]
    groups=[]
    for (world,addon), (tests,checks) in doors.items():
        area=[f"If diameter < 9.0\n" +
              "\n".join("    "+line for line in "\n".join(tests).splitlines()) +
              "\n"+choose(checks)+"\nEndIf"]
        if world == 0x3C:
            # Include the stadium's physical entrance as well as the gate
            # approach on the other side of the large moving door.
            stadium = [within((-15145.0674,-30057.5859,1344.),760.,570.),
                       within((-14317.,-28399.,1650.),760.,1030.),
                       within((-15145.0674,-30057.5859,1344.),"gate",570.)]
            group = " || ".join(stadium)
            area.append(f"""If {group}
    Return 104
ElseIf {within((20410.,-11928.,615.),"gate",280.)}
    Return 105
EndIf""")
            for file,code in (("DLCCoast",110),("DLCNukaWorld",113)):
                near = " || ".join(within(p,840.,p[4])+" || "+within(p,"gate",p[4])
                                   for p in departure_points(file))
                area.append(f'If ({near}) && Game.IsPluginInstalled("{file}.esm")\n    Return {code}\nEndIf')
        else:
            if world == 0x0100290F:
                # Both east and west market doors, including the east return
                # that is outside the ordinary door radius of the west gate.
                near = " || ".join(within(pt,410.,210.) for pt in
                                   ((478.,-18702.,472.),(2002.3896,-18717.9746,472.)))
                area.append(f"""If diameter < 9.0 && ({near})
    If reportBlocked || Allowed(12,diameter)
        Return 112
    EndIf
    Return 0
EndIf""")
            landing=locations[(world,addon)]
            area.append(f'If {within(landing,"gate",280.)}\n    Return 100\nEndIf')
        groups.append((f"currentWorld == (Lookup({fid(world)}, {addon}) as WorldSpace)",
                       "\n".join(area)))
    groups.append(("currentWorld == (Lookup(0x53C58, 2) as WorldSpace)","Return 111"))
    assert locations.keys()==doors.keys()-{(0x3C,0)}
    return choose(groups)

def produce():
    assert len(list(generate())) == len(ENTRIES) == 13
    code = (HERE/(NAME+".psc.in")).read_text("utf-8")
    label = [("number == 0",'Return "Current location"')]
    jump = []
    for index, (file, title, ref, world, cell, marker, quest) in enumerate(STARTS,1):
        slot = index + (1 if index >= 9 else 0)
        if slot == 10:
            label.append(("number == 9",'Return "DC Security Office"'))
            jump.append(("number == 9","Return Door(9, diameter)"))
        label.append((f"number == {slot}", f'Return "{title}"'))
        # The stock market heading points west, only 45.5 units from the
        # door. Give the third-person camera room on the market floor.
        dx, dy, dz, facing = 0.0, 0.0, 0.0, -1.0
        if file == "Fallout4" and ref == 0xFBA50:
            # Move off broken pavement. Small pickups disappear below the
            # road when they inherit the height at the stock marker.
            assert world == 0x3C and 4.47 < records(file)[key(ref)]["p"][5] < 4.48
            dx, dy, dz, facing = STARLIGHT_SHIFT
        elif file == "DLCNukaWorld" and ref == 0x010557FE:
            heading = records(file)[key(ref)]
            assert world == 0x01053C58 and 4.71 < heading["p"][5] < 4.72
            dx = -192.0
        jump.append((f"number == {slot}",f"Return MovePlayer({fid(ref)}, 0x34, {fid(world)}, {fid(cell)}, {ADDON[file]}, leaving, {dx:.1f}, {dy:.1f}, {dz:.1f}, {facing:.1f})"))
    # Keep the fixed Castle number independent of optional DLC slot compaction.
    castle_landing()
    vector = ", ".join(f"{d:.1f}" for d in CASTLE_SHIFT)
    jump.append(("number == 13", f"Return MovePlayer({fid(CASTLE)}, 0x34, 0x00003C, 0, 0, leaving, {vector})"))
    interior = []
    exterior = {}
    focused = {}
    names = []
    doors = []
    for i,(file,title,cap,outer,inner,cell) in enumerate(ENTRIES,1):
        assert 0 < cap < 9.0, (title, cap)
        db = records(file)
        a, b = db[key(outer)], db[key(inner)]
        world = int(a["w"],16)
        addon = ADDON[file]
        if i == 9:
            assert title == "Security Office"
        interior.append((f"current == (Lookup({fid(cell)}, {addon}) as Cell)", f"Return -{i}"))
        pair = f"PairOpen({fid(outer)}, {fid(a['base'])}, {fid(inner)}, {fid(b['base'])}, {addon})"
        x,y,z=a["p"][:3]
        area = (world,addon)
        exterior.setdefault(area,[])
        tests,check = door_contact(i,cap,pair,a["p"],b["to"])
        disks,limits = focused.setdefault(area,([],[]))
        disks.extend(tests)
        limits.append(check)
        exterior[area].append(f"""If z >= {z-280.:.4f} && z <= {z+280.:.4f}
    dist = RangeSquared({delta("x",x)}, {delta("y",y)})
    If dist <= 3240000.0 && dist < closest
        If diameter > 0.0 && diameter <= {cap:.2f}
            If {pair}
                best = {i}
                closest = dist
            EndIf
        ElseIf reportBlocked && dist < closestLocked && {pair}
            oversize = {i}
            closestLocked = dist
        EndIf
    EndIf
EndIf""")
        names += [(f"number == {i}",f'Return "{title}  /  {cap:.2f} m"'),
                  (f"number == -{i}",f'Return "Exit {title}"')]
        def move(to, source, leaving):
            offsets = [source["to"][k]-to["p"][k] for k in range(3)]
            yaw = math.degrees(source["to"][5]) % 360
            xyz = ", ".join(f"{v:.4f}" for v in offsets+[yaw])
            return (f"Return MovePlayer({fid(to['id'])}, {fid(to['base'])}, {fid(world if leaving else 0)}, "
                    f"{fid(0 if leaving else cell)}, {addon}, {str(leaving).lower()}, {xyz})")
        entry = (f'If !(diameter > 0.0 && diameter <= {cap:.2f})\n'
                 f'    Debug.Notification("Too large for {title}. Limit {cap:.2f} m.")\n'
                 '    Return false\nEndIf\n'
                 f'If !{pair}\n    Return false\nEndIf\n'+move(b,a,False))
        leave = move(a,b,True)
        if title == "Workhouse":
            leave = "Return MovePlayer(0x247309, 0x34, 0x3C, 0, 0, true, 0.0, 0.0, 0.0, -1.0)"
        doors += [(f"number == {i}",entry),(f"number == -{i}",leave)]
    interior.append(("current == (Lookup(0x02A199, 0) as Cell)","Return 100"))
    # Group ordinary doors behind one cheap early guard per world. A blocked
    # building never triggers an anchor pair lookup while collecting buildings.
    for entries in exterior.values():
        doors_only = "\n".join(entries)
        entries[:] = ["If diameter < 9.0\n" + "\n".join("    "+line for line in doors_only.splitlines()) + "\nEndIf"]
    exterior[(0x3C,0)].append("""If RangeSquared(x + 14317.0, y + 28399.0) <= 12960000.0 && z >= 200.0 && z <= 3100.0
    If reportBlocked || Allowed(4, diameter)
        fallback = 104
    EndIf
ElseIf RangeSquared(x - 20410.0, y + 11928.0) <= 3240000.0 && z >= 335.0 && z <= 895.0
    If reportBlocked || Allowed(5, diameter)
        fallback = 105
    EndIf
EndIf""")
    exterior[(0x3C,0)].append(mainland_entry("DLCCoast", 10, 110))
    # 111 is reserved for a market exit. A mainland Nuka-Town arrival has its own code.
    exterior[(0x3C,0)].append(mainland_entry("DLCNukaWorld", 11, 113))
    for (world,addon),items in exterior.items():
        if world != 0x3C:
            items.append("fallback = 100")
        if world == 0x0100290F:
            items.append("""If RangeSquared(x - 478.0, y + 18702.0) <= 3240000.0 && z >= 192.0 && z <= 752.0 && Allowed(12, diameter)
    fallback = 112
EndIf""")
    exterior[(0x01053C58,2)] = ["fallback = 111"]
    areas = [(f"currentWorld == (Lookup({fid(world)}, {addon}) as WorldSpace)", "\n".join(items))
             for (world,addon),items in exterior.items()]
    for n,title in ((100,"Exit to Starlight"), (104,"Diamond City"), (105,"Goodneighbor"),
                    (110,"Far Harbor"), (111,"Exit to Nuka-Town USA"),
                    (112,"Nuka-Town Market  /  1.60 m"), (113,"Nuka-Town USA")):
        names.append((f"number == {n}", f'Return "{title}"'))
    parts={"TOWN_LIMIT":str(TOWN_LIMIT),"MARKET_EXIT":market_exit(),
           "LABELS":choose(label),"JUMPS":choose(jump),"INTERIORS":choose(interior,8),"EXTERIORS":choose(areas),
           "ROUTENAMES":choose(names),"DOORS":choose(doors),"CONTACTS":contacts(focused)}
    import regions
    parts.update(regions.blocks(regions.read()))
    for k,s in parts.items():
        code = code.replace("@"+k+"@",s)
    assert "@" not in code
    return code

def verify_routes_pex(raw, rows):
    """Check the compiled file lookups independently of the source template."""
    p = Pex(raw)
    assert p.name == NAME and set(p.functions) == FUNCTIONS
    target = "ScrapRoll.esp"
    coast, nuka = "DLCCoast.esm", "DLCNukaWorld.esm"
    expected = [coast, nuka, target, *(row["plugin"] for row in rows)]
    checks, lookups = {}, []
    for function, (_, _, _, code) in p.functions.items():
        for i, (op, args) in enumerate(code):
            if op != "CallStatic" or args[0].lower() != "game":
                continue
            call = args[1]
            if call == "IsPluginInstalled":
                checks.setdefault(function, []).append(args[3])
            elif call == "GetFormFromFile":
                assert function == "Lookup"
                fid, plugin = args[3:]
                if plugin == target:
                    assert i and code[i-1] == ("IAdd", [fid, "fid", 0x79E000])
                else:
                    assert fid == "fid"
                lookups.append(plugin)
            elif call == "GetForm":
                assert (function, args[3]) in (("Lookup", "fid"), ("Anchor", "baseId"))
    assert lookups == expected and checks.pop("Lookup") == expected
    assert checks.pop("MovePlayer") == [target]
    assert all(plugin in (coast, nuka) for calls in checks.values() for plugin in calls)


def build():
    if not __debug__:
        raise RuntimeError("Build requires enabled verification assertions")
    check = produce()
    with tempfile.TemporaryDirectory(dir=HERE,prefix="routes-") as td:
        cwd=Path(td)
        declarations(cwd, APIS)
        (cwd/"flags.flg").write_text("Flag Hidden 0\nFlag Conditional 1\n","utf-8")
        (cwd/"ScrapRollArcade.psc").write_text(arcade_script(),"utf-8")
        shutil.copyfile(HERE/"ScrapRollTravel.psc",cwd/"ScrapRollTravel.psc")
        (cwd/PSC.name).write_text(check, "utf-8")
        subprocess.run([str(CAPRICA.resolve()), "-g", "fallout4", "-r", "--final", "--enable-debug-info=0",
                        "-f", "flags.flg", "--async-read=0", "--async-write=0", NAME+".psc"],cwd=cwd,check=True)
        data=clean((cwd/(NAME+".pex")).read_bytes(),NAME,FUNCTIONS)
    import regions
    verify_routes_pex(data, regions.read())
    verify_plugin((OUT/"ScrapRollArcade.esp").read_bytes())
    verify_pex((PEX.parent/"ScrapRollArcade.pex").read_bytes())
    core = OUTPUT.read_bytes()
    assert clean(core) == core
    # Preserve initial staging for a clean build without touching an identical dependency.
    shared = PEX.parent/"ScrapRollTravel.pex"
    if not shared.exists() or shared.read_bytes() != core:
        shared.write_bytes(core)
    if not PSC.exists() or PSC.read_text("utf-8") != check:
        PSC.write_text(check, "utf-8")
    if not PEX.exists() or PEX.read_bytes() != data:
        PEX.write_bytes(data)
    print(NAME,len(data),sha(data))

if __name__=="__main__":
    build()
