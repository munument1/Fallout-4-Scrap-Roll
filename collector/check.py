"""Rebuild this source checkpoint. Never starts Fallout 4 or installs a mod."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
import shutil
import struct
import sys

if not __debug__:
    raise SystemExit("Run without -O. The source checks require assertions.")

import buildkit as K
import catalog
import follower
import gear
import gear_physics
import shell
import sky
from esm import subs

TEST = K.ROOT / "test/collect"
sys.path.insert(0, str(TEST))
import fixture
import inspect_sky


def digest(data):
    return hashlib.sha256(data).hexdigest()


def output(relative, data):
    target = K.OUT / relative
    if target.resolve() != target or not target.is_relative_to(K.OUT):
        raise ValueError("Expected an unlinked project output path")
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_suffix(target.suffix + ".tmp")
    if staging.exists() or staging.is_symlink():
        raise FileExistsError(staging)
    with staging.open("xb") as fp:
        fp.write(data)
    staging.replace(target)
    assert target.read_bytes() == data


def geometry():
    rows, meshes = shell.make()
    n = K.Nif(meshes["Meshes/ScrapRoll/Collector/Frame.nif"])
    assert all(f"SRPin{i}" in n.str for i in range(shell.LIMIT))
    assert len({i for _, i, _, _ in rows}) == len(rows)
    assert len(rows) == 4 + 2 * shell.LIMIT
    # Exercise the new display records and the lock node without putting them
    # in the probe or in the follow package.
    for sig, i, body, flags in rows:
        if sig == "RFCT":
            assert struct.unpack("<3I", dict(subs(body))["DATA"]) == (K.SELF+i-0x20, 0, 4)
    meshes.update(fixture.probe_meshes())
    meshes.update({
        "Wand.nif": gear._weapon_model(gear.wand()),
        "StarToken.nif": gear.token().compile(),
        "HelmetGO.nif": gear.models.GENERATORS["Helmet"]().compile(),
    })
    for name, data in meshes.items():
        assert K.Nif(data).write() == data, name
    # Experimental payloads are checked only for their length and header.
    # They are intentionally not connected to the test weapon or hat.
    for name in gear_physics.SHAPES:
        data = gear_physics.physics(name)
        assert struct.unpack_from("<III", data) == (len(data)-4, 0x57E0E057, 0x10C0C010)
    return {"mesh_roundtrips": len(meshes), "display_slots": shell.LIMIT}


def check_lists(rows):
    assert K.MASTERS == catalog.MASTERS
    groups = {}
    for sig, idx, body, flags in rows:
        assert sig == "FLST" and not flags
        ids = [struct.unpack("<I", b)[0] for tag, b in subs(body) if tag == "LNAM"]
        assert ids and ids == sorted(set(ids))
        assert all(0 < fid < K.SELF for fid in ids)
        groups[idx] = set(ids)
    assert set(groups) == set(catalog.LISTS)
    assert groups[0x840].isdisjoint(groups[0x841])
    assert (groups[0x840] | groups[0x841]).isdisjoint(groups[0x844])
    assert {0x1F90A, 0x211C4, 0x59B14} <= groups[0x840]  # can, cup, bear
    assert {0x1F276, 0x4822, 0x23736} <= groups[0x841]  # ammo, gun, aid
    assert {0x38C1B, 0x8CD00} <= groups[0x842]
    assert {0x475DF, 0x47162} <= groups[0x846] <= groups[0x843]
    assert {0x1D0FC, 0x6D0E8, 0x55F10, 0x8925C, 0x0101039A} <= groups[0x844]
    assert not {0xC1AEB, 0x2269A7} & groups[0x842]
    assert not {0x2F1E, 0x1D15C, 0xDB0A5} & groups[0x843]
    return {f"{i:03X}": len(g) for i, g in groups.items()}


def dependencies():
    missing = []
    for f in (*K.MASTERS, "Fallout4 - Meshes.ba2", "Fallout4 - Misc.ba2"):
        if not (K.pap.DATA/f).is_file():
            missing.append("FALLOUT4_DATA / " + f)
    if not (K.pap.SE/"ScriptObject.pex").is_file():
        missing.append("F4SE_SCRIPTS / ScriptObject.pex")
    if not shutil.which(str(K.pap.CAP)):
        missing.append("CAPRICA or Caprica.exe on PATH")
    if missing:
        raise SystemExit("Check local inputs before running --probe\n  " + "\n  ".join(missing))


def probe():
    dependencies()
    lists = catalog.make()
    counts = check_lists(lists)
    print("Catalog", counts)
    gear_rows, files = gear.make()
    assert [s for s, _, _, _ in gear_rows] == ["WEAP", "ARMO", "ARMA", "MISC"]
    # Detect ID conflicts in the future assembly, but emit only the exact
    # attachment experiment that was run. No incomplete gameplay package.
    K.plugin(gear_rows + lists + shell.make()[0] + [K.quest("SRCProbe")])
    package = fixture.build(gear_rows, files)
    esp = package[K.PLUGIN]
    assert esp[:4] == b"TES4" and struct.unpack_from("<I", esp, 8)[0] == 0x200
    assert b"SRCProbe" in esp and b"SRCFollow" not in esp
    assert set(package) == {K.PLUGIN, "ScrapRollCollector - Main.ba2",
                            "ScrapRollCollector - Textures.ba2"}
    for name, blob in package.items():
        output("Probe/" + name, blob)
    return {"catalog_counts": counts, "probe_sha256": {n: digest(b) for n, b in package.items()}}


def follow(dll, marks):
    """The playable package, or the one with a marked ball for the tests. Kept apart from the recorded probe."""
    dependencies()
    package = follower.build(dll, marks)
    esp = package[K.PLUGIN]
    assert esp[:4] == b"TES4" and struct.unpack_from("<I", esp, 8)[0] == 0x200
    folder = "FollowMarked/" if marks else "Follow/"
    for name, blob in package.items():
        output(folder + name, blob)
    # The switches are found by their place in the row, so the plugin, the DLL and the menu have to agree on it.
    source = (K.ROOT / "native/src/collect.hpp").read_text("utf8")
    row = re.search(r"enum Switch \{([^}]*)\}", source).group(1).replace(" ", "").split(",")
    assert row == ["k" + name for name, *_ in follower.SETTINGS] + ["kSwitches"], row
    assert f"0x{follower.SWITCHES:X} + i" in source
    page = json.loads(package[follower.MCM])
    assert [int(x["valueOptions"]["sourceForm"].split("|")[1], 16) for x in page["content"] if x["type"] == "switcher"] \
        == [follower.SWITCHES + i for i in range(len(follower.SETTINGS))]
    # The cutscene: everybody and everything it needs is in the plugin, and none of Father's own files are in the archives.
    for word in (b"SRCStarKeeper\0", b"SRCStarKeeperOutfit\0", b"SRCRegalHat\0", b"SRCRegalHatAA\0", b"SRCScene\0"):
        assert esp.count(word) == 1, word
    for name, blob in package.items():
        assert b"facegen" not in blob.lower() and b"0002a19a" not in blob.lower(), name
    # every song in the list is one of our own records: a wrong number in front leaves the game silent without a message
    at = esp.index(b"SRCSongs\0"); at = esp.index(b"TNAM", at); size, = struct.unpack_from("<H", esp, at + 4)
    made = [struct.unpack_from("<I", esp, m.start() - 12)[0] for m in re.finditer(rb"EDID..SRCSong[A-Z]", esp, re.S)]
    assert list(struct.unpack_from(f"<{size//4}I", esp, at + 6)) == [K.SELF | i & 0xFFFFFF for i in made] and (marks or len(made) == 10), "the list of songs"
    return {"follow_sha256": {n: digest(b) for n, b in package.items()}}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--probe", action="store_true",
                     help="Also read local game data and compile the diagnostic ESP plus BA2 files")
    cli.add_argument("--follow", action="store_true",
                     help="Also build the ball-follow package from local game data")
    cli.add_argument("--dll", type=Path, help="ScrapRollCollector.dll to put in the follow package")
    cli.add_argument("--marks", action="store_true", help="Put green spots on the ball of the follow package")
    cli.add_argument("--reference", action="store_true",
                     help="Require the hashes and counts of the recorded checkpoint")
    opts = cli.parse_args()
    movie = sky.movie()
    lib, frames = inspect_sky.decode(movie)
    result = dict(geometry(), swf_sha256=digest(movie), swf_frames=len(frames),
                  swf_symbols=len(lib), first_blank=sky.END_FRAME)
    output("preview/sky.swf", movie)
    if opts.probe:
        result.update(probe())
    extra = follow(opts.dll, opts.marks) if opts.follow else {}
    output("report.json", (json.dumps(result | extra, indent=2, sort_keys=True) + "\n").encode("utf8"))
    if opts.reference:
        expected = json.loads((TEST/"reference.json").read_text("utf8"))
        if not opts.probe:
            expected.pop("probe_sha256")
            expected.pop("catalog_counts")
        if expected != result:
            raise SystemExit("Reference mismatch. Compare build/collect/report.json to test/collect/reference.json.")
        print("Matched the recorded checkpoint.")
    print("Verified the selected source checks. No game launched. No gameplay release.")


if __name__ == "__main__":
    main()
