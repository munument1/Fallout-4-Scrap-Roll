"""The 3D interludes of the trailer. The ball, its skins and the hat are the mod's own, the junk is the
base game's as film/vanilla.py reads it from an installed game. None of it is kept in this project.
blender -b -P film/toon.py -- <scene> [stills=0.5,1.5] [scale=100] [from=0] [to=end]"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
ASSETS, GAME, OUT = HERE.parent/"build/film/assets", HERE.parent/"build/film/vanilla", HERE.parent/"build/film/toon"
FPS, BEAT = 30, 60/138
COLORS = dict(Orange="FF6A13", Ivory="FFF1D0", Enamel="1FB5A8", Tread="2B2D42", Steel="B9C4D0", Flare="FFD23F", Green="37B24D", Gold="FFC21A", Visor="5BC8FF",
              Concrete="E9DCC9", Asphalt="5D6180", Rose="FF7FA5", Red="F03A47", Pink="FF9EC4", Blue="2F7BFF", White="FFFFFF", Brown="A9683A", Cream="FFE3B3", Glass="FFF6A8", Night="1A1446")
rng = random.Random(7)


def rgb(h): return [((int(h[i:i + 2], 16)/255 + .055)/1.055)**2.4 if int(h[i:i + 2], 16) > 10 else int(h[i:i + 2], 16)/3294.6 for i in (0, 2, 4)] + [1]


def material(name, glow=0., image=None):
    key = f"{name}{glow}{image or ''}"
    if key in bpy.data.materials: return bpy.data.materials[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; c = rgb(COLORS.get(name, "FFFFFF"))
    b.inputs["Base Color"].default_value = c; b.inputs["Roughness"].default_value = .38; b.inputs["Coat Weight"].default_value = .25
    if glow: b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = glow
    if image:
        t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(ASSETS/f"{image}.png"), check_existing=True); m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    if name == "Brass": b.inputs["Metallic"].default_value = .35; b.inputs["Roughness"].default_value = .25; key_ = m.node_tree.nodes.new("ShaderNodeRGB"); key_.outputs[0].default_value = (.95, .55, .12, 1); m.node_tree.links.new(key_.outputs[0], b.inputs["Base Color"])
    return m


def put(o, parent=None):
    if o.name not in bpy.context.scene.collection.objects: bpy.context.scene.collection.objects.link(o)
    o.parent = parent; return o


def empty(parent=None): o = bpy.data.objects.new("e", None); return put(o, parent)


cache = {}


def asset(name, size, parent=None):
    """One of the mod's models, standing on the ground and as tall as asked."""
    if name not in cache:
        d = np.load(ASSETS/f"{name}.npz"); verts, faces, mats, at = [], [], [], 0; names = [k[:-2] for k in d.files if k.endswith("_n")]
        for i, part in enumerate(names):
            verts.append(d[part + "_p"])
            for n in d[part + "_n"]: faces.append(tuple(range(at, at + n))); mats.append(i); at += n
        v = np.concatenate(verts); v[:, 2] -= v[:, 2].min(); v[:, :2] -= (v[:, :2].max(0) + v[:, :2].min(0))/2; v /= v[:, 2].max()
        me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], faces); [me.materials.append(material(p)) for p in names]; me.polygons.foreach_set("material_index", mats); me.update(); cache[name] = me
    o = put(bpy.data.objects.new(name, cache[name]), parent); o.scale = (size,)*3; return o


def skin(picture, cut=False, glass=False):
    """A material of the base game: its colour picture, brightened for the toy-box look."""
    key = f"game {picture} {cut} {glass}"
    if key in bpy.data.materials: return bpy.data.materials[key]
    m = bpy.data.materials.new(key); m.use_nodes = True; t = m.node_tree; b = t.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = .42
    if glass: b.inputs["Base Color"].default_value = (.45, .8, .9, 1); b.inputs["Roughness"].default_value = .08; b.inputs["Alpha"].default_value = .5; m.surface_render_method = "BLENDED"; return m
    i = t.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(str(GAME/picture), check_existing=True); h = t.nodes.new("ShaderNodeHueSaturation"); h.inputs["Saturation"].default_value = 1.3; h.inputs["Value"].default_value = 1.55
    t.links.new(i.outputs[0], h.inputs["Color"]); t.links.new(h.outputs[0], b.inputs["Base Color"])
    if cut: c = t.nodes.new("ShaderNodeMath"); c.operation = "GREATER_THAN"; c.inputs[1].default_value = .45; t.links.new(i.outputs[1], c.inputs[0]); t.links.new(c.outputs[0], b.inputs["Alpha"])
    return m


