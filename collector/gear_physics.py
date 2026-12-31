"""One dynamic convex body per droppable item, written directly as a 64-bit
Havok 2014.1.0-r1 packfile. No donor model, embedded template or game reads.
"""
from __future__ import annotations

import math
import struct

import numpy as np

P = struct.pack
UNIT = 69.99125  # NIF units per physics metre
# Length axis, minimum, maximum, half spans on each end, origin, bevel,
# mass, collision layer (clutter or weapon), material ID.
SHAPES = {
    "Wand": ("y", -6.45, 32., (1.82, 1.82), (8.19, 8.19), (0, 0, 0), 1.2,
             1.4, 5, 0x2A1A6690),
    "StarToken": ("z", -.46, .46, (2.61, 2.61), (2.61, 2.61), (0, 0, 0), .21,
                  .12, 4, 0xE538F7DB),
    "Helmet": ("z", -13.95, 30., (25, 15.75), (10.5, 6.15), (0, -4.3, 0), 3.2,
               .75, 4, 0xE4D39CA3),
}
# Names and reflection signatures required by the packfile ABI.
CLASSES = (
    (0x33D42383, "hkClass"), (0xB0EFA719, "hkClassMember"),
    (0x8A3609CF, "hkClassEnum"), (0xCE6F8A6C, "hkClassEnumItem"),
    (0xB857718B, "hknpPhysicsSystemData"), (0x3CE9B3E3, "hknpConvexPolytopeShape"),
    (0x7C574867, "hkRefCountedProperties"), (0xE9191728, "hknpShapeMassProperties"),
)
FACES = ((2, 3, 7, 6), (0, 4, 5, 1), (1, 5, 7, 3), (0, 2, 6, 4),
         (4, 6, 7, 5), (0, 1, 3, 2))


def _packed_vector(v):
    # hkPackedVector3 shares the high half of a float scale across three int16s.
    extent = max(abs(v))
    if extent == 0:
        return bytes(8)
    shift = math.ceil(math.log2(extent / 32767.))
    xyz = np.rint(v / (2. ** shift)).astype(int)
    return P("<3hH", *xyz, (shift - 16 + 127) << 7)


def _geometry(axis, low, high, near, far, origin, bevel):
    """Tapered prism, with its support planes inset by the convex radius."""
    rotation = np.eye(3) if axis == "y" else np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    vertices = np.array([(x, y, z) for y, (w, h) in ((low, near), (high, far))
                         for z in (-h, h) for x in (-w, w)])
    vertices = (vertices @ rotation.T + origin) / UNIT
    radius = bevel / UNIT
    normals, distances = [], []
    for face in FACES:
        a, b, c, _ = vertices[list(face)]
        normal = np.cross(b-a, c-a)
        normal /= np.linalg.norm(normal)
        normals.append(normal)
        distances.append(normal @ a - radius)
    normals, distances = np.array(normals), np.array(distances)
    corners = []
    for i in range(8):
        fs = [j for j, face in enumerate(FACES) if i in face]
        corners.append(np.linalg.solve(normals[fs], distances[fs]))
    assert np.max(np.array(corners) @ normals.T - distances) < 1e-8

    # Three-point Gaussian integration exactly covers the quadratic cross section
    # and its fourth-degree second moments. Axis permutations keep inertia diagonal.
    t, weights = np.polynomial.legendre.leggauss(3)
    alpha = (t+1.)/2.
    x, z = ((1.-alpha[:, None])*near + alpha[:, None]*far).T / UNIT
    y = (low + (high-low)*alpha) / UNIT
    dv = weights * (high-low)/(2*UNIT) * (4*x*z)
    volume = dv.sum()
    cy = y @ dv / volume
    center = rotation @ (0., cy, 0.) + np.asarray(origin) / UNIT
    second = np.array([x*x/3., (y-cy)**2, z*z/3.]) @ dv / volume
    inertia = rotation**2 @ (1.5 * (second.sum() - second))
    assert volume > 0 and np.min(inertia) > 0
    return radius, corners, normals, distances, volume, center, inertia


