"""Validate a staged Scrap Roll build and publish reproducible, data-root MO2 archives.

From the project root, run python -I -B -S tools/release.py after staging the build.
The public folder contains exactly one Full game ZIP. Use --internal for test fixtures.
This script never starts a game or reads a game installation.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import tempfile
import wave
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools"))
try:
    import merge_plugin, pack_ba2
    from contact import SKINS, pins
    from shutters import files as transitions
    from controls_art import files as control_art
    from nif import Nif
    from pex import Pex
finally:
    del sys.path[0]

VERSION = "0.1.0"
DATE = (2026, 12, 28, 0, 0, 0)
OUTPUTS = tuple(f"ScrapRoll-{VERSION}-{variant}.zip" for variant in ("Core", "Full", "CatalogBuilder"))
SUMS = "SHA256SUMS.txt"
CORE = ("ScrapRollQuiet.esl", "ScrapRollCostume.esl", "ScrapRollArcade.esp",
        "ScrapRollYard.esp", "ScrapRoll.esp")
EXTRA = ("ScrapRollExtras.esp", "ScrapRollAtlas.esp")
ARCHIVES = ("ScrapRoll - Main.ba2", "ScrapRoll - Textures.ba2")
BASE = ("Fallout4.esm",)
DLC = ("DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
       "DLCworkshop03.esm", "DLCNukaWorld.esm")
MASTERS = {**dict.fromkeys(CORE, BASE), EXTRA[0]: BASE + DLC, EXTRA[1]: BASE + EXTRA[:1]}
TYPES = dict(zip(CORE + EXTRA, (
    "PERK", "ARMO ARMA", "FLST", "STAT REGN CELL REFR FLST", "ACTI QUST FLST RFCT MESG MUST MUSC ARTO",
    "FLST", "KYWD FLST RFCT ARTO")))
SCRIPTS = ("Arcade", "Data", "Drive", "Hud", "Labels", "Lod", "Lots", "Motion", "Routes", "Run", "Travel")
PEX = tuple(f"Scripts/ScrapRoll{kind}.pex" for kind in SCRIPTS)
RETIRED_ACTORS = {0x811: "Roach", 0x812: "Mole", 0x816: "Worker", 0x817: "WorkerB", 0x81A: "Walker"}
RETIRED_MESHES = {f"Meshes/ScrapRoll/{name}.nif".casefold() for name in RETIRED_ACTORS.values()}
# The runtime cycles through the leading keywords by index. Keep their order.
ACTOR_TYPES = (
    0x13794, 0x13795, 0x13798, 0x2CB72, 0x2CB73, 0x2866C, 0xB2BF3, 0x179C60,
    0x14F6A5, 0x136253, 0x1157E8, 0x10D529, 0x10C3CE, 0x108178, 0xF9899, 0xEAFB7,
    0xE58C7, 0xB3D83, 0x90E55, 0x64C63, 0x76A08, 0x6E5A5, 0x6D7B6, 0x6B4F2,
    0x636DE, 0x21AD0, 0x2CB97, 0x2CB71, 0x2CB70, 0x294BC, 0x317AA,
)
EXTRA_LISTS = {"junk": 0x800, "blocked": 0x801, "items": 0x802, "scenery": 0x803,
               "display": 0x804, "actors": 0x805, "leveled": 0x806, "worlds": 0x807, "cells": 0x808}
# Only the stock seven-master build ships. Custom catalogs use the standalone builder.
EXTRA_COUNTS = dict(junk=70, blocked=14, items=538, scenery=28654, display=404,
                    actors=4362, leveled=375, worlds=10, cells=386)
TRACKS = (("Rollout",64),("CapParade",80),("HarborHop",84),("OrbitSoda",96))
MUSIC = tuple(f"Music/ScrapRoll/{name}.wav" for name,_ in TRACKS)
POSES = tuple(f"Meshes/Actors/Character/Animations/MT/{path}/PoseA_Idle1.hkx" for path in
              ("Neutral/HoldingBaby", "Confident/Female/HoldingBaby", "Confident/Female/HoldingBaby/Scared"))
BUILDER = ("BuildCatalog.py", "extensions/__init__.py", "extensions/catalog.py", "extensions/screen.py",
           "extensions/actor_zones.py", "extensions/make_extras.py", "extensions/core_ids.json", "extensions/README.md",
           "tools/atlas.py", "tools/contact.py")
GUIDES = ("README.md", "LICENSE.txt", "docs/REGIONS.md", "docs/LOCATIONS.md", "docs/PLAYTEST.md", "docs/SCALE.md", "travel/SAFETY.md")
LOOSE = re.compile(r"(?:Meshes/ScrapRoll/(?:Wear/)?[A-Za-z0-9_]+\.nif|Materials/ScrapRoll/[A-Za-z0-9_]+\.bgsm"
                   r"|Textures/ScrapRoll/[A-Za-z0-9_]+_[dns]\.dds)\Z")
REQUIRED = {*CORE, *POSES, *PEX, *MUSIC, *control_art(), "Interface/ScrapRollIris.swf", "Interface/ScrapRollTransit.swf"}
PROBES = {"grid", "maptest", "measure", "spinfx", "effecttest", "axisread", "posefx", "readpose", "switchview", "solidtest", "lineup", "tryview", "rollingprobe", "slideprobe", "snapslide"}


class InvalidBuild(ValueError):
    """The staged files cannot safely be released."""


def require(ok, message):
    if not ok:
        raise InvalidBuild(message)


def canonical(name):
    """ZIP paths are portable relative names, never Windows device paths or alternate streams."""
    if name in ARCHIVES:
        return name
    parts = name.split("/")
    require(all(re.fullmatch(r"[\w.-]+", part, re.ASCII) and not part.endswith(".")
                and not re.fullmatch(r"(?i:con|prn|aux|nul|(?:com|lpt)[0-9])", part.split(".")[0])
                for part in parts), f"Invalid ZIP path {name!r}")
    return name


def simple(path):
    info = path.lstat()
    require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400,
            f"Refusing link or reparse point {path}")
    if stat.S_ISDIR(info.st_mode):
        return False
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"Refusing linked or special file {path}")
    return True


def read(path):
    require(simple(path) and path.resolve() == path, f"Expected a plain project file {path}")
    data = path.read_bytes()
    require(data, f"Empty file {path}")
    return data


def inventory(root, *, expanded=False):
    """Validate names before reading any staged payloads. Reject unexpected files."""
    require(not simple(root) and root.resolve() == root, f"Invalid input directory {root}")
    files = {}

    def visit(folder):
        for path in folder.iterdir():
            key = canonical(path.relative_to(root).as_posix())
            if not simple(path):
                visit(path)
                continue
            approved = key in EXTRA or (not expanded and (key in REQUIRED or LOOSE.fullmatch(key)))
            require(approved and key.casefold() not in RETIRED_MESHES, f"Unapproved staged file {key}")
            files[key] = path

    visit(root)
    require(len(files) == len({k.casefold() for k in files}), "Case-insensitive path collision")
    missing = (set(EXTRA) if expanded else REQUIRED) - files.keys()
    require(not missing, f"Missing staged files {sorted(missing)}")
    require(len(files.keys() & set(EXTRA)) != 1, "Extras and Atlas must be staged together")
    return files


def fields(body):
    """Our generators only emit ordinary, uncompressed subrecords."""
    pos = 0
    while pos < len(body):
        tag, length = struct.unpack_from("<4sH", body, pos)
        pos += 6
        require(pos + length <= len(body) and tag != b"XXXX", f"Truncated or oversized field {tag!r}")
        yield tag.decode("ascii"), body[pos:pos+length]
        pos += length


def plugin(name, blob):
    tag, size, flags, fid = struct.unpack_from("<4sIII", blob)
    expected_flags = 0x201 if name.endswith(".esl") else 0
    light = bool(expected_flags & 0x200)
    require(tag == b"TES4" and not fid and flags == expected_flags, f"Invalid header in {name}")
    header = list(fields(blob[24:24+size]))
    stock = name == EXTRA[0]
    if stock:
        require([k for k, _ in header] == ["HEDR", "CNAM", "SNAM"] + ["MAST", "DATA"] * len(MASTERS[name])
                and len(header[0][1]) == 12 and all(v == bytes(8) for k, v in header if k == "DATA")
                and struct.unpack_from("<IHH", blob, 16) == (0, 131, 0), "Invalid Extras TES4 layout")
    masters = tuple(v.decode("ascii") for k, v in header if k == "MAST")
    require(masters == tuple(x + "\0" for x in MASTERS[name]), f"Wrong masters in {name}")
    require(dict(header)["CNAM"] == b"Party1Noodle\0", f"Unexpected author in {name}")
    version, count, next_id = struct.unpack("<fII", dict(header)["HEDR"])
    records = {}
    groups = 0

    def visit(pos, end, depth):
        nonlocal groups
        require(depth <= 8, f"Excessive group nesting in {name}")
        while pos < end:
            kind, n, flags, form = struct.unpack_from("<4sIII", blob, pos)
            kind = kind.decode("ascii")
            last = pos + n + (0 if kind == "GRUP" else 24)
            require(pos + 24 <= last <= end, f"Damaged group or record in {name}")
            if kind == "GRUP":
                if stock:
                    require(not depth and not groups and last == len(blob) and
                            blob[pos+8:pos+24] == b"FLST" + bytes(12), "Expected one flat Extras FLST group")
                groups += 1
                visit(pos + 24, last, depth + 1)
            else:
                local = form & 0xFFFFFF
                if stock:
                    require(depth == 1 and kind == "FLST" and struct.unpack_from("<IHH", blob, pos+16) == (0, 131, 0),
                            f"Invalid Extras record header at {local:#x}")
                require(depth and form >> 24 == len(masters) and 0x800 <= local < next_id
                        and (not light or local < 4096) and local not in records,
                        f"Override, duplicate or invalid FormID in {name} ({form:08X})")
                require(flags in (0, {"PERK": 4, "REFR": 0x400}.get(kind, 0))
                        or (name==CORE[3] and kind=="REFR" and 0xA000<=local<0xC000 and flags==0xC00),
                        f"Unexpected flags in {name}")
                records[local] = (kind, list(fields(blob[pos+24:last])))
            pos = last

    visit(24 + size, len(blob), 0)
    require(version == 1 and groups + len(records) == count, f"Invalid record count in {name}")
    require({t for t, _ in records.values()} == set(TYPES[name].split()), f"Wrong record types in {name}")
    if light:
        require(len(records) <= 2048 and max(records) < next_id <= 0x1000,
                f"Light FormID budget exceeded in {name}")
    if stock:
        require(next_id == max(records) + 1 and list(records) == sorted(records),
                "Invalid Extras next FormID or record order")
    return records


def sub(records, fid, kind):
    actual, values = records[fid]
    require(actual == kind, f"Expected {kind} at {fid:06X}")
    return dict(values)


def formlist(records, fid):
    sub(records, fid, "FLST")
    return [struct.unpack("<I", v)[0] for k, v in records[fid][1] if k == "LNAM"]


def named_list(records, fid, editor_id):
    kind, fields_ = records.get(fid, (None, []))
    require(kind == "FLST" and fields_[:1] == [("EDID", (editor_id + "\0").encode("ascii"))] and
            all(k == "LNAM" and len(v) == 4 for k, v in fields_[1:]), f"Invalid {editor_id} at {fid:#x}")
    return formlist(records, fid)


def check_actor_lists(main):
    import street_props
    require(list(named_list(main, 0x867, "SRStreetBases")) == list(street_props.bases()), "Wrong street base filter")
    require(tuple(named_list(main, 0x863, "SRActorTypes")) == ACTOR_TYPES, "Wrong actor search keywords")
    for fid, name in ((0x864, "SRActorLedger"), (0x865, "SRExtraActorBases"), (0x866, "SRLooseLedger")):
        require(not named_list(main, fid, name), f"Session list {name} must start empty")


def check_yard_maps(yard, board):
    """Verify the runtime's independent room and lot IDs against the map manifest."""
    # The Yard retains one Fallout4.esm master. The high lot ranges are
    # local IDs in that ESP, including for the two expansion regions.
    courses = (
        ("City", 0x1000, 0x4000, 776., ((0, -8500), (-8800, -4400), (8900, -5650))),
        ("Relief", 0x1300, 0x5000, 584., ((0, -8500), (-8300, 600), (8200, -4600))),
        ("Earth", 0x1600, None, 8., ((-4372, -8500),)),
        ("HarborCity", 0x3001, 0x104000, 584., ((7050, 3575),)),
        ("HarborRelief", 0x3301, 0x105000, 584., ((7050, 3575),)),
        ("NukaCity", 0x3601, 0x204000, 584., ((1200, -8100),)),
        ("NukaRelief", 0x3901, 0x205000, 584., ((1200, -8100),)),
    )
    require(set(board["stages"]) == {row[0] for row in courses}, "Incomplete set of scale maps")
    require({fid for fid, (tag, _) in yard.items() if tag == "CELL"} ==
            {0x800, *(row[1] for row in courses)}, "Unexpected set of yard cells")
    lists = {0x1A00+level for level, row in enumerate(courses, 1) if row[2] is not None}
    require({fid for fid, (tag, _) in yard.items() if tag == "FLST"} ==
            lists | {0x1A11, 0x1A12}, "Unexpected set of yard pickup or LOD tables")

    def record(fid, kind):
        require(fid in yard, f"Missing {kind} at {fid:06X} in yard")
        return sub(yard, fid, kind)

    custom = set()
    installed = set()
    names = set()
    regional_forms = set()
    expected_children = Counter()
    for level, (stage, start, first, z, entries) in enumerate(courses, 1):
        here = record(start, "CELL")
        require(here["EDID"] == ("ScrapRoll"+stage+"01\0").encode() and
                len(here["XCLL"]) == 136, f"Missing {stage} course")
        for slot, (x, y) in [*enumerate(entries, 1), (4, entries[0])]:
            entry = record(start+slot, "REFR")
            require(entry["NAME"] == struct.pack("<I", 0x32 if slot == 4 else 0x34) and
                    struct.unpack("<6f", entry["DATA"])[:5] == (x, y, z, 0., 0.) and
                    (slot in (2, 3) or entry["DATA"][-4:] == bytes(4)), f"Invalid {stage} landing {slot}")
        lots, paired = [], []
        fixed = 0
        for name in board["stages"][stage]["names"]:
            require(name.startswith("Map"+stage) and name not in names and name in board["models"],
                    f"Invalid board mesh {name}")
            names.add(name)
            row = board["models"][name]
            instances = row.get("instances", ())
            require(not instances or (level in (1, 2) and "pickup" in row),
                    f"Unexpected native model on {name}")
            if "pickup" in row:
                index = row["pickup"]["index"]
                require(first is not None and type(index) is int and 0 <= index < 4096,
                        f"Invalid lot index for {name}")
                base = first + index
                lots.append(base + 0x01000000)
                ref = base + 0x2000
                if level >= 4:
                    regional_forms.update((base, ref, base+0x4000))
                label = (row["pickup"]["title"]+"\0").encode()
                moving = row.get("mounted", row)
                moving_name = name+"Pin" if "mounted" in row else name
                pin_record = record(base+0x4000, "STAT")
                require(moving.get("name", moving_name) == moving_name and
                        pin_record["OBND"] == struct.pack("<6h", *moving["box"]),
                        f"Incorrect mounting bounds for {name}")
                require(pin_record["MODL"] == ("ScrapRoll\\"+moving_name+".nif\0").encode() and
                        pin_record.get("FULL") == record(base, "STAT").get("FULL") == label,
                        f"Incorrect moving model or label for {name}")
                custom.add(base+0x4000)
                for item in instances:
                    if "near" in item and (not paired or paired[-1] != lots[-1]):
                        paired.append(lots[-1])
                        for delta in (0x4000, 0x6000):
                            require(record(ref+delta, "REFR")["NAME"] == struct.pack("<I", 0x34),
                                    f"Missing LOD parent for {name}")
                    for slot in ("model", "near") if "near" in item else ("model",):
                        path = item[slot]
                        require(path.casefold().endswith(".nif") and ".." not in path and
                                not path.startswith("/") and ":" not in path and "\\" not in path,
                                "Unsafe installed model reference")
                        installed.add(path)
                        parent = lots[-1]+0x2000
                        if "near" in item:
                            parent += 0x4000 if slot == "near" else 0x6000
                        expected_children[parent, path] += 1
            else:
                # Only the first eight Earth forms use the original low range.
                first_static = start+8 if stage == "Earth" and fixed < 8 else 0x1F00+0x100*level
                base = first_static+fixed
                ref = start+16+402+fixed
                fixed += 1
            placement = record(ref, "REFR")
            require(placement["NAME"] == struct.pack("<I", 0x01000000+base) and
                    placement["DATA"] == struct.pack("<6f", *row.get("origin", (0, 0, 0)), 0., 0., 0.),
                    f"Unmatched model placement for {name}")
            plate = row.get("plate", name)
            require(base not in custom and
                    record(base, "STAT")["MODL"] == ("ScrapRoll\\"+plate+".nif\0").encode(),
                    f"Stale scenery {name}")
            custom.add(base)
        require(1 <= fixed <= 32, f"Unexpected stationary count for {stage}")
        if first is not None:
            require(lots and sorted(lots) == formlist(yard, 0x1A00+level), f"Invalid lot table for {stage}")
        if level in (1, 2):
            require(paired and sorted(paired) == formlist(yard, 0x1A10+level), f"Invalid LOD table for {stage}")
    require(names == board["models"].keys(), "Unregistered map models")
    require({fid for fid in yard if fid >= 0x104000} == regional_forms,
            "Unexpected regional lot form or LOD marker")
    external={fid+0x01000000:dict(values)["MODL"][:-1].decode().replace("\\","/")
              for fid,(tag,values) in yard.items() if tag=="STAT" and fid not in custom}
    require(len(external)==len(installed) and set(external.values())==installed,"Unmapped installed references")
    actual_children=Counter()
    for tag,fields_ in yard.values():
        if tag!="REFR":
            continue
        refs_=dict(fields_)
        fid=struct.unpack("<I",refs_["NAME"])[0]
        if fid in external:
            parent,flags=struct.unpack("<II",refs_["XESP"])
            require(flags==0,"Child must follow its lot")
            actual_children[parent,external[fid]]+=1
    require(actual_children==expected_children,"Mismatched native enable groups")


