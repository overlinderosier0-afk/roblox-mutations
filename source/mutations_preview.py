# Rejoue les poses de Mutations.client.luau (memes donnees, memes formules) sur les .blend et fait les rendus.
# blender -b --factory-startup --python mutations_preview.py -- <dossier_rendus> [Araignee|Laser|Lianes ...]
# Enregistre aussi le corps final dans la collection "Apercu" de chaque .blend.
import bpy, math, os, random, re, sys
from mathutils import Matrix, Vector

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(SRC)
sys.path.insert(0, SRC)
from mutlib import material
WANTED = []  # importe par animations.py : seulement les poses
if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    RENDERS, WANTED = args[0], args[1:] or ["Araignee", "Laser", "Lianes"]
    os.makedirs(RENDERS, exist_ok=True)

lua = open(os.path.join(OUT, "src", "client", "Mutations.client.luau"), encoding="utf-8").read()
THIGH, SHIN = map(float, re.search(r"THIGH, SHIN = ([\d.]+), ([\d.]+)", lua).groups())
LEGS = [([float(x) for x in h.split(",")], [float(x) for x in o.split(",")], float(s), float(g)) for h, o, s, g in re.findall(
    r"hip = Vector3\.new\(([^)]*)\), home = Vector3\.new\(([^)]*)\), start = ([\d.]+), grow = ([\d.]+)", lua)]
assert len(LEGS) == 4
C = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Blender <-> Roblox, sa propre inverse
V, UP = Vector, Vector((0, 1, 0))
T = lambda *v: Matrix.Translation(V(v))
R = lambda deg, ax: Matrix.Rotation(math.radians(deg), 4, ax)
S = lambda *v: Matrix.Diagonal((*v, 1))
ramp = lambda t, a, b: min(max((t - a) / (b - a), 0), 1)


def ease(t, a, b):  # TweenService Back Out
    x = ramp(t, a, b) - 1
    return x * x * (2.70158 * x + 1.70158) + 1


def look_at(a, b, up=UP):  # CFrame.lookAt
    z = (a - b).normalized()
    x = up.cross(z)
    x = x.normalized() if x.length > 1e-5 else V((1, 0, 0))
    y = z.cross(x)
    return Matrix(((x.x, y.x, z.x, a.x), (x.y, y.y, z.y, a.y), (x.z, y.z, z.z, a.z), (0, 0, 0, 1)))


def stamp_cf(p, normal, yaw):
    return look_at(p, p + normal, V((0, 0, 1))) @ R(-90, "X") @ R(yaw, "Y")