TURN = dict(bobble=180, bobble2=180, bobble3=180)                                       # degrees that bring a model to face the viewer


def game(name, size, parent=None):
    """A model of the base game as film/vanilla.py reads it, its longest side as long as asked, standing on the ground."""
    if "game " + name not in cache:
        d = np.load(GAME/f"{name}.npz"); info = json.loads(str(d["info"])); n = len(info); at = np.cumsum([0] + [len(d[f"p{i}"]) for i in range(n)])
        p, N, uv = (np.concatenate([d[f"{k}{i}"] for i in range(n)]) for k in "pnu"); f = np.concatenate([d[f"f{i}"] + at[i] for i in range(n)]); a = math.radians(TURN.get(name, 0)); R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        p, N = p@R.T, N@R.T; p[:, 2] -= p[:, 2].min(); p[:, :2] -= (p[:, :2].max(0) + p[:, :2].min(0))/2; p /= (p.max(0) - p.min(0)).max()
        me = bpy.data.meshes.new(name); me.from_pydata(p.tolist(), [], f.tolist()); [me.materials.append(skin(i["picture"], i["cut"], i["glass"])) for i in info]; me.polygons.foreach_set("material_index", np.repeat(np.arange(n), [len(d[f"f{i}"]) for i in range(n)]))
        l = me.uv_layers.new(name="uv"); v = uv[f.ravel()].copy(); v[:, 1] = 1 - v[:, 1]; l.data.foreach_set("uv", v.ravel()); me.polygons.foreach_set("use_smooth", [True]*len(f)); me.normals_split_custom_set_from_vertices((N/np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)).tolist()); cache["game " + name] = me
    o = put(bpy.data.objects.new(name, cache["game " + name]), parent); o.scale = (size,)*3; return o


def mesh(kind, mat, at=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), parent=None, smooth=True, bevel=0., **kw):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(location=(0, 0, 0), **kw); o = bpy.context.object
    o.location, o.scale, o.rotation_euler, o.parent = at, scale, rot, parent; o.data.materials.append(material(mat))
    if bevel: b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 3
    if smooth: o.data.shade_smooth()
    return o


def cyl(mat, at, r, h, parent, r2=None, rot=(0, 0, 0), bevel=.02): return mesh("cone", mat, at, (1, 1, 1), rot, parent, False, bevel, vertices=32, radius1=r, radius2=r if r2 is None else r2, depth=h)
def ball(mat, at, r, parent, squash=(1, 1, 1)): return mesh("uv_sphere", mat, at, [r*s for s in squash], (0, 0, 0), parent, segments=32, ring_count=16)


PROPS = ("bear", "cone", "fan", "flamingo", "toaster", "cola", "globe", "clock", "horse", "typewriter", "tricycle", "toytruck", "bobble", "basketball", "pin", "cart")


def words(text, mat, size, at, parent=None, rot=(math.pi/2, 0, 0), depth=.12, single=False):
    """Fat letters, each an object of its own if single."""
    font = bpy.data.fonts.load("C:/Windows/Fonts/ariblk.ttf", check_existing=True); out, x = [], 0.
    for part in (text if single else [text]):
        c = bpy.data.curves.new("t", "FONT"); c.body, c.font, c.size, c.extrude, c.bevel_depth, c.bevel_resolution, c.align_y = part, font, size, depth*size, .02*size, 3, "CENTER"
        c.align_x = "LEFT" if single else "CENTER"; c.materials.append(material(mat, .3)); o = put(bpy.data.objects.new("t", c), parent); o.rotation_euler = rot; out.append(o)
        if single: bpy.context.view_layer.update(); w = o.dimensions.x if part != " " else size*.35; o["x"] = x + w/2; c.align_x = "CENTER"; x += w + size*.07
    for o in out: o.visible_shadow = False
    for o in out: o.location = Vector(at) + Vector((o["x"] - (x - size*.07)/2, 0, 0)) if single else at
    return out


