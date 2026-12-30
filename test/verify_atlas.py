"""Verify the catalog link inputs and execute the single-plugin PEX lookups.

Run python -B test/verify_atlas.py after building both packages. By default the
installed masters and archive name tables are read locally. Use --data for
another Fallout 4 Data directory, or --package-only for a machine without it.
No game launch, data extraction, plugin generation or profile access.
"""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import io
import json
import math
import mmap
import os
import struct
import sys
import zipfile

sys.dont_write_bytecode = True
import mechanics as core

ROOT = core.ROOT
sys.path.insert(0, str(ROOT))
import atlas as rules
from extensions import catalog, screen

SOURCE = "ScrapRollExtras.esp"
ATLAS = "ScrapRollAtlas.esp"
DISPLAY = ROOT / "extensions/display"
BUILD = ROOT / "build/Expanded"
PATHS = {
    "extras_catalog": DISPLAY / "ScrapRollExtras.json",
    "summary": DISPLAY / "atlas-summary.json",
    "zip": DISPLAY / "ScrapRollExtras.zip",
    "extras": BUILD / SOURCE,
    "atlas": BUILD / ATLAS,
    "labels": core.ARCADE / "Scripts/ScrapRollLabels.pex",
    "rules": ROOT / "tools/atlas.py",
    "contact": ROOT / "tools/contact.py",
    "zones": ROOT / "extensions/actor_zones.py",
}
DATA = Path(os.environ.get("FALLOUT4_DATA", r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4\Data"))
KEYS = ("junk", "items", "scenery", "display")
NUMBERS = dict(junk=0x800, blocked=0x801, items=0x802, scenery=0x803, display=0x804,
               actors=0x805, leveled=0x806, worlds=0x807, cells=0x808)
STOCK = ["Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm",
         "DLCworkshop02.esm", "DLCworkshop03.esm", "DLCNukaWorld.esm"]
COUNTS = dict(junk=70, blocked=14, items=538, scenery=28654, display=404,
              actors=4362, leveled=375, worlds=10, cells=386)
CLASSES = ("Gear", "Supply", "Tree", "Street lamp", "Vehicle", "Rubble",
           "Furniture", "Barrel", "Container", "House", "Structure", "Scenery",
           "Desk lamp", "Light fixture", "Oil lamp", "Cardboard box", "Cart")
KO = ("장비", "보급품", "나무", "가로등", "차량", "잔해", "가구", "드럼통", "보관함", "주택", "구조물", "배경 소품",
      "탁상등", "조명 기구", "석유 램프", "골판지 상자", "손수레")
SPECIAL = {0x04A071: "나무", 0x1236B6: "고사목", 0x086215: "가로등", 0x054CB0: "자동차", 0x0BAFB0: "잔해"}
SPECIAL.update(dict.fromkeys((0x03A63F, 0x03A640, 0x03A641, 0x063874, 0x0E3AAB, 0x0E3AAC), "타이어"))
SPECIAL.update(dict.fromkeys((0x189160, 0x1A594B, 0x1A594C), "쓰레기통"))
SPECIAL.update(dict.fromkeys((0x18B21C, 0x18B21D, 0x18B21E, 0x1AE1F9), "나무 상자"))
SPECIAL.update(dict.fromkeys((0x1A77E9, 0x1A77EE, 0x1A77F1, 0x1A77F3, 0x1A780B, 0x1A781C, 0x1A784B, 0x1AAE03, 0x1AAE04, 0x1AAE05, 0x1AAE06), "서류 상자"))
PREFIX, MASK = 0x02000000, 0xFFFFFF
SKIP = PREFIX | 0x80E
U32 = struct.Struct("<I")
HEADER = struct.Struct("<4sIIIIHH")


def z(text):
    return text.encode("utf8") + b"\0"


class Plugin:
    """Read the flat, uncompressed records expected in the two new plugins."""
    def __init__(self, raw, masters, groups):
        self.rows = {k: {} for k in groups}
        self.lists = {}
        used = set()
        kind, size, flags, fid, *revision = HEADER.unpack_from(raw)
        assert (kind, flags, fid) == (b"TES4", 0, 0)
        pos = HEADER.size + size
        head = list(catalog.entries(raw[HEADER.size:pos]))
        if groups == {"FLST"}:
            assert revision == [0, 131, 0]
            assert [k for k, _ in head] == [b"HEDR", b"CNAM", b"SNAM"] + [b"MAST", b"DATA"] * len(masters)
            assert dict(head)[b"CNAM"] == z("Party1Noodle")
        assert [v for k, v in head if k == b"MAST"] == list(map(z, masters))
        assert [v for k, v in head if k == b"DATA"] == [bytes(8)] * len(masters)
        version, count, next_id = struct.unpack("<fII", dict(head)[b"HEDR"])
        assert version == 1.
        found = set()
        while pos < len(raw):
            tag, size, group, depth = struct.unpack_from("<4sI4sI", raw, pos)
            kind = group.decode("ascii")
            assert tag == b"GRUP" and size >= 24 and not depth
            assert kind in groups and kind not in found, kind
            if groups == {"FLST"}:
                assert raw[pos+16:pos+24] == bytes(8)
            found.add(kind)
            end = pos + size
            assert end <= len(raw)
            pos += 24
            while pos < end:
                sig, size, flags, fid, *revision = HEADER.unpack_from(raw, pos)
                if groups == {"FLST"}:
                    assert revision == [0, 131, 0]
                assert sig == group and not flags and fid >> 24 == len(masters), (sig, hex(fid))
                assert fid not in used and (fid & MASK) >= 0x800, hex(fid)
                used.add(fid)
                pos += 24
                assert pos + size <= end
                parts = list(catalog.entries(raw[pos:pos+size]))
                pos += size
                fields = dict(parts)
                if kind == "FLST":
                    assert parts[0][0] == b"EDID" and all(k == b"LNAM" for k, _ in parts[1:])
                    self.lists[fid & MASK] = [U32.unpack(v)[0] for _, v in parts[1:]]
                else:
                    assert len(parts) == len(fields)
                self.rows[kind][fid] = fields
            assert pos == end
        assert found == set(groups) and count == len(groups) + len(used)
        assert next_id == (max(used) & MASK) + 1


def verify_actor_index(side, src):
    """Decode the physical FLST addresses back into the JSON coordinates."""
    zones = side["zones"]
    assert zones.keys() == {"step", "interiors", "exteriors"}
    assert type(zones["step"]) is int and zones["step"] == 4096
    root_count, cell_count = len(NUMBERS), len(src.lists[0x808])
    assert len(zones["interiors"]) == cell_count == 386
    assert len(zones["exteriors"]) == 4035
    bases = src.lists[0x805] + src.lists[0x806]
    address = {fid: i for i, fid in enumerate(bases)}
    ids = list(src.lists)
    assert ids == sorted(ids) and ids[:root_count] == list(NUMBERS.values())
    assert ids[root_count:root_count + cell_count] == list(range(0x1000, 0x1000 + cell_count))
    assert len(ids) == root_count + cell_count + len(zones["exteriors"])
    worlds, sizes = set(), {False: [], True: []}
    for i, fid in enumerate(ids[root_count:]):
        external = i >= cell_count
        if external:
            owner, packed = divmod(fid, 65536)
            assert 1 <= owner <= len(src.lists[0x807])
            x, y = divmod(packed, 256)
            key = [owner - 1, x - 128, y - 128]
            row = zones["exteriors"][i - cell_count]
            assert len(row) == 4 and row[:3] == key and all(type(n) is int for n in row[:3])
            worlds.add(owner - 1)
            members = row[3]
            name = "ActiveWorld{}X{}Y{}".format(*key).replace("-", "M")
        else:
            members = zones["interiors"][i]
            name = f"ActiveCell{i}"
        assert src.rows["FLST"][len(STOCK) << 24 | fid][b"EDID"] == z(name), hex(fid)
        forms = src.lists[fid]
        assert forms and forms == sorted(set(forms)) and all(n in address for n in forms), hex(fid)
        assert members == [address[n] for n in forms] and all(type(n) is int for n in members), hex(fid)
        sizes[external].append(len(forms))
    assert worlds == set(range(10))
    assert (max(sizes[False]), sum(sizes[False]), max(sizes[True]), sum(sizes[True])) == (56, 2084, 72, 28214)
    return dict(worlds=len(worlds), interiors=len(sizes[False]), exteriors=len(sizes[True]),
                interior_max=max(sizes[False]), exterior_max=max(sizes[True]),
                interior_memberships=sum(sizes[False]), exterior_memberships=sum(sizes[True]))


def assembled(raw):
    side = json.loads(raw["extras_catalog"])
    summary = json.loads(raw["summary"])
    assert type(side["schema"]) is int and side["schema"] == 3 and side["lists"] == NUMBERS
    assert side["counts"] == COUNTS and all(type(i) is int for d in ("lists", "counts") for i in side[d].values())
    assert sha256(raw["extras"]).hexdigest() == side["esp_sha256"] == summary["matching_catalog"]
    assert sha256(raw["atlas"]).hexdigest() == summary["sha256"]
    assert sha256(raw["zip"]).hexdigest() == side["zip_sha256"]
    with zipfile.ZipFile(io.BytesIO(raw["zip"])) as archive:
        assert archive.namelist() == [SOURCE] and archive.read(SOURCE) == raw["extras"]
    masters = side["masters"]
    assert masters == side["selected"] == STOCK and not side["light_masters"]
    src = Plugin(raw["extras"], masters, {"FLST"})
    vis = Plugin(raw["atlas"], ["Fallout4.esm", SOURCE], {"FLST", "KYWD", "ARTO", "RFCT"})
    assert set(vis.lists) == {0x810, 0x811, 0x812, *range(0x820, 0x831)}
    occupied = {7}
    for key, idx in NUMBERS.items():
        prefix = "Actor" if key in ("worlds", "cells") else "ScrapRollExtra"
        assert src.rows["FLST"][len(masters) << 24 | idx][b"EDID"] == z(prefix + key.title())
        assert len(src.lists[idx]) == side["counts"][key] == len(side[key])
        for i, (rr, fid) in enumerate(zip(side[key], src.lists[idx], strict=True)):
            assert type(rr["form_id"]) is int and 0 < rr["form_id"] <= MASK
            assert fid == masters.index(rr["plugin"]) << 24 | rr["form_id"], (key, i, hex(fid))
            if key not in KEYS:
                assert set(rr) == {"plugin", "form_id"}, (key, i)
        assert src.lists[idx] == sorted(set(src.lists[idx])) and occupied.isdisjoint(src.lists[idx]), key
        occupied.update(src.lists[idx])
    src.zone_stats = verify_actor_index(side, src)
    forms = [fid for key in KEYS for fid in src.lists[NUMBERS[key]]]
    assert len(forms) == len(set(forms)) == summary["rows"] == 29666
    assert set(forms).isdisjoint(core.SAFE)
    assert all(len(vis.lists[i]) == len(forms) for i in (0x810, 0x811, 0x812))
    assert side["by_type"] == Counter(r["group"] for k in KEYS for r in side[k])
    assert not any(side["truncated"].values())
    return side, summary, src, vis, forms


def actor_placements(inputs):
    """Resolve winning placed actors from source group ancestry, independent of the generator."""
    rank = {s.name.casefold(): i for i, s in enumerate(inputs)}
    placed = {}
    for source in inputs:
        def packed(raw_id):
            owner, local = source.resolve(raw_id)
            return rank[owner.casefold()] << 24 | local

        with source.file.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            # End offset, enclosing WRLD and enclosing CELL. A group 1 world
            # also owns the persistent references in its pseudo-cell.
            stack = [(len(data), None, None)]
            pos = source.start
            while stack:
                end, world, cell = stack[-1]
                if pos == end:
                    stack.pop()
                    continue
                assert pos + 24 <= end
                tag, size, flags, raw_id, *_ = HEADER.unpack_from(data, pos)
                body = pos + 24
                pos += size if tag == b"GRUP" else size + 24
                assert body <= pos <= end
                if tag == b"GRUP":
                    if raw_id == 0 and U32.pack(flags) not in (b"WRLD", b"CELL"):
                        continue
                    if raw_id == 1:
                        world = packed(flags)
                    elif raw_id == 6:
                        cell = packed(flags)
                    stack.append((pos, world, cell))
                    pos = body
                elif tag == b"ACHR":
                    ref = packed(raw_id)
                    placed.pop(ref, None)
                    if flags & 0x20:
                        continue
                    fields = dict(catalog.entries(catalog._decode(data, body, pos, flags)))
                    if b"NAME" not in fields:
                        continue
                    base = packed(U32.unpack(fields[b"NAME"])[0])
                    assert world or cell, hex(ref)
                    coords = None
                    if world:
                        x, y = struct.unpack_from("<2f", fields[b"DATA"])
                        coords = (math.floor(x / 4096), math.floor(y / 4096))
                    placed[ref] = (world or cell, coords, base, bool(flags & 0x400))
    return placed


def verify_placements(inputs, src):
    """Replay each Find lookup, then compare all 3 by 3 unions, including empty centers."""
    placed = actor_placements(inputs)
    cells, worlds = (Table(src.lists[i]).positions for i in (0x808, 0x807))
    bases = set(src.lists[0x805] + src.lists[0x806])
    rooms, grid = defaultdict(set), defaultdict(set)
    stats = Counter()
    for ref, (parent, coords, base, persistent) in placed.items():
        assert base in bases, (hex(ref), hex(base))
        if coords is None:
            rooms[parent].add(base)
            fid = 0x1000 + cells[parent]
            stats["interior"] += 1
            stats["persistent_interiors"] += persistent
        else:
            x, y = coords
            assert -128 <= x < 128 and -128 <= y < 128
            grid[parent, x, y].add(base)
            fid = (worlds[parent] + 1) * 65536 + (x + 128) * 256 + y + 128
            stats["exterior"] += 1
            stats["persistent_exteriors"] += persistent
        assert base in src.lists[fid], (hex(ref), hex(base), hex(fid))
    assert sorted(rooms) == src.lists[0x808] and sorted({w for w, _, _ in grid}) == src.lists[0x807]
    for parent, forms in rooms.items():
        assert src.lists[0x1000 + cells[parent]] == sorted(forms), hex(parent)

    # Gather from original grid squares instead of distributing individual
    # references. Equality also catches extra members from the wrong world.
    def adjacent(world, x, y):
        for u in range(max(-128, x - 1), min(128, x + 2)):
            for v in range(max(-128, y - 1), min(128, y + 2)):
                yield world, u, v

    centers = {neighbor for key in grid for neighbor in adjacent(*key)}
    assert len(centers) == len(src.lists) - 9 - len(rooms) == 4035
    for parent, x, y in centers:
        forms = set().union(*(grid.get(key, ()) for key in adjacent(parent, x, y)))
        fid = ((worlds[parent] + 1) << 16) | ((x + 128) << 8) | (y + 128)
        assert src.lists[fid] == sorted(forms), (hex(parent), x, y, hex(fid))
    distinct = len({base for _, _, base, _ in placed.values()})
    assert (len(placed), distinct, len(grid)) == (10391, 2105, 1503)
    assert stats == dict(interior=4713, exterior=5678, persistent_interiors=660, persistent_exteriors=495)
    return dict(placements=len(placed), distinct_bases=distinct, occupied_squares=len(grid), **stats)


def check_installed(data, side, src):
    """Cross-check metadata against winning game records and actual archive paths."""
    inputs = catalog.sources([data], side["selected"])
    # Reconstruct the winning actor identities directly from source headers.
    # The production selector also parses the source records' metadata.
    kinds = {"NPC_": "actors", "LVLN": "leveled"}
    winners = {}
    for source in inputs:
        for sig, raw_id, flags, _ in catalog.walk(source, kinds, kinds):
            owner, local = source.resolve(raw_id)
            identity = (owner.casefold(), local)
            if not local or identity == ("fallout4.esm", 7):
                continue
            if flags & 0x20:
                winners.pop(identity, None)
            else:
                winners[identity] = kinds[sig]
    for key in kinds.values():
        assert {identity for identity, k in winners.items() if k == key} == {
            (r["plugin"].casefold(), r["form_id"]) for r in side[key]}, key
    coverage = verify_placements(inputs, src)
    meshes = screen.MeshIndex([data], inputs)
    records = catalog.winning_records(inputs)
    bases = {(r.plugin, r.form_id): r for r in records}
    groups, blocked, _, _, donors = screen.prepare(inputs, records, core.SAFE, meshes)
    allowed = {(r.plugin.casefold(), r.form_id) for k in ("junk", "items") for r in groups[k]}
    assert {(p, f) for p, f, base in blocked if base in allowed} == {
        (r["plugin"], r["form_id"]) for r in side["blocked"]}
    paths = set()
    donated = {}
    for k in KEYS:
        assert {(r.plugin, r.form_id) for r in groups[k]} == {(r["plugin"], r["form_id"]) for r in side[k]}, k
        for i, rr in enumerate(side[k]):
            base = bases[rr["plugin"], rr["form_id"]]
            assert (base.group, base.edid, base.has_full) == (rr["group"], rr["edid"], rr["has_full"]), (k, i)
            donor = donors.get((base.plugin.casefold(), base.form_id)) if k == "display" else None
            if donor:
                donated[str(i)] = dict(plugin=donor.plugin, form_id=donor.form_id, group=donor.group, edid=donor.edid)
            model = donor or base
            assert list(model.obnd) == rr["obnd"] and model.modl == rr["modl"], (k, i)
            assert meshes.contains(model.modl), (k, i, model.modl)
            paths.add(model.modl.casefold())
    assert donated == side["display_sources"]
    return dict(masters=len(inputs), paths_present=len(paths), display_donors=len(donated),
                actor_bases=len(side["actors"]), leveled_bases=len(side["leveled"]), actor_zones=coverage,
                records_checked=sum(len(side[k]) for k in KEYS), eligible_sources=len(allowed))


def verify_rows(side, summary, vis):
    """Decode each row independently of the binary writer, including skipped rows."""
    visual, shape, label = (vis.lists[i] for i in (0x810, 0x811, 0x812))
    types, active, excluded, labels = (Counter() for _ in range(4))
    effects = vis.rows["RFCT"]
    art = vis.rows["ARTO"]
    pool = [[] for _ in range(17)]
    seen = {}
    rows = []
    for cat in KEYS:
        for entry in side[cat]:
            i = len(rows)
            path = entry["modl"]
            assert catalog.model_path(z(path)) == path and path.lower().endswith(".nif"), (i, path)
            group = entry["group"]
            if cat in ("junk", "items"):
                assert group in (catalog.JUNK if cat == "junk" else catalog.ITEMS)
                assert entry["has_full"] and group != "KEYM"
            if cat == "scenery":
                assert group in catalog.SCENERY
            cls = label[i] - (PREFIX | 0x880)
            assert 0 <= cls < len(CLASSES) and cls == rules.family(entry, cat), (cat, i)
            encoded = rules.describe(entry, cat)
            fx, metric = visual[i], shape[i]
            flat = "".join(c for c in (entry["edid"]+" "+path).casefold() if c.isalnum())
            if "placeholder" in flat:
                assert fx == metric == SKIP and isinstance(encoded, str), (i, path)
            if isinstance(encoded, str):
                assert fx == metric == SKIP, (i, entry["edid"], encoded)
                excluded[encoded] += 1
                rows.append(None)
                continue
            assert fx in effects and (fx & 0xFFFF) == i and fx >> 24 == 2
            assert metric >> 24 == 2 and 0x800000 <= metric & MASK < 0xFFF000
            tier, axis = divmod(((fx & MASK) >> 16) - 1, 7)
            assert 0 <= tier < 17 and (tier, axis, metric & MASK) == encoded, (i, entry["edid"])
            packed = metric & 0x7FFFFF
            span, tip, floor = packed >> 15, packed >> 8 & 127, packed & 255
            assert 1 <= span <= 254 and 1 <= tip <= 127
            width = span * (core.GATES[tier] * 69.99125 * 2.5 / 255)
            geom = (width, width * tip / 96, width * (floor - 128) / 112)
            obnd = entry["obnd"]
            size = sorted(y - x for x, y in zip(obnd, obnd[3:]))
            assert abs(width - size[-1]) <= core.GATES[tier]*69.99125*1.25/255 + 1e-5, i
            art_id = PREFIX | 0x780000 | i
            assert effects[fx] == {b"EDID": z(f"SREffect_{i:05d}"), b"DATA": struct.pack("<3I", art_id, 0, 4)}, i
            assert art[art_id] == {b"EDID": z(f"SRVisual_{i:05d}"), b"OBND": struct.pack("<6h", *obnd),
                                   b"MODL": z(path), b"MODT": struct.pack("<5I", 4, 0, 0, 0, 0),
                                   b"DNAM": U32.pack(1)}, (i, path)
            if path.casefold() not in seen:
                pool[tier].append(fx)
                seen[path.casefold()] = encoded
            assert seen[path.casefold()] == encoded, (i, path)
            active[cat] += 1
            types[group] += 1
            labels[CLASSES[cls]] += 1
            rows.append((tier, axis, cls, *geom))
    assert set(effects) == set(visual) - {SKIP}
    assert len(art) == len(effects) == summary["mapped"] == sum(active.values())
    assert set(vis.rows["KYWD"]) == set(shape) | set(label) | {SKIP}
    for fid, fields in vis.rows["KYWD"].items():
        assert fields == {b"EDID": z(f"SRSupport_{fid & MASK:06X}")}
    for idx, key in enumerate(["Visual", "Geometry", "Category"]):
        assert vis.rows["FLST"][PREFIX + 0x810 + idx][b"EDID"] == z("SRAtlas" + key)
    for tier, expected in enumerate(pool):
        assert vis.rows["FLST"][PREFIX + 0x820 + tier][b"EDID"] == z(f"SRAtlasTier{tier}")
        assert expected and vis.lists[0x820 + tier] == expected, tier
    assert active == summary["active_by_category"] and types == summary["active_by_type"]
    assert excluded == summary["excluded"] and summary["choices"] == list(map(len, pool))
    assert len(seen) == sum(map(len, pool))
    facts = dict(rows=len(rows), mapped=len(effects), excluded=sum(excluded.values()), categories=dict(active),
                 label_counts=dict(labels), geometry_codes=len(set(shape) - {SKIP}),
                 unique_course_paths=len(seen), tier_sizes=list(map(len, pool)))
    return rows, facts


def runtime_id(raw):
    # Only the low index records moved. Preserve effect and shape payloads.
    local = raw & MASK
    return (-19 << 24) | (local + 0x1000 if local < 0x10000 else local)


class Table:
    def __init__(self, ids):
        self.ids = ids
        self.positions = {v: i for i, v in enumerate(ids)}


class Ground(core.Ref):
    def __init__(self, form, entry, scale=1., placed=None):
        super().__init__(form)
        self.scale, self.placed = scale, placed
        bounds = entry["obnd"]
        self.extents = [y-x for x, y in zip(bounds, bounds[3:])]


class Engine(core.Sim):
    """Real Papyrus bytecode with engine reads stubbed from the two plugins."""
    def __init__(self, src, vis, forms, entries, labels):
        self.source = {i: Table(ids) for i, ids in src.lists.items()}
        self.atlas = {i: Table(list(map(runtime_id, ids))) for i, ids in vis.lists.items()}
        self.names = {fid: (f"가상 품목 {fid:X}" if r["has_full"] and r["group"] not in {"STAT", "MSTT", "SCOL"} else "")
                      for fid, r in zip(forms, entries, strict=True)}
        self.labels = labels
        self.extra_art = {runtime_id(fx): U32.unpack_from(data[b"DATA"])[0]
                          for fx, data in vis.rows["RFCT"].items()}
        self.transfers = []
        super().__init__()
        self.plugins.add("ScrapRoll.esp")

    def static(self, cls, fn, args):
        if cls.lower() == "math" and fn == "LogicalAnd":
            return args[0] & args[1]
        if cls.lower() == "scraprolllabels":
            return self.execute(self.labels, fn, args)
        if cls.lower() == "game" and fn == "GetFormFromFile":
            idx, plugin = args
            if plugin == "ScrapRoll.esp" and 0x7C0000 <= idx < 0x870000:
                return self.source.get(idx - 0x7C0000)
            if plugin == "ScrapRoll.esp" and 0x1800 <= idx < 0x1900:
                return self.atlas.get(idx - 0x1000)
        return super().static(cls, fn, args)

    def method(self, obj, fn, args):
        if isinstance(obj, Table):
            if fn == "GetSize":
                return len(obj.ids)
            if fn == "GetAt":
                core.check_index(obj.ids, args[0])
                value = obj.ids[args[0]]
                # The visual FLST's filler is a KYWD. The Papyrus expression
                # "GetAt(k) as VisualEffect" returns None for that record type.
                return None if obj is self.atlas[0x810] and value == runtime_id(SKIP) else value
            if fn in ("Find", "HasForm"):
                key = args[0].placed if isinstance(args[0], Ground) else args[0]
                return obj.positions.get(key, -1) if fn == "Find" else key in obj.positions
            raise AssertionError((fn, args))
        if fn == "GetName":
            if obj == 0x059AF8:
                return "연필"
            if obj == 0xF:
                return "병뚜껑"
            if obj in self.names:
                return self.names[obj]
        if obj == 0x867 and fn == "HasForm":
            return args[0] in core.LISTS[0x867]
        if isinstance(obj, Ground):
            if fn == "GetWorldSpace": return obj.world
            if fn == "GetFormID": return obj.placed
            if fn == "IsDestroyed": return getattr(obj,"destroyed",False)
            if fn == "GetCurrentDestructionStage": return getattr(obj,"stage",0)
            if fn == "GetScale":
                return obj.scale
            if fn in ("GetWidth", "GetLength", "GetHeight"):
                return obj.extents[("GetWidth", "GetLength", "GetHeight").index(fn)]
        if fn == "FindAllReferencesOfType" and args[0] in (self.source[0x800], self.source[0x802]):
            assert obj is self.state["orb"] and args[1] > 0
            return [r for r in self.nearby if r.form in args[0].positions]
        if fn == "AddItem" and isinstance(args[0], Ground):
            ref = args[0]
            assert obj == 0x14 and args[1:] == [1, True]
            assert self.state["live"] and not self.state["yard"] and not self.state["timed"]
            assert ref.placed not in self.source[0x801].positions and ref in self.nearby
            assert any(ref.form in self.source[k].positions for k in (0x800, 0x802))
            self.transfers.append(ref)
            if self.accept_transfer:
                self.inventory[ref.form] += 1
                self.nearby.remove(ref)
            return
        if fn in ("Play", "Stop") and obj in self.extra_art:
            dest = args[0]
            assert dest.form == core.PIN and not (dest.deleted or dest.disabled)
            if fn == "Play":
                assert args[1:] == [-1., None] and dest not in self.effects and dest.effect is None
                dest.model = self.extra_art[obj]
                self.effects[dest] = dest.effect = obj
                self.plays += 1
            else:
                assert self.effects[dest] == obj == dest.effect
                del self.effects[dest]
                dest.effect = None
                self.stops += 1
            return
        return super().method(obj, fn, args)


def prepare(sim, forms, pools):
    sim.reset(0)
    v = sim.state
    sim.plugins.remove("ScrapRoll.esp")
    sim.run("PrepareLibrary")
    assert not v["libraryReady"] and sim.run("FromShelf", 0) == -1
    sim.plugins.add("ScrapRoll.esp")
    for idx in (0x810, 0x811, 0x812):
        table = sim.atlas[idx].ids
        last = table.pop()
        sim.run("PrepareLibrary")
        assert not v["libraryReady"] and sim.run("FromInventory", forms[0], 1.) == -1
        table.append(last)
    sim.run("PrepareLibrary")
    assert v["libraryReady"] and v["expanded"] == len(forms)
    assert v["classNames"] == list(CLASSES) and v["stockCount"] == pools
    assert sim.run("FromShelf", -1) == sim.run("FromShelf", 17) == -1
    assert sim.run("CatalogName", len(forms)) is None
    assert sim.run("GetRow", None, -1, 1.) == -1
    assert sim.run("GetRow", sim.atlas[0x810].ids[0], 1, 1.) == -1
    for fx in (0x000001, 0x780000, 0x01FFFF):
        assert sim.run("GetRow", runtime_id(fx), -1, 1.) == -1
    assert not v["customLoaded"]
    sim.run("PrepareLibrary")


def check_slot(sim, index, row, source, expected, factor=1.):
    v = sim.state
    slot = index - 256
    assert 0 <= slot < 96 and v["rowNumber"][slot] == row + 1, (row, index)
    tier, axis, cls, width, tip, bottom = expected
    assert sim.run("TagOf", index) == source and v["sourceLabel"][slot] == source
    assert sim.run("TierOf", index) == tier and sim.run("MountType", index) == axis
    assert v["category"][slot] == cls and not v["reserved"][slot]
    carrier = sim.run("DisplayModel", index)
    assert carrier == core.PIN
    assert sim.run("Projection", index, carrier) == sim.atlas[0x810].ids[row]
    prominence = 1. if axis > 1 or cls in (2, 3) else (.58 if axis == 1 else 0.)
    for fn, target in (("ScaleOf", factor), ("SpanOf", width * factor), ("ItemTip", tip * factor),
                       ("HeightOf", bottom * factor), ("Longness", prominence)):
        assert math.isclose(sim.run(fn, index), target, rel_tol=5e-7, abs_tol=1e-5), (row, fn)


def runtime_rows(sim, forms, entries, rows):
    v = sim.state
    native, fallback, pickups = 0, 0, []
    candidates = v["totalJunk"] + v["totalGear"]
    for i, (fid, entry, expected) in enumerate(zip(forms, entries, rows, strict=True)):
        assert sim.run("CatalogName", i) == fid, i
        ref = Ground(fid, entry)
        v.update(grade=17, diameter=99.)
        found = sim.run("LooseIndex", ref)
        if i < candidates and expected:
            pickups.append(i)
            check_slot(sim, found, i, fid, expected)
            x, y, z = sorted(ref.extents)
            limit = (.15*x + .35*y + .50*z) / 52.4934375
            assert math.isclose(sim.run("SizeRequired", ref, 1.), limit, rel_tol=5e-7)
            v["diameter"] = limit - .001
            assert sim.run("LooseIndex", ref) == -1, i
            v.update(grade=expected[0], diameter=limit)
            assert sim.run("LooseIndex", ref) == found, i
            if expected[0]:
                v.update(grade=expected[0]-1, diameter=99.)
                assert sim.run("LooseIndex", ref) == -1, i
        else:
            assert found == -1, (i, entry["edid"], found)
        if not expected:
            continue
        art = sim.atlas[0x810].ids[i]
        index = sim.run("GetRow", art, i, 1.)
        assert sim.run("GetRow", art, -1, 1.) == index
        check_slot(sim, index, i, fid, expected)
        tier, _, cls = expected[:3]
        v.update(grade=tier, diameter=core.f32(core.GATES[tier]), volume=core.f32(core.GATES[tier] ** 3), pickup="")
        before = v["collected"]
        sim.run("ScoreItem", index)
        assert v["collected"] == before + 1 and v["diameter"] > core.GATES[tier]
        if sim.names[fid]:
            assert v["pickup"] == sim.names[fid], i
            native += 1
        else:
            assert v["pickup"] == SPECIAL.get(fid, KO[cls]), (i, cls, v["pickup"])
            fallback += 1
    assert not v["extensionFailures"] and v["wrong"] == 0
    shelf_count = 0
    for tier in range(17):
        v.update(grade=tier, scheduled=2)
        for slot, fx in enumerate(sim.atlas[0x820+tier].ids):
            sim.random_item = slot
            index = sim.run("NextItem")
            row = fx & 0xFFFF
            assert sim.run("TierOf", index) == tier and sim.run("TagOf", index) == forms[row]
            assert sim.run("Projection", index, core.PIN) == fx
            shelf_count += 1
    sim.random_item = None
    assert not v["extensionFailures"]
    return pickups, dict(source_rows=len(forms), transferable=len(pickups), rejected=len(forms)-len(pickups),
                         native_label_cases=native, korean_fallback_cases=fallback,
                         shelf_choices=shelf_count, signed_load_slot="ED")


def stress_slots(sim, forms, rows):
    sim.reset(17)
    sim.run("PrepareLibrary")
    v = sim.state
    fields = ("sourceLabel", "projectionTable", "rowNumber", "shelfTier", "axisNumber", "category",
              "outside", "bottom", "tipHeight", "prominence", "localScale")
    assert all(len(v[k]) == 96 for k in (*fields, "reserved"))
    valid = [i for i, dims in enumerate(rows) if dims]
    fx = sim.atlas[0x810].ids
    loaded = [sim.run("GetRow", fx[i], i, 1.) for i in valid[:96]]
    assert loaded == list(range(256, 352))
    # Count all 40 inbox positions, including the ring's normally empty one.
    owners = []
    for key in ("kept", "objects", "inbox"):
        for i in range(len(v[key])):
            owners.append((v[key], i))
    owners.extend(((v, "processingItem"), (v, "looseItem")))
    protected = len(owners)
    assert protected == 78
    for n, (holder, key) in enumerate(owners):
        holder[key] = loaded[n]
    v["reserved"][protected:] = [1]*(96-protected)
    snapshot = {k: v[k][:protected] for k in fields}
    assert sim.run("AvailableRow") == -1
    assert sim.run("GetRow", fx[valid[96]], -1, 1.) == -1
    for n, (holder, key) in enumerate(owners):
        holder[key] = -1
        assert sim.run("AvailableRow") == n and v["reserved"][n] == 1
        holder[key] = loaded[n]
        v["reserved"][n] = 0
    v["reserved"][protected:] = [0]*(96-protected)
    for i in valid[96:]:
        index = sim.run("GetRow", fx[i], i, 1.)
        assert 256 + protected <= index < 352 and sim.run("TagOf", index) == forms[i]
    # Another copy of the same world item can be larger without changing a kept copy.
    other = sim.run("GetRow", fx[valid[0]], valid[0], 1.75)
    assert other != loaded[0]
    check_slot(sim, other, valid[0], forms[valid[0]], rows[valid[0]], 1.75)
    assert all(v[k][:protected] == snapshot[k] for k in fields)
    assert not any(v["reserved"]) and v["extensionFailures"] == 0
    return dict(capacity=len(loaded), protected=protected, free_after_reservations=96-protected,
                additional_loads=len(valid)-96+1, full_pool_rejected=True, altered_live_slots=0)


def check_street_catalog(sim, forms, entries):
    """Evaluate every permitted ID and use the real Atlas visual for each base."""
    groups = json.loads((ROOT/"tools/street_ids.json").read_text("utf8"))
    sim.reset(17, orb=True)
    sim.run("PrepareLibrary")
    v=sim.state
    original=v["activeWorld"]
    v.update(activeWorld=0x3C, yard=False, indoor=False, mapLevel=0, live=False, timed=False)
    assert sorted(core.LISTS[0x867]) == sorted(base for base,_,_ in groups)
    normal = vehicles = 0
    claimed=set()
    for base,tag,placements in groups:
        index=forms.index(base)
        assert entries[index]["group"]=="MSTT" and tag in (1,2)
        for rid in placements:
            assert rid not in claimed and sim.execute(core.DATA,"StreetKind",[rid,base])==tag
            claimed.add(rid)
        normal+=len(placements) if tag==1 else 0
        vehicles+=len(placements) if tag==2 else 0
        ref=Ground(base,entries[index],placed=placements[0])
        ref.world=0x3C
        row=sim.run("LooseIndex",ref)
        assert row>=256 and sim.run("TagOf",row)==base and v["rowNumber"][row-256]==index+1, (hex(base),tag,row)
        ref.world=0x54BD5
        assert sim.run("LooseIndex",ref)==-1
        ref.world=0x3C
        ref.destroyed=True
        assert sim.run("LooseIndex",ref)==-1
        ref.destroyed=False
        if tag==2:
            ref.stage=1
            assert sim.run("LooseIndex",ref)==-1
            ref.stage=0
        ref.placed=0x01000000 | placements[0]
        assert sim.run("LooseIndex",ref)==-1
        ref.placed=groups[-1 if base==groups[0][0] else 0][2][0]
        assert sim.run("LooseIndex",ref)==-1
    v["activeWorld"]=original
    return {"base_forms":len(groups),"movable_props":normal,"vehicles":vehicles,"destroyed_rejected":True,
            "damaged_vehicles_rejected":True,"wrong_pair_or_world_rejected":True}


def check_transfers(sim, forms, entries, rows, pickups):
    sim.reset(17, orb=True)
    sim.run("PrepareLibrary")
    v = sim.state
    v.update(live=True, yard=False, timed=False)
    sim.stop_wait = .23
    sample = pickups[0]
    ref = Ground(forms[sample], entries[sample])
    for name in ("IsDisabled", "IsDeleted", "Is3DLoaded", "IsActivationBlocked", "GetContainer",
                 "IsQuestItem", "GetActorOwner", "GetActorRefOwner", "GetFactionOwner", "HasDirectLOS"):
        sim.invalid = {name}
        assert sim.run("LooseIndex", ref) == -1, name
    sim.invalid.clear()
    for fid in sim.source[0x801].ids:
        ref.placed = fid
        assert sim.run("LooseIndex", ref) == -1, fid
    ref.placed = None
    for factor in (0., -1.):
        ref.scale = factor
        assert sim.run("LooseIndex", ref) == -1
    ref.scale = 1.
    sim.nearby = [ref]
    v["scans"] = 1
    sim.accept_transfer = False
    sim.run("Salvage", v["generation"])
    assert sim.transfers == [ref] and v["looseItem"] == -1 and not v["worldFound"]
    sim.accept_transfer = True
    dense = set()
    for n, i in enumerate(pickups):
        factor = (.5, 1., 1.25)[n % 3]
        ref = Ground(forms[i], entries[i], factor)
        sim.nearby = [ref]
        channel = 1 if i < v["totalJunk"] else 2
        v.update(scans=channel, looseItem=-1)
        blocked = []
        if channel not in dense:
            # Each list advances once every three sweeps. Test untouched slots
            # 1..16, including invalid scale and blocked placements, before 17.
            dense.add(channel)
            denied = Ground(forms[i], entries[i], scale=0.)
            if sim.source[0x801].ids:
                denied.placed = sim.source[0x801].ids[0]
            blocked = [denied]*16
            sim.nearby = blocked + [ref]
            for cycle in (0, 1):
                v["scans"] = channel + cycle*3
                sim.run("Salvage", v["generation"])
                assert sim.nearby == blocked + [ref] and v["looseItem"] == -1 and v["earned"] == n
            v["scans"] = channel+6
        sim.run("Salvage", v["generation"])
        assert sim.nearby == blocked and sim.transfers[-1] is ref and sim.inventory[ref.form] == 1
        assert not ref.disabled and not ref.deleted and v["worldFound"] == n+1
        check_slot(sim, v["looseItem"], i, ref.form, rows[i], factor)
    assert dense == {1,2}
    assert not v["extensionFailures"] and v["earned"] == len(pickups)
    return dict(simulated_transfers=v["earned"], dense_slot_17_channels=sorted(dense), blocked_refs=len(sim.source[0x801].ids),
                failed_transfer_not_scored=True, scales=[.5, 1., 1.25])


def lifecycle(sim, forms, rows):
    """Move one actual shelf choice through the field, queue, shell and cleanup per tier."""
    for tier in range(17):
        sim.reset(tier, orb=True)
        sim.run("PrepareLibrary")
        v = sim.state
        v.update(live=False, yard=True, scheduled=2, rx=0., ry=0., rz=v["radius"]+.6,
                 pathSample=[100., 0., v["radius"]+.6, 1., 0., 90., 30., 1., 0.] + [0.]*15,
                 nextOut=39, nextIn=39)
        sim.random_item = v["stockCount"][tier]-1
        assert sim.run("SpawnProp", 0)
        sim.random_item = None
        effect = sim.atlas[0x820+tier].ids[-1]
        i = effect & 0xFFFF
        item = v["objects"][0]
        check_slot(sim, item, i, forms[i], rows[i])
        old = v["props"][0]
        assert old.effect == effect and old.model == (PREFIX | 0x780000 | i)
        v["fx"][0], v["fy"][0], v["fz"][0] = 50., 0., 0.
        sim.stop_wait = .033
        sim.run("ScanField", v["generation"])
        assert old.deleted and old.effect is None and v["inbox"][39] == item and v["nextIn"] == 0
        sim.stop_wait = .025
        sim.run("Collect", v["generation"])
        assert v["kept"][0] == item and v["nextOut"] == 0 and v["processingItem"] == -1
        assert v["collected"] == 1 and v["activeEffects"] == 1
        assert v["orb"].balanced() and v["orb"].placements == 1
        attached = v["pieces"][0]
        assert attached.effect == effect and attached.model == old.model
        assert attached.node == core.pin_name(rows[i][1], 0)
        assert v["lever"][0] + v["radOffset"][0] <= 1 + v["limits"][rows[i][1]] + 1e-5
        sim.run("ClearField", False)
        assert attached.deleted and not sim.effects and sim.run("BuildOrb")
        assert v["pieces"][0].effect == effect and v["kept"][0] == item
        assert v["orb"].balanced() and v["orb"].placements == 1
        sim.run("ClearField", True)
        assert not sim.effects and v["activeEffects"] == 0 and sim.plays == sim.stops == 3
    return dict(tiers=17, effect_plays=51, effect_stops=51, pivot_attachments_verified=34,
                retained_across_travel=True)


def verify_placeholders():
    # Both ordinary-looking editor IDs use the original placeholder artwork.
    fixture = dict(group="CONT", has_full=True, obnd=[-24,-24,0,24,24,48])
    for obj in ("Grill", "OvenRange"):
        row = dict(fixture, edid=f"Prewar_{obj}01",
                   modl=rf"SetDressing\{obj}\Placeholder{obj}01.nif")
        for cat in KEYS:
            assert rules.describe(row, cat) == "development_placeholder"
            for token in ("Place_Holder", "place-holder", "Place.Holder", "PLACE HOLDER"):
                assert rules.describe(dict(row, modl=row["modl"].replace("Placeholder", token)), cat) == "development_placeholder"
            # A valid replacement for the same base record is still a candidate.
            clean = dict(row, modl=rf"SetDressing\{obj}\Clean{obj}01.nif")
            assert isinstance(rules.describe(clean, cat), tuple)
            assert rules.describe(dict(clean, edid="DemoPlaceholder"), cat) == "development_placeholder"
    return {"models":2,"categories":len(KEYS),"replacement_paths":2}


def verify_families():
    """Check misleading substrings against known objects rather than the binary writer."""
    cases = {
        "DeskLamp02On": "Desk lamp", "DeskLamp02_Prewar": "Desk lamp",
        "DLC04RoundLamp01Blue": "Light fixture", "StreetLampBase01": "Light fixture",
        "LightOilLampOnOffSwitch": "Oil lamp", "MacClampASml01": "Scenery",
        "ColonialLamppostTall01": "Street lamp", "DLC04_StreetLamp01On": "Street lamp",
        "Cardboard_Box_Empty01": "Cardboard box", "CartWheeledGarage01": "Cart",
        "ShoppingCart01": "Cart", "BusStop01Shelter": "Structure",
        "CarSedan03": "Vehicle", "Bus01_Static": "Vehicle",
        "TaxidermyMolerat01": "Scenery",
    }
    for edid, expected in cases.items():
        row = dict(edid=edid, modl="SetDressing\\" + edid + ".nif", group="STAT")
        actual = CLASSES[rules.family(row, "scenery")]
        assert actual == expected, (edid, actual, expected)
    # A mod can reuse one of our editor IDs. Keep it in the seven catalog profiles.
    alias = dict(edid="BostonLand",modl="SetDressing\\Ballpark.nif",group="MISC",obnd=[0,0,0,15,21,28])
    assert 0 <= rules.describe(alias,"items")[1] < 7
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("--package-only", action="store_true", help="Skip source masters and BA2 name checks")
    options = parser.parse_args()
    raw = {k: p.read_bytes() for k, p in PATHS.items()}
    side, summary, src, vis, forms = assembled(raw)
    rows, facts = verify_rows(side, summary, vis)
    entries = [r for k in KEYS for r in side[k]]
    labels = core.Pex(raw["labels"])
    sim = Engine(src, vis, forms, entries, labels)
    prepare(sim, forms, facts["tier_sizes"])
    pickups, runtime = runtime_rows(sim, forms, entries, rows)
    assert len(pickups) == facts["categories"]["junk"] + facts["categories"]["items"]
    assert runtime["native_label_cases"] + runtime["korean_fallback_cases"] == facts["mapped"]
    assert runtime["shelf_choices"] == facts["unique_course_paths"]
    checks = {
        "plugins": facts, "pex": runtime, "slots": stress_slots(sim, forms, rows),
        "fallback_classification": verify_families(),
        "placeholders": verify_placeholders(),
        "salvage": check_transfers(sim, forms, entries, rows, pickups),
        "lifecycle": lifecycle(sim, forms, rows),
        "street_props": check_street_catalog(sim,forms,entries),
        "actor_zones": src.zone_stats,
        "installed": None if options.package_only else check_installed(options.data, side, src),
    }
    assert summary["unique_geometries"] == facts["geometry_codes"], "Incorrect packed geometry count"
    assert PATHS.keys().isdisjoint(core.FILES)
    inputs = {**PATHS, **core.FILES}
    assert len({p.name for p in inputs.values()}) == len(inputs)
    snapshot = {**raw, **core.RAW}
    for key, path in inputs.items():
        assert path.read_bytes() == snapshot[key], f"{path.name} changed mid-test. Re-run verification."
    report = {
        "scope": "Offline plugin inspection and real PEX with simulated engine objects, names and transfers. "
                 "No game launch, rendered output, concurrent VM execution or save testing.",
        "sha256": {p.name: sha256(snapshot[k]).hexdigest() for k, p in inputs.items()},
        "checks": checks,
    }
    body = json.dumps(report, indent=2) + "\n"
    output = ROOT / "qa/atlas-verify.json"
    if not options.package_only and (not output.exists() or output.read_text("utf8") != body):
        if output.is_symlink() or (output.exists() and output.stat().st_nlink != 1):
            raise ValueError("Refusing a linked output file")
        output.write_text(body, encoding="utf8", newline="\n")
    print(body, end="")


if __name__ == "__main__":
    main()
