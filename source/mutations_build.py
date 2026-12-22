# Pieces des mutations Araignee, Laser et Lianes : FBX + texture + donnees pour Mutations.client.luau.
# blender -b --factory-startup --python mutations_build.py
# Toute piece allongee part de l'origine et file vers -Y, c'est-a-dire l'avant (-Z) d'un CFrame.lookAt dans Roblox.
import bpy, math, os, random, re, sys
from mathutils import Matrix, Vector

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(SRC)
sys.path.insert(0, SRC)
sys.path.append(r"C:\Users\sopho\.claude\plugins\cache\lihfolk\lihfolk\2.5.0\skills\roblox-blender-modeling\scripts")
import mutlib
from mutlib import Atlas, Mesh, hexc, luau_vec, material, rbx_box
import lihfolk_bpy as lf

V = Vector
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))
THIGH, SHIN = 3.6, 4.3
rand = random.uniform
flat_uv = lambda u, v: (u, v)
clip01 = lambda x: x.clip(0, 1)
mix = lambda a, b, t: a + (b - a) * t
BLOCK = [(1, .72), (.72, 1), (-.72, 1), (-1, .72), (-1, -.72), (-.72, -1), (.72, -1), (1, -.72)]


def spikes(m, base, tip, r, uvf, sides=4):
    """Pointe droite, legerement enterree a sa base."""
    base, tip = V(base), V(tip)
    m.loft([base - (tip - base) * 0.15, base, base.lerp(tip, 0.55), tip], [0, r, r * 0.6, 0], uvf, sides=sides)


# ---------- Araignee ----------
def araignee():
    a = Atlas(512, 11)
    flesh = a.region(0, 0, .5, 1, lambda u, v, s: hexc("9c1a2c") * (0.55 + 0.75 * a.noise(s, 9, 9))
                     * (1 - 0.45 * clip01(1 - abs(a.noise(s, 12, 10) - 0.5) / 0.07)))
    bone = a.region(.5, 0, .8, 1, lambda u, v, s: mix(hexc("8e1c24"), hexc("d8c8a8"), clip01(v * 2.2))
                    * (0.8 + 0.3 * a.noise(s, 4, 20)))
    black = a.region(.8, 0, 1, 1, lambda u, v, s: hexc("17131a") * (0.7 + 0.8 * a.noise(s, 6, 12)))

    def skin(stations):
        m = Mesh()
        m.loft([(rand(-.015, .015), y, rand(-.015, .015)) for y, _ in stations], [r for _, r in stations], flat_uv,
               section=BLOCK)
        return m

    thigh = skin([(.1, 0), (0, .4), (-.25, .5), (-1.15, .47), (-1.25, .43), (-1.36, .47), (-2.2, .46), (-2.3, .42),
                  (-2.41, .47), (-3.0, .5), (-3.03, .6), (-3.85, .6), (-3.95, 0)])
    shin = skin([(.5, 0), (.44, .4), (.2, .5), (-.9, .47), (-1.0, .43), (-1.11, .46), (-2.0, .44), (-2.1, .40),
                 (-2.21, .43), (-3.2, .39), (-3.23, .46), (-3.5, .46), (-3.56, 0)])

    def collar(m, y, r, count, lo, hi):  # peau dechiree autour d'une jonction
        for k in range(count):
            q = 2 * math.pi * k / count + rand(-.15, .15)
            c, s = math.cos(q), math.sin(q)
            edge = r / max(abs(c), abs(s))
            o = V((c, 0, s)) * min(edge, r * 1.2)
            spikes(m, o * .93 + V((0, y + .12, 0)), o * rand(1.05, 1.2) + V((0, y - rand(lo, hi), 0)), rand(.09, .15), flesh)

    tg = Mesh()  # chair de la cuisse : racine, tendons, os qui percent le genou (+X = dessus du genou)
    tg.ball((0, .02, 0), .52, flesh, axis=Y, flat=.8, sides=10)
    collar(tg, -.1, .5, 14, .25, .65)
    for z in (-.28, .02, .3):
        ys = [-.2, -.35, -1.0, -1.8, -2.6, -3.0, -3.1]
        tg.loft([(-.5 - rand(0, .06), y, z + rand(-.05, .05)) for y in ys], [0, .05, .065, .05, .065, .05, 0], flesh, sides=5)
    for y, z, h in ((-3.45, 0, .95), (-3.2, .26, .5), (-3.62, -.28, .6)):
        spikes(tg, (.5, y, z), (.55 + h, y + .25 * h, z * 1.5), .13, bone, 5)
        for k in range(5):  # peau soulevee autour de l'os
            q = 2 * math.pi * k / 5
            o = V((.58, y + .15 * math.cos(q), z + .15 * math.sin(q)))
            spikes(tg, o, o + V((.16, .1 * math.cos(q), .1 * math.sin(q))), .06, flesh)

    sg = Mesh()  # bout noir griffu du tibia
    collar(sg, -3.42, .43, 12, .1, .3)
    sg.loft([(0, -3.4, 0), (0, -3.45, 0), (0, -3.85, 0), (0, -3.98, 0), (0, -4.0, 0)], [0, .36, .38, .3, 0], black,
            section=BLOCK)
    for x, z in ((.24, .22), (.24, -.22), (-.24, .22), (-.24, -.22)):
        sg.loft([(x, -3.8, z), (x, -3.88, z), (x * 1.7, -4.05, z * 1.7), (x * 1.75, -4.2, z * 1.75), (x * 1.4, -SHIN, z * 1.4)],
                [0, .13, .11, .07, 0], black, sides=5)
    for z in (-.2, .22):
        spikes(sg, (.4, -3.1, z), (.75, -2.75, z * 1.4), .08, bone)
    mat = material("AraigneeChair", a.save("Araignee_Color", os.path.join(DIR, "Araignee_Color.png")), rough=.45)
    peau = material("Peau", color=(.80, .52, .31), rough=.8)
    return [("Cuisse", thigh, peau, False), ("Tibia", shin, peau, False), ("CuisseChair", tg, mat, False),
            ("TibiaChair", sg, mat, False)]


