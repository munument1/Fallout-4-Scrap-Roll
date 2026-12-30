"""Audit the curated route table and regenerate the constexpr rows from installed ESM metadata."""
import math
import survey

# The size caps are arcade rules in metres. There is no attempt to measure collision shapes.
# Source IDs for optional DLC are in each file's own master namespace.
ENTRIES = [
    ("Fallout4", "Root Cellar", 0.80, 0x0A36EB, 0x000A3701, 0x000A36EA),
    ("Fallout4", "Mole Rat Den", 1.10, 0x08EB65, 0x0005E844, 0x0005E62F),
    ("Fallout4", "Concord Speakeasy", 1.15, 0x07895D, 0x000788F6, 0x000788D4),
    ("Fallout4", "Concord Civic Access", 1.35, 0x04C3E0, 0x0004C38B, 0x0003776D),
    ("Fallout4", "Workhouse", 1.60, 0x0E3DA1, 0x000E3D94, 0x000E3CC4),
    ("Fallout4", "The Boylston Club", 1.10, 0x19D1E3, 0x001AD6B3, 0x0009C775),
    ("Fallout4", "Pearwood Residences", 1.25, 0x095449, 0x00095879, 0x00095438),
    ("Fallout4", "Schoolhouse", 1.05, 0x001402, 0x00001F63, 0x00001E64),
    ("Fallout4", "Security Office", 1.30, 0x001642, 0x00001EDC, 0x00001E66),
    ("Fallout4", "The Third Rail", 1.45, 0x02296A, 0x00022661, 0x0002263E),
    ("Fallout4", "Hotel Rexford", 1.20, 0x022970, 0x000226B9, 0x00022683),
    ("DLCCoast", "The Last Plank", 1.10, 0x010033B0, 0x01003449, 0x01003392),
    ("DLCNukaWorld", "Cappy's Cafe", 1.10, 0x0100C3D7, 0x01018A06, 0x01018595),
]

def portal(ref, incoming):
    x, y, z = ref["p"][:3]
    tx, ty, tz, _, _, yaw = incoming["to"]
    values = (x, y, z, tx-x, ty-y, tz-z, math.degrees(yaw) % 360)
    return "{ 0x" + ref["id"] + ", 0x" + ref["base"] + ", " + ", ".join(f"{v:.4f}f" for v in values) + " }"

def generate():
    rows = {}
    seen = set()
    labels = {"Fallout4": "Base", "DLCCoast": "Coast", "DLCNukaWorld": "Nuka"}
    for file, title, cap, ext, inside, cell in ENTRIES:
        if file not in rows:
            rows[file] = survey.records(file)
        records = rows[file]
        a = records[f"{ext:08X}"]
        b = records[a["XTEL"]]
        assert b["id"] == survey.key(inside) and b["c"] == survey.key(cell)
        assert records[b["c"]]["label"] == title
        assert b["XTEL"] == a["id"] and int(a["w"], 16) and int(b["w"], 16) == 0
        assert (file, b["c"]) not in seen
        seen.add((file, b["c"]))
        for door in (a, b):
            assert int(door["fl"], 16) & 0xC20 == 0x400
            assert not {"XESP", "XLOC", "XOWN", "VMAD"}.intersection(door)
            assert not int(door["tail"] or "0", 16)
            assert all(math.isfinite(v) for v in door["p"] + door["to"])
        yield (f'    {{ "{title}", Addon::{labels[file]}, {cap:.2f}f, 0x{a["w"]}, 0x{b["c"]},\n'
               f'      {portal(a, b)},\n      {portal(b, a)} }},')

if __name__ == "__main__":
    print("\n".join(generate()))
