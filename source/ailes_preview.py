# Verifie le FBX exporte : le reimporte, rejoue la pose du script Luau (memes donnees, memes formules) et fait les rendus.
# blender -b --factory-startup --python ailes_preview.py
import bpy, math, os, re
from mathutils import Matrix, Vector

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(SRC)
C = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Blender <-> Roblox, est sa propre inverse

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "Ailes_Mutation.fbx"))
bpy.context.view_layer.update()

lua = open(os.path.join(OUT, "src", "client", "AilesMutation.client.luau"), encoding="utf-8").read()
vec = lambda name, s: Vector([float(x) for x in re.search(name + r" = Vector3\.new\(([^)]*)\)", s)[1].split(",")])
SEGS = []
for block in re.findall(r"\{ name = .*?\) \},", lua, re.S):
    seg = {k: float(re.search(rf"\b{k} = ([-\d.]+)", block)[1]) for k in ("len", "raise", "fold", "flap", "bone", "feather")}
    seg["name"] = re.search(r'name = "(\w+)"', block)[1]
    seg.update({k: vec(k, block) for k in ("boneSize", "boneOffset", "featherSize", "featherOffset")})
    SEGS.append(seg)
assert len(SEGS) == 3
HALO = vec("HALO_SIZE", lua)
m = re.search(r"THORNS_OFFSET = Vector3\.new\(([^)]*)\), Vector3\.new\(([^)]*)\)", lua)
THORNS, THORNS_OFF = (Vector([float(x) for x in m[i].split(",")]) for i in (1, 2))
num = lambda n: float(re.search(rf"{n} = ([\d.]+)", lua)[1])
OPEN0, OPEN1 = map(float, re.search(r"OPEN_START, OPEN_END = ([\d.]+), ([\d.]+)", lua).groups())
FLAP = num("FLAP_SPEED")

parts, sizes = {}, {}
for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
    pts = [C @ (ob.matrix_world @ v.co) for v in ob.data.vertices]
    lo, hi = (Vector([f(p[k] for p in pts) for k in range(3)]) for f in (min, max))
    for v, p in zip(ob.data.vertices, pts):
        v.co = p - (lo + hi) / 2  # repere d'une MeshPart : centre de la boite, axes Roblox
    ob.parent = None
    parts[ob.name], sizes[ob.name] = ob, hi - lo
want = {f"{s}_{g['name']}_{k}": g[key] for s in "LR" for g in SEGS
        for k, key in (("Bone", "boneSize"), ("Feathers", "featherSize"))} | {"Halo": HALO, "HaloThorns": THORNS}
assert set(want) == set(parts), set(want) ^ set(parts)
for n, s in want.items():
    assert (sizes[n] - s).length < 2e-3, (n, sizes[n], s)
print("FBX OK : 14 pieces, noms et tailles identiques aux donnees Luau")


def ease(t, a, b):  # TweenService Back Out
    x = min(max((t - a) / (b - a), 0), 1) - 1
    return x * x * (2.70158 * x + 1.70158) + 1


T = lambda *v: Matrix.Translation(Vector(v))
R = lambda deg, ax: Matrix.Rotation(math.radians(deg), 4, ax)


def place(name, cf, offset, scale):
    ob = parts[name]
    ob.hide_render = min(scale) < 0.02
    ob.matrix_world = C @ cf @ T(*[o * s for o, s in zip(offset, scale)]) @ Matrix.Diagonal((*scale, 1))