# ---------- Laser ----------
def laser():
    a = Atlas(512, 5)

    def burn(u, v, s):
        r = ((u - .5) ** 2 + (v - .5) ** 2) ** .5 * 2
        crack = clip01(1 - abs(a.noise(s, 14, 14) - .5) / .035) * clip01(1.1 - r * 1.3)
        base = hexc("0b0808") * (.6 + 1.0 * a.noise(s, 20, 20)) + hexc("2b211d") * clip01(r - .55)
        return mix(base, hexc("ff5a14"), crack)
    char = a.region(0, 0, 1, 1, burn)

    core = Mesh()  # longueur 1, etiree dans Roblox
    core.loft([(0, 0, 0), (0, -.002, 0), (0, -.5, 0), (0, -.998, 0), (0, -1, 0)], [0, .07, .07, .07, 0], flat_uv, sides=8)
    glow = Mesh()
    for k in range(4):
        n = 14
        pts, rad = [], []
        for i in range(n + 1):
            q = 2 * math.pi * (k / 4 + 1.5 * i / n)
            r = rand(.11, .2)
            pts.append((r * math.cos(q), -i / n, r * math.sin(q)))
            rad.append(0 if i in (0, n) else rand(.025, .055))
        glow.loft(pts, rad, flat_uv, sides=4)
    shards = Mesh()  # eclats autour du haut de la tete (origine = centre de la tete)
    for k in range(85):
        q = math.radians(rand(-25, 205))
        d = (X * math.cos(q) + Z * math.sin(q) + Y * rand(-.45, .45)).normalized()
        o = d * rand(.72, 1.15) + Y * rand(-.25, .35)
        l, r = rand(.15, .55), rand(.04, .11)
        t = (d + V((rand(-.5, .5), rand(-.5, .5), rand(-.3, .5)))).normalized()
        shards.loft([o, o + t * l * .35, o + t * l], [0, r, 0], flat_uv, sides=4)
    eyes = Mesh()  # origine = centre de la tete, visage vers -Y
    for sx in (-1, 1):
        c = V((sx * .22, -.6, .1))
        eyes.ball(c, .15, flat_uv, axis=Y, flat=.6, sides=8)
        for k in range(7):
            q = 2 * math.pi * k / 7 + rand(-.25, .25)
            d = V((math.cos(q), -.04, math.sin(q)))
            spikes(eyes, c + d * .1, c + d * rand(.24, .42), .035, flat_uv)
    for p in eyes.v:  # epouse l'arrondi du visage (rayon 0,6)
        p.y += .6 - math.sqrt(max(.36 - p.x ** 2, 0))
    impact = Mesh()
    impact.ball((0, 0, 0), .38, flat_uv, sides=10)
    for k in range(20):  # directions reparties sur la sphere (spirale de Fibonacci)
        z, q = 1 - 2 * (k + .5) / 20, k * 2.39996
        d = V((math.cos(q) * (1 - z * z) ** .5, math.sin(q) * (1 - z * z) ** .5, z))
        spikes(impact, d * .3, d * rand(.65, 1.35), .11, flat_uv)
    scorch = Mesh()  # brulure posee au sol, +Z = normale
    n, uvp = 16, lambda p: char(.5 + p.x / 2.2, .5 + p.y / 2.2)
    ring = [V((math.cos(q), math.sin(q), 0)) * rand(.72, 1.05) for q in (2 * math.pi * k / n for k in range(n))]
    verts = [V((0, 0, .02))] + [p * .6 + Z * .035 for p in ring] + [p + Z * .005 for p in ring] + [p * .9 - Z * .06 for p in ring] + [V((0, 0, -.06))]
    faces = []
    for k in range(n):
        j = (k + 1) % n
        faces += [[0, 1 + k, 1 + j]] + [[1 + r * n + k, 1 + (r + 1) * n + k, 1 + (r + 1) * n + j, 1 + r * n + j] for r in (0, 1)]
        faces.append([1 + 2 * n + k, 1 + 3 * n, 1 + 2 * n + j])
    scorch.add(verts, faces, [[uvp(verts[i]) for i in f] for f in faces])
    for k in range(9):
        q, r = rand(0, 6.28), rand(.55, 1.15)
        scorch.ball((r * math.cos(q), r * math.sin(q), .02), rand(.04, .09), lambda u, v: char(.06 + .05 * u, .06 + .05 * v),
                    sides=5, rings=2)
    red = material("NeonRouge", color=(1, .02, .03), emit=.9)
    white = material("NeonBlanc", color=(1, .75, .72), emit=1)
    orange = material("NeonOrange", color=(1, .22, .03), emit=.9)
    burnt = material("Brulure", a.save("Laser_Color", os.path.join(DIR, "Laser_Color.png")), rough=.95)
    return [("Rayon", core, white, True), ("RayonHalo", glow, red, False), ("Eclats", shards, red, False),
            ("Yeux", eyes, white, False), ("Impact", impact, orange, False), ("Brulure", scorch, burnt, False)]


