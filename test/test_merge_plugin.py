"""Exercise the single-ESP linker without the game. Add --staged for built modules."""
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import merge_plugin as linker


MAIN, QUIET, COSTUME, ARCADE, YARD, EXTRAS, ATLAS = linker.MODULES
ORDER = b"KYWD ACTI ARMO STAT RFCT REGN CELL QUST FLST PERK ARMA MESG MUSC MUST ARTO".split()
MASTERS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm",
           "DLCworkshop02.esm", "DLCworkshop03.esm", "DLCNukaWorld.esm")
P = struct.pack
ONE, TWO, OUT = 0x01000000, 0x02000000, 0x07000000


def u(*ids):
    return P("<"+"I"*len(ids), *ids)


def field(key, value):
    return P("<4sH", key, len(value))+value


def rec(tag, uid, body, flags=0):
    return P("<4sIIIIHH", tag, len(body), flags, uid, 0, 131, 0)+body


def group(label, *rows, kind=0):
    body = b"".join(rows)
    if isinstance(label, int):
        label = u(label)
    return b"GRUP"+u(len(body)+24)+label+u(kind, 0, 0)+body


def scan(data):
    """Flat independent reader used only to check generated layouts."""
    at = 0
    while at < len(data):
        tag, size, flags, uid = struct.unpack_from("<4sIII", data, at)
        at += 24
        if tag == b"GRUP":
            yield tag, uid, data[at-16:at-12]
        else:
            yield tag, uid, data[at:at+size]
            at += size
    if at != len(data):
        raise ValueError("Incorrect record boundary")


def module(*groups, flags=0, masters=MASTERS[:1]):
    body = b"".join(groups)
    rows = list(scan(body))
    highest = max(fid & 0xffffff for tag, fid, _ in rows if tag != b"GRUP")
    header = (field(b"HEDR", P("<fII", 1., len(rows), highest+1)) +
              field(b"CNAM", b"Party1Noodle\0")+field(b"SNAM", b"Original fixture\0"))
    for master in masters:
        header += field(b"MAST", master.encode()+b"\0")+field(b"DATA", bytes(8))
    return rec(b"TES4", 0, header, flags)+body


