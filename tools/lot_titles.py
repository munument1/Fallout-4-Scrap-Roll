"""Compile the yard's pickup titles and deck coordinates into pure Papyrus."""
import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARDS = ROOT / "qa/boards.json"
SCRIPT = ROOT / "papyrus/ScrapRollLots.psc"
BASES = {"City":0x4000, "Relief":0x5000, "HarborCity":0x104000, "HarborRelief":0x105000,
         "NukaCity":0x204000, "NukaRelief":0x205000}
LEVELS = dict(zip(BASES, (1,2,4,5,6,7)))


def sources(boards):
    return {k:v for k,v in BASES.items() if k in boards["stages"]}


def titles(boards):
    table = {}
    for stage, base in sources(boards).items():
        for name in boards["stages"][stage]["names"]:
            lot = boards["models"][name].get("pickup")
            if lot is None:
                continue
            index, title = lot["index"], lot["title"]
            if type(index) is not int or not 0 <= index < 4096 or base+index in table:
                raise ValueError(f"Invalid or duplicate pickup index for {name}")
            if not (isinstance(title, str) and title.isascii() and title.isprintable()
                    and title.strip() and len(title) < 65535):
                raise ValueError(f"Invalid pickup title for {name}")
            table[base+index] = title
    return table


def coordinates(boards):
    """Distinct contact samples can share a single lot identifier."""
    stages = {}
    for stage, base in sources(boards).items():
        points = []
        for name in boards["stages"][stage]["names"]:
            model = boards["models"][name]
            if "pickup" not in model or "origin" not in model:
                continue
            lot=model["pickup"]
            samples=lot.get("contacts",[model["origin"]])
            if not samples:
                raise ValueError(f"No contact samples for {name}")
            for origin in samples:
                if not (isinstance(origin,(tuple,list)) and len(origin) in (2,3) and
                        all(type(v) in (int,float) and math.isfinite(v) for v in origin[:2])):
                    raise ValueError(f"Invalid pickup origin for {name}")
                points.append((origin[0], origin[1], base+lot["index"]))
        stages[stage]=points
    return stages


def stage_return(name, values):
    lines=["",f"Int Function {name}(Int stage) Global"]
    for k,v in values.items():
        lines.extend((f"    If stage == {LEVELS[k]}",f"        Return {v}","    EndIf"))
    lines.extend(("    Return 0","EndFunction"))
    return lines


def number(value):
    # Papyrus needs a decimal point on floats and cannot parse scientific notation.
    text = f"{value:.12f}".rstrip("0")
    return text + "0" if text.endswith(".") else text