def models(plugins, kit):
    """Resolve custom model paths, while leaving installed-game assets as references."""
    quiet, costume, arcade, yard, main = (plugins[name] for name in CORE)
    require(RETIRED_ACTORS.keys().isdisjoint(main), "Retired actor form in ScrapRoll.esp")
    check_actor_lists(main)
    require(sub(quiet, 0x800, "PERK")["EDID"] == b"ScrapRollQuietRound\0" and
            len(formlist(arcade, 0x800)) == 8 and
            sub(yard, 0x800, "CELL")["EDID"] == b"ScrapRollYard01\0", "Invalid arcade support forms")
    require(b"ScrapRollRun" in sub(main, 0x800, "QUST")["VMAD"], "Missing quest script")
    playlist = sub(main, 0x850, "MUSC")
    order = b"".join(struct.pack("<I", 0x01000851+i) for i in range(len(MUSIC)))
    require(playlist["TNAM"] == order and playlist["FNAM"] == struct.pack("<I", 0x2e),
            "Wrong music playlist or playback flags")
    for i, key in enumerate(MUSIC):
        track = sub(main,0x851+i,"MUST")
        require(track["ANAM"] == ("Data\\" + key.replace("/", "\\") + "\0").encode()
                and track["CNAM"] == struct.pack("<I", 0x6ed7e048) and "LNAM" not in track
                and track["FLTV"] == struct.pack("<f",TRACKS[i][1]), f"Wrong track or individual loop {key}")
    require(sub(main,0x826,"ACTI")["MODL"]==b"ScrapRoll\\HatStand.nif\0","Missing Vault hat stand")
    ids = json.loads(kit["extensions/core_ids.json"])["items"]
    require(sub(main, 0x825, "ACTI")["MODL"] == b"ScrapRoll\\Pivot.nif\0", "Missing stationary socket basis")
    junk = formlist(main, 0x860)
    require(sorted(junk) == sorted(int(row["form"], 16) for row in ids), "Catalog builder junk IDs are stale")
    refs, effects = formlist(main, 0x861), formlist(main, 0x862)
    require(len(refs) == len(effects) >= len(junk) > 0, "Wrong display table lengths")
    for model, effect in zip(refs, effects):
        require(model >> 24 == effect >> 24 == 1, "External display reference")
        require((model & 0xFFFFFF) not in RETIRED_ACTORS, "Retired actor display in model list")
        actor = sub(main, model & 0xFFFFFF, "ACTI")
        art, shader, flags = struct.unpack("<3I", sub(main, effect & 0xFFFFFF, "RFCT")["DATA"])
        require(art >> 24 == 1 and not shader and flags == 4 and
                sub(main, art & 0xFFFFFF, "ARTO")["MODL"] == actor["MODL"], "Unmatched display effect")
    equip = sub(costume, 0x800, "ARMO")
    worn = sub(costume, 0x802, "ARMA")
    require(equip["BOD2"] == worn["BOD2"] == b"\x01\x00\x01\x00" and
            equip.get("MOD2") == b"ScrapRoll\\Wear\\HelmetGO.nif\0" and
            worn["MOD2"] == worn["MOD3"] == b"ScrapRoll\\Wear\\Helmet.nif\0", "Incorrect wearable hat")
    check_yard_maps(yard, json.loads(read(ROOT / "qa/boards.json")))
    buttons=[v.rstrip(b"\0").decode("utf8") for k,v in main[0x831][1] if k=="ITXT"]
    require(len(buttons)==8 and buttons[-1]=="Back" and buttons[-2].startswith("2.90 m")
            and all(float(s.split()[0])<=2.90 for s in buttons[:-1])
            and all(i not in main for i in (0x832,0x835,0x838,0x839,0x83A)), "Unrestricted start size")
    covers=json.loads(read(ROOT/"qa/shells.json"))
    require(len(covers)==41 and covers[0]["from_m"]==9,"Incomplete cover range")
    for i,row in enumerate(covers):
        cover=sub(main,0xA00+i,"ACTI")
        require(cover["MODL"]==f"ScrapRoll\\Pile{i:02d}.nif\0".encode() and "VMAD" not in cover
                and row["form"]==0xA00+i and row["max_scale_step_error"]<.11,
                f"Invalid cover model {i}")
    paths = set()
    for kind, entries in (*costume.values(), *yard.values(), *main.values()):
        for key, value in entries:
            if key not in ("MOD2", "MOD3", "MODL") or kind == "ARMO" and key == "MODL":
                continue
            if value.lower().replace(b"/", b"\\").startswith(b"scraproll\\"):
                require(value.endswith(b".nif\0"), "Invalid Scrap Roll model path")
                path = canonical("Meshes/" + value[:-1].decode("ascii").replace("\\", "/"))
                require(path.casefold() not in RETIRED_MESHES, f"Retired actor display in plugin {path}")
                if Path(path).stem in SKINS and kind == "ACTI":
                    require(b"ScrapRollDrive" in dict(entries).get("VMAD", b""), f"No driver for {path}")
                paths.add(path)
    require(all(f"Meshes/ScrapRoll/{skin}.nif" in paths for skin in (*SKINS, "Pin", "Pivot")), "Missing ball forms")
    return paths


