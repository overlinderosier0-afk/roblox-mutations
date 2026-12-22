# Squelette + animations des 4 mutations (30 images/s), avec les memes poses que les scripts Luau.
# blender -b --factory-startup --python animations.py -- [Ailes Araignee Laser Lianes] [--planche <dossier>] [--video]
# Ecrit Animations/<X>/ : un FBX par animation, un .blend (lecture = toutes les animations a la suite), un .mp4.
#
# Un os Roblox ne change pas de taille. Chaque piece qui s'etire a donc un os pivot, plus un os par axe etire :
# le poids d'un sommet est proportionnel a sa position sur l'axe, et l'os recule ou avance. Resultat : exactement l'etirement.
import bpy, math, os, re, sys
import numpy as np
from mathutils import Matrix, Vector

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(SRC)
sys.path.insert(0, SRC)
from mutations_preview import C, T, R, V, ramp, ease, spider, laser, vines, studio
from mutlib import material

FPS = 30
G = T(0, -3, 0)  # les poses ont le sol a y = 0 ; ici l'origine est le centre du torse d'un R6 debout
DECOR = {"Sol", "Brulure"}  # traces au sol : dans le .blend et la video, pas dans les FBX
LIMBS = {"ra": "Right Arm", "la": "Left Arm", "rl": "Right Leg", "ll": "Left Leg"}
SEGS = [(m[0], *map(float, m[1:])) for m in re.findall(
    r'name = "(\w+)", len = ([\d.]+), raise = (-?[\d.]+), fold = (-?[\d.]+), flap = ([\d.]+), bone = ([\d.]+), feather = ([\d.]+)',
    open(os.path.join(OUT, "src", "client", "AilesMutation.client.luau"), encoding="utf-8").read())]
assert len(SEGS) == 3
sin, cos, TAU = math.sin, math.cos, 2 * math.pi


# ---------- enregistrement des poses ----------
class Rec:
    """Meme interface que Stage (mutations_preview) : note les poses au lieu de les afficher."""

    def clear(self):
        self.items, self.n = {}, {}

    def show(self, name, cf, scale):
        k = self.n[name] = self.n.get(name, -1) + 1
        if min(scale) >= .02:
            self.items[name, k] = (G @ cf, tuple(scale))

    def avatar(self, torso, right=None, left=None, neck=None, hide=()):
        i = Matrix()
        j = lambda name, rot=None: (rot or i) @ self.extra.get(name, i)
        head = torso @ T(0, 1, 0) @ j("neck", neck) @ T(0, .5, 0)
        ra = torso @ T(1, .5, 0) @ j("ra", right) @ T(.5, -.5, 0)
        la = torso @ T(-1, .5, 0) @ j("la", left) @ T(-.5, -.5, 0)
        hips = [torso @ T(x, -1, 0) for x in (.5, -.5)]
        if self.upright:  # le torse se penche, les jambes restent droites
            hips = [Matrix.Translation(h.translation) for h in hips]
        rl, ll = (h @ T(0, -1, 0) for h in hips)
        self.body = {n: G @ m for n, m in (("HumanoidRootPart", T(0, 3, 0)), ("Torso", torso), ("Head", head), ("Right Arm", ra),
                                          ("Left Arm", la), ("Right Leg", rl), ("Left Leg", ll))}
        self.hide = {LIMBS[h] for h in hide}
        return head, ra, la, rl, ll

    def record(self, n, pose):
        frames = []
        for f in range(n + 1):
            self.extra, self.upright = {}, True
            pose(self, f)
            frames.append((self.items, self.body, self.hide))
        return frames


CURVES = {"doux": lambda x: x * x * (3 - 2 * x), "sec": lambda x: x ** 3,
          "ressort": lambda x: 1 + (x - 1) ** 2 * (2.70158 * (x - 1) + 1.70158)}


def seq(f, first, *keys):
    """Valeur a l'image f. first = (image, valeur), puis (image, valeur, courbe d'arrivee)."""
    f0, v0 = first
    for f1, v1, curve in keys:
        if f <= f1:
            x = CURVES[curve](max(f - f0, 0) / (f1 - f0))
            return tuple(np.add(v0, np.subtract(v1, v0) * x)) if isinstance(v1, tuple) else v0 + (v1 - v0) * x
        f0, v0 = f1, v1
    return v0


def bow(pitch=0, yaw=0, roll=0, dy=0):
    """Torse penche autour des hanches (pitch negatif = vers l'avant, yaw positif = vers la gauche)."""
    return T(0, 2 + dy, 0) @ R(yaw, "Y") @ R(pitch, "X") @ R(roll, "Z") @ T(0, 1, 0)


def arms(st, spread, lift=0):
    st.extra["ra"], st.extra["la"] = (R(s * spread, "Z") @ R(lift, "X") for s in (1, -1))


