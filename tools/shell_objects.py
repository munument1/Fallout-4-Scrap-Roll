"""Metre-scale Scrap Roll salvage. Z is up and exposed faces look outwards.

Each object is a single HarborTown draw when packed with its neighbours.
Paint, brightwork, recesses and silhouette breaks are sized for distance.
"""
from __future__ import annotations

from functools import lru_cache
import math
import numpy as np

from harbor_materials import TILES


# Small areas of the existing atlas, clear of window frames and rivets.
_SWATCH = {
    "Rubber": ("Ruin", .765, .145, .095, .090),
    "Tint": ("Smoked", .764, .650, .095, .085),
    "Aqua": ("Shoal", .28, .085, .57, .34),
    "Cream": ("Port", .334, .047, .293, .065),
}
_BOTH = (-1, 1)


def _outline(w, h, cut=0., n=0):
    a, b = w*.5, h*.5
    if n:
        return [(a*math.sin(i*math.tau/n), -b*math.cos(i*math.tau/n)) for i in range(n)]
    if cut:
        assert 0 < cut < min(a, b)
        return [(-a+cut, -b), (a-cut, -b), (a, -b+cut), (a, b-cut),
                (a-cut, b), (-a+cut, b), (-a, b-cut), (-a, -b+cut)]
    return [(-a, -b), (a, -b), (a, b), (-a, b)]


def _plane(side, x, y, z, contour, offset=0.):
    """Place a CCW profile in a local frame whose +Z faces out."""
    if side == "F":
        return [(x+u, y-offset, z+v) for u, v in contour]
    if side == "B":
        return [(x-u, y+offset, z+v) for u, v in contour]
    if side == "R":
        return [(x+offset, y+u, z+v) for u, v in contour]
    if side == "L":
        return [(x-offset, y-u, z+v) for u, v in contour]
    if side == "T":
        return [(x+u, y+v, z+offset) for u, v in contour]
    raise ValueError(side)


@lru_cache(maxsize=None)
def _texels(paint, count):
    tile, x, y, w, h = _SWATCH.get(paint, (paint, .09, .09, .82, .82))
    px, py = TILES[tile]
    # Map each convex cap onto one island. Avoid tiny UV wedges on chamfers.
    if count == 4:
        corners = ((0., 1.), (1., 1.), (1., 0.), (0., 0.))
    else:
        corners = [(.5+u, .5-v) for u, v in _outline(1., 1., n=count)]
    return tuple(((px+x+w*u)/8, (py+y+h*v)/4) for u, v in corners)


class _Mesh:
    def __init__(self):
        self.tri = []
        self.tex = []

    def face(self, paint, p):
        uv = _texels(paint, len(p))
        for i in range(2, len(p)):
            self.tri.append((p[0], p[i-1], p[i]))
            self.tex.append((uv[0], uv[i-1], uv[i]))

    def shell(self, paint, a, b, cap=None, *, bottom=True, top=True):
        """Join two matching convex outlines, both CCW along the extrusion."""
        if bottom:
            self.face(paint, a[::-1])
        for i in range(len(a)):
            self.face(paint, (a[i-1], a[i], b[i], b[i-1]))
        if top:
            self.face(cap or paint, b)

    def box(self, paint, x, y, z, w, d, h, cut=0., cap=None, *, bottom=True, top=True):
        q = _outline(w, d, cut)
        self.shell(paint, _plane("T", x, y, z, q), _plane("T", x, y, z+h, q),
                   cap, bottom=bottom, top=top)

    def panel(self, paint, side, x, y, z, w, h, cut=0., n=0):
        self.face(paint, _plane(side, x, y, z, _outline(w, h, cut, n)))

    def tube(self, paint, side, x, y, z, diameter, depth, cap=None, n=8, *, bottom=True):
        q = _outline(diameter, diameter, n=n)
        self.shell(paint, _plane(side, x, y, z, q, -depth/2),
                   _plane(side, x, y, z, q, depth/2), cap, bottom=bottom)

    def beam(self, paint, a, b, width):
        d = np.subtract(b, a)
        d = d/np.linalg.norm(d)
        p = np.cross(d, (1., 0., 0.) if abs(d[0]) < .8 else (0., 1., 0.))
        p *= .5*width/np.linalg.norm(p)
        q = np.cross(d, p)
        ring = np.array((-p-q, p-q, p+q, q-p))
        self.shell(paint, ring+a, ring+b)

    def finish(self, roll=0., pitch=0.):
        xyz = np.asarray(self.tri, dtype=np.float64)
        # Tipped salvage still sits on the tangent plane, including handles.
        for angle, i, j in ((roll, 1, 2), (pitch, 0, 2)):
            if angle:
                c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
                xyz[..., [i, j]] = xyz[..., [i, j]] @ np.array(((c, s), (-s, c)))
        lo = xyz.min((0, 1))
        centre = (lo + xyz.max((0, 1)))/2
        centre[2] = lo[2]
        xyz -= centre
        return xyz, np.asarray(self.tex, dtype=np.float64)


