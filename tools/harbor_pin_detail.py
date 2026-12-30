"""Chunky, close-reading rooflines for removable city pieces.

The parked building and its owner retain the original silhouette and origin.
Only append these faces to the rolling pin's HarborTown batch. Coordinates
match harbor_lots.emit_block and the drafting frames of the two civic kits.
"""
from __future__ import annotations

from math import hypot

from harbor_landmarks import _Draft, _rect


# Wall trim, glazing and metal roofing. Dark greens and pale stone remain
# distinct on the orange shell even when a whole townhouse spans 24 pixels.
_PALETTES = (
    ("White", "Green", "Patina"), ("White", "Smoked", "Green"),
    ("Mint", "Green", "Red"), ("White", "Slate", "Vermilion"),
    ("Concrete", "Green", "Patina"), ("White", "Smoked", "Patina"),
)
_DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def _window(m, x, y, direction, width, z, top, frame, pane, *, pointed=False, courses=1):
    """One bevel and one pane. Embed the back edge in the supporting wall."""
    ux, uy = _DIRECTIONS[direction]
    h = top-z
    depth = min(width*.105, h*.14, 42.)
    def loop(inset, project):
        a = width*.5 - inset
        bottom, head = z+inset, top-inset
        shoulder = head-h*.21 if pointed else head
        pts = [(-a, bottom), (a, bottom), (a, shoulder)]
        if pointed:
            pts.append((0., head))
        pts.append((-a, shoulder))
        return [(x+u*ux+project*uy, y+u*uy-project*ux, v) for u, v in pts]
    left = loop(0., -.26*depth)
    right = loop(min(h*.17, width*.145), depth)
    for i in range(len(left)):
        m.face(frame, [left[i-1], left[i], right[i], right[i-1]])
    # Continuous sashes divide the glass without laying a stripe over a face.
    a, b = right[:2]
    line = [a, b]
    for j in range(1, courses):
        cut = j/courses
        for tint, t in ((pane, cut-.044), (frame, cut+.044)):
            left_z = a[2]+(right[-1][2]-a[2])*t
            above = [(*a[:2], left_z), (*b[:2], left_z)]
            m.face(tint, [*line, *above[::-1]])
            line = above
    m.face(pane, line+right[2:])


def _bays(m, x, y, direction, width, z, top, n, frame="White", pane="Green", pointed=False, courses=1):
    ux, uy = _DIRECTIONS[direction]
    for j in range(n):
        offset = (j-(n-1)*.5)*width/n
        _window(m, x+ux*offset, y+uy*offset, direction, width*.81/n, z, top,
                frame, pane, pointed=pointed, courses=courses)


def _trim(m, w, d, z, lip, mat):
    """Flared cornice with a sloping cap, no overlapping top plate."""
    wall = _rect(0., 0., w-.44*lip, d-.44*lip)
    edge = _rect(0., 0., w+2*lip, d+2*lip)
    m.ring(mat, wall, z-1.42*lip, edge, z-.34*lip)
    m.ring("Steel", edge, z-.34*lip, wall, z+.20*lip)


def _stack(m, x, y, z, width, height, brick="Rust"):
    """A chimney with stepped stone coping and a dark recessed-looking flue."""
    outer = _rect(x, y, width, width)
    neck = _rect(x, y, width*.79, width*.79)
    lip = _rect(x, y, width*1.12, width*1.12)
    m.ring(brick, outer, z-height*.12, neck, z+.74*height)
    m.ring("White", neck, z+.74*height, lip, z+.91*height)
    m.ring(brick, lip, z+.91*height, lip, z+height)
    inner = _rect(x, y, .59*width, .59*width)
    m.ring("Concrete", lip, z+height, inner, z+height)
    m.plate("Green", inner, z+height)


def _tank(m, x, y, z, r, cap):
    """Band-clad water tank with an exposed shoulder and a peaked copper roof."""
    m.profile(x, y, 6, [(z-.16*r, .64*r, None), (z+.36*r, .64*r, "Steel"),
                        (z+.55*r, r, "Concrete"), (z+1.55*r, r, "Green"),
                        (z+1.78*r, 1.08*r, "White"), (z+2.44*r, .10*r, cap)])