# ---------- Lianes ----------
def lianes():
    a = Atlas(1024, 23)
    petal = lambda c0, c1: lambda u, v, s: (mix(hexc(c0), hexc(c1), clip01(v * 1.6)) * (.88 + .16 * a.noise(s, 3, 26))
                                            * (1 - .18 * clip01(1 - abs(u - .5) * 14)))
    tints = [a.region(k / 8, 0, (k + 1) / 8, .5, petal(*c)) for k, c in enumerate(
        [("f2d36b", "f7f4ea"), ("d9607e", "f6b9c2"), ("e8a21c", "f7e36a")])]
    leaf = a.region(3 / 8, 0, 4 / 8, .5, lambda u, v, s: mix(hexc("1c5a22"), hexc("4fbf3a"), v)
                    * (.85 + .25 * a.noise(s, 14, 6)) * (1 + .35 * clip01(1 - abs(u - .5) * 16)))
    vine = a.region(4 / 8, 0, 5 / 8, .5, lambda u, v, s: hexc("2f8f2c") * (.6 + .7 * a.noise(s, 24, 5)))
    pollen = a.region(5 / 8, 0, 6 / 8, .5, lambda u, v, s: hexc("e0951f") * (.7 + .5 * a.noise(s, 20, 20)))
    dark = a.region(6 / 8, 0, 1, .5, lambda u, v, s: hexc("10200f") * (.7 + .8 * a.noise(s, 16, 16)))

    def fibre(u, v, s):  # base claire, puis vert vif strie de fibres sombres
        col = mix(hexc("d8c777"), hexc("37c332"), clip01((v - .04) / .16))
        lines = clip01((a.noise(s, 3, 70) - .62) / .12) * clip01((v - .02) / .12)
        return mix(col, hexc("12501a"), lines * .85) * (.85 + .28 * a.noise(s, 2, 40))
    arm = a.region(0, .5, 1, 1, fibre)

    def tube(m, pts, r, sides=5, uvf=vine, ref=None):
        m.loft(pts, [0] + [r * rand(.85, 1.15) for _ in pts[2:]] + [0], uvf, sides=sides, ref=ref)

    def flower(m, c, normal, r, tint):
        c, normal = V(c), V(normal).normalized()
        e1 = normal.orthogonal().normalized()
        e2 = normal.cross(e1)
        for k in range(7):
            q = 2 * math.pi * k / 7
            radial, tang = e1 * math.cos(q) + e2 * math.sin(q), e2 * math.cos(q) - e1 * math.sin(q)
            d = (radial + normal * .28).normalized()
            m.blade(c + radial * r * .12, d, tang, tang.cross(d) * (1 if tang.cross(d).dot(normal) > 0 else -1), r,
                    r * .8, tints[tint], [(.3, .7), (.72, 1.0)], bend=0, curl=-normal * .12)
        m.ball(c + normal * r * .12, r * .3, pollen, axis=normal, flat=.7, sides=7, rings=3)

    def leaflet(m, p, d, up, l):
        d, up = V(d).normalized(), V(up)
        n = d.cross(up).normalized()
        m.blade(p, d, n, n.cross(d), l, l * .55, leaf, [(.3, .85), (.7, .8)], bend=rand(-.1, .1), curl=up * .15)

    def garland(half, turns, starts, blooms, size):
        """Lianes enroulees autour d'une boite (demi-tailles half) + fleurs et feuilles sur ses faces."""
        m = Mesh()
        hx, hy, hz = half

        def wrap(q, z, out):
            c, s = math.cos(q), math.sin(q)
            k = 1 / (abs(c) ** 24 + abs(s) ** 24) ** (1 / 24)
            return V(((hx + out) * c * k, (hy + out) * s * k, z))
        for k in range(starts):
            q0, sign, n = 2 * math.pi * k / starts + .4, (1, -1)[k % 2], int(28 * turns)
            path = [wrap(q0 + sign * 2 * math.pi * turns * i / n, hz * (1.9 * i / n - .95), .045) for i in range(n + 1)]
            tube(m, path, .045, ref=Z)
            for i in range(2, n - 1, 5):
                out = V((path[i].x / hx ** 2, path[i].y / hy ** 2, 0)).normalized()
                leaflet(m, path[i], out * .7 + Z * rand(-.6, .8) + out.cross(Z) * rand(-.8, .8), out, size * rand(.9, 1.4))
        placed, tries = [], 0
        while len(placed) < blooms and tries < 4000:
            tries += 1
            f = random.choice((0, 0, 1, 1, 2, 3))  # avant et arriere plus fleuris que les cotes
            z = rand(-.85, .85) * hz
            if f < 2:
                nrm, p = V((0, (-1, 1)[f], 0)), V((rand(-.8, .8) * hx, (-1, 1)[f] * hy, z))
            else:
                nrm, p = V(((-1, 1)[f - 2], 0, 0)), V(((-1, 1)[f - 2] * hx, rand(-.7, .7) * hy, z))
            r = size * rand(.8, 1.35)
            if all((p - o).length > (r + ro) * 1.05 for o, ro in placed):
                placed.append((p, r))
                flower(m, p + nrm * .09, nrm + V((rand(-.25, .25), rand(-.25, .25), rand(-.1, .3))), r, len(placed) % 3)
        return m

    bras = Mesh()  # longueur 1 ; cotes alternees = fibres
    n, sec = 24, []
    for k in range(n):
        q = 2 * math.pi * k / n
        c, s = math.cos(q), math.sin(q)
        r = .5 / (abs(c) ** 8 + abs(s) ** 8) ** (1 / 8) * (1 if k % 2 else .9)
        sec.append((c * r, s * r))
    ys = [0, -.004, -.05, -.15, -.35, -.65, -.9, -.992, -1]
    bras.loft([(0, y, 0) for y in ys], [0, .96, 1, .97, .92, .92, .96, .9, 0], arm, section=sec)
    for q0 in (0, math.pi):
        pts = [(.57 * math.cos(q0 + 9 * i / 22), -.02 - .95 * i / 22, .57 * math.sin(q0 + 9 * i / 22)) for i in range(23)]
        tube(bras, pts, .05, ref=Y)
    main = Mesh()  # poing noir pris dans des lianes griffues
    main.loft([(0, .1, 0), (0, .05, 0), (0, -.5, 0), (0, -.62, 0), (0, -.66, 0)], [0, .4, .4, .3, 0], dark, section=BLOCK)
    for k in range(6):
        q = 2 * math.pi * k / 6 + .3
        d = V((math.cos(q), 0, math.sin(q)))
        side = Y.cross(d)
        pts = [d * r + Y * y + side * w for r, y, w in
               ((.3, .1, 0), (.42, .02, 0), (.6, -.25, .08), (.66, -.6, .12), (.5, -.95, .08), (.22, -1.15, 0), (.1, -1.2, 0))]
        main.loft(pts, [0, .1, .1, .085, .065, .04, 0], vine, sides=6)
        for i in (2, 3, 4):
            spikes(main, pts[i], pts[i] + d * .2 - Y * .1, .035, dark)
    for y, r in ((-.1, .47), (-.42, .5)):
        pts = [(r * math.cos(6.0 * i / 14), y + rand(-.05, .05), r * math.sin(6.0 * i / 14)) for i in range(15)]
        tube(main, pts, .055, ref=Y)
    sol = Mesh()  # touffe au sol, +Z = normale
    for k in range(5):
        q, l = 2 * math.pi * k / 5 + rand(-.3, .3), rand(.9, 1.5)
        turn = rand(-1.1, 1.1)
        pts = [V((l * t * math.cos(q + turn * t), l * t * math.sin(q + turn * t), .03 + .1 * math.sin(3.1 * t) + (.25 * (t - .8) if t > .8 else 0)))
               for t in (i / 9 for i in range(10))]
        tube(sol, pts, .045)
        for i in (3, 6):
            leaflet(sol, pts[i], V((rand(-1, 1), rand(-1, 1), .5)), Z, rand(.22, .34))
        r = l * rand(.35, .8)
        base = V((r * math.cos(q + .6), r * math.sin(q + .6), 0))
        top = base + V((rand(-.06, .06), rand(-.06, .06), rand(.18, .4)))
        tube(sol, [base - Z * .02, base, base.lerp(top, .6), top], .025, sides=4)
        flower(sol, top, Z + V((rand(-.3, .3), rand(-.3, .3), 0)), rand(.16, .24), k % 3)
    bud = Mesh()
    bud.ball((0, 0, 0), .17, flat_uv, sides=10, rings=6)
    mat = material("Lianes", a.save("Lianes_Color", os.path.join(DIR, "Lianes_Color.png")), rough=.7)
    neon = material("NeonVert", color=(.03, .9, .2), emit=.8)
    return [("Bras", bras, mat, False), ("Main", main, mat, False), ("Sol", sol, mat, False), ("Bourgeon", bud, neon, True),
            ("FleursTorse", garland((1, .5, 1), 1.4, 3, 15, .2), mat, False),
            ("FleursMembre", garland((.5, .5, .5), 1.0, 1, 5, .17), mat, False)]