def _handle(m, x, y, z, width, height, paint="Rubber"):
    """A chunky carry handle, open in the middle."""
    for s in _BOTH:
        m.box(paint, x+s*(width-.043)/2, y, z-.012, .043, .058, height)
    m.box(paint, x, y, z+height-.02, width+.012, .066, .046)


def _radio(m):
    m.box("Mint", 0, 0, 0, .48, .174, .29, .036)
    _handle(m, 0, .01, .29, .27, .093)
    m.panel("Rubber", "F", -.082, -.09, .142, .219, .219, n=10)
    m.panel("Gold", "F", -.082, -.093, .142, .133, .133, n=8)
    m.panel("Tint", "F", .118, -.09, .2, .142, .087)
    m.panel("Amber", "F", .118, -.094, .20, .12, .027)
    for x in (.08, .16):
        m.tube("Steel", "F", x, -.10, .088, .073, .049, "White", 6, bottom=False)
    m.beam("Steel", (-.168, 0, .25), (-.34, 0, .536), .034)


def _television(m):
    # Tapered picture tube, enamel bezel and a heavy speaker grille.
    q = _outline(.73, .49, .076)
    m.shell("Wood", _plane("F", 0, .23, .325, _outline(.47, .33, .064)),
            _plane("F", 0, -.21, .325, q), "Amber")
    m.panel("Rubber", "F", -.065, -.214, .332, .535, .404, .057)
    m.panel("Water", "F", -.065, -.218, .332, .474, .342, .061)
    m.panel("Tint", "F", .266, -.214, .24, .106, .169)
    for z in (.4, .49):
        m.panel("White", "F", .266, -.215, z, .077, .077, n=6)
    for s in _BOTH:
        m.box("Rubber", .232*s, -.085, 0, .085, .245, .15)
        m.beam("Steel", (0, -.15, .50), (.286*s, -.15, .84), .034)
    m.panel("Steel", "B", 0, .234, .325, .34, .16)


def _toolbox(m):
    m.box("Vermilion", 0, 0, 0, .637, .304, .216, .036)
    m.box("Tint", 0, 0, .206, .653, .311, .036)
    m.shell("Red", _plane("T", 0, 0, .241, _outline(.637, .302)),
            _plane("T", 0, 0, .33, _outline(.536, .19)), "Vermilion", bottom=False)
    _handle(m, 0, 0, .33, .23, .098)
    for s in _BOTH:
        m.box("White", .192*s, -.157, .158, .068, .042, .113)
        m.panel("Steel", "F", .192*s, -.18, .224, .042, .04)


def _tire(m):
    # A real through-hole and two chamfered shoulders. No black disk shortcut.
    profiles = ((.324, 0.), (.62, 0.), (.716, .058), (.716, .208),
                (.62, .266), (.497, .266), (.324, .266))
    rings = [_plane("T", 0, 0, z, _outline(d, d, n=12)) for d, z in profiles]
    for i, (a, b) in enumerate(zip(rings, rings[1:]+rings[:1])):
        m.shell(("Rubber", "Tint", "Rubber", "Tint", "White", "Rubber", "Rubber")[i],
                a, b, bottom=False, top=False)


def _fan(m):
    m.box("Aqua", 0, 0, 0, .38, .30, .073, .055)
    m.beam("Steel", (0, .07, .06), (0, .097, .442), .09)
    m.tube("Water", "F", 0, .065, .452, .206, .267, "Amber")
    # Open silhouette of three paddle blades, caught inside a two-sided rim.
    for i in range(3):
        a = math.tau*i/3
        ca, sa = math.cos(a), math.sin(a)
        pts = [(x*ca-y*sa, -.083, .452+x*sa+y*ca)
               for x, y in [(.025, -.043), (.211, -.086), (.24, .030), (.167, .091), (.025, .054)]]
        m.face("Mint", pts)
        m.face("Aqua", pts[::-1])
    outer, inner = [_plane("F", 0, -.081, .452, _outline(d, d, n=12)) for d in (.554, .493)]
    m.shell("White", outer, inner, bottom=False, top=False)
    m.shell("Steel", inner, outer, bottom=False, top=False)
    m.beam("Steel", (0, -.07, .188), (0, -.07, .717), .036)
    m.tube("Red", "F", 0, -.085, .452, .132, .061, "Vermilion", n=6, bottom=False)


def _crate(m):
    m.box("Wood", 0, 0, 0, .815, .627, .64)
    for s in _BOTH:
        for t in _BOTH:
            m.box("Sand", s*.382, t*.302, -.009, .094, .088, .676)
        m.beam("Cream", (-.336, s*.319, .05), (.336, s*.319, .59), .086)
        m.box("Rust", s*.24, 0, -.02, .068, .659, .697)
    m.panel("Amber", "T", 0, 0, .644, .267, .20)


