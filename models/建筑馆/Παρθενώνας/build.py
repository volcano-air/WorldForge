"""Παρθενώνας · Αθήνα. Coordinates in metres, east +X and north +Y."""

import sys
from math import cos, sin, tau, pi, radians
from pathlib import Path
from random import Random

MODEL_DIR = Path(__file__).resolve().parent
PROJECT = next(p for p in MODEL_DIR.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(PROJECT))
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:]))
from mathutils import Vector
from shared.blender.exhibit import configure_preview, save_exhibit, studio_world

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
RUIN = "--restored" not in sys.argv
STEM = MODEL_DIR.name + ("-现存版" if RUIN else "-复原版")
scene["exhibit_title"] = STEM
scene["stylobate_m"] = "69.50 × 30.88 · 8 × 17"
rng = Random(438)


def group(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


BASE = group("01 · Κρηπίδωμα | 台阶与地坪")
ORDER = group("02 · Περίστασις | 外柱列")
BEAMS = group("03 · Θριγκός | 梁与檐")
SCULPT = group("04 · Γλυπτά | 楣板与山墙")
NAOS = group("05 · Σηκός | 内殿")
TOP = group("06 · Αέτωμα | 山墙与屋顶")
SITE = group("07 · Βράχος | 岩地")
CAM = group("08 · Φως | 摄影")


def finish(
    name,
    rgb,
    rough=0.66,
    variation=0.09,
    metal=0,
    scale=1.7,
    *,
    ao_dist=0.55,
    ao_str=0.38,
    vein=0.28,
    subsurface=0.0,
    coat=0.0,
    bump_str=None,
):
    """World-scale crystalline marble/mineral patina, directional veins, micro-grain and AO."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    if subsurface > 0 and "Subsurface Weight" in bs.inputs:
        bs.inputs["Subsurface Weight"].default_value = subsurface
        if "Subsurface Scale" in bs.inputs:
            bs.inputs["Subsurface Scale"].default_value = 0.045
    if coat > 0 and "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
        if "Coat Roughness" in bs.inputs:
            bs.inputs["Coat Roughness"].default_value = 0.14

    def node(kind, x, y):
        a = nodes.new("ShaderNode" + kind)
        a.location = (x, y)
        return a

    obj = node("TexCoord", -1360, 100)
    mapping = node("Mapping", -1160, 320)
    # Gently stretch coordinates horizontally to echo Pentelic iron-oxide bedding planes.
    mapping.inputs["Scale"].default_value = (0.62, 0.72, 1.55)
    link(obj.outputs["Object"], mapping.inputs["Vector"])

    def noise(s, y, d, vec=None, detail=6, rgh=0.60):
        t = node("TexNoise", -930, y)
        t.inputs["Scale"].default_value = s
        t.inputs["Detail"].default_value = detail
        t.inputs["Roughness"].default_value = rgh
        t.inputs["Distortion"].default_value = d
        link(vec or obj.outputs["Object"], t.inputs["Vector"])
        return t.outputs["Fac"]

    broad = noise(scale, 460, 0.34, mapping.outputs["Vector"], detail=6, rgh=0.58)
    strata = noise(scale * 2.1, 230, 1.15, mapping.outputs["Vector"], detail=5, rgh=0.55)
    fine = noise(46, -20, 0.10, obj.outputs["Object"], detail=6, rgh=0.65)

    patina = node("Mix", -680, 420)
    patina.data_type = "FLOAT"
    patina.inputs[0].default_value = vein
    link(broad, patina.inputs[2])
    link(strata, patina.inputs[3])

    grain_mix = node("Mix", -510, 380)
    grain_mix.data_type = "FLOAT"
    grain_mix.inputs[0].default_value = 0.24
    link(patina.outputs[0], grain_mix.inputs[2])
    link(fine, grain_mix.inputs[3])

    color = node("ValToRGB", -330, 430)
    cr = color.color_ramp
    for a, t in zip(cr.elements, (0.27, 0.73)):
        a.position = t
    for t, k in ((0.27, -1.45), (0.42, -0.42), (0.47, -0.68), (0.52, 0.08), (0.60, 0.28), (0.73, 1.08)):
        a = next((v for v in cr.elements if abs(v.position - t) < 0.001), None)
        if a is None:
            a = cr.elements.new(t)
        a.color = (*(max(0.002, min(1.0, v * (1 + variation * k * w))) for v, w in zip(rgb, (0.88, 1.0, 1.14))), 1)
    link(grain_mix.outputs[0], color.inputs[0])

    if ao_str > 0:
        ao = node("AmbientOcclusion", -330, 160)
        ao.samples = 4
        ao.inputs["Distance"].default_value = ao_dist
        ao_ramp = node("MapRange", -140, 160)
        ao_ramp.inputs["From Min"].default_value = 0.12
        ao_ramp.inputs["From Max"].default_value = 1.0
        ao_ramp.inputs["To Min"].default_value = max(0.28, 1.0 - ao_str)
        ao_ramp.inputs["To Max"].default_value = 1.0
        link(ao.outputs["AO"], ao_ramp.inputs["Value"])
        mul = node("Mix", 40, 340)
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        link(color.outputs[0], mul.inputs[6])
        link(ao_ramp.outputs["Result"], mul.inputs[7])
        link(mul.outputs[2], bs.inputs["Base Color"])
    else:
        link(color.outputs[0], bs.inputs["Base Color"])

    rmap = node("MapRange", -140, -20)
    rmap.inputs["From Min"].default_value = 0.25
    rmap.inputs["From Max"].default_value = 0.75
    rmap.inputs["To Min"].default_value = max(0.02, rough - 0.075)
    rmap.inputs["To Max"].default_value = min(0.98, rough + 0.085)
    link(fine, rmap.inputs["Value"])
    link(rmap.outputs["Result"], bs.inputs["Roughness"])

    bump = node("Bump", -140, -230)
    bump.inputs["Strength"].default_value = (0.08 + variation * 0.45) if bump_str is None else bump_str
    bump.inputs["Distance"].default_value = 0.002 + variation * 0.016
    link(fine, bump.inputs["Height"])
    link(bump.outputs[0], bs.inputs["Normal"])
    return m


stones = [
    finish(
        "Πεντέλη · %02d" % i,
        c,
        0.72 if RUIN else 0.50,
        0.18 if RUIN else 0.085,
        scale=1.35 if RUIN else 1.55,
        ao_dist=0.72 if RUIN else 0.55,
        ao_str=0.46 if RUIN else 0.48,
        vein=0.36,
    )
    for i, c in enumerate(
        [
            (0.565, 0.422, 0.270),
            (0.655, 0.525, 0.365),
            (0.585, 0.468, 0.335),
            (0.635, 0.486, 0.322),
            (0.510, 0.388, 0.278),
            (0.605, 0.448, 0.296),
        ]
        if RUIN
        else [(0.805, 0.76, 0.675), (0.835, 0.79, 0.71), (0.785, 0.742, 0.662), (0.815, 0.768, 0.688)]
    )
]
WHITE = finish("补配新石", (0.742, 0.706, 0.635), 0.62, 0.095, ao_dist=0.55, ao_str=0.44, vein=0.25)
IVORY = finish(
    "雕石",
    (0.59, 0.455, 0.325) if RUIN else (0.84, 0.795, 0.705),
    0.58 if RUIN else 0.48,
    0.16 if RUIN else 0.075,
    ao_dist=0.42 if RUIN else 0.36,
    ao_str=0.52 if RUIN else 0.56,
    vein=0.28,
    subsurface=0.0,
)
CHRYS_IVORY = finish(
    "象牙",
    (0.82, 0.69, 0.50),
    0.48,
    0.055,
    scale=3.2,
    ao_dist=0.22,
    ao_str=0.44,
    vein=0.20,
    subsurface=0.0,
    coat=0.0,
    bump_str=0.038,
)
SHADE = finish(
    "凹地",
    (0.365, 0.282, 0.205) if RUIN else (0.655, 0.578, 0.470),
    0.66 if RUIN else 0.56,
    0.14 if RUIN else 0.09,
    ao_dist=0.45,
    ao_str=0.52,
)
ELEUS = finish("厄琉息斯灰石", (0.145, 0.158, 0.180), 0.58, 0.10, scale=2.6, ao_dist=0.35, ao_str=0.48)
TILE_PAN = finish("瓦片槽石", (0.715, 0.668, 0.582), 0.58, 0.09, scale=1.9, ao_dist=0.50, ao_str=0.58, vein=0.30)
GOLD = finish(
    "金箔",
    (0.83, 0.575, 0.225),
    0.35,
    0.085,
    metal=0.86,
    scale=4.5,
    ao_dist=0.34,
    ao_str=0.50,
    bump_str=0.072,
)
# Muted mineral pigments echoing weathered cuprorivaite Egyptian blue & hematite cinnabar ochre.
BLUE = finish(
    "深蓝",
    (0.088, 0.178, 0.276),
    0.78,
    0.14,
    scale=3.6,
    ao_dist=0.44,
    ao_str=0.56,
    vein=0.16,
    bump_str=0.095,
)
RED = finish(
    "赭红",
    (0.360, 0.094, 0.058),
    0.76,
    0.13,
    scale=3.8,
    ao_dist=0.44,
    ao_str=0.56,
    vein=0.16,
    bump_str=0.095,
)
CREST_HAIR = finish("马鬃赭红", (0.245, 0.052, 0.036), 0.86, 0.15, scale=10.5, ao_dist=0.25, ao_str=0.52, bump_str=0.14)
BRONZE = finish(
    "铜",
    (0.265, 0.180, 0.102),
    0.36,
    0.12,
    metal=0.82,
    scale=3.8,
    ao_dist=0.35,
    ao_str=0.52,
    bump_str=0.06,
)
SERPENT = finish(
    "古铜蛇",
    (0.185, 0.205, 0.125),
    0.33,
    0.14,
    metal=0.78,
    scale=6.2,
    ao_dist=0.32,
    ao_str=0.54,
    bump_str=0.09,
)
OBSIDIAN = finish("曜石瞳", (0.085, 0.052, 0.035), 0.16, 0.04, metal=0.10, ao_str=0.0, coat=0.45, bump_str=0.01)
OLIVE_WOOD = finish("橄榄木铜", (0.245, 0.195, 0.132), 0.66, 0.18, metal=0.28, scale=5.5, ao_dist=0.30, ao_str=0.52)
OLIVE_LEAF = finish("橄榄叶", (0.335, 0.362, 0.215), 0.56, 0.14, metal=0.34, scale=6.0, ao_dist=0.24, ao_str=0.45)
OAK = finish("木构", (0.225, 0.112, 0.052), 0.58, 0.20, scale=4.2, ao_dist=0.50, ao_str=0.45)
EARTH = finish("石灰岩", (0.455, 0.415, 0.355), 0.90, 0.24, scale=0.38, ao_dist=1.15, ao_str=0.44, vein=0.42, bump_str=0.24)
CRUST = finish("岩脉", (0.375, 0.342, 0.298), 0.92, 0.22, scale=0.68, ao_dist=1.05, ao_str=0.48, vein=0.40, bump_str=0.28)


def stone():
    return rng.choice(stones)


class G:
    """Batch in a local frame. Facade coordinates are right, outward, up."""

    def __init__(self, origin=(0, 0, 0), right=(1, 0), out=(0, 1)):
        self.o = origin
        self.r = right
        self.u = out
        self.reverse = right[0] * out[1] < right[1] * out[0]
        self.v, self.f, self.mi, self.sm, self.mats = [], [], [], [], {}

    def add(self, p):
        x, y, z = p
        self.v.append(
            (
                self.o[0] + self.r[0] * x + self.u[0] * y,
                self.o[1] + self.r[1] * x + self.u[1] * y,
                self.o[2] + z,
            )
        )
        return len(self.v) - 1

    def poly(self, m, idx, smooth=False):
        self.f.append(idx[::-1] if self.reverse else idx)
        self.mi.append(self.mats.setdefault(m, len(self.mats)))
        self.sm.append(smooth)

    def face(self, m, points):
        self.poly(m, [self.add(p) for p in points])

    def loft(self, m, rows, closed=True, caps=True, smooth=True):
        layers = [[self.add(p) for p in row] for row in rows]
        n = len(layers[0])
        for a, b in zip(layers, layers[1:]):
            for j in range(0 if closed else 1, n):
                self.poly(m, (a[j - 1], a[j], b[j], b[j - 1]), smooth)
        if caps and closed:
            self.poly(m, layers[0][::-1])
            self.poly(m, layers[-1])

    def tube(self, m, points, radii, n=9):
        points = list(map(Vector, points))
        rows = []
        a = None
        for i, (p, r) in enumerate(zip(points, radii)):
            w = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
            if a is None or abs(a.dot(w)) > 0.99:
                a = w.orthogonal().normalized()
            b = w.cross(a).normalized()
            a = b.cross(w)
            rows.append([p + r * (a * cos(j * tau / n) + b * sin(j * tau / n)) for j in range(n)])
        self.loft(m, rows)

    def ell(self, m, center, radii, n=12):
        x, y, z = center
        a, b, c = radii
        k = max(4, n // 2)
        rings = []
        for i in range(1, k):
            p = pi * (i / k - 0.5)
            rings.append(
                [
                    self.add(
                        (x + a * cos(p) * cos(j * tau / n), y + b * cos(p) * sin(j * tau / n), z + c * sin(p))
                    )
                    for j in range(n)
                ]
            )
        bot = self.add((x, y, z - c))
        top = self.add((x, y, z + c))
        for j in range(n):
            self.poly(m, (bot, rings[0][j], rings[0][j - 1]), True)
            self.poly(m, (top, rings[-1][j - 1], rings[-1][j]), True)
            for a1, b1 in zip(rings, rings[1:]):
                self.poly(m, (a1[j - 1], a1[j], b1[j], b1[j - 1]), True)

    def box(self, m, c, size, b=0):
        x, y, z = c
        dx, dy, dz = (v * 0.5 for v in size)
        b = min(b, 0.8 * min(dx, dy, dz))
        levels = [(-dz, 0), (dz, 0)] if b <= 0 else [(-dz, b), (b - dz, 0), (dz - b, 0), (dz, b)]
        rows = []
        for h, r in levels:
            a, d = dx - r, dy - r
            t = min(0.45 * min(a, d), max(b - r, 0.23 * b))
            outline = (
                [(-a, -d), (a, -d), (a, d), (-a, d)]
                if t <= 0
                else [
                    (-a + t, -d),
                    (a - t, -d),
                    (a, -d + t),
                    (a, d - t),
                    (a - t, d),
                    (-a + t, d),
                    (-a, d - t),
                    (-a, -d + t),
                ]
            )
            rows.append([(x + u, y + v, z + h) for u, v in outline])
        self.loft(m, rows, smooth=False)

    def emit(self, col, name):
        if not self.v:
            return
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.v, [], self.f)
        for m in self.mats:
            data.materials.append(m)
        data.polygons.foreach_set("material_index", self.mi)
        data.polygons.foreach_set("use_smooth", self.sm)
        data.update()
        ob = bpy.data.objects.new(name, data)
        col.objects.link(ob)
        return ob


def profile(g, m, x, y, levels, n=40):
    g.loft(
        m, [[(x + r * cos(tau * j / n), y + r * sin(tau * j / n), z) for j in range(n)] for z, r in levels]
    )


def line(g, m, p, q, r, n=8):
    g.tube(m, [p, q], [r, r], n)


# The nominal corner contraction is different on the two axes.
X = [-33.72] + [round(-30.03 + 4.29 * i, 3) for i in range(15)] + [33.72]
Y = [-14.405] + [round(-10.725 + 4.29 * i, 3) for i in range(6)] + [14.405]
SIDES = {
    "E": ((0, 1), (1, 0), 33.72, Y),
    "W": ((0, -1), (-1, 0), 33.72, Y),
    "N": ((-1, 0), (0, 1), 14.405, X),
    "S": ((1, 0), (0, -1), 14.405, X),
}


def crown(x, y):
    return 0.11 * (1 - (x / 33.72) ** 2) + 0.06 * (1 - (y / 14.405) ** 2)


def facade(side, d, z=0):
    r, u, _, _ = SIDES[side]
    return G((u[0] * d, u[1] * d, z), r, u)


def rise(side, t):
    return crown(33.72, t) if side in "EW" else crown(t, 14.405)


def slab(g, m, x, y, z, w, d, h, wear=0):
    """Spalled edges without modifying the block's nominal bed."""
    if not wear:
        g.box(m, (x, y, z - h / 2), (w, d, h), 0.009)
        return
    w *= 0.5
    d *= 0.5
    b = min(0.18 * h, 0.15 * d, 0.15 * w, wear)
    corners = [rng.uniform(0.15, 2.6) * b for _ in range(8)]
    rows = []
    for zz, k in ((-h, 0.48), (-h + b * 0.74, 0), (-b, 0), (0, 1)):
        l, a, r, c, u, f, v, p = [q * (0.97 - 0.25 * k) for q in corners]
        pts = [
            (-w + l, -d),
            (w - a, -d),
            (w, -d + r),
            (w, d - c),
            (w - u, d),
            (-w + f, d),
            (-w, d - v),
            (-w, -d + p),
        ]
        rows.append(
            [
                (
                    x + xx * (1 - b * k * rng.uniform(0.12, 1.48) / w),
                    y + yy * (1 - b * k * rng.uniform(0.12, 1.48) / d),
                    z + zz,
                )
                for xx, yy in pts
            ]
        )
    g.loft(m, rows, smooth=False)


def pavement():
    # Perimeter blocks on the lower two treads, fully jointed stylobate above.
    g = G()
    for j in (2, 1, 0):
        a, b = 34.75 + j * 0.695, 15.44 + j * 0.695
        nz = 16 if not j else 2
        d = 2 * b / 16 if not j else 1.35
        for k in range(nz):
            y = (-b + (k + 0.5) * d) if not j else (2 * k - 1) * (b - d / 2)
            count = 33 + j
            edges = [-a] + [-a + (i + (0.48 if k % 2 else 0)) * 2 * a / count for i in range(1, count)] + [a]
            for p, q in zip(edges, edges[1:]):
                x = (p + q) / 2
                slab(
                    g,
                    WHITE if RUIN and rng.random() < 0.034 else stone(),
                    x,
                    y,
                    crown(x, y) - 0.515 * j,
                    q - p - 0.005,
                    d - 0.005,
                    0.534,
                    rng.uniform(0.015, 0.089) if RUIN else 0,
                )
        if j:
            for s in [-1, 1]:
                for i in range(14):
                    h = (2 * b - 2 * d) / 14
                    x, y = s * (a - 0.66), (i - 6.5) * h
                    slab(
                        g,
                        stone(),
                        x,
                        y,
                        crown(x, y) - 0.515 * j,
                        1.32,
                        h - 0.005,
                        0.534,
                        0.056 if RUIN else 0,
                    )
            g.box(stone(), (0, 0, -0.515 * j - 0.195), (2 * a - 2.64, 2 * b - 2 * d, 0.6))
    g.emit(BASE, "Κρηπίδωμα · 69.50 × 30.88")
    g = G()
    # Stratified Acropolis karst limestone terrace blending gently into bedrock (no floating chip slabs!).
    g.box(EARTH, (0, 0, -2.26), (520, 520, 1.09))
    for i in range(160):
        x, y = rng.uniform(-76, 76), rng.uniform(-54, 54)
        if abs(x) < 35.8 and abs(y) < 16.8:
            continue
        a = rng.uniform(2.2, 9.8)
        b = rng.uniform(1.5, 5.6)
        h = rng.uniform(0.05, 0.28) if abs(x) > 42 or abs(y) > 23 else rng.uniform(0.015, 0.10)
        rot = rng.uniform(-0.45, 0.45)
        cr_, sr_ = cos(rot), sin(rot)
        angles = [(k + rng.uniform(-0.22, 0.22)) * tau / 14 for k in range(14)]
        rings = []
        for z, r in ((-0.42, 1.55), (-0.08, 1.24), (h * 0.52, 0.96), (h, 0.58)):
            row = []
            for t in angles:
                ux = a * r * cos(t) * rng.uniform(0.82, 1.18)
                uy = b * r * sin(t) * rng.uniform(0.80, 1.20)
                row.append((x + ux * cr_ - uy * sr_, y + ux * sr_ + uy * cr_, -1.72 + z * rng.uniform(0.85, 1.15)))
            rings.append(row)
        g.loft(rng.choice([EARTH, EARTH, EARTH, CRUST]), rings, smooth=True)
    if RUIN:
        for i in range(290):
            a = rng.uniform(-41, 41)
            b = rng.choice([-1, 1]) * rng.uniform(17.1, 24.5)
            if i % 4 == 0:
                a, b = rng.choice([-1, 1]) * rng.uniform(36.9, 44), rng.uniform(-19, 19)
            if abs(b) < 4:
                continue
            s = rng.uniform(0.04, 0.40) ** 1.32
            g.box(
                rng.choice([CRUST, EARTH, stone()]),
                (a, b, -1.65 + s * 0.22),
                (1.9 * s, 1.35 * s, s * rng.uniform(0.42, 0.88)),
                b=0.22 * s,
            )
    g.emit(SITE, "Ακρόπολη · 石灰岩地表")


def doric(x, y, base, *, height=10.43, radius=0.955, stop=1, repair=False, inner=False):
    """Fluted drums, annulets, curved echinus and square abacus."""
    g = G((x, y, base))
    s = height / 10.43
    n = 4 if inner else 7
    total = n * 20
    lean = 0.065 if not inner else 0

    def axis(t):
        return -lean * t * x / 33.72, -lean * t * y / 14.405

    def width(t):
        return radius * (1 - 0.216 * t + 0.018 * sin(pi * t))

    top = 9.54 * s
    cnt = 7 if inner else 11
    limit = min(stop * height, top)
    for drum in range(cnt):
        low = top * drum / cnt
        high = min(limit, top * (drum + 1) / cnt)
        if high - low < 0.045:
            break
        end = stop < 1 and high >= limit - 0.001
        # Repairs intrude into a drum as a wedge or a whole replacement.
        material = stone()
        patch = repair and rng.random() < 0.39
        if patch and rng.random() < 0.29:
            material = WHITE
        center = rng.uniform(0, tau)
        arc = rng.uniform(0.52, 2.23)
        cut = rng.uniform(0, tau)
        seam = 0.003 if RUIN else 0.0011
        edge = 0.019 if RUIN else 0.006
        ring = []
        for j in range(total):
            a = tau * (j / total - 0.025)
            # Circular-arc approximation of a flute sagitta, with a sharp arris.
            f = 2 * (j % n) / n - 1
            groove = 1 - 0.050 * (1 - f * f)
            damage = (rng.random() ** 3) * 0.022 if RUIN else 0
            chip = (0.12 + 0.12 * cos(3 * a + cut) + 0.11 * rng.random()) if end else 0
            ring.append((a, groove, damage, chip))
        layers = []
        for z, b, flaw in (
            (low + seam, 1, 0),
            (low + edge * 1.35, 0, 0),
            ((low + high) * 0.5, 0, 0.05),
            (high - edge * 1.4, 0, 0.9),
            (high - seam, 1, 1),
        ):
            row = []
            for a, f, damage, chip in ring:
                h = z - min(chip, (high - low) * 0.28) * flaw
                r = width(h / top) * f - b * (edge * 0.65 + damage) - damage * 0.27
                if end:
                    r -= chip * flaw * b * 0.32
                dx, dy = axis(h / top)
                row.append(g.add((dx + r * cos(a), dy + r * sin(a), h)))
            layers.append(row)
        for k, (u, v) in enumerate(zip(layers, layers[1:])):
            for j in range(total):
                a = tau * ((j - 0.5) / total - 0.025)
                fill = patch and cos(a - center) > cos(arc * (0.85 + 0.13 * k + 0.07 * sin(7 * a)))
                g.poly(WHITE if fill else material, (u[j - 1], u[j], v[j], v[j - 1]))
        g.poly(material, layers[0][::-1])
        g.poly(material, layers[-1])
    if stop >= 1:
        dx, dy = axis(1)

        def turned(m, levels):
            profile(g, m, dx, dy, [(z * s, r * radius / 0.955) for z, r in levels], 40 if inner else 80)

        cap = stone()
        turned(
            cap,
            [
                (9.531, 0.715),
                (9.56, 0.754),
                (9.60, 0.758),
                (9.64, 0.766),
                (9.69, 0.788),
                (9.765, 0.865),
                (9.886, 0.957),
                (9.97, 0.994),
                (10.012, 1.004),
                (10.043, 0.999),
            ],
        )
        for i in range(4):
            z = 9.548 + i * 0.034
            r = 0.774 + 0.009 * i
            turned(cap, [(z, r - 0.018), (z + 0.008, r), (z + 0.02, r), (z + 0.029, r - 0.018)])
        slab(g, stone(), dx, dy, height, 2.108 * radius, 2.108 * radius, 0.39 * s, 0.056 if RUIN else 0)
    return g


def columns():
    seen = set()
    for side in "SNEW":
        right, out, distance, ticks = SIDES[side]
        for i, t in enumerate(ticks):
            x, y = [a * t + b * distance for a, b in zip(right, out)]
            if (x, y) in seen:
                continue
            seen.add((x, y))
            corner = i in (0, len(ticks) - 1)
            stop = {8: 0.73, 9: 0.33, 10: 0.2, 11: 0.56}.get(i, 1) if side == "S" and RUIN else 1
            repair = RUIN and (
                (side == "N" and 3 <= i <= 8) or (side == "S" and i in (0, 10, 12, 16)) or i == 2
            )
            g = doric(x, y, crown(x, y), radius=0.975 if corner else 0.955, stop=stop, repair=repair)
            g.emit(ORDER, f"{side} · {i + 1:02d} · Δωρικός")
    assert len(seen) == 46


def _smooth_pts(pts, steps=2):
    """Catmull-Rom smoothing on (x, y, z, r) control stations for fluid anatomy."""
    if len(pts) < 3 or steps <= 1:
        return list(pts)
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            row = []
            for k in range(len(p1)):
                v = 0.5 * (
                    2 * p1[k]
                    + (-p0[k] + p2[k]) * t
                    + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3
                )
                row.append(v)
            row[3] = max(0.002, row[3])
            out.append(tuple(row))
    out.append(pts[-1])
    return out


# Parthenon sculpture. Each carving has its own scale and line of action.
# The reliefs paraphrase the documented themes of the four sides.
class _Carving:
    def __init__(self, g, x, y, z, size, facing, relief=False):
        self.g, self.x, self.y, self.z = g, x, y, z
        self.size, self.facing, self.relief = size, facing, relief
        self.n = 7 if relief else 12

    def point(self, pt):
        x, y, z = pt
        return (self.x + self.facing * x * self.size, self.y + y * self.size, self.z + z * self.size)

    def oval(self, centre, radii, m=None, n=None):
        self.g.ell(
            IVORY if m is None else m, self.point(centre), tuple(r * self.size for r in radii), n=n or self.n
        )

    def cord(self, path, m=None, n=None, smooth=True):
        pts = _smooth_pts(path, 2 if self.relief else 3) if (smooth and len(path) >= 3) else path
        self.g.tube(
            IVORY if m is None else m,
            [self.point(q[:3]) for q in pts],
            [self.size * q[3] for q in pts],
            n=n or self.n,
        )

    def rings(self, sections, m=None, pleats=0, diag=0.0):
        rings = []
        n = (22 if self.relief else 56) if pleats else max(10, self.n + 4)
        for k, (x, y, z, w, d) in enumerate(sections):
            frac = k / max(1, len(sections) - 1)
            ring = []
            for j in range(n):
                a = self.facing * j * tau / n
                if pleats:
                    # Wet-drapery: crisp catenary ridges & softer secondary flutes wrapping diagonally.
                    ph = pleats * a - diag * frac
                    wave = cos(ph)
                    ridge = 0.088 * wave + 0.036 * cos(2 * ph + 0.5) - 0.022 * abs(wave)
                    # Slightly soften folds over the forward projecting knee side (cos(a) > 0, sin(a) > 0).
                    cling = 1.0 - 0.42 * max(0.0, cos(a - 0.6)) * max(0.0, sin(pi * frac)) if not self.relief else 1.0
                    t = 1.0 + ridge * cling * (0.65 + 0.45 * (1.0 - frac))
                else:
                    t = 1.0
                ring.append(self.point((x + w * cos(a) * t, y + d * sin(a) * t, z)))
            rings.append(ring)
        self.g.loft(IVORY if m is None else m, rings)

    def limb(self, root, joint, end, leg=False):
        # Smooth anatomical station radii: shoulder/hip -> muscle belly -> joint -> forearm/calf -> wrist/ankle.
        widths = (
            (0.068, 0.072, 0.056, 0.044, 0.051, 0.032, 0.022)
            if leg
            else (0.044, 0.040, 0.031, 0.027, 0.030, 0.021, 0.017)
        )
        a, b, c = map(Vector, (root, joint, end))
        points = [
            a,
            a.lerp(b, 0.34),
            a.lerp(b, 0.72),
            b,
            b.lerp(c, 0.30),
            b.lerp(c, 0.70),
            c,
        ]
        self.cord([(*p, r) for p, r in zip(points, widths)])
        if leg:
            self.oval((c.x + 0.030, c.y + 0.008, c.z), (0.060, 0.030, 0.022))
            self.oval((b.x + 0.018, b.y + 0.015, b.z), (0.036, 0.028, 0.032))
        else:
            self.oval((end[0] + 0.006, end[1] + 0.003, end[2] + 0.006), (0.018, 0.015, 0.023))

    def head(self, x, y, z, style):
        # Classical oval cranium with articulated jawline, straight Greek nose, brow & sculpted hair/helm.
        self.oval((x, y, z), (0.065, 0.068, 0.084))
        self.oval((x + 0.014, y + 0.012, z - 0.040), (0.048, 0.050, 0.046))
        self.cord(
            [
                (x + 0.040, y + 0.050, z + 0.030, 0.011),
                (x + 0.060, y + 0.057, z - 0.004, 0.012),
                (x + 0.056, y + 0.055, z - 0.014, 0.006),
            ],
            n=6,
            smooth=False,
        )
        # Hair mass hugging crown & nape.
        self.oval((x - 0.018, y - 0.014, z + 0.028), (0.070, 0.072, 0.065), SHADE)
        if style == "helm":
            # Attic helmet bowl, raised visor rim & sweeping crest (bronze bowl on tiny relief metopes).
            bowl_m = BRONZE if self.relief else GOLD
            self.oval((x - 0.006, y - 0.002, z + 0.050), (0.072, 0.068, 0.048), bowl_m)
            self.cord(
                [
                    (x - 0.114, y, z + 0.018, 0.010),
                    (x - 0.092, y, z + 0.082, 0.020),
                    (x - 0.030, y, z + 0.126, 0.023),
                    (x + 0.032, y, z + 0.122, 0.018),
                    (x + 0.064, y, z + 0.088, 0.007),
                ],
                GOLD,
            )
            self.cord(
                [
                    (x - 0.036, y + 0.050, z + 0.038, 0.012),
                    (x + 0.024, y + 0.068, z + 0.042, 0.011),
                    (x + 0.072, y + 0.020, z + 0.032, 0.010),
                ],
                GOLD,
            )
        elif style == "beard":
            # Multi-lock Classical beard framing chin & cheeks.
            for off, ln, r in ((-0.024, 0.085, 0.020), (0.0, 0.105, 0.025), (0.022, 0.082, 0.019)):
                self.cord(
                    [
                        (x + 0.030 + off * 0.4, y + 0.042 + abs(off) * 0.3, z - 0.028, r * 0.85),
                        (x + 0.048 + off * 0.5, y + 0.045, z - 0.028 - ln * 0.55, r),
                        (x + 0.052 + off * 0.4, y + 0.034, z - 0.028 - ln, 0.006),
                    ],
                    SHADE,
                )
            for j in range(4 if self.relief else 7):
                a = 1.1 + j * 0.55
                self.oval(
                    (x + 0.060 * cos(a) - 0.012, y + 0.060 * sin(a), z + 0.042),
                    (0.022, 0.020, 0.024),
                    SHADE,
                    n=7,
                )
        elif style == "knot":
            self.oval((x - 0.068, y - 0.022, z + 0.036), (0.038, 0.044, 0.040), SHADE)
        if not self.relief:
            for j in range(8):
                a = 0.85 + j * 0.52
                self.oval(
                    (x + 0.059 * cos(a) - 0.010, y + 0.061 * sin(a), z + 0.038 - 0.008 * sin(a * 3)),
                    (0.018, 0.016, 0.022),
                    SHADE if style != "helm" else IVORY,
                    n=7,
                )
            self.cord(
                [
                    (x + 0.006, y + 0.068, z + 0.024, 0.005),
                    (x + 0.026, y + 0.066, z + 0.027, 0.007),
                    (x + 0.048, y + 0.056, z + 0.023, 0.005),
                ],
                SHADE,
                n=6,
                smooth=False,
            )

    def buckler(self, x, y, z, r):
        # Contoured round Greek shield with moulded bronze-gold rim & central boss.
        self.oval((x, y, z), (r, 0.040, r), n=18)
        self.oval((x, y + 0.038, z), (r * 0.25, 0.026, r * 0.25), GOLD, n=12)
        rim = [
            (x + r * 0.94 * cos(i * tau / 24), y + 0.014, z + r * 0.94 * sin(i * tau / 24), 0.012)
            for i in range(25)
        ]
        self.cord(rim, GOLD, n=6, smooth=False)

    # Athletic torso & sculpted pelvis/hips (NO flat horizontal groin cutoff or floating banana tubes!).
    def figure(self, lean, gesture, style="helm", draped=False, seat=False, riding=False, cloak=False):
        x = lean
        y = -0.004
        if not draped:
            self.rings(
                [
                    (0.0, y, 0.352, 0.072, 0.066),
                    (0.0, y, 0.398, 0.098, 0.076),
                    (0.0, y, 0.462, 0.104, 0.076),
                    (x * 0.16, y, 0.525, 0.084, 0.066),
                    (x * 0.38, y, 0.595, 0.096, 0.074),
                    (x * 0.72, y, 0.678, 0.132, 0.086),
                    (x * 0.92, y, 0.724, 0.146, 0.080),
                    (x, y, 0.768, 0.114, 0.058),
                    (x, y, 0.798, 0.052, 0.044),
                    (x + 0.014, y, 0.842, 0.041, 0.037),
                ]
            )
            # Continuous soft pectoral shelf & rounded hip mass blending thighs seamlessly.
            self.oval((x * 0.76, 0.042, 0.690), (0.100, 0.044, 0.044))
            self.oval((0.0, y - 0.008, 0.432), (0.116, 0.084, 0.078))
        else:
            self.rings(
                [
                    (0.0, y, 0.398, 0.072, 0.068),
                    (0.0, y, 0.448, 0.104, 0.074),
                    (x * 0.16, y, 0.518, 0.080, 0.064),
                    (x * 0.36, y, 0.585, 0.086, 0.069),
                    (x * 0.72, y, 0.672, 0.122, 0.082),
                    (x * 0.92, y, 0.720, 0.138, 0.076),
                    (x, y, 0.768, 0.114, 0.056),
                    (x, y, 0.798, 0.052, 0.044),
                    (x + 0.014, y, 0.842, 0.041, 0.037),
                ]
            )
        self.oval((x + 0.108, y, 0.734), (0.052, 0.066, 0.050))
        self.oval((x - 0.105, y, 0.732), (0.054, 0.064, 0.052))
        self.head(x + 0.024, y + 0.014, 0.892, style)
        if riding == "centaur":
            pass
        elif riding:
            self.limb((0, 0.019, 0.45), (0.124, 0.059, 0.317), (0.017, 0.085, 0.152), True)
        elif seat:
            self.oval((-0.025, -0.022, 0.185), (0.175, 0.115, 0.185), SHADE)
            self.limb((0, -0.038, 0.452), (0.248, -0.058, 0.348), (0.285, -0.060, 0.025), True)
            self.limb((0, 0.032, 0.446), (0.220, 0.058, 0.352), (0.145, 0.060, 0.025), True)
        else:
            stride = 0.225 if gesture in ("thrust", "strike", "wave") else 0.140
            if not draped:
                # Overlapping upper-thigh roots seamlessly blend legs into the hip/pelvis mass.
                self.oval((-0.056, -0.014, 0.428), (0.068, 0.068, 0.072))
                self.oval((0.056, 0.014, 0.428), (0.068, 0.068, 0.072))
            self.limb(
                (-0.054, -0.022, 0.448), (-stride * 0.58, -0.044, 0.244), (-stride * 0.96, -0.048, 0.025), True
            )
            self.limb(
                (0.052, 0.028, 0.445), (stride * 0.94, 0.056, 0.278), (stride * 0.84, 0.064, 0.025), True
            )
        if draped:
            if seat:
                robe = [
                    (0.215, 0, 0.028, 0.178, 0.115),
                    (0.200, 0.005, 0.132, 0.152, 0.104),
                    (0.210, 0.002, 0.276, 0.138, 0.102),
                    (0.132, 0.002, 0.376, 0.194, 0.112),
                    (0.064, 0.004, 0.432, 0.178, 0.110),
                ]
            else:
                robe = [
                    (-0.030, 0, 0.026, 0.198, 0.114),
                    (-0.014, 0.003, 0.148, 0.172, 0.106),
                    (0.010, 0.006, 0.278, 0.168, 0.106),
                    (0.022, 0.004, 0.375, 0.154, 0.104),
                    (0.014, 0.002, 0.445, 0.132, 0.096),
                ]
            robe.extend(
                [
                    (0, 0, 0.495, 0.106, 0.088),
                    (x * 0.37, 0.002, 0.592, 0.092, 0.082),
                    (x * 0.71, 0.005, 0.674, 0.122, 0.084),
                    (x, 0.002, 0.748, 0.138, 0.082),
                ]
            )
            # Deeper, richer wet-drapery folds integrated cleanly into the robe mesh (NO sausage belts!).
            self.rings(robe, pleats=12 if self.relief else 20, diag=2.8)
            # Flat flush shoulder strap / girdle accent hugging the bodice.
            self.cord(
                [
                    (x - 0.098, 0.012, 0.766, 0.019),
                    (x * 0.58, 0.068, 0.692, 0.020),
                    (x * 0.36 + 0.042, 0.082, 0.625, 0.017),
                    (0.098, 0.036, 0.515, 0.013),
                ],
                GOLD if style == "helm" else SHADE,
            )
            self.cord(
                [
                    (-0.096, 0.024, 0.525, 0.015),
                    (0.0, 0.080, 0.512, 0.016),
                    (0.096, 0.024, 0.525, 0.015),
                ],
                GOLD if style == "helm" else SHADE,
            )
        elif cloak and not self.relief:
            # Billowing S-curved fluted chlamys mantle trailing organically behind the shoulder (no plank slab).
            chlamys_rows = []
            for k_r, (tz, ox, wd, sw) in enumerate((
                (0.75, x - 0.05, 0.095, 0.0),
                (0.62, x - 0.105, 0.112, 0.018),
                (0.47, x - 0.135, 0.118, 0.032),
                (0.32, x - 0.122, 0.096, 0.026),
                (0.18, x - 0.088, 0.068, 0.016),
            )):
                n_cl = 14
                front = [
                    self.point((ox + wd * (2.0 * j / (n_cl - 1) - 1.0), -0.054 - sw - 0.016 * cos(j * pi * 1.45 + k_r * 0.42), tz))
                    for j in range(n_cl)
                ]
                back = [
                    self.point((ox + wd * (2.0 * j / (n_cl - 1) - 1.0), -0.069 - sw - 0.016 * cos(j * pi * 1.45 + k_r * 0.42), tz))
                    for j in range(n_cl - 1, -1, -1)
                ]
                chlamys_rows.append(front + back)
            self.g.loft(IVORY, chlamys_rows, smooth=True)
            self.cord(
                [
                    (x - 0.095, 0.032, 0.742, 0.017),
                    (x + 0.015, 0.058, 0.692, 0.015),
                    (x + 0.112, 0.008, 0.735, 0.017),
                ]
            )
        if gesture == "strike":
            near = ((x - 0.232, 0.038, 0.825), (x - 0.105, 0.052, 0.962))
            far = ((x + 0.185, -0.035, 0.588), (x + 0.302, 0.032, 0.535))
        elif gesture == "thrust":
            near = ((x - 0.218, 0.043, 0.605), (x - 0.175, 0.082, 0.785))
            far = ((x + 0.224, -0.013, 0.742), (x + 0.348, 0.026, 0.715))
        elif gesture == "wave":
            near = ((x - 0.205, 0.044, 0.665), (x - 0.285, 0.068, 0.790))
            far = ((x + 0.188, -0.012, 0.825), (x + 0.172, 0.042, 0.965))
        elif gesture == "gather":
            near = ((x - 0.182, 0.048, 0.545), (x - 0.125, 0.072, 0.440))
            far = ((x + 0.208, 0.010, 0.785), (x + 0.302, 0.048, 0.855))
        elif gesture == "brace":
            near = ((x - 0.195, 0.038, 0.742), (x - 0.288, 0.056, 0.665))
            far = ((x + 0.192, -0.010, 0.608), (x + 0.312, 0.042, 0.582))
        elif gesture == "ward":
            near = ((x - 0.165, 0.044, 0.545), (0.045, 0.086, 0.562))
            far = ((x + 0.155, -0.020, 0.818), (x + 0.275, 0.028, 0.885))
        else:
            near = ((x - 0.180, 0.048, 0.535), (0.012, 0.108, 0.438))
            far = ((x + 0.192, -0.005, 0.604), (x + 0.295, 0.046, 0.635))
        self.limb((x - 0.112, 0.017, 0.726), *near)
        self.limb((x + 0.113, -0.01, 0.726), *far)
        if gesture == "strike":
            a, b, c = near[1]
            self.cord(
                [
                    (a + 0.032, b, c - 0.042, 0.011),
                    (a - 0.031, b, c + 0.042, 0.015),
                    (a - 0.155, b, c + 0.119, 0.009),
                    (a - 0.178, b, c + 0.14, 0.002),
                ],
                GOLD,
                smooth=False,
            )
        if gesture == "ward":
            self.buckler(x + 0.205, 0.088, 0.672, 0.148)
        if gesture == "thrust":
            a, b, c = far[1]
            self.cord(
                [
                    (a - 0.58, b - 0.031, c + 0.112, 0.008),
                    (a + 0.088, b, c - 0.018, 0.008),
                    (a + 0.156, b, c - 0.031, 0.002),
                ],
                GOLD,
                n=6,
                smooth=False,
            )

    def horse(self, centaur=False, stride=0):
        # Refined equine torso with rising withers, sleek rib barrel & sloping muscular croup.
        self.cord(
            [
                (-0.320, 0, 0.440, 0.062),
                (-0.242, 0, 0.456, 0.124),
                (-0.130, 0, 0.440, 0.118),
                (0.012, 0, 0.418, 0.114),
                (0.125, 0, 0.444, 0.130),
                (0.195, 0, 0.464, 0.098),
            ]
        )
        self.oval((-0.245, 0.024, 0.418), (0.106, 0.090, 0.118))
        self.oval((0.148, 0.022, 0.432), (0.104, 0.092, 0.114))
        for s in (-1, 1):
            y = 0.064 * s
            u = stride * 0.042
            # Hind leg: stifle -> gaskin -> hock -> cannon -> fetlock -> hoof.
            self.cord(
                [
                    (-0.258, y, 0.442, 0.080),
                    (-0.180, y, 0.305, 0.060),
                    (-0.272 + s * 0.058, y, 0.175, 0.028),
                    (-0.292 + s * 0.082 + u, y, 0.068, 0.017),
                    (-0.264 + s * 0.082 + u, y, 0.028, 0.024),
                ]
            )
            lifted = s == 1
            z = 0.152 + u if lifted else 0.028
            self.cord(
                [
                    (0.154, y, 0.448, 0.066),
                    (0.162, y, 0.332, 0.044),
                    ((0.305 if lifted else 0.140), y, (0.312 if lifted else 0.196), 0.027),
                    ((0.272 if lifted else 0.176), y, z + 0.044, 0.016),
                    ((0.298 if lifted else 0.200), y, z, 0.024),
                ]
            )
        # Flowing tapered equine tail.
        self.cord(
            [
                (-0.326, -0.016, 0.512, 0.032),
                (-0.405, 0.004, 0.442, 0.038),
                (-0.448, 0.028, 0.318, 0.029),
                (-0.418, 0.054, 0.178, 0.015),
                (-0.442, 0.058, 0.125, 0.006),
            ],
            SHADE,
        )
        if not centaur:
            self.neck()

    def neck(self):
        # Powerful arched Parthenon horse neck, muscular jowl, flared muzzle & wind-blown mane.
        self.cord(
            [
                (0.085, -0.006, 0.422, 0.098),
                (0.132, 0.0, 0.548, 0.114),
                (0.146, 0.002, 0.672, 0.090),
                (0.208, 0.008, 0.768, 0.076),
                (0.270, 0.016, 0.780, 0.060),
            ]
        )
        # Rounded jaw/jowl & tapered facial profile.
        self.oval((0.268, 0.017, 0.728), (0.076, 0.066, 0.082))
        self.cord(
            [
                (0.246, 0.008, 0.782, 0.055),
                (0.308, 0.018, 0.742, 0.060),
                (0.362, 0.024, 0.676, 0.042),
                (0.402, 0.028, 0.638, 0.040),
                (0.408, 0.028, 0.614, 0.029),
            ]
        )
        self.oval((0.404, 0.062, 0.636), (0.016, 0.007, 0.011), SHADE, n=7)
        self.oval((0.306, 0.070, 0.752), (0.014, 0.012, 0.012), SHADE, n=7)
        self.cord(
            [(0.285, 0.062, 0.770, 0.011), (0.312, 0.073, 0.774, 0.009), (0.332, 0.062, 0.762, 0.005)],
            smooth=False,
        )
        for s in (-1, 1):
            self.cord(
                [
                    (0.244, s * 0.026, 0.806, 0.026),
                    (0.252, s * 0.042, 0.852, 0.019),
                    (0.262, s * 0.055, 0.892, 0.004),
                ]
            )
        # Sculpted thick arched mane crest.
        self.cord(
            [
                (0.025, 0, 0.530, 0.028),
                (0.054, 0, 0.662, 0.042),
                (0.112, 0, 0.764, 0.044),
                (0.166, 0, 0.810, 0.042),
                (0.242, 0, 0.836, 0.024),
            ],
            SHADE,
        )
        if not self.relief:
            for i in range(13):
                a = i / 12
                t = 0.55 + 0.275 * a
                x = 0.042 + 0.175 * a * a
                self.cord(
                    [
                        (x - 0.028, 0.012, t, 0.015),
                        (x + 0.008, 0.052, t - 0.016, 0.018),
                        (x + 0.042, 0.066, t - 0.050, 0.007),
                    ],
                    SHADE,
                    n=7,
                )
            # Crisp bronze-gold headstall bridle & reins.
            self.cord(
                [
                    (0.242, 0.052, 0.824, 0.009),
                    (0.266, 0.084, 0.748, 0.009),
                    (0.394, 0.078, 0.630, 0.008),
                    (0.415, 0.064, 0.606, 0.006),
                ],
                GOLD,
            )
            self.cord(
                [(0.376, 0.072, 0.624, 0.008), (0.258, 0.104, 0.576, 0.009), (0.045, 0.114, 0.594, 0.007)],
                GOLD,
            )


def _chariot_wheel(g, cx, cy, cz, r):
    """Refined four-spoked Classical chariot wheel peeking behind West pediment teams."""
    rim = [(cx + r * cos(i * tau / 28), cy, cz + r * sin(i * tau / 28), r * 0.075) for i in range(29)]
    g.tube(IVORY, [p[:3] for p in rim], [p[3] for p in rim], 7)
    g.ell(GOLD, (cx, cy + 0.02, cz), (r * 0.16, r * 0.10, r * 0.16), 10)
    for k in range(4):
        a = k * pi * 0.5 + 0.35
        g.tube(
            IVORY,
            [(cx, cy, cz), (cx + r * 0.95 * cos(a), cy, cz + r * 0.95 * sin(a))],
            [r * 0.045, r * 0.036],
            6,
        )


def metope(g, index, side):
    """Two-figure narrative relief. Local axes are right, out of the field, up."""
    sign = 1 if ((index * 3 + ord(side)) % 7) < 4 else -1
    phase = (index * 7 + ord(side)) % 13
    step = sin(index * 2.31 + 0.41 * ord(side))

    def actor(x, y, z, h, s):
        return _Carving(g, x * (0.983 if side in ("W", "S") else 0.896) * sign, y, z, h, s * sign, True)

    if side in ("S", "W"):
        h = 0.767 + 0.039 * step
        ox = -0.175 + 0.015 * step
        horse = actor(ox, 0.112, 0.054, h, 1)
        horse.horse(centaur=side == "S", stride=step)
        if side == "S":
            half = actor(ox + h * 0.155, 0.084, 0.077, 0.964 + 0.033 * step, 1)
            half.figure(
                0.038 * step - 0.013, ("strike", "wave", "thrust")[phase % 3], "beard", riding="centaur"
            )
        else:
            rider = actor(ox - 0.031, 0.154, 0.256, 0.696 + 0.026 * step, 1)
            rider.figure(0.064 * step, "strike" if index % 2 else "thrust", "helm", riding=True)
        defender = actor(0.302, 0.061, 0.048, 0.71 + 0.061 * step, -1)
        defender.figure(
            0.055 * step - 0.025,
            ("ward", "ward", "strike", "thrust")[phase % 4],
            "helm" if phase % 2 else "beard",
        )
    else:
        winner = actor(-0.24, 0.069, 0.046, 0.902 + 0.038 * step, 1)
        pose = ("strike", "thrust", "wave")[phase % 3]
        winner.figure(
            0.061 * step + 0.013,
            pose,
            ("helm" if side == "N" or index % 3 else "knot"),
            draped=side == "E" and index % 3 == 0,
        )
        low = phase % 4 == 1
        opponent = actor(0.299, 0.058, 0.048, 0.809 - 0.064 * step, -1)
        opponent.figure(
            -0.057 * step,
            "ward" if phase % 2 else "strike",
            "beard" if side == "E" else "knot",
            draped=side == "N" and index % 3 == 1,
            seat=low,
        )
    g.tube(
        SHADE,
        [(-0.495, 0.014, 0.034), (-0.152, 0.028, 0.039), (0.181, 0.027, 0.037), (0.498, 0.014, 0.033)],
        [0.019, 0.032, 0.031, 0.018],
        n=6,
    )


def _pediment_reclining(g, x, scale, sign, draped):
    """Elgin-inspired reclining river god/deity leaning gracefully over rocky drapery."""
    m = _Carving(g, x, 0.34, 0, scale, sign)
    # Sculpted plinth/rock & draped cloth cushion supporting torso.
    m.oval((-0.02, -0.01, 0.072), (0.48, 0.115, 0.072), SHADE)
    m.oval((0.36, -0.01, 0.088), (0.19, 0.105, 0.086), SHADE)
    # Fluid twisting torso (shoulders turned slightly forward toward viewer!).
    m.rings(
        [
            (-0.02, 0.00, 0.125, 0.102, 0.088),
            (0.11, 0.008, 0.178, 0.095, 0.084),
            (0.24, 0.014, 0.258, 0.118, 0.094),
            (0.36, 0.010, 0.332, 0.112, 0.082),
            (0.41, 0.008, 0.376, 0.056, 0.048),
        ]
    )
    m.head(0.448, 0.012, 0.432, "knot" if draped else "beard")
    # Supporting elbow pressed firmly down + extended graceful resting arm.
    m.limb((0.358, -0.032, 0.312), (0.495, -0.015, 0.185), (0.525, 0.034, 0.042))
    m.limb((0.268, 0.054, 0.286), (0.118, 0.086, 0.228), (-0.078, 0.082, 0.218))
    # Heroic flowing legs with bent raised knee rising gently under the gable slope.
    m.limb((0.008, -0.026, 0.132), (-0.252, -0.048, 0.124), (-0.532, -0.068, 0.034), True)
    m.limb((-0.022, 0.026, 0.124), (-0.188, 0.034, 0.292), (-0.412, 0.072, 0.034), True)
    if draped:
        # Sweeping organic himation folds across thighs & hips (wet-drapery ridges, no floating tubes).
        m.rings(
            [
                (-0.41, 0.008, 0.065, 0.112, 0.095),
                (-0.27, 0.016, 0.145, 0.128, 0.104),
                (-0.14, 0.018, 0.182, 0.136, 0.106),
                (-0.01, 0.012, 0.138, 0.132, 0.100),
                (0.11, 0.010, 0.155, 0.112, 0.092),
            ],
            pleats=12,
            diag=2.1,
        )
        m.cord(
            [
                (0.14, 0.082, 0.295, 0.022),
                (0.03, 0.106, 0.195, 0.024),
                (-0.10, 0.104, 0.118, 0.020),
                (-0.24, 0.096, 0.072, 0.014),
            ]
        )


def _pediment_tree(g):
    """Gnarled sacred Attic olive tree with branching boughs & layered lanceolate leaf clusters."""
    # Flared ancient trunk root anchored cleanly on pediment floor.
    trunk = [
        (0.0, 0.17, -0.02, 0.165),
        (0.02, 0.17, 0.14, 0.122),
        (-0.07, 0.16, 0.48, 0.102),
        (0.06, 0.16, 0.88, 0.092),
        (-0.05, 0.15, 1.28, 0.080),
        (0.02, 0.16, 1.66, 0.056),
        (0.05, 0.17, 2.02, 0.030),
    ]
    pts = _smooth_pts(trunk, 3)
    g.tube(OLIVE_WOOD, [p[:3] for p in pts], [p[3] for p in pts], 10)
    # Root buttresses gripping the stone floor.
    for s in (-1, 1):
        rpts = _smooth_pts([(0.0, 0.17, 0.20, 0.058), (s * 0.14, 0.18, 0.06, 0.046), (s * 0.28, 0.19, 0.01, 0.022)], 2)
        g.tube(OLIVE_WOOD, [p[:3] for p in rpts], [p[3] for p in rpts], 7)

    # Organic primary boughs radiating gracefully to fit the apex triangle.
    boughs = [
        [(-0.03, 0.15, 1.22, 0.056), (-0.34, 0.16, 1.52, 0.040), (-0.64, 0.14, 1.78, 0.022)],
        [(0.04, 0.16, 1.15, 0.058), (0.36, 0.15, 1.48, 0.042), (0.68, 0.14, 1.72, 0.022)],
        [(-0.02, 0.16, 1.55, 0.046), (-0.28, 0.18, 1.96, 0.030), (-0.48, 0.16, 2.28, 0.016)],
        [(0.03, 0.16, 1.50, 0.048), (0.28, 0.17, 1.92, 0.032), (0.50, 0.15, 2.26, 0.016)],
        [(0.01, 0.16, 1.72, 0.038), (-0.06, 0.18, 2.22, 0.024), (0.04, 0.17, 2.66, 0.012)],
        [(-0.06, 0.17, 0.96, 0.042), (-0.32, 0.19, 1.16, 0.026), (-0.52, 0.18, 1.32, 0.014)],
        [(0.07, 0.16, 0.94, 0.040), (0.30, 0.18, 1.16, 0.025), (0.50, 0.17, 1.34, 0.014)],
    ]
    local_rng = Random(719)
    for bough in boughs:
        bp = _smooth_pts(bough, 3)
        g.tube(OLIVE_WOOD, [p[:3] for p in bp], [p[3] for p in bp], 8)
        # Crown each bough with lush multi-layered clusters of sculpted lanceolate olive leaves.
        for idx, (bx, by, bz, _) in enumerate(bp[1:]):
            n_leaves = 5 if idx < len(bp) - 2 else 7
            for k in range(n_leaves):
                ang = local_rng.uniform(0, tau)
                tilt = local_rng.uniform(0.15, 0.72)
                ln = local_rng.uniform(0.14, 0.25)
                dx = cos(ang) * ln
                dz = sin(ang) * ln * 0.85 + 0.04 * tilt
                dy = local_rng.uniform(-0.07, 0.09)
                mat = GOLD if local_rng.random() < 0.07 else OLIVE_LEAF
                g.tube(
                    mat,
                    [
                        (bx, by, bz),
                        (bx + dx * 0.45, by + dy + 0.035, bz + dz * 0.55),
                        (bx + dx, by + dy, bz + dz),
                    ],
                    [0.010, 0.046, 0.008],
                    7,
                )
        # Small olive fruits peeking softly in gilt-bronze near inner clusters.
        ex, ey, ez, _ = bp[len(bp) // 2]
        for k in range(2):
            g.ell(GOLD, (ex + local_rng.uniform(-0.08, 0.08), ey + 0.06, ez + local_rng.uniform(-0.06, 0.06)), (0.026, 0.022, 0.032), 7)


def pediment(g, east, ruined):
    """Suggested ensembles within the sloping tympanum. No intact gods in the ruin."""
    if ruined:
        return
    if east:
        # Zeus seated, Athena armed. Other gods react to the birth.
        zeus = _Carving(g, -0.786, 0.34, 0, 2.457, 1)
        zeus.figure(-0.058, "rest", "beard", seat=True, cloak=True)
        zeus.cord(
            [(-0.143, -0.061, 0.066, 0.025), (-0.143, -0.061, 0.687, 0.024), (-0.138, -0.061, 0.827, 0.011)],
            SHADE,
            smooth=False,
        )
        zeus.cord(
            [(0.244, 0.062, 0.006, 0.011), (0.244, 0.062, 0.621, 0.012), (0.248, 0.062, 1.034, 0.01)],
            GOLD,
            smooth=False,
        )
        athena = _Carving(g, 0.83, 0.35, 0, 2.411, -1)
        athena.figure(-0.06, "ward", "helm", draped=True)
        athena.cord(
            [
                (-0.194, 0.086, 0.032, 0.008),
                (-0.151, 0.091, 0.637, 0.01),
                (-0.128, 0.097, 1.026, 0.01),
                (-0.125, 0.097, 1.069, 0.021),
                (-0.123, 0.097, 1.109, 0.001),
            ],
            GOLD,
            smooth=False,
        )
        for sign in (-1, 1):
            _Carving(g, sign * 2.19, 0.32, 0, 2.176, sign).figure(0.031, "wave", "knot", True)
            _Carving(g, sign * 3.395, 0.35, 0, 1.952, -sign).figure(-0.053, "rest", "knot", True)
            _Carving(g, sign * 4.65, 0.36, 0, 1.719, sign).figure(
                0.023, "wave", "beard" if sign < 0 else "knot", True
            )
            for k in range(2):
                _Carving(
                    g, sign * (5.887 + 1.064 * k), 0.30 + 0.089 * k, 0, 1.603 - 0.195 * k, -sign
                ).figure(0.041 - 0.093 * k, "rest", "knot", True, seat=True)
            _pediment_reclining(g, sign * 8.32, 1.626, -sign, sign > 0)
            for j in range(4):
                scale = 1.011 - j * 0.097
                horse = _Carving(
                    g, sign * (9.631 + 0.446 * j), 0.19 + 0.159 * j, -0.301 * scale, scale, -sign
                )
                horse.neck()
            for j in range(7):
                g.ell(SHADE, (sign * (9.291 + 0.416 * j), 0.371, 0.073), (0.351, 0.24, 0.07 + 0.007 * sin(j)))
    else:
        _pediment_tree(g)
        athena = _Carving(g, -0.89, 0.38, 0, 2.42, 1)
        athena.figure(-0.105, "ward", "helm", draped=True)
        athena.cord(
            [
                (-0.328, 0.029, 0.123, 0.008),
                (-0.173, 0.071, 0.583, 0.011),
                (-0.014, 0.06, 1.061, 0.01),
                (-0.009, 0.06, 1.09, 0.022),
                (0.003, 0.06, 1.142, 0.002),
            ],
            GOLD,
            smooth=False,
        )
        lord = _Carving(g, 0.96, 0.35, 0, 2.52, -1)
        lord.figure(-0.115, "wave", "beard", draped=False, cloak=True)
        lord.cord([(0.239, 0.043, 0.042, 0.010), (0.129, 0.037, 1.017, 0.011)], GOLD, smooth=False)
        for i in (-1, 0, 1):
            lord.cord(
                [
                    (0.129, 0.037, 1.008, 0.011),
                    (0.119 + i * 0.048, 0.036, 1.028, 0.012),
                    (0.105 + i * 0.048, 0.039, 1.112, 0.003),
                ],
                GOLD,
                smooth=False,
            )
        for sign in (-1, 1):
            _Carving(g, sign * 2.46, 0.35, 0, 2.04, -sign).figure(
                0.088 if sign < 0 else -0.062, "gather" if sign < 0 else "brace", "knot", True
            )
            _chariot_wheel(g, sign * 5.02, 0.25, 0.52, 0.44)
            for i in range(2):
                _Carving(g, sign * (4.265 - 0.402 * i), 0.275 + 0.285 * i, 0, 1.742 - 0.078 * i, -sign).horse(
                    stride=sign
                )
            _Carving(g, sign * 5.65, 0.355, 0, 1.66, -sign).figure(0.082, "rest", "knot", True)
            _Carving(g, sign * 6.62, 0.34, 0, 1.48, -sign).figure(-0.053, "rest", "beard", False, True)
            _Carving(g, sign * 7.60, 0.295, 0, 1.22, sign).figure(-0.063, "wave", "knot", True, True)
            _pediment_reclining(g, sign * 8.98, 1.56, -sign, True)
            _pediment_reclining(g, sign * 10.68, 1.27, -sign, False)


def athena(g):
    """Museum-grade chryselephantine Athena Parthenos after Varvakeion statuette (NAM Γ129)."""

    def ring(x, y, z, r, d=None, n=36):
        return [(x + r * cos(tau * j / n), y + (d or r) * sin(tau * j / n), z) for j in range(n)]

    def rod(m, a, b, r, s=None, n=12):
        g.tube(m, [a, b], [r, s or r], n)

    def scord(m, pts, n=12):
        sp = _smooth_pts(pts, 3)
        g.tube(m, [p[:3] for p in sp], [p[3] for p in sp], n)

    # ── 1. Stepped Pentelic & Eleusinian limestone pedestal + Birth of Pandora gilt frieze ──
    for z, w, d, h, m in [
        (0.11, 7.62, 3.74, 0.22, IVORY),
        (0.27, 7.36, 3.52, 0.10, IVORY),
        (0.56, 7.18, 3.36, 0.48, ELEUS),
        (0.84, 7.34, 3.48, 0.08, GOLD),
        (0.95, 7.50, 3.60, 0.14, IVORY),
        (1.03, 7.38, 3.50, 0.04, GOLD),
    ]:
        g.box(m, (0, 0, z), (w, d, h), b=0.018)
    # 17 varied gilded classical relief deities enacting the Birth of Pandora along the front face.
    for idx in range(-8, 9):
        fx = idx * 0.405
        fz = 0.34
        tilt = 0.045 * sin(idx * 1.7)
        raise_l = idx % 3 == 0
        raise_r = idx % 2 == 0
        # Draped lower robe
        g.loft(
            GOLD,
            [
                [(fx - 0.088, 1.685, fz), (fx + 0.088, 1.685, fz), (fx + 0.075, 1.745, fz), (fx - 0.075, 1.745, fz)],
                [(fx - 0.068 + tilt, 1.685, fz + 0.22), (fx + 0.068 + tilt, 1.685, fz + 0.22), (fx + 0.058 + tilt, 1.752, fz + 0.22), (fx - 0.058 + tilt, 1.752, fz + 0.22)],
                [(fx - 0.072 + tilt * 1.2, 1.685, fz + 0.34), (fx + 0.072 + tilt * 1.2, 1.685, fz + 0.34), (fx + 0.052 + tilt * 1.2, 1.748, fz + 0.34), (fx - 0.052 + tilt * 1.2, 1.748, fz + 0.34)],
            ],
            smooth=True,
        )
        g.ell(GOLD, (fx + tilt * 1.3, 1.732, fz + 0.402), (0.044, 0.036, 0.052), 8)
        g.tube(
            GOLD,
            [(fx - 0.068 + tilt, 1.725, fz + 0.32), (fx - 0.125 + tilt, 1.745, fz + (0.41 if raise_l else 0.24))],
            [0.020, 0.012],
            6,
        )
        g.tube(
            GOLD,
            [(fx + 0.068 + tilt, 1.725, fz + 0.32), (fx + 0.125 + tilt, 1.745, fz + (0.40 if raise_r else 0.24))],
            [0.020, 0.012],
            6,
        )

    # ── 2. Tyrrhenian thick-soled gilt sandals & sculpted ivory toes ──
    for side_idx, (x, y, rot_z) in enumerate([(-0.56, 0.62, -0.10), (0.64, 0.44, 0.24)]):
        g.ell(GOLD, (x, y, 1.15), (0.37, 0.72, 0.115), 24)
        g.ell(BRONZE, (x, y, 1.15), (0.385, 0.735, 0.042), 24)
        g.ell(CHRYS_IVORY, (x, y - 0.05, 1.31), (0.31, 0.60, 0.145), 20)
        # Sculpted five ivory toes peaking over the gilded sandal edge.
        for ti in range(5):
            tx = x + (ti - 2.0) * 0.115 * (-1 if side_idx else 1)
            tr = 0.072 - ti * 0.008
            ty = y + 0.50 - ti * 0.028
            g.ell(CHRYS_IVORY, (tx, ty, 1.29), (tr, tr * 1.35, 0.055), 10)
        for k in (-1, 1):
            rod(GOLD, (x + 0.27 * k, y + 0.34, 1.30), (x - 0.16 * k, y - 0.04, 1.56), 0.038, 0.032, 8)
            rod(GOLD, (x + 0.22 * k, y - 0.08, 1.32), (x + 0.18 * k, y + 0.22, 1.48), 0.032, 0.028, 8)

    # ── 3. Asymmetric contrapposto peplos & V-draped apoptygma overfold ──
    n_drape = 180
    # Main skirt (z=1.34..6.22): deep Doric vertical flutes on right (-X), clinging bent left knee (+X, z=3.2..4.4).
    skirt_rows = []
    skirt_levels = [
        (1.34, -0.02, 1.38, 0.96, 0.095),
        (1.62, -0.02, 1.36, 0.95, 0.096),
        (2.05, -0.02, 1.30, 0.92, 0.094),
        (2.55, -0.02, 1.26, 0.90, 0.092),
        (3.05, -0.01, 1.23, 0.88, 0.090),
        (3.52, 0.00, 1.21, 0.87, 0.086),
        (3.96, -0.01, 1.19, 0.85, 0.082),
        (4.42, -0.03, 1.17, 0.83, 0.078),
        (4.92, -0.05, 1.12, 0.78, 0.072),
        (5.45, -0.05, 1.03, 0.71, 0.064),
        (5.90, -0.03, 0.92, 0.66, 0.054),
        (6.22, -0.02, 0.84, 0.62, 0.044),
    ]
    for z, cx, w, d, amp in skirt_levels:
        row = []
        # Contrapposto bent left knee presses softly forward around x=+0.45, y=+front, z=3.55..4.15.
        knee_z = max(0.0, 1.0 - ((z - 3.72) / 1.05) ** 2)
        thigh_z = max(0.0, 1.0 - ((z - 4.85) / 1.25) ** 2)
        for i in range(n_drape):
            a = tau * i / n_drape
            ca, sa = cos(a), sin(a)
            front = max(0.0, sa)
            left_side = max(0.0, ca)
            knee_mask = (max(0.0, cos(a - 1.08)) ** 3.2) * knee_z
            thigh_mask = (max(0.0, cos(a - 1.02)) ** 2.6) * thigh_z
            # Deep vertical catenary pleats on straight right leg; taut smooth cloth over bent left knee!
            flute_phase = 16.0 * (a + 0.045 * sin(2 * a + 0.42 * z))
            deep_fold = 0.78 * cos(flute_phase) + 0.22 * cos(2 * flute_phase + 0.35) - 0.16 * abs(cos(flute_phase))
            # Soft diagonal radiating tension ridges fanning from knee cap.
            diag_fold = 0.38 * sin(18.0 * (a - 0.28 * (z - 3.72))) * thigh_mask
            damp = max(0.14, 1.0 - 0.84 * knee_mask - 0.32 * thigh_mask)
            r = 1.0 + amp * (deep_fold * damp + diag_fold)
            px = cx + w * r * ca + 0.08 * knee_mask
            py = d * r * sa + 0.26 * knee_mask + 0.13 * thigh_mask
            row.append((px, py, z))
        skirt_rows.append(row)
    g.loft(GOLD, skirt_rows)
    g.tube(BRONZE, skirt_rows[0] + [skirt_rows[0][0]], [0.030] * (n_drape + 1), 6)

    # Apoptygma (overfold) with graceful scalloped V-lower edge & soft kolpos pouch over the waist.
    apo_rows = []
    apo_fracs = [0.0, 0.10, 0.24, 0.40, 0.56, 0.70, 0.82, 0.92, 1.0]
    for f in apo_fracs:
        row = []
        # Base waist-to-shoulder profile + soft feminine chest fullness around f=0.72..0.85.
        w = 1.24 - 0.34 * sin(pi * min(1.0, f * 1.15)) + 0.42 * max(0.0, (f - 0.42) / 0.58) ** 0.85
        d = 0.89 - 0.21 * sin(pi * min(1.0, f * 1.15)) + 0.16 * max(0.0, (f - 0.42) / 0.58) ** 0.90
        if f > 0.90:
            t_sh = (f - 0.90) / 0.10
            w *= 1.0 - 0.58 * t_sh
            d *= 1.0 - 0.42 * t_sh
        amp = 0.078 * (1.0 - 0.52 * f)
        for i in range(n_drape):
            a = tau * i / n_drape
            ca, sa = cos(a), sin(a)
            # Signature V-shaped dipping overfold sides / slightly higher center front.
            dip = 0.36 * (cos(2 * a) ** 2) * (1.0 - f) ** 1.35
            z = 4.78 + f * 3.56 - dip
            # Soft kolpos overhang swelling gently just above the girdle.
            kolpos = 0.12 * max(0.0, 1.0 - ((f - 0.34) / 0.16) ** 2)
            # Sculpted feminine bust beneath clinging upper peplos folds.
            bust_f = max(0.0, 1.0 - ((f - 0.72) / 0.16) ** 2)
            bust = 0.19 * bust_f * max(0.0, sa) * (max(0.0, cos(a - 1.15)) ** 2.2 + max(0.0, cos(a - 1.99)) ** 2.2)
            flute_phase = 20.0 * (a + 0.04 * sin(3 * a + 0.5 * z))
            fold = 0.72 * cos(flute_phase) + 0.28 * cos(2 * flute_phase + 0.4)
            r = 1.0 + amp * fold * (1.0 - 0.45 * bust_f) + kolpos
            row.append((w * r * ca, d * r * sa + bust, z))
        apo_rows.append(row)
    g.loft(GOLD, apo_rows)
    g.tube(BRONZE, apo_rows[0] + [apo_rows[0][0]], [0.025] * (n_drape + 1), 6)

    # ── 4. Twisted cord girdle & twin knotted gilded-bronze serpents at waist ──
    belt_pts = [
        (0.95 * cos(tau * i / 72), 0.72 * sin(tau * i / 72), 6.18 - 0.06 * sin(tau * i / 72) ** 2 + 0.015 * sin(tau * i / 3), 0.056)
        for i in range(73)
    ]
    g.tube(BRONZE, [p[:3] for p in belt_pts], [p[3] for p in belt_pts], 10)
    for k in (-1, 1):
        sk = [
            (k * 0.48, 0.67, 6.16, 0.052),
            (k * 0.22, 0.78, 6.11, 0.058),
            (k * 0.05, 0.85, 6.18, 0.055),
            (-k * 0.14, 0.90, 6.14, 0.060),
            (-k * 0.25, 0.93, 6.08, 0.048),
        ]
        scord(SERPENT, sk, 10)
        g.ell(GOLD, (-k * 0.27, 0.94, 6.07), (0.052, 0.072, 0.046), 10)
        g.ell(OBSIDIAN, (-k * 0.30, 0.99, 6.08), (0.016, 0.014, 0.016), 6)

    # ── 5. Scaly Aegis capelet, 14 curling fringe snakes & Medusa Gorgoneion ──
    aegis_rows = []
    n_ae = 96
    for row_i, frac in enumerate((0.0, 0.22, 0.48, 0.74, 1.0)):
        row = []
        for i in range(n_ae):
            a = tau * i / n_ae
            ca, sa = cos(a), sin(a)
            # Scalloped V-capelet plunging deeply across chest & back, hugging shoulders.
            v_dip = 0.72 * (abs(sa) ** 1.45) * (1.0 - frac)
            scallop = 0.08 * sin(12 * a) * (1.0 - frac)
            z = 7.42 + frac * 1.02 - v_dip - scallop
            rx = (1.42 - 0.18 * (1.0 - frac)) * (1.0 - 0.56 * max(0.0, frac - 0.65) / 0.35)
            ry = (0.98 - 0.12 * (1.0 - frac)) * (1.0 - 0.45 * max(0.0, frac - 0.65) / 0.35)
            bust_bump = 0.14 * max(0.0, sa) * (1.0 - 0.5 * abs(frac - 0.48))
            row.append((rx * ca, ry * sa + bust_bump, z))
        aegis_rows.append(row)
    g.loft(BRONZE, aegis_rows)
    # Sculpted overlapping gilded-bronze scales across the front & shoulders of the Aegis!
    for srow in range(5):
        fr = 0.14 + srow * 0.15
        cnt = 17 - srow
        for j in range(cnt):
            a = 0.14 + (pi - 0.28) * (j + 0.5 * (srow % 2)) / max(1, cnt - 1)
            ca, sa = cos(a), sin(a)
            v_dip = 0.72 * (abs(sa) ** 1.45) * (1.0 - fr)
            z = 7.42 + fr * 1.02 - v_dip
            rx = (1.43 - 0.18 * (1.0 - fr)) * (1.0 - 0.56 * max(0.0, fr - 0.65) / 0.35)
            ry = (0.99 - 0.12 * (1.0 - fr)) * (1.0 - 0.45 * max(0.0, fr - 0.65) / 0.35)
            bust_bump = 0.145 * max(0.0, sa) * (1.0 - 0.5 * abs(fr - 0.48))
            g.ell(GOLD, (rx * ca, ry * sa + bust_bump + 0.015, z), (0.095, 0.042, 0.095), 8)
    # 14 rearing sculpted fringe snakes curling dynamically along the scalloped Aegis edge.
    for j in range(14):
        a = 0.10 + (pi - 0.20) * j / 13.0
        ca, sa = cos(a), sin(a)
        z0 = 7.42 - 0.72 * (abs(sa) ** 1.45)
        x0, y0 = 1.26 * ca, 0.96 * sa + 0.08 * sa
        out_dir = 1 if ca >= 0 else -1
        scord(
            SERPENT,
            [
                (x0, y0, z0 + 0.08, 0.042),
                (x0 + 0.14 * ca, y0 + 0.18 * sa, z0 - 0.06, 0.038),
                (x0 + 0.22 * ca + out_dir * 0.06, y0 + 0.30 * sa, z0 + 0.06, 0.030),
                (x0 + 0.18 * ca + out_dir * 0.10, y0 + 0.36 * sa, z0 + 0.16, 0.022),
            ],
            8,
        )
        g.ell(GOLD, (x0 + 0.18 * ca + out_dir * 0.11, y0 + 0.37 * sa, z0 + 0.17), (0.026, 0.036, 0.026), 7)

    # Central Medusa Gorgoneion medallion (serene face framed by coiled snakes & tiny wings!).
    mx, my, mz = 0.0, 1.07, 7.52
    g.ell(BRONZE, (mx, my - 0.02, mz), (0.42, 0.12, 0.44), 24)
    g.ell(GOLD, (mx, my + 0.04, mz), (0.32, 0.14, 0.36), 22)
    g.ell(CHRYS_IVORY, (mx, my + 0.11, mz), (0.21, 0.10, 0.25), 18)
    for k in (-1, 1):
        g.ell(OBSIDIAN, (k * 0.075, my + 0.195, mz + 0.045), (0.028, 0.015, 0.024), 7)
        # Tiny Gorgoneion temple wings.
        g.tube(
            GOLD,
            [(k * 0.18, my + 0.08, mz + 0.18), (k * 0.34, my + 0.06, mz + 0.28), (k * 0.44, my + 0.03, mz + 0.34)],
            [0.040, 0.052, 0.012],
            7,
        )
    rod(CHRYS_IVORY, (0, my + 0.19, mz + 0.08), (0, my + 0.22, mz - 0.02), 0.024, 0.030, 8)
    g.ell(CREST_HAIR, (0, my + 0.195, mz - 0.09), (0.056, 0.018, 0.018), 8)
    for j in range(10):
        a = tau * j / 10
        g.tube(
            GOLD,
            [
                (0.24 * cos(a), my + 0.08, mz + 0.27 * sin(a)),
                (0.35 * cos(a + 0.2), my + 0.11, mz + 0.38 * sin(a + 0.2)),
                (0.41 * cos(a + 0.35), my + 0.09, mz + 0.43 * sin(a + 0.35)),
            ],
            [0.030, 0.024, 0.012],
            6,
        )

    # ── 6. High-resolution Classical chryselephantine neck, face & cascading wavy hair ──
    # Graceful neck with subtle sternocleidomastoid tendons & throat hollow.
    g.loft(
        CHRYS_IVORY,
        [
            ring(0, 0.02, 8.20, 0.44, 0.38, 36),
            ring(0, 0.01, 8.50, 0.39, 0.35, 36),
            ring(0, 0.02, 8.85, 0.37, 0.34, 36),
            ring(0, 0.04, 9.10, 0.41, 0.38, 36),
        ],
    )
    # Sculpted Classical Greek head (64 radial × 18 latitude rings with real facial planes!).
    head_rows = []
    n_hd = 64
    head_levels = [
        (8.62, 0.32, 0.14, 0.15),   # Chin tip
        (8.72, 0.21, 0.30, 0.31),   # Lower jaw / chin base
        (8.86, 0.14, 0.43, 0.44),   # Mouth plane
        (9.02, 0.11, 0.51, 0.51),   # Upper lip / philtrum
        (9.16, 0.09, 0.56, 0.56),   # Cheek / nose base
        (9.32, 0.06, 0.59, 0.60),   # Cheekbones / eyes
        (9.46, 0.05, 0.60, 0.61),   # Brow arch
        (9.64, 0.03, 0.61, 0.63),   # Forehead
        (9.84, 0.01, 0.60, 0.65),   # Cranium
        (10.06, -0.01, 0.52, 0.58), # Crown
        (10.22, -0.02, 0.32, 0.38), # Top
    ]
    for z, cy, rx, ry in head_levels:
        row = []
        eye_band = max(0.0, 1.0 - ((z - 9.31) / 0.12) ** 2)
        brow_band = max(0.0, 1.0 - ((z - 9.48) / 0.09) ** 2)
        cheek_band = max(0.0, 1.0 - ((z - 9.14) / 0.18) ** 2)
        mouth_band = max(0.0, 1.0 - ((z - 8.92) / 0.09) ** 2)
        nose_band = max(0.0, 1.0 - ((z - 9.24) / 0.21) ** 2) * (1.0 if z <= 9.48 else 0.0)
        for i in range(n_hd):
            a = tau * i / n_hd
            ca, sa = cos(a), sin(a)
            front = max(0.0, sa)
            # Nose bridge: straight crisp Greek Classical profile!
            nose = 0.115 * nose_band * (max(0.0, cos(a - pi * 0.5)) ** 14.0) * (1.15 - 0.55 * max(0.0, (z - 9.08) / 0.40))
            # Soft cheekbones, brow arch, subtle eye sockets & gentle mouth fullness.
            socket = -0.058 * eye_band * (max(0.0, cos(a - 1.18)) ** 10.0 + max(0.0, cos(a - 1.96)) ** 10.0)
            brow = 0.042 * brow_band * (max(0.0, cos(a - 1.16)) ** 5.0 + max(0.0, cos(a - 1.98)) ** 5.0)
            cheek = 0.036 * cheek_band * (max(0.0, cos(a - 0.92)) ** 4.0 + max(0.0, cos(a - 2.22)) ** 4.0)
            lips = 0.038 * mouth_band * (max(0.0, cos(a - pi * 0.5)) ** 9.0)
            chin_d = 0.022 * max(0.0, 1.0 - ((z - 8.68) / 0.10) ** 2) * (front ** 4.0)
            r_off = nose + socket + brow + cheek + lips + chin_d
            row.append(((rx + r_off * 0.35) * ca, cy + (ry + r_off) * sa, z))
        head_rows.append(row)
    g.loft(CHRYS_IVORY, head_rows)
    # Sculpted Classical eyelids, warm ivory sclera & deep bronze-umber irises tucked calmly under lids.
    for k in (-1, 1):
        ex, ey, ez = k * 0.200, 0.630, 9.315
        g.ell(CHRYS_IVORY, (ex, ey, ez), (0.098, 0.038, 0.032), 14)
        g.ell(OBSIDIAN, (ex * 0.96, ey + 0.032, ez - 0.002), (0.038, 0.018, 0.028), 12)
        # Upper & lower carved Classical eyelids framing serene heavy-lidded almond eyes
        g.tube(
            BRONZE,
            [(ex - 0.102 * k, ey - 0.006, ez - 0.002), (ex, ey + 0.044, ez + 0.032), (ex + 0.102 * k, ey - 0.006, ez - 0.004)],
            [0.013, 0.022, 0.012],
            8,
        )
        g.tube(
            CHRYS_IVORY,
            [(ex - 0.094 * k, ey - 0.004, ez - 0.002), (ex, ey + 0.040, ez - 0.028), (ex + 0.094 * k, ey - 0.002, ez - 0.004)],
            [0.010, 0.016, 0.009],
            7,
        )
        # Lower, calmer Classical brow arches sitting organically over the eye sockets
        g.tube(
            BRONZE,
            [(k * 0.056, 0.702, 9.410), (k * 0.208, 0.686, 9.436), (k * 0.376, 0.568, 9.402)],
            [0.016, 0.020, 0.011],
            8,
        )
    # Sculpted prominent straight Greek Classical nose bridge & delicate nostril wings!
    g.loft(
        CHRYS_IVORY,
        [
            [(-0.088, 0.610, 9.08), (0.0, 0.745, 9.09), (0.088, 0.610, 9.08), (0.0, 0.580, 9.08)],
            [(-0.068, 0.625, 9.18), (0.0, 0.748, 9.18), (0.068, 0.625, 9.18), (0.0, 0.590, 9.18)],
            [(-0.052, 0.640, 9.34), (0.0, 0.736, 9.34), (0.052, 0.640, 9.34), (0.0, 0.600, 9.34)],
            [(-0.046, 0.642, 9.48), (0.0, 0.715, 9.48), (0.046, 0.642, 9.48), (0.0, 0.602, 9.48)],
        ],
        smooth=True,
    )
    for k in (-1, 1):
        g.ell(CHRYS_IVORY, (k * 0.064, 0.660, 9.095), (0.036, 0.042, 0.030), 8)
    # Expressive bow-shaped softly parted Classical lips projected cleanly outside the jaw surface.
    g.tube(
        CREST_HAIR,
        [(-0.145, 0.580, 8.912), (-0.055, 0.652, 8.948), (0.0, 0.662, 8.936), (0.055, 0.652, 8.948), (0.145, 0.580, 8.912)],
        [0.010, 0.028, 0.022, 0.028, 0.010],
        8,
    )
    g.tube(
        CREST_HAIR,
        [(-0.125, 0.576, 8.888), (0.0, 0.648, 8.864), (0.125, 0.576, 8.888)],
        [0.008, 0.030, 0.008],
        8,
    )

    # Flowing waved bronze-gold temple hair & 4 articulated S-curl locks cascading over each shoulder.
    for k in (-1, 1):
        for j in range(4):
            pts = []
            for s in range(18):
                t = s / 17.0
                px = k * (0.48 + 0.095 * j + 0.14 * sin(t * pi * 0.85) + 0.055 * sin(s * 1.15 + j * 0.8))
                py = 0.22 - 0.12 * j + 0.56 * (t ** 1.1) + 0.04 * cos(s * 1.15)
                pz = 9.72 - 2.15 * t
                pr = 0.102 * (1.0 - 0.45 * t) + 0.016 * sin(s * 1.8)
                pts.append((px, py, pz, pr))
            g.tube(BRONZE, [p[:3] for p in pts], [p[3] for p in pts], 9)
        # Temple waves curving smoothly under the raised cheekpiece.
        scord(
            BRONZE,
            [(k * 0.16, 0.61, 9.64, 0.058), (k * 0.36, 0.56, 9.56, 0.072), (k * 0.55, 0.36, 9.42, 0.078), (k * 0.59, 0.12, 9.20, 0.068)],
            8,
        )

    # ── 7. Authentic Attic Triple-Crested Helmet (Sphinx + two Pegasoi + raised cheekpieces!) ──
    g.loft(
        GOLD,
        [
            ring(0, -0.02, 9.64, 0.68, 0.72, 48),
            ring(0, -0.02, 9.78, 0.73, 0.78, 48),
            ring(0, -0.02, 9.94, 0.70, 0.75, 48),
            ring(0, -0.02, 10.24, 0.62, 0.68, 48),
            ring(0, -0.02, 10.48, 0.40, 0.48, 48),
            ring(0, -0.02, 10.58, 0.18, 0.26, 48),
        ],
    )
    # Ornate frontal diadem/visor studded with tiny sculpted protome bosses across the brow.
    visor = [
        (0.71 * cos(a), 0.76 * sin(a) + 0.02, 9.71 + 0.11 * sin(a) ** 2, 0.062)
        for a in [0.10 + (pi - 0.20) * j / 24 for j in range(25)]
    ]
    g.tube(GOLD, [p[:3] for p in visor], [p[3] for p in visor], 9)
    for j in range(9):
        a = 0.28 + (pi - 0.56) * j / 8
        g.ell(GOLD, (0.76 * cos(a), 0.81 * sin(a) + 0.03, 9.78 + 0.10 * sin(a) ** 2), (0.055, 0.065, 0.072), 8)
    # Iconic raised sculpted cheekpieces (paragnathides) curving upward beside the temples.
    for k in (-1, 1):
        g.ell(GOLD, (k * 0.635, 0.22, 10.02), (0.125, 0.36, 0.46), 16)
        g.ell(BRONZE, (k * 0.67, 0.24, 10.00), (0.085, 0.24, 0.32), 12)
        g.tube(
            GOLD,
            [(k * 0.62, 0.52, 9.76), (k * 0.69, 0.40, 10.18), (k * 0.66, 0.06, 10.42), (k * 0.58, -0.14, 10.08)],
            [0.045, 0.042, 0.036, 0.038],
            7,
        )

    def helmet_crest(cx, cz_base, crest_h, width, is_sphinx):
        # Sculpted guardian creature base (central couchant winged Sphinx or flanking rearing Pegasoi).
        if is_sphinx:
            scord(GOLD, [(cx, -0.22, cz_base + 0.12, 0.14), (cx, 0.06, cz_base + 0.18, 0.16), (cx, 0.26, cz_base + 0.30, 0.13)], 10)
            g.ell(GOLD, (cx, 0.32, cz_base + 0.42), (0.11, 0.12, 0.13), 10)
        else:
            scord(GOLD, [(cx, -0.16, cz_base + 0.08, 0.10), (cx, 0.06, cz_base + 0.20, 0.115), (cx, 0.22, cz_base + 0.36, 0.082)], 9)
            g.ell(GOLD, (cx, 0.30, cz_base + 0.39), (0.072, 0.115, 0.076), 9)
        for s in (-1, 1):
            scord(
                GOLD,
                [(cx + s * 0.10, 0.05, cz_base + 0.20, 0.054), (cx + s * 0.20, -0.06, cz_base + 0.38, 0.044), (cx + s * 0.22, -0.22, cz_base + 0.54, 0.022)],
                7,
            )
        # Broad, lush rounded-arch horsehair crest plume (wide front profile, zero sharp spear spikes!).
        n_arc = 30
        spine = []
        fan_rows = []
        for j in range(n_arc):
            t = j / (n_arc - 1.0)
            sy = 0.44 - 1.62 * t
            sz = cz_base + crest_h * (0.48 + 0.42 * sin(pi * t ** 0.76) - 0.58 * t * t)
            spine.append((cx, sy, sz, width * (0.95 - 0.42 * t)))
            fan_len = (0.34 + 0.22 * sin(pi * t)) * (1.0 - 0.26 * t)
            ny_dir = 0.28 - 1.02 * t
            nz_dir = 0.96 - 0.62 * t * t
            nlen = (ny_dir * ny_dir + nz_dir * nz_dir) ** 0.5
            ny_dir /= nlen
            nz_dir /= nlen
            half_w = width * (1.15 + 0.38 * sin(pi * t)) * (1.0 - 0.28 * t)
            row = []
            n_sec = 14
            for k in range(n_sec):
                th = tau * k / n_sec
                u_rad = 0.5 * (1.0 - cos(th))
                groove = 1.0 + 0.09 * sin(t * pi * 24.0) * u_rad
                # Full rounded crest crown rather than pinching to a sharp blade tip!
                px = cx + sin(th) * half_w * (1.0 - 0.18 * u_rad) * groove
                py = sy + ny_dir * fan_len * u_rad
                pz = sz + nz_dir * fan_len * u_rad
                row.append((px, py, pz))
            fan_rows.append(row)
        g.tube(GOLD, [p[:3] for p in spine], [p[3] for p in spine], 10)
        g.loft(CREST_HAIR, fan_rows, closed=True, caps=True, smooth=True)

    helmet_crest(0.0, 10.30, 0.94, 0.182, True)
    helmet_crest(-0.56, 10.10, 0.70, 0.125, False)
    helmet_crest(0.56, 10.10, 0.70, 0.125, False)

    # ── 8. Anatomical arms, sculpted draped shoulder caps, Ionic column & winged Nike ──
    for k in (-1, 1):
        g.ell(GOLD, (k * 1.28, 0.02, 7.66), (0.42, 0.60, 0.52), 18)
        # Draped golden epomis shoulder sleeve blending upper ivory arm naturally into the peplos.
        ep_rows = []
        for si in range(5):
            st = si / 4.0
            rx = 0.44 - 0.08 * st
            ry = 0.48 - 0.10 * st
            cx_e = k * (1.28 + 0.18 * st)
            cz_e = 7.72 - 0.52 * st
            ep_rows.append(
                [
                    (
                        cx_e + rx * cos(j * tau / 24),
                        0.03 + ry * sin(j * tau / 24),
                        cz_e - 0.04 * cos(6 * j * tau / 24) * st,
                    )
                    for j in range(24)
                ]
            )
        g.loft(GOLD, ep_rows, smooth=True)
    # Right arm extending gracefully to support Nike on the fluted Ionic column.
    scord(
        CHRYS_IVORY,
        [
            (-1.32, 0.04, 7.72, 0.34),
            (-1.60, 0.14, 7.10, 0.31),
            (-1.86, 0.32, 6.42, 0.255),
            (-2.14, 0.64, 6.26, 0.245),
            (-2.54, 0.94, 6.44, 0.195),
            (-2.82, 1.08, 6.60, 0.160),
        ],
        18,
    )
    # Sculpted open right palm + five fingers cradling Nike's feet.
    g.ell(CHRYS_IVORY, (-2.96, 1.08, 6.64), (0.30, 0.23, 0.11), 16)
    for fi in range(5):
        fa = -0.35 + fi * 0.22
        rod(CHRYS_IVORY, (-3.12, 1.08 + (fi - 2) * 0.075, 6.63), (-3.34, 1.12 + (fi - 2) * 0.095 + 0.04 * sin(fa), 6.68), 0.042, 0.028, 7)

    # Crisp Pentelic marble fluted Ionic column supporting Nike's palm (Varvakeion feature!).
    cx_col, cy_col = -2.96, 1.06
    # Square plinth + Attic-Ionic base (lower torus, scotia, upper torus).
    g.box(IVORY, (cx_col, cy_col, 1.13), (0.94, 0.94, 0.18), 0.016)
    profile(
        g,
        IVORY,
        cx_col,
        cy_col,
        [
            (1.22, 0.44),
            (1.26, 0.455),
            (1.31, 0.44),
            (1.34, 0.36),
            (1.40, 0.31),
            (1.46, 0.35),
            (1.49, 0.385),
            (1.54, 0.385),
            (1.57, 0.315),
            (1.62, 0.265),
        ],
        40,
    )
    # 20-fluted entasis-tapered Ionic marble shaft (1.62..6.08).
    n_ifl = 60
    icol_rows = []
    for k in range(10):
        t = k / 9.0
        zz = 1.62 + t * 4.46
        rr = 0.258 * (1.0 - 0.165 * t + 0.022 * sin(pi * t))
        row = []
        for j in range(n_ifl):
            a = tau * j / n_ifl
            f = 2.0 * (j % 3) / 3.0 - 1.0
            fg = 1.0 - 0.055 * (1.0 - f * f)
            row.append((cx_col + rr * fg * cos(a), cy_col + rr * fg * sin(a), zz))
        icol_rows.append(row)
    g.loft(IVORY, icol_rows, smooth=False)
    # Crisp echinus + astragal + double-volute Ionic capital & abacus supporting Athena's hand.
    profile(g, IVORY, cx_col, cy_col, [(6.08, 0.225), (6.12, 0.255), (6.17, 0.245), (6.24, 0.305), (6.30, 0.31)], 36)
    g.box(IVORY, (cx_col, cy_col, 6.33), (0.64, 0.56, 0.16), 0.022)
    for sx in (-1, 1):
        for sy in (-1, 1):
            vpts = []
            for j in range(33):
                ang = j * pi / 8.0
                vr = 0.145 * (1.0 - 0.024 * j)
                vpts.append((cx_col + sx * (0.28 + vr * cos(ang)), cy_col + sy * 0.285, 6.29 + vr * sin(ang)))
            g.tube(IVORY, vpts, [0.028] * len(vpts), 7)
    g.box(IVORY, (cx_col, cy_col, 6.48), (0.72, 0.64, 0.09), 0.015)

    # Refined gilded Nike hovering gracefully above Athena's right palm.
    nx, ny, nz = -2.96, 1.08, 6.72
    nike_rows = []
    for k in range(10):
        t = k / 9.0
        zz = nz + t * 1.48
        w = 0.42 * (1.0 - 0.56 * sin(pi * min(1.0, t * 0.88))) + (0.08 if t > 0.72 else 0.0)
        d = 0.31 * (1.0 - 0.50 * sin(pi * min(1.0, t * 0.88)))
        ox = nx - 0.08 * (1.0 - t)
        oy = ny - 0.10 * (1.0 - t)
        row = []
        for j in range(48):
            a = tau * j / 48
            fl = 1.0 + 0.11 * (1.0 - 0.45 * t) * cos(14 * a - 1.4 * t)
            row.append((ox + w * fl * cos(a), oy + d * fl * sin(a), zz))
        nike_rows.append(row)
    g.loft(GOLD, nike_rows)
    g.ell(CHRYS_IVORY, (nx + 0.04, ny + 0.03, nz + 1.66), (0.125, 0.118, 0.155), 14)
    g.ell(GOLD, (nx - 0.01, ny - 0.03, nz + 1.74), (0.132, 0.128, 0.112), 12)
    g.ell(GOLD, (nx - 0.02, ny - 0.14, nz + 1.76), (0.068, 0.072, 0.068), 9)
    # Raised ivory arms offering a delicate gilded laurel victory wreath toward Athena!
    for k in (-1, 1):
        scord(
            CHRYS_IVORY,
            [(nx + 0.12, ny + k * 0.15, nz + 1.42, 0.048), (nx + 0.36, ny + k * 0.22, nz + 1.24, 0.038), (nx + 0.56, ny + k * 0.14, nz + 1.40, 0.028)],
            8,
        )
    wreath_pts = [(nx + 0.59, ny + 0.16 * cos(i * tau / 20), nz + 1.44 + 0.16 * sin(i * tau / 20)) for i in range(21)]
    g.tube(GOLD, wreath_pts, [0.026] * 21, 7)
    # Two-tier sculpted arched curved feathered wings in burnished gold (continuous fanned blades).
    for k in (-1, 1):
        w_rows = []
        for si in range(7):
            u = si / 6.0
            cx_w = nx - 0.10 - 0.66 * u
            cy_w = ny + k * (0.14 + 0.34 * sin(u * pi * 0.72))
            cz_w = nz + 1.36 + 0.88 * (u ** 0.82)
            chord = (0.30 + 0.28 * sin(pi * u ** 0.75)) * (1.0 - 0.35 * u)
            thick = 0.048 * (1.0 - 0.62 * u)
            row = []
            for j in range(10):
                th = tau * j / 10
                # Soft feathered scallop edge along trailing wing contour.
                fl = 1.0 + 0.09 * sin(u * 14.0) * max(0.0, -sin(th))
                row.append((cx_w + 0.22 * chord * cos(th), cy_w + thick * cos(th), cz_w + chord * fl * sin(th)))
            w_rows.append(row)
        g.loft(GOLD, w_rows, smooth=True)
        for j in range(8):
            u = j / 7.0
            scord(
                BRONZE,
                [
                    (nx - 0.08, ny + k * 0.14, nz + 1.36, 0.036),
                    (nx - 0.30 - 0.16 * u, ny + k * (0.28 + 0.12 * (1.0 - u)), nz + 1.56 - 0.12 * u, 0.028),
                    (nx - 0.54 - 0.22 * u, ny + k * (0.36 - 0.04 * u), nz + 1.98 - 0.36 * u, 0.012),
                ],
                6,
            )

    # Left arm resting gracefully on the rim of the tilted Amazonomachy shield.
    scord(
        CHRYS_IVORY,
        [
            (1.32, 0.03, 7.72, 0.34),
            (1.66, 0.12, 6.98, 0.31),
            (1.94, 0.32, 6.26, 0.25),
            (2.22, 0.62, 5.76, 0.24),
            (2.48, 0.84, 5.14, 0.17),
        ],
        18,
    )
    g.ell(CHRYS_IVORY, (2.52, 0.88, 5.04), (0.22, 0.28, 0.14), 14)
    for fi in range(4):
        rod(CHRYS_IVORY, (2.42 + fi * 0.085, 0.96, 4.98), (2.46 + fi * 0.095, 1.05, 4.78), 0.040, 0.026, 7)

    # Tall bronze Attic spear with leaf-shaped gilded spearhead resting near her left shoulder.
    rod(BRONZE, (1.88, -0.68, 1.05), (2.34, -0.46, 10.12), 0.056, 0.052, 10)
    g.loft(
        GOLD,
        [
            ring(2.345, -0.456, 10.12, 0.065, 0.045, 16),
            ring(2.358, -0.448, 10.38, 0.175, 0.058, 16),
            ring(2.374, -0.438, 10.74, 0.115, 0.042, 16),
            ring(2.392, -0.426, 11.12, 0.014, 0.012, 16),
        ],
    )

    # ── 9. REAL coiled spiral guardian serpent Erichthonios (NO sausages!) ──
    # Nestled organically on the pedestal behind/inside the tilted concave shield, rising in S-arch.
    coil_pts = []
    n_coil = 108
    for i in range(n_coil):
        t = i / (n_coil - 1.0)
        if t < 0.72:
            u = t / 0.72
            ang = 0.35 + u * tau * 2.85
            rad = 0.44 * (1.0 - 0.30 * u)
            sx = 1.78 + rad * cos(ang)
            sy = 0.42 + rad * 0.74 * sin(ang)
            sz = 1.24 + u * 2.02
            sr = 0.162 * (1.0 - 0.22 * u) * (1.0 + 0.03 * sin(i * 1.9))
        else:
            u = (t - 0.72) / 0.28
            # Smooth S-curved rising neck emerging proudly past the concave shield rim!
            sx = 1.92 - 0.32 * sin(u * pi * 0.90) + 0.04 * u
            sy = 0.68 + 0.44 * sin(u * pi * 0.65) + 0.30 * u
            sz = 3.26 + u * 1.48
            sr = 0.132 * (1.0 - 0.18 * u)
        coil_pts.append((sx, sy, sz, sr))
    g.tube(SERPENT, [p[:3] for p in coil_pts], [p[3] for p in coil_pts], 16)
    # Subtle gilded dorsal scale ridge & ventral rings along the visible coiled body!
    for i in range(2, n_coil - 2, 3):
        px, py, pz, pr = coil_pts[i]
        g.ell(GOLD, (px, py + pr * 0.36, pz + pr * 0.72), (pr * 0.32, pr * 0.28, pr * 0.24), 7)
    # Sculpted diamond serpent head, supraorbital brow ridges, open jaw, forked tongue & gilded eyes.
    hx, hy, hz, _ = coil_pts[-1]
    g.ell(SERPENT, (hx + 0.06, hy + 0.12, hz + 0.04), (0.20, 0.29, 0.14), 14)
    g.ell(SERPENT, (hx + 0.08, hy + 0.16, hz - 0.10), (0.15, 0.22, 0.07), 12)
    for k in (-1, 1):
        g.ell(GOLD, (hx + 0.06 + k * 0.145, hy + 0.18, hz + 0.08), (0.044, 0.048, 0.042), 9)
        g.ell(OBSIDIAN, (hx + 0.06 + k * 0.175, hy + 0.20, hz + 0.08), (0.018, 0.022, 0.028), 7)
        # Raised brow horn-ridge
        rod(GOLD, (hx + 0.04 + k * 0.10, hy + 0.08, hz + 0.15), (hx + 0.08 + k * 0.14, hy + 0.24, hz + 0.12), 0.024, 0.016, 6)
    # Tiny crimson forked tongue darting gracefully forward.
    rod(CREST_HAIR, (hx + 0.08, hy + 0.32, hz - 0.03), (hx + 0.12, hy + 0.50, hz - 0.04), 0.018, 0.010, 6)
    rod(CREST_HAIR, (hx + 0.12, hy + 0.50, hz - 0.04), (hx + 0.06, hy + 0.62, hz - 0.06), 0.010, 0.004, 5)
    rod(CREST_HAIR, (hx + 0.12, hy + 0.50, hz - 0.04), (hx + 0.18, hy + 0.62, hz - 0.06), 0.010, 0.004, 5)

    # ── 10. Convex tilted Amazonomachy shield revealing the coiled guardian serpent inside ──
    def spoint(a, r, d):
        u = r * cos(a)
        return (2.56 + 0.50 * u + 0.866 * d, 0.86 - 0.866 * u + 0.50 * d, 3.04 + r * sin(a))

    g.loft(
        BRONZE,
        [
            [spoint(i * tau / 84, r, d) for i in range(84)]
            for r, d in [
                (0.06, 0.48),
                (0.68, 0.42),
                (1.26, 0.29),
                (1.68, 0.18),
                (1.94, 0.11),
                (1.99, 0.0),
                (1.88, -0.045),
                (1.26, 0.19),
                (0.68, 0.32),
                (0.06, 0.41),
            ]
        ],
    )
    # Crisp concentric gilded rims + inner beaded Amazonomachy border rings.
    for r, d, w in [(1.93, 0.105, 0.062), (1.72, 0.175, 0.032), (0.86, 0.39, 0.028), (0.50, 0.45, 0.044)]:
        g.tube(GOLD, [spoint(j * tau / 84, r, d) for j in range(85)], [w] * 85, 8)
    # Beaded outer rim studs.
    for j in range(42):
        g.ell(GOLD, spoint(tau * j / 42, 1.82, 0.145), (0.044, 0.044, 0.044), 7)
    # 16 sculpted miniature high-relief Amazonomachy warrior silhouettes in the shield frieze ring!
    for j in range(16):
        a = tau * j / 16.0
        ca, sa = cos(a), sin(a)
        p_mid = spoint(a, 1.28, 0.305)
        p_hi = spoint(a + 0.06, 1.48, 0.255)
        p_lo = spoint(a - 0.06, 1.06, 0.365)
        g.ell(GOLD, p_mid, (0.10, 0.09, 0.12), 8)
        g.tube(GOLD, [p_lo, p_mid, p_hi], [0.048, 0.062, 0.038], 6)
        g.ell(GOLD, spoint(a + 0.14, 1.32, 0.30), (0.075, 0.075, 0.075), 7)
    # Central Medusa Gorgoneion boss on shield exterior.
    g.ell(GOLD, spoint(0, 0, 0.46), (0.34, 0.34, 0.38), 18)
    g.ell(CHRYS_IVORY, spoint(0, 0, 0.56), (0.20, 0.20, 0.24), 14)
    for j in range(8):
        g.ell(BRONZE, spoint(tau * j / 8, 0.32, 0.48), (0.055, 0.055, 0.055), 7)


def triglyph(g, x, z):
    # Three projecting fillets, two V cuts and two half cuts.
    m = stone() if RUIN else BLUE
    g.box(m, (x, 0.771, z + 0.619), (0.827, 0.134, 1.238), 0.014)
    for k in (-1, 0, 1):
        u = x + k * 0.276
        outline = [(-0.137, 0.819), (0.137, 0.819), (0.082, 0.93), (-0.082, 0.93)]
        g.loft(m, [[(u + a, b, z + h) for a, b in outline] for h in (0.005, 1.146)], smooth=False)
    g.box(m, (x, 0.857, z + 1.19), (0.842, 0.19, 0.108), 0.007)
    g.box(stone() if RUIN else BLUE, (x, 0.884, z - 0.147), (0.848, 0.165, 0.071), 0.006)
    for j in range(6):
        if RUIN and rng.random() < 0.48:
            continue
        profile(
            g,
            stone() if RUIN else IVORY,
            x + (j - 2.5) * 0.139,
            0.896,
            [(z - 0.26, 0.051), (z - 0.182, 0.042)],
            8,
        )


def mutule(g, x, z):
    g.box(stone() if RUIN else BLUE, (x, 1.169, z), (0.858, 0.531, 0.071), 0.004)
    for j in range(6):
        for k in range(3):
            if RUIN and rng.random() < 0.47:
                continue
            profile(
                g,
                stone() if RUIN else IVORY,
                x + (j - 2.5) * 0.138,
                0.995 + 0.168 * k,
                [(z - 0.108, 0.047), (z - 0.035, 0.038)],
                7,
            )


def entablature():
    count = 0
    for side, (_, _, d, ticks) in SIDES.items():
        end = side in "EW"
        g = facade(side, d)
        h = 10.43
        last = len(ticks) - 2
        for i, (p, q) in enumerate(zip(ticks, ticks[1:])):
            if RUIN and side == "S" and 7 <= i < 12:
                continue
            left = p - ((0.858 if end else -0.86) if i == 0 else 0)
            right = q + ((0.858 if end else -0.86) if i == last else 0)
            m = (left + right) / 2
            z = h + rise(side, m)
            for lane in range(3):
                slab(
                    g,
                    WHITE if RUIN and side == "N" and i in (4, 7, 9) and lane == 2 else stone(),
                    m,
                    (lane - 1) * 0.571,
                    z + 1.244,
                    right - left - 0.009,
                    0.569,
                    1.251,
                    0.061 if RUIN else 0,
                )
            g.box(stone() if RUIN else RED, (m, 0, z + 1.291), (right - left - 0.006, 1.855, 0.108), 0.009)
            if RUIN and end:
                # Discoloured cuttings on the outer architrave.
                for j in (-1, 1):
                    g.box(SHADE, (m + j * 0.6, 0.858, z + 0.79), (0.049, 0.009, 0.064))
        n = 2 * (len(ticks) - 1)
        a = ticks[-1] + 0.441
        pitch = 2 * a / n
        for i in range(n + 1):
            x = -a + i * pitch
            z = h + 1.345 + rise(side, x)
            if RUIN and side == "S" and 14 < i < 24:
                continue
            triglyph(g, x, z)
            if i < n and not (RUIN and side == "S" and i == 14):
                mid = x + 0.5 * pitch
                level = h + 1.345 + rise(side, mid)
                if end or (i > 0 and i < n - 1):
                    g.box(stone(), (mid, -0.021, level + 0.643), (pitch - 0.008, 1.44, 1.303), 0.018)
                else:
                    # Narrower return behind the metope at a corner.
                    g.box(
                        stone(),
                        (mid + (0.536 if not i else -0.536), -0.021, level + 0.643),
                        (pitch - 1.075, 1.44, 1.303),
                        0.018,
                    )
                wear = rng.uniform(0.033, 0.096) if RUIN else 0
                slab(
                    g, stone() if RUIN else RED, mid, 0.713, level + 1.226, pitch - 0.843, 0.076, 1.221, wear
                )
                g.box(stone(), (mid, 0.759, level + 1.224), (pitch - 0.842, 0.084, 0.082), 0.007)
                if not RUIN:
                    relief = facade(side, d + 0.749, level + 0.016)
                    relief.o = (relief.o[0] + relief.r[0] * mid, relief.o[1] + relief.r[1] * mid, relief.o[2])
                    metope(relief, i, side)
                    relief.emit(SCULPT, f"Μετόπη · {side} {i + 1:02d}")
                    count += 1
                elif end and rng.random() < 0.90:
                    # Rugged weathered marble battle relief masses with subtle undercut (zero sticks or clover stamps!).
                    mr = Random(300 + i * 37 + ord(side))
                    g.box(SHADE, (mid, 0.722, level + 0.036), (pitch - 0.88, 0.052, 0.064), 0.018)
                    sgn = 1 if (mr.random() < 0.5) else -1
                    ox = mr.uniform(-0.10, 0.10)
                    # Irregular broken stone relief slab backing fused unevenly across the center of the metope
                    pts_b = [
                        (mid - 0.34 + ox, 0.722, level + 0.06),
                        (mid - 0.30 + mr.uniform(-0.08, 0.06), 0.734, level + mr.uniform(0.42, 0.66)),
                        (mid + mr.uniform(-0.08, 0.12), 0.738, level + mr.uniform(0.58, 0.82)),
                        (mid + 0.30 + mr.uniform(-0.06, 0.08), 0.734, level + mr.uniform(0.36, 0.62)),
                        (mid + 0.34 + ox, 0.722, level + 0.06),
                    ]
                    g.loft(stone(), [pts_b, [(px, py + 0.032, pz) for px, py, pz in pts_b]], smooth=True)
                    # Asymmetric chipped high-relief torso/hip/shield scar accents protruding slightly further
                    g.ell(stone(), (mid - 0.14 * sgn + ox * 0.5, 0.736, level + mr.uniform(0.34, 0.56)), (mr.uniform(0.14, 0.22), 0.044, mr.uniform(0.18, 0.26)), 10)
                    g.ell(stone(), (mid + 0.16 * sgn + ox * 0.3, 0.735, level + mr.uniform(0.28, 0.52)), (mr.uniform(0.12, 0.20), 0.042, mr.uniform(0.14, 0.24)), 10)
                    g.ell(SHADE, (mid + mr.uniform(-0.16, 0.16), 0.725, level + mr.uniform(0.18, 0.42)), (mr.uniform(0.08, 0.14), 0.024, mr.uniform(0.10, 0.18)), 8)
            # Courses above the frieze break up on both long sides.
            keep = (
                end
                or not RUIN
                or (side == "N" and i in (0, 1, 2, 8, 9, 19, 24, 25, 30, 31, 32))
                or (side == "S" and i in (0, 1, 2, 3, 4, 5, 6, 31, 32))
            )
            l = x - pitch * 0.5 if i else -a - (1.024 if end else -1.948)
            r = x + pitch * 0.5 if i < n else a + (1.024 if end else -1.948)
            if r <= l:
                continue
            if not keep:
                continue
            u = (l + r) / 2
            slab(g, stone(), u, 0.301, z + 1.402, r - l - 0.006, 2.13, 0.15, 0.044 if RUIN else 0)
            slab(g, stone(), u, 0.306, z + 1.785, r - l - 0.006, 2.327, 0.397, 0.069 if RUIN else 0)
            if not RUIN or rng.random() > 0.16:
                g.box(stone(), (u, 1.394, z + 1.84), (r - l, 0.284, 0.119), 0.018)
                g.box(stone() if RUIN else RED, (u, 1.444, z + 1.928), (r - l, 0.147, 0.062), 0.01)
            if end or 0 < i < n:
                mutule(g, x, z + 1.369)
            if i < n and (not RUIN or i % 4):
                mutule(g, x + 0.5 * pitch, z + 1.369)
        g.emit(BEAMS, side + " · Τρίγλυφα")
    if not RUIN:
        assert count == 92


def palmette(g, x, y, z, s, akroterion=False):
    """Cupped classical lotus-palmette antefix or Korres-style tiered floral akroterion."""
    g.box(IVORY, (x, y, z + 0.068 * s), (0.86 * s, 0.30 * s, 0.136 * s), 0.02 * s)
    if akroterion:
        # Tiered acanthus calyx pedestal & wide twin S-scroll volutes echoing Korres's reconstruction.
        g.box(IVORY, (x, y, z + 0.18 * s), (0.64 * s, 0.26 * s, 0.14 * s), 0.022 * s)
        for d in (-1, 1):
            # Lower curling acanthus fronds
            for af in (0.0, 0.32):
                fr = _smooth_pts([
                    (x + d * 0.10 * s, y + 0.04 * s, z + (0.14 + af * 0.25) * s, 0.065 * s),
                    (x + d * (0.42 + af * 0.35) * s, y + 0.08 * s, z + (0.28 + af * 0.28) * s, 0.058 * s),
                    (x + d * (0.68 + af * 0.42) * s, y + 0.04 * s, z + (0.20 + af * 0.35) * s, 0.020 * s),
                ], 3)
                g.tube(IVORY, [p[:3] for p in fr], [p[3] for p in fr], 8)
            # Tight spiral double-scroll volutes supporting the central palmette crown.
            vpts = []
            for j in range(28):
                ang = j * pi / 7.0
                vr = (0.22 - 0.0062 * j) * s
                vpts.append((x + d * (0.30 * s + vr * cos(ang)), y + 0.05 * s, z + (0.38 * s + vr * sin(ang)), 0.036 * s))
            g.tube(IVORY, [p[:3] for p in vpts], [p[3] for p in vpts], 8)
        cz = z + 0.42 * s
        n_petals = 11
    else:
        for d in (-1, 1):
            arc = [
                (x + d * s * (0.20 + 0.14 * cos(t)), y + 0.02 * s, z + s * (0.22 + 0.10 * sin(t)))
                for t in [i * pi / 10 for i in range(-10, 11)]
            ]
            g.tube(IVORY, arc, [0.038 * s] * len(arc), 7)
        cz = z + 0.20 * s
        n_petals = 9
    half = n_petals // 2
    for i in range(-half, half + 1):
        a = i * (0.215 if akroterion else 0.245)
        w = (0.66 + 0.34 * cos(a)) if akroterion else (0.58 + 0.26 * cos(a))
        path = _smooth_pts(
            [
                (x + s * sin(a) * t * w * 0.92, y + s * (0.04 + 0.07 * sin(pi * t)), cz + s * w * cos(a) * t, s * r)
                for t, r in ((0.0, 0.024), (0.32, 0.054), (0.66, 0.062), (0.88, 0.040), (1.0, 0.007))
            ],
            2,
        )
        g.tube(IVORY, [p[:3] for p in path], [p[3] for p in path], 8)
    g.ell(GOLD, (x, y + 0.065 * s, cz + 0.05 * s), (0.14 * s, 0.052 * s, 0.165 * s), 12)


def incline(g, m, a, b, y, depth, za, zb, h, bvl=0.009):
    """Pitched slab, defined along local X by its lower arrises."""
    rings = []
    for dz, t in ((0, bvl), (bvl, 0), (h - bvl, 0), (h, bvl)):
        v = depth * 0.5 - t
        k = (zb - za) * t / (b - a)
        rings.append(
            [
                (a + t, y - v, za + k + dz),
                (b - t, y - v, zb - k + dz),
                (b - t, y + v, zb - k + dz),
                (a + t, y + v, za + k + dz),
            ]
        )
    g.loft(m, rings, smooth=False)


def gable_cover(g, m, a, b, y, width, za, zb, h_base, h_peak):
    """Pitched triangular-ridge Corinthian marble cover tile (kalypter) for crisp shadow lines."""
    hw = width * 0.5
    prof = [
        (-hw, 0.0),
        (-hw, h_base),
        (0.0, h_peak),
        (hw, h_base),
        (hw, 0.0),
    ]
    g.loft(
        m,
        [[(a, y + dy, za + dz) for dy, dz in prof], [(b, y + dy, zb + dz) for dy, dz in prof]],
        smooth=False,
    )


def lion(g, x, z):
    g.ell(IVORY, (x, 1.615, z), (0.235, 0.195, 0.232), 14)
    # Sculpted radial two-tier lion mane locks framing the muzzle.
    for i in range(16):
        a = tau * i / 16
        g.tube(
            IVORY,
            [(x + 0.17 * cos(a), 1.62, z + 0.17 * sin(a)), (x + 0.255 * cos(a), 1.56, z + 0.26 * sin(a))],
            [0.068, 0.022],
            7,
        )
    for k in (-1, 1):
        g.ell(SHADE, (x + k * 0.078, 1.785, z + 0.056), (0.044, 0.020, 0.024), 8)
        g.ell(IVORY, (x + k * 0.068, 1.798, z - 0.046), (0.088, 0.092, 0.064), 10)
        g.ell(IVORY, (x + k * 0.158, 1.685, z + 0.184), (0.066, 0.064, 0.072), 9)
    g.ell(SHADE, (x, 1.886, z - 0.008), (0.042, 0.020, 0.022), 8)
    g.ell(IVORY, (x, 1.772, z - 0.172), (0.128, 0.118, 0.042), 10)
    g.ell(BRONZE, (x, 1.825, z - 0.122), (0.098, 0.065, 0.046), 10)


def pediments():
    for side in "WE":
        z = 13.743
        g = facade(side, 33.72, z)
        # Continuous horizontal geison bedding step eliminating the shadow slot under the tympanum/gods.
        g.box(stone(), (0, 0.36, -0.098), (31.48, 2.12, 0.196), 0.012)
        if not RUIN:
            g.box(RED, (0, 1.43, -0.042), (31.50, 0.055, 0.076), 0.006)
        # West tympanum, numbered from the north. Two recent infills read differently.
        points = [-15.276, -12.4, -9.41, -6.76, -4.09, -1.58, 0.82, 3.38, 6.22, 8.95, 11.67, 15.276]

        def pitch(x):
            return 3.405 - 0.218 * abs(x)

        for j, (a, b) in enumerate(zip(points, points[1:])):
            if RUIN and side == "E" and 3 <= j <= 8:
                continue
            cuts = [a, 0, b] if a < 0 < b else [a, b]
            for l, r in zip(cuts, cuts[1:]):
                l += 0.009
                r -= 0.009

                def panel(m, p, q, lo, hi, y=-0.202, d=0.884):
                    row = [
                        (p, y - d / 2, lo(p)),
                        (q, y - d / 2, lo(q)),
                        (q, y + d / 2, lo(q)),
                        (p, y + d / 2, lo(p)),
                    ]
                    g.loft(m, [row, [(x, t, hi(x)) for x, t, _ in row]], smooth=False)

                if RUIN and side == "W" and j == 6:
                    m = WHITE
                elif RUIN and side == "W" and j == 5:
                    panel(stone(), l, r, lambda x: 0, lambda x: 0.53 + 0.19 * cos(x * 3))
                    panel(WHITE, l, r, lambda x: 0.53 + 0.19 * cos(x * 3), pitch)
                    continue
                else:
                    m = stone() if RUIN else BLUE
                panel(m, l, r, lambda x: 0.0, pitch)
        for sign in (-1, 1):
            for i in range(8):
                if RUIN:
                    # Contiguous corner raking cornice blocks — NO stranded floating diving-board slabs!
                    keep = {-1: (6, 7), 1: (6, 7)} if side == "W" else {-1: (5, 6, 7), 1: (6, 7)}
                    if i not in keep[sign]:
                        continue
                a, b = sorted((sign * i * 1.989, sign * (i + 1) * 1.989))
                if RUIN and i == 6 and side == "W":
                    # Gently step the innermost weathered West cornice slab flush on the tympanum coping.
                    if sign < 0:
                        b -= 0.24
                    else:
                        a += 0.36
                for dz, h, y, d, m in (
                    (-0.021, 0.322, 0.364, 2.148, stone()),
                    (0.301, 0.103, 1.062, 0.946, stone()),
                    (0.404, 0.147, 1.201, 0.734, stone() if RUIN else IVORY),
                ):
                    if RUIN and i not in (6, 7) and dz > 0.3:
                        continue
                    incline(g, m, a + 0.004, b - 0.004, y, d, pitch(a) + dz, pitch(b) + dz, h)
                if not RUIN:
                    incline(g, RED, a, b, 1.537, 0.099, pitch(a) + 0.323, pitch(b) + 0.323, 0.048)
                    incline(g, BLUE, a, b, 1.558, 0.07, pitch(a) + 0.442, pitch(b) + 0.442, 0.043)
                    for j in range(12):
                        x = a + (j + 0.5) * (b - a) / 12
                        g.ell(GOLD, (x, 1.592, pitch(x) + 0.463), (0.027, 0.016, 0.027), 7)
        if not RUIN:
            # Korres-inspired grand central floral palmette akroterion.
            palmette(g, 0, 0.72, 3.92, 2.38, akroterion=True)
            for s in (-1, 1):
                x = s * 15.316
                g.box(IVORY, (x, 0.788, 0.767), (0.911, 0.858, 0.337), 0.038)
                _Carving(g, x, 0.842, 0.927, 1.628, -s).figure(-0.062, "wave", "knot", True)
                for k in (-1, 1):
                    for j in range(7):
                        u = j / 6.0
                        wp = _smooth_pts(
                            [
                                (x, 0.76, 2.08, 0.095),
                                (x + k * (0.36 + 0.06 * u), 0.62, 2.46 - 0.16 * u, 0.078),
                                (x + k * (0.68 + 0.12 * u), 0.50, 2.94 - 0.42 * u, 0.016),
                            ],
                            2,
                        )
                        g.tube(IVORY, [p[:3] for p in wp], [p[3] for p in wp], 8)
        else:
            if side == "W":
                # Authentic weathered surviving west pediment sculptures: Kekrops (seated draped torso leaning toward coiled base) & Pandrosos.
                g.box(stone(), (-7.16, 0.62, 0.08), (2.42, 0.84, 0.16), 0.03)
                # Kekrops (left seated heroic figure with broken shoulder & sculpted drapery folds)
                kc = _Carving(g, -7.86, 0.60, 0.12, 1.38, 1)
                kc.oval((0.02, -0.02, 0.16), (0.34, 0.20, 0.16), stone(), 12)
                kc.rings(
                    [
                        (-0.08, 0.0, 0.20, 0.22, 0.16),
                        (-0.02, 0.02, 0.36, 0.20, 0.15),
                        (0.08, 0.04, 0.56, 0.24, 0.16),
                        (0.14, 0.03, 0.72, 0.18, 0.13),
                    ],
                    IVORY,
                    pleats=12,
                    diag=1.8,
                )
                kc.limb((0.12, 0.06, 0.66), (0.28, 0.10, 0.52), (0.36, 0.12, 0.30))
                kc.oval((0.12, 0.02, 0.82), (0.10, 0.09, 0.10), IVORY, 10)
                # Pandrosos (leaning right draped female torso kneeling closely beside Kekrops)
                pd = _Carving(g, -6.54, 0.62, 0.12, 1.34, -1)
                pd.rings(
                    [
                        (-0.18, 0.0, 0.08, 0.30, 0.18),
                        (-0.08, 0.02, 0.26, 0.25, 0.17),
                        (0.06, 0.04, 0.48, 0.22, 0.16),
                        (0.16, 0.04, 0.68, 0.19, 0.14),
                        (0.20, 0.02, 0.82, 0.11, 0.10),
                    ],
                    IVORY,
                    pleats=14,
                    diag=-2.2,
                )
                pd.limb((0.12, 0.05, 0.64), (-0.06, 0.09, 0.56), (-0.24, 0.08, 0.48))
                pd.oval((0.20, 0.02, 0.90), (0.09, 0.09, 0.10), IVORY, 10)
        g.emit(TOP, side + " · Τύμπανο")
        figures = facade(side, 33.959, z - 0.003)
        pediment(figures, side == "E", RUIN)
        figures.emit(SCULPT, "Γέννηση Αθηνάς" if side == "E" else "Αθηνά και Ποσειδώνας")


def roof():
    # Deeply profiled Corinthian marble roof tiles: stepped pan tiles + sharp gable cover tiles.
    for side in "NS":
        g = facade(side, 14.405)
        for i in range(84):
            x = (i - 41.5) * 0.824
            if 0 < i < 83:
                palmette(g, x, 1.42, 13.999, 0.465)
            else:
                lion(g, x, 14.208)
            g.box(stone(), (x, 1.219, 13.871), (0.823, 0.551, 0.298), 0.009)
            g.box(RED, (x, 1.49, 13.809), (0.824, 0.035, 0.066))
            g.box(BLUE, (x, 1.492, 13.974), (0.824, 0.032, 0.055))
        g.emit(TOP, side + " · Ανθέμια")
        g = G((0, 0, 0), (0, 1 if side == "N" else -1), (1, 0))

        def z(y):
            return 17.50 - y * 0.218

        for i in range(14):
            a = i * 15.826 / 14
            b = (i + 1) * 15.826 / 14
            # Slight downward step overlap (0.048 m) across courses so raking sun reads crisp tile rows!
            step = 0.048 * (1 if i % 2 else 0)
            incline(g, OAK, a, b, 0, 68.996, z(a) - 0.236, z(b) - 0.236, 0.258)
            for j in range(84):
                t = (j - 41.5) * 0.824
                incline(g, TILE_PAN, a + 0.004, b - 0.004, t, 0.808, z(a) - 0.02 + step * 0.25, z(b) + 0.025 + step * 0.25, 0.118)
                gable_cover(g, IVORY, a, b, t - 0.412, 0.196, z(a) + 0.095, z(b) + 0.138, 0.072, 0.168)
        g.emit(TOP, side + " · Κεραμίδες")
    g = G()
    for j in range(84):
        x = (j - 41.5) * 0.824
        # Sculpted peaked ridge tile spine (koryphaioi) + rhythmic miniature ridge palmette finials.
        g.loft(
            IVORY,
            [
                [(x - 0.41, -0.26, 17.44), (x - 0.41, -0.14, 17.72), (x - 0.41, 0.0, 17.88), (x - 0.41, 0.14, 17.72), (x - 0.41, 0.26, 17.44)],
                [(x + 0.41, -0.26, 17.44), (x + 0.41, -0.14, 17.72), (x + 0.41, 0.0, 17.88), (x + 0.41, 0.14, 17.72), (x + 0.41, 0.26, 17.44)],
            ],
            smooth=False,
        )
        if j % 2 == 1 and 2 < j < 81:
            g.ell(IVORY, (x, 0, 17.99), (0.14, 0.075, 0.14), 8)
            g.ell(GOLD, (x, 0, 17.99), (0.06, 0.088, 0.06), 7)
    # Visible timber trusses over the chamber ceilings.
    for i in range(-7, 8):
        x = i * 4.29
        g.box(OAK, (x, 0, 13.607), (0.542, 29.445, 0.494), 0.015)
        for sign in (-1, 1):
            line(g, OAK, (x, sign * 14.646, 13.756), (x, 0, 16.938), 0.301, 4)
        g.box(OAK, (x, 0, 15.369), (0.342, 0.368, 3.176))
    g.emit(TOP, "Στέγη · 屋架与脊瓦")


def processional_frieze(side, d, span, n):
    # Low relief on the cella. The two processions converge towards the east.
    g = facade(side, d, 11.827)
    pitch = span / n
    for j in range(n):
        x = (j + 0.5) * pitch - span / 2
        g.box(stone(), (x, -0.346, 0.51), (pitch - 0.007, 0.69, 1.03), 0.008)
        sign = {"E": (1 if x < 0 else -1), "N": -1, "S": 1, "W": 1}[side]
        if side in "NSW" and (side == "W" or sign * x < 10):
            c = _Carving(g, x, 0.085, 0.026, 0.89, sign, True)
            c.horse(stride=cos(j * 3.54))
            _Carving(g, x - 0.044 * sign, 0.116, 0.267, 0.685, sign, True).figure(
                0.072 * sin(j), "rest", "knot", riding=True
            )
        else:
            for k in (-1, 1):
                c = _Carving(g, x + k * 0.236, 0.075, 0.017, 0.897 + 0.032 * sin(j + k), sign, True)
                c.figure(
                    0.013 * cos(j),
                    "rest" if j % 3 else "wave",
                    "beard" if j % 5 == 2 else "knot",
                    True,
                    side == "E" and abs(x) < 4,
                )
    g.box(BLUE, (0, -0.262, 1.09), (span, 0.89, 0.132), 0.013)
    g.box(IVORY, (0, -0.257, 1.213), (span, 0.91, 0.122), 0.011)
    # Compress in depth to avoid converting the Ionic band into high relief.
    ob = g.emit(NAOS, side + " · Πομπή")
    for v in ob.data.vertices:
        axis = 0 if side in "EW" else 1
        sign = 1 if side in "EN" else -1
        val = sign * v.co[axis]
        if val > d:
            v.co[axis] = sign * (d + 0.39 * (val - d))


def walls():
    g = G()
    for i in range(24):
        for j in range(11):
            x, y = (i - 11.5) * 2.49, (j - 5) * 2.08
            if RUIN and rng.random() < 0.13:
                continue
            slab(g, stone(), x, y, 0.486, 2.484, 2.074, 0.472, 0.074 if RUIN else 0)
    g.emit(NAOS, "Σηκός · 地坪")
    for side in "NS":
        g = facade(side, 10.232)
        for k in range(19):
            h = 1.104 if not k else 0.569
            z = 0.486 + 1.104 + 0.569 * k
            edges = [-24.38] + [-24.38 + (i - 0.5 * (k % 2)) * 2.032 for i in range(1, 24)] + [24.38]
            for i, (l, r) in enumerate(zip(edges, edges[1:])):
                m = (l + r) / 2
                x = m * g.r[0]
                top = (
                    1
                    + (1 if side == "N" else 0)
                    + int(13 * max(0, (-x - 9) / 14) ** 1.45)
                    + rng.choice((0, 0, 1))
                )
                if RUIN and k >= top:
                    continue
                slab(
                    g,
                    WHITE if RUIN and side == "N" and rng.random() < 0.19 else stone(),
                    m,
                    0,
                    z,
                    r - l - 0.006,
                    1.254,
                    h - 0.005,
                    0.049 if RUIN else 0,
                )
        if not RUIN:
            for s in (-1, 1):
                for k in range(17):
                    slab(g, stone(), s * 25.269, 0, 0.486 + (k + 1) * 0.587, 1.777, 1.363, 0.583)
            g.box(IVORY, (0, 0, 11.157), (56.932, 1.387, 1.343), 0.023)
            processional_frieze(side, 10.913, 56.914, 53)
        g.emit(NAOS, side + " · Τοίχος")
    for side in "EW":
        g = facade(side, 23.667)
        for k in range(19):
            z = 0.486 + 0.61 * (k + 1)
            # Door, and the two windows proposed for the east chamber.
            for sign in (-1, 1):
                spans = [(2.49 if k < 15 else 0, 9.603)]
                if side == "E" and 8 <= k < 14:
                    spans = [(2.49, 5.39), (6.65, 9.603)]
                for a, b in spans:
                    if RUIN and (side == "E" or k > 15 + (1 if sign < 0 else 0)):
                        continue
                    n = max(1, round((b - a) / 1.82))
                    for j in range(n):
                        l = a + j * (b - a) / n
                        r = a + (j + 1) * (b - a) / n
                        slab(
                            g,
                            stone(),
                            sign * (l + r) / 2,
                            0,
                            z,
                            r - l - 0.005,
                            1.402,
                            0.607,
                            0.056 if RUIN else 0,
                        )
            if not RUIN and k < 15:
                for s in [-1, 1]:
                    g.box(IVORY, (s * 2.634, 0.792, z - 0.305), (0.511, 0.218, 0.606), 0.016)
        if not RUIN:
            g.box(IVORY, (0, 0.788, 9.872), (6.16, 0.494, 0.491), 0.018)
            for s in (-1, 1):
                g.box(BRONZE, (2.321 * s, -1.935, 4.965), (0.167, 2.451, 8.947), 0.02)
                for i in range(4):
                    z = 1.671 + i * 2.221
                    g.box(OAK, (2.231 * s, -1.935, z), (0.101, 1.95, 1.884), 0.038)
                    for v in (-1, 1):
                        for u in (-1, 1):
                            g.ell(
                                GOLD, (2.158 * s, -1.935 + v * 0.801, z + 0.801 * u), (0.052, 0.072, 0.072), 9
                            )
        g.emit(NAOS, side + " · Θύρα")
        for i, t in enumerate(Y[1:-1]):
            stop = (1, 1, 1, 0.51, 0.21, 0.37)[i] if RUIN and side == "E" else 1
            s = 1 if side == "E" else -1
            col = doric(
                s * 28.49, s * t, 0.486, height=10.0, radius=0.823, stop=stop, repair=RUIN and i in (1, 3)
            )
            col.emit(NAOS, f"{side} · Πρόσταση {i + 1:02d}")
        g = facade(side, 28.49)
        for i in range(5):
            if RUIN and side == "E" and i >= 2:
                continue
            a, b = Y[i + 1], Y[i + 2]
            if i == 0:
                a -= 0.733
            if i == 4:
                b += 0.733
            slab(g, stone(), (a + b) / 2, 0, 11.829, b - a - 0.008, 1.448, 1.345, 0.06 if RUIN else 0)
        if not RUIN:
            processional_frieze(side, 29.21, 22.917, 22)
        g.emit(NAOS, side + " · Επιστύλιο")
    if RUIN:
        return
    g = G()
    for k in range(20):
        for j in range(10):
            slab(g, stone(), -9.07, (j - 4.5) * 1.92, 0.486 + 0.628 * (k + 1), 1.186, 1.915, 0.623)
    g.emit(NAOS, "Μεσότοιχος · 分隔墙")


def interior():
    # Two superposed Doric orders around the statue and its shallow basin.
    g = G()
    for floor, h, r in ((0.486, 6.117, 0.533), (7.269, 5.067, 0.417)):
        for s in (-1, 1):
            y = s * 6.427
            for i in range(9):
                x = 20.418 - i * 2.786
                doric(x, y, floor, height=h, radius=r, inner=True).emit(NAOS, "Στοά · 长边")
            g.box(IVORY, (-4.656, y, floor + h / 2), (1.889 * r, 1.889 * r, h), 0.015)
            g.box(IVORY, (8.97, y, floor + h + 0.333), (28.307, 0.947, 0.666), 0.024)
            g.box(RED, (8.97, y, floor + h + 0.557), (28.307, 1.013, 0.081), 0.01)
        for i in (-1, 0, 1):
            doric(-4.656, 3.213 * i, floor, height=h, radius=r, inner=True).emit(NAOS, "Στοά · 短边")
        g.box(IVORY, (-4.656, 0, floor + h + 0.333), (0.947, 11.914, 0.666), 0.024)
    water = finish("浅池", (0.014, 0.028, 0.036), 0.045, 0.018, metal=0.30, ao_str=0.0, coat=0.95, bump_str=0.007)
    g.box(water, (7.077, 0, 0.508), (9.82, 8.80, 0.036))
    for s in (-1, 1):
        g.box(ELEUS, (7.077, 4.465 * s, 0.532), (10.12, 0.165, 0.092), 0.016)
        g.box(IVORY, (7.077, 4.565 * s, 0.518), (10.30, 0.065, 0.064), 0.010)
        g.box(ELEUS, (7.077 + 5.00 * s, 0, 0.532), (0.175, 8.82, 0.092), 0.016)
        g.box(IVORY, (7.077 + 5.10 * s, 0, 0.518), (0.065, 9.04, 0.064), 0.010)
    g.emit(NAOS, "Λεκάνη · 浅池")
    g = facade("E", -0.5, 0.486)
    athena(g)
    g.emit(NAOS, "Αθηνά Παρθένος")
    # Four Ionic supports of the separate west room.
    g = G()
    for x in (-19.87, -12.192):
        for y in (-4.536, 4.536):
            profile(
                g,
                IVORY,
                x,
                y,
                [
                    (0.486, 0.881),
                    (0.56, 0.886),
                    (0.659, 0.82),
                    (0.761, 0.734),
                    (0.831, 0.781),
                    (0.96, 0.748),
                    (0.991, 0.644),
                    (11.721, 0.478),
                    (11.77, 0.588),
                    (11.93, 0.705),
                ],
                48,
            )
            for i in range(24):
                a = i * tau / 24
                g.tube(
                    IVORY,
                    [(x + r * cos(a), y + r * sin(a), z) for r, z in ((0.644, 0.991), (0.478, 11.721))],
                    [0.034, 0.025],
                    6,
                )
            g.box(IVORY, (x, y, 12.154), (1.21, 1.674, 0.481), 0.048)
            for sign in [-1, 1]:
                for s in [-1, 1]:
                    pts = []
                    for j in range(49):
                        t = j * pi / 12
                        r = 0.353 - 0.0067 * j
                        pts.append((x + sign * 0.611, y + s * (0.677 + r * sin(t)), 12.081 + r * cos(t)))
                    g.tube(IVORY, pts, [0.041] * 49, 7)
            g.box(IVORY, (x, y, 12.473), (1.47, 2.062, 0.142), 0.011)
        g.box(OAK, (x, 0, 12.784), (0.89, 19.453, 0.473))
    g.emit(NAOS, "Ιωνικοί κίονες")
    g = G()
    for i in range(31):
        for j in range(13):
            x, y = (i - 15) * 2.133, (j - 6) * 2.14
            g.box(IVORY, (x, y, 13.238), (2.13, 2.137, 0.289), 0.023)
            g.box(BLUE, (x, y, 13.078), (1.787, 1.79, 0.046), 0.011)
            for s in (-1, 1):
                g.box(IVORY, (x + 0.921 * s, y, 13.024), (0.274, 2.127, 0.24), 0.031)
                g.box(IVORY, (x, y + 0.921 * s, 13.024), (1.578, 0.274, 0.24), 0.031)
            g.ell(GOLD, (x, y, 13.022), (0.118, 0.118, 0.072), 10)
            for k in range(8):
                a = k * tau / 8
                line(
                    g,
                    GOLD,
                    (x + 0.12 * cos(a), y + 0.12 * sin(a), 13.044),
                    (x + 0.34 * cos(a), y + 0.34 * sin(a), 13.048),
                    0.044,
                    6,
                )
    g.emit(TOP, "Φατνώματα · 格顶")


def photography():
    studio_world(scene, strength=1.85)
    tree = scene.world.node_tree
    nodes = tree.nodes
    link = tree.links.new
    bg = next(v for v in nodes if v.type == "BACKGROUND" and v.location.y == 0)
    coord = nodes.new("ShaderNodeTexCoord")
    coord.location = (-1060, -55)
    sep = nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-851, -52)
    link(coord.outputs["Normal"], sep.inputs[0])
    remap = nodes.new("ShaderNodeMapRange")
    remap.location = (-687, -71)
    remap.inputs[1].default_value = 0.022
    remap.inputs[2].default_value = -0.436
    link(sep.outputs["Z"], remap.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.location = (-512, -93)
    ramp.color_ramp.elements[0].color = (0.88, 1.12, 1.38, 1)
    ramp.color_ramp.elements[1].color = (0.075, 0.24, 0.68, 1)
    ramp.color_ramp.elements.new(0.37).color = (0.24, 0.56, 1.18, 1)
    link(remap.outputs[0], ramp.inputs[0])
    link(ramp.outputs[0], bg.inputs[0])

    def light(name, loc, aim, energy, col, w=None):
        l = bpy.data.lights.new(name, "SUN" if w is None else "AREA")
        l.energy = energy
        l.color = col
        if w is None:
            l.angle = radians(2.4)
        else:
            l.shape = "DISK"
            l.size = w
        ob = bpy.data.objects.new(name, l)
        CAM.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    light("Αττική · 日光", (-68, -76, 52), (0, 0, 0), 4.10, (1, 0.82, 0.62))
    light("Ουρανός · 天光", (36, -12, 53), (0, 0, 4), 24500, (0.68, 0.82, 1), 56)
    light("Ανάκλαση · 反光", (-51, 18, 26), (0, 0, 6), 11500, (1, 0.90, 0.78), 37)
    if not RUIN:
        light("Θύρα · 门口漫射", (21, 0, 7), (-1, 0, 5.2), 520, (1, 0.88, 0.72), 4.8)
        light("Αθηνά · 顶部主光", (5.2, -7.8, 12.2), (0, 0.3, 6.4), 720, (1, 0.80, 0.56), 3.0)
        light("Στοά · 廊下反光", (3.8, 5.4, 7.6), (0.5, 0.4, 5.8), 145, (0.58, 0.74, 0.96), 3.6)

    def camera(name, pos, target, focal):
        data = bpy.data.cameras.new(name)
        ob = bpy.data.objects.new(name, data)
        CAM.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        data.lens = focal
        data.sensor_fit = "HORIZONTAL"
        data.clip_end = 1600
        return ob

    scene.camera = camera("西南", (-82, -68, 18), (-6.1, 0.43, 6.201), 44)
    camera("西山墙", (-61.01, -3.32, 10.68), (-34, 0, 13.571), 27)
    camera("东南", (73, -79, 25), (6.1, 0, 6.678), 44)
    camera("梁枋", (-43.356, -19.302, 8.31), (-33.759, -11.754, 12.257), 42)
    camera("南廊", (-39.23, -12.879, 3.554), (4, -12.842, 4.751), 25)
    camera("俯瞰", (-40, -86, 101), (-1.43, -1.04, 4), 50.5)
    camera("南立面", (0, -106, 6), (0, 0, 6.99), 43)
    if not RUIN:
        camera("雅典娜", (16.6, 1.03, 3.884), (0, 0, 6.4), 22.8)
        camera("争城", (-45.3, -1.11, 14.089), (-34, 0, 14.968), 42)
    configure_preview(scene, scene.camera, (0, 0, 7), distance=82, strength=1.07, rotation=1.18)
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 4
    scene.cycles.use_denoising = True
    scene.cycles.samples = 12 if "--preview" in sys.argv else 64
    scene.cycles.adaptive_threshold = 0.028
    scene.render.resolution_x, scene.render.resolution_y = (
        (1440, 900) if "--preview" in sys.argv else (3200, 2000)
    )


def build():
    pavement()
    columns()
    entablature()
    pediments()
    walls()
    if not RUIN:
        roof()
        interior()
    photography()
    save_exhibit(scene, OUT / STEM, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
