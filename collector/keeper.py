"""The launch cutscene: Father as the Star Keeper, his hat, a night sky and the star that comes of the ball.

Father's face and clothes come from the installed game through a template. Nothing of it is copied here.
"""
from __future__ import annotations

import math
import random
import struct

import numpy as np
from PIL import Image

import buildkit as K
import gear
import costume
import kit
import models
from kit import Model, V, X, Y, Z

NPC, OUTFIT, HAT, ADDON = 0x850, 0x851, 0x852, 0x853
CAPTIVE = 0x3E0C8
ACTOR, KEY, FILL, SCENE = 0x854, 0x856, 0x857, 0x858
FATHER, FATHER_CLOTHES = 0x2A19A, 0x14FBD0
LAMP, GLIM = 0x855, 0x859        # the lights on him: one strong from his left, one weak from his right
NAME = "Regal"
P, sub, z = struct.pack, K.sub, K.z
REGAL_SIZE = kit.SIZE["Green"]
kit.SIZE.update({NAME: REGAL_SIZE, "Medal": 1})

# The sky's things are flat colours that give off light of their own, as strong as the number says.
# The colour is in the texture as well as in the light, so that the sun, which shines in from outside, cannot wash it out.
GLOW = {"Star": ((255, 250, 232), 2.2), "StarGold": ((255, 190, 40), 1.6), "Night": ((9, 9, 34), 1.6),
        "GlowRose": ((226, 42, 72), .55), "GlowSun": ((240, 164, 28), .5), "GlowMint": ((52, 190, 104), .5),
        "GlowSky": ((36, 130, 226), .55), "GlowPlum": ((122, 58, 204), .6)}
for _k in GLOW:
    kit.SIZE[_k] = 40
    kit.RUNTIME_TEXTURES[_k] = [f"ScrapRoll/Sky/{_k.lower()}_d.dds", "ScrapRoll/Sky/plain_n.dds", "ScrapRoll/Sky/plain_s.dds"]


def regal_hat():
    """The drum of the party hat, drawn out to the sides, with painted caps, a small crown and a pleated collar below the chin."""
    m, drum = Model(NAME), models.party_hat()
    faces = drum.parts["Green"][:(len(models.DRUM_X)-1)*models.DRUM_STEPS+2]
    centre, r = V(0., -4.28, 0.), 13.30

    def wide(x):
        return np.sign(x)*(12.25+(abs(x)-12.25)*1.95) if abs(x) > 12.25 else x
    for f, (p, uv, n) in enumerate(faces[:-2]):
        q, t = p.copy(), uv.copy()
        # The pattern goes round exactly twice, so that it closes at the back.
        j = f % models.DRUM_STEPS
        t[:, 0] = models.DRUM_ANGLES[[j, j+1, j+1, j]]/math.pi
        for i, v in enumerate(p):
            q[i, 0] = wide(v[0])
            t[i, 1] -= (q[i, 0]-v[0])/REGAL_SIZE
        m.parts.setdefault(NAME, []).append((q, t, n))
    end = wide(20.35)
    for s in (-1, 1):
        ax = X*s
        models.trim(m, "Gold", centre, ax, end-.5, r+.45, r-.4, 1.5, 40)
        ring = [centre+V(s*(end+.15), math.cos(a)*(r-.2), math.sin(a)*(r-.2)) for a in np.linspace(0, 2*math.pi, 41)[:-1]][::s]
        ring = np.array(ring)
        uv = np.stack([.5+(ring[:, 1]-centre[1])/(2*r)*s, .5-(ring[:, 2]-centre[2])/(2*r)], axis=1)
        m.parts.setdefault("Medal", []).append((ring, uv, np.tile(ax, (len(ring), 1)).astype(float)))
    # A crown much too small for him.
    base, points, outer = centre+V(0., .6, r-.35), 5, 4.4
    models.trim(m, "Gold", base, Z, .5, outer+.35, outer-.75, 1.1, 30)
    m.begin()
    steps = points*6
    for i in range(steps):
        rows = []
        for j in (i, i+1):
            a = 2*math.pi*j/steps
            t = (j/6) % 1
            h = 1.0+4.6*abs(2*t-1)**1.25
            d = V(math.cos(a), math.sin(a), 0.)
            rows.append([base+d*outer+Z*.6, base+d*(outer+.55)+Z*(h+.8), d, base+d*(outer-.5)+Z*.6, base+d*(outer+.1)+Z*(h+.8)])
        a, b = rows
        m.face("Gold", (a[0], b[0], b[1], a[1]), ((0, 0), (1, 0), (1, 4), (0, 4)), (a[2], b[2], b[2], a[2]))
        m.face("Gold", (b[3], a[3], a[4], b[4]), ((0, 0), (1, 0), (1, 4), (0, 4)), (-b[2], -a[2], -a[2], -b[2]))
        m.face("Gold", (a[1], b[1], b[4], a[4]))
    for i in range(points):
        a = 2*math.pi*i/points
        models.ell(m, "Flare", tuple(base+V(math.cos(a)*(outer+.3), math.sin(a)*(outer+.3), 6.9)), .85, 10, 6)
    # The collar: a ring folded up and down all the way round.
    neck, folds = centre+V(0., 1.8, -14.6), 30
    m.begin()
    for i in range(folds*2):
        q = []
        for j in (i, i+1):
            a, h = math.pi*j/folds, 1.45 if j % 2 else -1.45
            d = V(math.cos(a), math.sin(a), 0.)
            q.append((neck+d*6.2+Z*(h*.55+1.5), neck+d*(17.2 if j % 2 else 15.6)+Z*h))
        (a, b), (c, d) = q
        m.face("Ivory", (a, b, d, c))
        m.face("Ivory", (c-Z*.35, d-Z*.35, b-Z*.35, a-Z*.35))
    return m