def _body(name):
    *dims, mass, layer, material = SHAPES[name]
    radius, corners, normals, distances, volume, center, inertia = _geometry(*dims)
    data = bytearray(976)

    def put(offset, fmt, *values):
        struct.pack_into("<" + fmt, data, offset, *values)

    # hknpPhysicsSystemData with one material, motion property set, motion, body
    # and shape reference. The constraint array is empty. Pointers use fixups.
    for i, count in enumerate((1, 1, 1, 1, 0, 1)):
        put(24+16*i, "II", count, count | 0x80000000)
    # Default dynamic material and motion property settings for loose items.
    put(144, "8H2f", 0xFF00, 0x3F00, 0x3F00, 0x3ECD, 0x201, 0x3D4C, 0xFFEE, 0x7F7F, 1., 1.)
    put(184, "H", 0x40A0)
    put(216, "11f", 1., 1., 104.375, 31.5703125, .10009765625, .050048828125,
        .17, .49050003, .0025000002, .0025000002, 1.)
    put(260, "3I", 0x999B67FF, 0x06757304, 0x73)
    # hknpMotionCinfo. Start at rest with identity orientation.
    put(272, "IffII", 0x10000, 1./mass, mass/volume, 0x5F7FFFF0, 0x5F7FFFF0)
    put(304, "4f", *(1./(mass*inertia)), 1.)
    put(320, "3f", *(center*2))
    put(336, "4f", 0., 0., 0., 1.)
    # hknpBodyCinfo. Same local coordinates as the visible mesh, no constraints.
    put(392, "5I", 0x7FFFFFFF, 0, 0xFF, layer, 0x80)
    put(432, "3f", *center)
    put(448, "4f", 0., 0., 0., 1.)
    # hknpConvexPolytopeShape: vertices, planes, padded face table and indices.
    put(512, "IfI", 0x01000143, radius, material)
    put(544, "HH", 8, 32)
    put(560, "6H", 8, 144, 6, 268, 24, 296)
    for i, corner in enumerate(corners):
        put(576 + 16*i, "3fI", *corner, 0x3F000000+i)
    for i, face in enumerate(FACES):
        put(704 + 16*i, "4f", *normals[i], -distances[i])
        dot = max(normals[i] @ n for j, n in enumerate(normals) if j != i)
        angle = int(255*math.acos(np.clip(dot, -1., 1.))/math.pi)
        put(832 + 4*i, "HBB", 4*i, 4, max(1, angle))
        put(864 + 4*i, "4B", *face)
    put(800, "4f", 0., 0., 1., 0.)
    # hkRefCountedProperties and hknpShapeMassProperties, unit density.
    put(904, "II", 1, 0x80000001)
    put(920, "I", 0xF100)
    data[944:952] = _packed_vector(center)
    data[952:960] = _packed_vector(inertia*volume)
    put(960, "4Hff", 0x8000, 0x8000, 0x8000, 0xF530, volume, volume)
    return bytes(data)


def _section(name, start, *offsets):
    return P("<19sB7I", name.encode("ascii"), 255, start, *offsets) + b"\xff"*16


def physics(name):
    """Build the complete little-endian bhkPhysicsSystem payload."""
    names = bytearray()
    symbols = []
    for signature, key in CLASSES:
        symbols.append(len(names)+5)
        names.extend(P("<IB", signature, 9) + key.encode("ascii") + b"\0")
    names.extend(b"\xff" * (-len(names) % 16))
    data = _body(name)
    local = b"".join(P("<II", a, b) for a, b in
                     ((16, 128), (32, 208), (48, 272), (64, 384), (96, 480), (896, 912)))
    refs = b"".join(P("<III", a, 2, b) for a, b in
                    ((384, 496), (480, 496), (528, 896), (912, 928)))
    types = b"".join(P("<III", obj, 0, sym) for obj, sym in
                     zip((0, 496, 896, 928), symbols[4:]))
    offsets = np.cumsum([len(x) for x in (data, local, refs, types, b"", b"")])
    head = P("<4I4B5I16sII", 0x57E0E057, 0x10C0C010, 0, 11, 8, 1, 0, 1, 3, 2,
             0, 0, symbols[4], b"hk_2014.1.0-r1\0\xff", 0, 21)
    head += _section("__classnames__", 256, *([len(names)]*6))
    head += _section("__types__", 256+len(names), *([0]*6))
    head += _section("__data__", 256+len(names), *offsets)
    assert len(head) == 256
    result = head + names + data + local + refs + types
    return P("<I", len(result)) + result