def _lantern(m, x, y, z, w, height, roof):
    """A square stair head with a deep eave, clerestory and folded roof."""
    m.frustum("Fluted", x, y, w, w*.94, z-height*.09, z+height*.42, .86, "Steel")
    m.box("Green", x, y, w*.78, w*.73, z+height*.39, z+height*.66, "White")
    m.box("White", x, y, w*.99, w*.96, z+height*.63, z+height*.735, "Steel", bottom=True)
    m.frustum(roof, x, y, w*.975, w*.945, z+height*.733, z+height, .29, roof)


def _sheds(m, w, d, z, height, roof):
    """Sawtooth workshop roof. Each opaque northlight rises from the old deck."""
    n = 3 if w > 1.35*d else 2
    for i in range(n):
        x = (i+.5-n*.5)*w*.87/n
        a, b = x-w*.414/n, x+w*.414/n
        l, r = -.392*d, .392*d
        base = z-.085*height
        left = [(a, l, base), (b, l, base), (b, l, z+height)]
        right = [(x, r, h) for x, _, h in left]
        m.face("White", left)
        m.face("Concrete", right[::-1])
        m.face(roof, [right[0], left[0], left[2], right[2]])
        m.face("Green", [left[1], right[1], right[2], left[2]])


def _awning(m, y, w, z, reach, color):
    """Mount a two-tone shop canopy on the front wall."""
    a = _rect(0., y-reach*.40, w, reach)
    b = _rect(0., y-reach*.29, w*.98, reach*.78)
    m.ring("White", a, z, a, z+.215*reach)
    m.solid(color, a, z+.215*reach, z+.69*reach, color, b=b)
    m.plate("Steel", a, z, True)


def _roof(m, kind, w, d, h, eave, gable, mansard, key, palette):
    frame, pane, roof = palette
    span = min(w, d)
    if gable:
        # Re-cover the existing ridge. Both slopes extend past the old eave.
        lip = min(.041*span, .052*h, 32.)
        ridge = h+1.42*lip
        m.gable(roof, frame, 0., 0., w+2*lip, d+2*lip, eave-.13*lip, ridge)
        # Cut the chimney through the sloping face, not above its peak.
        anchor = ridge-.36*(ridge-eave+.13*lip)
        height = min(.32*h, span*.42, 244.)
        _stack(m, .18*w, .21*d, anchor, min(.155*span, .56*height), height)
        _window(m, 0., -.5*d-lip, 0, min(w*.24, (ridge-eave)*.85),
                eave+.065*(ridge-eave), eave+.558*(ridge-eave), pane, "Patina")
    elif kind in ("factory", "shed"):
        rise = min(.28*h, .295*span, 186.)
        _sheds(m, w, d, h, rise, roof)
        if kind == "factory":
            _stack(m, .25*w, .20*d, h, min(span*.135, h*.19, 134.),
                   min(h*.51, span*.72, 520.), "Red")
    elif kind == "ruin":
        # One broken parapet with staggered returns. Keep the void open.
        step = min(.29*h, .22*span, 139.)
        for i, k in enumerate((1., .76, .28)):
            m.box("Ruin", (-.305+.270*i)*w, .38*d, .273*w, (.09+i*.018)*d,
                  h-.15*step, h+k*step, "Concrete")
        _stack(m, .29*w, -.22*d, h, min(span*.15, h*.25), step*1.22)
    elif mansard:
        # Copper eye dormers cut through the sloping skirt on both sides.
        for side in (-1, 1):
            for x in (-.202*w, .202*w):
                dw = min(.24*w, (h-eave)*1.28)
                y = side*d*.382
                z = eave+(h-eave)*.74
                wall = _rect(x, y, dw, d*.214)
                m.ring(pane, wall, eave-(h-eave)*.04, wall, z)
                m.gable(roof, frame, x, y, dw*1.1, d*.229, z-.024*(h-eave),
                        h+.145*(h-eave))
    elif kind == "stone" or (key >> 23) % 4 == 0:
        _lantern(m, -.13*w, .105*d, h, min(.425*span, .57*h, 418.),
                 min(.31*h, .56*span, 326.), roof)
    elif (key >> 19) % 3 == 1 and h > 420:
        _tank(m, -.135*w, .19*d, h, min(span*.164, h*.139, 120.), roof)
    elif (key >> 14) % 2:
        # A stepped parapet wraps the stair head on an older shop row.
        lift = min(.255*h, .32*span, 195.)
        for i, width in enumerate((.83, .58, .31)):
            z = h+lift*(i*.31-.08)
            m.box("Brick" if kind == "brick" else "Stone", 0., -.334*d,
                  w*width, d*(.28-.044*i), z, z+.35*lift, frame)
        _stack(m, .216*w, .226*d, h, min(span*.167, h*.14), .894*lift)
    else:
        a = min(.13*span, .115*h, 111.)
        lift = min(.242*h, .33*span, 219.)
        _stack(m, .284*w, .196*d, h, a, lift, "Red")
        _stack(m, -.275*w, .196*d, h, .87*a, .78*lift)
        # A low glazed ridge across the middle reads from above the ball.
        m.gable("Patina", "White", 0., -.078*d, w*.32, d*.55,
                h-.08*lift, h+.47*lift)


