"""Five original pickup miniatures for Scrap Roll's Boston board.

All dimensions are local model units before districts.City.finish(). Keeping
the districts import inside the generators allows this registry to extend
districts.GENERATORS without an import cycle. Run this file to verify the
serialized geometry in build/street_tiles, or add --preview for proof sheets.
"""
from math import cos, pi, radians, sin, tau

import numpy as np

import kit

BRICK, COPPER, CREAM, STONE = "Rose", "Enamel", "Ivory", "Concrete"
IRON, GLASS, ROAD, SUN = "Steel", "Visor", "Asphalt", "Gold"
ORANGE, RED, LAWN = "Orange", "Flare", "Green"
SIDES = (-1, 1)


def profile(m, x, y, z, levels, *, facets=12, cap=None):
    """Join colored bands of a turned shape without buried horizontal caps."""
    angles = np.arange(facets)*tau/facets
    circle = np.column_stack((np.cos(angles), np.sin(angles), np.zeros(facets)))
    prev = None
    for height, radius, tone in levels:
        ring = circle*radius+np.array((x, y, height+z))
        if prev is not None:
            for j in range(facets):
                m.polygon(tone, [prev[j-1], prev[j], ring[j], ring[j-1]])
        prev = ring
    if cap:
        m.polygon(cap, prev)


def arcade(m, x, y, z, width, height, *, frame=CREAM, glass=GLASS, divided=True):
    """Round-headed bays viewed from local -Y. The arch has real curved edges."""
    for offset, shrink, tone in ((.15, 0., frame), (.34, .105*width, glass)):
        r = width/2-shrink
        y0 = y-offset
        spring = z+height-width/2
        outline = [(x-r, y0, z+shrink), (x+r, y0, z+shrink)]
        outline.extend((x+r*cos(a*pi/6), y0, spring+r*sin(a*pi/6)) for a in range(7))
        m.polygon(tone, outline)
    if divided:
        m.panel(frame, x, y-.53, z+height*.47, width*.061, height*.79, -1)
        m.panel(frame, x, y-.54, spring-.3, width*.82, width*.07, -1)


