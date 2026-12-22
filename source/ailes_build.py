# Mutation "Ailes" : blender -b --factory-startup --python ailes_build.py
# 1 unite Blender = 1 stud. Le personnage regarde -Y, son dos est +Y, son cote gauche est +X.
import bpy, math, os, random, re, sys
import numpy as np
from mathutils import Matrix, Vector

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(SRC)
sys.path.insert(0, SRC)
import mutlib
from mutlib import hexc, rbx_box
random.seed(7)

# Angles en degres. raise/fold/flap s'ajoutent d'un segment au suivant ; bone/feather = debut de pousse (s).
SEGS = [
    dict(name="Arm", len=2.2, raise_=57, fold=75, flap=12, bone=2.0, feather=3.6),
    dict(name="Fore", len=2.4, raise_=-20, fold=-12, flap=8, bone=2.4, feather=3.8),
    dict(name="Hand", len=1.6, raise_=-12, fold=-10, flap=8, bone=2.8, feather=4.0),
]
ROOT = Vector((0.34, 0.5, 0.6))  # epaule gauche sur un torse 2x2x1

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
scene = bpy.context.scene
scene.unit_settings.system = "NONE"


# ---------- texture (1024) : 3 colonnes de plumes + 1 colonne os / chair / epines ----------
def make_texture():
    n, rng = 1024, np.random.default_rng(3)
    img = np.ones((n, n, 4))
    w = n // 4
    u = (np.arange(w) + 0.5) / w
    v = ((np.arange(n) + 0.5) / n)[:, None]
    side = np.abs(u - 0.5) * 2
    for c, (root, tip, shaft) in enumerate([("33205c", "140d27", "5a4290"),
                                            ("22173f", "0e0a1b", "42316c"),
                                            ("191427", "09070f", "332a4a")]):
        col = hexc(root) * (1 - v[..., None]) + hexc(tip) * v[..., None]
        col = np.repeat(col, w, axis=1)
        barb = (v * 90 - side * 9)  # barbes inclinees vers la pointe
        idx = np.floor(barb).astype(int) % 64
        shade = rng.uniform(0.72, 1.3, 64)[idx] * (0.9 + 0.2 * np.sin(barb * 2 * math.pi))
        col = col * shade[..., None] * (1.12 - 0.35 * side[None, :, None])
        line = np.clip(1 - side[None, :] / (0.09 * (1.15 - v)), 0, 1)[..., None]
        col = col * (1 - line) + hexc(shaft) * line
        img[:, c * w:(c + 1) * w, :3] = col
    x0 = 3 * w
    # os : rouge-noir, stries ivoire et sang
    def noise(h, gv, gu):  # bruit lisse h x w, raccord en u
        g = rng.random((gv, gu))
        g = np.concatenate([g, g[:, :1]], axis=1)
        g = np.array([np.interp(np.linspace(0, gu, w), np.arange(gu + 1), row) for row in g])
        return np.array([np.interp(np.linspace(0, gv - 1, h), np.arange(gv), g[:, k]) for k in range(w)]).T[..., None]
    band = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1)
    col, long, fine = hexc("2a0d12"), noise(614, 9, 22), noise(614, 14, 40)
    col = col + (hexc("8e1420") - col) * band(long, 0.45, 0.65)
    img[0:614, x0:, :3] = col + (hexc("d9c7a8") - col) * band(fine, 0.72, 0.84)
    vein = 1 - band(np.abs(noise(205, 6, 9) - 0.5), 0.0, 0.07)
    img[614:819, x0:, :3] = hexc("a8183c") * (0.75 + 0.45 * noise(205, 5, 8)) * (1 - 0.45 * vein)
    img[819:, x0:, :3] = hexc("0d0a10")
    im = bpy.data.images.new("Ailes_Color", n, n)
    im.pixels.foreach_set(np.clip(img, 0, 1).astype(np.float32).ravel())
    im.filepath_raw = os.path.join(OUT, "Ailes_Color.png")
    im.file_format = "PNG"
    im.save()
    im.pack()
    return im


def uv_feather(tint, u, v):
    return ((tint + 0.03 + 0.94 * u) / 4, 0.01 + 0.98 * v)


def uv_bone(u, v):
    return (0.76 + 0.23 * u, 0.01 + 0.57 * v)


UV_FLESH = lambda u, v: (0.76 + 0.23 * u, 0.61 + 0.18 * v)
UV_BLACK = lambda u, v: (0.88, 0.9)


