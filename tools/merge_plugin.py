"""Link the seven authored Scrap Roll modules into one normal Fallout 4 ESP.

The accepted schemas are deliberately limited to our uncompressed generators.
Inputs and output are immutable byte strings. No game files are opened here.
"""
from __future__ import annotations

import struct


MAIN = "ScrapRoll.esp"
QUIET = "ScrapRollQuiet.esl"
COSTUME = "ScrapRollCostume.esl"
ARCADE = "ScrapRollArcade.esp"
YARD = "ScrapRollYard.esp"
EXTRAS = "ScrapRollExtras.esp"
ATLAS = "ScrapRollAtlas.esp"
MASTERS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm",
           "DLCworkshop02.esm", "DLCworkshop03.esm", "DLCNukaWorld.esm")
MODULES = (MAIN, QUIET, COSTUME, ARCADE, YARD, EXTRAS, ATLAS)
_OUTPUT = "<linked>"
_PREFIX = len(MASTERS) << 24
_MASK = 0xFFFFFF
_OFFSET = {MAIN: 0, QUIET: 0x800, COSTUME: 0x900, ARCADE: 0xA00, YARD: 0x79E000,
           EXTRAS: 0x7C0000, ATLAS: 0x1000, _OUTPUT: 0}
_ORDER = b"KYWD ACTI ARMO STAT RFCT REGN CELL QUST FLST PERK ARMA MESG MUSC MUST ARTO".split()
_TOP = {
    MAIN: b"ACTI QUST FLST RFCT MESG MUST MUSC ARTO".split(),
    QUIET: [b"PERK"], COSTUME: [b"ARMO", b"ARMA"], ARCADE: [b"FLST"],
    YARD: b"STAT REGN CELL FLST".split(), EXTRAS: [b"FLST"],
    ATLAS: b"KYWD FLST RFCT ARTO".split(), _OUTPUT: _ORDER,
}
_REC = struct.Struct("<4sIIIIHH")
_SUB = struct.Struct("<4sH")
_U32 = struct.Struct("<I")
_HEDR = struct.Struct("<fII")
_AUTHOR = b"Party1Noodle\0"

# An unknown extension could hide a reference. Fail closed until the generating
# code and this list agree. Only the qualified slots below are ever rewritten.
_FIELDS = {k: frozenset(v.split()) for k, v in {
    b"KYWD": b"EDID",
    b"ACTI": b"EDID VMAD OBND MODL MODT FULL PNAM FNAM",
    b"ARMO": b"EDID OBND FULL MOD2 BOD2 RNAM KSIZ KWDA DESC INDX MODL DATA FNAM",
    b"STAT": b"EDID OBND MODL MODT FULL DNAM",
    b"RFCT": b"EDID DATA",
    b"REGN": b"EDID RCLR RDAT RDWT",
    b"CELL": b"EDID FULL DATA XCLL XCLW XCIM XCCM",
    b"REFR": b"EDID NAME DATA XSCL XPRM XESP",
    b"QUST": b"EDID VMAD DNAM NEXT ANAM",
    b"FLST": b"EDID LNAM",
    b"PERK": b"EDID DESC DATA PRKE EPFT EPFB EPFD PRKF",
    b"ARMA": b"EDID BOD2 RNAM DNAM MOD2 MOD3",
    b"MESG": b"EDID DESC INAM DNAM ITXT",
    b"MUSC": b"EDID FNAM PNAM WNAM TNAM",
    b"MUST": b"EDID CNAM FLTV DNAM ANAM",
    b"ARTO": b"EDID OBND MODL MODT DNAM",
}.items()}
_REQUIRED = {
    b"REFR": {b"NAME", b"DATA"}, b"CELL": {b"DATA"}, b"ARMO": {b"MODL"},
    b"RFCT": {b"DATA"}, b"MUSC": {b"TNAM"},
}
# (exact byte count, offset, required destination record type, nullable)
# A destination type only applies to records defined by a project module.
_SLOTS = {
    (b"FLST", b"LNAM"): (4, 0, None, False),
    (b"ARMO", b"MODL"): (4, 0, b"ARMA", False),
    (b"ARMO", b"RNAM"): (4, 0, b"RACE", False),
    (b"ARMA", b"RNAM"): (4, 0, b"RACE", False),
    (b"MESG", b"INAM"): (4, 0, None, True),
    (b"REFR", b"NAME"): (4, 0, b"STAT", False),
    (b"REFR", b"XESP"): (8, 0, b"REFR", False),
    (b"CELL", b"XCCM"): (4, 0, b"REGN", True),
    (b"CELL", b"XCIM"): (4, 0, b"IMGS", True),
    (b"STAT", b"DNAM"): (16, 4, b"MATO", True),
}


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _field(tag, data):
    return _SUB.pack(tag, len(data)) + data


