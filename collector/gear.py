"""Original Collector equipment. Generate rows and archive members in memory only.

The wand uses Fallout 4's one-handed melee animation graph. The cap uses the
player's existing face and only needs the HEAD rest transform from their game.
"""
from __future__ import annotations

import struct
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
_paths = sys.path.copy()
try:
    sys.path[:0] = [str(ROOT / part) for part in ("tools", "wear")]
    import costume
    import kit
    import models
    import nif
    from esm import subs
    from materials import SOURCES
finally:
    sys.path[:] = _paths

P = struct.pack
V, X, Y, Z = kit.V, kit.X, kit.Y, kit.Z
sub, z = costume.sub, costume.z
SELF = 0x07000000
WAND, HAT, ADDON, TOKEN = 0x801, 0x802, 0x803, 0x804
WAND_PATH = r"ScrapRoll\Collector\Wand.nif"
TOKEN_PATH = r"ScrapRoll\Collector\StarToken.nif"
ROLL_PATH = r"ScrapRoll\Collector\Roll.nif"
NO_HASHES = P("<5I", 4, 0, 0, 0, 0)


def _star(m, center, u, v, radius, rise):
    """Five-point brass relief on a plane whose outward normal is u cross v."""
    m.begin()
    normal = np.cross(u, v)
    ring = []
    for i in range(10):
        angle = np.pi / 2 + i * np.pi / 5
        d = radius * (0.48 if i % 2 else 1.0)
        ring.append(d * (u * np.cos(angle) + v * np.sin(angle)))
    peak = center + normal * (rise * 1.55)
    for a, b in zip(ring, ring[1:] + ring[:1]):
        aa = center + 0.88 * a + normal * rise
        bb = center + 0.88 * b + normal * rise
        m.face("Gold", [center + a, center + b, bb, aa])
        m.face("Gold", [aa, bb, peak])


def wand():
    """The hand grips the origin. +Y runs from the butt to the striking head."""
    m = kit.Model("Wand")
    m.rod("Tread", -6.2*Y, 9.0*Y, 1.45, 18)
    for d in (-5.9, 8.8):
        m.spindle("Gold", d*Y, Y, 1.86, 1.15)
    for d in (-4, -2, 0, 2, 4, 6):
        m.spindle("Tread", d*Y, Y, 1.53, 0.5, 16, 0.09)
    m.rod("Green", 9.1*Y, 18.9*Y, 1.57, 20, 0.18, 2.23)
    m.spindle("Ivory", 11*Y, Y, 1.78, 0.82)
    m.rod("Gold", 17.5*Y, 20.4*Y, 2.44, 24, 0.24, 4.42)
    m.spindle("Green", 20.3*Y, Y, 4.58, 1.34, 24, 0.23)
    models.ell(m, "Orange", 26.4*Y, 7.45, n=36, h=22)
    # Matching enamel maker's marks on both sides of the ferrule.
    for sign in (1, -1):
        normal = sign*X
        c = 14.55*Y + 1.8*normal
        m.spindle("Gold", c, normal, 2.0, 0.78, 20)
        m.spindle("Green", c + 0.41*normal, normal, 1.73, 0.16, 20)
        _star(m, c + 0.465*normal, sign*Y, Z, 1.52, 0.12)
    return m


def token():
    m = kit.Model("StarToken")
    m.spindle("Gold", V(0, 0, 0), Z, 2.84, 0.54, 44, 0.1)
    for sign in (1, -1):
        normal = sign*Z
        m.spindle("Green", 0.272*normal, normal, 2.5, 0.094, 40, 0.038)
        _star(m, 0.306*normal, sign*X, Y, 2.19, 0.125)
        for i in range(5):
            a = i * 2*np.pi / 5 - np.pi / 2
            c = V(np.cos(a), np.sin(a), 0)*1.96 + 0.327*normal
            m.spindle("Gold", c, normal, 0.115, 0.068, 8, 0.016)
    return m


def _weapon_model(m):
    return _on_mount(m.compile())