def fixture():
    # Deliberately embed local-ID lookalikes inside literals and transforms.
    literal = u(ONE+0x800)
    name = field(b"EDID", b"Fixture\0")
    vmad = field(b"VMAD", P("<4H", 6, 2, 1, 4)+b"Test"+bytes(3))
    def single(tag, fid, payload=name, flags=0):
        return group(tag, rec(tag, fid, payload, flags))
    def links(*ids):
        return b"".join(field(b"LNAM", u(i)) for i in ids)
    def effect(model):
        return field(b"DATA", u(model, 0, 4))
    cell = ONE+0x800
    pose = field(b"DATA", literal*6)
    base = field(b"NAME", u(cell+5))
    parent = group(cell, rec(b"REFR", cell+1, field(b"NAME", u(0x34))+pose, 0x400), kind=8)
    child = group(cell, rec(b"REFR", cell+2, base+field(b"XESP", u(cell+1, 1))+pose), kind=9)
    visible = group(cell, rec(b"REFR", cell+4, base+pose), kind=10)
    interior = rec(b"CELL", cell, field(b"DATA", b"\x01\0")+field(b"XCCM", u(cell+3))+
                   field(b"XCIM", u(0x711))+field(b"XCLW", literal))
    blocks = group(8, group(4, interior, group(cell, parent, child, visible, kind=6), kind=3), kind=2)
    return {
        MAIN: module(single(b"ACTI", ONE+0x810, vmad+field(b"PNAM", literal)),
                     single(b"QUST", ONE+0x800, vmad),
                     single(b"FLST", ONE+0x861, links(ONE+0x810, ONE+0xd00)),
                     single(b"RFCT", ONE+0xd00, effect(ONE+0xc00)),
                     single(b"MESG", ONE+0x830, field(b"INAM", u(0))+field(b"DNAM", literal)),
                     group(b"MUST", rec(b"MUST", ONE+0x851, field(b"CNAM", literal)),
                           rec(b"MUST", ONE+0x852, name)),
                     single(b"MUSC", ONE+0x850, field(b"TNAM", u(ONE+0x851, ONE+0x852))),
                     single(b"ARTO", ONE+0xc00)),
        QUIET: module(single(b"PERK", ONE+0x800, field(b"EPFD", literal), 4), flags=0x201),
        COSTUME: module(single(b"ARMO", ONE+0x800, field(b"MODL", u(ONE+0x802))+
                               field(b"KWDA", u(0x300, 0x504))),
                        single(b"ARMA", ONE+0x802, field(b"RNAM", u(0x101))), flags=0x201),
        ARCADE: module(single(b"FLST", ONE+0x800, links(0x918))),
        YARD: module(single(b"STAT", cell+5, field(b"DNAM", literal+u(0, 1, 2))),
                     single(b"REGN", cell+3, field(b"RDWT", u(0x901, 100, 0))),
                     group(b"CELL", blocks), single(b"FLST", cell+8, links(cell+5))),
        EXTRAS: module(single(b"FLST", OUT+0x800, links(*(i*ONE+0x810 for i in range(7)))),
                       masters=MASTERS),
        ATLAS: module(group(b"KYWD", rec(b"KYWD", TWO+0x880, name),
                            rec(b"KYWD", TWO+0x876543, name)),
                      single(b"FLST", TWO+0x810, links(TWO+0x880, ONE+0x800,
                                                     TWO+0x876543, TWO+0x10000)),
                      single(b"RFCT", TWO+0x10000, effect(TWO+0x780000)),
                      single(b"ARTO", TWO+0x780000), masters=(MASTERS[0], EXTRAS)),
        "Scripts/Example.pex": b"Only plugin entries are linked",
    }


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.files = fixture()
        self.blob = linker.merge(self.files)
        self.rows = list(scan(self.blob))
        self.records = {uid & 0xffffff: body for tag, uid, body in self.rows
                        if tag not in (b"TES4", b"GRUP")}

    def test_roundtrip_and_headers(self):
        linker.verify(self.blob, self.files)
        self.assertEqual(self.files, fixture())
        self.assertEqual(linker.merge(dict(reversed(self.files.items()))), self.blob)
        for name in (MAIN, ARCADE):
            payload = self.files[name]
            self.files[name] = payload[:8]+u(0x200)+payload[12:]
            self.assertEqual(linker.merge(self.files), self.blob)
        self.assertEqual(self.blob[8:16], bytes(8))
        self.assertEqual(struct.unpack_from("<fII", self.blob, 30),
                         (1., len(self.rows)-1, max(self.records)+1))
        self.assertEqual([v for t, n, v in self.rows if t == b"GRUP" and n == 0], ORDER)
        self.assertTrue(all(uid >> 24 == 7 for tag, uid, _ in self.rows if tag not in (b"TES4", b"GRUP")))
        self.assertTrue(self.rows[0][2].endswith(b"".join(
            field(b"MAST", key.encode()+b"\0")+field(b"DATA", bytes(8)) for key in MASTERS)))

    def test_qualified_fields_and_master_resolution(self):
        records = self.records
        self.assertEqual(records[0x1000], field(b"EPFD", u(ONE+0x800)))
        self.assertTrue(records[0x1100].startswith(field(b"MODL", u(OUT+0x1102))))
        self.assertEqual(records[0x1200], field(b"LNAM", u(0x918)))
        self.assertEqual(records[0x850], field(b"TNAM", u(OUT+0x851, OUT+0x852)))
        self.assertEqual(records[0xD00], field(b"DATA", u(OUT+0xC00, 0, 4)))
        self.assertEqual(records[0x10000], field(b"DATA", u(OUT+0x780000, 0, 4)))
        self.assertEqual(records[0x1810], b"".join(field(b"LNAM", u(OUT+i))
                         for i in (0x1880, 0x7c0800, 0x876543, 0x10000)))
        self.assertEqual(records[0x7c0800], b"".join(field(b"LNAM", u(i*ONE+0x810)) for i in range(7)))
        for fid in (0x800, 0x810, 0x830, 0x851, 0x1000):
            self.assertIn(records[fid], self.files[QUIET if fid == 0x1000 else MAIN])

    def test_cell_hierarchy_and_enable_parent(self):
        local = 0x79e800
        cell = OUT+local
        self.assertEqual([(k, label) for tag, k, label in self.rows if tag == b"GRUP" and k],
                         [(2, u(8)), (3, u(4))]+[(k, u(cell)) for k in (6, 8, 9, 10)])
        self.assertIn(field(b"XCCM", u(cell+3)), self.records[local])
        self.assertEqual(self.records[local+2], field(b"NAME", u(cell+5))+
                         field(b"XESP", u(cell+1, 1))+field(b"DATA", u(ONE+0x800)*6))
        self.assertEqual(self.records[local+8], field(b"LNAM", u(cell+5)))

    def test_bad_inputs(self):
        for key, before, after in (
                (ARCADE, b"Fallout4.esm", b"Unknown0.esm"),
                (EXTRAS, b"DLCCoast.esm", b"DLCother.esm"),
                (YARD, u(8, 2, 0, 0), u(9, 2, 0, 0)),
                (YARD, u(ONE+0x800, 9), u(ONE+0x802, 9)),
                (YARD, field(b"XESP", u(ONE+0x801, 1)), field(b"XESP", u(ONE+0x804, 1))),
                (MAIN, field(b"LNAM", u(ONE+0xd00)), field(b"LNAM", u(ONE+0xd01))),
                (MAIN, u(ONE+0x851, ONE+0x852), u(ONE+0x810, ONE+0x852)),
                (COSTUME, field(b"MODL", u(ONE+0x802)), field(b"MODL", u(0x09000802))),
                (ATLAS, u(TWO+0x876543), u(TWO+0x7c0800)),
                (MAIN, b"TNAM", b"XXXX")):
            changed = self.files[key].replace(before, after)
            self.assertNotEqual(changed, self.files[key])
            with self.subTest(name=key, value=before), self.assertRaises(ValueError):
                linker.merge({**self.files, key: changed})
        for invalid in (self.files[QUIET][:-1], b"", None, bytearray(self.files[QUIET])):
            with self.assertRaises(ValueError):
                linker.merge({**self.files, QUIET: invalid})
        with self.assertRaises(ValueError):
            linker.merge({**self.files, "Another.esp": b""})
        with self.assertRaises(ValueError):
            linker.merge({k: v for k, v in self.files.items() if k != ARCADE})

    def test_verify_rejects_mutations(self):
        for i in (8, 34, 38, self.blob.index(b"GRUP")+4, self.blob.index(b"VMAD")+14,
                  self.blob.index(b"XESP")+6, self.blob.index(b"XCLW")+6, len(self.blob)-1):
            changed = bytearray(self.blob)
            changed[i] ^= 1
            with self.subTest(offset=i), self.assertRaises(ValueError):
                linker.verify(bytes(changed), self.files)


def staged():
    files = {name: (ROOT/"build/Arcade"/name).read_bytes() for name in linker.MODULES}
    blob = linker.merge(files)
    linker.verify(blob, files)
    by_type = {}
    for key, raw in files.items():
        add = {MAIN: 0, QUIET: 0x800, COSTUME: 0x900, ARCADE: 0xa00,
               YARD: 0x79e000, EXTRAS: 0x7c0000, ATLAS: 0x1000}[key]
        for kind, uid, _ in scan(raw):
            if kind in (b"TES4", b"GRUP"):
                continue
            local = uid & 0xffffff
            updated = OUT+local+(0 if key == ATLAS and local >= 65536 else add)
            if updated in by_type:
                raise ValueError("Duplicate linked object")
            by_type[updated] = kind
    if by_type != {uid: k for k, uid, _ in scan(blob) if k not in (b"TES4", b"GRUP")}:
        raise ValueError("Record roster changed")
    print(f"Verified {len(by_type):,} linked records in memory, {len(blob):,} bytes")


if __name__ == "__main__":
    if "--staged" in sys.argv:
        sys.argv.remove("--staged")
        staged()
    unittest.main()