# ---------- Ailes ----------
def wings(st, t, phase, torso, gust=lambda i: 0, sweep=0):
    st.clear()
    head = st.avatar(torso)[0]
    opened = ease(t, 5.6, 6.3)
    for pre, side in (("L", -1), ("R", 1)):
        cf = torso @ T(side * .34, .6, .5) @ R(-side * (20 + sweep), "Y")
        for i, (name, length, up, fold, flap, t_bone, t_feather) in enumerate(SEGS):
            b, w = ease(t, t_bone, t_bone + .6), ease(t, t_feather, t_feather + 1.4)
            cf = cf @ R(side * (fold + (up - fold) * opened + flap * opened * sin(phase - i * .7) + gust(i)), "Z")
            st.show(f"{pre}_{name}_Bone", cf, (b, 1, 1))
            st.show(f"{pre}_{name}_Feathers", cf, (w, w, w) if i == 2 else (1, w, w))
            cf = cf @ T(side * length * b, 0, 0)
    halo = head @ T(0, 1.15, 0) @ R(math.degrees(t), "Y")
    st.show("Halo", halo, (min(ease(t, 0, .6), 1 - opened),) * 3)
    st.show("HaloThorns", halo, (min(ease(t, 1.5, 2), 1 - opened),) * 3)


def ailes_apparition(st, f):
    t = f / FPS
    hurt = ramp(t, 1.6, 2) * (1 - ramp(t, 5.4, 5.7))
    st.extra["neck"] = R(seq(f, (42, 0), (60, -24, "doux"), (165, -30, "doux"), (188, 24, "ressort"), (216, 0, "doux")), "X")
    arms(st, seq(f, (42, 0), (60, 8, "doux"), (165, 5, "doux"), (187, 75, "ressort"), (216, 0, "doux")),
         seq(f, (42, 0), (60, 42, "doux"), (165, 50, "doux"), (187, 0, "ressort"), (216, 0, "doux")))
    jolt = sum(9 * math.exp(-7 * (t - b)) * sin(26 * (t - b)) for *_, b, _ in SEGS if t >= b)  # une secousse par os qui perce
    pitch = seq(f, (42, 0), (60, -20, "doux"), (150, -24, "doux"), (168, -34, "doux"), (187, 12, "ressort"), (216, 0, "doux"))
    wings(st, t, TAU * (f - 216) / 48, bow(pitch + jolt * (1 - ramp(t, 5, 5.4)) + hurt * sin(t * 31), 0, hurt * 1.2 * sin(t * 23)))


def ailes_repos(st, f):
    a = TAU * f / 48
    arms(st, 4 * (1 - cos(a)) / 2)
    st.extra["neck"] = R(-2 * sin(a), "X")
    wings(st, 99, a, bow(-1.5 * sin(a)))


def ailes_attaque(st, f):
    up, down = (20, 12, 8), (-6, -18, -14)
    gust = lambda i: seq(f - 2 * i, (0, 0), (16, up[i], "doux"), (23, down[i], "sec"), (29 - 2 * i, down[i], "doux"), (56, 0, "ressort"))
    sweep = seq(f, (0, 0), (17, 22, "doux"), (25, -62, "sec"), (29, -62, "doux"), (60, 0, "doux"))
    pitch = seq(f, (0, 0), (17, 12, "doux"), (24, -12, "sec"), (29, -12, "doux"), (60, 0, "doux"))
    arms(st, seq(f, (0, 0), (17, 28, "doux"), (25, 48, "sec"), (29, 48, "doux"), (60, 0, "doux")),
         seq(f, (0, 0), (17, -20, "doux"), (25, -45, "sec"), (29, -45, "doux"), (60, 0, "doux")))
    st.extra["neck"] = R(-pitch * .6, "X")
    wings(st, 99, 0, bow(pitch), gust, sweep)


# ---------- Araignee ----------
def araignee_apparition(st, f):
    t = f / FPS
    height = seq(f, (138, 3), (146, 2.6, "doux"), (168, 5, "ressort"))
    roll = seq(f, (22, 0), (32, -11, "ressort"), (90, -6, "doux"), (100, 9, "ressort"), (114, -5, "doux"), (128, 3, "doux"), (150, 0, "doux"))
    pitch = seq(f, (10, 0), (24, -8, "doux"), (34, 6, "ressort"), (92, -4, "doux"), (138, -14, "doux"), (168, 0, "ressort"))
    shiver = 1.6 * (ramp(t, .2, .7) * (1 - ramp(t, .9, 1.3)) + ramp(t, 2.8, 3.2) * (1 - ramp(t, 4.2, 4.6)))
    st.extra["neck"] = R(seq(f, (10, 0), (24, -22, "doux"), (36, 14, "ressort"), (138, -26, "doux"), (170, 0, "ressort")), "X")
    st.extra["la"] = R(-seq(f, (24, 0), (34, 45, "ressort"), (80, 12, "doux"), (120, 0, "doux")), "Z")
    spider(st, t, torso=T(0, height, 0) @ R(pitch + shiver * sin(t * 40), "X") @ R(roll + shiver * sin(t * 33), "Z"))


def araignee_repos(st, f):
    a = TAU * f / 90
    tap = max(0, seq(f, (46, 0), (54, .9, "doux"), (59, 0, "sec"), (65, .6, "doux"), (69, 0, "sec")))  # tic : une patte tapote
    st.extra["neck"] = R(seq(f, (40, 0), (47, 14, "ressort"), (70, 14, "doux"), (80, 0, "doux")), "Y") @ R(-3 * sin(a), "X")
    spider(st, 6, [(0, 0, 0), (0, tap, -tap * .3), (0, 0, 0), (0, 0, 0)], T(0, 5 + .14 * sin(a), 0) @ R(1.6 * sin(a), "Z"))