def _lamp(m):
    m.tube("Green", "T", 0, .14, .046, .30, .092, "Aqua")
    m.beam("Steel", (0, .14, .062), (0, .265, .42), .058)
    m.beam("Aqua", (0, .265, .42), (0, -.10, .65), .074)
    m.tube("Amber", "R", 0, .265, .42, .14, .108)
    q = _outline(.342, .342, n=10)
    m.shell("Aqua", _plane("T", 0, -.12, .40, q),
            _plane("T", 0, -.12, .635, _outline(.136, .136, n=10)), "Water", bottom=False)
    m.face("White", _plane("T", 0, -.12, .40, q)[::-1])
    m.tube("White", "T", 0, -.12, .401, .116, .12, "White", n=6)


def _generator(m):
    m.box("Tint", 0, 0, 0, .948, .566, .125)
    m.box("Steel", -.17, 0, .09, .386, .479, .442)
    m.tube("Water", "R", .20, 0, .33, .411, .421, "Tint")
    m.tube("Red", "F", -.157, -.24, .298, .317, .105, "Rubber")
    m.panel("White", "F", -.157, -.298, .298, .144, .144, n=8)
    m.box("Amber", 0, 0, .515, .928, .557, .165, .055)
    for x in (-.412, .412):
        m.box("Rust", x, -.26, .107, .071, .066, .436)
    m.panel("Rubber", "T", -.247, 0, .69, .154, .154, n=8)


def _chair(m):
    for x in (-.204, .204):
        for y in (-.181, .181):
            m.beam("Wood", (x*1.18, y*1.21, .02), (x, y, .457), .061)
        m.beam("Rust", (x, .178, .42), (x, .256, .918), .055)
    m.box("Patina", 0, 0, .417, .526, .484, .106, .043, "Mint")
    m.box("Green", 0, .243, .688, .524, .092, .23, .027, "Patina")


def _fuel_can(m):
    m.box("Red", 0, 0, 0, .388, .205, .415, .039)
    m.shell("Vermilion", _plane("T", 0, 0, .413, _outline(.345, .193)),
            _plane("T", .043, 0, .487, _outline(.222, .162)), bottom=False)
    _handle(m, .067, 0, .481, .212, .089)
    m.box("Rubber", -.138, 0, .42, .11, .11, .071)
    for side in (-.11, .11):
        for sign in _BOTH:
            m.beam("Amber", (-.12, side, .207-.113*sign), (.12, side, .207+.113*sign), .039)


def _suitcase(m):
    m.box("Water", 0, 0, 0, .756, .24, .509, .047, "Aqua")
    for x in (-.252, .252):
        m.box("Cream", x, 0, -.012, .061, .267, .534)
        m.box("Gold", x, -.128, .38, .085, .043, .078)
    _handle(m, 0, 0, .509, .239, .089, "Rust")
    m.panel("White", "F", .049, -.124, .212, .215, .125, .024)


def _typewriter(m):
    m.shell("Patina", _plane("T", 0, 0, .015, _outline(.468, .426)),
            _plane("T", 0, .05, .14, _outline(.438, .301)), "Tint")
    m.box("Green", 0, .083, .108, .433, .226, .12, .039)
    m.tube("Rubber", "R", 0, .111, .228, .107, .562, "White", 8)
    m.box("White", 0, .141, .225, .277, .026, .187)
    for i in range(3):
        m.box("Steel", 0, -.165+i*.05, .092+i*.02, .378, .044, .038, cap="White")
    m.panel("Amber", "F", 0, -.036, .202, .19, .043)


def _drum(m):
    m.tube("Red", "T", 0, 0, .446, .561, .876, "Rust", 10)
    for z in (.202, .681):
        m.tube("Amber", "T", 0, 0, z, .602, .077, n=10)
    m.panel("Rubber", "T", .125, 0, .89, .113, .113, n=8)
    m.panel("Steel", "T", -.108, 0, .89, .077, .077, n=6)


def _mower(m):
    m.box("Vermilion", 0, -.114, .102, .494, .72, .119, .114)
    m.box("Rubber", 0, -.104, .206, .357, .373, .243, cap="Amber")
    m.panel("Tint", "T", 0, -.104, .455, .256, .256, n=8)
    for side, x in (("L", -.26), ("R", .26)):
        for y in (-.342, .166):
            m.tube("Rubber", side, x, y, .124, .248, .093, "Steel", 6)
        m.beam("Steel", (x*.65, .132, .182), (x*.88, .671, .83), .042)
    m.box("Green", 0, .671, .811, .536, .062, .062)