def check_extra_lists(extras, side):
    """Verify all stock Find indices and every level of the actor lookup."""
    masters = MASTERS[EXTRA[0]]
    require(isinstance(side, dict) and type(side.get("schema")) is int and side["schema"] == 3 and
            side.get("masters") == side.get("selected") == list(masters) and side.get("light_masters") == [] and
            side.get("lists") == EXTRA_LISTS and side.get("counts") == EXTRA_COUNTS and
            all(type(i) is int for d in ("lists", "counts") for i in side[d].values()) and
            side.get("truncated") == dict.fromkeys(("junk", "items", "scenery", "display"), 0),
            "Mismatched stock Extras manifest")
    roots = {}
    used = {7}  # Never index the player base.
    for key, fid in EXTRA_LISTS.items():
        prefix = "Actor" if key in ("worlds", "cells") else "ScrapRollExtra"
        ids = named_list(extras, fid, prefix + key.title())
        rows = side.get(key)
        require(isinstance(rows, list) and len(ids) == len(rows) == EXTRA_COUNTS[key],
                f"Mismatched Extras count for {key}")
        require(used.isdisjoint(ids) and ids == sorted(set(ids)), f"Invalid Extras order or overlap in {key}")
        for form, row in zip(ids, rows):
            index, local = form >> 24, form & 0xFFFFFF
            require(index < len(masters) and local and isinstance(row, dict) and row.get("plugin") == masters[index]
                    and type(row.get("form_id")) is int and row["form_id"] == local, f"Wrong {key} reference {form:08X}")
            if key == "blocked" or fid >= 0x805:
                require(row.keys() == {"plugin", "form_id"}, f"Unexpected fields in {key}")
        roots[key] = ids
        used.update(ids)

    zones = side.get("zones")
    require(isinstance(zones, dict) and zones.keys() == {"step", "interiors", "exteriors"} and
            type(zones["step"]) is int and zones["step"] == 4096 and
            isinstance(zones["interiors"], list) and len(zones["interiors"]) == len(roots["cells"]) and
            isinstance(zones["exteriors"], list) and len(zones["exteriors"]) == 4035, "Invalid actor zone tables")
    bases = roots["actors"] + roots["leveled"]
    expected = list(EXTRA_LISTS.values())

    def check_zone(fid, name, members):
        # The indices address concatenated lists. Sort by resolved master and
        # local ID, since LVLN and NPC_ IDs can interleave on disk.
        require(isinstance(members, list) and 0 < len(members) <= 72 and
                all(type(i) is int and 0 <= i < len(bases) for i in members), f"Invalid actor indices in {name}")
        ids = [bases[i] for i in members]
        require(ids == sorted(set(ids)) and ids == named_list(extras, fid, name), f"Wrong actor list in {name}")
        expected.append(fid)
        return len(ids)

    interior = [check_zone(0x1000 + i, f"ActiveCell{i}", members) for i, members in enumerate(zones["interiors"])]
    exterior, worlds = [], set()
    for row in zones["exteriors"]:
        require(isinstance(row, list) and len(row) == 4 and all(type(i) is int for i in row[:3]),
                "Invalid exterior actor row")
        w, x, y, members = row
        require(0 <= w < len(roots["worlds"]) and -128 <= x < 128 and -128 <= y < 128,
                "Invalid exterior actor coordinates")
        fid = (w + 1) * 65536 + (x + 128) * 256 + y + 128
        name = f"ActiveWorld{w}X{x}Y{y}".replace("-", "M")
        exterior.append(check_zone(fid, name, members))
        worlds.add(w)
    require(worlds == set(range(len(roots["worlds"]))) and list(extras) == expected == sorted(set(expected)),
            "Missing, duplicate, unordered or unexpected Extras list")
    require((sum(interior), max(interior), sum(exterior), max(exterior)) == (2084, 56, 28214, 72),
            "Wrong stock actor zone coverage")