STRIDE, WALK = 3.0, 20  # studs par appui, images par cycle


def araignee_marche(st, f):
    feet = []
    for i in range(4):
        u = (f / WALK + (0 if i in (0, 3) else .5)) % 1  # les diagonales alternent, comme dans le script
        x = CURVES["doux"](max(0, 2 * u - 1))
        feet.append((0, .95 * sin(math.pi * x), STRIDE * (2 * u - .5 if u < .5 else .5 - x)))
    a = TAU * f / WALK
    st.extra["neck"] = R(4 + 2 * cos(2 * a), "X")
    spider(st, 6, feet, T(0, 4.6 + .1 * cos(2 * a), 0) @ R(-4, "X") @ R(2.2 * sin(a), "Z") @ R(2 * cos(a), "Y"))


def araignee_attaque(st, f):
    feet = [(0, 0, 0)] * 4
    for i, side in ((0, 1), (1, -1)):  # les deux pattes avant, la gauche 2 images apres
        feet[i] = seq(f - 2 * i, (0, (0, 0, 0)), (17, (-1.4 * side, 7.2, -.8), "doux"), (25, (-2.9 * side, .1, -2.7), "sec"),
                      (29 - 2 * i, (-2.9 * side, .1, -2.7), "doux"), (42, (-1.4 * side, 1.6, -1.2), "doux"), (54, (0, 0, 0), "doux"))
    pitch = seq(f, (0, 0), (18, 20, "doux"), (26, -15, "sec"), (29, -15, "doux"), (60, 0, "ressort"))
    y, z = seq(f, (0, (5, 0)), (18, (5.5, .5), "doux"), (26, (4.4, -.8), "sec"), (29, (4.4, -.8), "doux"), (60, (5, 0), "doux"))
    st.extra["neck"] = R(-pitch * .8, "X")
    spider(st, 6, feet, T(0, y, z) @ R(pitch, "X"))


# ---------- Laser ----------
def shaker(t, amp):
    calls = iter(range(99))

    def jitter():
        k = next(calls)
        return R(amp * sin(t * 47 + k * 2.1), "X") @ R(amp * sin(t * 39 + k * 4.7), "Y") @ R(amp * sin(t * 53 + k * 1.3), "Z")
    return jitter


def laser_apparition(st, f):
    t = f / FPS
    amp = (0 if t > 4.4 else 1.7 if t > 2.55 else 8 if t > 1.4 else 2.3) * ramp(t, 0, .4)
    pitch = seq(f, (0, 0), (18, -18, "doux"), (70, -26, "doux"), (78, 14, "ressort"), (120, 10, "doux"), (146, 0, "doux"))
    laser(st, t, torso=bow(pitch + amp * .4 * sin(t * 43), 0, amp * .5 * sin(t * 37)), jitter=shaker(t, amp), spin=f * 48,
          flick=1 + .12 * sin(f * 2.4))


def laser_repos(st, f):
    a = TAU * f / 90
    tic = seq(f, (52, 0), (55, 1, "ressort"), (59, -.6, "doux"), (66, 0, "doux"))  # tic : la tete sursaute
    st.extra["neck"] = R(10 * tic, "Y") @ R(5 * tic - 2 * sin(a), "X")
    arms(st, 2.5 * (1 - cos(a)))
    laser(st, 99, torso=bow(-1.8 * sin(a)), eye=1 + .025 * sin(3 * a))


def laser_attaque(st, f):
    x = seq(f, (18, -6), (48, 6, "doux"))  # balayage de droite a gauche
    aim = lambda x: (x, .05, -13 - 1.5 * cos(x * .25))
    gain = seq(f, (17, 0), (19, 1, "doux"), (48, 1, "doux"), (51, 0, "doux"))
    follow = seq(f, (0, 0), (15, 1, "doux"), (50, 1, "doux"), (66, 0, "doux"))
    pitch = seq(f, (0, 0), (15, 9, "doux"), (19, -9, "sec"), (48, -7, "doux"), (66, 0, "ressort"))
    look = seq(f, (0, 0), (15, 16, "doux"), (19, -10, "sec"), (48, -10, "doux"), (66, 0, "doux"))
    st.extra["neck"] = R(follow * math.degrees(math.atan2(-x, 13)) * .8, "Y") @ R(look, "X")
    arms(st, seq(f, (0, 0), (15, 14, "doux"), (19, 34, "sec"), (48, 30, "doux"), (66, 0, "doux")),
         seq(f, (0, 0), (15, 12, "doux"), (19, -28, "sec"), (48, -24, "doux"), (66, 0, "doux")))
    shake = gain * sin(f * 2.9)
    trail = [aim(seq(k, (18, -6), (48, 6, "doux"))) for k in range(20, min(f, 48) + 1, 2)]
    laser(st, 99, aim(x) if gain else None, [(p[0], .02, p[2]) for p in trail], bow(pitch + .8 * shake), spin=f * 48,
          flick=1 + .12 * sin(f * 2.4), eye=1 + .05 * seq(f, (0, 0), (15, 1, "doux"), (50, 1, "doux"), (66, 0, "doux")), gain=gain)


# ---------- Lianes ----------
AROUND = [(cos(i * 2.4) * (1 + i * .45), 0, sin(i * 2.4) * (1 + i * .45)) for i in range(1, 8)]


