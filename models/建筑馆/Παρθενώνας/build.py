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


def finish(name, rgb, rough=0.66, variation=0.09, metal=0, scale=1.7):
    """World-scale colour, broken calcite veins and fine granular relief."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough

    def node(kind, x, y):
        a = nodes.new("ShaderNode" + kind)
        a.location = (x, y)
        return a

    obj = node("TexCoord", -1120, 100)

    def noise(s, y, d):
        t = node("TexNoise", -890, y)
        t.inputs["Scale"].default_value = s
        t.inputs["Detail"].default_value = 5
        t.inputs["Roughness"].default_value = 0.63
        t.inputs["Distortion"].default_value = d
        link(obj.outputs["Object"], t.inputs["Vector"])
        return t.outputs["Fac"]

    broad = noise(scale, 450, 0.27)
    fine = noise(51, 30, 0.08)
    patina = node("MixRGB", -620, 360)
    patina.inputs[0].default_value = 0.27
    link(broad, patina.inputs[1])
    link(fine, patina.inputs[2])
    color = node("ValToRGB", -365, 410)
    cr = color.color_ramp
    for a, t in zip(cr.elements, (0.29, 0.71)):
        a.position = t
    for t, k in ((0.29, -1.65), (0.427, -0.44), (0.452, -0.81), (0.49, 0.07), (0.565, 0.24), (0.71, 1.14)):
        a = next((v for v in cr.elements if abs(v.position - t) < 0.001), None)
        if a is None:
            a = cr.elements.new(t)
        a.color = (*(max(0.001, v * (1 + variation * k * w)) for v, w in zip(rgb, (0.84, 1, 1.16))), 1)
    link(patina.outputs[0], color.inputs[0])
    link(color.outputs[0], bs.inputs["Base Color"])
    bump = node("Bump", -330, -120)
    bump.inputs["Strength"].default_value = 0.12 + variation * 0.6
    bump.inputs["Distance"].default_value = 0.002 + variation * 0.024
    link(fine, bump.inputs["Height"])
    link(bump.outputs[0], bs.inputs["Normal"])
    return m


stones = [
    finish("Πεντέλη · %02d" % i, c, 0.72 if RUIN else 0.46, 0.29 if RUIN else 0.083)
    for i, c in enumerate(
        [
            (0.51, 0.368, 0.227),
            (0.61, 0.492, 0.343),
            (0.52, 0.429, 0.319),
            (0.60, 0.453, 0.308),
            (0.442, 0.341, 0.252),
            (0.55, 0.391, 0.251),
        ]
        if RUIN
        else [(0.78, 0.728, 0.61), (0.807, 0.757, 0.668), (0.76, 0.717, 0.64), (0.775, 0.716, 0.635)]
    )
]
WHITE = finish("补配新石", (0.82, 0.80, 0.738), 0.62, 0.12)
IVORY = finish("雕石", (0.565, 0.398, 0.262) if RUIN else (0.82, 0.768, 0.651), 0.47, 0.24 if RUIN else 0.076)
SHADE = finish("凹地", (0.348, 0.259, 0.18) if RUIN else (0.59, 0.476, 0.322), 0.63, 0.15)
GOLD = finish("金箔", (0.922, 0.544, 0.124), 0.32, 0.075, 0.82)
BLUE = finish("深蓝", (0.032, 0.115, 0.24), 0.62, 0.18)
RED = finish("赭红", (0.44, 0.065, 0.035), 0.61, 0.16)
BRONZE = finish("铜", (0.271, 0.153, 0.072), 0.44, 0.14, 0.64)
OAK = finish("木构", (0.219, 0.099, 0.042), 0.56, 0.22, scale=4)
EARTH = finish("石灰岩", (0.48, 0.396, 0.302), 0.89, 0.38, scale=0.65)
CRUST = finish("岩脉", (0.339, 0.307, 0.27), 0.91, 0.35, scale=0.94)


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
    # Shallow relief kept below the lowest tread. Peripheral terrain is illustrative.
    g.box(EARTH, (0, 0, -2.24), (520, 520, 1.07))
    for i in range(160):
        x, y = rng.uniform(-58, 58), rng.uniform(-38, 38)
        if abs(x) < 35 and abs(y) < 16:
            continue
        a = rng.uniform(0.63, 5.6)
        b = rng.uniform(0.5, 2.37)
        h = rng.uniform(0.04, 0.54) if abs(x) > 41 or abs(y) > 22 else rng.uniform(0.019, 0.122)
        rings = []
        angles = [(k + rng.uniform(-0.24, 0.24)) * tau / 14 for k in range(14)]
        for z, r in ((-0.15, 1.12), (h * 0.63, 0.96), (h, 0.64)):
            rings.append(
                [
                    (
                        x + a * r * cos(t) * rng.uniform(0.83, 1.12),
                        y + b * r * sin(t) * rng.uniform(0.77, 1.19),
                        -1.69 + z * rng.uniform(0.71, 1.15),
                    )
                    for t in angles
                ]
            )
        g.loft(rng.choice([EARTH, EARTH, CRUST]), rings, smooth=False)
    if RUIN:
        for i in range(270):
            a = rng.uniform(-39, 39)
            b = rng.choice([-1, 1]) * rng.uniform(17.1, 23)
            if i % 4 == 0:
                a, b = rng.choice([-1, 1]) * rng.uniform(36.8, 42), rng.uniform(-18, 18)
            if abs(b) < 4:
                continue
            s = rng.uniform(0.035, 0.39) ** 1.36
            g.ell(
                rng.choice([CRUST, EARTH, stone()]),
                (a, b, -1.635),
                (1.6 * s, s, s * rng.uniform(0.55, 1.62)),
                7,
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


# Parthenon sculpture. Each carving has its own scale and line of action.
# The reliefs paraphrase the documented themes of the four sides.
class _Carving:
    def __init__(self, g, x, y, z, size, facing, relief=False):
        self.g, self.x, self.y, self.z = g, x, y, z
        self.size, self.facing, self.relief = size, facing, relief
        self.n = 6 if relief else 10

    def point(self, pt):
        x, y, z = pt
        return (self.x + self.facing * x * self.size, self.y + y * self.size, self.z + z * self.size)

    def oval(self, centre, radii, m=None, n=None):
        self.g.ell(
            IVORY if m is None else m, self.point(centre), tuple(r * self.size for r in radii), n=n or self.n
        )

    def cord(self, path, m=None, n=None):
        self.g.tube(
            IVORY if m is None else m,
            [self.point(q[:3]) for q in path],
            [self.size * q[3] for q in path],
            n=n or self.n,
        )

    def rings(self, sections, m=None, pleats=0):
        rings = []
        n = (18 if self.relief else 48) if pleats else self.n + 2
        for k, (x, y, z, w, d) in enumerate(sections):
            ring = []
            for j in range(n):
                a = self.facing * j * tau / n
                t = (
                    1 + 0.092 * cos(pleats * a - 0.38 * k) + 0.038 * cos(2 * pleats * a - 0.61 * k)
                    if pleats
                    else 1
                )
                ring.append(self.point((x + w * cos(a) * t, y + d * sin(a) * t, z)))
            rings.append(ring)
        self.g.loft(IVORY if m is None else m, rings)

    def limb(self, root, joint, end, leg=False):
        # Centres of the deltoid, biceps or thigh, joint, forearm or calf, wrist or ankle.
        widths = (
            (0.063, 0.066, 0.04, 0.047, 0.027, 0.024) if leg else (0.042, 0.042, 0.027, 0.032, 0.018, 0.019)
        )
        a, b, c = map(Vector, (root, joint, end))
        points = [a, a.lerp(b, 0.38), b, b.lerp(c, 0.28), b.lerp(c, 0.82), c]
        self.cord([(*p, r) for p, r in zip(points, widths)])
        if leg:
            self.oval((c.x + 0.027, c.y, c.z), (0.061, 0.032, 0.024))
        else:
            self.oval(end, (0.025, 0.024, 0.033))

    def head(self, x, y, z, style):
        self.oval((x, y, z), (0.069, 0.071, 0.086))
        self.oval((x - 0.012, y - 0.012, z + 0.027), (0.071, 0.073, 0.067), SHADE)
        self.cord(
            [
                (x + 0.041, y + 0.052, z + 0.027, 0.012),
                (x + 0.061, y + 0.057, z - 0.007, 0.014),
                (x + 0.056, y + 0.056, z - 0.012, 0.006),
            ],
            n=5,
        )
        if style == "helm":
            self.oval((x - 0.007, y - 0.002, z + 0.052), (0.082, 0.077, 0.053))
            self.cord(
                [
                    (x - 0.104, y, z + 0.036, 0.009),
                    (x - 0.065, y, z + 0.097, 0.021),
                    (x - 0.021, y, z + 0.126, 0.023),
                    (x + 0.034, y, z + 0.122, 0.016),
                    (x + 0.059, y, z + 0.099, 0.005),
                ],
                GOLD,
            )
            self.cord(
                [
                    (x - 0.043, y + 0.054, z + 0.039, 0.013),
                    (x + 0.027, y + 0.076, z + 0.043, 0.012),
                    (x + 0.083, y + 0.023, z + 0.036, 0.012),
                ],
                SHADE,
            )
        elif style == "beard":
            self.cord(
                [
                    (x - 0.013, y + 0.056, z - 0.026, 0.021),
                    (x + 0.033, y + 0.055, z - 0.065, 0.038),
                    (x + 0.061, y + 0.032, z - 0.116, 0.009),
                ],
                SHADE,
            )
        elif style == "knot":
            self.oval((x - 0.067, y - 0.033, z + 0.04), (0.037, 0.046, 0.041))
        if not self.relief:
            for j in range(9):
                a = 0.91 + j * 0.45
                self.oval(
                    (x + 0.063 * cos(a) - 0.011, y + 0.065 * sin(a), z + 0.036 - 0.009 * sin(a * 3)),
                    (0.019, 0.017, 0.024),
                    n=7,
                )
            self.cord(
                [
                    (x + 0.004, y + 0.07, z + 0.02, 0.006),
                    (x + 0.024, y + 0.068, z + 0.025, 0.009),
                    (x + 0.044, y + 0.058, z + 0.022, 0.005),
                ],
                n=6,
            )
            self.cord(
                [
                    (x + 0.038, y + 0.057, z - 0.032, 0.003),
                    (x + 0.051, y + 0.049, z - 0.034, 0.005),
                    (x + 0.063, y + 0.04, z - 0.031, 0.002),
                ],
                SHADE,
                n=5,
            )

    def buckler(self, x, y, z, r):
        self.oval((x, y, z), (r, 0.036, r), n=14)
        self.oval((x, y + 0.033, z), (0.043, 0.021, 0.043), GOLD)
        rim = [
            (x + r * 0.94 * cos(i * pi / 12), y + 0.012, z + r * 0.94 * sin(i * pi / 12), 0.009)
            for i in range(25)
        ]
        self.cord(rim, SHADE, n=5)

    def figure(self, lean, gesture, style="helm", draped=False, seat=False, riding=False):
        # Lean is measured at the collarbones. The head turns into the scene.
        x = lean
        y = -0.006
        self.rings(
            [
                (0.0, y, 0.401, 0.076, 0.071),
                (0.0, y, 0.455, 0.107, 0.075),
                (x * 0.15, y, 0.521, 0.082, 0.062),
                (x * 0.34, y, 0.588, 0.083, 0.067),
                (x * 0.71, y, 0.673, 0.118, 0.081),
                (x * 0.92, y, 0.718, 0.137, 0.078),
                (x, y, 0.766, 0.12, 0.059),
                (x, y, 0.796, 0.054, 0.044),
                (x + 0.014, y, 0.838, 0.043, 0.039),
            ]
        )
        self.oval((x + 0.105, y, 0.736), (0.054, 0.071, 0.052))
        self.oval((x - 0.102, y, 0.733), (0.057, 0.069, 0.054))
        if not draped:
            for s in (-1, 1):
                self.oval((x * 0.8 + s * 0.046, 0.046, 0.694), (0.056, 0.031, 0.039))
        self.head(x + 0.025, y + 0.012, 0.89, style)
        if riding == "centaur":
            pass
        elif riding:
            self.limb((0, 0.019, 0.45), (0.124, 0.059, 0.317), (0.017, 0.085, 0.152), True)
        elif seat:
            self.oval((-0.018, -0.015, 0.202), (0.166, 0.108, 0.204), SHADE)
            self.limb((0, -0.04, 0.458), (0.253, -0.062, 0.355), (0.302, -0.066, 0.025), True)
            self.limb((0, 0.029, 0.449), (0.218, 0.055, 0.357), (0.143, 0.058, 0.025), True)
        else:
            stride = 0.216 if gesture in ("thrust", "strike", "wave") else 0.129
            self.limb(
                (-0.051, -0.025, 0.461), (-stride * 0.61, -0.049, 0.249), (-stride, -0.055, 0.025), True
            )
            self.limb(
                (0.049, 0.026, 0.458), (stride + 0.038, 0.05, 0.285), (stride * 0.93, 0.065, 0.025), True
            )
        if draped:
            if seat:
                robe = [
                    (0.225, 0, 0.03, 0.177, 0.112),
                    (0.205, 0.005, 0.129, 0.147, 0.099),
                    (0.215, 0, 0.273, 0.13, 0.098),
                    (0.135, 0.001, 0.374, 0.199, 0.109),
                    (0.066, 0.004, 0.428, 0.185, 0.11),
                ]
            else:
                robe = [
                    (-0.037, 0, 0.03, 0.21, 0.113),
                    (-0.01, 0, 0.177, 0.174, 0.103),
                    (0.024, 0, 0.283, 0.185, 0.104),
                    (0.021, 0, 0.417, 0.149, 0.102),
                ]
            robe.extend(
                [
                    (0, 0, 0.474, 0.119, 0.094),
                    (x * 0.37, 0, 0.588, 0.093, 0.082),
                    (x * 0.71, 0.005, 0.671, 0.124, 0.083),
                    (x, 0.002, 0.748, 0.148, 0.087),
                ]
            )
            self.rings(robe, pleats=6 if self.relief else 12)
            for j in range(3 if self.relief else 6):
                h = 0.459 - 0.022 * j
                self.cord(
                    [
                        (-0.11, 0.038, h, 0.012),
                        (0.012, 0.099, h - 0.046, 0.012),
                        (0.125, 0.101, h - 0.059, 0.013),
                        (0.186, 0.058, h - 0.087, 0.004),
                    ],
                    n=5,
                )
            self.cord(
                [
                    (x - 0.099, 0, 0.771, 0.03),
                    (x * 0.61, 0.067, 0.7, 0.031),
                    (x * 0.4 + 0.042, 0.083, 0.646, 0.027),
                    (0.101, 0.014, 0.507, 0.015),
                ]
            )
        elif riding != "centaur":
            self.rings(
                [
                    (0, 0, 0.433, 0.109, 0.083),
                    (0, 0, 0.464, 0.118, 0.088),
                    (x * 0.11, 0, 0.504, 0.092, 0.071),
                ],
                SHADE,
                pleats=5,
            )
        if gesture == "strike":
            near = ((x - 0.237, 0.035, 0.829), (x - 0.108, 0.051, 0.963))
            far = ((x + 0.187, -0.037, 0.585), (x + 0.301, 0.033, 0.533))
        elif gesture == "thrust":
            near = ((x - 0.222, 0.043, 0.603), (x - 0.178, 0.085, 0.784))
            far = ((x + 0.228, -0.013, 0.744), (x + 0.351, 0.025, 0.718))
        elif gesture == "wave":
            near = ((x - 0.216, 0.041, 0.698), (x - 0.332, 0.052, 0.851))
            far = ((x + 0.19, -0.009, 0.883), (x + 0.191, 0.038, 1.014))
        elif gesture == "ward":
            near = ((x - 0.163, 0.044, 0.517), (x + 0.035, 0.101, 0.451))
            far = ((x + 0.12, -0.031, 0.844), (x + 0.234, 0.025, 0.91))
        else:
            near = ((x - 0.183, 0.047, 0.532), (0.013, 0.113, 0.431))
            far = ((x + 0.195, -0.006, 0.601), (x + 0.297, 0.046, 0.631))
        self.limb((x - 0.112, 0.017, 0.726), *near)
        self.limb((x + 0.113, -0.01, 0.726), *far)
        if gesture == "strike":
            a, b, c = near[1]
            self.cord(
                [
                    (a + 0.032, b, c - 0.042, 0.012),
                    (a - 0.031, b, c + 0.042, 0.016),
                    (a - 0.155, b, c + 0.119, 0.009),
                    (a - 0.178, b, c + 0.14, 0.002),
                ],
                SHADE,
            )
        if gesture == "ward":
            self.buckler(x + 0.185, 0.094, 0.691, 0.159)
        if gesture == "thrust":
            a, b, c = far[1]
            self.cord(
                [
                    (a - 0.58, b - 0.031, c + 0.112, 0.008),
                    (a + 0.088, b, c - 0.018, 0.008),
                    (a + 0.156, b, c - 0.031, 0.002),
                ],
                SHADE,
                n=6,
            )

    def horse(self, centaur=False, stride=0):
        # A rising wither, sloping croup and distinct cannon bones.
        self.cord(
            [
                (-0.304, 0, 0.447, 0.072),
                (-0.234, 0, 0.446, 0.146),
                (-0.131, 0, 0.438, 0.142),
                (0.008, 0, 0.412, 0.137),
                (0.119, 0, 0.427, 0.151),
                (0.184, 0, 0.454, 0.116),
            ]
        )
        self.oval((-0.241, 0.028, 0.407), (0.113, 0.101, 0.13))
        self.oval((0.147, 0.024, 0.419), (0.111, 0.103, 0.124))
        for s in (-1, 1):
            y = 0.067 * s
            u = stride * 0.038
            self.cord(
                [
                    (-0.259, y, 0.443, 0.078),
                    (-0.184, y, 0.303, 0.061),
                    (-0.267 + s * 0.06, y, 0.175, 0.028),
                    (-0.29 + s * 0.082 + u, y, 0.062, 0.016),
                    (-0.265 + s * 0.082 + u, y, 0.026, 0.025),
                ]
            )
            lifted = s == 1
            z = 0.145 + u if lifted else 0.028
            self.cord(
                [
                    (0.155, y, 0.445, 0.066),
                    (0.155, y, 0.329, 0.047),
                    ((0.295 if lifted else 0.135), y, (0.316 if lifted else 0.198), 0.028),
                    ((0.263 if lifted else 0.175), y, z + 0.04, 0.016),
                    ((0.291 if lifted else 0.2), y, z, 0.025),
                ]
            )
        self.cord(
            [
                (-0.324, -0.02, 0.512, 0.034),
                (-0.391, 0, 0.438, 0.037),
                (-0.434, 0.026, 0.327, 0.028),
                (-0.401, 0.052, 0.186, 0.013),
                (-0.424, 0.052, 0.14, 0.005),
            ],
            SHADE,
        )
        if not centaur:
            self.neck()

    def neck(self):
        self.cord(
            [
                (0.084, -0.007, 0.415, 0.095),
                (0.135, 0, 0.536, 0.11),
                (0.142, 0, 0.653, 0.091),
                (0.205, 0.005, 0.753, 0.077),
                (0.266, 0.015, 0.767, 0.061),
            ]
        )
        self.oval((0.266, 0.017, 0.717), (0.074, 0.065, 0.082))
        self.cord(
            [
                (0.24, 0.008, 0.77, 0.055),
                (0.30, 0.017, 0.732, 0.063),
                (0.352, 0.024, 0.669, 0.043),
                (0.386, 0.027, 0.634, 0.047),
                (0.389, 0.027, 0.609, 0.032),
            ]
        )
        self.oval((0.389, 0.065, 0.634), (0.016, 0.006, 0.01), SHADE, n=7)
        self.oval((0.303, 0.071, 0.742), (0.014, 0.011, 0.012), SHADE, n=7)
        self.cord([(0.282, 0.062, 0.759, 0.012), (0.31, 0.073, 0.762, 0.009), (0.329, 0.06, 0.752, 0.004)])
        for s in (-1, 1):
            self.cord(
                [
                    (0.242, s * 0.025, 0.793, 0.027),
                    (0.251, s * 0.041, 0.836, 0.02),
                    (0.26, s * 0.056, 0.872, 0.003),
                ]
            )
        self.cord(
            [
                (0.027, 0, 0.525, 0.026),
                (0.055, 0, 0.652, 0.037),
                (0.112, 0, 0.751, 0.039),
                (0.162, 0, 0.796, 0.039),
                (0.239, 0, 0.823, 0.022),
            ],
            SHADE,
        )
        if not self.relief:
            for i in range(11):
                a = i / 10
                t = 0.57 + 0.247 * a
                x = 0.046 + 0.168 * a * a
                self.cord(
                    [
                        (x - 0.025, 0.011, t, 0.013),
                        (x + 0.007, 0.051, t - 0.015, 0.016),
                        (x + 0.039, 0.064, t - 0.047, 0.006),
                    ],
                    n=6,
                )
            self.cord(
                [
                    (0.24, 0.05, 0.812, 0.008),
                    (0.26, 0.082, 0.739, 0.009),
                    (0.387, 0.078, 0.627, 0.007),
                    (0.407, 0.065, 0.603, 0.005),
                ],
                GOLD,
            )
            self.cord(
                [(0.367, 0.071, 0.62, 0.007), (0.257, 0.102, 0.57, 0.009), (0.05, 0.112, 0.59, 0.006)], GOLD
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
            # Keep the centaur's human body, omitting both the human legs and the tunic.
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
    # A narrow ground fillet joins silhouettes to the stone.
    g.tube(
        SHADE,
        [(-0.495, 0.014, 0.034), (-0.152, 0.028, 0.039), (0.181, 0.027, 0.037), (0.498, 0.014, 0.033)],
        [0.019, 0.032, 0.031, 0.018],
        n=6,
    )


def _pediment_reclining(g, x, scale, sign, draped):
    """Knee raised above a reclined figure, resting on an outstretched arm."""
    m = _Carving(g, x, 0.327, 0, scale, sign)
    m.oval((0.0, 0, 0.082), (0.431, 0.098, 0.082), SHADE)
    m.cord(
        [
            (-0.007, 0, 0.127, 0.099),
            (0.112, 0, 0.175, 0.087),
            (0.252, 0, 0.259, 0.112),
            (0.373, 0, 0.334, 0.081),
        ]
    )
    m.head(0.44, 0, 0.413, "knot" if draped else "beard")
    m.limb((0.369, -0.032, 0.307), (0.50, -0.013, 0.188), (0.547, 0.03, 0.033))
    m.limb((0.278, 0.053, 0.282), (0.123, 0.086, 0.214), (-0.085, 0.082, 0.219))
    m.limb((0.008, -0.03, 0.134), (-0.249, -0.052, 0.121), (-0.516, -0.074, 0.033), True)
    m.limb((-0.025, 0.022, 0.118), (-0.189, 0.02, 0.273), (-0.394, 0.077, 0.03), True)
    if draped:
        m.oval((-0.066, 0, 0.127), (0.182, 0.106, 0.089))
        for j in range(9):
            u = j * 0.034
            m.cord(
                [
                    (-0.251 + u, 0.065, 0.201 + 0.051 * cos(j * 0.36), 0.009),
                    (-0.19 + u, 0.104, 0.163 - 0.044 * sin(j * 0.46), 0.016),
                    (-0.158 + u, 0.106, 0.101, 0.011),
                    (-0.072 + u, 0.095, 0.065, 0.006),
                ]
            )
        for i in range(4):
            t = i * 0.038
            m.cord(
                [
                    (0.181 + t, 0.075, 0.334 + t * 0.42, 0.014),
                    (0.204 + t, 0.103, 0.241 + t * 0.48, 0.019),
                    (0.273 + t, 0.078, 0.199 + t * 0.61, 0.013),
                ]
            )


def _pediment_tree(g):
    # The west pediment's largely lost centre allows several readings.
    g.tube(
        SHADE,
        [
            (0, 0.15, 0.009),
            (0, 0.15, 0.096),
            (-0.061, 0.148, 0.465),
            (0.061, 0.157, 0.885),
            (-0.041, 0.146, 1.331),
            (0.011, 0.158, 1.782),
            (0.042, 0.166, 2.44),
        ],
        [0.094, 0.091, 0.083, 0.071, 0.069, 0.036, 0.011],
    )
    for i in range(7):
        s = -1 if i % 2 else 1
        z = 1.25 + i * 0.145
        d = 0.277 + 0.083 * cos(i * 1.44)
        g.tube(
            IVORY,
            [(0, 0.157, z), (s * d * 0.68, 0.165, z + 0.173), (s * d, 0.137, z + 0.41)],
            [0.034, 0.026, 0.009],
        )
        for j in range(7):
            u = j / 6
            a = s * d * (0.45 + 0.55 * u)
            x = a + (-1) ** j * 0.104
            h = z + 0.102 + 0.31 * u
            g.tube(
                IVORY,
                [(a, 0.137, h), (0.5 * (x + a), 0.167, h + 0.06), (x, 0.137, h + 0.111)],
                [0.009, 0.037, 0.003],
                n=7,
            )


def pediment(g, east, ruined):
    """Suggested ensembles within the sloping tympanum. No intact gods in the ruin."""
    if ruined:
        return
    if east:
        # Zeus seated, Athena armed. Other gods react to the birth.
        zeus = _Carving(g, -0.786, 0.327, 0, 2.457, 1)
        zeus.figure(-0.058, "rest", "beard", seat=True)
        zeus.cord(
            [(-0.143, -0.061, 0.066, 0.025), (-0.143, -0.061, 0.687, 0.024), (-0.138, -0.061, 0.827, 0.011)],
            SHADE,
        )
        zeus.cord(
            [(0.244, 0.062, 0.006, 0.011), (0.244, 0.062, 0.621, 0.012), (0.248, 0.062, 1.034, 0.01)], GOLD
        )
        athena = _Carving(g, 0.83, 0.336, 0, 2.411, -1)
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
        )
        for sign in (-1, 1):
            _Carving(g, sign * 2.19, 0.307, 0, 2.176, sign).figure(0.031, "wave", "knot", True)
            _Carving(g, sign * 3.395, 0.343, 0, 1.952, -sign).figure(-0.053, "rest", "knot", True)
            _Carving(g, sign * 4.65, 0.352, 0, 1.719, sign).figure(
                0.023, "wave", "beard" if sign < 0 else "knot", True
            )
            for k in range(2):
                _Carving(
                    g, sign * (5.887 + 1.064 * k), 0.292 + 0.089 * k, 0, 1.603 - 0.195 * k, -sign
                ).figure(0.041 - 0.093 * k, "rest", "knot", True, seat=True)
            _pediment_reclining(g, sign * 8.32, 1.626, -sign, sign > 0)
            # Helios rising and Selene setting. Only the necks and heads show above the edge.
            for j in range(4):
                scale = 1.011 - j * 0.097
                horse = _Carving(
                    g, sign * (9.631 + 0.446 * j), 0.183 + 0.159 * j, -0.301 * scale, scale, -sign
                )
                horse.neck()
            for j in range(7):
                g.ell(SHADE, (sign * (9.291 + 0.416 * j), 0.371, 0.073), (0.351, 0.24, 0.07 + 0.007 * sin(j)))
    else:
        _pediment_tree(g)
        athena = _Carving(g, -0.837, 0.377, 0, 2.417, 1)
        athena.figure(-0.092, "ward", "helm", True)
        athena.cord(
            [
                (-0.328, 0.029, 0.123, 0.008),
                (-0.173, 0.071, 0.583, 0.011),
                (-0.014, 0.06, 1.061, 0.01),
                (-0.009, 0.06, 1.09, 0.019),
                (0.003, 0.06, 1.134, 0.001),
            ],
            GOLD,
        )
        lord = _Carving(g, 0.895, 0.342, 0, 2.548, -1)
        lord.figure(-0.094, "wave", "beard")
        lord.cord([(0.239, 0.043, 0.042, 0.009), (0.129, 0.037, 1.017, 0.011)], GOLD)
        for i in (-1, 0, 1):
            lord.cord(
                [
                    (0.129, 0.037, 1.008, 0.011),
                    (0.119 + i * 0.043, 0.036, 1.022, 0.012),
                    (0.105 + i * 0.043, 0.039, 1.097, 0.003),
                ],
                GOLD,
            )
        for sign in (-1, 1):
            _Carving(g, sign * 2.412, 0.347, 0, 2.059, -sign).figure(0.082, "wave", "knot", True)
            # Chariot teams bracket the confrontation.
            for i in range(2):
                _Carving(g, sign * (4.265 - 0.402 * i), 0.266 + 0.285 * i, 0, 1.742 - 0.078 * i, -sign).horse(
                    stride=sign
                )
            _Carving(g, sign * 5.604, 0.351, 0, 1.683, -sign).figure(0.092, "rest", "knot", True)
            _Carving(g, sign * 6.597, 0.337, 0, 1.497, -sign).figure(-0.053, "rest", "beard", False, True)
            _Carving(g, sign * 7.58, 0.284, 0, 1.232, sign).figure(-0.063, "wave", "knot", True, True)
            _pediment_reclining(g, sign * 8.967, 1.567, -sign, True)
            _pediment_reclining(g, sign * 10.667, 1.277, -sign, False)


def athena(g):
    """Chryselephantine group. Stance after the Varvakeion statuette, NAM Γ129."""

    def ring(x, y, z, r, d=None, n=32):
        return [(x + r * cos(tau * j / n), y + (d or r) * sin(tau * j / n), z) for j in range(n)]

    def rod(m, a, b, r, s=None):
        g.tube(m, [a, b], [r, s or r], 12)

    for z, w, d, h, m in [
        (0.13, 7.5, 3.6, 0.26, IVORY),
        (0.53, 7.18, 3.34, 0.54, BRONZE),
        (0.86, 7.46, 3.54, 0.12, GOLD),
        (0.98, 7.35, 3.48, 0.12, IVORY),
    ]:
        g.box(m, (0, 0, z), (w, d, h), b=0.025)
    for j in range(-13, 14):
        x = j * 0.26
        g.ell(GOLD, (x, 1.67, 0.54), (0.086, 0.044, 0.086))
        for k in range(6):
            a = tau * k / 6
            g.ell(GOLD, (x + 0.086 * cos(a), 1.68, 0.54 + 0.116 * sin(a)), (0.032, 0.024, 0.052), 8)

    # Open sandals and a belted, deeply folded peplos with turned-down overfold.
    for x, y in [(-0.55, 0.68), (0.65, 0.35)]:
        g.ell(GOLD, (x, y, 1.17), (0.38, 0.75, 0.135))
        g.ell(IVORY, (x, y, 1.35), (0.35, 0.69, 0.16))
        for k in (-1, 1):
            rod(GOLD, (x + 0.3 * k, y + 0.4, 1.36), (x - 0.17 * k, y + 0.05, 1.65), 0.064)

    def fabric(rows):
        loops = []
        for z, x, w, d, amp in rows:
            loop = []
            for i in range(168):
                a = tau * i / 168
                t = a + 0.064 * sin(a * 3 + 0.75 * z) + 0.052 * cos(z * 0.75 + 2 * a)
                r = 1 + amp * (0.76 * sin(22 * t) + 0.24 * cos(44 * t))
                loop.append((x + w * r * cos(a), d * r * sin(a), z))
            loops.append(loop)
        g.loft(GOLD, loops)
        g.tube(BRONZE, loops[0] + [loops[0][0]], [0.026] * 169, 6)

    fabric(
        [
            (1.45, 0, 1.38, 0.99, 0.1),
            (1.65, 0, 1.36, 0.98, 0.1),
            (2.8, -0.03, 1.22, 0.88, 0.085),
            (3.6, 0, 1.2, 0.87, 0.09),
            (4.65, -0.09, 1.17, 0.81, 0.07),
            (5.49, -0.07, 1.05, 0.7, 0.06),
            (6.24, -0.035, 0.86, 0.64, 0.05),
        ]
    )
    fabric(
        [
            (5.22, -0.07, 1.25, 0.89, 0.065),
            (5.78, -0.06, 1.06, 0.77, 0.055),
            (6.13, -0.04, 0.89, 0.69, 0.048),
            (6.44, 0, 1.05, 0.78, 0.065),
            (6.99, 0, 1.22, 0.83, 0.052),
            (7.39, 0, 1.35, 0.92, 0.041),
            (7.85, 0, 1.48, 0.78, 0.048),
            (8.11, 0, 1.34, 0.63, 0.04),
            (8.34, 0, 0.49, 0.45, 0.02),
        ]
    )
    g.loft(
        BRONZE,
        [ring(0, 0, z, w, d) for z, w, d in [(6.03, 1, 0.77), (6.17, 0.97, 0.75), (6.26, 1.025, 0.789)]],
    )
    g.loft(
        BRONZE,
        [
            ring(0, 0, z, w, d)
            for z, w, d in [(7.31, 1.34, 0.99), (7.8, 1.61, 0.945), (8.09, 1.44, 0.76), (8.43, 0.51, 0.47)]
        ],
    )
    for i in range(17):
        a = pi * i / 16
        g.ell(GOLD, (1.36 * cos(a), 0.99 * sin(a), 7.32 + 0.055 * cos(i * pi)), (0.113, 0.095, 0.145))
    g.ell(GOLD, (0, 0.965, 7.63), (0.35, 0.158, 0.382))
    for k in (-1, 1):
        g.ell(SHADE, (0.118 * k, 1.11, 7.68), (0.063, 0.025, 0.024))
        for j in range(3):
            g.tube(
                BRONZE,
                [
                    (
                        k * (0.49 + 0.091 * j + 0.075 * sin(i * 1.48)),
                        0.093 + 0.043 * i - 0.08 * j,
                        9.91 - 0.116 * i,
                    )
                    for i in range(20)
                ],
                [0.112] * 19 + [0.029],
            )

    # Head and three sweeping helmet crests.
    rod(IVORY, (0, 0, 8.17), (0, 0, 9.32), 0.435, 0.37)
    g.loft(
        IVORY,
        [
            ring(0, y, z, r, d)
            for z, y, r, d in [
                (8.65, 0.42, 0.176, 0.193),
                (8.79, 0.218, 0.415, 0.441),
                (9.17, 0.089, 0.606, 0.61),
                (9.53, 0.033, 0.641, 0.651),
                (9.98, 0, 0.633, 0.697),
                (10.25, 0, 0.41, 0.5),
            ]
        ],
    )
    for k in (-1, 1):
        g.ell(IVORY, (k * 0.248, 0.64, 9.33), (0.163, 0.048, 0.061))
        g.ell(SHADE, (k * 0.235, 0.69, 9.329), (0.046, 0.019, 0.047))
        g.tube(
            BRONZE,
            [(k * 0.081, 0.703, 9.433), (k * 0.258, 0.661, 9.49), (k * 0.477, 0.477, 9.45)],
            [0.018, 0.026, 0.014],
        )
        g.ell(GOLD, (k * 0.614, 0.058, 9.985), (0.153, 0.462, 0.575))
    rod(IVORY, (0, 0.66, 9.48), (0, 0.735, 9.12), 0.046, 0.091)
    g.ell(RED, (0, 0.686, 8.959), (0.14, 0.029, 0.027))
    g.loft(
        GOLD,
        [
            ring(0, 0, z, w, d)
            for z, w, d in [
                (9.73, 0.728, 0.797),
                (9.84, 0.757, 0.832),
                (9.9, 0.705, 0.784),
                (10.27, 0.633, 0.72),
                (10.51, 0.39, 0.52),
                (10.59, 0.15, 0.27),
            ]
        ],
    )
    for k in (-1, 0, 1):
        x = 0.56 * k
        h = 11.86 - 0.581 * abs(k)
        rod(GOLD, (x * 0.71, 0, 10.32), (x, 0.03, h - 0.621), 0.15, 0.09)
        g.tube(
            GOLD,
            [(x, 0.31 - 0.093 * j, h - 0.47 - 0.024 * (j - 2) ** 2) for j in range(14)],
            [0.12] * 13 + [0.037],
        )
        for j in range(23):
            s = j / 2
            rod(
                RED,
                (x, 0.31 - 0.093 * s, h - 0.47 - 0.024 * (s - 2) ** 2),
                (x * 1.19, 0.53 - 0.155 * s, h - 0.03 * (s - 2) ** 2),
                0.044,
                0.095,
            )

    # Nike in the outstretched right hand. A slender support as in the Roman copy.
    for k in (-1, 1):
        g.ell(GOLD, (k * 1.324, 0.024, 7.673), (0.443, 0.644, 0.568))
    g.tube(
        IVORY,
        [
            (-1.37, 0, 7.83),
            (-1.65, 0.144, 7.18),
            (-1.92, 0.354, 6.24),
            (-2.23, 0.67, 6.32),
            (-2.82, 1.06, 6.62),
        ],
        [0.357, 0.353, 0.285, 0.28, 0.174],
        18,
    )
    g.ell(IVORY, (-2.94, 1.07, 6.65), (0.538, 0.247, 0.143))
    g.loft(
        IVORY,
        [
            ring(-2.96, 1.06, z, r)
            for z, r in [
                (1.04, 0.37),
                (1.21, 0.37),
                (1.33, 0.256),
                (6.23, 0.185),
                (6.44, 0.332),
                (6.5, 0.332),
            ]
        ],
    )
    g.loft(
        GOLD,
        [
            ring(-2.96, 1.06, z, r)
            for z, r in [
                (6.771, 0.386),
                (7.08, 0.282),
                (7.63, 0.194),
                (7.8, 0.134),
                (8.135, 0.219),
                (8.287, 0.072),
            ]
        ],
    )
    g.ell(IVORY, (-2.92, 1.077, 8.416), (0.139, 0.128, 0.176))
    g.ell(GOLD, (-2.967, 1.034, 8.517), (0.145, 0.14, 0.116))
    for k in (-1, 1):
        g.tube(
            IVORY,
            [
                (-2.986, 1.06 + k * 0.168, 8.145),
                (-2.77, 1.06 + k * 0.242, 7.914),
                (-2.55, 1.06 + k * 0.19, 8.13),
            ],
            [0.061, 0.052, 0.039],
        )
        for j in range(9):
            g.tube(
                GOLD,
                [
                    (-3, 1 + k * 0.116, 8.101),
                    (-3.23, 1 + k * 0.242, 8.197 - 0.045 * j),
                    (-3.58 - j * 0.027, 1 + k * (0.52 - 0.036 * j), 8.85 - 0.144 * j),
                ],
                [0.095, 0.071, 0.018],
                7,
            )

    g.tube(
        IVORY,
        [
            (1.384, 0.023, 7.78),
            (1.727, 0.1, 7.037),
            (1.99, 0.27, 6.338),
            (2.238, 0.623, 5.905),
            (2.545, 0.823, 5.168),
        ],
        [0.357, 0.34, 0.264, 0.274, 0.164],
        18,
    )
    g.ell(IVORY, (2.558, 0.846, 5.088), (0.223, 0.309, 0.176))
    rod(BRONZE, (1.945, -0.719, 1.04), (2.398, -0.53, 10.009), 0.064)
    rod(GOLD, (2.398, -0.53, 10.009), (2.457, -0.507, 11.083), 0.144, 0.009)
    g.tube(
        BRONZE,
        [
            (1.23 + 0.434 * cos(i * 0.256), 0.247 + 0.457 * sin(i * 0.256), 1.26 + i * 0.036)
            for i in range(77)
        ],
        [0.202] * 77,
        14,
    )
    g.ell(GOLD, (1.607, 0.463, 4.026), (0.24, 0.329, 0.179))

    # Tilt the convex shield to reveal part of the guardian snake.
    def point(a, r, d):
        u = r * cos(a)
        return (2.572 + 0.51 * u + 0.86 * d, 0.855 - 0.86 * u + 0.51 * d, 3.022 + r * sin(a))

    g.loft(
        BRONZE,
        [
            [point(i * tau / 80, r, d) for i in range(80)]
            for r, d in [
                (0.066, 0.45),
                (0.77, 0.393),
                (1.58, 0.201),
                (1.94, 0.122),
                (1.98, 0),
                (1.87, -0.036),
                (0.77, 0.299),
                (0.064, 0.385),
            ]
        ],
    )
    for r, d, w in [(1.927, 0.113, 0.067), (1.66, 0.202, 0.03), (0.58, 0.431, 0.051)]:
        g.tube(GOLD, [point(j * tau / 80, r, d) for j in range(81)], [w] * 81)
    for j in range(36):
        a = tau * j / 36
        g.ell(GOLD, point(a, 1.771, 0.164), (0.061, 0.061, 0.061), 8)
        g.tube(
            GOLD,
            [point(a + 0.17 * t, 0.65 + 0.871 * t, 0.445 - 0.19 * t) for t in (0, 0.5, 1)],
            [0.018, 0.073, 0.009],
            7,
        )
    g.ell(GOLD, point(0, 0, 0.441), (0.312, 0.316, 0.428))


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
                elif end and rng.random() < 0.82:
                    # Worn relief contours surviving above the architrave.
                    for j in range(rng.randint(2, 5)):
                        u = mid + rng.uniform(-0.29, 0.29)
                        t = level + rng.uniform(0.19, 0.69)
                        g.tube(
                            stone(),
                            [
                                (u - 0.13, 0.757, t - 0.105),
                                (u + 0.075, 0.754, t + 0.128),
                                (u - 0.069, 0.752, t + 0.36),
                            ],
                            [0.082, 0.147, 0.063],
                            6,
                        )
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


def palmette(g, x, y, z, s):
    g.box(IVORY, (x, y, z + 0.073 * s), (0.87 * s, 0.32 * s, 0.146 * s), 0.02 * s)
    for d in (-1, 1):
        arc = [
            (x + d * s * (0.228 + 0.155 * cos(t)), y, z + s * (0.242 + 0.117 * sin(t)))
            for t in [i * pi / 10 for i in range(-10, 11)]
        ]
        g.tube(IVORY, arc, [0.047 * s] * len(arc), 7)
    for i in range(-5, 6):
        a = i * 0.233
        w = 0.626 + 0.264 * cos(a)
        path = [
            (
                x + s * (sin(a) * t * w + 0.068 * sin(2 * a) * t * t),
                y + s * 0.088 * t * t,
                z + s * (0.217 + w * cos(a) * t),
            )
            for t in (0, 0.36, 0.69, 0.89, 1)
        ]
        g.tube(IVORY, path, [s * r for r in (0.026, 0.058, 0.073, 0.062, 0.008)], 7)
    g.ell(GOLD, (x, y + 0.061 * s, z + 0.236 * s), (0.151 * s, 0.055 * s, 0.182 * s), 10)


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


def lion(g, x, z):
    g.ell(IVORY, (x, 1.614, z), (0.233, 0.195, 0.229))
    for i in range(14):
        a = tau * i / 14
        g.ell(IVORY, (x + 0.212 * cos(a), 1.61, z + 0.219 * sin(a)), (0.074, 0.118, 0.107), 8)
    for k in (-1, 1):
        g.ell(SHADE, (x + k * 0.079, 1.784, z + 0.053), (0.044, 0.022, 0.025))
        g.ell(IVORY, (x + k * 0.064, 1.798, z - 0.048), (0.092, 0.092, 0.067))
        g.ell(IVORY, (x + k * 0.159, 1.691, z + 0.182), (0.071, 0.069, 0.076))
    g.ell(SHADE, (x, 1.885, z - 0.011), (0.045, 0.021, 0.023))
    g.ell(IVORY, (x, 1.771, z - 0.169), (0.132, 0.119, 0.046))
    g.ell(BRONZE, (x, 1.823, z - 0.123), (0.104, 0.062, 0.043))


def pediments():
    for side in "WE":
        z = 13.743
        g = facade(side, 33.72, z)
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
                    keep = {-1: (4, 6, 7), 1: (5, 7)} if side == "W" else {-1: (4, 5, 6, 7), 1: (6, 7)}
                    if i not in keep[sign]:
                        continue
                a, b = sorted((sign * i * 1.989, sign * (i + 1) * 1.989))
                if RUIN and i in (4, 5):
                    if sign < 0:
                        b -= 0.43
                    else:
                        a += 0.53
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
            palmette(g, 0, 0.727, 3.949, 2.47)
            for s in (-1, 1):
                x = s * 15.316
                g.box(IVORY, (x, 0.788, 0.767), (0.911, 0.858, 0.337), 0.038)
                _Carving(g, x, 0.842, 0.927, 1.628, -s).figure(-0.062, "wave", "knot", True)
                for k in (-1, 1):
                    for j in range(8):
                        g.tube(
                            IVORY,
                            [
                                (x, 0.76, 2.064),
                                (x + k * 0.397, 0.613, 2.421 - 0.062 * j),
                                (x + k * (0.57 + 0.059 * j), 0.537, 2.964 - 0.144 * j),
                            ],
                            [0.108, 0.103, 0.014],
                            8,
                        )
        else:
            if side == "W":
                for x, s in ((-7.73, 0.98), (-6.53, 1.11)):
                    g.ell(stone(), (x, 0.667, 0.249), (0.575, 0.285, 0.257))
                    g.tube(
                        IVORY,
                        [(x - 0.325, 0.656, 0.22), (x - 0.024, 0.542, 0.546), (x + 0.21, 0.55, 0.842 * s)],
                        [0.269, 0.311, 0.186],
                        10,
                    )
                    for i in range(5):
                        line(
                            g,
                            stone(),
                            (x - 0.411 + 0.091 * i, 0.911, 0.092),
                            (x - 0.206 + 0.077 * i, 0.761, 0.541),
                            0.04,
                            6,
                        )
        g.emit(TOP, side + " · Τύμπανο")
        figures = facade(side, 33.959, z - 0.003)
        pediment(figures, side == "E", RUIN)
        figures.emit(SCULPT, "Γέννηση Αθηνάς" if side == "E" else "Αθηνά και Ποσειδώνας")


def roof():
    # Each half of the roof is divided into pans and narrow joint covers.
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
            incline(g, OAK, a, b, 0, 68.996, z(a) - 0.236, z(b) - 0.236, 0.258)
            for j in range(84):
                t = (j - 41.5) * 0.824
                incline(g, stone(), a + 0.004, b - 0.004, t, 0.818, z(a), z(b), 0.122)
                incline(g, IVORY, a, b, t - 0.412, 0.153, z(a) + 0.108, z(b) + 0.108, 0.082)
        g.emit(TOP, side + " · Κεραμίδες")
    g = G()
    for j in range(84):
        x = (j - 41.5) * 0.824
        line(g, stone(), (x - 0.41, 0, 17.63), (x + 0.41, 0, 17.63), 0.208, 12)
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
    water = finish("浅池", (0.066, 0.122, 0.143), 0.125, 0.048, 0.39)
    g.box(water, (7.077, 0, 0.505), (9.84, 8.83, 0.039))
    for s in (-1, 1):
        g.box(SHADE, (7.077, 4.472 * s, 0.529), (10.07, 0.128, 0.086), 0.013)
        g.box(SHADE, (7.077 + 4.99 * s, 0, 0.529), (0.14, 8.812, 0.086), 0.013)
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
            g.ell(GOLD, (x, y, 13.022), (0.132, 0.132, 0.076), 8)
            for k in range(8):
                a = k * tau / 8
                line(
                    g,
                    IVORY,
                    (x + 0.135 * cos(a), y + 0.135 * sin(a), 13.043),
                    (x + 0.432 * cos(a), y + 0.432 * sin(a), 13.048),
                    0.067,
                    6,
                )
    g.emit(TOP, "Φατνώματα · 格顶")


def photography():
    studio_world(scene, strength=2.22)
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
    ramp.color_ramp.elements[0].color = (1.169, 1.413, 1.60, 1)
    ramp.color_ramp.elements[1].color = (0.133, 0.383, 0.872, 1)
    ramp.color_ramp.elements.new(0.37).color = (0.365, 0.783, 1.396, 1)
    link(remap.outputs[0], ramp.inputs[0])
    link(ramp.outputs[0], bg.inputs[0])

    def light(name, loc, aim, energy, col, w=None):
        l = bpy.data.lights.new(name, "SUN" if w is None else "AREA")
        l.energy = energy
        l.color = col
        if w is None:
            l.angle = radians(3.54)
        else:
            l.shape = "DISK"
            l.size = w
        ob = bpy.data.objects.new(name, l)
        CAM.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    light("Αττική · 日光", (-60, -85, 83), (0, 0, 0), 3.43, (1, 0.862, 0.717))
    light("Ουρανός · 天光", (36, -12, 53), (0, 0, 4), 31990, (0.739, 0.848, 1), 56)
    light("Ανάκλαση · 反光", (-51, 18, 26), (0, 0, 6), 13730, (1, 0.92, 0.827), 37)
    if not RUIN:
        light("Θύρα · 门口漫射", (21, 0, 7), (-1, 0, 5), 1062, (1, 0.909, 0.786), 4)
        light("Αθηνά · 顶部补光", (6, -3, 12.49), (0, 0, 6.5), 657, (1, 0.836, 0.65), 5)
        light("Στοά · 廊下反光", (3, 5, 8.27), (1, 0, 6), 346, (0.73, 0.853, 1), 3)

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