def _block(m, site, second):
    w, d, h = site["w"], site["d"], site["top"]
    kind = site["kind"]
    m.frame(w, d, h)
    # Recover the roof datum of emit_block on both boards. Only the tall
    # facade split and a few fittings change with the board's detail setting.
    key = (site["seed"]*2654435761) & 0xffffffff
    style = key % 17
    tall = kind in ("stone", "brick", "tan")
    gable = kind == "suburban" or (tall and style in (1, 7, 9) and w < 970 and d < 1240)
    mansard = not gable and tall and style in (4, 6, 8, 10, 11) and h > 540
    rise = min(.31*h, .32*min(w,d)) if gable else min(.19*h,164.) if mansard else 0.
    eave = h-rise
    palette = _PALETTES[(key >> 7) % len(_PALETTES)]
    frame, pane, roof = palette
    lip = min(.051*w, .051*d, .081*eave, 41.)
    _trim(m, w, d, eave-.031*lip, lip, frame)
    if second:
        if gable:
            m.gable(roof, frame, 0., 0., w+lip, d+lip, eave-.19*lip, h+lip)
        else:
            _stack(m, .19*w, .175*d, h, min(w*.16, d*.16, h*.19),
                   min(.257*h, .38*w, .38*d, 213.), "Red")
        _bays(m, 0., -.5*d, 0, .83*w, .38*eave, .81*eave, 2, frame, pane)
        return
    _roof(m, kind, w, d, h, eave, gable, mansard, key, palette)

    # Use an actual projected face of the principal building, even for a
    # narrow wing. Every window bank returns into the existing wall.
    wide = w >= .82*d
    length = w if wide else d
    n = 3 if length > .86*eave and length > 472 else 2
    if kind in ("factory", "shed"):
        n = 2
    arch = kind in ("stone", "brick") and not mansard and style % 2 == 0
    courses = min(3, max(1, round(.455*eave/224.))) if tall else 1
    for side in (-1, 1):
        center = (0., side*d*.5) if wide else (side*w*.5, 0.)
        direction = (0 if side < 0 else 2) if wide else (3 if side < 0 else 1)
        _bays(m, *center, direction, .894*length, .37*eave, .826*eave, n,
              frame, pane, arch, courses)
    if kind in ("brick", "tan", "shed", "suburban"):
        _awning(m, -.5*d, .658*w, .274*eave, min(.17*d, .111*eave, 96.), roof)
    elif tall:
        _trim(m, w, d, .305*eave, .72*lip, "Concrete")
    if eave > .92*max(w, d) and not mansard:
        for sign in (-1, 1):
            x, y = (sign*w*.5, 0.) if wide else (0., sign*d*.5)
            direction = (1 if sign > 0 else 3) if wide else (2 if sign > 0 else 0)
            _window(m, x, y, direction, .46*min(w, d), eave*.33, eave*.81, frame, pane)