def lianes_apparition(st, f):
    t = f / FPS
    st.upright = t > 3.3
    st.extra["la"] = R(-seq(f, (0, 0), (12, 70, "doux"), (66, 60, "doux"), (100, 0, "doux")), "Z")
    st.extra["ra"] = (R(seq(f, (0, 0), (12, 70, "doux"), (66, 60, "doux"), (100, 0, "doux")), "Z")
                      @ R(seq(f, (106, 0), (130, 100, "ressort"), (156, 0, "doux")), "X"))
    st.extra["neck"] = R(seq(f, (0, 0), (15, 25, "doux"), (60, 10, "doux"), (99, -14, "doux"), (128, 10, "ressort"), (156, 0, "doux")), "X")
    lean = seq(f, (100, 0), (128, 6, "ressort"), (156, 0, "doux"))
    grown = [((p, .9 * ramp(t, .4 + i * .15, .9 + i * .15))) for i, p in enumerate(AROUND, 1)]
    vines(st, t, patches=grown, root=bow(lean), pulse=1 + .12 * sin(t * 5) * (1 - ramp(t, 4.8, 5.2)))


def lianes_repos(st, f):
    a = TAU * f / 90
    st.extra["ra"] = R(7 * sin(a), "X") @ R(3 * (1 - cos(a)), "Z")
    st.extra["la"] = R(-4 * sin(a), "X") @ R(-1.5 * (1 - cos(a)), "Z")
    st.extra["neck"] = R(-3 * sin(a), "X") @ R(2 * sin(2 * a), "Z")
    vines(st, 99, root=bow(-1.8 * sin(a), 0, 1.2 * sin(a)), pulse=1 + .12 * sin(3 * a), patches=[(p, .9) for p in AROUND])


def lianes_attaque(st, f):
    swing = seq(f, (0, 0), (18, -75, "doux"), (25, 85, "sec"), (29, 85, "doux"), (58, 0, "doux"))
    reach = seq(f, (18, 0), (27, 1, "sec"), (29, 1, "doux"), (52, 0, "doux"))
    pitch = seq(f, (0, 0), (18, 7, "doux"), (26, -14, "sec"), (29, -14, "doux"), (60, 0, "ressort"))
    yaw = seq(f, (0, 0), (18, -28, "doux"), (26, 24, "sec"), (29, 24, "doux"), (60, 0, "doux"))
    st.extra["ra"] = R(swing, "X")
    st.extra["la"] = R(-.35 * swing, "X")
    st.extra["neck"] = R(-.8 * yaw, "Y") @ R(-.6 * pitch, "X")
    vines(st, 99, (.8, 3.4, -13), [(p, .9) for p in AROUND], bow(pitch, yaw), reach)


# (nombre d'images, boucle, pose, camera en axes Roblox : position, cible, focale)
CLIPS = {
    "Ailes": {
        "Apparition": (216, False, ailes_apparition, ((7, 7.5, 16), (0, 4.6, 0), 30)),
        "Repos": (48, True, ailes_repos, ((6, 6, -17), (0, 4.6, 0), 28)),
        "Attaque": (60, False, ailes_attaque, ((13, 7, -14), (0, 4.4, -1), 27))},
    "Araignee": {
        "Apparition": (180, False, araignee_apparition, ((9, 8, -15), (.3, 2.8, 0), 31)),
        "Repos": (90, True, araignee_repos, ((8, 7, -13), (0, 3, 0), 30)),
        "Marche": (WALK, True, araignee_marche, ((13, 6, -9), (0, 3, 0), 30)),
        "Attaque": (60, False, araignee_attaque, ((14, 7, -13), (0, 4.6, -1.5), 27))},
    "Laser": {
        "Apparition": (156, False, laser_apparition, ((4, 5, -12), (0, 4.6, 0), 32)),
        "Repos": (90, True, laser_repos, ((3, 4.8, -8), (0, 3.8, 0), 38)),
        "Attaque": (66, False, laser_attaque, ((9, 7, 5), (.5, 2, -6), 25))},
    "Lianes": {
        "Apparition": (156, False, lianes_apparition, ((5, 6, -11), (0, 2.4, 0), 36)),
        "Repos": (90, True, lianes_repos, ((4, 5, -10), (0, 2.8, 0), 38)),
        "Attaque": (60, False, lianes_attaque, ((14, 6.5, -6), (0, 3, -4.6), 27))},
}
SOURCE = {n: f"{n}/{n}_Mutation.blend" for n in CLIPS} | {"Ailes": "Ailes_Mutation.blend"}
HOLDS = {"Repos": 2, "Marche": 5}  # repetitions dans la demonstration