def expanded_checks(plugins, files, summary):
    extras, atlas = (plugins[name] for name in EXTRA)
    for name, key in zip(EXTRA, ("matching_catalog", "sha256")):
        require(sha256(files[name]).hexdigest() == summary[key], f"{name} does not match the generated pair")
    side = json.loads(read(ROOT / "extensions/display/ScrapRollExtras.json"))
    require(isinstance(side, dict) and side.get("esp_sha256") == summary["matching_catalog"], "Stale Extras manifest")
    check_extra_lists(extras, side)
    # Only the four visual categories have Atlas display rows.
    rows = sum(side["counts"][k] for k in ("junk", "items", "scenery", "display"))
    require(rows == summary["rows"] and all(len(formlist(atlas, i)) == rows for i in (0x810, 0x811, 0x812)),
            "Incomplete atlas index")
    require([len(formlist(atlas, 0x820 + i)) for i in range(17)] == summary["choices"],
            "Wrong catalog tier sizes")
    counts = Counter(kind for kind, _ in atlas.values())
    require(counts["ARTO"] == counts["RFCT"] == summary["mapped"], "Missing catalog effects")


def script_checks(files):
    """Compare compiled methods to shipping sources so no appended test hook escapes."""
    require(__debug__, "Run with Python assertions enabled for the Papyrus reader")
    classes = {}
    calls = set()
    for key in PEX:
        name = Path(key).stem
        kind = name.removeprefix("ScrapRoll")
        for retired in set(MASTERS) - {merge_plugin.MAIN}:
            require(retired.lower().encode("ascii") not in files[key].lower(), f"Retired plugin {retired} in {key}")
        script = Pex(files[key])
        expected = {"Run": "Quest", "Drive": "ObjectReference"}.get(kind, "ScriptObject")
        require(script.name == name and script.parent == expected and
                script.header == [name + ".psc", "Party1Noodle", "ScrapRoll"], f"Wrong class or metadata in {key}")
        directory = "travel" if kind in ("Arcade", "Routes", "Travel") else "papyrus"
        source = ROOT / directory / (name + (".psc.in" if kind == "Arcade" else ".psc"))
        declarations = re.findall(r"(?im)^\s*(?:\w+(?:\[\])?\s+)?(?:Function|Event)\s+([\w.]+)\s*\(",
                                  read(source).decode("utf8"))
        declared = {n if "." not in n else "::remote_" + n.replace(".", "_") for n in declarations}
        methods = {fn.casefold() for fn in script.functions}
        require(declared == set(script.functions) and not methods & PROBES,
                f"Diagnostic or stale methods in {key} {sorted(declared ^ set(script.functions))}")
        classes[name.casefold()] = methods
        for _, _, _, instructions in script.functions.values():
            for op, args in instructions:
                if op == "CallStatic" and args[0].casefold().startswith("scraproll"):
                    calls.add((args[0].casefold(), args[1].casefold()))
    for cls, method in calls:
        require(method in classes.get(cls, set()), f"Unresolved script call {cls}.{method}")