# Two flat, opposing faces in the existing 1000 x 1000 x 4000 tower frame.
# Keep the openings in the hospital and the shattered cage floors intact.
# (center X, center Y, half-depth, bank width, sill, head)
_TOWER_GLASS = {
    "fusion": (0, 0, 254.5, 569, 1729, 2376),
    "trinity_tower": (95, 53, 417, 324, 1480, 2132),
    "hub": (0, 33, 449.5, 601, 1740, 2023),
    "hospital": (0, 0, 482, 722, 2522, 2910),
    "pad": (0, 0, 428.5, 419, 981, 1742),
    "valenti": (0, 0, 473.5, 580, 3070, 3470),
    "sky": (0, 0, 481, 540, 2257, 2750),
    "hancock": (0, 0, 432, 724, 1805, 2207),
    "works": (0, 0, 498, 853, 339, 806),
    "flutes": (0, 0, 458, 694, 1970, 2889),
    "scaffold": (-14, 0, 428.5, 775, 2114, 2361),
    "hotel": (0, 0, 323.5, 210, 1030, 2210),
    "bank": (0, 0, 488, 686, 829, 1872),
}
# Clear portions of occupied roof decks. No appendage covers a landing pad.
_TOWER_ROOF = {
    "trinity_tower": (162, 116, 4000, 225, 204),
    "hub": (-121, -157, 4000, 201, 174),
    "hospital": (282, 63, 3680, 178, 233),
    "court": (0, 0, 3588, 391, 330),
    "southcourt": (0, 0, 3778, 349, 310),
    "dartmouth": (156, 28, 4000, 259, 152),
    "flutes": (116, -146, 3928, 159, 221),
    "lean": (252, 0, 3742, 177, 223),
    "bank": (0, 89, 4000, 176, 195),
    "sky": (-87, 73, 3714, 236, 254),
    "hotel": (-5, 64, 2961, 162, 260),
    "scaffold": (-229, 35, 2423, 180, 224),
}
_WING = {"cambridge", "wedge", "hub_wing", "valenti_wing"}


def _tower(m, site):
    m.frame(1000., 1000., 4000.)
    k = site["key"]
    k = "bank" if k in _WING else "scaffold" if k == "beam" else k
    if k in _TOWER_GLASS:
        x, y, offset, span, z, top = _TOWER_GLASS[k]
        for side in (-1, 1):
            _bays(m, x, y+side*offset, 0 if side < 0 else 2, span, z, top,
                  2 if k in ("trinity_tower", "hotel") else 3)
    if k in _TOWER_ROOF:
        x, y, z, w, h = _TOWER_ROOF[k]
        _lantern(m, x, y, z, w, h, "Patina" if k != "hub" else "Vermilion")
    if k == "dartmouth":
        for sign in (-1, 1):
            _bays(m, 490.5*sign, 0., 1 if sign > 0 else 3, 580, 1695, 2510, 3)
    elif k == "hospital":
        # Rear-facing clinic emblem. Both strokes penetrate the mint wall.
        m.box("White", 0., 488., 86, 38, 2950, 3340, bottom=True)
        m.box("White", 0., 499., 255, 44, 3089, 3207, bottom=True)
    elif k in ("fusion", "pad"):
        # A pair of capped aviation lights on the apron, clear of the H.
        for sign in (-1, 1):
            _stack(m, sign*339, 156, 3965, 83, 213, "Vermilion")
    elif k == "works":
        for x in (-268, 0, 268):
            m.drum("White", x, -311, 48, 3904, 4009, 6, cap="Steel", bottom=True)
    elif k == "hancock":
        m.profile(0., 0., 7, [(3760, 47, None), (3832, 92, "Patina"),
                              (3908, 75, "White"), (4071, 12, "Vermilion")])
    elif k == "valenti":
        _stack(m, 175, -401, 4000, 104, 198, "Patina")


def _clock_bezels(m):
    # Four broad beveled bezels around the original dials. Keep the hands.
    m.frame(1814, 2038, 4304)
    for ux, uy in _DIRECTIONS:
        def loop(r, depth):
            return [(x*ux+depth*uy, 112+x*uy-depth*ux, 3234+z)
                    for x, z in ((r, 0), (.707*r, .707*r), (0, r),
                                 (-.707*r,.707*r), (-r,0), (-.707*r,-.707*r),
                                 (0,-r), (.707*r,-.707*r))]
        outer, inner = loop(246, 279), loop(196, 312)
        for i in range(8):
            m.face("White", [outer[i-1], outer[i], inner[i], inner[i-1]])