# ---------- geometrie ----------
class Mesh(mutlib.Mesh):
    def feather(self, p, ang, length, width, tint, twist=0.0, bend=0.08, curl=0.0, small=False):
        """Lame fermee, section en losange. ang : 0 = le long de l'os, 90 = perpendiculaire vers le bas."""
        a, tw = math.radians(ang), math.radians(twist)
        d = Vector((math.cos(a), 0, -math.sin(a)))
        n0, y = Vector((math.sin(a), 0, math.cos(a))), Vector((0, 1, 0))
        n, up = n0 * math.cos(tw) + y * math.sin(tw), y * math.cos(tw) - n0 * math.sin(tw)
        prof = [(0.25, 0.75), (0.7, 0.95)] if small else [(0.12, 0.6), (0.4, 0.95), (0.7, 1.0), (0.88, 0.62)]
        self.blade(p, d, n, up, length, width, lambda u, v: uv_feather(tint, u, v), prof, bend, y * curl)


def bone_mesh(i, length):
    m, r0 = Mesh(), (0.17, 0.13, 0.1)[i]
    n = 9
    wob = lambda s: random.uniform(-s, s)
    prof = [0, 1.25, 0.95, 0.7, 0.62, 0.66, 0.8, 1.15, 0]  # tete, corps mince, tete
    if i == 2:
        prof = [0, 1.25, 1.0, 0.8, 0.7, 0.58, 0.45, 0.28, 0]  # dernier os : griffe
    xs = [-0.12, 0.0, 0.14, 0.32, 0.5, 0.68, 0.86, 1.0, 1.05]
    pts = [((x if i < 2 or x < 0.9 else x * 1.12) * length if x > 0 else x, wob(0.02), wob(0.035)) for x in xs]
    m.loft(pts, [r0 * p * random.uniform(0.9, 1.1) for p in prof], uv_bone)
    for _ in range(4 - i):  # esquilles
        x = random.uniform(0.2, 0.85) * length
        d = Vector((random.uniform(0.1, 0.3), wob(0.12), random.choice((-1, 1)) * random.uniform(0.16, 0.26)))
        m.loft([(x - 0.05, 0, 0), (x, 0, 0), Vector((x, 0, 0)) + d * 0.6, Vector((x, 0, 0)) + d], [0, 0.06, 0.035, 0],
               uv_bone, sides=4)
    if i == 0:  # boule de chair a la racine
        r, k = 0.3, 7
        m.loft([(r * math.cos(math.pi * (1 - q / k)), 0.02, 0) for q in range(k + 1)],
               [r * math.sin(math.pi * q / k) for q in range(k + 1)], UV_FLESH, sides=10)
    return m


def spread(count, lo, hi):
    return [lo + (hi - lo) * k / (count - 1) for k in range(count)]


def feather_mesh(i, length):
    m = Mesh()
    j = lambda a: random.uniform(1 - a, 1 + a)
    # (nombre, angles, longueurs, largeur) : grandes plumes continues d'un segment a l'autre une fois l'aile levee
    count, (a0, a1), (l0, l1), w = [(8, (102, 86), (1.5, 2.5), 0.62),
                                    (9, (68, 56), (2.7, 3.4), 0.7),
                                    (10, (46, -2), (3.5, 3.3), 0.66)][i]
    tint = (1, 1, 2)[i]
    xs, angs, lens = spread(count, 0.08, 0.97 if i < 2 else 1.0), spread(count, a0, a1), spread(count, l0, l1)
    for k in range(count):
        m.feather((xs[k] * length, 0.012 * (k % 3 - 1), -0.04), angs[k] + random.uniform(-2, 2), lens[k] * j(0.06), w,
                  2 if i or k % 3 else 1, twist=9, bend=0.09, curl=0.05)
    for side in (-1, 1):  # couvertures des deux faces : deux rangees, de plus en plus courtes
        for cnt, frac, wid, y, z, da, tn, small in [(count + 1, 0.52, 0.5, 0.07, 0.0, -6, tint, False),
                                                    (count + 3, 0.27, 0.36, 0.12, 0.06, -14, max(tint - 1, 0), True),
                                                    (count + 4, 0.15, 0.26, 0.15, 0.13, -30, max(tint - 1, 0), True)]:
            for x, a, l in zip(spread(cnt, 0.02, 1.0), spread(cnt, a0, a1), spread(cnt, l0, l1)):
                m.feather((x * length, side * y, z), a + da * (1 if a > 30 else 0.3) + random.uniform(-5, 5),
                          l * frac * j(0.12), wid * j(0.1), tn, twist=side * 8, bend=0.1, curl=side * 0.06, small=small)
    return m


def ring_points(radius, a0, a1, n, wob=0.0):
    return [Vector((radius * math.cos(a), radius * math.sin(a), random.uniform(-wob, wob)))
            for a in (math.radians(a0 + (a1 - a0) * k / n) for k in range(n + 1))]