def verify_nodes(mesh, skin):
    by_name = {}
    for kind, data in zip(mesh.types, mesh.b):
        if kind == "NiNode":
            title = mesh.str[struct.unpack_from("<I", data)[0]]
            if title.startswith("SRPin") or title == "REF_ATTACH_NODE":
                require(title not in by_name, f"Repeated {title} on {skin}")
                by_name[title] = data[16:68]
    points = list(pins(SKINS[skin]))
    points.append(("REF_ATTACH_NODE", (0, 0, 0), (1, 0, 0, 0, 1, 0, 0, 0, 1)))
    require(len(by_name) == len(points), f"Missing attachment node on {skin}")
    for label, position, basis in points:
        require(by_name.get(label) == struct.pack("<13f", *position, *basis, 1.), f"{skin} has wrong {label}")


DISTRICTS = frozenset("RowHouses CityBlock RailYard Ballpark HarborPier OldTown Waterfront Downtown Peninsula Borough MetroCore BostonLand BrickMill StateDome ClockTower GlassSpire SkyBridge HarborIsles CharlesBend QuarryRidge CoastalCape BlueHills MetroDelta".split())


def mesh_checks(files, paths):
    mats = set()
    for key in sorted(paths):
        require(key in files, f"Missing model {key}")
        mesh = Nif(files[key])
        require((mesh.ver, mesh.uv, mesh.bs, mesh.endian) == (0x14020007, 12, 130, 1)
                and mesh.exp[0] == b"Party1Noodle\0" and mesh.foot == struct.pack("<2I", 1, 0)
                and mesh.write() == mesh.raw, f"Unexpected NIF format or provenance in {key}")
        require(mesh.types[0] == "NiNode" and not any(t.lower().startswith("bhk") for t in mesh.types),
                f"Unexpected collision or root type in {key}")
        names = {canonical(s.replace("\\", "/")) for s in mesh.str if s.lower().endswith(".bgsm")}
        require(names and all(LOOSE.fullmatch(m) for m in names), f"Unrecognized materials in {key}")
        stem = Path(key).stem
        if stem in SKINS:
            verify_nodes(mesh, stem)
            skin = "Orange" if stem in ("Core", "CoreLarge") else stem
            require(names == {f"Materials/ScrapRoll/{skin}.bgsm"}, f"Wrong ball appearance in {key}")
        elif stem in ("Pin", "Pivot"):
            if stem == "Pivot":
                verify_nodes(mesh, "CoreLarge")
            require(mesh.types.count("BSTriShape") == 1 and
                    struct.unpack_from("<I", mesh.b[1], 108)[0] == 8 and
                    abs(struct.unpack_from("<f", mesh.b[1], 64)[0] - .003125) < 1e-7,
                    "Expected the collisionless eight-triangle effect carrier")
        else:
            origin = "standalone/Data" if "/Wear/" in key else "build/Districts" if stem in DISTRICTS else "build/Data"
            require(mesh.raw == read(ROOT / origin / key), f"Stale model {key}")
        mats.update(names)
    return mats