def _on_mount(mesh):
    n = nif.Nif(mesh)
    # Prn is the skeleton mount for drawn weapons. No player transform overrides.
    assert struct.unpack_from("<II", n.b[0]) == (0, 0)
    n.b[0] = P("<III", 0, 1, len(n.b)) + n.b[0][8:]
    n.b.append(P("<II", len(n.str), len(n.str)+1))
    n.str.extend(("Prn", "WEAPON"))
    n.types.append("NiStringExtraData")
    data = n.write()
    assert nif.Nif(data).write() == data
    return data


def _melee():
    # FO4 WEAP DNAM, format 131. Numerical defaults follow a medium-speed
    # one-handed blunt weapon, with ammo, sights and projectile fields unused.
    b = bytearray(132)
    struct.pack_into("<fff", b, 4, 1., 1., .8)
    struct.pack_into("<f", b, 20, 10.)
    b[36], b[49], b[54] = 2, 1, 1
    struct.pack_into("<fIHH", b, 59, 1.4, 0, 14, 4)  # weight, value, damage, flags
    struct.pack_into("<fB", b, 71, -45056., 3)
    struct.pack_into("<II", b, 93, 0x2498B0, 0x1526AC)
    struct.pack_into("<f", b, 106, 1.117955)
    struct.pack_into("<f", b, 112, 25.)
    struct.pack_into("<II", b, 124, 1, 0x7F7FFFFF)
    return bytes(b)


def _weapon(m):
    # Anims1hmWeapon, WeaponTypeMelee1H, QuickkeyMelee, ObjectTypeWeapon.
    keywords = (0x23465, 0x4A0A4, 0x10C89B, 0xF4AEA)
    return b"".join((
        sub("EDID", z("SRCWeapon")),
        sub("OBND", P("<6h", *m.bounds())),
        sub("FULL", z("Scrap Roll")),
        sub("MODL", z(WAND_PATH)), sub("MODT", NO_HASHES),
        sub("ETYP", P("<I", 0x13F42)),
        sub("BIDS", P("<I", 0xA726B)), sub("BAMT", P("<I", 0xA726C)),
        sub("KSIZ", P("<I", len(keywords))), sub("KWDA", P("<4I", *keywords)),
        sub("DESC", z("Equip to roll up loose items, container loot and fallen enemies.")),
        sub("MOD4", z(WAND_PATH)), sub("MO4T", NO_HASHES),
        sub("DNAM", _melee()), sub("CRDT", P("<fff", 2., 1., 0.)),
        sub("INAM", P("<I", 0x948FC)),
    ))


def roll():
    """What the weapon looks like in the Pip-Boy and on the ground: the ball, small. Never seen in the hand."""
    m = kit.Model("Roll")
    models.ell(m, "Orange", V(0, 0, 0), 5.9, n=36, h=22, photo=True)          # one picture round the whole ball, for the skins
    m.parts["Orange"] = [(p, uv*kit.SIZE["Orange"], n) for p, uv, n in m.parts["Orange"]]
    return m


def bare_hands(m):
    """The same weapon for two free hands. The plugin lays them on the ball."""
    b = bytearray(_melee())
    struct.pack_into("<f", b, 20, 0.)
    b[36] = 0                       # hand to hand
    # AnimsUnarmed, WeaponTypeUnarmed, QuickkeyMelee, ObjectTypeWeapon, WeaponTypeHandToHand, CanUnarmedBlockKeyword
    keywords = (0x2405E, 0x5240E, 0x10C89B, 0xF4AEA, 0x226453, 0x230326, SELF | FITS)
    changes = {"OBND": P("<6h", *m.bounds()), "MODL": z(ROLL_PATH),
               "ETYP": P("<I", 0x4334D), "BAMT": P("<I", 0x774C1), "KSIZ": P("<I", len(keywords)), "KWDA": P(f"<{len(keywords)}I", *keywords),
               "DESC": z("Equip to roll a ball that picks up loose junk and items. Hold reload to lower it, or unequip it, to sell what it carries or to keep it."), "DNAM": bytes(b),
               "INAM": P("<I", 0x2321A9)}
    body = [(k, changes.get(k, v)) for k, v in subs(_weapon(m)) if k not in ("BIDS", "MOD4", "MO4T")]
    # No first-person model: the workbench would show that one instead of the ball. The plugin empties both hands.
    body.insert([k for k, _ in body].index("DESC")+1, ("APPR", P("<I", SELF | SLOT)))
    # xTranKnuckles, how the menus place the model.
    body.insert([k for k, _ in body].index("FULL"), ("PTRN", P("<I", 0x248AB8)))
    return b"".join(sub(k, v) for k, v in body)