def studio(ground):
    """Sol, ciel et soleils ; renvoie les objets crees."""
    s = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=300)
    bpy.context.object.data.materials.append(ground)
    extra = [bpy.context.object]
    s.render.engine, s.view_settings.view_transform = "BLENDER_EEVEE", "Standard"
    s.world = s.world or bpy.data.worlds.new("W")
    s.world.use_nodes = True
    bg = next((n for n in s.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is None:
        bg = s.world.node_tree.nodes.new("ShaderNodeBackground")
        out = s.world.node_tree.nodes.new("ShaderNodeOutputWorld")
        s.world.node_tree.links.new(bg.outputs[0], out.inputs[0])
    bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (.35, .42, .55, 1), .7
    for rot, e in (((50, 10, 150), 2.6), ((55, 0, -30), 1.6)):
        l = bpy.data.lights.new("Soleil", "SUN")
        l.energy = e
        o = bpy.data.objects.new("Soleil", l)
        o.rotation_euler = [math.radians(a) for a in rot]
        s.collection.objects.link(o)
        extra.append(o)
    return extra


class Stage:
    def __init__(self, title):
        bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, title, f"{title}_Mutation.blend"))
        self.title = title
        old = bpy.data.collections.get("Apercu")
        if old:
            for o in list(old.objects):
                bpy.data.objects.remove(o)
            bpy.data.collections.remove(old)
        self.pieces = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH"}
        for o in self.pieces.values():
            o.hide_render = True
        self.col = bpy.data.collections.new("Apercu")
        bpy.context.scene.collection.children.link(self.col)
        self.suit, self.skin = material("Costume", color=(.035, .042, .04), rough=.8), material("PeauTete", color=(.8, .52, .31), rough=.8)
        self.ground, self.wall = material("Sol gris", color=(.16, .17, .19), rough=.8), material("Mur", color=(.10, .12, .15), rough=.8)

    def clear(self):
        for o in list(self.col.objects):
            bpy.data.objects.remove(o)

    def show(self, name, cf, scale):
        if min(scale) < .02:
            return
        o = bpy.data.objects.new(name + "_pose", self.pieces[name].data)
        self.col.objects.link(o)
        o.matrix_world = C @ cf @ S(*scale) @ C  # maillage en axes Blender, pose en axes Roblox

    def prim(self, kind, cf, size, mat):
        (bpy.ops.mesh.primitive_cube_add if kind == "cube" else bpy.ops.mesh.primitive_cylinder_add)()
        o = bpy.context.object
        for c in list(o.users_collection):
            c.objects.unlink(o)
        self.col.objects.link(o)
        o.matrix_world = C @ cf @ S(size[0] / 2, size[1] / 2, size[2] / 2) @ C
        o.data.materials.append(mat)
        if kind != "cube":
            for p in o.data.polygons:
                p.use_smooth = len(p.vertices) == 4

    def avatar(self, torso, right=None, left=None, neck=None, hide=()):
        """R6 : renvoie les CFrame (tete, bras droit, bras gauche, jambes)."""
        i = Matrix()
        head = torso @ T(0, 1, 0) @ (neck or i) @ T(0, .5, 0)
        ra = torso @ T(1, .5, 0) @ (right or i) @ T(.5, -.5, 0)
        la = torso @ T(-1, .5, 0) @ (left or i) @ T(-.5, -.5, 0)
        rl, ll = torso @ T(.5, -2, 0), torso @ T(-.5, -2, 0)
        self.prim("cube", torso, (2, 2, 1), self.suit)
        self.prim("cyl", head, (1.2, 1.2, 1.2), self.skin)
        for name, cf in (("ra", ra), ("la", la), ("rl", rl), ("ll", ll)):
            if name not in hide:
                self.prim("cube", cf, (.98, 1.98, .98), self.suit)
        return head, ra, la, rl, ll

    def shot(self, name, pos, target, lens=35, res=(900, 700)):
        """Camera et cible en coordonnees Roblox."""
        s = bpy.context.scene
        extra = studio(self.ground)
        cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        s.collection.objects.link(cam)
        extra.append(cam)
        a, b = C @ V(pos), C @ V(target)
        cam.location, cam.data.lens, s.camera = a, lens, cam
        cam.rotation_euler = (b - a).to_track_quat("-Z", "Y").to_euler()
        s.render.resolution_x, s.render.resolution_y = res
        s.render.filepath = os.path.join(RENDERS, f"{self.title}_{name}.png")
        bpy.ops.render.render(write_still=True)
        for o in extra:
            bpy.data.objects.remove(o)

    def save(self):
        for o in self.pieces.values():
            o.hide_render = False
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)