def hip(m, x, y, z, w, d, rise, inset, roof, cap):
    """Hipped metal roof with a short flat ridge, closed eaves and drip line."""
    m.block(cap, x, y, z, w, d, 2.6)
    r0 = [(x+sx*w/2, y+sy*d/2, z+2.6) for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    r1 = [(x+sx*(w*.5-inset), y+sy*(d*.5-inset), z+rise)
          for sx, sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    for j in range(4):
        m.polygon(roof, [r0[j-1], r0[j], r1[j], r1[j-1]])
    m.polygon(roof, r1)


def framed(m, x, y, z, w, h, jamb=CREAM, glass=GLASS):
    m.panel(jamb, x, y-.13, z, w, h, -1)
    m.panel(glass, x, y-.31, z+.32, w*.79, h*.83, -1)
    m.panel(jamb, x, y-.54, z+h*.085, w*.82, 1.12, -1)


def brick_mill():
    import districts as ds
    m = ds.City("BrickMill", 392.)
    z = ds.platform(m, 376, 244, 12, 22)
    m.land(ds.chamfer(0, 14, 349, 177, 13), z, 2.4, IRON, ROAD)
    ds.lane(m, 0, -96, z+.12, 352, 27)
    for side in SIDES:
        m.pad(CREAM, 0, -96+side*11, z+.28, 347, 1.6)
    with m.at(-34, -12, z+2.4):
        # Three older mill bays share a raised clerestory and pale stone sills.
        m.block(BRICK, 0, 0, 0, 247, 102, 85)
        m.block(STONE, 0, 0, 0, 250, 105, 7)
        m.block(CREAM, 0, 0, 39, 249, 104, 3.7)
        m.block(IRON, 0, 0, 84, 254, 110, 4)
        for i in range(3):
            x = (i-1)*84
            m.gable(COPPER, x, 0, 88, 83.8, 112, 25, BRICK)
            m.block(IRON, x, 0, 110, 21, 84, 10)
            m.block(CREAM, x, 0, 120, 25, 88, 3)
            for s in SIDES:
                m.panel(GLASS, x, 56.2*s, 97.5, 24, 8, s)
                m.panel(CREAM, x, 56.5*s, 97.5, 2.3, 8.4, s)
                for j in range(4):
                    m.panel(GLASS, x+s*10.71, 19.3*(j-1.5), 115.5, 15.3, 5.7, s, 0)
        for side in (0, 180):
            with m.at(0, 0, 0, side):
                for i in range(9):
                    x = (i-4)*26.7
                    arcade(m, x, -51, 47, 18.1, 31.5)
                    framed(m, x, -51, 23.4, 16, 23)
                for i in range(8):
                    m.block(BRICK, 26.7*(i-3.5), -51.9, 6.9, 4.82, 4, 76.7)
        with m.at(0, 0, 0, -90):
            for x in (-34, -11, 12, 35):
                for zz in (10, 47):
                    arcade(m, x, -123.5, zz, 16, 29)
        # Loading canopy with three glazed roller doors.
        m.block(IRON, -11, -57.2, 0, 108, 14.8, 6)
        m.block(COPPER, -11, -58, 36.4, 111, 17, 3.6)
        for i in (-1, 0, 1):
            x = -11+34*i
            m.block(ROAD, x, -53.6, 5, 27, 5.6, 32)
            for j in range(4):
                m.panel(IRON, x, -56.61, 10+j*6.2, 24, 4.7, -1)
            m.panel(SUN, x, -56.88, 28.6, 21, 3.8, -1)
    # Three tapering courses with brick bands, coping stones and inset dark flues.
    for i, (x, h) in enumerate(((-121, 197), (-47, 259), (24, 221))):
        with m.at(x, 71, z+2.4):
            m.block(BRICK, 0, 0, 0, 46, 48, 42)
            m.block(STONE, 0, 0, 42, 47, 50, 5)
            profile(m, 0, 0, 47, [(0, 21, None), (h*.31, 17, BRICK), (h*.33, 17.4, IRON),
                                   (h*.61, 14.1, BRICK), (h*.65, 13.8, CREAM),
                                   (h*.77, 12.1, BRICK), (h*.80, 12.1, CREAM),
                                   (h*.86, 11.2, BRICK), (h*.86+1, 13, IRON),
                                   (h*.86+6, 13, IRON), (h*.86+6, 8.2, CREAM),
                                   (h*.86, 8.2, ROAD)], facets=10, cap=GLASS)
            m.beam(IRON, (0, -29, 80), (0, -9, 80), 10)
    with m.at(126, -3, z+2.4):
        m.block(STONE, 0, 0, 0, 64, 104, 64)
        m.gable(IRON, 0, 0, 64, 68, 109, 21, COPPER)
        for side in SIDES:
            m.panel(GLASS, 0, side*52.2, 26, 45, 52, side)
            m.panel(SUN, 0, side*52.44, 43, 43, 4.2, side)
            for i in range(4):
                m.panel(GLASS, side*32.2, (i-1.5)*23, 37, 15, 31, side, 0)
        for x in (-29, 29):
            m.block(ORANGE, x, -55.6, 0, 4.9, 5, 17)
    ds.tank(m, 112, 72, z+2.4, 23, 42)
    for x, col, heading in [(-104, SUN, 0), (124, BRICK, 180)]:
        ds.motor(m, x, -96, z+.42, col, 1.53, heading)
    return m.finish()


def state_dome():
    import districts as ds
    m = ds.City("StateDome", 384.)
    z = ds.platform(m, 370, 268, 11, 19)
    m.land(ds.chamfer(0, 5, 353, 247, 21), z, 2, LAWN, COPPER)
    m.pad(STONE, 0, -74, z+2.17, 123, 104)
    with m.at(0, 9, z+2):
        # Brownstone wings, a granite podium, hipped copper roofs and end pavilions.
        m.block(STONE, 0, 13, 0, 302, 136, 19)
        m.block(BRICK, 0, 13, 19, 291, 125, 76)
        m.block(CREAM, 0, 13, 54.5, 294, 128, 3)
        hip(m, 0, 13, 95, 303, 134, 23, 21, COPPER, CREAM)
        for side in SIDES:
            with m.at(0, 13, 0, 0 if side < 0 else 180):
                for i in range(-3, 4):
                    if not i and side < 0:
                        continue
                    for h in (36.5, 75):
                        framed(m, i*24, -62.5, h, 14, 27)
            with m.at(side*118, 12, 0):
                m.block(CREAM, 0, 0, 0, 68, 151, 23)
                m.block(STONE, 0, 0, 23, 64, 149, 79)
                m.block(CREAM, 0, 0, 53, 67, 152, 3)
                hip(m, 0, 0, 102, 71, 155, 19, 23, COPPER, CREAM)
                for turn in (0, 180):
                    with m.at(0, 0, 0, turn):
                        for x in (-19, 0, 19):
                            framed(m, x, -74.5, 38, 14, 22, BRICK)
                            arcade(m, x, -74.5, 62, 14.5, 33)
                        for x in (-29, 29):
                            m.block(CREAM, x, -74.7, 22, 4, 4, 79)
                with m.at(0, 0, 0, side*90):
                    for i in range(6):
                        for h in (39, 76):
                            framed(m, (i-2.5)*24, -32, h, 13, 25)
        # Full-depth entrance steps and six free-standing fluted portico columns.
        m.block(CREAM, 0, -57, 0, 132, 49, 23)
        for i in range(7):
            m.block(STONE, 0, -83.9-i*5.3, .18, 114+i*1.7, 5.3, 21.1-i*2.93)
        for x in (-53, -31.8, -10.6, 10.6, 31.8, 53):
            m.block(STONE, x, -71, 23, 13, 13, 4)
            profile(m, x, -71, 27, [(0, 6.4, None), (3, 5.1, CREAM), (60, 4.2, CREAM),
                                    (65, 6.2, CREAM)], facets=8)
            m.block(STONE, x, -71, 92, 13.4, 13.4, 4)
        m.block(CREAM, 0, -61, 96, 135, 46, 8)
        m.block(SUN, 0, -82, 103, 136.2, 4.8, 2.8)
        m.gable(COPPER, 0, -60, 105.8, 139, 50, 26, CREAM)
        m.polygon(STONE, [(-50, -85.19, 109), (50, -85.19, 109), (0, -85.19, 127)])
        m.spindle(SUN, m.w((0, -85.84, 116.1)), m.rot@kit.Y, 6.5, 1.5, 12, 0)
        for x in (-23, 0, 23):
            m.panel(GLASS, x, -50.13, 42, 14, 38, -1)
        # The real opening between the lantern columns reads against the sky.
        m.block(CREAM, 0, 8, 116, 115, 111, 9)
        profile(m, 0, 8, 125, [(0, 55, None), (5, 56, STONE), (9, 51, CREAM),
                                 (36, 51, STONE), (39, 55, CREAM), (43, 54, SUN)],
                facets=16, cap=COPPER)
        for j in range(16):
            with m.at(0, 8, 0, (j+.5)*22.5):
                m.panel(GLASS, 0, -50.25, 147.5, 11, 19, -1)
                m.panel(CREAM, 0, -50.49, 147.5, 1.5, 19, -1)
                m.block(CREAM, 8.47, -50.5, 133, 3.8, 4.2, 28)
        # A faceted golden hemisphere, slightly flattened at its spring line.
        levels = [(0, 52, None)]
        levels.extend((50*sin(radians(a)), 52*cos(radians(a)), SUN)
                      for a in (13, 27, 42, 57, 68, 76))
        profile(m, 0, 8, 168, levels, facets=24, cap=SUN)
        m.pole(CREAM, 0, 8, 216, 14, 4, 12)
        for j in range(6):
            a = j*pi/3
            m.pole(CREAM, 9.1*cos(a), 8+9.1*sin(a), 220, 2.12, 16, 5)
        m.pole(COPPER, 0, 8, 236, 13.6, 4, 12, 12.6)
        m.pole(SUN, 0, 8, 240, 12.6, 10.3, 12, 2.8)
        m.pole(SUN, 0, 8, 250.3, 1.86, 10.7, 5, .66)
        for side in SIDES:
            m.pad(STONE, 117*side, -97, .25, 75, 13)
            m.pad(STONE, 117*side, -79, .27, 11, 51)
            for x in (86, 144):
                ds.trees(m, x*side, -78, 0, 28 if x == 86 else 35, True)
    return m.finish()


def clock_dial(m):
    # Local face at -Y. Parallel dial layers leave space for the hands.
    for r, depth, color in [(38, .09, COPPER), (35, .49, SUN), (32.4, .85, ROAD), (29.4, 1.1, CREAM)]:
        m.polygon(color, [(r*cos(j*pi/12), -depth, r*sin(j*pi/12)) for j in range(24)])
    for j in range(12):
        length = 8 if j % 3 == 0 else 5
        width = 1.58 if j % 3 == 0 else 1.23
        a = j*pi/6
        c, s = cos(a), sin(a)
        m.polygon(ROAD, [(c*x-s*z, -1.35, s*x+c*z) for x, z in
                         [(27-length, -width), (27, -width), (27, width), (27-length, width)]])
    for a, length, width in ((29.5, 23, 2.07), (142, 15.9, 2.52)):
        c, s = cos(radians(a)), sin(radians(a))
        m.beam(ROAD, (-3*c, -2.55, -3*s), (length*c, -2.55, length*s), width)
    m.spindle(SUN, m.w((0, -3.95, 0)), m.rot@kit.Y, 3.6, 1.2, 8, 0)


def clock_tower():
    import districts as ds
    m = ds.City("ClockTower", 344.)
    z = ds.platform(m, 332, 272, 12.5, 22)
    ds.lane(m, 0, -110.5, z+.14, 302, 26)
    ds.motor(m, -91, -110.5, z+.33, BRICK, 1.23)
    ds.motor(m, 103, -110.5, z+.33, COPPER, 1.27, 180)
    with m.at(0, 14, z):
        m.land(ds.chamfer(0, 0, 279, 188, 13), 0, 9, STONE, ROAD)
        m.block(BRICK, 0, 0, 9, 238, 151, 65)
        m.block(CREAM, 0, 0, 9, 241, 155, 6)
        hip(m, 0, 0, 74, 250, 158, 26, 23, COPPER, CREAM)
        for side in (0, 180):
            with m.at(0, 0, 0, side):
                for x in (-99, -69, -39, 39, 69, 99):
                    arcade(m, x, -75.5, 18, 19, 47)
                m.block(STONE, 0, -79, 9, 53, 19.4, 59)
                arcade(m, 0, -88.7, 10.3, 29, 48)
                m.block(CREAM, 0, -80, 67.7, 61, 24, 5.7)
                m.gable(COPPER, 0, -80, 73.4, 65, 25, 17, STONE)
            with m.at(0, 0, 0, side+90):
                for x in (-54, -27, 0, 27, 54):
                    arcade(m, x, -119, 18, 17, 48)
        # Stone corner pilasters buttress a ribbed shaft with lit clerestories.
        m.block(STONE, 0, 0, 93, 109, 109, 131)
        m.block(CREAM, 0, 0, 98, 115, 115, 9)
        m.block(COPPER, 0, 0, 108, 116, 116, 4.5)
        for j in range(4):
            with m.at(0, 0, 0, j*90):
                for x in (-32, -16, 0, 16, 32):
                    m.panel(GLASS, x, -54.8, 166, 10.5, 97, -1)
                    for k in range(5):
                        m.panel(SUN if (k+j+x) % 7 == 0 else CREAM, x, -55.1,
                                128+k*17.9, 10.7, 2.6, -1)
                for x in (-46, 46):
                    m.block(CREAM, x, -55.6, 112, 9.7, 8, 106)
        m.block(CREAM, 0, 0, 218, 121, 121, 9)
        m.block(COPPER, 0, 0, 227, 116, 116, 4.6)
        m.block(STONE, 0, 0, 231.6, 101, 101, 86)
        for j in range(4):
            with m.at(0, 0, 0, j*90):
                for x in (-44, 44):
                    m.block(CREAM, x, -51.4, 232, 7, 6, 84)
                with m.at(0, -50.55, 274):
                    clock_dial(m)
        # A stepped belfry, copper roof and gilt weather vane.
        m.block(CREAM, 0, 0, 317.6, 113, 113, 7)
        hip(m, 0, 0, 324.6, 116, 116, 37, 28, COPPER, SUN)
        m.block(STONE, 0, 0, 361.6, 57, 57, 32)
        for j in range(4):
            with m.at(0, 0, 0, 90*j):
                for x in (-16, 0, 16):
                    arcade(m, x, -28.5, 365.1, 12.8, 24.5, divided=False)
        m.block(CREAM, 0, 0, 393.6, 64, 64, 5.2)
        profile(m, 0, 0, 398.8, [(0, 34, None), (18, 20, COPPER), (26, 13, COPPER),
                                 (28, 13, SUN), (42, 2.8, COPPER)], facets=8, cap=SUN)
        m.pole(SUN, 0, 0, 440.8, 1.8, 17.3, 6, .62)
        m.block(SUN, 0, 0, 449, 21, 1.7, 2)
        m.polygon(SUN, [(8, -1.3, 445.6), (16, -1.3, 450), (8, -1.3, 454.4)])
        m.polygon(SUN, [(8, 1.3, 454.4), (16, 1.3, 450), (8, 1.3, 445.6)])
    return m.finish()


def glass_spire():
    import districts as ds
    m = ds.City("GlassSpire", 359.)
    z = ds.platform(m, 352, 282, 13.6, 32)
    m.land(ds.chamfer(0, 0, 331, 259, 34), z, 2, ROAD, COPPER)
    with m.at(0, 0, z+2):
        # Rounded plaza fountain and two swept wings around the entrance.
        for s in SIDES:
            with m.at(124*s, -65, 0):
                m.pole(STONE, 0, 0, 0, 23, 4.8, 14)
                m.pole(COPPER, 0, 0, 4.8, 20, 1.4, 14)
                m.pole(SUN, 0, 0, 6.2, 6.4, 20, 8, 1.9)
            m.block(CREAM, 117*s, 77, 0, 38, 45, 6)
            m.block(COPPER, 117*s, 77, 6, 33, 39, 10)
            for i in range(3):
                m.block(SUN, (106+i*11)*s, 77, 16, 4, 31, 19+i*5)
        for i in range(4):
            m.block(STONE, 0, -110.4+6.4*i, 0, 124-i*4, 6.4, 3+i*3)
        cuts = [(263, 176, 0, 18, STONE, 34), (249, 162, 18, 46, GLASS, 28),
                (267, 178, 64, 4, SUN, 32), (256, 171, 68, 7, COPPER, 29),
                (220, 151, 75, 54, GLASS, 27), (232, 158, 129, 8, CREAM, 29)]
        for w, d, start, rise, k, cut in cuts:
            m.land(ds.chamfer(0, 0, w, d, cut), start, rise, k, k)
        for s in SIDES:
            for i in range(-5, 6):
                m.block(COPPER, i*18, s*81, 18, 4.7, 6.1, 47)
            m.panel(CREAM, 0, s*81.19, 52, 188, 4, s)
            for h in (88, 103, 118):
                m.panel(COPPER, 0, s*75.67, h, 164, 5, s)
                m.panel(COPPER, s*110.18, 0, h, 95, 5, s, 0)
            for i in (-1, 0, 1):
                m.panel(CREAM, i*15, s*81.48, 32, 13.2, 27, s)
                m.panel(COPPER, i*15, s*81.7, 32, 10.5, 24, s)
            m.block(SUN, 0, 94*s, 47, 89, 34, 4.2)
            m.block(COPPER, 0, 94*s, 51.2, 94, 36, 4.1)
        # A glass curtain wall with tall gold mullions, teal ribbon windows
        # and four flared steel piers continuing into the openwork crown.
        m.land(ds.chamfer(0, 0, 144, 121, 18), 137, 192, GLASS, GLASS)
        for j in range(4):
            with m.at(0, 0, 0, j*90):
                half, face = (54., 60.5) if j % 2 == 0 else (42.5, 72.)
                for i in range(13):
                    altitude = 144+i*14.3
                    m.panel(COPPER, 0, -face-.21, altitude, half*2, 4, -1)
                    if (i*5+j) % 7 in (1, 3, 6):
                        m.panel(SUN, half*.48*(i % 3-1), -face-.44, altitude+6, half*.32, 5, -1)
                for s in SIDES:
                    m.block(IRON, s*half*.91, -face-1.3, 137, 7.2, 7, 214)
                    m.block(CREAM, s*half*.91, -face-2.4, 349, 10.3, 11.3, 6)
                    m.block(SUN, s*half*.91, -face-2.4, 355, 3.5, 4, 15)
                    m.block(CREAM, s*half*.25, -face-1.6, 133, 4, 5.8, 192)
                    m.beam(COPPER, (s*half*.91, -face, 350), (25*s, -23, 404), 6.6)
        for s in SIDES:
            for t in SIDES:
                m.beam(CREAM, (101*s, 51*t, 70), (61*s, 42*t, 228), 11, 15)
                m.beam(SUN, (101*s, 51*t, 69), (86*s, 47*t, 177), 4.1)
                m.block(CREAM, 101*s, 51*t, 71, 17, 16, 38)
        for z0 in (174, 254, 322):
            m.land(ds.chamfer(0, 0, 151, 128, 21), z0, 5, IRON, COPPER)
        profile(m, 0, 0, 329, [(0, 63, None), (7, 76, COPPER), (12, 76, SUN),
                                 (23, 61, GLASS), (26, 60, CREAM), (34, 42, COPPER),
                                 (44, 36, IRON), (74, 36, GLASS), (78, 38, SUN),
                                 (92, 18, COPPER), (97, 18, CREAM), (111, 6, SUN)],
                facets=12, cap=COPPER)
        for i in range(8):
            with m.at(0, 0, 0, i*45):
                m.beam(CREAM, (34, 0, 372), (34, 0, 405), 4.1)
        m.pole(IRON, 0, 0, 440, 5.3, 38, 7, 1.24)
        m.pole(RED, 0, 0, 478, 2.3, 4.5, 6)
    return m.finish()


def bridge_arch(m, y, stations):
    sections = []
    for x, z in stations:
        sections.append([(x, y-4.3, z-5), (x, y+4.3, z-5),
                         (x, y+4.3, z+5), (x, y-4.3, z+5)])
    m.polygon(BRICK, sections[0][::-1])
    m.polygon(BRICK, sections[-1])
    for a, b in zip(sections, sections[1:]):
        for j in range(4):
            m.polygon(ORANGE if j == 3 else BRICK, [a[j-1], a[j], b[j], b[j-1]])


def sky_bridge():
    import districts as ds
    m = ds.City("SkyBridge", 409.)
    z = ds.platform(m, 405, 211, 10.6, 14, COPPER)
    with m.at(0, 0, z):
        # A thin rock embankment and two concrete piers on the miniature river.
        for s in SIDES:
            m.land(ds.chamfer(s*174.5, 0, 48, 183, 7), 0, 12.1, STONE, IRON)
            m.land(ds.chamfer(s*157, 0, 52.7, 123, 14), 0, 14.8, STONE, ROAD)
            for t in SIDES:
                m.block(IRON, 153*s, 41*t, 14.8, 28, 23, 12)
                m.block(STONE, 153*s, 41*t, 26.8, 21, 18.4, 48)
                m.block(BRICK, 153*s, 41*t, 74.8, 26, 22, 5.55)
                m.block(STONE, 188*s, 25*t, 12.1, 16, 16, 68)
                m.pad(CREAM, (34+71*t)*s, 59*t, .18, 29, 2.9, 71)
                m.pad(IRON, (12+39*t)*s, 66*t, .15, 21, 2.7, 74)
            m.block(IRON, 156*s, 0, 73, 29, 99, 7)
        # Interrupted highway. The exposed ends are different torn silhouettes.
        for x0, x1 in ((-201, 14), (69, 201)):
            mid = (x0+x1)/2
            length = x1-x0
            m.block(IRON, mid, 0, 80, length, 81, 6)
            m.block(STONE, mid, 0, 86, length, 85, 6)
            m.pad(ROAD, mid, 0, 92.18, length, 72)
            for t in SIDES:
                m.pad(SUN, mid, 1.77*t, 92.42, length-1.8, 1.65)
                m.pad(CREAM, mid, 32*t, 92.42, length-2.1, 1.1)
                m.block(STONE, mid, 39*t, 92, length, 5.5, 7.6)
                m.block(BRICK, mid, 39*t, 99.6, length, 5.8, 1.8)
                n = round(length/18)
                for i in range(n):
                    x = x0+(i+.5)*length/n
                    m.pad(CREAM, x, 18*t, 92.38, 8.6, 1.2)
                for i in range(round(length/28)):
                    x = x0+(i+.5)*length/round(length/28)
                    m.block(SUN, x, 39*t, 101.4, 7.8, 5.6, 1.7)
        for s, p in [(-1, 14), (1, 69)]:
            for i in range(7):
                y = (i-3)*10.6
                length = 8+(i*11+s*3) % 16
                m.beam(BRICK, (p, y, 87), (p-length*s, y+2*s, 78-(i % 3)*6), 2.1)
                if i % 2:
                    m.beam(STONE, (p, y, 88), (p-.46*length*s, y, 83), 8.1, 5.4)
        m.beam(STONE, (13, 0, 80), (41, 0, 37), 63, 8)
        m.beam(ROAD, (16.9, 0, 83), (45.3, 0, 39.3), 56, 2.7)
        for s in SIDES:
            m.beam(SUN, (18.4, 1.92*s, 84), (46.8, 1.92*s, 40.3), 1.6)
        # Two continuous bowstring trusses and a lattice over the traffic.
        stations = [(x, 64+138*(1-(x/150)**2)) for x in range(-150, 151, 15)]
        for s in SIDES:
            bridge_arch(m, 48*s, stations)
            for i, (x, top) in enumerate(stations):
                if i % 2 or top < 103 or 14 < x < 69:
                    continue
                m.beam(IRON, (x, 44*s, 82), (x, 48*s, top-3), 2.62)
                m.block(BRICK, x, 43.2*s, 76, 8.7, 12.3, 11.2)
                m.block(ORANGE, x, 48*s, top-.44, 10.1, 11.6, 3.3)
            m.beam(IRON, (30, 48*s, stations[12][1]-3), (34, 47*s, 126+s*12), 2.3)
        for i in range(4, 17, 2):
            x, top = stations[i]
            m.beam(BRICK, (x, -48, top), (x, 48, top), 4)
            if i == 16:
                continue
            u, v = stations[i+2]
            s = -1 if i % 4 else 1
            m.beam(BRICK, (x, -46*s, top), (u, 46*s, v), 2.72)
        for x, y, k, size, heading in [(-166, -23, CREAM, 1.34, 0), (-126, -10, ORANGE, 1, 0),
                                      (-62, 9, SUN, 1.42, 180), (-17, -16, BRICK, 1.51, -21),
                                      (102, -16, COPPER, 1.31, 0), (159, 13, SUN, 1.44, 180)]:
            ds.motor(m, x, y, 92.64, k, size, heading)
        # A stranded moving van, side panel stripe and three axles.
        with m.at(-100, 24, 92.63):
            m.block(IRON, 0, 0, 1.8, 46, 14, 5)
            m.block(CREAM, 6, 0, 6.8, 32, 15, 16)
            m.block(COPPER, -16.5, 0, 6.8, 13, 15, 12.5)
            for t in SIDES:
                m.panel(GLASS, -16, t*7.69, 15, 9, 6, t)
                m.panel(ORANGE, 6, t*7.69, 14, 31, 4, t)
                for x in (-16, 9, 17):
                    m.panel(ROAD, x, t*7.23, 3.5, 5.7, 6.7, t)
        for s in SIDES:
            m.block(IRON, -172, s*35, 92.3, 3.3, 3.3, 42.4)
        m.block(IRON, -172, 0, 131, 3.8, 73, 5)
        for s in SIDES:
            m.block(CREAM, -172, 16*s, 121, 4.2, 29, 17)
            for t in SIDES:
                m.panel(COPPER, -172+t*2.3, 16*s, 129.5, 26, 14, t, 0)
                m.panel(CREAM, -172+t*2.6, 16*s, 132.1, 16, 2.8, t, 0)
                m.panel(CREAM, -172+t*2.6, 14*s, 127, 12, 2.2, t, 0)
        # A little tug leaves the arch at a slant, clear of the fallen deck.
        with m.at(-56, -63, .061, -78):
            m.land([(-26, -8.2), (15, -8.2), (26, 0), (15, 8.2), (-26, 8.2)], 0, 7, BRICK, ROAD)
            m.block(CREAM, -5, 0, 7, 21, 12, 9.3)
            m.block(GLASS, -3, 0, 16.3, 17, 10.7, 5)
            m.block(CREAM, -3, 0, 21.3, 21, 13, 2.34)
            m.pole(ORANGE, -19, 0, 7, 3.2, 11, 7)
    return m.finish()


GENERATORS = {"BrickMill": brick_mill, "StateDome": state_dome, "ClockTower": clock_tower,
              "GlassSpire": glass_spire, "SkyBridge": sky_bridge}



def verify(preview=False):
    """Stage these five meshes privately and exercise the district serializer checks."""
    from unittest.mock import patch
    import districts_qa as qa
    import models_preview
    import models_qa

    folder = kit.ROOT/"build/street_tiles"
    rows = {}
    with patch.object(qa, "OUT", folder):
        for name, generate in GENERATORS.items():
            m = generate()
            assert m.name == name
            kit.put(folder/"Meshes"/kit.MOD/(name+".nif"), m.compile())
            row = qa.inspect(m)
            assert 340 <= max(row["dimensions"][:2]) <= 410
            assert 1000 <= row["triangles"] <= 3000 and row["draws"] <= 10
            rows[name] = row
        kit.save(folder/"mesh-check.json", rows)
        if preview:
            from PIL import Image
            with patch.object(models_qa, "DATA", qa.AssetRoot()):
                for row, angles in enumerate([(153, 24), (328, 29), (192, 60)]):
                    sheet = Image.new("RGB", (1548, 910), (26, 38, 42))
                    for i, name in enumerate(GENERATORS):
                        width, height = (516, 455) if i < 3 else (774, 455)
                        yaw, pitch = angles
                        if name == "SkyBridge" and row == 0:
                            yaw, pitch = 164, 22
                        pic = models_preview.preview(name, yaw, pitch, width, height, 1.54)
                        sheet.paste(pic, ((i % 3)*width, (i//3)*height))
                    path = folder/("front", "reverse", "roofs")[row]
                    sheet.save(path.with_suffix(".png"))
                    print(path.name, flush=True)
    return rows


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true")
    verify(parser.parse_args().preview)