# ---------- squelette ----------
def parent_of(name, k):
    if name[:2] in ("L_", "R_"):
        side, seg, kind = name.split("_")
        before = {"Arm": "Torso", "Fore": f"{side}_Arm_Bone", "Hand": f"{side}_Fore_Bone"}
        return before[seg] if kind == "Bone" else f"{side}_{seg}_Bone"
    return {"Tibia": f"Cuisse_{k + 1}", "Main": "Bras", "FleursMembre": ("Left Arm", "Right Leg", "Left Leg")[k // 2 % 3],
            "Impact": "HumanoidRootPart"}.get(name, "Head" if name in ("Yeux", "Eclats", "Rayon", "Halo", "HaloThorns") else "Torso")


to_b = lambda cf: C @ cf @ C  # repere Roblox -> Blender
axes_b = lambda s: np.array((s[0], s[2], s[1]))


class Group:
    """Pieces qui bougent toujours ensemble : un os pivot + un os par axe etire."""

    def __init__(self, key, cf, s0, track):
        self.keys, self.cf, self.s0, self.track = [key], cf, {key: s0}, track

    def same(self, track):
        return all((a is None) == (b is None) and (a is None or (np.allclose(a[0], b[0], atol=1e-5) and np.allclose(a[1], b[1], atol=1e-5)))
                   for a, b in zip(self.track, track))


def build(title, frames):
    pieces = {o.name: o for o in bpy.context.scene.objects if o.type == "MESH" and not o.name.endswith("_pose")}
    rest_items, rest_body, _ = frames["Repos"][0]
    every = [fr for clip in frames.values() for fr in clip]
    counts, groups = {}, []
    for key in sorted({k for fr in every for k in fr[0] if k[0] not in DECOR}):
        counts[key[0]] = counts.get(key[0], 0) + 1
        cf, s0 = rest_items.get(key) or (next(fr[0][key][0] for fr in every if key in fr[0]), (1, 1, 1))
        s0 = axes_b(s0)
        track = [(np.array(fr[0][key][0]), axes_b(fr[0][key][1]) / s0) if key in fr[0] else None for fr in every]
        for g in groups:
            if np.allclose(np.array(g.cf), np.array(cf), atol=1e-5) and g.same(track):
                g.keys.append(key)
                g.s0[key] = s0
                break
        else:
            groups.append(Group(key, cf, s0, track))

    chunks = {}  # par materiau : sommets, faces, uv, poids, instance
    for g in groups:
        name, k = g.keys[0]
        g.name, g.parent = (f"{name}_{k + 1}" if counts[name] > 1 else name), parent_of(name, k)
        local = {key: np.array([v.co for v in pieces[key[0]].data.vertices]) * g.s0[key] for key in g.keys}
        points = np.concatenate(list(local.values()))
        g.axes = [a for a in range(3) if any(tr is not None and abs(tr[1][a] - 1) > 1e-4 for tr in g.track)]
        g.lo = np.where([a in g.axes for a in range(3)], points.min(0), 0)
        g.span = float((points - g.lo)[:, g.axes].sum(1).max()) if g.axes else 1
        if any(tr is None for tr in g.track):  # piece cachee : aplatie sur une ligne, ou assez petite pour tenir dans le torse
            flat = np.abs(np.where([a in g.axes for a in range(3)], 0, points)).max(0)
            assert len(g.axes) >= 2 or flat.max() < .5, (g.name, flat)
        m = np.array(to_b(g.cf))
        g.center = m[:3, :3] @ points.mean(0) + m[:3, 3]
        for key, pts in local.items():
            me = pieces[key[0]].data
            c = chunks.setdefault(me.materials[0].name, dict(v=[], f=[], uv=[], smooth=[], w=[], key=[]))
            base = len(c["v"])
            c["v"] += [tuple(p) for p in pts @ m[:3, :3].T + m[:3, 3]]
            c["key"] += [(key, i) for i in range(len(pts))]
            for p in pts:
                w = {f"{g.name}_Etire{'XYZ'[a]}": (p[a] - g.lo[a]) / g.span for a in g.axes}
                c["w"].append({g.name: 1 - sum(w.values()), **w})
            uv = me.uv_layers[0].data if me.uv_layers else None
            for poly in me.polygons:
                c["f"].append([base + i for i in poly.vertices])
                c["uv"].append([tuple(uv[i].uv) if uv else (0, 0) for i in poly.loop_indices])
                c["smooth"].append(poly.use_smooth)

    # os
    arm = bpy.data.armatures.new(f"{title}_SqueletteData")
    rig = bpy.data.objects.new(f"{title}_Squelette", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, head, tail, parent):
        b = arm.edit_bones.new(name)
        b.head, b.tail, b.use_deform = head, tail, name != "HumanoidRootPart"
        b.parent = arm.edit_bones[parent] if parent else None
    bone("HumanoidRootPart", (0, 0, 0), (0, .5, 0), None)
    torso = rest_body["Torso"]
    at = lambda m, *p: C @ (m @ V(p))
    bone("Torso", at(torso, 0, -1, 0), at(torso, 0, 1, 0), "HumanoidRootPart")
    for n, top in (("Head", None), ("Right Arm", 1), ("Left Arm", -1), ("Right Leg", .5), ("Left Leg", -.5)):
        joint = at(torso, 0, 1, 0) if n == "Head" else at(torso, top, .5 if "Arm" in n else -1, 0)
        bone(n, joint, at(rest_body[n], 0, .5 if n == "Head" else -1, 0), "Torso")
    waiting = list(groups)
    while waiting:
        g = next(g for g in waiting if g.parent in arm.edit_bones)
        waiting.remove(g)
        m = to_b(g.cf)
        way = Vector(g.center) - m.translation
        bone(g.name, m.translation, m.translation + (way.normalized() if way.length > .05 else m.col[2].xyz) * max(.3, min(2, way.length)), g.parent)
        for a in g.axes:
            bone(f"{g.name}_Etire{'XYZ'[a]}", m.translation, m.translation + m.col[a].xyz * .35, g.name)
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"

    meshes = {}
    for mat, c in chunks.items():
        me = bpy.data.meshes.new(f"{title}_Maillage_{mat}")
        me.from_pydata(c["v"], [], c["f"])
        layer = me.uv_layers.new(name="UVMap")
        layer.data.foreach_set("uv", np.array([x for f in c["uv"] for p in f for x in p], dtype=np.float32))
        me.polygons.foreach_set("use_smooth", c["smooth"])
        me.materials.append(bpy.data.materials[mat])
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = rig
        ob.modifiers.new("Squelette", "ARMATURE").object = rig
        for i, w in enumerate(c["w"]):
            for n, x in w.items():
                if x > 1e-5:
                    (ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)).add([i], x, "REPLACE")
        meshes[ob.name] = (ob, c["key"], {k: np.array([v.co for v in pieces[k[0]].data.vertices]) for k, _ in c["key"]})
    return rig, groups, meshes, pieces