def _fields(data, at, end):
    while at < end:
        _require(at+6 <= end, "Truncated subrecord")
        tag, size = _SUB.unpack_from(data, at)
        at += 6
        _require(at+size <= end and tag != b"XXXX", "Invalid subrecord length")
        yield tag, at, size
        at += size


def _target(module, local):
    # The Atlas encodes display dimensions and projection indices in high
    # local IDs. Moving only the low support table preserves those numbers.
    if module != ATLAS or local < 0x10000:
        local += _OFFSET[module]
    _require(0x800 <= local < _MASK, "Local FormID or next object ID overflow")
    return _PREFIX | local


class _Link:
    """Resolve dependencies by the original module and local ID, including forward links."""
    def __init__(self):
        self.ids = {}
        self.refs = {}
        self.persistent = {}
        self.parents = []
        self.bodies = {key: bytearray() for key in _ORDER}
        self.children = 0
        self.description = None

    def resolve(self):
        for final, (owner, kind) in self.refs.items():
            record = self.ids.get(final)
            if not record or record[0] != owner or (kind and record[1] != kind):
                raise ValueError(f"Missing or mistyped {owner} reference to {final:08X}")
        for parent, cell in self.parents:
            _require(self.persistent.get(parent) == cell, "Invalid enable parent or wrong cell")

    def finish(self):
        self.resolve()
        count = len(self.ids) + len(_ORDER) + self.children
        head = _field(b"HEDR", _HEDR.pack(1., count, (max(self.ids) & _MASK)+1))
        head += _field(b"CNAM", _AUTHOR) + _field(b"SNAM", self.description)
        for name in MASTERS:
            head += _field(b"MAST", name.encode("ascii")+b"\0") + _field(b"DATA", bytes(8))
        out = bytearray(_REC.pack(b"TES4", len(head), 0, 0, 0, 131, 0) + head)
        for label, body in self.bodies.items():
            _require(body, "Missing top-level group")
            out += struct.pack("<4sI4sIII", b"GRUP", len(body)+24, label, 0, 0, 0)
            out += body
        return bytes(out)