def spider(st, t, feet=None, torso=None):
    st.clear()
    lift = ramp(t, 4.8, 5.6)
    torso = torso or T(0, 3 + 2 * lift, 0)
    hide = [n for n, leg in zip(("ra", "la", "rl", "ll"), LEGS) if t >= leg[2]]
    st.avatar(torso, hide=hide)
    for i, (hip, home, start, grow) in enumerate(LEGS):
        if t < start:
            continue
        thigh, shin = ease(t, start, start + grow), ease(t, start + grow, start + 2 * grow)
        hip = torso @ V((hip[0] * 2, hip[1] * 2, hip[2]))
        foot = V((home[0], 0, home[2])) * (1 + .2 * (1 - lift)) + V((feet or [(0, 0, 0)] * 4)[i])
        delta = foot - hip
        dist, d = min(max(delta.length, 1), THIGH + SHIN - .05), delta.normalized()
        along = (THIGH ** 2 - SHIN ** 2 + dist ** 2) / (2 * dist)
        height = math.sqrt(max(THIGH ** 2 - along ** 2, 0))
        drop = (foot.y + .6 - hip.y - d.y * along) / max(height * math.sqrt(max(1 - d.y ** 2, 0)), 1e-3)
        twist = min(math.pi * (1 - lift), math.acos(min(max(drop, -1), 1)))
        normal = Matrix.Rotation(twist, 3, d) @ d.cross(UP).normalized()
        knee = hip + d * along + normal.cross(d) * height
        assert abs((knee - hip).length - THIGH) < 1e-4 and abs((hip + d * dist - knee).length - SHIN) < 1e-4
        cf, sc = look_at(hip, knee, normal), (min(1, thigh * 1.5), min(1, thigh * 1.5), thigh)
        st.show("Cuisse", cf, sc)
        st.show("CuisseChair", cf, sc)
        k = hip.lerp(knee, thigh)
        cf, sc = look_at(k, k + foot - knee, normal), (min(1, shin * 1.5), min(1, shin * 1.5), shin)
        st.show("Tibia", cf, sc)
        st.show("TibiaChair", cf, sc)


def laser(st, t, target=None, trail=(), torso=None, jitter=Matrix, spin=0, flick=1, eye=1, gain=1):
    st.clear()
    weight = ramp(t, 0, .4) * (1 - ramp(t, 4.7, 5))
    burst, rest = ramp(t, 2.4, 2.55), ramp(t, 4.2, 4.7)

    def mix(a, b, k):
        q = a.to_quaternion().slerp(b.to_quaternion(), k)
        return q.to_matrix().to_4x4()
    joint = lambda hold, opened: mix(Matrix(), mix(mix(hold, opened, burst), Matrix(), rest), weight)
    arm = lambda side: joint(R(side * 25, "Z") @ R(150, "X"), R(side * 115, "Z")) @ jitter()
    head = st.avatar(torso or T(0, 3, 0), arm(1), arm(-1), joint(R(-25, "X"), R(50, "X")) @ jitter())[0]
    pain = ramp(t, .2, .7) * (1 - ramp(t, 2.6, 2.9)) * (1.25 if t > 1.4 else .85)
    st.show("Eclats", head, (pain * flick,) * 3)
    st.show("Yeux", head, (0 if t < 1.2 else (.92 + .1 * ramp(t, 1.2, 2.4)) * eye,) * 3)
    power = 0
    if t < 4.8:
        power = ramp(t, 2.4, 2.55) * (1 - ramp(t, 4, 4.2))
        target = head @ V((0, 0, -.6)) + UP * 60
    elif target:
        power, target = gain, V(target)
    if power:
        for x in (-.22, .22):
            a = head @ V((x, .1, -.6))
            cf, sc = look_at(a, target) @ R(spin, "Z"), (power * flick, power * flick, (target - a).length)
            st.show("Rayon", cf, sc)
            st.show("RayonHalo", cf, sc)
        if t >= 4.8:
            st.show("Impact", Matrix.Translation(target) @ R(40, "X"), (power * flick,) * 3)
    for k, p in enumerate(trail):
        st.show("Brulure", stamp_cf(V(p), UP, k * 77), (.75,) * 3)