# Ball skins, made at the weapons workbench for caps: form, name, caps. The plugin knows a skin by its keyword, form + 0x10, and
# loads Ball<name>.nif for it, see skins in native/src/main.cpp. A skin that is taken off comes back as a loose mod, form + 0x50,
# so it is paid for once. The prices are a proposal.
SLOT, FITS = 0x82C, 0x82D
CAPS = 0xF
SKINS = ((0x820, "Plain", "Safety Orange", 0), (0x821, "Beach", "Beach Ball", 100), (0x822, "Melon", "Watermelon", 150),
         (0x823, "Atomic", "Atomic Age", 200), (0x824, "Night", "Starry Night", 300), (0x825, "Brass", "Polished Brass", 500))


def skins():
    rows = [("KYWD", SLOT, sub("EDID", z("SRC_ap_BallSkin")) + sub("CNAM", P("<I", 0xFFFFFF)) + sub("TNAM", P("<I", 2))
             + sub("FULL", z("Ball Skin")), 0),
            ("KYWD", FITS, sub("EDID", z("SRC_ma_ScrapRoll")) + sub("CNAM", P("<I", 0xFFFFFF)) + sub("TNAM", P("<I", 5)), 0)]
    for form, key, name, price in SKINS:
        word, loose, swap, recipe = form+0x10, form+0x50, form+0x58, form+0x60
        # Add a keyword and a material swap to the weapon. Layout as in the base game's melee mods.
        properties = [P("<IIIIIf", 4, 2, 0x1F, SELF | word, 1, 0.)]
        if price:
            properties.append(P("<IIIIIf", 4, 2, 0x59, SELF | swap, 0, 0.))
        data = P("<II2s4sBBIII", 0, len(properties), b"\0\0", b"WEAP", 0, 0, SELF | SLOT, 0, 0) + b"".join(properties)
        rows += [("KYWD", word, sub("EDID", z("SRCSkin"+key)) + sub("TNAM", P("<I", 0)), 0),
                 ("OMOD", form, sub("EDID", z("SRC_mod_Skin"+key)) + sub("FULL", z(name)) + sub("DESC", z("Changes the look of the ball."))
                  + sub("DATA", data) + sub("MNAM", P("<I", SELF | FITS)) + (sub("LNAM", P("<I", SELF | loose)) if price else b""), 0),
                 ("COBJ", recipe, sub("EDID", z("SRC_co_Skin"+key))
                  + (sub("FVPA", P("<II", CAPS, price)) if price else b"") + sub("DESC", z(""))
                  + sub("CNAM", P("<I", SELF | form)) + sub("INTV", P("<HH", 1, 0)), 0)]
        if price:
            rows += [("MSWP", swap, sub("EDID", z("SRCSwap"+key)) + sub("BNAM", z(r"ScrapRoll\Orange.bgsm")) + sub("SNAM", z(rf"ScrapRoll\Skin{key}.bgsm")), 0),
                     ("MISC", loose, sub("EDID", z("SRC_miscmod_Skin"+key)) + sub("OBND", P("<6h", -14, -4, 0, 14, 5, 7)) + sub("PTRN", P("<I", 0x248769))
                      + sub("FULL", z("Ball Skin: "+name)) + sub("MODL", z(r"Props\ModsPartBox\ModCrate.nif")) + sub("MODT", NO_HASHES)
                      + sub("KSIZ", P("<I", 1)) + sub("KWDA", P("<I", 0x135C17)) + sub("DATA", P("<If", 0, 0.)), 0)]
    return rows


# A new ball at the chemistry station, for who lost the one that comes by itself. The recipe only shows while there is none in the
# inventory. The parts are a proposal.
RECIPE, PARTS = 0x81C, ((0x1FABD, 5), (0x1FAB9, 3), (0x1223C7, 2))          # steel, rubber, cloth