def animate(rig, title, clip, frames, loop, groups, rest_body):
    rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    n = len(frames)
    data = {b.name: np.zeros((n, 7)) for b in rig.data.bones}
    for f, (items, body, _) in enumerate(frames):
        pose = {p: to_b(m @ rest_body[p].inverted()) @ rest[p] for p, m in body.items()}
        for g in groups:
            back = to_b(g.cf).inverted()
            if g.keys[0] in items:
                cf, s = items[g.keys[0]]
                m, r = to_b(cf), axes_b(s) / g.s0[g.keys[0]]
            else:  # cachee dans le torse
                m, r = to_b(Matrix.Translation(body["Torso"].translation) @ g.cf.to_3x3().to_4x4()), np.zeros(3)
            shrink = np.array([1 - r[a] if a in g.axes else 0 for a in range(3)])
            m = m @ Matrix.Translation(-shrink * g.lo)
            pose[g.name] = m @ back @ rest[g.name]
            for a in g.axes:
                name = f"{g.name}_Etire{'XYZ'[a]}"
                pose[name] = m @ Matrix.Translation([-shrink[a] * g.span if a == k else 0 for k in range(3)]) @ back @ rest[name]
        for b in rig.data.bones:
            local = pose[b.name] if not b.parent else pose[b.parent.name].inverted() @ pose[b.name]
            basis = (rest[b.name] if not b.parent else rest[b.parent.name].inverted() @ rest[b.name]).inverted() @ local
            q = np.array(basis.to_quaternion())
            if f and np.dot(q, data[b.name][f - 1, 3:]) < 0:
                q = -q
            data[b.name][f] = (*basis.translation, *q)
    act = bpy.data.actions.new(f"{title}_{clip}")
    act.use_fake_user = act.use_frame_range = True
    act.frame_start, act.frame_end, act.use_cyclic = 0, n - 1, loop
    rig.animation_data_create().action = act
    for name, values in data.items():
        for col in range(7):
            path = f'pose.bones["{name}"].' + ("location" if col < 3 else "rotation_quaternion")
            fc = act.fcurve_ensure_for_datablock(rig, path, index=col if col < 3 else col - 3)
            fc.keyframe_points.add(n)
            fc.keyframe_points.foreach_set("co", np.stack([np.arange(n), values[:, col]], 1).ravel())
            fc.keyframe_points.foreach_set("interpolation", [1] * n)  # une cle par image : la courbe est deja dans les valeurs
            fc.update()
    return act


def export(rig, meshes, path, n, take):
    s = bpy.context.scene
    s.frame_start, s.frame_end, s.name = 0, n, take  # Blender nomme l'animation du FBX d'apres la scene
    s.frame_set(0)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in [rig] + [m[0] for m in meshes.values()]:
        ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", colors_type="NONE", add_leaf_bones=False,
                             bake_anim=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_simplify_factor=0, path_mode="COPY", embed_textures=True)


def expected(frame, keys, verts):
    """Positions que donnerait l'etirement du script Luau ; None = piece cachee."""
    out = np.full((len(keys), 3), np.nan)
    cache = {k: (np.array(to_b(frame[0][k][0])), axes_b(frame[0][k][1])) for k in {k for k, _ in keys} if k in frame[0]}
    for row, (k, i) in enumerate(keys):
        if k in cache:
            m, s = cache[k]
            out[row] = m[:3, :3] @ (verts[k][i] * s) + m[:3, 3]
    return out


def curves_of(act):
    return [fc for layer in act.layers for st in layer.strips for bag in st.channelbags for fc in bag.fcurves]


