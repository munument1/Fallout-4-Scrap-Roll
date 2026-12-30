"""Build or check the optional data-only ScrapRollQuiet.esl.

Run this script without arguments to build. Use --check for a read-only check.
The file is authored here from typed Fallout 4 fields. No installed game files,
DLC records or third-party assets are read by this generator.
"""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack, unpack_from

OUT = Path(__file__).resolve().parents[1] / "standalone/ScrapRollQuiet.esl"
EDID = "ScrapRollQuietRound"
LOCAL = 0x800
FORM = (1 << 24) | LOCAL  # One master on disk. The runtime supplies FE:xxx.
VERSION = 131
MASTER_ESL = 0x001 | 0x200
NON_PLAYABLE = 0x004

# BGSEntryPoint ID, tab count, Set Value argument. The tab count describes
# available subjects, not a condition. No PRKC or CTDA gates are emitted.
EFFECTS = (
    (0x80, 2, 100.0),  # Set Undetectable
    (0x30, 2, 0.0),    # Mod Detection Movement
    (0x2F, 2, 0.0),    # Mod Detection Light
    (0x0F, 1, 1.0),    # Ignore Running During Detection
)


def field(tag, payload=b""):
    return pack("<4sH", tag, len(payload)) + payload


def text(tag, value):
    return field(tag, value.encode("ascii") + b"\0")


def record(kind, form, flags, payload):
    return pack("<4sIIIIHH", kind, len(payload), flags, form, 0, VERSION, 0) + payload


def effect(index, point, tabs, amount):
    return b"".join((
        field(b"PRKE", pack("<BBB", 2, 0, 0)),  # Entry point, first rank, normal priority.
        field(b"DATA", pack("<BBB", point, 1, tabs)),
        field(b"EPFT", pack("<B", 1)),          # Single float parameter.
        field(b"EPFB", pack("<H", index)),
        field(b"EPFD", pack("<f", amount)),
        field(b"PRKF"),
    ))


def build():
    header = record(b"TES4", 0, MASTER_ESL, b"".join((
        field(b"HEDR", pack("<fII", 1.0, 2, LOCAL + 1)),  # One group, one record.
        text(b"CNAM", "Party1Noodle"),
        text(b"SNAM", "Scrap Roll optional player detection perk"),
        text(b"MAST", "Fallout4.esm"),
        field(b"DATA", pack("<Q", 0)),
    )))
    data = b"".join((
        text(b"EDID", EDID),
        text(b"DESC", "Reduces detection while rolling."),
        field(b"DATA", pack("<5B", 0, 0, 1, 0, 1)),  # Hidden single rank.
    ))
    perk = record(b"PERK", FORM, NON_PLAYABLE, data + b"".join(
        effect(i, *spec) for i, spec in enumerate(EFFECTS)))
    return header + pack("<4sI4sIII", b"GRUP", 24 + len(perk), b"PERK", 0, 0, 0) + perk


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(payload):
    cursor = 0
    result = []
    while cursor < len(payload):
        require(cursor + 6 <= len(payload), "Truncated field header")
        key, size = unpack_from("<4sH", payload, cursor)
        cursor += 6
        require(cursor + size <= len(payload), "Truncated field")
        result.append((key, payload[cursor:cursor+size]))
        cursor += size
    return result


def verify(blob):
    """Parse independently, requiring a single local form and no other edits."""
    require(len(blob) >= 72, "Short file")
    kind, size, flags, fid, revision, version, suffix = unpack_from("<4sIIIIHH", blob)
    require((kind, flags, fid, revision, version, suffix) == (b"TES4", 0x201, 0, 0, 131, 0),
            "Wrong master or light flags")
    group = 24 + size
    require(group + 48 <= len(blob), "Missing group")
    meta = fields(blob[24:group])
    require([tag for tag, _ in meta] == [b"HEDR", b"CNAM", b"SNAM", b"MAST", b"DATA"],
            "Unexpected header contents")
    require(unpack("<fII", meta[0][1]) == (1.0, 2, 0x801), "Bad record count or next ID")
    require(meta[3][1] == b"Fallout4.esm\0" and meta[4][1] == bytes(8), "Unexpected master")
    require(unpack_from("<4sI4sIII", blob, group) == (b"GRUP", len(blob)-group, b"PERK", 0, 0, 0),
            "Bad group or extra group")
    require(unpack_from("<4sIIIIHH", blob, group+24) ==
            (b"PERK", len(blob)-group-48, 4, 0x01000800, 0, 131, 0), "Unexpected form")
    parts = fields(blob[group+48:])
    tags = [b"PRKE", b"DATA", b"EPFT", b"EPFB", b"EPFD", b"PRKF"]
    require([k for k, _ in parts] == [b"EDID", b"DESC", b"DATA"] + tags * 4,
            "Unexpected condition, script or effect layout")
    require(parts[0][1] == b"ScrapRollQuietRound\0" and parts[1][1].endswith(b"\0"), "Bad identity")
    require(parts[2][1] == bytes((0, 0, 1, 0, 1)), "Expected one hidden rank")
    result = {}
    for i in range(4):
        head, control, param, index, arg, end = (d for _, d in parts[3+i*6:9+i*6])
        require(head == bytes((2, 0, 0)) and param == bytes((1,)) and not end, "Bad entry")
        point, op, tabs = unpack("<BBB", control)
        require(op == 1 and unpack("<H", index)[0] == i and point not in result, "Bad entry ID")
        result[point] = (tabs, unpack("<f", arg)[0])
    require(result == {128: (2, 100.0), 48: (2, 0.0), 47: (2, 0.0), 15: (1, 1.0)},
            "Unexpected effects")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    built = build()
    verify(built)
    if not args.check:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_bytes(built)
    data = OUT.read_bytes()
    verify(data)
    require(data == built, "File is not the deterministic build")
    print(f"{OUT.name} | {len(data)} bytes | Fallout4.esm | PERK 0x{LOCAL:03X} | SHA256 {sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