class Roller:
    """The ball, and whatever is stuck to it."""
    def __init__(b, r, key="Plain"):
        b.r, b.place, b.turn, b.stuck = r, empty(), Quaternion(), []; b.spin = empty(b.place); b.spin.rotation_mode = "QUATERNION"
        b.ball = mesh("uv_sphere", "White", (0, 0, 0), (r,)*3, parent=b.spin, segments=96, ring_count=48); b.skin(key)

    def skin(b, key): b.ball.data.materials[0] = material("Brass" if key == "Brass" else "Skin", image=key)

    def move(b, to):
        to = Vector(to); d = to - b.place.location; flat = Vector((d.x, d.y, 0))
        if flat.length > 1e-5: b.turn = Quaternion(Vector((0, 0, 1)).cross(flat), flat.length/b.r) @ b.turn
        b.place.location = to; b.spin.rotation_quaternion = b.turn

    def stick(b, o, lift=.0):
        """Called in the frame of the touch: from now on the thing turns with the ball."""
        here = Matrix.LocRotScale(b.place.location, b.turn, None); m = here.inverted() @ o.matrix_basis; loc, rot, sca = m.decompose(); n = loc.normalized()
        o.parent = b.spin; o.matrix_basis = Matrix.LocRotScale(n*(b.r*.93 + lift), n.to_track_quat("Z", "Y") @ Quaternion((0, 0, 1), rng.random()*6), sca); b.stuck.append(o)


def stage(sky, ground=None, sun=3.2):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True
    bg = s.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = rgb(sky); bg.inputs[1].default_value = .85
    l = bpy.data.lights.new("sun", "SUN"); l.energy, l.angle = sun, .12; put(bpy.data.objects.new("sun", l)).rotation_euler = (.75, .25, .5)
    if ground: COLORS["Floor"] = ground; mesh("plane", "Floor", (0, 0, 0), size=400).data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9
    c = bpy.data.cameras.new("cam"); s.camera = put(bpy.data.objects.new("cam", c)); return s


def look(eye, at, lens=40, roll=0.):
    c = bpy.context.scene.camera; c.location = eye; q = (Vector(at) - Vector(eye)).to_track_quat("-Z", "Y"); c.rotation_mode = "QUATERNION"; c.rotation_quaternion = q @ Quaternion((0, 0, 1), roll); c.data.lens = lens


def ease(t): t = max(0., min(1., t)); return t*t*(3 - 2*t)
def pop(t): t = max(0., t); return 0. if t == 0 else 1 - math.exp(-9*t)*math.cos(15*t)            # comes up, a little too far, and settles
def hop(t, h=1.): return h*abs(math.sin(math.pi*t/BEAT))
def squash(o, size, k): o.scale = (size*(1 + k*.5), size*(1 + k*.5), size*(1 - k))