def _civic(m, site):
    k = site["key"]
    if k == "state_house":
        m.frame(3662, 1382, 2442)
        for sign in (-1, 1):
            m.gable("Patina", "White", 1398*sign, 0., 766, 1073, 919, 1130)
            for face in (-1, 1):
                _bays(m, sign*1398, 5+face*564, 0 if face < 0 else 2, 593,
                      218, 743, 3, "White", "Green", pointed=True)
    elif k == "diamond_city":
        m.frame(8834, 9892, 2774)
        for x in (-1130, 810):
            m.frustum("Steel", x, 3044, 162, 198, 2030, 2412, .74)
            m.box("Green", x, 3044, 886, 211, 2373, 2677, "Patina", bottom=True)
            _bays(m, x, 2938.5, 0, 838, 2390, 2662, 3, "Mint", "White")
    elif k in ("old_state", "faneuil", "old_north", "trinity"):
        # Side windows leave clock faces, porticos, and central crosses clear.
        w, d, h, x, y, run, base, peak = {
            "old_state": (960, 2464, 2270, 446.88, 0, 1886, 354, 961),
            "faneuil": (1234, 1810, 1860, 574.427, 0, 1340, 302, 786),
            "old_north": (788, 2177, 2560, 363, 151, 1606, 224, 853),
            "trinity": (1702, 2366, 2353, 404, 284, 721, 1262, 1531),
        }[k]
        m.frame(w, d, h)
        for side in (-1, 1):
            _bays(m, x*side, y, 1 if side > 0 else 3, run, base, peak,
                  3 if k == "trinity" else 4, "White", "Green", pointed=True)
    elif k == "old_corner":
        m.frame(1024, 512, 540)
        for face in (-1, 1):
            _bays(m, 0., 235.5*face, 0 if face < 0 else 2, 883, 285, 403, 4)
        _stack(m, 302, 65, 540, 87, 145)
        m.gable("Patina", "White", -74, 35, 301, 352, 532, 651)
    elif k == "custom_house":
        _clock_bezels(m)
    elif k == "airport":
        m.frame(1846, 1846, 3458)
        m.profile(0., 0., 8, [(2797, 96, None), (2913, 182, "Vermilion"),
                              (2972, 144, "White"), (3056, 37, "Steel")])
        m.drum("Vermilion", 0., 0., 57, 3360, 3477, 6, end=36, cap="White", bottom=True)


_CIVIC = {"state_house", "diamond_city", "old_state", "faneuil", "old_north",
          "trinity", "old_corner", "custom_house", "airport"}


def _rank(lot):
    candidates = []
    for feature in lot.features:
        for mode, site, _ in feature.draw:
            if mode == "high":
                priority = 2
            elif mode == "civic" and site["key"] in _CIVIC:
                priority = 3
            elif mode == "block":
                priority = 1
            else:
                continue
            w, d, h = site["w"], site["d"], site["top"]
            if min(w, d) < 82 or h < 94:
                continue
            # Broad roofs and exposed walls read better than very thin wings.
            area = w*d + .68*(w+d)*min(h, 2.65*min(w, d))
            if site.get("fragment"):
                area *= .85
            candidates.append((priority, area, mode, site))
    return sorted(candidates, key=lambda v: (-v[0], -v[1], v[3].get("seed", 0)))


def append_details(plan, lot, batch):
    """Append pin triangles and return their count. Preserve the drawing datum."""
    ranked = _rank(lot)
    if not ranked:
        return 0
    before, previous = len(batch.rows), batch.base
    try:
        _, area, mode, main = ranked[0]
        batch.base = plan.deck(main["x"], main["y"])
        draft = _Draft(batch, main, True)
        if mode == "civic":
            _civic(draft, main)
        elif mode == "high":
            _tower(draft, main)
        else:
            _block(draft, main, False)
            if len(batch.rows)-before <= 138:
                for _, score, _, other in ranked[1:]:
                    if score < .51*area:
                        break
                    # Do not add two crowns to adjoining wings of one house.
                    if hypot(other["x"]-main["x"], other["y"]-main["y"]) < .55*(
                            max(main["w"], main["d"])+max(other["w"], other["d"])):
                        continue
                    batch.base = plan.deck(other["x"], other["y"])
                    _block(_Draft(batch, other, True), other, True)
                    break
    finally:
        batch.base = previous
    count = len(batch.rows)-before
    if count > 400:
        raise ValueError(f"Too many attachment triangles for {main.get('seed', 0)}")
    return count
