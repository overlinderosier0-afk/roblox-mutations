# Briques communes aux mutations (ailes_build.py, mutations_build.py).
# 1 unite Blender = 1 stud. Axes : Blender (x, y, z) -> Roblox (-x, z, y).
import bpy, bmesh, math
import numpy as np
from mathutils import Vector


def hexc(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


class Atlas:
    """Texture carree peinte region par region ; region() rend la fonction uv correspondante."""

    def __init__(self, n, seed):
        self.n, self.rng, self.img = n, np.random.default_rng(seed), np.ones((n, n, 4))

    def noise(self, shape, gv, gu):
        h, w = shape
        g = self.rng.random((gv, gu))
        g = np.concatenate([g, g[:, :1]], axis=1)  # raccord en u
        g = np.array([np.interp(np.linspace(0, gu, w), np.arange(gu + 1), row) for row in g])
        return np.array([np.interp(np.linspace(0, gv - 1, h), np.arange(gv), g[:, k]) for k in range(w)]).T[..., None]

    def region(self, x0, y0, x1, y1, paint):
        a, b, c, d = (round(v * self.n) for v in (x0, y0, x1, y1))
        v, u = np.meshgrid((np.arange(d - b) + 0.5) / (d - b), (np.arange(c - a) + 0.5) / (c - a), indexing="ij")
        self.img[b:d, a:c, :3] = paint(u[..., None], v[..., None], (d - b, c - a))
        return lambda u, v: (x0 + (x1 - x0) * (0.04 + 0.92 * u), y0 + (y1 - y0) * (0.04 + 0.92 * v))

    def save(self, name, path):
        im = bpy.data.images.new(name, self.n, self.n)
        im.pixels.foreach_set(np.clip(self.img, 0, 1).astype(np.float32).ravel())
        im.filepath_raw, im.file_format = path, "PNG"
        im.save()
        im.pack()
        return im


class Mesh:
    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def add(self, verts, faces, uvs):
        b = len(self.v)
        self.v += verts
        self.f += [[b + i for i in f] for f in faces]
        self.uv += uvs

    def blade(self, p, d, n, up, length, width, uvf, prof, bend=0.08, curl=Vector()):
        """Lame fermee (plume, feuille, petale), section en losange. prof : [(t, largeur relative)]."""
        at = lambda t: Vector(p) + d * length * t - n * bend * length * t * t + curl * length * t * t
        verts, uv1 = [at(0)], [(0.5, 0)]
        for t, w in prof:
            c, h = at(t), 0.012 + 0.03 * width * (1 - t)
            verts += [c + n * width * 0.42 * w, c + up * h, c - n * width * 0.58 * w, c - up * h]
            uv1 += [(0.5 - 0.5 * w, t), (0.5, t), (0.5 + 0.5 * w, t), (0.5, t)]
        verts.append(at(1) - n * width * 0.12)
        uv1.append((0.5, 1))
        last, k = len(verts) - 1, len(prof)
        faces = [[0, 1 + i, 1 + (i + 1) % 4] for i in range(4)]
        for r in range(k - 1):
            s = 1 + 4 * r
            faces += [[s + i, s + 4 + i, s + 4 + (i + 1) % 4, s + (i + 1) % 4] for i in range(4)]
        s = 1 + 4 * (k - 1)
        faces += [[s + i, last, s + (i + 1) % 4] for i in range(4)]
        self.add(verts, faces, [[uvf(*uv1[i]) for i in f] for f in faces])

    def loft(self, pts, radii, uvf, sides=7, section=None, ref=None):
        """Tube ferme par des pointes ; pts[0] et pts[-1] sont les pointes. section : contour unite [(a, b)]. ref : axe jamais parallele au tube."""
        pts = [Vector(p) for p in pts]
        section = section or [(math.cos(2 * math.pi * s / sides), math.sin(2 * math.pi * s / sides))
                              for s in range(sides)]
        sides = len(section)
        span = pts[-1] - pts[0]
        k = min(range(3), key=lambda a: abs(span[a]))
        ref = ref or Vector([float(a == k) for a in range(3)])  # repere fixe : evite la torsion dans les courbes
        verts = [pts[0]]
        for i in range(1, len(pts) - 1):
            t = (pts[i + 1] - pts[i - 1]).normalized()
            e1 = t.cross(ref).normalized()
            e2 = t.cross(e1)
            verts += [pts[i] + (e1 * a + e2 * b) * radii[i] for a, b in section]
        verts.append(pts[-1])
        last, rings, faces, uvs = len(verts) - 1, len(pts) - 2, [], []
        for s in range(sides):
            s2, u0, u1 = (s + 1) % sides, s / sides, (s + 1) / sides
            faces.append([0, 1 + s, 1 + s2])
            uvs.append([uvf(u0, 0), uvf(u0, 1 / (rings + 1)), uvf(u1, 1 / (rings + 1))])
            for r in range(rings - 1):
                a = 1 + r * sides
                v0, v1 = (r + 1) / (rings + 1), (r + 2) / (rings + 1)
                faces.append([a + s, a + sides + s, a + sides + s2, a + s2])
                uvs.append([uvf(u0, v0), uvf(u0, v1), uvf(u1, v1), uvf(u1, v0)])
            a = 1 + (rings - 1) * sides
            faces.append([a + s, last, a + s2])
            uvs.append([uvf(u0, rings / (rings + 1)), uvf(u0, 1), uvf(u1, rings / (rings + 1))])
        self.add(verts, faces, uvs)

    def ball(self, c, r, uvf, axis=(0, 0, 1), flat=1.0, sides=8, rings=5):
        c, axis = Vector(c), Vector(axis).normalized()
        n = rings + 1
        self.loft([c - axis * r * flat * math.cos(math.pi * q / n) for q in range(n + 1)],
                  [r * math.sin(math.pi * q / n) for q in range(n + 1)], uvf, sides=sides)

    def build(self, name, mat, loc, mirror=False, smooth=False):
        verts = [Vector((-p.x, p.y, p.z)) if mirror else p for p in self.v]
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], self.f)
        layer = me.uv_layers.new(name="UVMap")
        for poly, fu in zip(me.polygons, self.uv):
            for li, c in zip(poly.loop_indices, fu):
                layer.data[li].uv = c
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        for poly in me.polygons:
            poly.use_smooth = smooth
        ob = bpy.data.objects.new(name, me)
        ob.location = loc
        bpy.context.scene.collection.objects.link(ob)
        return ob


def material(name, image=None, color=(1, 1, 1), emit=0.0, rough=0.6):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (6, 0, 0):
        m.use_nodes = True
    m.diffuse_color = (*color, 1)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if image:
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = image
        m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    return m


def rbx_box(ob):
    """Taille et centre (relatif a l'origine de l'objet) en axes Roblox."""
    c = [Vector(p) for p in ob.bound_box]
    lo, hi = (Vector([f(p[k] for p in c) for k in range(3)]) for f in (min, max))
    s, o = hi - lo, (hi + lo) / 2
    return (s.x, s.z, s.y), (-o.x, o.z, o.y)


def luau_vec(t):
    return "Vector3.new(" + ", ".join(f"{v:.4f}" for v in t) + ")"


def export_fbx(objs, path):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH"}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z",
                             axis_up="Y", bake_space_transform=True, use_mesh_modifiers=True, mesh_smooth_type="FACE",
                             use_triangles=True, colors_type="NONE", add_leaf_bones=False, bake_anim=False,
                             path_mode="COPY", embed_textures=True)
