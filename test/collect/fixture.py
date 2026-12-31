"""Recreate the Dec 31 attachment experiment from source, without an arcade build."""
from pathlib import Path
import buildkit as K
import contact
from plain import sphere
import shell

SOURCE = Path(__file__).resolve().parent


def probe_meshes():
    # The two direct attachment methods were tested with the original 160
    # sockets. Don't substitute the smaller future production shell here.
    anchors = list(contact.pins(64.0))
    anchors.append(("REF_ATTACH_NODE", (0, 0, 0), (1, 0, 0, 0, 1, 0, 0, 0, 1)))
    pin = shell.carrier_mesh("ScrapRollCarrier")
    return {
        "Meshes/ScrapRoll/CoreLarge.nif": shell.sockets(sphere("CoreLarge")[0], anchors),
        "Meshes/ScrapRoll/Pin.nif": pin,
        "Meshes/ScrapRoll/Pivot.nif": shell.sockets(pin, anchors),
    }


def build(gear_rows, gear_files):
    files = K.scripts(SOURCE, ["SRCProbe"])
    files.update(gear_files)
    files.update(probe_meshes())
    rows = list(gear_rows) + [
        K.activate(0x812, "Pivot", r"ScrapRoll\Pivot.nif"),
        K.quest("SRCProbe"),
        K.activate(0x810, "Root", r"ScrapRoll\CoreLarge.nif", size=64),
        K.activate(0x811, "Pin", r"ScrapRoll\Pin.nif"),
    ]
    assert len(rows) == 8
    return K.package(rows, files)