def pose(t):
    opened = ease(t, OPEN0, OPEN1)
    for pre, side in (("L", -1), ("R", 1)):
        mir = lambda v: (-side * v.x, v.y, v.z)
        cf = T(side * 0.34, 0.6, 0.5) @ R(-side * 20, "Y")
        for i, s in enumerate(SEGS):
            b, f = ease(t, s["bone"], s["bone"] + 0.6), ease(t, s["feather"], s["feather"] + 1.4)
            ang = s["fold"] + (s["raise"] - s["fold"]) * opened + s["flap"] * opened * math.sin(t * FLAP - i * 0.7)
            cf = cf @ R(side * ang, "Z")
            place(f"{pre}_{s['name']}_Bone", cf, mir(s["boneOffset"]), (b, 1, 1))
            place(f"{pre}_{s['name']}_Feathers", cf, mir(s["featherOffset"]), (f, f, f) if i == 2 else (1, f, f))
            cf = cf @ T(side * s["len"] * b, 0, 0)
    gone = 1 - opened
    head = T(0, 1.6 + 0.6 + 0.6, 0) @ Matrix.Rotation(t, 4, "Y")
    h, k = max(0, min(ease(t, 0, 0.6), gone)), max(0, min(ease(t, 1.5, 2), gone))
    place("Halo", head, (0, 0, 0), (h, h, h))
    place("HaloThorns", head, THORNS_OFF, (k, k, k))
    c = min(max((t - 1.3) / 0.5, 0), 1)
    halo_em.inputs["Color"].default_value = (1, 0.55 * (1 - c) + 0.02, 0.1 * (1 - c) + 0.04, 1)


# ---------- decor ----------
def mat(name, col, emit=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    if emit:
        e = m.node_tree.nodes.new("ShaderNodeEmission")
        e.inputs["Strength"].default_value = 1.5
        out = next(n for n in m.node_tree.nodes if n.type == "OUTPUT_MATERIAL")
        m.node_tree.links.new(e.outputs[0], out.inputs["Surface"])
        return m, e
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.8
    return m


halo_mat, halo_em = mat("HaloNeon", (1, 1, 1), emit=True)
parts["Halo"].data.materials.clear()
parts["Halo"].data.materials.append(halo_mat)
suit, skin, ground = mat("suit", (0.035, 0.042, 0.04)), mat("skin", (0.8, 0.5, 0.3)), mat("ground", (0.16, 0.17, 0.19))


def box(size, loc, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.scale = size
    o.data.materials.append(m)


box((2, 1, 2), (0, 0, 0), suit)
for sx in (-1, 1):
    box((0.98, 0.98, 1.98), (sx * 1.5, 0, 0), suit)
    box((0.98, 0.98, 1.98), (sx * 0.5, 0, -2), suit)
bpy.ops.mesh.primitive_cylinder_add(radius=0.62, depth=1.2, location=(0, 0, 1.6))
bpy.context.object.data.materials.append(skin)
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -3))
bpy.context.object.data.materials.append(ground)
s = bpy.context.scene
s.render.engine = "BLENDER_EEVEE"
s.view_settings.view_transform = "Standard"
s.world = bpy.data.worlds.new("W")
s.world.use_nodes = True
bg = next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.5, 0.58, 0.7, 1), 0.7
for rot, e in (((50, 10, 150), 3.0), ((60, 0, -30), 1.5)):
    l = bpy.data.lights.new("Sun", "SUN")
    l.energy = e
    o = bpy.data.objects.new("Sun", l)
    o.rotation_euler = [math.radians(a) for a in rot]
    s.collection.objects.link(o)
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
s.collection.objects.link(cam)
s.camera = cam


def shot(name, t, pos, target, lens, res=(900, 700)):
    pose(t)
    cam.location = pos
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    s.render.resolution_x, s.render.resolution_y = res
    s.render.filepath = os.path.join(SRC, "renders", name + ".png")
    bpy.ops.render.render(write_still=True)


back = ((0, 17, 7.5), (0, 0, 1.2), 32)
for i, t in enumerate((1.0, 1.95, 3.4, 4.7, 7.85)):
    shot(f"stage{i + 1}", t, *back)
shot("final_front", 7.85, (5, -17, 4), (0, 0, 1.6), 32)
shot("close_wing", 7.85, (4.5, 9, 4), (3.2, 0.5, 2.2), 34, (1200, 1000))
shot("close_root", 7.85, (1.2, 6, 2.5), (0.6, 0.5, 1.1), 40, (1200, 1000))
shot("flap_down", 7.05, *back)
