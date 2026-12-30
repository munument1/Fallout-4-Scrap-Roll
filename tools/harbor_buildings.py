"""Resolve Commonwealth base forms to the installed game's own model names.

Only record metadata and length-prefixed BA2 filenames are read. Nothing in a
mesh payload is opened. The catalog is a local build input, never an asset pack.
Use the original placement origin, rotation and scale, even for off-center LODs.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import re
from struct import Struct

import commonwealth_survey as cs


@dataclass(frozen=True, slots=True)
class Entry:
    base: int
    edid: str
    kind: str
    flags: int
    bounds: tuple
    model: str
    lod: tuple
    lod_slots: tuple
    category: str
    subtype: str
    kit: str
    has_swaps: bool

    @property
    def obnd(self):
        return self.bounds

    @property
    def shell(self):
        """Explicitly placed LOD proxy. Its MODL is already the distant model."""
        return self.category == "proxy" and self.model.casefold().startswith("lod/")


class Inventory(dict):
    def __init__(self):
        super().__init__()
        self.counts = Counter()


_BA2 = Struct("<4sI4sIQ")
_SIZE = Struct("<H")
_TAGS = {b"EDID", b"MODL", b"OBND", b"MNAM", b"MODS"}
_FILE = re.compile(r"[A-Za-z0-9_ .()-]+")


def _names(path):
    """Seek directly to the general archive's string table, bypassing all files."""
    with path.open("rb") as f:
        magic, _, kind, n, offset = _BA2.unpack(f.read(_BA2.size))
        if magic != b"BTDX" or kind != b"GNRL" or not _BA2.size <= offset < path.stat().st_size:
            raise ValueError(f"Invalid general BA2 directory in {path.name}")
        f.seek(offset)
        for _ in range(n):
            length, = _SIZE.unpack(f.read(_SIZE.size))
            name = f.read(length)
            if len(name) != length:
                raise ValueError(f"Truncated name table in {path.name}")
            yield name.decode("latin1").replace("\\", "/")


def _available(folder, counts):
    paths = set()
    for stem in ("Meshes", "MeshesExtra", "Nvflex", "Startup"):
        archive = folder/f"Fallout4 - {stem}.ba2"
        if not archive.is_file():
            if stem == "Meshes":
                raise FileNotFoundError(archive.name)
            continue
        for name in _names(archive):
            k = name.casefold()
            if not k.startswith("meshes/"):
                continue
            if k.endswith(".bto"):
                counts["excluded_bto"] += 1
            elif k.startswith("meshes/precombined/"):
                counts["excluded_precombined"] += 1
            elif k.endswith(".nif"):
                paths.add(k[7:])
    counts["archive_nifs"] = len(paths)
    return paths


def _resolve(raw, available):
    # MNAM slots are fixed buffers. Bytes after the FIRST nul can be nonzero.
    try:
        path = raw.partition(b"\0")[0].decode("ascii").replace("\\", "/")
    except UnicodeDecodeError:
        return ""
    if path.casefold().startswith("meshes/"):
        path = path[7:]
    if path.casefold() not in available or any(
            not _FILE.fullmatch(part) or part.endswith((" ", ".")) for part in path.split("/")):
        return ""
    return path


def _slots(raw, available, counts):
    if not raw:
        return ("",)*4
    if len(raw) != 4*260:
        counts["unrecognized_mnam"] += 1
        return ("",)*4
    result = []
    for pos in range(0, len(raw), 260):
        slot = raw[pos:pos+260]
        filename = _resolve(slot, available)
        if not filename and slot[0]:
            counts["unresolved_lod_slots"] += 1
        result.append(filename)
    return tuple(result)


def load(data=None):
    """Return numeric base ID -> Entry. Accept a Data directory or Fallout4.esm.

    All paths are relative to Meshes and use forward slashes. The lod tuple
    removes empty slots and repeated filenames in source order. lod_slots
    retains all four positions. A shell's lod may repeat its model. The height
    of an MNAM substitute cannot be inferred from its source OBND alone.
    """
    source = cs.resolve_source(data)
    out = Inventory()
    available = _available(source.parent, out.counts)
    with source.open("rb", buffering=1024*1024) as f:
        directory = cs._directory(f)
        for kind in sorted(cs.BASE_GROUPS & directory.keys()):
            start, stop = directory[kind]
            f.seek(start)
            while f.tell() < stop:
                tag, size, flags, fid, end = cs._span(f, stop)
                if tag != kind or flags & cs.DELETED:
                    f.seek(end)
                    continue
                fields = cs._fields(cs._payload(f, size, flags), _TAGS)
                if len(fields.get(b"OBND", b"")) != cs.BOX.size or not fields.get(b"MODL"):
                    continue
                edid = cs._text(fields.get(b"EDID", b""))
                bounds = cs.BOX.unpack(fields[b"OBND"])
                name = kind.decode("ascii")
                family = cs.classify(edid, cs._text(fields[b"MODL"]), name, bounds)
                if not family:
                    continue
                model = _resolve(fields[b"MODL"], available)
                if not model:
                    out.counts["unresolved_models"] += 1
                    continue
                raw = fields.get(b"MNAM") if kind == b"STAT" else None
                slots = _slots(raw, available, out.counts)
                lod = tuple(dict.fromkeys(path for path in slots if path))
                out[fid] = Entry(fid, edid, name, flags, bounds, model, lod, slots,
                                 *family, b"MODS" in fields)
    out.counts.update(bases=len(out), bases_with_lod=sum(bool(e.lod) for e in out.values()),
                      named_shells=sum(e.shell for e in out.values()))
    return out


def coverage(inventory, survey, transform, radius=12300.):
    """Summarize enabled placements whose world boxes touch one stage square.

    A survey 'building' can be a one-bay vertical stack. The broad count is
    a footprint filter for review, never a claim that a mesh is self-contained.
    """
    x, y, scale = transform
    reach = radius/scale
    bounds = x-reach, y-reach, x+reach, y+reach
    counts, unique = defaultdict(Counter), defaultdict(set)
    for p in survey.placements(bounds, ("architecture", "landmark", "assembly", "proxy")):
        entry = inventory.get(p.base)
        if not entry:
            counts["unresolved"]["references"] += 1
            continue
        if entry.shell:
            key = "named_shell"
        elif entry.kind != "STAT":
            key = entry.kind+"_"+p.category
        else:
            key = p.subtype if p.category == "architecture" else p.category
        unique[key].add(p.base)
        group = counts[key]
        group["references"] += 1
        group["with_lod"] += int(bool(entry.lod))
        group["conditional"] += int(bool(p.enable_parent))
        w, d, h = p.dimensions
        group["broad_600x600x650"] += int(min(w,d) >= 600 and h >= 650)
    for key, refs in unique.items():
        counts[key]["bases"] = len(refs)
    return {"stage_half_width": radius, "world_bounds": bounds, "groups": dict(counts)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data")
    parser.add_argument("--survey", help="Optional existing local survey database, opened read-only")
    args = parser.parse_args()
    inventory = load(args.data)
    result = {"catalog": inventory.counts}
    if args.survey:
        from harbor_ground import TRANSFORM, PLAY, EDGE
        with cs.Survey(args.survey) as survey:
            result["maps"] = {stage: [coverage(inventory, survey, t, r) for r in (PLAY, EDGE)]
                              for stage, t in TRANSFORM.items()}
    print(json.dumps(result, indent=2, sort_keys=True))