def verify(path, title, clip, frames, checks, bones):
    """Reimporte le FBX dans une scene vide et compare chaque sommet au mouvement voulu."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = FPS
    bpy.ops.import_scene.fbx(filepath=path, anim_offset=0)
    rig = next(o for o in s.objects if o.type == "ARMATURE")
    assert {b.name for b in rig.data.bones} == bones and not bones & {o.name for o in s.objects}
    assert all(abs(x - 1) < 1e-4 for o in s.objects for x in o.scale), "echelle d'objet"
    act = rig.animation_data.action
    assert tuple(round(x) for x in act.frame_range) == (0, len(frames) - 1), act.frame_range
    curves = curves_of(act)
    assert all(abs(k.co.y - 1) < 1e-3 for fc in curves if fc.data_path.endswith("scale") for k in fc.keyframe_points), "echelle animee"
    worst, tris, low = 0, 0, 0
    for name in checks:
        ob = s.objects[name]
        tris += sum(len(p.vertices) - 2 for p in ob.data.polygons)
        assert max(len(v.groups) for v in ob.data.vertices) <= 4
        assert "HumanoidRootPart" not in ob.vertex_groups or not any(
            g.group == ob.vertex_groups["HumanoidRootPart"].index for v in ob.data.vertices for g in v.groups)
    for f in sorted({0, len(frames) - 1, *range(0, len(frames), 7)}):
        s.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        for name, (keys, verts) in checks.items():
            ob = s.objects[name].evaluated_get(dg)
            m = np.array(ob.matrix_world)
            co = np.empty(len(ob.data.vertices) * 3)
            ob.data.vertices.foreach_get("co", co)
            got = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
            want = expected(frames[f], keys, verts)
            ok = ~np.isnan(want[:, 0])
            if ok.any():
                worst = max(worst, float(np.abs(got[ok] - want[ok]).max()))
                low = min(low, float(got[ok][:, 2].min()))
    assert worst < .02, (title, clip, worst)
    print(f"FBX OK {title}_{clip} : {(len(frames) - 1) / FPS:.2f} s, {len(bones)} os, {tris} tris, ecart max {worst:.4f} stud, point le plus bas {low + 3:+.2f} (sol = 0)")


# ---------- demonstration ----------
def demo(title, frames, rig, pieces, rest_body):
    """Toutes les animations a la suite dans la timeline, avec un mannequin R6, le decor et une camera par animation."""
    s = bpy.context.scene
    s.name, s.render.fps = title, FPS
    suit, skin = material("Costume", color=(.035, .042, .04), rough=.8), material("PeauTete", color=(.8, .52, .31), rough=.8)
    col = bpy.data.collections.new("Mannequin (ne pas exporter)")
    s.collection.children.link(col)
    dolls = {}
    for part, size in (("Torso", (2, 1, 2)), ("Head", (1.2, 1.2, 1.2)), *((l, (.98, .98, 1.98)) for l in LIMBS.values())):
        (bpy.ops.mesh.primitive_cylinder_add if part == "Head" else bpy.ops.mesh.primitive_cube_add)()
        o = bpy.context.object
        o.name = o.data.name = f"Mannequin {part}"
        o.data.transform(to_b(rest_body[part]) @ Matrix.Diagonal((*[x / 2 for x in size], 1)))
        o.data.materials.append(skin if part == "Head" else suit)
        for p in o.data.polygons:
            p.use_smooth = part == "Head" and len(p.vertices) == 4
        o.vertex_groups.new(name=part).add(range(len(o.data.vertices)), 1, "REPLACE")
        o.parent = rig
        o.modifiers.new("Squelette", "ARMATURE").object = rig
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
        dolls[part] = o
    order = ["Apparition", "Repos", *(["Marche"] if "Marche" in frames else []), "Attaque", "Repos"]
    rig.animation_data.action = None
    track, start, timeline = rig.animation_data.nla_tracks.new(), 0, []
    for step, clip in enumerate(order):
        n, times = len(frames[clip]) - 1, 1 if step == len(order) - 1 else HOLDS.get(clip, 1)
        act = bpy.data.actions[f"{title}_{clip}"]
        strip = track.strips.new(f"{clip} {step + 1}", start, act)
        strip.action_slot, strip.repeat = act.slots[0], times
        pos, target, lens = CLIPS[title][clip][3]
        cam = bpy.data.objects.new(f"Camera {clip} {step + 1}", bpy.data.cameras.new("Camera"))
        s.collection.objects.link(cam)
        a, b = C @ (G @ V(pos)), C @ (G @ V(target))
        cam.location, cam.data.lens = a, lens
        cam.rotation_euler = (b - a).to_track_quat("-Z", "Y").to_euler()
        s.timeline_markers.new(clip, frame=start).camera = cam
        s.camera = s.camera or cam
        timeline += [(clip, i % n) for i in range(n * times)]
        start += n * times
    timeline.append((order[-1], len(frames[order[-1]]) - 1))
    extras, before = {}, {}
    for g, (clip, f) in enumerate(timeline):
        items, _, hide = frames[clip][f]
        for part, o in dolls.items():
            if before.get(part) != (part in hide):
                before[part] = o.hide_render = o.hide_viewport = part in hide
                o.keyframe_insert("hide_render", frame=g)
                o.keyframe_insert("hide_viewport", frame=g)
        for key in {k for k in items if k[0] in DECOR} | set(extras):
            if key not in extras:
                extras[key] = o = bpy.data.objects.new(f"Decor {key[0]} {key[1] + 1}", pieces[key[0]].data)
                col.objects.link(o)
                o.scale = (0, 0, 0)
                o.keyframe_insert("scale", frame=max(g - 1, 0))
            o, now = extras[key], items.get(key)
            state = tuple(np.round(np.array(now[0]).ravel(), 4)) + now[1] if now else None
            if before.get(key, 0) != state:
                before[key] = state
                if now:
                    o.matrix_world = to_b(now[0]) @ Matrix.Diagonal((*axes_b(now[1]), 1))
                    o.keyframe_insert("location", frame=g)
                    o.keyframe_insert("rotation_euler", frame=g)
                else:
                    o.scale = (0, 0, 0)
                o.keyframe_insert("scale", frame=g)
    for o in extras.values():  # le decor garde sa taille entre deux cles
        for fc in curves_of(o.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
    s.frame_start, s.frame_end = 0, start
    studio(material("Sol gris", color=(.16, .17, .19), rough=.8))[0].location.z = -3
    s.frame_set(0)


def workbench():
    """Moteur leger : des centaines d'images, meme quand la carte graphique est deja occupee."""
    s = bpy.context.scene
    s.render.engine = "BLENDER_WORKBENCH"
    sh = s.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.shadow_intensity, sh.show_cavity = "STUDIO", "TEXTURE", True, .35, True
    s.display.light_direction, s.display.render_aa = (-.4, -.5, .77), "8"
    s.world.color, s.view_settings.exposure = (.14, .18, .25), 1.1
    return s


