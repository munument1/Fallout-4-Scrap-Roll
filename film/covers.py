"""The pictures of the ten songs and of the whole album, in the toy-box look of film/toon.py.
blender -b -P film/covers.py -- [name ...] [scale=100]     names as in collector/songs.py, and Album"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import toon as T
from mathutils import Matrix, Quaternion, Vector

OUT = T.HERE.parent/"build/film/covers"
rng = T.rng


def thing(n, size, x, y=0., z=0., turn=0., tilt=0.):
    o = T.game(n, size); o.location = (x, y, z); o.rotation_euler = (0, tilt, turn); return o


def hero(key="Plain", r=1.5, at=(0, 0), spin=(.35, .2, .9), junk=0, hat=True, z=0.):
    """The ball with the hat on it, and some junk stuck to it if wanted."""
    b = T.Roller(r, key); b.place.location = (*at, r + z)
    for i in range(junk): n = T.PROPS[i % 15]; o = T.game(n, 1.); v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()*r; o.matrix_basis = Matrix.LocRotScale(b.place.location + v, None, (.9 if n in ("horse", "flamingo") else .72,)*3); b.stick(o, -.08)
    b.spin.rotation_quaternion = Quaternion((1, 0, 0), spin[0]) @ Quaternion((0, 1, 0), spin[1]) @ Quaternion((0, 0, 1), spin[2])
    if hat: h = T.asset("Helmet", 1.15*r/1.5); h.location = (*at, z + 2*r - .12); h.rotation_euler = (.05, .1, .12)
    return b


def free(make):
    """A place that is not behind the words."""
    while True:
        x, y, z = make(); k = 13.5/(13.5 + y)
        if abs(x*k) > 5.7 or 3.1 + (z - 3.1)*k < 4.35: return x, y, z


def confetti(n, colours, box=(9, 6, 7.5), low=2.6):
    for i in range(n): o = T.star(colours[i % len(colours)], rng.uniform(.1, .24), glow=.5); o.location = free(lambda: (rng.uniform(-box[0], box[0]), rng.uniform(1.5, box[1]), rng.uniform(low, box[2]))); o.rotation_euler = (rng.random(), rng.random()*6, 0)


def cap(x, y, z, r=.42, tilt=0., turn=0.):
    o = T.cyl("Gold", (x, y, z), r, .12, None, r2=r*.86, rot=(tilt, turn, 0)); T.star("Red", r*.55, o, 0).matrix_basis = Matrix.Translation((0, 0, .07)) @ Matrix.Rotation(math.pi/2, 4, "X"); return o


def BigRoll():
    T.stage("FF8A3D", "FF8A3D"); hero(junk=34)
    for i in range(14): n = ("bobble", "horse", "bear", "flamingo", "fan", "bobble3", "cone")[i % 7]; s = -1 if i % 2 else 1; thing(n, {"horse": 1.8, "flamingo": 1.9}.get(n, 1.5), s*(2.9 + (i//2)*.8), .6 + (i//2 % 2)*1.3, .35*(i//2 % 2), -s*.25)


def Rollout():
    T.stage("6FD3FF", "8EDB57"); T.mesh("plane", "Asphalt", (0, 0, .01), (60, 2.9, 1)); hero(at=(-.4, 0), junk=10)
    for i in range(14): T.mesh("plane", "Ivory", (-13 + i*2, -1.2, .02), (.5, .07, 1))
    thing("sports", 4., 4.6, .2, 0, .25); thing("coupe", 4., -5., .5, 0, math.pi - .2); thing("cone", 1.1, 2., -1.7); thing("cone", 1.1, -2.4, -1.7); thing("cart", 1.6, 7.2, -1., 0, .6); thing("cone", 1.1, -7.2, -1.6)
    for i in range(26): T.ball("Green", (rng.uniform(-18, 18), rng.uniform(7, 16), 0), rng.uniform(.7, 1.8), None, (1, 1, .8))


def ScrapSamba():
    T.stage("19B36B", "FFD23F"); hero("Plain", spin=(.1, .4, .2), junk=12); confetti(46, ("Flare", "Pink", "White", "Orange"))
    for i, (n, s) in enumerate((("cola", 1.5), ("toaster", 1.3), ("pin", 1.4), ("basketball", 1.), ("fan", 1.5), ("cola", 1.5), ("clock", 1.2), ("pin", 1.4), ("globe", 1.4), ("cola", 1.5))): side = -1 if i < 5 else 1; k = i % 5; thing(n, s, side*(2.7 + k*1.15), .3, .9*abs(math.sin(k*1.3 + i)), side*.3, side*.22*(1 if k % 2 else -1))


def CapParade():
    T.stage("E8333F", "FFB3A7"); hero("Plain", spin=(.2, .1, 1.9), junk=8)
    for i in range(10): s = -1 if i % 2 else 1; thing(("bobble", "bobble2", "bobble3")[i % 3], 1.9, s*(2.8 + (i//2)*1.15), .2 + .25*(i//2), .45*((i//2) % 2), -s*.35)
    for i in range(46): cap(*free(lambda: (rng.uniform(-10, 10), rng.uniform(2., 6), rng.uniform(2.2, 7.8))), rng.uniform(.22, .44), rng.uniform(.6, 2.2), rng.uniform(-.8, .8))


def CapSwing():
    T.stage("46247D", "6B35B5"); hero("Brass"); confetti(30, ("Flare", "Visor", "Pink"))
    for i, h in enumerate((5, 9, 3, 7, 4)):
        for s in (-1, 1): [cap(s*(2.7 + i*1.05) + .07*math.sin(j*2.1 + i), .5, .07 + j*.13, .48) for j in range(h)]
    thing("machine", 2.7, -7.6, 1.6, 0, .35); thing("machine", 2.7, 7.6, 1.6, 0, -.35); thing("typewriter", 1.3, 3.2, -1.4, 0, .4); thing("clock", 1.1, -3.1, -1.4, 0, -.2)


def HarborHop():
    T.stage("7FE0FF", "FFE3A3"); T.mesh("plane", "Enamel", (0, 26, .02), (120, 20, 1)); T.mesh("plane", "White", (0, 5.9, .03), (120, .22, 1)); hero("Beach", spin=(.5, .5, .4)); T.ball("Flare", (-20, 30, 12), 2.8, None)
    for i in range(8): s = -1 if i % 2 else 1; thing("flamingo", 2. + .25*(i % 3), s*(2.8 + (i//2)*1.35), .3 + (i % 3)*.7, 0, -s*.5)
    thing("cola", 1.3, 2.3, -1.7, 0, 0, .1); thing("basketball", .9, -2.4, -1.6); thing("bear", 1.2, -4.2, -1.3, 0, .3); thing("cooler" if (T.GAME/"cooler.npz").exists() else "toytruck", 1.2, 4.4, -1.3, 0, -.3)


def SundayJunk():
    T.stage("BFEFFF", "8BDC6A"); hero("Melon", spin=(.2, .5, .5))
    for i in range(24): T.ball("Green", (rng.uniform(-18, 18), rng.uniform(6, 14), 0), rng.uniform(.8, 2.1), None, (1, 1, .8))
    for i in range(7): T.ball("White", ((-15, -11.5, -12.5, 11, 14.5, 12.5, -7.)[i], 12, (8.6, 6.3, 10.4, 7.2, 9.3, 10.9, 4.6)[i]), (1.2, .9, .8, 1.1, 1.2, .8, .8)[i], None, (1.7, 1, .7))
    for n, s, x, y, a in (("bear", 1.7, -2.9, .2, .35), ("tricycle", 1.9, 3.2, .2, -.5), ("horse", 2., -5., .8, .5), ("toytruck", 1.5, 5.3, .1, .4), ("fan", 1.6, -6.9, .3, .4), ("bobble2", 1.8, 7.1, .6, -.3), ("typewriter", 1.2, 2.5, -1.6, .2), ("globe", 1.2, -2.3, -1.6, 0)): thing(n, s, x, y, 0, a)


def OrbitSoda():
    T.stage("1B1464"); hero("Night", r=1.4, spin=(.3, .2, 2.2), z=.75); confetti(80, ("Flare", "White", "Visor", "Pink"), (11, 9, 8), -3)
    for i in range(16):
        a = i*math.tau/16 + .2; n = ("cola", "eyebot", "cola", "globe", "cola", "toaster", "cola", "basketball")[i % 8]; s = 1.35 if n == "cola" else 1.1; x, y = 5.6*math.cos(a), 2.6*math.sin(a); thing(n, s, x, y, 2. + .5*math.sin(a + .5) + .22*x*.5, a*2, .5)
    for i in range(72): a = i*math.tau/72; T.ball("Visor", (5.6*math.cos(a), 2.6*math.sin(a), 2.55 + .5*math.sin(a + .5) + .11*5.6*math.cos(a)), .045, None)


def JunkWaltz():
    T.stage("FFB7D5", "FF8FBF"); hero("Atomic", spin=(.2, .3, .4))
    for i in range(12):
        a = i*math.tau/12 + .26; x, y = 5.4*math.cos(a), 1.2 + 2.9*math.sin(a)
        if abs(x) < 2.1 and y < 0: continue
        up = .35 + .35*math.sin(i*2.1); thing("horse", 2.1, x, y, up, a + math.pi/2 + (math.pi if math.sin(a) < 0 else 0)*0); T.cyl("Gold", (x, y, 2.4), .05, 4.8, None, bevel=.01)
    confetti(26, ("White", "Flare", "Visor"), (9.5, 7, 7.5), 4.6)


def StarMarch():
    T.stage("2A1E78", "4331B5"); hero("Plain", spin=(.2, .1, .9), junk=16); confetti(60, ("Flare", "White", "Pink"), (10, 8, 7.6), 2.5)
    for i, c in enumerate(("Red", "Orange", "Flare", "Green", "Visor", "Rose")): T.mesh("torus", c, (0, 4.5, 0), rot=(math.pi/2, 0, 0), major_radius=5.3 - i*.4, minor_radius=.21, major_segments=96, minor_segments=12)
    for i in range(10): s = -1 if i % 2 else 1; k = i//2; thing("eyebot" if k % 2 else "bobble", 1.4 if k % 2 else 1.9, s*(2.9 + k*1.2), .2, 1.3 if k % 2 else 0, -s*.3)


def Album():
    T.stage("FF6FA0", "FF6FA0"); hero(r=1.45, junk=30)
    for i, (k, x, y, r) in enumerate((("Beach", -3.4, 1., 1.05), ("Melon", 3.4, 1., 1.05), ("Atomic", -6.1, 1.7, 1.05), ("Night", 6.1, 1.7, 1.05), ("Brass", -8.9, 2.6, 1.05), ("Plain", 8.9, 2.6, 1.05))): hero(k, r, (x, y), (.3, .4, i*1.3), 0, True)
    for i in range(8): s = -1 if i % 2 else 1; thing(("bear", "cone", "bobble3", "flamingo", "horse", "cola", "fan", "bobble")[i], 1.15, s*(2.1 + (i//2)*1.75), -1.9, 0, -s*.3)
    confetti(40, ("White", "Flare", "Visor"), (11, 7, 7.5), 3.9)


#        words, colours of the letters
SONGS = dict(BigRoll=("BIG ROLL", ("White", "Flare")), Rollout=("ROLLOUT", ("Orange", "White")), ScrapSamba=("SCRAP SAMBA", ("Flare", "White")), CapParade=("CAP PARADE", ("Flare", "White")), CapSwing=("CAP SWING", ("Gold", "Pink")),
             HarborHop=("HARBOR HOP", ("Orange", "White")), SundayJunk=("SUNDAY JUNK", ("Rose", "White")), OrbitSoda=("ORBIT SODA", ("Visor", "Flare")), JunkWaltz=("JUNK WALTZ", ("White", "Rose")), StarMarch=("STAR MARCH", ("Flare", "Visor")), Album=("SCRAP ROLL", ("Flare", "White", "Visor", "Ivory", "Orange")))

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; opt = dict(a.split("=") for a in args if "=" in a); OUT.mkdir(parents=True, exist_ok=True)
    for name in [a for a in args if "=" not in a] or list(SONGS):
        T.cache.clear(); rng.seed(name); globals()[name](); text, colours = SONGS[name]; s = bpy.context.scene; r = s.render
        letters = T.words(text, "Flare", 1.5, (0, 1.2, 6.15), single=True); [o.data.materials.__setitem__(0, T.material(colours[i % len(colours)], .3)) for i, o in enumerate(letters)]
        for i, o in enumerate(letters): o.location.z += .12*(-1)**i; o.rotation_euler[1] = .05*(-1)**i
        T.words("SCRAP ROLL  ·  ORIGINAL MUSIC" if name != "Album" else "ORIGINAL MUSIC  ·  10 SONGS", "White", .5, (0, 1., 5.02)); T.look((0, -13.5, 2.9), (0, 0, 3.3), 36)
        r.engine = "BLENDER_EEVEE_NEXT"; s.eevee.taa_render_samples = 64; r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, int(opt.get("scale", 100)); s.view_settings.view_transform = "Standard"; s.eevee.use_raytracing = False
        r.image_settings.file_format = "PNG"; r.filepath = str(OUT/f"{name}.png"); bpy.ops.render.render(write_still=True); print("COVER", name)