def dds_size(key, data):
    h, w, _, _, levels = struct.unpack_from("<5I", data, 12)
    block = 8 if key.endswith("_d.dds") else 16
    require(data[:8] == b"DDS |\0\0\0" and data[84:88] == b"DX10"
            and struct.unpack_from("<5I", data, 128) == (71 if block == 8 else 83, 3, 0, 1, 0)
            and 0 < w <= 8192 and 0 < h <= 8192 and levels == max(h, w).bit_length(),
            f"Invalid DDS header or mip count in {key}")
    total = 148
    for i in range(levels):
        total += block * max(1, ((h >> i) + 3) // 4) * max(1, ((w >> i) + 3) // 4)
    require(total == len(data), f"Wrong BC mip payload size in {key}")
    return w, h


def material_checks(files, mats):
    maps = set()
    metadata=json.loads(read(ROOT / "qa/materials.json"))["materials"]
    for key in sorted(mats):
        require(key in files, f"Missing material {key}")
        material = files[key]
        require(material.startswith(b"BGSM\x02\0\0\0") and material == read(ROOT / "build/Data" / key),
                f"Invalid or stale BGSM {key}")
        stem=Path(key).stem
        desc=metadata[stem] if stem.startswith("GameLand") else None
        if desc:
            require(desc.get("runtime") and sha256(material).hexdigest()==desc["bgsm"],f"Unknown source {key}")
            paths=[desc["maps"][channel]["file"] for channel in "dns"]
        else:
            paths = [f"ScrapRoll/{stem}_{channel}.dds" for channel in "dns"]
        require(all(path.encode() + b"\0" in material for path in paths) and
                material.lower().count(b".dds") == len(paths),f"Incorrect texture links in {key}")
        sizes = set()
        for channel,path in zip("dns",paths):
            tex = "Textures/" + path
            if desc and desc["maps"][channel].get("installed"):
                require(re.fullmatch(r"(?i)(?:landscape/[\w/.-]+|terrain/commonwealth/commonwealth\.[48]\.-?\d+\.-?\d+)\.dds",path)
                        and ".." not in path and tex not in files,f"Invalid installed link {path}")
                continue
            require(tex in files and files[tex] == read(ROOT / "build/Data" / tex), f"Missing or stale map {tex}")
            sizes.add(dds_size(tex, files[tex]))
            maps.add(tex)
        require(len(sizes) <= 1 and (desc or sizes), f"Texture layout mismatch for {key}")
    return maps


def media_checks(files):
    for key in POSES:
        src = "pose/OptionalTall/Data" if "/Scared/" in key else "pose/Data"
        clip = files[key]
        require(clip.startswith(bytes.fromhex("57 e0 e0 57 10 c0 c0 10"))
                and b"hkaSplineCompressedAnimation" in clip and clip == read(ROOT / src / key),
                f"Missing, invalid or stale push animation {key}")
    for key,(name,seconds) in zip(MUSIC,TRACKS,strict=True):
        track = files[key]
        require(track == read(ROOT / f"audio/{name}.wav") and len(track) == 8 + struct.unpack_from("<I", track, 4)[0],
                f"Invalid or stale master for {name}")
        with wave.open(io.BytesIO(track), "rb") as wav:
            require(wav.getparams()[:5] == (2, 2, 48000, seconds*48000, "NONE")
                    and len(wav.readframes(wav.getnframes())) == 4 * wav.getnframes(), f"Wrong audio format or duration for {name}")


def load(*, allow_missing_readme=False):
    """Create a single snapshot for both game packages. Validate dependency closure."""
    paths = inventory(ROOT / "build/Arcade")
    expanded = inventory(ROOT / "build/Expanded", expanded=True)
    files = {key: read(path) for key, path in paths.items()}
    for key, path in expanded.items():
        value = read(path)
        require(key not in files or files[key] == value, f"Stale staged catalog {key}")
        files[key] = value
    kit = {key: read(ROOT / key) for key in BUILDER}
    for key, source in kit.items():
        if key.endswith(".py"):
            compile(source, key, "exec")
    plugins = {key: plugin(key, files[key]) for key in MASTERS}
    summary = json.loads(read(ROOT / "extensions/display/atlas-summary.json"))
    expanded_checks(plugins, files, summary)
    refs = models(plugins, kit)
    mats = mesh_checks(files, refs)
    maps = material_checks(files, mats)
    unused = files.keys() - REQUIRED - set(EXTRA) - refs - mats - maps
    require(not unused, f"Unreferenced assets {sorted(unused)}")
    script_checks(files)
    media_checks(files)
    for name,content in {**transitions(), **control_art()}.items():
        require(files[name]==content,f"Unexpected interface movie {name}")
    for key in GUIDES:
        path = ROOT / key
        if path.exists() or key != "README.md" or not allow_missing_readme:
            files[key] = read(path)
            files[key].decode("utf8")
    for key, source in paths.items():
        require(files[key] == read(source), f"Input changed during validation. Restage {key}")
    core = {key: value for key, value in files.items() if key not in EXTRA}
    return dict(zip(OUTPUTS, (core, files, kit)))


def order(files):
    names = sorted((canonical(key) for key in files), key=str.casefold)
    require(len(names) == len({name.casefold() for name in names}), "Duplicate case-insensitive filename")
    return names


def write_zip(path, files):
    with zipfile.ZipFile(path, "x") as archive:
        for name in order(files):
            info = zipfile.ZipInfo(name, DATE)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def check_zip_entry(entry):
    require(entry.date_time == DATE and entry.create_system == 3 and
            entry.external_attr == 0o100644 << 16 and entry.compress_type == zipfile.ZIP_DEFLATED and
            not entry.extra and not entry.comment, f"Unexpected ZIP metadata in {entry.filename}")


def check_zip(path, expected):
    with zipfile.ZipFile(path) as archive:
        require(archive.namelist() == order(expected) and not archive.comment, f"Wrong contents in {path.name}")
        for entry in archive.infolist():
            name = entry.filename
            check_zip_entry(entry)
            require(entry.file_size == len(expected[name]), f"Wrong size for {name}")
            require(archive.read(entry) == expected[name], f"Changed ZIP payload {name}")


def checksums(folder):
    return "".join(f"{sha256(read(folder / name)).hexdigest()}  {name}\n" for name in OUTPUTS).encode("ascii")


def verify(folder, packages):
    for name, expected in packages.items():
        check_zip(folder / name, expected)
    require(read(folder / SUMS) == checksums(folder), "Checksum list does not match the archives")


def destination(path, preview):
    out = Path(os.path.abspath(ROOT / path))
    require(out.resolve() == out and not out.is_symlink(), f"Refusing linked output directory {out}")
    require(not preview or not out.is_relative_to(ROOT / "dist"), "Use --allow-missing-readme only for previews")
    require(not any(out.is_relative_to(ROOT / entry) for entry in
                    ("build/Arcade", "build/Expanded", "standalone", "extensions", "tools", "test")),
            "Release output cannot be inside a build input")
    require(not any((root / "Fallout4.esm").exists() or (root / "Fallout4.exe").exists()
                    for root in (out, *out.parents)), "Choose a directory outside the game")
    if out.exists():
        require(not simple(out), f"Expected an output directory {out}")
    for name in (*OUTPUTS, SUMS):
        file = out / name
        if file.exists() or file.is_symlink():
            require(simple(file), f"Refusing non-file output {file}")
    return out


def publish(folder, packages):
    """Finish all archive readbacks before replacing any existing release files."""
    folder = destination(folder, "README.md" not in packages[OUTPUTS[0]])
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".scrap-roll-", dir=folder) as tmp:
        stage = Path(tmp)
        for name in OUTPUTS:
            write_zip(stage / name, packages[name])
        (stage / SUMS).write_bytes(checksums(stage))
        verify(stage, packages)
        # Preserve the previous set if e.g. a mod manager has an archive locked.
        previous = stage / "previous"
        previous.mkdir()
        updated = []
        try:
            for name in (*OUTPUTS, SUMS):
                target = folder / name
                if target.exists():
                    (previous / name).write_bytes(read(target))
                os.replace(stage / name, target)
                updated.append(name)
            verify(folder, packages)
        except BaseException:
            for name in reversed(updated):
                old = previous / name
                if old.exists():
                    os.replace(old, folder / name)
                else:
                    (folder / name).unlink()
            raise