def sky():
    """A hollow ball of night with stars in it, and a rainbow behind the Keeper. He stands below the middle, facing +Y."""
    m, far, rnd = Model("SRCSky"), 900., random.Random(20270101)
    m.begin()
    n, rows = 40, 20

    def at(i, j):
        a, b = 2*math.pi*i/n, math.pi*(j/rows-.5)
        return V(math.cos(b)*math.cos(a), math.cos(b)*math.sin(a), math.sin(b))
    for j in range(rows):
        for i in range(n):
            q = [at(i, j), at(i, j+1), at(i+1, j+1), at(i+1, j)]
            if j == 0:
                q = q[1:]           # the corners that fall together at the poles
            elif j == rows-1:
                q = [q[0], q[1], q[3]]
            m.face("Night", [v*far for v in q], None, [-v for v in q])

    def spark(d, size, k, points=4, turn=0.):
        d = kit.unit(d)
        u = kit.unit(kit.cross(Z if abs(d[2]) < .95 else X, d))
        v, o = kit.cross(d, u), d*far*.95
        rim = []
        for i in range(points*2):
            a, r = turn+math.pi*i/points, size*(.30 if i % 2 else 1.)
            rim.append(o+u*math.cos(a)*r+v*math.sin(a)*r)
        for i in range(points*2):
            m.face(k, (o, rim[(i+1) % len(rim)], rim[i]), None, [-d]*3)
    for _ in range(420):
        d = V(rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))
        spark(d, rnd.choice((1.8, 2.2, 2.6, 3.2, 4.5)), "Star", 4, rnd.random()*3)
    for _ in range(26):
        d = V(rnd.uniform(-1, 1), -1., rnd.uniform(-.35, 1.1))
        spark(d, rnd.uniform(9, 17), rnd.choice(("Star", "StarGold", "GlowRose", "GlowSky")), 5, rnd.random()*3)
    # The rainbow stands behind him, across the picture.
    for i, k in enumerate(("GlowRose", "GlowSun", "GlowMint", "GlowSky", "GlowPlum")):
        inner, outer, y = 330-i*26., 353-i*26., -520.
        for j in range(48):
            a, b = math.pi*j/48, math.pi*(j+1)/48
            q = [V(math.cos(t)*r, y, math.sin(t)*r-150) for t, r in ((a, inner), (a, outer), (b, outer), (b, inner))]
            m.face(k, q[::-1], None, [Y]*4)
    return m


def star():
    """What becomes of the ball: a fat star with five points, 64 units in radius as the ball is."""
    m = Model("SRCStar")
    m.begin()
    for side in (-1, 1):
        for i in range(10):
            p = []
            for j in (i, i+1):
                a, r = math.pi/2+math.pi*j/5, 30. if j % 2 else 64.
                p.append(V(math.cos(a)*r, 0., math.sin(a)*r))
            mid = V(0., side*20., 0.)
            m.face("StarGold", (mid, p[0], p[1]) if side < 0 else (mid, p[1], p[0]))
    return m


def glowing(k):
    """An ordinary material that also gives off light of its own."""
    flat, strength = GLOW[k]
    colour = [(c/255)**2.2+(0. if k == "Night" else .04) for c in flat]
    b = kit.bgsm(k)
    start = len(b)-128
    assert b[start+70] == 0 and struct.unpack_from("<f", b, start+71)[0] == 1.
    return b[:start+70]+b"\1"+P("<4f", *colour, strength)+b[start+75:]


def art(k):
    """The colour is the pattern drawn for this hat. Its enamel has the chips and the shine of the party hat's."""
    files = {}
    for index, source in enumerate((k.lower()+"_d", "green_n", "green_s")):
        with Image.open(K.ROOT/"art"/f"{source}.png") as image:
            im = image.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        if k == NAME or index:
            im = kit.seamless(im)
        files["Textures/"+kit.maps(k)[index]] = kit.dds(im, 71 if index == 0 else 83)
    files[f"Materials/ScrapRoll/{k}.bgsm"] = kit.bgsm(k)
    return files