def vines(st, t, target=None, patches=(), root=None, reach=None, pulse=1):
    st.clear()
    down = ramp(t, 0, .5) ** 2 * (1 - (1 - math.cos(math.pi * ramp(t, 2.2, 3.3))) / 2)
    torso = (root or T(0, 3, 0)) @ T(0, -2.5 * down, 0) @ R(-80 * down, "X")
    head, ra, la, rl, ll = st.avatar(torso, hide=("ra",) if t >= 3.6 else ())
    bloom = 0 if t < 3 else .5 + .5 * ease(t, 3, 4.2)
    st.show("FleursTorse", torso, (bloom,) * 3)
    st.show("Bourgeon", torso @ T(.56, 1, -.2), (ramp(t, 2, 2.6) * pulse,) * 3)
    for limb in (la, rl, ll):
        for k in (1, 2):
            st.show("FleursMembre", limb @ T(0, k - 1.5, 0) @ R(180 * k, "Y"), (bloom,) * 3)
    if t >= 3.6:
        reach, grow = (1 if target else 0) if reach is None else reach, ease(t, 3.6, 4.2)
        top, tip = ra @ V((0, 1, 0)), ra @ V((0, -1, 0))
        tip = tip.lerp(V(target), reach ** 2) if target else tip
        cf, width = look_at(top, tip), grow * (1 - .25 * reach)
        length = max(.5, (tip - top).length - reach) * grow
        st.show("Bras", cf, (width, width, length))
        st.show("Main", cf @ T(0, 0, -length), (width,) * 3)
    for k, (p, scale) in enumerate(patches):
        st.show("Sol", stamp_cf(V(p), UP, k * 77), (scale,) * 3)


if "Araignee" in WANTED:
    st = Stage("Araignee")
    cam = ((7, 8, -13), (1.5, 2, 0), 32)
    for n, t in enumerate((.5, 1.45, 2.35, 3.1), 1):
        spider(st, t)
        st.shot(f"{n}", *cam)
    spider(st, 6, feet=[(0, 0, -1), (.6, 0, 1), (-.4, 0, 1), (0, 0, -1)])
    st.shot("5", (6, 12, -15), (0, 2.6, 0), 34)
    st.shot("6", (9, 4.5, 11), (0, 3, 0), 32)
    st.shot("detail", (6.5, 6.5, -8), (2.6, 4.6, -1.6), 42, (1200, 1000))
    st.save()
if "Laser" in WANTED:
    st = Stage("Laser")
    laser(st, 1)
    st.shot("1", (5, 5, -8), (0, 3.6, 0), 40)
    laser(st, 2)
    st.shot("2", (1, 6, 10), (0, 3.6, 0), 40)
    laser(st, 3.2)
    st.shot("3", (3, 5, -13), (0, 5.4, 0), 32)
    laser(st, 7, target=(-7, .05, -13), trail=[(-1 - k * .75, .02, -13 - 1.2 * math.sin(k * .5)) for k in range(9)])
    st.shot("4", (8, 7.5, 5), (-2, 1.6, -5), 30)
    st.shot("5", (-5, 6, -5), (-4.5, 0, -13), 34)
    laser(st, 2.2)
    st.shot("6", (1, 4.4, -5), (0, 4.2, 0), 42)
    laser(st, 7, target=(-7, .05, -13))
    st.save()
if "Lianes" in WANTED:
    st = Stage("Lianes")
    around = [((math.cos(i * 2.4) * (1 + i * .45), 0, math.sin(i * 2.4) * (1 + i * .45)), .9) for i in range(1, 8)]
    vines(st, 1.6, patches=around)
    st.shot("1", (4, 6, -11), (0, .8, -.5), 38)
    vines(st, 2.8, patches=around)
    st.shot("2", (4, 6, -11), (0, 1.8, 0), 38)
    vines(st, 4.6, patches=around)
    st.shot("3", (3, 5.5, -10), (0, 2.6, 0), 40)
    vines(st, 7, target=(1.5, 3.2, -14), patches=[((0, 0, k * 2.6), .8) for k in range(4)])
    st.shot("4", (7, 7, 7), (1, 2.4, -5), 32)
    vines(st, 7, target=(7, 18, -4), root=T(0, 7, 0) @ R(-20, "Z"))
    st.shot("5", (-3, 5, -17), (2.5, 10, 0), 34)
    vines(st, 7)
    st.shot("6", (2, 4.6, 7), (0, 2.8, 0), 40)
    st.shot("detail", (3.2, 4.4, -4.6), (.6, 2.8, 0), 40, (1200, 1000))
    st.save()