def _mixer(m):
    m.box("Vermilion", 0, 0, 0, .242, .462, .071, .063)
    m.box("Red", 0, .145, .059, .143, .14, .331)
    m.box("Vermilion", 0, 0, .338, .193, .472, .123, .062)
    m.box("Steel", 0, -.087, .192, .048, .048, .164)
    m.shell("White", _plane("T", 0, -.086, .065, _outline(.139, .139, n=10)),
            _plane("T", 0, -.086, .243, _outline(.287, .287, n=10)), "Steel")
    m.panel("Amber", "R", .10, .076, .396, .079, .079, n=6)


def _hydrant(m):
    m.tube("Vermilion", "T", 0, 0, .351, .251, .702)
    m.tube("Rust", "T", 0, 0, .055, .371, .11)
    m.tube("Red", "R", 0, 0, .418, .189, .528, "White")
    m.tube("Gold", "F", 0, -.116, .424, .229, .157, "Amber")
    m.tube("White", "T", 0, 0, .655, .323, .074)
    m.shell("Vermilion", _plane("T", 0, 0, .688, _outline(.29, .29, n=8)),
            _plane("T", 0, 0, .826, _outline(.107, .107, n=8)), "Amber", bottom=False)


def _fridge(m):
    m.box("Water", 0, .046, 0, .82, .67, 1.842, .09, "Aqua")
    for z, height, paint in ((.042, 1.137, "Aqua"), (1.204, .599, "White")):
        m.box(paint, 0, -.323, z, .797, .168, height, .055)
        m.box("Steel", -.267, -.414, z+.58*height, .075, .088, .317)
    m.panel("Vermilion", "F", .22, -.413, 1.644, .196, .076)
    m.panel("Rubber", "B", 0, .387, .803, .614, 1.263)
    for x in (-.18, 0, .18):
        m.panel("Steel", "B", x, .394, .803, .057, 1.117)


def _sofa(m):
    m.box("Red", 0, 0, .118, 2.161, .882, .281, .117)
    m.box("Vermilion", 0, .319, .293, 2.151, .31, .601, .105, "Red")
    for s in _BOTH:
        m.box("Red", s*.953, -.077, .176, .318, .781, .478, .092, "Vermilion")
        m.box("Vermilion", s*.397, -.125, .37, .781, .596, .166, .074, bottom=False)
        m.panel("Rust", "F", s*.437, .152, .704, .092, .092, n=6)


def _stove(m):
    m.box("White", 0, 0, 0, 1.231, .718, .921, .044, "Steel")
    m.box("Mint", 0, .281, .872, 1.218, .168, .337)
    m.panel("Rubber", "F", 0, .188, 1.064, .476, .18, .056)
    m.panel("Amber", "F", 0, .182, 1.064, .216, .081)
    m.panel("Water", "F", .158, -.366, .391, .814, .504, .071)
    m.panel("Tint", "F", .158, -.372, .391, .668, .367, .051)
    m.panel("Patina", "F", -.405, -.366, .386, .267, .526)
    m.box("Steel", .158, -.394, .622, .836, .093, .058)
    for x in (-.438, -.147, .147, .438):
        m.panel("Red", "F", x, -.365, .796, .131, .131, n=6)
    for x in (-.325, .325):
        for y in (-.214, .082):
            m.panel("Rubber", "T", x, y, .93, .248, .248, n=8)


def _bench(m):
    for x in (-.745, .745):
        m.box("Green", x, 0, 0, .104, .538, .435)
        m.beam("Green", (x, .18, .282), (x, .318, .946), .087)
        m.box("Patina", x, -.048, .413, .085, .5, .089)
    for y in (-.21, -.018, .174):
        m.box("Wood", 0, y, .472, 1.946, .176, .088, cap="Sand")
    for i in range(2):
        m.box("Wood", 0, .219+i*.041, .583+i*.196, 1.946, .071, .171, cap="Cream")


def _locker(m):
    m.box("Steel", 0, 0, 0, .841, .535, 1.937, cap="Rust")
    for s in _BOTH:
        x = .207*s
        m.box("Aqua" if s < 0 else "Mint", x, -.281, .068, .389, .054, 1.823)
        for z in (.201, .305, 1.656, 1.76):
            m.panel("Tint", "F", x, -.316, z, .259, .049)
        m.box("Rubber", x+.092, -.319, .934, .069, .068, .204)
        m.panel("White", "F", x, -.316, 1.401, .162, .08)
    m.panel("Rust", "B", 0, .275, .34, .721, .129)