def packed(files):
    """Merge the build modules, then verify each BA2 against the staged bytes."""
    require(set(merge_plugin.MODULES) == set(MASTERS) and merge_plugin.MASTERS == BASE + DLC,
            "The linker and the build disagree on masters")
    members = {k: files[k] for k in GUIDES if k in files}
    members[merge_plugin.MAIN] = merge_plugin.merge(files)
    merge_plugin.verify(members[merge_plugin.MAIN], files)
    assets = set(files) - set(MASTERS) - set(GUIDES)
    for textures, name in enumerate(ARCHIVES):
        selected = {k: files[k] for k in order(assets) if k.startswith("Textures/") == bool(textures)}
        require(selected and all(k in (REQUIRED - set(CORE)) or LOOSE.fullmatch(k) for k in selected),
                f"Unexpected assets for {name}")
        blob = pack_ba2.encode(selected, textures=bool(textures))
        require(pack_ba2.decode(blob, textures=bool(textures)) == selected, f"BA2 readback mismatch in {name}")
        members[name] = blob
        assets.difference_update(selected)
    require(not assets and set(members) - set(GUIDES) == {merge_plugin.MAIN, *ARCHIVES},
            "The public Full ZIP requires exactly one plugin and two BA2 archives")
    return members


def check_public(path, files):
    """Inspect the actual ZIP. Accept no extra plugin, stale archive or loose fallback."""
    with zipfile.ZipFile(path) as z:
        names = {merge_plugin.MAIN, *ARCHIVES, *(k for k in GUIDES if k in files)}
        require(z.namelist() == order(names) and not z.comment, "Unexpected public download layout")
        for entry in z.infolist():
            check_zip_entry(entry)
        for k in names & set(GUIDES):
            require(z.read(k) == files[k], f"Changed guide {k}")
        merge_plugin.verify(z.read(merge_plugin.MAIN), files)
        for textures, name in enumerate(ARCHIVES):
            expected = {k: v for k,v in files.items() if k not in MASTERS and k not in GUIDES
                        and k.startswith("Textures/") == bool(textures)}
            require(pack_ba2.decode(z.read(name), textures=bool(textures)) == expected,
                    f"BA2 content mismatch in {name}")


