"""The looks of the ball: one picture round the whole ball each. The small ball of the weapon wears the same pictures.

The drawings come from art/. Motifs are laid on the ball one by one, so none of them is stretched towards the poles.
"""
from __future__ import annotations

from functools import lru_cache
import math
import struct

import numpy as np
from PIL import Image

import buildkit as K
import gear
import kit
import models
import shell
from materials import SOURCES

W, H = 4096, 2048
PAINTED = [f"ScrapRoll/SkinPaint_{c}.dds" for c in "ns"]
REFLECTION = "Shared/Cubemaps/mipblur_DefaultOutside1_bronze.dds"            # the base game's own, for the brass
UPRIGHT = (1, 0, 0, 0, 1, 0, 0, 0, 1)

for _, _key, _, _price in gear.SKINS:
    if _price:
        kit.SIZE["Skin"+_key] = 1
        kit.RUNTIME_TEXTURES["Skin"+_key] = [f"ScrapRoll/Skin{_key}_d.dds", PAINTED[0], "ScrapRoll/SkinMetal_s.dds" if _key == "Brass" else PAINTED[1]]


def ball(key):
    m, name = kit.Model("Ball"+key), "Skin"+key
    models.ell(m, name, (0, 0, 0), 64., 72, 36, photo=True)
    return shell.sockets(m.compile(), [("SRCMark", (0, 0, 64), UPRIGHT)])


def picture(name):
    with Image.open(K.ROOT/"art"/f"{name}.png") as image:
        return image.convert("RGB")


@lru_cache(maxsize=None)
def enamel(name):
    """One colour of the enamels that the mod already has, 512 pixels wide."""
    stem, i = next((s, names.index(name)) for s, names in SOURCES.items() if name in names)
    src = picture(stem+"_d")
    if len(SOURCES[stem]) > 1:
        half = src.width//2
        x, y = i % 2*half, i//2*half
        src = src.crop((x+7, y+7, x+half-7, y+half-7))
    return np.asarray(kit.seamless(src.resize((512, 512), Image.Resampling.LANCZOS)))