def spatial(boards):
    """Emit a median-split 2D tree. Each branch compares the swept box against
    the last coordinate of its left child and the first coordinate of its right.
    Every surviving leaf still does a clamped point-to-segment distance test.
    """
    from collections import Counter
    stages = coordinates(boards)
    hits=Counter(pt[2] for points in stages.values() for pt in points)
    output = [
        *stage_return("Size",{k:len({p[2] for p in v}) for k,v in stages.items()}),
        *stage_return("First",{k:f"0x{v:04X}" for k,v in sources(boards).items()}),
        "",
        "; Bounding box padding prevents rounding in a broad comparison from",
        "; excluding an edge contact. Only the exact squared distance admits it.",
        "Int Function Query(Int stage, Float x0, Float y0, Float dx, Float dy, Float r, Int[] outIDs, Float[] outSq) Global",
        "    If r < 0.0 || !outIDs || !outSq",
        "        Return 0",
        "    EndIf",
        "    Int limit = outIDs.Length",
        "    If limit > outSq.Length",
        "        limit = outSq.Length",
        "    EndIf",
        "    If limit < 1",
        "        Return 0",
        "    ElseIf limit > 128",
        "        limit = 128",
        "    EndIf",
        "    Float lenSq = dx*dx + dy*dy",
        "    Float rSq = r*r",
        "    Float west = x0-r-0.02",
        "    Float east = x0+r+0.02",
        "    Float south = y0-r-0.02",
        "    Float north = y0+r+0.02",
        "    If dx < 0.0",
        "        west += dx",
        "    Else",
        "        east += dx",
        "    EndIf",
        "    If dy < 0.0",
        "        south += dy",
        "    Else",
        "        north += dy",
        "    EndIf",
        "    Int count = 0",
    ]
    chunks = []

    def divide(points):
        axis = max((0, 1), key=lambda i: max(p[i] for p in points) - min(p[i] for p in points))
        ordered = sorted(points, key=lambda p: (p[axis], p[1-axis], p[2]))
        mid = len(ordered)//2
        lower, upper = (("west", "east"), ("south", "north"))[axis]
        yield f"{lower} <= {number(ordered[mid-1][axis])}", ordered[:mid]
        yield f"{upper} >= {number(ordered[mid][axis])}", ordered[mid:]

    if hits:
        chunks.append("""
; Apply the exact same sweep to every sample. The previous version repeated
; this calculation at every leaf and exceeded the compiler's per-file heap.
Int Function Sample(Int lot, Float ax, Float ay, Float dx, Float dy, Float lenSq, Float rSq, Int count, Int limit, Int[] outIDs, Float[] outSq) Global
    If count >= limit
        Return count
    EndIf
    If lenSq > 0.0
        Float t = (ax*dx + ay*dy)/lenSq
        If t > 0.0
            If t > 1.0
                t = 1.0
            EndIf
            ax -= dx*t
            ay -= dy*t
        EndIf
    EndIf
    Float dist = ax*ax + ay*ay
    If dist <= rSq
        Int match = count-1
        While match >= 0 && outIDs[match] != lot
            match -= 1
        EndWhile
        If match >= 0
            If dist < outSq[match]
                outSq[match] = dist
            EndIf
        Else
            outIDs[count] = lot
            outSq[count] = dist
            count += 1
        EndIf
    EndIf
    Return count
EndFunction""".splitlines())

    def emit_leaf(lines, indent, point):
        x,y,fid=point
        lines.append(indent+f"count=Sample(0x{fid:04X},{number(x)}-x0,{number(y)}-y0,dx,dy,lenSq,rSq,count,limit,outIDs,outSq)")

    def visit(lines, points, indent):
        if len(points) <= 2:
            for point in points:
                emit_leaf(lines, indent, point)
            return
        for test, subset in divide(points):
            lines.append(indent + "If " + test)
            visit(lines, subset, indent+"    ")
            lines.append(indent + "EndIf")

    # A PEX function has a 16-bit instruction count. Bound code size per
    # function, never call another script or allocate an array inside a query.
    def dispatch(stage, points, indent):
        if not points:
            return
        if len(points) > 384:
            for test, subset in divide(points):
                output.append(indent + "If " + test)
                dispatch(stage, subset, indent+"    ")
                output.append(indent + "EndIf")
            return
        name = stage + "Part" + str(len(chunks))
        output.append(indent + f"count = {name}(x0,y0,dx,dy,lenSq,rSq,west,east,south,north,count,limit,outIDs,outSq)")
        output.extend([indent+"If count >= limit", indent+"    Return count", indent+"EndIf"])
        lines = [
            "",
            f"Int Function {name}(Float x0, Float y0, Float dx, Float dy, Float lenSq, Float rSq, Float west, Float east, Float south, Float north, Int count, Int limit, Int[] outIDs, Float[] outSq) Global",
        ]
        visit(lines, points, "    ")
        lines.extend(["    Return count", "EndFunction"])
        chunks.append(lines)

    for stage,points in stages.items():
        i=LEVELS[stage]
        if points:
            output.append(f"    If stage == {i}")
            dispatch(stage, points, "        ")
            output.append("    EndIf")
    output.extend(["    Return count", "EndFunction"])
    for part in chunks:
        # Keep the exported script easy on the compiler's per-file arena.
        output.extend(" "*((len(line)-len(line.lstrip()))//4)+line.lstrip() for line in part)
    return output


def lookup(signature, table, default):
    # Adjacent identical results share a leaf. Gaps return the default.
    # A balanced decision tree needs no VM arrays or native reads.
    runs = []
    # Include a default immediately after every populated run. Large gaps
    # between the three worlds never require a million blank records.
    for fid in sorted({0x4000,*table,*(fid+1 for fid in table)}):
        value = table.get(fid, default)
        if not runs or runs[-1][1] != value:
            runs.append((fid, value))
    lines = [
        "",
        signature + "(Int localID) Global",
        "    If localID < 0x4000 || localID >= 0x206000",
        "        Return " + json.dumps(default),
        "    EndIf",
    ]

    def branch(start, end, indent):
        if end-start == 1:
            lines.append(indent + "Return " + json.dumps(runs[start][1]))
            return
        mid = (start+end)//2
        lines.append(indent + f"If localID < 0x{runs[mid][0]:04X}")
        branch(start, mid, indent + "    ")
        lines.append(indent + "EndIf")
        branch(mid, end, indent)

    branch(0, len(runs), "    ")
    return [*lines, "EndFunction"]


def render(boards):
    table = titles(boards)
    paired = {}
    for stage, base in sources(boards).items():
        for name in boards["stages"][stage]["names"]:
            model = boards["models"][name]
            if "pickup" in model and any("near" in item for item in model.get("instances", ())):
                paired[base+model["pickup"]["index"]] = True
    anchors={}
    for points in coordinates(boards).values():
        for x,y,fid in points:
            anchors.setdefault(fid,(x,y))
    return "\n".join([
        "Scriptname ScrapRollLots Hidden",
        "; Generated by tools/lot_titles.py from qa/boards.json.",
        "; Use the local lot STAT ID, independent of the yard plugin's load order.",
        *lookup("String Function Title", table, ""),
        *lookup("Bool Function Paired", paired, False),
        *lookup("Float Function GuideX",{fid:float(pt[0]) for fid,pt in anchors.items()},0.0),
        *lookup("Float Function GuideY",{fid:float(pt[1]) for fid,pt in anchors.items()},0.0),
        *spatial(boards),
        "",
    ])


def generate(source=BOARDS, target=SCRIPT, *, check=False):
    source, target = Path(source), Path(target)
    text = render(json.loads(source.read_text("utf8")))
    if not target.exists() or target.read_text("utf8") != text:
        if check:
            raise RuntimeError("Pickup data changed. Run python -B tools/lot_titles.py before compiling.")
        target.write_bytes(text.encode("utf8"))
    return target


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true", help="Fail if the generated script is out of date")
    print(generate(check=cli.parse_args().check).name)