def _tub(m):
    # Continuous enamel lip; a sunken inner bowl remains visible from above.
    a = _plane("T", 0, 0, .123, _outline(1.377, .564, .17))
    b = _plane("T", 0, 0, .657, _outline(1.736, .831, .21))
    c = _plane("T", 0, 0, .657, _outline(1.536, .637, .16))
    d = _plane("T", 0, 0, .256, _outline(1.252, .402, .11))
    m.shell("Patina", a, b, top=False)
    m.shell("White", b, c, top=False, bottom=False)
    m.shell("Concrete", c, d, "White", bottom=False)
    m.panel("Tint", "T", .46, 0, .267, .107, .107, n=8)
    for x in (-.55, .55):
        for y in (-.208, .208):
            m.box("Gold", x, y, 0, .11, .11, .187)
    m.box("Steel", .784, 0, .586, .082, .09, .258)
    m.box("Steel", .695, 0, .795, .259, .1, .081)


def _cabinet(m):
    m.box("Rust", 0, 0, 0, 1.211, .475, 1.72)
    m.box("Wood", 0, 0, 1.677, 1.30, .539, .092, .042)
    for s in _BOTH:
        x = s*.281
        m.panel("Water", "F", x, -.246, 1.104, .508, 1.001)
        for z in (.929, 1.277):
            m.panel("Gold", "F", x, -.258, z, .511, .057)
        m.panel("Wood", "F", x, -.246, .311, .511, .434)
        m.box("Amber", s*.094, -.272, .737, .062, .073, .227)
        m.panel("Sand", "F", x, -.255, .355, .199, .054)


def _shelves(m):
    m.box("Rust", 0, .176, 0, 1.344, .082, 1.828)
    for s in _BOTH:
        m.box("Wood", s*.659, 0, -.021, .087, .442, 1.858)
    for i in range(5):
        m.box("Wood", 0, -.01, .446*i, 1.316, .419, .068, cap="Sand")
    for x, z, w, h, paint in ((-.406, .058, .307, .315, "Vermilion"),
                              (.28, .502, .546, .235, "Amber"),
                              (-.212, .947, .483, .362, "Aqua"),
                              (.458, 1.393, .218, .286, "White")):
        m.box(paint, x, -.045, z, w, .287, h)
        m.panel("Tint", "F", x, -.196, z+h*.56, w*.57, .058)


def _jukebox(m):
    def arch(w, h):
        return [(-w/2, 0), (w/2, 0)]+[(w/2*math.cos(i*math.pi/8), h-w/2+w/2*math.sin(i*math.pi/8))
                                       for i in range(9)]
    q = arch(.916, 1.569)
    m.shell("Red", _plane("F", 0, .291, 0, q), _plane("F", 0, -.291, 0, q), "Amber")
    m.face("Vermilion", _plane("F", 0, -.301, .087, arch(.728, 1.39)))
    m.panel("Water", "F", 0, -.313, 1.071, .604, .604, n=12)
    m.panel("White", "F", 0, -.324, 1.071, .33, .33, n=10)
    m.panel("Rubber", "F", 0, -.312, .424, .538, .481, .066)
    for x in (-.126, 0., .126):
        m.panel("Gold", "F", x, -.321, .424, .054, .456)
    m.box("White", 0, -.331, .685, .746, .112, .096)
    m.box("Rust", 0, 0, -.024, .987, .638, .127)


def _console(m):
    m.box("Water", 0, .146, 0, .781, .576, 1.715, cap="Aqua")
    m.box("Vermilion", 0, -.21, 0, .753, .385, .957)
    m.box("Amber", 0, -.261, .912, .833, .498, .137)
    m.box("Rubber", 0, -.164, 1.055, .711, .186, .586)
    m.panel("Aqua", "F", 0, -.269, 1.346, .591, .466, .076)
    m.box("Water", 0, -.064, 1.596, .825, .712, .189)
    m.panel("White", "F", 0, -.429, 1.686, .661, .092)
    m.panel("Tint", "F", 0, -.412, .536, .279, .357)
    m.box("Steel", -.169, -.368, 1.035, .044, .044, .139)
    m.tube("Red", "T", -.169, -.368, 1.18, .112, .088, n=6)
    for x in (.08, .203):
        m.panel("Red", "T", x, -.369, 1.057, .092, .092, n=6)


def _desk(m):
    m.box("Wood", 0, 0, .714, 1.714, .844, .122, .091, "Sand")
    m.box("Rust", 0, .277, .313, 1.446, .081, .419)
    for s in _BOTH:
        x = s*.553
        m.box("Rust", x, .02, 0, .458, .713, .743)
        for i in range(3):
            z = .161+i*.214
            m.box("Patina", x, -.35, z-.092, .416, .054, .186)
            m.panel("White", "F", x, -.383, z, .219, .043)


def _washer(m):
    m.box("Mint", 0, 0, 0, 1.24, .84, 1.117, .052, "White")
    m.panel("Water", "F", 0, -.426, .957, 1.113, .213)
    m.tube("Steel", "F", 0, -.437, .468, .746, .118, "Tint", n=12)
    m.panel("Water", "F", 0, -.503, .468, .56, .56, n=10)
    m.panel("White", "F", .232, -.513, .468, .098, .203, .029)
    m.panel("Amber", "F", -.291, -.432, .956, .384, .131)
    for x in (.197, .397):
        m.tube("White", "F", x, -.449, .956, .162, .099, "Rubber", n=6)
    m.panel("Steel", "B", 0, .43, .473, .872, .683)