def beach():
    """Six panels and two caps, in the enamels of the mod."""
    out = np.tile(enamel("Ivory"), (H//512, W//512, 1)).copy()
    for i, name in enumerate(("Flare", "Green", "Orange")):
        a, b = round(W*2*i/6), round(W*(2*i+1)/6)
        out[:, a:b] = np.tile(enamel(name), (H//512, W//512, 1))[:, a:b]
    cap = round(H*.075)
    for rows in (slice(0, cap), slice(H-cap, H)):
        out[rows] = np.tile(enamel("Flare"), (1, W//512, 1))[:cap]
    return Image.fromarray(out)


def melon():
    tile = kit.seamless(picture("melon_d").resize((W//4, H), Image.Resampling.LANCZOS))
    return Image.fromarray(np.tile(np.asarray(tile), (1, 4, 1)))


def brass():
    """The metal tile laid on from six sides and blended, so that it gathers nowhere."""
    tile = enamel("Gold")*np.float32((.62, .47, .25))          # dark, because the reflection adds its own light
    n = len(tile)
    v = math.pi/2-(np.arange(H)+.5)/H*math.pi
    u = (np.arange(W)+.5)/W*2*math.pi
    p = np.stack((np.outer(np.cos(v), np.cos(u)), np.outer(np.cos(v), np.sin(u)), np.repeat(np.sin(v)[:, None], W, 1)), -1)
    w = np.abs(p)**6
    w /= w.sum(-1, keepdims=True)
    at = ((p+1)*.5*3*n).astype(int) % n
    out = sum(w[..., i, None]*tile[at[..., (i+1) % 3], at[..., (i+2) % 3]] for i in range(3))
    return Image.fromarray(np.rint(out).astype(np.uint8))


def metal(data):
    """Our plain material, but smooth and with the sky in it."""
    head = bytearray(data[:63])
    head[57] = 1
    at, texts = 63, []
    for _ in range(9):
        n = struct.unpack_from("<I", data, at)[0]
        texts.append(data[at+4:at+4+n])
        at += 4+n
    texts[4] = REFLECTION.encode()+b"\0"
    rest = bytearray(data[at:])
    struct.pack_into("<2f", rest, 28, 1.6, 1.)
    return bytes(head)+b"".join(struct.pack("<I", len(t))+t for t in texts)+bytes(rest)


def places(n, turn=0.):
    """Points spread evenly over the ball: height and angle."""
    k = np.arange(n)+.5
    return np.arcsin(1-2*k/n), (k*math.pi*(3-math.sqrt(5))+turn) % (2*math.pi)


def stamp(out, art, lat, lon, size, spin):
    """Lays a square drawing on the ball, seen from straight above its middle. Size is half its width as an angle."""
    top, bottom = (int((math.pi/2-a)/math.pi*H) for a in (min(lat+size, math.pi/2), max(lat-size, -math.pi/2)))
    rows = np.arange(max(0, top-1), min(H, bottom+2))
    v = math.pi/2-(rows+.5)/H*math.pi
    u = (np.arange(W)+.5)/W*2*math.pi
    cv, sv, d = np.cos(v)[:, None], np.sin(v)[:, None], (u-lon)[None]
    east = cv*np.sin(d)
    north = sv*math.cos(lat)-cv*math.sin(lat)*np.cos(d)
    near = sv*math.sin(lat)+cv*math.cos(lat)*np.cos(d)
    far = np.arccos(np.clip(near, -1, 1))
    iy, ix = np.nonzero(far < size)
    far = far[iy, ix]
    k = far/np.maximum(np.sin(far), 1e-6)/size
    e, n = east[iy, ix]*k, north[iy, ix]*k
    x = (e*math.cos(spin)-n*math.sin(spin)+1)*.5*(art.shape[1]-1)
    y = (1-e*math.sin(spin)-n*math.cos(spin))*.5*(art.shape[0]-1)
    x, y = np.clip(x, 0, art.shape[1]-1.001), np.clip(y, 0, art.shape[0]-1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x-x0)[:, None], (y-y0)[:, None]
    c = (art[y0, x0]*(1-fx)+art[y0, x0+1]*fx)*(1-fy)+(art[y0+1, x0]*(1-fx)+art[y0+1, x0+1]*fx)*fy
    w = np.clip((1-far/size)/.04, 0, 1)[:, None]
    out[rows[iy], ix] = out[rows[iy], ix]*(1-w)+c*w


def motifs(name):
    """The four drawings of a sheet on exactly the same ground."""
    a = np.asarray(picture(name), dtype=np.float32)
    h = a.shape[0]//2
    parts = [a[y:y+h, x:x+h] for y in (0, h) for x in (0, h)]
    ground = np.median(np.concatenate([p[:12].reshape(-1, 3) for p in parts]), axis=0)
    out = []
    for p in parts:
        p = p+(ground-np.median(p[:12].reshape(-1, 3), axis=0))
        flat = np.abs(p-ground).max(axis=2, keepdims=True) < 9           # the paper's own grain
        out.append(np.where(flat, ground, p))
    return out, ground


def scattered(name, n, size, small=0):
    parts, ground = motifs(name)
    out = np.empty((H, W, 3), np.float32)
    out[:] = ground
    lats, lons = places(n, .6)
    at = lambda a, b: np.stack((np.cos(a)*np.cos(b), np.cos(a)*np.sin(b), np.sin(a)), -1)
    taken, kinds = at(lats, lons), []
    for i, (a, b) in enumerate(zip(lats, lons)):        # every drawing keeps away from others of its kind
        near = np.exp(6*(taken[:i] @ taken[i])) if i else np.zeros(0)
        cost = [sum(w for w, k in zip(near, kinds) if k == kind)+.5*kinds.count(kind) for kind in range(4)]
        kinds.append(int(np.argmin(cost)))
        stamp(out, parts[kinds[i]], a, b, size, i*1.9)
    if small:                # little stars in the gaps
        left = list(zip(*places(900, .2)))
        for i in range(small):
            gaps = [float(np.max(taken @ at(np.array(a), np.array(b)))) for a, b in left]
            j = int(np.argmin(gaps))
            a, b = left.pop(j)
            stamp(out, parts[0], a, b, .055+.03*(i % 3), i*2.3)
            taken = np.concatenate((taken, at(np.array([a]), np.array([b]))))
    return Image.fromarray(np.rint(np.clip(out, 0, 255)).astype(np.uint8))


PICTURES = {"Beach": beach, "Melon": melon, "Brass": brass, "Atomic": lambda: scattered("atomic_d", 26, .33), "Night": lambda: scattered("night_d", 22, .33, 26)}


def files():
    """Meshes, materials and textures of every skin but the plain one."""
    out = {}
    for _, key, _, price in gear.SKINS:
        if price:
            out[f"Meshes/ScrapRoll/Collector/Ball{key}.nif"] = ball(key)
            out[f"Materials/ScrapRoll/Skin{key}.bgsm"] = kit.bgsm("Skin"+key)
    for key, draw in PICTURES.items():
        out[f"Textures/ScrapRoll/Skin{key}_d.dds"] = kit.dds(draw(), 71)
    for path, name in zip(PAINTED, ("green_n", "green_s")):
        tile = np.asarray(kit.seamless(picture(name).resize((256, 256), Image.Resampling.LANCZOS)))
        out["Textures/"+path] = kit.dds(Image.fromarray(np.tile(tile, (4, 8, 1))), 83)
    out["Textures/ScrapRoll/SkinMetal_s.dds"] = kit.dds(Image.new("RGB", (16, 16), (225, 205, 0)), 83)
    out["Materials/ScrapRoll/SkinBrass.bgsm"] = metal(out["Materials/ScrapRoll/SkinBrass.bgsm"])
    return out