def skin():
    """The party hat's own way onto the head, with another hat."""
    costume.NAMES[HAT], costume.BONES[HAT], costume.FIT[HAT] = NAME, "HEAD", costume.FIT[costume.CAP]
    costume.SEGMENTS[HAT], costume.SLOTS[HAT] = costume.SEGMENTS[costume.CAP], costume.SLOTS[costume.CAP]
    models.GENERATORS[NAME] = regal_hat
    rig = costume.bind_rig()
    return costume.build_skin(HAT, rig), rig


def changed(record, **new):
    return b"".join(sub(k, new.get(k, v)) for k, v in gear.subs(record[24:]))


def records():
    own = K.SELF
    traits = [FATHER]+[0]*12
    path = "ScrapRoll\\Wear\\Regal.nif"
    npc = b"".join(sub(k, v) for k, v in (
        ("EDID", z("SRCStarKeeper")), ("OBND", P("<6h", -22, -14, 0, 22, 14, 128)),
        ("ACBS", P("<IhHHHHHHH", 0x80000002, 0, 1, 0, 0, 35, 1, 0, 0)),         # essential and invulnerable, with the looks of the template
        ("SNAM", P("<IB3x", CAPTIVE, 0)),          # every kind of enemy of the base game leaves captives alone
        ("TPLT", P("<I", FATHER)), ("TPTA", P("<13I", *traits)), ("RNAM", P("<I", costume.HUMAN)),
        ("AIDT", bytes.fromhex("000032000000000000000000000000000000000000000000")), ("CNAM", P("<I", 0x1326B)),
        ("FULL", z("Star Keeper")), ("DATA", b""), ("DNAM", bytes.fromhex("6400000000000100")), ("NAM5", P("<H", 255)),
        ("NAM6", P("<f", 1.)), ("NAM4", P("<f", 1.)), ("MWGT", P("<3f", .33, .33, .33)), ("NAM8", P("<I", 2)),
        ("DOFT", P("<I", own+OUTFIT)), ("QNAM", bytes(16))))
    cap = costume.CAP
    return [
        ("NPC_", NPC, npc, 0),
        ("OTFT", OUTFIT, sub("EDID", z("SRCStarKeeperOutfit"))+sub("INAM", P("<II", FATHER_CLOTHES, own+HAT)), 0),
        ("ARMO", HAT, changed(costume.armo(cap), EDID=z("SRCRegalHat"), FULL=z("Star Keeper's Hat"), MOD2=z(path), MODL=P("<I", own+ADDON)), 0),
        ("ARMA", ADDON, changed(costume.arma(cap), EDID=z("SRCRegalHatAA"), MOD2=z(path), MOD3=z(path)), 0),
        # Plain lights without shadows. They have to do alone: many interiors have no light of their own up there.
        # They reach past the whole sky, or the edge of their light shows on it.
        *(("LIGH", form, b"".join(sub(k, v) for k, v in (
            ("EDID", z(name)), ("OBND", bytes(12)),
            ("DATA", P("<iI4BI", -1, 1300, *colour, 0, 0)+P("<6f", 1., 90., 10., 0., 0., 0.)+bytes(24)), ("FNAM", P("<f", power)))), 0)
          for form, name, colour, power in ((LAMP, "SRCStageLamp", (255, 246, 232), 1.6), (GLIM, "SRCStageGlim", (214, 226, 255), .8))),
        ("GLOB", SCENE, K.fields(EDID=z("SRCScene"), FLTV=P("<f", 0.)), 0),
    ]


def actors():
    """What waits, switched off, in the hold's room: (signature, reference, base)."""
    return [("ACHR", ACTOR, K.SELF+NPC), ("REFR", KEY, K.SELF+LAMP), ("REFR", FILL, K.SELF+GLIM)]


def files():
    """Meshes, materials and textures of the hat and the sky."""
    worn, rig = skin()
    out = {"Meshes/ScrapRoll/Wear/Regal.nif": worn, "Meshes/ScrapRoll/Collector/Sky.nif": sky().compile(),
           "Meshes/ScrapRoll/Collector/Star.nif": star().compile()}
    for k in GLOW:
        out[f"Materials/ScrapRoll/{k}.bgsm"] = glowing(k)
        out["Textures/"+kit.maps(k)[0]] = kit.dds(Image.new("RGB", (16, 16), GLOW[k][0]), 71)
    for i, flat in ((1, (128, 128, 255)), (2, (0, 0, 0))):
        out["Textures/"+kit.maps("Night")[i]] = kit.dds(Image.new("RGB", (16, 16), flat), 83)
    return out | art(NAME) | art("Medal"), rig