def _bed(m):
    m.box("Wood", 0, 0, .123, 2.122, 1.191, .221)
    m.box("White", 0, 0, .312, 1.975, 1.138, .207, .101)
    m.box("Water", .302, 0, .354, 1.357, 1.201, .214, .066, "Aqua")
    m.box("Mint", -.328, 0, .344, .104, 1.223, .241)
    m.box("Cream", -.677, 0, .495, .421, .892, .147, .104)
    for s in _BOTH:
        m.box("Rust", s*1.03, 0, 0, .122, 1.269, .736-.203*s)


def _pump(m):
    m.box("Steel", 0, 0, 0, .832, .728, .183, .125)
    m.box("Red", 0, 0, .152, .728, .585, 1.588, .113)
    m.box("Vermilion", 0, 0, 1.677, .779, .644, .163, .114)
    for s, side in ((-1, "F"), (1, "B")):
        m.panel("White", side, 0, s*.301, 1.264, .489, .563, .07)
        m.panel("Rubber", side, 0, s*.309, 1.305, .417, .226)
        m.panel("Amber", side, 0, s*.319, 1.305, .257, .104)
    m.tube("Gold", "F", 0, 0, 2.003, .481, .143, "White", n=10)
    m.beam("Rubber", (.309, 0, 1.593), (.614, 0, .418), .089)
    m.beam("Rubber", (.614, 0, .418), (.358, 0, .298), .089)


def _vending(m):
    m.box("Red", 0, 0, 0, 1.04, .852, 1.886, .081, "White")
    m.box("Vermilion", 0, -.394, .102, .98, .165, 1.698, .068)
    m.panel("White", "F", 0, -.486, 1.475, .826, .48, .077)
    m.panel("Mint", "F", -.118, -.495, 1.495, .314, .314, n=10)
    m.panel("Rubber", "F", -.08, -.486, .678, .593, .876)
    for i in range(5):
        m.panel(("Aqua", "Amber", "Red")[i%3], "F", -.081, -.497,
                .36+.155*i, .49, .10)
    m.box("Steel", .318, -.514, .63, .147, .088, .504)
    m.panel("Amber", "F", .318, -.566, .94, .123, .123, n=8)
    for x in (-.526, .526):
        m.panel("White", "R" if x > 0 else "L", x, 0, 1.422, .657, .212)


def _table(m):
    m.box("Aqua", 0, 0, .675, 1.619, .912, .112, .168, "White")
    m.box("Steel", 0, 0, .651, 1.58, .88, .061, .144)
    for x in (-.527, .527):
        for y in (-.263, .263):
            m.beam("Water", (x*1.26, y*1.36, 0), (x, y, .693), .085)
        m.beam("Steel", (x*1.18, -.344, .198), (x*1.18, .344, .198), .061)
    m.panel("Mint", "T", 0, 0, .794, 1.302, .626, .125)


# Vehicle noses point along +X. A common eight-sided wheel and the same
# grille spacing on several models give the fleet a consistent scale.
def _wheels(m, x0, x1, width, r):
    for x in (x0, x1):
        for s, side in ((-1, "F"), (1, "B")):
            y = s*(width/2-.034)
            m.tube("Rubber", side, x, y, r, 2*r, .62*r, n=8)
            m.panel("White", side, x, y+s*.338*r, r, r, r, n=6)


def _lights(m, nose, tail, width, z):
    m.panel("Tint", "R", nose+.014, 0, z, .48*width, .274)
    m.panel("Steel", "R", nose+.027, 0, z, .42*width, .061)
    for s in _BOTH:
        y = .326*width*s
        m.panel("White", "R", nose+.021, y, z, .255, .248, n=6)
        m.panel("Vermilion", "L", tail-.019, y, z, .202, .242)
    m.box("Concrete", nose+.018, 0, z-.311, .144, width*.926, .147)


def _cab(m, paint, x, z, w, d, h, taper, offset=0., posts=(), clip=.136):
    """Sloping windshield, dark continuous glazing and inset pale mullions."""
    top_w, top_d = w*taper, d*.855
    lower = _plane("T", x, 0, z, _outline(w, d))
    upper = _plane("T", x+offset, 0, z+h, _outline(top_w, top_d))
    m.shell("Tint", lower, upper, top=False, bottom=False)
    m.box(paint, x+offset, 0, z+h-.024, top_w+.12, top_d+.122, .139, clip)
    for s in _BOTH:
        for u in posts:
            a, b = x+u*w, x+offset+u*top_w
            y, t = s*(d/2+.012), s*(top_d/2+.012)
            p = [(a-.056, y, z), (a+.056, y, z),
                 (b+.056, t, z+h), (b-.056, t, z+h)]
            m.face(paint, p if s < 0 else p[::-1])