class _Image:
    """Validate one module and relocate in a private buffer without resizing fields."""
    def __init__(self, link, name, blob):
        _require(type(blob) is bytes and len(blob) >= 24, f"Missing or invalid {name}")
        self.link, self.name, self.data = link, name, bytearray(blob)
        self.masters = (MASTERS if name in (EXTRAS, _OUTPUT) else
                        (MASTERS[0], EXTRAS) if name == ATLAS else MASTERS[:1])
        self.prefix = len(self.masters)
        self.max_local = self.count = 0
        tag, n, flags, uid, stamp, version, extra = _REC.unpack_from(blob)
        modes = (0, 0x200) if name in (MAIN, ARCADE) else (0x201,) if name in (QUIET, COSTUME) else (0,)
        _require((tag, uid, stamp, version, extra) == (b"TES4", 0, 0, 131, 0)
                 and flags in modes and n+24 <= len(blob), f"Invalid TES4 header in {name}")
        entries = [(k, blob[p:p+m]) for k, p, m in _fields(blob, 24, n+24)]
        _require([k for k, _ in entries] == [b"HEDR", b"CNAM", b"SNAM"] +
                 [b"MAST", b"DATA"]*len(self.masters), f"Invalid TES4 fields in {name}")
        hedr, author, desc = (entry[1] for entry in entries[:3])
        _require(len(hedr) == 12 and author == _AUTHOR and desc.endswith(b"\0"),
                 f"Invalid project header in {name}")
        for master, (_, value), (_, size) in zip(self.masters, entries[3::2], entries[4::2]):
            _require(value == master.encode("ascii")+b"\0" and size == bytes(8),
                     f"Incorrect master or index in {name}")
        if name == MAIN:
            link.description = desc
        self.groups(n+24, len(blob))
        _require(hedr == _HEDR.pack(1., self.count, self.max_local+1), f"Bad HEDR in {name}")
        _require(name not in (MAIN, ARCADE, QUIET, COSTUME) or self.max_local <= 0xFFF,
                 f"Out-of-range local ID in {name}")

    def reference(self, at, kind=None, nullable=False):
        raw, = _U32.unpack_from(self.data, at)
        if not raw and nullable:
            return 0
        index, local = raw >> 24, raw & _MASK
        _require(index <= self.prefix and local, "Invalid reference or master index")
        owner = self.name if index == self.prefix else self.masters[index]
        if owner in MASTERS:
            final = MASTERS.index(owner) << 24 | local
        else:
            _require(local >= 0x800, "Out-of-range module reference")
            final = _target(owner, local)
            old_owner, old_type = self.link.refs.get(final, (owner, None))
            _require(owner == old_owner and not (old_type and kind and old_type != kind),
                     "Conflicting reference targets")
            self.link.refs[final] = (owner, kind or old_type)
        _U32.pack_into(self.data, at, final)
        return final

    def payload(self, tag, pos, stop, cell, form):
        seen = set()
        for field, at, size in _fields(self.data, pos, stop):
            if field not in _FIELDS[tag]:
                raise ValueError(f"Unsupported field {tag!r}.{field!r}")
            _require(field not in seen or field in {b"LNAM", b"ITXT", b"RDWT"} or tag == b"PERK",
                     "Repeated field in generated record")
            seen.add(field)
            slot = _SLOTS.get((tag, field))
            if slot:
                length, offset, target, nullable = slot
                _require(size == length, "Wrong FormID field size")
                linked = self.reference(at+offset, target, nullable)
                if field == b"XESP":
                    _require(linked != form, "Self-referencing enable parent")
                    self.link.parents.append((linked, cell))
            elif (tag, field) in ((b"MUSC", b"TNAM"), (b"ARMO", b"KWDA")):
                _require(size > 0 and size % 4 == 0, "Malformed FormID vector")
                for offset in range(at, at+size, 4):
                    self.reference(offset, b"MUST" if tag == b"MUSC" else b"KYWD")
            elif tag == b"RFCT" and field == b"DATA":
                _require(size == 12, "Malformed visual effect")
                self.reference(at, b"ARTO")
                self.reference(at+4, b"EFSH", True)
            elif tag == b"REGN" and field == b"RDWT":
                _require(size == 12, "Malformed weather entry")
                self.reference(at, b"WTHR")
                self.reference(at+8, b"GLOB", True)
            elif tag == b"CELL" and field == b"DATA":
                _require(size == 2 and self.data[at] & 1, "Expected an interior CELL")
            elif tag == b"REFR" and field == b"DATA":
                _require(size == 24, "Malformed placement")
            elif field == b"VMAD":
                # The two script declarations contain no properties or form links.
                _require(size >= 11 and self.data[at:at+6] == b"\x06\0\x02\0\x01\0"
                         and int.from_bytes(self.data[at+6:at+8], "little")+11 == size
                         and self.data[at+size-3:at+size] == bytes(3), "Unsupported VMAD layout")
        _require(seen and _REQUIRED.get(tag, set()) <= seen, "Missing generated record fields")

    def members(self, pos, end):
        _require(pos < end, "Empty record group")
        while pos < end:
            _require(pos+24 <= end, "Truncated record header")
            tag, n, flags, uid, stamp, version, extra = _REC.unpack_from(self.data, pos)
            group = tag == b"GRUP"
            stop = pos+n+(0 if group else 24)
            _require(pos+24 <= stop <= end, "Bad record or GRUP boundary")
            _require(stamp == extra == 0 and version == (0 if group else 131),
                     "Unexpected record metadata")
            self.count += 1
            yield tag, pos, stop, flags, uid
            pos = stop

    def record(self, entry, expected, cell=0, group=0):
        tag, pos, stop, flags, uid = entry
        local = uid & _MASK
        _require(tag == expected and uid >> 24 == self.prefix and local >= 0x800,
                 "Unexpected record type, override or local ID")
        if tag == b"REFR":
            _require(flags in ((0x400, 0xC00) if group == 8 else (0,)),
                     "Reference in wrong persistence group")
        else:
            _require(flags == (4 if tag == b"PERK" else 0), "Unexpected record flags")
        self.max_local = max(local, self.max_local)
        final = _target(self.name, local)
        if final in self.link.ids:
            other = self.link.ids[final][0]
            raise ValueError(f"FormID collision at {final:08X} between {other} and {self.name}")
        self.link.ids[final] = (self.name, tag)
        if group == 8:
            self.link.persistent[final] = cell
        _U32.pack_into(self.data, pos+12, final)
        self.payload(tag, pos+24, stop, cell, final)
        return final

    def interiors(self, start, end, block=None):
        """Block and sub-block labels are decimal digits of the local CELL ID."""
        expected = 2 if block is None else 3
        previous = -1
        for tag, pos, stop, digit, kind in self.members(start, end):
            _require(tag == b"GRUP" and kind == expected and previous < digit < 10,
                     "Invalid or duplicate interior block")
            self.link.children += 1
            previous = digit
            if block is None:
                self.interiors(pos+24, stop, digit)
                continue
            rows = self.members(pos+24, stop)
            for entry in rows:
                cell = self.record(entry, b"CELL")
                _require((cell & _MASK) % 100 == 10*digit+block, "Interior CELL in wrong block")
                nested = next(rows, None)
                _require(nested and nested[0] == b"GRUP" and nested[4] == 6 and nested[3] == entry[4],
                         "Expected matching CELL children")
                self.link.children += 1
                _U32.pack_into(self.data, nested[1]+8, cell)
                kinds = []
                for sig, off, limit, label, child in self.members(nested[1]+24, nested[2]):
                    _require(sig == b"GRUP" and child in (8, 9, 10) and label == entry[4],
                             "Invalid child group label or type")
                    self.link.children += 1
                    kinds.append(child)
                    _U32.pack_into(self.data, off+8, cell)
                    for ref in self.members(off+24, limit):
                        self.record(ref, b"REFR", cell, child)
                _require(kinds in ([8, 9], [8, 9, 10]), "Unexpected interior child group layout")

    def groups(self, start, end):
        labels = []
        for sig, pos, stop, _, kind in self.members(start, end):
            label = bytes(self.data[pos+8:pos+12])
            _require(sig == b"GRUP" and not kind and label in _TOP[self.name] and label not in labels,
                     "Unexpected or repeated top-level group")
            labels.append(label)
            if label == b"CELL":
                self.interiors(pos+24, stop)
            else:
                for entry in self.members(pos+24, stop):
                    self.record(entry, label)
            if self.name != _OUTPUT:
                self.link.bodies[label] += self.data[pos+24:stop]
        _require(set(labels) == set(_TOP[self.name]), f"Missing group in {self.name}")
        if self.name == _OUTPUT:
            _require(labels == _ORDER, "Incorrect linked group order")


def merge(files: dict[str, bytes]) -> bytes:
    """Return the single normal ESP. Additional asset entries are ignored."""
    _require(isinstance(files, dict) and all(isinstance(k, str) for k in files), "Expected a file map")
    plugins = {k for k in files if k.lower().endswith((".esp", ".esl", ".esm"))}
    _require(plugins == set(MODULES), "Expected the seven Scrap Roll modules")
    link = _Link()
    for name in MODULES:
        _Image(link, name, files[name])
    return link.finish()


def verify(blob: bytes, files: dict[str, bytes]) -> None:
    """Check the finished disk layout and graph, then compare every linked byte."""
    check = _Link()
    _Image(check, _OUTPUT, blob)
    check.resolve()
    del check
    _require(blob == merge(files), "Plugin differs from the linked source modules")