def star(mat, r, parent=None, glow=1.5):
    pts = [(r*(1 if i % 2 == 0 else .48)*math.sin(i*math.pi/5), 0, r*(1 if i % 2 == 0 else .48)*math.cos(i*math.pi/5)) for i in range(10)]; n = len(pts)
    v = [(x, -.16*r, z) for x, _, z in pts] + [(x, .16*r, z) for x, _, z in pts]; me = bpy.data.meshes.new("star")
    me.from_pydata(v, [], [tuple(range(n))[::-1], tuple(range(n, 2*n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]); me.materials.append(material(mat, glow)); o = put(bpy.data.objects.new("star", me), parent)
    b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = r*.07, 3; return o


def opening():
    """Stars pop out, the ball crosses the night and leaves the title behind."""
    stage("2A1E78", sun=3.); b = Roller(1.); stars = []
    for i in range(70): o = star(("Flare", "Pink", "Visor", "White")[i % 4], rng.uniform(.1, .34)); o.location = (rng.uniform(-11, 11), rng.uniform(5, 9), rng.uniform(-6, 6)); stars.append((o, rng.randrange(7)*BEAT/2, rng.uniform(-1, 1)))
    title = words("SCRAP ROLL", "Flare", 1.75, (0, 0, .1), single=True)
    for i, o in enumerate(title): o.data.materials[0] = material(("Flare", "Pink", "Visor", "Ivory", "Orange")[i % 5], .3)
    def draw(t):
        look((0, -14, 0), (0, 0, 0), 42)
        x = -9.5 + 19*ease((t - .7)/1.9); b.move((x, -1.6, .3 + .5*hop(t)))
        for o, at, s in stars: o.scale = (pop(t - at) if t > at else 0.,)*3; o.rotation_euler[1] = s*t + .25*math.sin(t*5)
        for i, o in enumerate(title):
            at = next((k/60 for k in range(300) if -9.5 + 19*ease((k/60 - .7)/1.9) > o.location.x + .5), 9); q = pop(t - at) if t > at else 0.
            o.scale = (q,)*3; o.location.z = .1 + (.16*hop(t + i*.05) if t > at + .4 else 0)
    return 4.35, draw


def pusher(size=1.5):
    """Vault Boy hops along behind the ball."""
    o = game("bobble3", size); o.rotation_mode = "XYZ"
    def go(x, y, t, turn=math.pi/2): z = hop(t, .35); squash(o, size, .16*(1 - z/.35) - .05); o.location = (x, y, z); o.rotation_euler = (0, 0, turn)
    return go


def signs(rows):
    """Words above the picture, one after the other: text, colour, from, to."""
    made = [(words(w, c, 1.25, (0, 2.8, 5.1))[0], a, b) for w, c, a, b in rows]
    def show(t, x):
        for o, a, b in made: o.scale = (pop(t - a) if a < t <= b else 0.,)*3; o.location.x = x; o.rotation_euler[1] = .05*math.sin(math.pi*t/BEAT)
    return show


def roll_on(b, things, x, keep=.85, reach=.75):
    """Everything the ball reaches sticks to it."""
    for i, r in enumerate(things):
        o, size, gone = r
        if not gone and o.location.x < x + b.r*reach: o.location.z = .15 + b.r*1.5*((i*7) % 5)/5; o.matrix_basis = Matrix.LocRotScale(o.location, o.rotation_euler, (size*keep,)*3); b.stick(o, -.1); r[2] = True


def parade():
    """A row of junk dances to the beat until the ball comes along."""
    stage("FFD84D", "FFC928"); b = Roller(1.15); row = []; boy = pusher()
    for i in range(18): n = PROPS[i % 16]; size = dict(cart=1.5, horse=1.5, flamingo=1.6, pin=1.2, cola=1.15, basketball=.85, tricycle=1.25).get(n, 1.1); o = game(n, size); o.location = (-7.5 + i*1.3, rng.uniform(-.15, .15), 0); o["turn"] = -.5 if n in ("horse", "toytruck") else 0.; row.append([o, size, False])
    show = signs((("CONES!", "Orange", 0, 2*BEAT), ("FANS!", "Enamel", 2*BEAT, 4*BEAT), ("TEDDY BEARS!", "Brown", 4*BEAT, 6*BEAT), ("TOASTERS!", "Red", 6*BEAT, 99)))
    def draw(t):
        x = -11 + 24*max(0., t - .5)/3.6; b.move((x, 0, b.r)); boy(x - 2., 0, t); cam = -4.2 + 17*ease((t - .3)/4.1); look((cam, -11.5, 3.4), (cam + .6, 0, 2.5), 36); show(t, cam + .6)
        for i, (o, size, gone) in enumerate(row):
            if not gone: k = hop(t + (i % 2)*BEAT/2); squash(o, size, .22*(1 - k) - .08); o.location.z = .45*k; o.rotation_euler = (0, .16*math.sin(math.pi*t/BEAT + i), o["turn"] + .35*math.sin(math.pi*t/BEAT/2 + i))
        roll_on(b, row, x)
    return 4.35, draw


def street():
    """The same ball on the road: cars, carts and cones stick as well. They get smaller on it, as they do in the game."""
    stage("7FD8FF", "9BE15D"); b = Roller(1.15); mesh("plane", "Asphalt", (0, 0, .01), (120, 2.4, 1)); things = []; boy = pusher()
    for i in range(40): mesh("plane", "Ivory", (-24 + i*1.8, 0, .02), (.45, .07, 1))
    for i in range(13):
        n = ("pickup", "cone", "van", "cart", "coupe", "minicar", "cone", "sedan", "flea", "cart", "wagon", "sports", "cone")[i]; size = 1.1 if n == "cone" else 1.4 if n == "cart" else 2.3 if n in ("minicar", "flea") else 3.
        o = game(n, size); o.location = (-6.2 + i*1.95, rng.uniform(-.5, .5), 0); o.rotation_euler[2] = rng.uniform(-.25, .25) + (math.pi*(i % 2)); things.append([o, size, False])
    for i in range(70): ball("Green", (rng.uniform(-30, 45), rng.uniform(7, 30), 0), rng.uniform(.6, 1.9), None, (1, 1, .8))
    for i in range(9): o = game("streetlamp", 4.6); o.location = (-18 + i*5.2, 3.1, 0); o.rotation_euler[2] = math.pi
    show = signs((("SHOPPING CARTS!", "Red", 0, 3*BEAT), ("EVEN CARS!", "Red", 3*BEAT, 99)))
    def draw(t):
        x = -10 + 21*t/4.35; b.move((x, 0, b.r + .1*hop(t))); boy(x - 2.1, 0, t); look((x + 4.6 - 4*ease(t/4.35), -12, 2.3), (x + 1.6, 0, 2.6), 33, .04*math.sin(t*1.4)); show(t, x + 1.6)
        for i, (o, size, gone) in enumerate(things):
            if not gone: squash(o, size, .09*math.sin(2*math.pi*t/BEAT + i))
        roll_on(b, things, x, .5, 1.3)
    return 4.35, draw


SKIN_SKY = ("FF8A3D", "4FC3F7", "FF8FA3", "B08D57", "3DDBB8", "5B4BD6")


def wardrobe():
    """A new skin on every second beat, with the hat on top."""
    s = stage("FF8A3D", "FF8A3D"); b = Roller(1.6); hat = asset("Helmet", 1.25); keys = ("Plain", "Beach", "Melon", "Brass", "Atomic", "Night"); names = ("SAFETY ORANGE", "BEACH BALL", "WATERMELON", "BRASS", "ATOMIC", "NIGHT SKY")
    signs = [words(n, "White", 1.15, (0, 2.6, 5.75))[0] for n in names]; dots = [ball("White", (0, 0, 0), .11, None) for _ in range(24)]; floor = material("Floor").node_tree.nodes["Principled BSDF"].inputs["Base Color"]; bg = s.world.node_tree.nodes["Background"].inputs[0]
    def draw(t):
        i = min(5, int(t/(2*BEAT))); q = t - i*2*BEAT; k = 1 - math.exp(-10*q)*math.cos(20*q); b.skin(keys[i]); floor.default_value = bg.default_value = rgb(SKIN_SKY[i])
        b.turn = Quaternion((0, 0, 1), t*1.3 + i*1.1) @ Quaternion((0, 1, 0), .25); b.spin.rotation_quaternion = b.turn; z = b.r*k; b.place.location = (0, 0, z); b.place.scale = (2 - k, 2 - k, k)
        jump = .75*math.sin(min(1, q/(1.1*BEAT))*math.pi); hat.location = (0, 0, z + b.r*k - .28 + jump); hat.rotation_euler = (.1*math.sin(t*4), .12*math.sin(t*5), i*math.pi/3*0 + 6.28*ease(q/(1.1*BEAT)))
        for j, o in enumerate(signs): o.scale = (pop(q) if i == j else 0.,)*3
        for j, o in enumerate(dots): a = j*math.tau/24; r = 1.5 + 5*(1 - math.exp(-5*q)); o.location = (r*math.cos(a), .9, 1.7 + r*math.sin(a)); o.scale = (.11*max(0, 1 - q/(1.5*BEAT)),)*3
        look((0, -12.4, 2.9), (0, 0, 2.95), 38)
    return 12*BEAT, draw


def ending():
    """The ball rolls up to the viewer, everybody jumps, the title stands."""
    stage("FF6FA0", "FF6FA0"); b = Roller(1.5); hat = asset("Helmet", 1.15); crowd = []
    for i in range(34): n = PROPS[i % 15]; o = game(n, 1.); v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()*1.4; o.matrix_basis = Matrix.LocRotScale(v, None, (.95 if n in ("horse", "flamingo") else .75,)*3); b.stick(o, -.08)
    for i in range(20):
        n = ("bobble", "horse", "bear", "bobble2", "flamingo", "machine", "bobble3", "eyebot", "fan", "cone")[i % 10]; size = dict(machine=2.3, horse=1.8, flamingo=1.9, eyebot=1.3).get(n, 1.5); o = game(n, size); side = -1 if i % 2 else 1; o.location = (side*(2.9 + (i//2)*.72), 1.5 + (i//2 % 2)*1.5, 0); crowd.append((o, size, 1.2 if n == "eyebot" else 0.))
    title = words("SCRAP ROLL", "Flare", 1.55, (0, 1.2, 6.15), single=True); low = words("COLLECTOR  ·  FALLOUT 4", "White", .62, (0, 1., 5.))[0]
    for i, o in enumerate(title): o.data.materials[0] = material(("Flare", "White", "Visor", "Ivory", "Orange")[i % 5], .3)
    b.place.location = (0, 26, b.r)
    def draw(t):
        y = 26*(1 - ease(t/2.3))**1.3; b.move((0, y, b.r + .5*max(0, math.sin((t - 2.3)*7))*math.exp(-3*max(0, t - 2.3)))); down = ease((t - 2.4)/.45)
        hat.scale = (1.15 if t > 2.35 else 0.,)*3; hat.location = (0, y, b.place.location.z + b.r*.96 + 6*(1 - down)**2)
        for i, (o, size, up) in enumerate(crowd): k = hop(t + (i % 2)*BEAT/2); squash(o, size, .2*(1 - k) - .06); o.location.z = up + .5*k; o.rotation_euler[2] = .3*math.sin(math.pi*t/BEAT + i)
        for i, o in enumerate(title): at = 2.6 + i*.06; o.scale = (pop(t - at) if t > at else 0.,)*3
        low.scale = (pop(t - 3.5) if t > 3.5 else 0.,)*3; look((0, -13.5, 2.9), (0, 0, 3.3), 36)
    return 6.6, draw


def shelf():
    """Not in the film: every model of the game that was read, to look them over."""
    stage("8FD3FF", "FFE08A"); names = sorted(p.stem for p in GAME.glob("*.npz"))
    for i, n in enumerate(names): o = game(n, 1.5); o.location = ((i % 9 - 4)*2., 6 - i//9*2.6, 0); words(n, "Tread", .28, (o.location.x, o.location.y - 1.05, .15))
    return 1, lambda t: look((0, -11, 11), (0, .6, .4), 38)


SCENES = dict(shelf=shelf, opening=opening, parade=parade, street=street, wardrobe=wardrobe, ending=ending)

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]; name = args[0]; opt = dict(a.split("=") for a in args[1:]); length, draw = SCENES[name](); s = bpy.context.scene; r = s.render
    r.engine = "BLENDER_EEVEE_NEXT"; s.eevee.taa_render_samples = int(opt.get("samples", 32)); r.resolution_x, r.resolution_y, r.resolution_percentage, r.fps = 1920, 1080, int(opt.get("scale", 100)), FPS
    s.view_settings.view_transform = "Standard"; s.eevee.use_raytracing = False; r.image_settings.file_format = "PNG"; r.image_settings.compression = 20; (OUT/name).mkdir(parents=True, exist_ok=True)
    wanted = {round(float(v)*FPS) for v in opt["stills"].split(",")} if "stills" in opt else None
    for f in range(round(length*FPS)):                 # every frame is played, as the ball has to roll there
        draw(f/FPS)
        if (wanted is None and int(opt.get("from", 0)) <= f < int(opt.get("to", 1 << 30))) or (wanted and f in wanted): r.filepath = str(OUT/name/f"{f:04d}.png"); bpy.ops.render.render(write_still=True)
    print("TOON", name, round(length*FPS), "frames")