def _car(m, length, width, paint, roof, body):
    a = length/2
    wagon, sport = body == 'wagon', body == 'sport'
    belt = .817 if sport else 1.031
    q = _plane("T", 0, 0, .237, _outline(length-.17, width-.181, .198))
    p = _plane("T", 0, 0, belt, _outline(length, width, .17))
    m.shell(paint, q, p)
    if wagon:
        _cab(m, roof, -.134*length, belt, .689*length, width*.928, .638, .834, -.157, (-.2, .156))
    else:
        _cab(m, roof, -.055*length, belt, .587*length, width*.917,
             .412 if sport else .528, .569 if sport else .625, -.105, (.0,))
    _wheels(m, -.312*length, .306*length, width, .303 if sport else .356)
    # Fins and a bright two-tone spear along the shoulder.
    for s in _BOTH:
        y = s*(width*.5-.115)
        p = [(-a+.114, y-.083, belt-.082), (-a+.858, y-.083, belt-.082),
             (-a+.055, y-.083, belt+.227)]
        m.shell(paint, [(x, v+.166, z) for x,v,z in p], p, "Red")
        m.panel("Wood" if wagon else roof, "B" if s > 0 else "F",
                -.028*length, s*(width/2+.003), belt-.164,
                length*.798, .187 if wagon else .092)
    _lights(m, a, -a, width, belt-.218)


def _truck(m, length, paint, mode):
    a, width = length/2, 2.114
    split = a-2.554
    bed = length-2.565
    mid = -a+bed/2
    m.box("Rust", 0, 0, .368, length-.07, 1.871, .39)
    m.box(paint, a-1.277, 0, .695, 2.554, width, .608)
    _cab(m, "White", split+.949, 1.303, 1.803, 1.991, .669, .758, -.103, clip=0.)
    if mode == 'tank':
        ring = _outline(1.796, 1.796, n=10)
        rear = _plane("R", mid, 0, 1.561, ring, -(bed-.112)/2)
        front = _plane("R", mid, 0, 1.561, ring, (bed-.112)/2)
        m.face(paint, rear[::-1])
        m.face("Steel", front)
        for i in range(10):
            tone = paint if i in (3, 8) else "Concrete"
            m.face(tone, (rear[i-1], rear[i], front[i], front[i-1]))
        m.box(paint, mid, 0, 2.399, .542, .696, .214)
    elif mode == 'box':
        m.box("White", mid, 0, .753, bed, 2.222, 1.937, cap="Rust")
        for s in _BOTH:
            m.panel(paint, "B" if s > 0 else "F", mid, s*1.123, 1.768, bed*.932, .525)
        m.panel("Steel", "L", -a-.013, 0, 1.721, 1.933, 1.685)
    elif mode == 'stake':
        m.box("Rust", mid, 0, .712, bed, 2.079, .226)
        m.box("Wood", mid, 0, .925, bed-.097, 1.967, .993, cap="Tint")
        for s in _BOTH:
            side = "B" if s > 0 else "F"
            for z in (1.243, 1.589):
                m.panel("Rust", side, mid, .993*s, z, bed-.104, .065)
            for x in (mid-.415*bed, mid, mid+.415*bed):
                m.panel("Steel", side, x, 1.008*s, 1.422, .131, 1.0)
    else:
        m.box("Wood", mid, 0, .712, bed, 2.079, .226, cap="Rust")
        m.box(paint, -a+.078, 0, .914, .156, 2.079, .434)
        for s in _BOTH:
            m.box(paint, mid+.074, .961*s, .923, bed-.148, .16, .423)
    _wheels(m, -a+1.087, a-.919, width, .442)
    _lights(m, a, -a, width, 1.023)