# ---------- construction, controle, export, relecture ----------
data, total_failed = [f"local THIGH, SHIN = {THIGH}, {SHIN}", "local PIECES: { [string]: Piece } = {"], []
for seed, (title, builder) in enumerate((("Araignee", araignee), ("Laser", laser), ("Lianes", lianes))):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "NONE"
    random.seed(40 + seed)
    DIR = os.path.join(OUT, title)
    os.makedirs(DIR, exist_ok=True)
    objs, x, tris = [], 10, 0  # a cote de l'apercu, qui est a l'origine
    for name, mesh, mat, smooth in builder():
        ob = mesh.build(name, mat, (0, 0, 0), smooth=smooth)
        xs = [c[0] for c in ob.bound_box]
        x -= min(xs)
        ob.location.x = x  # pieces rangees cote a cote ; le script Roblox les replace
        x += max(xs) + .8
        objs.append(ob)
    bpy.context.view_layer.update()
    for ob in objs:
        ok, fails, rep = lf.gate(ob, "weapon")
        tris += rep["tris"]
        size, off = rbx_box(ob)
        print(f"GATE {title:9s}{ob.name:13s} tris={rep['tris']:5d} taille={tuple(round(s, 2) for s in size)} {'OK' if ok else fails}")
        total_failed += [] if ok else [ob.name]
        data.append(f"\t{ob.name} = {{ size = {luau_vec(size)}, offset = {luau_vec(off)} }},")
    print(f"TOTAL {title} {tris} tris")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(DIR, f"{title}_Mutation.blend"), check_existing=False)
    mutlib.export_fbx(objs, os.path.join(DIR, f"{title}_Mutation.fbx"))
    want = {ob.name: rbx_box(ob)[0] for ob in objs}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(DIR, f"{title}_Mutation.fbx"))
    bpy.context.view_layer.update()
    got = {}
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        got[o.name] = V([max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)])
    assert set(got) == set(want), set(got) ^ set(want)
    for k, (sx, sy, sz) in want.items():
        assert (got[k] - V((sx, sz, sy))).length < 3e-3, (k, got[k], want[k])
    print(f"FBX {title} OK : {len(got)} pieces relues, tailles exactes")
data.append("}")
print("ECHECS", total_failed)

lua = os.path.join(OUT, "src", "client", "Mutations.client.luau")
if os.path.exists(lua):
    txt = open(lua, encoding="utf-8").read()
    txt, k = re.subn(r"(-- DATA BEGIN[^\n]*\n).*?(-- DATA END)", lambda mm: mm[1] + "\n".join(data) + "\n" + mm[2], txt, flags=re.S)
    assert k == 1, "marqueurs DATA introuvables"
    open(lua, "w", encoding="utf-8", newline="\n").write(txt)