def full_release(folder, packages, check=False):
    """The public artifact is the single-plugin MO2 download."""
    name = OUTPUTS[1]
    files = packages[name]
    folder = destination(folder, "README.md" not in files)
    if folder.is_dir():
        unexpected = {p.name for p in folder.iterdir()} - {name}
        require(not unexpected, f"Choose a clean directory for the Full download. Found {unexpected}")
    target = folder / name
    if not check:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder, prefix=".full-") as t:
            tmp = Path(t) / name
            payload = packed(files)
            write_zip(tmp, payload)
            check_zip(tmp, payload)
            del payload
            check_public(tmp, files)
            os.replace(tmp, target)
    else:
        check_public(target, files)
    require({p.name for p in folder.iterdir()} == {name}, "Unexpected download files")
    return sha256(read(target)).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Output directory relative to this project.")
    parser.add_argument("--internal", action="store_true", help="Write developer fixtures under build/verification.")
    parser.add_argument("--check", action="store_true", help="Check existing archives without writing files.")
    parser.add_argument("--allow-missing-readme", action="store_true",
                        help="Permit a preview outside dist before the root README is ready.")
    args = parser.parse_args()
    try:
        folder = destination(args.out or Path("build/verification" if args.internal else "dist"), args.allow_missing_readme)
        require(not args.internal or not folder.is_relative_to(ROOT / "dist"), "Keep internal fixtures out of dist")
        packages = load(allow_missing_readme=args.allow_missing_readme)
        if not args.internal:
            digest = full_release(folder, packages, args.check)
            print(f"{digest}  {OUTPUTS[1]}")
            return
        if args.check:
            verify(folder, packages)
        else:
            publish(folder, packages)
        for name, files in packages.items():
            print(f"Verified {name} ({len(files)} files, {(folder / name).stat().st_size:,} bytes)")
        print(read(folder / SUMS).decode("ascii"), end="")
    except (AssertionError, KeyError, IndexError, OSError, ValueError, SyntaxError, EOFError,
            struct.error, zipfile.BadZipFile, wave.Error) as exc:
        parser.error(f"Invalid stage or archive. {exc}")


if __name__ == "__main__":
    main()