def recipe():
    none = P("<B3xfHHIIIIi", 0, 0., 0x2F, 0, SELF | WAND, 0, 2, 0x14, -1)           # GetItemCount of the ball == 0, asked of the player
    return ("COBJ", RECIPE, sub("EDID", z("SRC_co_ScrapRoll")) + sub("FVPA", b"".join(P("<II", *x) for x in PARTS)) + sub("DESC", z("")) + sub("CTDA", none)
            + sub("CNAM", P("<I", SELF | WAND)) + sub("BNAM", P("<I", 0x102158)) + sub("FNAM", P("<I", 0x6980C)) + sub("INTV", P("<HH", 1, 0)), 0)


def _token(m):
    return b"".join((
        sub("EDID", z("SRCStarToken")),
        sub("OBND", P("<6h", *m.bounds())),
        sub("FULL", z("Star Token")),
        sub("MODL", z(TOKEN_PATH)), sub("MODT", NO_HASHES),
        sub("YNAM", P("<I", 0x07FBB2)), sub("ZNAM", P("<I", 0x07FBB3)),
        sub("DATA", P("<If", 0, 0.)),
    ))


def _hat(record, edid):
    changes = {"EDID": z(edid), "MODL": P("<I", SELF | ADDON)}
    return b"".join(sub(k, changes.get(k, v)) for k, v in subs(record[24:]))


@lru_cache(maxsize=None)
def _picture(name):
    with Image.open(ROOT / "art" / f"{name}.png") as image:
        return image.convert("RGB")


def _art(wanted):
    """Build just the required materials from the retained matched D/N/S artwork."""
    files = {}
    for stem, names in SOURCES.items():
        needed = [(i, k) for i, k in enumerate(names) if k in wanted]
        if not needed:
            continue
        for index, channel in enumerate("dns"):
            src = _picture(f"{stem}_{channel}")
            w, h = src.size
            assert w == h
            for i, k in needed:
                if k == "Green":
                    crop, size = src, 1024
                else:
                    x, y = (i % 2) * (w // 2), (i // 2) * (h // 2)
                    crop = src.crop((x+7, y+7, x+w//2-7, y+h//2-7))
                    size = 512
                im = kit.seamless(crop.resize((size, size), Image.Resampling.LANCZOS))
                files["Textures/" + kit.maps(k)[index]] = kit.dds(im, 71 if index == 0 else 83)
                if index == 2:
                    files[f"Materials/ScrapRoll/{k}.bgsm"] = kit.bgsm(k)
    assert len(files) == 4 * len(wanted)
    return files


def make_rolling():
    """Equipment of the rolling ball. make() below stays as it was for the recorded first experiment."""
    rows, files = make()
    rows = [row for row in rows if row[1] != TOKEN]
    small, ground = roll(), models.GENERATORS["Helmet"]()
    rows[0] = ("WEAP", WAND, bare_hands(small), 0)
    for path in (WAND_PATH, TOKEN_PATH):
        del files["Meshes/" + path.replace("\\", "/")]
    files["Meshes/" + ROLL_PATH.replace("\\", "/")] = _weapon_model(small)
    art = _art(set(small.parts) | set(ground.parts))
    files = {k: v for k, v in files.items() if not k.startswith(("Textures/", "Materials/"))} | art
    return rows, files


def make():
    """Return (plugin subrecord rows, Data-relative archive members). No disk writes."""
    weapon, coin = wand(), token()
    cap = costume.CAP
    rig = costume.bind_rig()
    skin = costume.build_skin(cap, rig)
    ground = models.GENERATORS["Helmet"]()
    rows = [
        ("WEAP", WAND, _weapon(weapon), 0x40000000),
        ("ARMO", HAT, _hat(costume.armo(cap), "SRCPartyHat"), 0),
        ("ARMA", ADDON, _hat(costume.arma(cap), "SRCPartyHatAA"), 0),
        ("MISC", TOKEN, _token(coin), 0),
    ]
    files = {
        "Meshes/" + WAND_PATH.replace("\\", "/"): _weapon_model(weapon),
        "Meshes/" + TOKEN_PATH.replace("\\", "/"): coin.compile(),
        "Meshes/ScrapRoll/Wear/Helmet.nif": skin,
        "Meshes/ScrapRoll/Wear/HelmetGO.nif": ground.compile(),
    }
    files.update(_art(set(weapon.parts) | set(coin.parts) | set(ground.parts)))
    costume.verify_skin(cap, skin, rig, assets=files)
    return rows, files