def sheet(title, frames, folder):
    """Planche de controle : 8 images par animation."""
    s = workbench()
    w, h = 400, 300
    s.render.resolution_x, s.render.resolution_y = w, h
    rows, tmp = [], os.path.join(folder, "_tmp.png")
    starts = {m.name: m.frame for m in reversed(sorted(s.timeline_markers, key=lambda m: m.frame))}
    for clip, fr in frames.items():
        row = []
        for f in np.linspace(0, len(fr) - (2 if CLIPS[title][clip][1] else 1), 8).round().astype(int):
            s.frame_set(starts[clip] + int(f) if f < len(fr) - 1 else starts[clip] + int(f) - 1)
            s.camera = next(m.camera for m in s.timeline_markers if m.frame == starts[clip])
            s.render.filepath = tmp
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(tmp)
            px = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(px)
            row.append(px.reshape(h, w, 4))
            bpy.data.images.remove(im)
        rows.append(np.concatenate([np.concatenate(row[:4], 1), np.concatenate(row[4:], 1)][::-1], 0))
    img = np.concatenate(rows[::-1], 0)
    out = bpy.data.images.new("planche", img.shape[1], img.shape[0])
    out.pixels.foreach_set(img.ravel())
    out.filepath_raw, out.file_format = os.path.join(folder, f"{title}_planche.png"), "PNG"
    out.save()
    os.remove(tmp)


def video(path):
    s = workbench()
    s.render.resolution_x, s.render.resolution_y = 960, 720
    s.render.image_settings.media_type = "VIDEO"
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format, s.render.ffmpeg.codec, s.render.ffmpeg.constant_rate_factor = "MPEG4", "H264", "MEDIUM"
    s.render.filepath = path
    bpy.ops.render.render(animation=True)


def main(args):
    planche = args[args.index("--planche") + 1] if "--planche" in args else None
    for title in [a for a in args if a in CLIPS] or list(CLIPS):
        folder = os.path.join(OUT, "Animations", title)
        os.makedirs(folder, exist_ok=True)
        frames = {clip: Rec().record(n, pose) for clip, (n, _, pose, _) in CLIPS[title].items()}
        for clip, (_, loop, *_) in CLIPS[title].items():  # raccords : boucles fermees, tout part et revient a Repos
            ends = [(frames[clip][-1], frames[clip][0])] if loop else [(frames[clip][-1], frames["Repos"][0])]
            ends += [(frames["Attaque"][0], frames["Repos"][0])]
            for a, b in ends:
                gap = max([float(np.abs(np.array(a[1][p]) - np.array(b[1][p])).max()) for p in a[1]]
                          + [float(np.abs(np.array(a[0][k][0]) - np.array(b[0][k][0])).max()) for k in b[0] if k[0] not in DECOR])
                assert gap < 1e-3 and a[2] == b[2], (title, clip, gap)
        bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, SOURCE[title]))
        bpy.context.preferences.filepaths.save_version = 0
        old = bpy.data.collections.get("Apercu")
        for o in list(old.objects) if old else []:
            bpy.data.objects.remove(o)
        if old:
            bpy.data.collections.remove(old)
        bpy.context.scene.render.fps = FPS
        rig, groups, meshes, pieces = build(title, frames)
        rest_body = frames["Repos"][0][1]
        for clip, (n, loop, *_) in CLIPS[title].items():
            rig.animation_data_create().action = None
            animate(rig, title, clip, frames[clip], loop, groups, rest_body)
            export(rig, meshes, os.path.join(folder, f"{title}_{clip}.fbx"), n, f"{title}_{clip}")
        bones = {b.name for b in rig.data.bones}
        checks = {name: (keys, verts) for name, (_, keys, verts) in meshes.items()}
        demo(title, frames, rig, pieces, rest_body)
        for o in pieces.values():
            bpy.data.objects.remove(o)
        bpy.data.orphans_purge(do_recursive=True)
        blend = os.path.join(folder, f"{title}_Animations.blend")
        bpy.ops.wm.save_as_mainfile(filepath=blend)
        for clip in CLIPS[title]:
            verify(os.path.join(folder, f"{title}_{clip}.fbx"), title, clip, frames[clip], checks, bones)
        if planche or "--video" in args:
            bpy.ops.wm.open_mainfile(filepath=blend)
            if planche:
                sheet(title, frames, planche)
            if "--video" in args:
                video(os.path.join(folder, f"{title}_Animations.mp4"))


main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