def halo_meshes():
    m = Mesh()  # anneau ferme : tore
    R, r, N, S = 0.72, 0.06, 28, 6
    verts = [Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
             for a in (2 * math.pi * k / N for k in range(N)) for b in (2 * math.pi * k / S for k in range(S))]
    faces = [[k * S + s, (k + 1) % N * S + s, (k + 1) % N * S + (s + 1) % S, k * S + (s + 1) % S]
             for k in range(N) for s in range(S)]
    m.add(verts, faces, [[(0.88, 0.9)] * 4 for _ in faces])
    t = Mesh()  # couronne brisee + epines
    for a0, a1 in ((8, 150), (165, 262), (275, 350)):
        pts = ring_points(0.95, a0, a1, 9, 0.02)
        t.loft(pts, [0] + [0.045] * (len(pts) - 2) + [0], UV_BLACK, sides=5)
    for k in range(12):
        a = math.radians(15 + 30 * k)
        o, h = Vector((0.95 * math.cos(a), 0.95 * math.sin(a), 0)), random.uniform(0.25, 0.5)
        tip = o * 1.12 + Vector((0, 0, h))
        t.loft([o - Vector((0, 0, 0.06)), o, o.lerp(tip, 0.5), tip], [0, 0.05, 0.03, 0], UV_BLACK, sides=4)
    return m, t


# ---------- construction ----------
image = make_texture()
mat = bpy.data.materials.new("Ailes")
mat.use_nodes = True
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = image
mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.6
halo_mat = bpy.data.materials.new("Halo")
halo_mat.diffuse_color = (1, 0.7, 0.2, 1)

objs, x = [], ROOT.x
for i, s in enumerate(SEGS):
    for kind, m in (("Bone", bone_mesh(i, s["len"])), ("Feathers", feather_mesh(i, s["len"]))):
        for tag, sx in (("L", 1), ("R", -1)):
            objs.append(m.build(f"{tag}_{s['name']}_{kind}", mat, (sx * x, ROOT.y, ROOT.z), mirror=sx < 0,
                                smooth=kind == "Bone"))
    x += s["len"]
halo, thorns = halo_meshes()
objs.append(halo.build("Halo", halo_mat, (0, 0, 2.7), smooth=True))
objs.append(thorns.build("HaloThorns", mat, (0, 0, 2.7)))

# ---------- controles ----------
sys.path.append(r"C:\Users\sopho\.claude\plugins\cache\lihfolk\lihfolk\2.5.0\skills\roblox-blender-modeling\scripts")
import lihfolk_bpy as lf
bpy.context.view_layer.update()
total, failed = 0, []
for ob in objs:
    ok, fails, rep = lf.gate(ob, "weapon")
    total += rep["tris"]
    print(f"GATE {ob.name:18s} tris={rep['tris']:5d} {'OK' if ok else fails}")
    failed += [] if ok else [ob.name]
print("TOTAL TRIS", total, "FAILED", failed)

# ---------- export + donnees pour le script Roblox ----------
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "Ailes_Mutation.blend"))
mutlib.export_fbx(objs, os.path.join(OUT, "Ailes_Mutation.fbx"))

num = lambda t: ", ".join(f"{v:.4f}" for v in t)
lines = ["local SEGMENTS: { Segment } = {"]
for s in SEGS:
    (bs, bo), (fs, fo) = (rbx_box(bpy.data.objects[f"L_{s['name']}_{k}"]) for k in ("Bone", "Feathers"))
    lines.append(f"\t{{ name = \"{s['name']}\", len = {s['len']}, raise = {s['raise_']}, fold = {s['fold']}, "
                 f"flap = {s['flap']}, bone = {s['bone']}, feather = {s['feather']},")
    lines.append(f"\t\tboneSize = Vector3.new({num(bs)}), boneOffset = Vector3.new({num(bo)}),")
    lines.append(f"\t\tfeatherSize = Vector3.new({num(fs)}), featherOffset = Vector3.new({num(fo)}) }},")
lines.append("}")
hs, ho = rbx_box(bpy.data.objects["Halo"])
ts, to = rbx_box(bpy.data.objects["HaloThorns"])
lines.append(f"local HALO_SIZE = Vector3.new({num(hs)})")
lines.append(f"local THORNS_SIZE, THORNS_OFFSET = Vector3.new({num(ts)}), Vector3.new({num(to)})")
lua = os.path.join(OUT, "src", "client", "AilesMutation.client.luau")
if os.path.exists(lua):
    txt = open(lua, encoding="utf-8").read()
    txt, k = re.subn(r"(-- DATA BEGIN[^\n]*\n).*?(-- DATA END)", lambda mm: mm[1] + "\n".join(lines) + "\n" + mm[2], txt,
                     flags=re.S)
    assert k == 1, "marqueurs DATA introuvables"
    open(lua, "w", encoding="utf-8", newline="\n").write(txt)