def _coach(m, length, paint, roof, bus):
    width, belt = (2.408, 1.328) if bus else (2.016, 1.047)
    a = length/2
    m.box(paint, 0, 0, .306, length, width, belt-.306, .251, top=False)
    if bus:
        m.box("Tint", 0, 0, belt, length, width, .941, .251, top=False, bottom=False)
        for s in _BOTH:
            side = "B" if s > 0 else "F"
            for i in range(6):
                m.panel(roof, side, (i-2.5)*(length-.843)/5, s*(width/2+.012),
                        belt+.464, .116, .958)
            m.panel("White", side, 0, s*(width/2+.015), belt-.124, length-.566, .17)
        m.panel(roof, "R", a+.015, 0, belt+.471, .112, .966)
        for x in (-1.861, 1.861):
            m.panel("Steel", "T", x, 0, belt+1.234, 1.202, .947)
        top = belt+.941
    else:
        top = belt+.925
        m.box(roof, 0, 0, belt, length, width, .925, .251, top=False, bottom=False)
        m.panel("Tint", "R", a+.018, 0, belt+.465, 1.489, .723, .085)
        m.panel("Tint", "L", -a-.018, 0, belt+.465, 1.371, .544)
        for s in _BOTH:
            side = "B" if s > 0 else "F"
            m.panel("Tint", side, a-.917, s*(width/2+.01), belt+.484, 1.042, .683)
            m.panel(paint, side, -.768, s*(width/2+.01), belt+.475, 2.458, .307)
        m.box("Steel", -1.089, 0, top+.243, .774, .775, .148, cap="Tint")
    m.shell(roof, _plane("T", 0, 0, top, _outline(length, width, .251)),
            _plane("T", 0, 0, top+.281, _outline(length-.433, width-.422, .215)), bottom=False)
    _wheels(m, -.31*length, .331*length, width, .447 if bus else .374)
    _lights(m, a, -a, width, belt-.392)


def _trailer(m):
    m.box("Aqua", 0, 0, .403, 5.184, 2.153, .942, .269, top=False)
    m.box("White", 0, 0, 1.345, 5.184, 2.153, .914, .269, bottom=False, top=False)
    m.shell("Cream", _plane("T", 0, 0, 2.259, _outline(5.184, 2.153, .269)),
            _plane("T", 0, 0, 2.576, _outline(4.682, 1.658, .34)), bottom=False)
    for s in _BOTH:
        side = "B" if s > 0 else "F"
        m.panel("Tint", side, -.877, 1.09*s, 1.751, 2.075, .612, .102)
        m.panel("White", side, -.877, 1.1*s, 1.751, .094, .658)
        m.panel("Water", side, 1.14, 1.09*s, 1.373, .892, 1.615, .119)
        m.panel("Tint", side, 1.14, 1.1*s, 1.782, .653, .543)
        m.tube("Rubber", side, -.33, 1.034*s, .413, .826, .251)
        m.panel("Steel", side, -.33, 1.173*s, .413, .41, .41, n=8)
        m.beam("Rust", (2.238, .671*s, .564), (3.577, 0, .564), .128)
    m.box("Steel", -1.024, 0, 2.55, .892, .886, .185)


_JUNK = (
    (_radio, -31), (_television, -33), (_toolbox, -17), (_tire, 73),
    (_fan, -34), (_crate, 0), (_lamp, 0), (_generator, -14),
    (_chair, -42), (_fuel_can, -25), (_suitcase, -39), (_typewriter, 0),
    (_drum, 66), (_mower, 0), (_mixer, -22), (_hydrant, -23),
)
_FURNITURE = (
    (_fridge, -78), (_sofa, -18), (_stove, -17), (_bench, -18),
    (_locker, -66), (_tub, 0), (_cabinet, -38), (_shelves, -37),
    (_jukebox, -54), (_console, -62), (_desk, -17), (_washer, -29),
    (_bed, 0), (_pump, -67), (_vending, -48), (_table, 0),
)
_VEHICLES = (
    (_car, 0, 4.86, 1.877, "Red", "White", "sedan"),
    (_truck, 0, 5.278, "Aqua", "pickup"),
    (_coach, 0, 7.757, "Water", "Mint", True),
    (_coach, -76, 5.204, "Vermilion", "White", False),
    (_car, 24, 5.304, 1.936, "Green", "Mint", "wagon"),
    (_car, 0, 4.194, 1.806, "Aqua", "Water", "sport"),
    (_truck, 0, 7.137, "Amber", "tank"),
    (_truck, 21, 6.519, "Green", "box"),
    (_car, 68, 4.703, 1.822, "Amber", "White", "sedan"),
    (_truck, -34, 6.718, "Red", "stake"),
    (_coach, 74, 7.848, "Amber", "White", True),
    (_coach, 0, 5.527, "Water", "Aqua", False),
    (_car, 0, 5.123, 1.919, "Vermilion", "White", "wagon"),
    (_car, -37, 4.478, 1.794, "White", "Red", "sport"),
    (_truck, 82, 7.53, "Vermilion", "tank"),
    (_trailer, 0),
)


def make(kind, seed):
    """Return fresh (XYZ, UV) triangle arrays, XY centered at the bottom."""
    if not isinstance(seed, (int, np.integer)) or not 0 <= seed < 16:
        raise ValueError("shell object seed must be an integer from 0 to 15")
    choices = {"junk": _JUNK, "furniture": _FURNITURE, "vehicles": _VEHICLES}
    if kind not in choices:
        raise ValueError(f"unknown shell object kind {kind!r}")
    draw, roll, *args = choices[kind][seed]
    mesh = _Mesh()
    draw(mesh, *args)
    return mesh.finish(roll)
