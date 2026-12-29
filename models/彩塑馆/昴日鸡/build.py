"""昴日鸡 · 晋城府城玉皇庙二十八宿殿。按现存彩塑拟写，以 -Y 为前方。"""

import sys
from math import cos, sin, pi, tau, sqrt, radians, exp, asin
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent
PROJECT = next(p for p in MODEL_DIR.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(PROJECT))
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:], defaults=[["--build-only"]]))

from mathutils import Vector
from shared.blender.exhibit import configure_preview, save_exhibit

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"

scene["exhibit_title"] = "府城玉皇庙 · 昴日鸡"


UNIT = 0.00168
scene["source_note"] = "从冠顶到座底约 1.63 m，比例按实物照片估读。"


def xyz(x, f, t):
    return (x * UNIT, -f * UNIT, (1000 - t) * UNIT)


def place(u, d, h):
    # Off-centre head, chin projecting slightly forward.
    turn = radians(-2.1)
    return (
        4 + u * cos(turn) + d * sin(turn) + 0.021 * (h - 165),
        28 + d * cos(turn) - u * sin(turn),
        h - 0.067 * u,
    )


def local(x, f, t):
    return place(x, f, t)


def pigment(name, rgb, loss=0.05, metal=0, rough=0.68):
    """Mineral paint over a thin earth-colored ground, with patches of exposed clay."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Specular IOR Level"].default_value = 0.31

    def node(k, x, y):
        ob = nodes.new("ShaderNode" + k)
        ob.location = x, y
        return ob

    pos = node("NewGeometry", -1170, 220).outputs["Position"]

    def noise(scale, detail, y):
        n = node("TexNoise", -942, y)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.702
        link(pos, n.inputs[0])
        return n.outputs[0]

    patina = noise(30.7, 7, 603)
    tint = noise(4.6, 4, 161)
    pore = noise(528, 4, -212)
    ramp = node("ValToRGB", -608, 640)
    link(patina, ramp.inputs[0])

    def scaled(v):
        return (*(c * v for c in rgb), 1)

    for e, t, v in zip(
        ramp.color_ramp.elements, (0.235, 0.824), (0.39 if loss else 0.63, 1.28 if loss else 1.23)
    ):
        e.position = t
        e.color = scaled(v)
    if loss:
        loss = min(0.101, loss * 1.07 + 0.002)
        for t, color in [
            (0.674 - loss, scaled(0.72)),
            (0.693 - loss, (0.091, 0.055, 0.038, 1)),
            (0.724 - loss, (0.54, 0.424, 0.334, 1)),
            (0.762 - loss, (0.338, 0.245, 0.16, 1)),
        ]:
            ramp.color_ramp.elements.new(t).color = color
    fade = node("MapRange", -614, 202)
    link(tint, fade.inputs[0])
    for i, v in enumerate((0.265, 0.717, 0.48 if loss else 0.78, 1.43 if loss else 1.22), 1):
        fade.inputs[i].default_value = v
    mix = node("MixRGB", -291, 488)
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1
    link(ramp.outputs[0], mix.inputs[1])
    link(fade.outputs[0], mix.inputs[2])
    # A broken top coat, fine specks of gesso remain in areas of dark paint.
    stipple = node("MapRange", -590, -535)
    link(pore, stipple.inputs[0])
    for i, v in enumerate((0.306, 0.681, 0.70 if loss else 0.894, 1.22 if loss else 1.06), 1):
        stipple.inputs[i].default_value = v
    dust = node("MixRGB", -65, 501)
    dust.blend_type = "MULTIPLY"
    dust.inputs[0].default_value = 1
    link(mix.outputs[0], dust.inputs[1])
    link(stipple.outputs[0], dust.inputs[2])
    link(dust.outputs[0], bs.inputs["Base Color"])
    grain = None
    for tex, distance, strength, x in [
        (pore, 0.00081, 0.40 if loss else 0.16, -547),
        (patina, 0.00262, 0.34 if loss else 0.13, -290),
    ]:
        bump = node("Bump", x, -145)
        bump.inputs["Distance"].default_value = distance
        bump.inputs["Strength"].default_value = strength
        link(tex, bump.inputs["Height"])
        if grain is not None:
            link(grain, bump.inputs["Normal"])
        grain = bump.outputs[0]
    link(grain, bs.inputs["Normal"])
    return m


flesh = pigment("粉面", (0.584, 0.372, 0.324), 0)
powder = pigment("粉底 · 浅赭", (0.434, 0.311, 0.217), 0)
lining = pigment("米白 · 里衣", (0.521, 0.434, 0.379), 0.046)
edge = pigment("象牙色 · 帛", (0.627, 0.523, 0.434), 0.045)
brow = pigment("黛色", (0.066, 0.026, 0.018), 0)
ink = pigment("墨线", (0.012, 0.007, 0.006), 0, rough=0.48)
iris = pigment("瞳仁", (0.027, 0.011, 0.006), 0, rough=0.32)
eye = pigment("眼白", (0.822, 0.737, 0.614), 0, rough=0.39)
rouge = pigment("淡绛 · 唇", (0.195, 0.025, 0.046), 0)
hair = pigment("褪墨 · 鬓发", (0.267, 0.205, 0.181), 0.035)
silver = pigment("发丝 · 粉化", (0.434, 0.368, 0.312), 0.028)
cinnabar = pigment("朱砂", (0.203, 0.042, 0.043), 0.066)
wine = pigment("绛", (0.196, 0.021, 0.031), 0.036)
rose = pigment("胭脂", (0.426, 0.031, 0.064), 0.037)
jade = pigment("石绿", (0.055, 0.125, 0.077), 0.068)
azurite = pigment("石青", (0.016, 0.108, 0.112), 0.044)
forest = pigment("衣褶 · 深绿", (0.045, 0.091, 0.065), 0.039)
patina = pigment("地仗 · 褐", (0.108, 0.044, 0.032), 0.069)
ochre = pigment("裙地 · 土红", (0.224, 0.093, 0.056), 0.049)
bronze = pigment("赭金", (0.241, 0.111, 0.056), 0.076, 0.19)
gilt = pigment("残金", (0.434, 0.238, 0.095), 0.069, 0.43, 0.58)
plinth = pigment("座 · 岩绿", (0.058, 0.094, 0.082), 0.078)
clay = pigment("旧泥", (0.172, 0.117, 0.075), 0.032)


def sample(points, k):
    k = max(0, min(len(points) - 1, k))
    i = min(int(k), len(points) - 2)
    v = k - i
    a, b, c, d = points[max(i - 1, 0)], points[i], points[i + 1], points[min(i + 2, len(points) - 1)]
    return tuple(
        y + 0.5 * v * ((z - x) + v * (2 * x - 5 * y + 4 * z - w + v * (3 * (y - z) + w - x)))
        for x, y, z, w in zip(a, b, c, d)
    )


def spline(points, n=5):
    return [sample(points, i / n) for i in range((len(points) - 1) * n + 1)]


def section(table, t):
    i = 0
    while i + 2 < len(table) and t > table[i + 1][0]:
        i += 1
    return sample(table, i + (t - table[i][0]) / (table[i + 1][0] - table[i][0]))[1:]


def circle(n):
    return [tau * i / n for i in range(n)]


class Sculpture:
    """Batch the surfaces and tapered ridges of one iconographic feature."""

    def __init__(self):
        self.v, self.f, self.m, self.slots = [], [], [], {}

    def face(self, points, mat):
        self.f.append(points)
        self.m.append(self.slots.setdefault(mat, len(self.slots)))

    def loft(self, rows, m, closed=True, caps=True, flip=True):
        n, start = len(rows[0]), len(self.v)
        for row in rows:
            self.v.extend(xyz(*p) for p in row)
        end = len(self.v) - n
        for i, j in enumerate(range(start, end, n)):
            for k in range(n if closed else n - 1):
                a, b = j + k, j + (k + 1) % n
                self.face(
                    (a, a + n, b + n, b) if flip else (a, b, b + n, a + n), m(i, k) if callable(m) else m
                )
        if caps:
            for j, rev in ((start, not flip), (end, flip)):
                ids = tuple(range(j, j + n))
                self.face(ids[::-1] if rev else ids, m(0, 0) if callable(m) else m)

    def orb(self, m, x, f, t, rx, rf, rt, n=28, slant=0):
        rows = []
        for a in (-1.569 + 3.138 * i / 18 for i in range(19)):
            rows.append(
                [
                    (x + rx * cos(a) * sin(v) + slant * sin(a), f + rf * cos(a) * cos(v), t + rt * sin(a))
                    for v in circle(n)
                ]
            )
        self.loft(rows, m)

    def cord(self, m, points, n=4, sides=10, ratio=1):
        curve = spline(points, n)
        rows = []
        u = None
        for i, (x, f, t, r) in enumerate(curve):
            a, b = curve[max(0, i - 1)], curve[min(i + 1, len(curve) - 1)]
            axis = (Vector(b[:3]) - Vector(a[:3])).normalized()
            if u is None:
                u = axis.orthogonal().normalized()
            u = (u - u.dot(axis) * axis).normalized()
            v = axis.cross(u)
            rows.append(
                [
                    Vector((x, f, t)) + max(0.012, r) * (cos(t0) * u + sin(t0) * v * ratio)
                    for t0 in circle(sides)
                ]
            )
        self.loft(rows, m, flip=False)

    def emit(self, name):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for m in self.slots:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.m)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.f))
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        return ob


copper = pigment("冠带 · 乌金", (0.135, 0.089, 0.054), 0.05, 0.19)
dark = pigment("重赭 · 衣缘", (0.063, 0.045, 0.033), 0.044)
leaf = pigment("浅绿", (0.128, 0.253, 0.174), 0.056)
moss = pigment("青灰", (0.101, 0.146, 0.112), 0.042)
ivory = pigment("粉白", (0.74, 0.659, 0.527), 0.016)
flax = pigment("银白", (0.561, 0.544, 0.454), 0.023, 0.15)
shadow = pigment("褶内", (0.035, 0.021, 0.019), 0.016)
maroon = pigment("胭脂 · 袍", (0.239, 0.027, 0.046), 0.059)
dust = pigment("灰金 · 细线", (0.27, 0.181, 0.105), 0.039, 0.11)
pale = pigment("彩绘 · 眉", (0.296, 0.181, 0.129), 0)
lid = pigment("眼缘", (0.369, 0.181, 0.147), 0)
lip = pigment("唇线", (0.137, 0.012, 0.019), 0)
lip_inner = pigment("口腔", (0.026, 0.005, 0.008), 0)
teeth = pigment("牙", (0.627, 0.579, 0.465), 0)


def bell(x, w):
    return exp(-((x / w) ** 2))


def volume(p, m, profile, n=80, steps=6, fold=None):
    """Each section specifies time down the silhouette, lateral and forward offsets, radii."""
    rows = []
    for t, x, f, w, d in spline(profile, steps):
        row = []
        for a in circle(n):
            r = fold(a, t) if fold else 0
            row.append((x + (w + r) * sin(a), f + (d + r) * cos(a), t))
        rows.append(row)
    p.loft(rows, m)


def surface(p, rows, m, thick=0):
    """Open cloth panel with a folded-under edge and separately coloured lining."""
    p.loft(rows, m, False, False)
    if not thick:
        return
    back = [[(x, f - thick, t) for x, f, t in row] for row in rows]
    p.loft(back, m, False, False, False)
    for i in (0, -1):
        p.loft([rows[i], back[i]], dark, False, False, i == 0)
        p.loft([[r[i], b[i]] for r, b in zip(rows, back)], dark, False, False, i != 0)


def stripe(p, path, colors, widths, thick=2, roll=1.7, n=6):
    """A painted trim, described by its two 3D edges at each station."""
    steps = [0]
    for w in widths:
        steps.append(steps[-1] + w)
    assert len(colors) == len(widths)
    rows = []
    for x, f, t, u, v, h in spline(path, n):
        row = []
        for k in range(len(widths)):
            for i in range(3):
                a = (steps[k] + widths[k] * i / 3) / steps[-1]
                row.append(
                    (x * (1 - a) + u * a, f * (1 - a) + v * a + roll * sin(pi * a), t * (1 - a) + h * a)
                )
        rows.append(row + [(u, v, h)])
    surface(p, rows, lambda i, j: colors[j // 3], thick)
    return rows


def tie(p, x, f, t, s=1):
    for k in [-1, 1]:

        def q(u, v, h, r):
            return (x + k * u * s, f + v * s, t + h * s, r * s)

        p.cord(
            copper,
            [
                q(0, 0, 0, 7),
                q(11, 1, -6, 7.6),
                q(20, -4, -7, 6),
                q(21, -2, 4, 6.7),
                q(13, 1, 5, 5),
                q(0, 2, 0, 3.4),
            ],
        )
        p.cord(
            dust,
            [
                q(0, 6, 0, 1),
                q(12, 7, -7, 1.7),
                q(21, 1, -7, 1),
                q(21, 4, 4, 1),
                q(11, 7, 6, 1),
                q(0, 6, 0, 1.4),
            ],
        )
    p.orb(gilt, x, f + 4 * s, t, 7 * s, 7 * s, 9 * s)
    p.cord(
        jade,
        [
            (x - 2 * s, f + 10 * s, t - 8 * s, 1.6 * s),
            (x + 2 * s, f + 11 * s, t, 2 * s),
            (x, f + 10 * s, t + 7 * s, 1.4 * s),
        ],
    )


def rock(p, m, cx, f, t, w, d, h):
    rows = []
    for z, r in [(0, 0.86), (0.06, 0.942), (0.19, 1), (0.61, 1.02), (0.92, 0.97), (1, 0.918)]:
        row = []
        for a in circle(144):
            k = r * (
                1
                + 0.034 * sin(7 * a)
                + 0.038 * sin(3 * a + 0.4)
                + 0.026 * sin(11 * a + 2 * z)
                + 0.01 * cos(23 * a - z)
            )

            def edge(b):
                return (1 if b >= 0 else -1) * abs(b) ** 0.667

            row.append(
                (
                    cx + k * w * edge(sin(a)),
                    f + d * k * edge(cos(a)),
                    t + h * z + (1 - z) * (3 * sin(3 * a) + 4 * cos(7 * a) + 1.7 * cos(21 * a)),
                )
            )
        rows.append(row)
    p.loft(rows, m)


# A continuous face cut through horizontal sections, including nose, jowls and chin.
HEAD = [
    (96, 1, 2, 0),
    (101, 19, 29, -4),
    (114, 33, 43, -4),
    (134, 38.2, 47, -2),
    (149, 39.6, 48.8, -1),
    (165, 39.8, 49.5, 0.8),
    (181, 38.6, 48, 2.4),
    (195, 36.8, 46, 4.4),
    (205, 34.7, 41, 8.4),
    (215, 30, 34.2, 14.8),
    (225, 22.6, 25.7, 23),
    (232, 13, 16, 29),
    (235.1, 2, 3, 35),
]


def shape(u, h):
    x = abs(u)

    def g(a, b, w, d):
        return bell(x - a, w) * bell(h - b, d)

    f = 2.6 * g(16, 151, 14, 5.7) - 4.72 * g(17.6, 162, 12.9, 7.6) + 2.88 * g(17.8, 163.7, 8.7, 4.6)
    f += 4.1 * g(22, 177, 11.5, 11.3) + 1.6 * g(27, 188, 11, 16)
    f += 8.93 * g(0, 174.5, 5.48, 16.11) + 9.7 * g(0, 183.31, 4.98, 4.73) + 5.83 * g(5.6, 184.45, 3.39, 3.65)
    f -= 2.74 * g(4.6, 186.36, 2.1, 1.07) + 1.19 * g(8.21, 181.59, 1.8, 4.64)
    f += 1.19 * g(1.72, 190.91, 1.13, 3.57) + 3.37 * g(0, 199.22, 12.74, 7.05) - 0.71 * g(8.7, 199.1, 2, 1.9)
    return f + 4.59 * g(0, 215.83, 14.1, 9.31) - 1.33 * g(0, 206.71, 7.91, 2.45)


def skin(u, h, offset=0):
    w, d, b = section(HEAD, h)
    return place(u, b + d * sqrt(max(0.001, 1 - (u / w) ** 2)) + shape(u, h) + offset, h)


def portrait():
    p = Sculpture()
    rows = []
    for j in range(273):
        h = 96 + 139.1 * j / 272
        w, d, b = section(HEAD, h)
        row = []
        for a in circle(268):
            u = w * sin(a)
            f = b + d * cos(a) + shape(u, h) * min(1, max(0, cos(a) * 3))
            row.append(place(u, f, h))
        rows.append(row)
    p.loft(rows, flesh)

    def trace(m, path, n=5):
        # Resample in the local surface chart before offsetting the thin painted strokes.
        p.cord(m, [(*skin(x, h, v), r) for x, h, v, r in spline(path, n)], 1, 10)

    for s in (-1, 1):
        p.orb(flesh, *place(38 * s, -0.3, 180), 5.81, 8.89, 17.71, 32, -s * 0.86)

        def ear(m, pts):
            p.cord(m, [(*place(x * s, f, h), r) for x, f, h, r in pts], 6)

        ear(
            flesh,
            [
                (36, 4, 173, 2),
                (39, 6, 165, 2.1),
                (43, 3, 165, 1.8),
                (44, 0, 170, 1.96),
                (43.1, 2, 181, 1.69),
                (40.7, 4, 192, 1.79),
                (38, 4, 199, 2.58),
                (36, 3, 196, 2.4),
            ],
        )
        ear(
            powder,
            [(39, 6.9, 169, 1.1), (41.5, 6.86, 174, 2.23), (40.8, 7.6, 181, 1.99), (40.1, 6.18, 188, 0.51)],
        )
        ear(
            flesh,
            [(40.2, 8.11, 173, 0.84), (39.8, 8.73, 177, 1.06), (41, 8.61, 180, 0.91), (40, 8.3, 184, 0.61)],
        )
        trace(
            pale,
            [
                (s * 2.15, 186.7, 0.03, 0.11),
                (s * 4, 186.28, 0.22, 0.71),
                (s * 5.71, 186.31, 0.12, 0.57),
                (s * 7.06, 186.88, 0.06, 0.06),
            ],
        )

        # Narrow tapered eyes under modelled lids. Paint stops on the curved eyeball.
        def lidpoint(a, b):
            x = s * (9.55 + 16.15 * a)
            r = sin(pi * a) ** 0.8
            mid = 164.33 - 2.68 * a - 0.13 * sin(2 * pi * a)
            h = mid + r * (-2.68 + 4.31 * b)
            v = 0.25 + 1.34 * r * sin(pi * b)
            return x, h, v

        p.loft(
            [[skin(*lidpoint(0.001 + 0.998 * i / 54, j / 16)) for i in range(55)] for j in range(17)],
            eye,
            False,
            False,
            s == 1,
        )
        for m, r, add in ((iris, 2.68, 0.06), (ink, 1.46, 0.15)):
            rows = []
            for i in range(25):
                a = 0.443 + r / 16.15 * cos(pi * (0.006 + 0.988 * i / 24))
                x, h, _ = lidpoint(a, 0.45)
                rad = r * sin(pi * (0.006 + 0.988 * i / 24))
                lo, hi = lidpoint(a, 0)[1], lidpoint(a, 1)[1]
                y = 162.316
                t0, t1 = max(lo, y - rad), min(hi, y + rad)
                if t1 - t0 < 0.008:
                    continue
                rows.append(
                    [
                        skin(
                            *lidpoint(a, (u - lo) / (hi - lo))[:2], lidpoint(a, (u - lo) / (hi - lo))[2] + add
                        )
                        for u in (t0 + j * (t1 - t0) / 14 for j in range(15))
                    ]
                )
            p.loft(rows, m, False, False, s == 1)
        for lower in (0, 1):
            arc = []
            rim = []
            base = []
            for j in range(23):
                a = 0.001 + 0.998 * j / 22
                x, h, v = lidpoint(a, lower)
                k = sin(pi * a) ** 0.48
                arc.append((x, h, 0.32, 0.11 + (0.31 if lower else 0.66) * k))
                rim.append((x, h + (0.56 if lower else -0.7) * k, 0.08, 0.27 + (0.62 if lower else 0.95) * k))
                base.append((x, h + (-1.71 * k if not lower else 1.74 * k), -0.17, 0.04 + 0.87 * k))
            trace(lid if lower else ink, arc, 2)
            trace(flesh, rim, 2)
            trace(flesh, base, 2)
        trace(
            lid,
            [
                (s * 10, 161.1, 0.07, 0.08),
                (s * 14.1, 158, 0.01, 0.17),
                (s * 19.5, 156.6, 0.03, 0.24),
                (s * 25, 158.3, 0.03, 0.05),
            ],
        )
        trace(
            pale,
            [
                (s * 5.4, 155, 0.06, 0.12),
                (s * 11, 150.4, 0.06, 0.39),
                (s * 17, 148, 0.02, 0.57),
                (s * 23, 147.7, 0.02, 0.43),
                (s * 30.7, 150.3, 0.03, 0.055),
            ],
        )

    # Recessed corners, a small dark interval and the surviving line of teeth.
    def mouth(u, v):
        arch = sqrt(max(0, 1 - u * u))
        return skin(
            u * 8.71, 198.3 - 0.51 * u * u + (v - 0.5) * 5.16 * arch, 0.144 + 0.61 * arch * sin(pi * v)
        )

    p.loft(
        [[mouth(0.999 * (i / 30 - 1), j / 12) for i in range(61)] for j in range(13)], lip_inner, False, False
    )
    for k in (-1, 1):
        for x, r, h in ((1.54, 1.68, 1.13), (4.38, 1.26, 0.99)):
            p.orb(teeth, *skin(k * x, 197.501, 0.96), r, 0.9, h, 20)
        trace(
            lip,
            [
                (k * 9.5, 197.75, 0.04, 0.31),
                (k * 8.38, 197.99, 0.167, 1.18),
                (k * 7.2, 200.31, 0.198, 0.509),
                (k * 5.5, 201.17, 0.08, 0.12),
            ],
        )
    trace(
        rouge,
        [
            (-9.21, 197.07, 0.21, 0.43),
            (-6.05, 195.84, 0.62, 1.26),
            (-2.75, 195.55, 0.62, 1.31),
            (0, 195.81, 0.71, 1.11),
            (3.12, 195.42, 0.71, 1.34),
            (6.8, 195.74, 0.18, 1.16),
            (9.23, 197.46, 0.13, 0.37),
        ],
    )
    trace(
        rouge,
        [
            (-8.61, 199.23, 0.21, 0.51),
            (-5.1, 201.01, 0.62, 1.47),
            (0.3, 200.93, 0.66, 1.36),
            (6.06, 200.92, 0.58, 1.22),
            (9.23, 198.38, 0.22, 0.31),
        ],
    )
    trace(lip, [(-7, 200.43, 1.65, 0.22), (0, 200.12, 1.89, 0.36), (7, 200.25, 1.35, 0.18)])
    # Small losses of ground and pigment near the cheek and nose.
    for x, h, scale in [
        (-26, 181, 1.05),
        (-22, 179, 0.66),
        (22, 188, 0.71),
        (5.91, 184, 0.42),
        (-8.9, 196, 0.38),
    ]:
        for j in range(8):
            u = x + scale * (1.16 * sin(j * 3.59) + 0.42 * cos(j))
            v = h + scale * (1.67 * cos(j * 1.92) + 0.83 * sin(j))
            p.orb(
                ivory if j % 4 else powder,
                *skin(u, v, 0.059),
                (0.21 + 0.17 * cos(j * 0.72)) * scale,
                0.109,
                0.32 * scale,
                8,
            )
    p.emit("面塑 · 眉眼与微启的唇")


def headdress():
    p = Sculpture()

    # The pale hair and the two crossing fronts below the metal ornaments.
    def link(m, pts, n=5, sides=12):
        p.cord(m, [(*place(x, f, t), r) for x, f, t, r in pts], n, sides)

    for s in [-1, 1]:
        link(
            flax,
            [
                (-s * 4, 43, 121 + s, 5.5),
                (s * 17, 41, 127, 6.2),
                (s * 29, 33, 133, 6.5),
                (s * 37, 18, 141, 6.4),
                (s * 38, -2, 153, 5.81),
                (s * 32, -22, 157, 4),
            ],
        )
        for i in range(11):
            h = i * 0.83 - 4
            link(
                ivory if i % 3 == 0 else silver,
                [
                    (-s * 3.91, 47.7, 121 + h + s, 0.35),
                    (s * 15, 47 - 0.12 * h * h, 126 + h, 0.53),
                    (s * 29, 38.8 - 0.17 * h * h, 132 + h, 0.55),
                    (s * 38, 23, 140 + h, 0.48),
                    (s * 42, 1, 150 + h, 0.22),
                ],
            )
        link(
            copper,
            [(s * 35.7, 22, 135, 3), (s * 39, 9, 125, 5), (s * 39.5, 0, 114, 3.4), (s * 38, -5, 100, 1.1)],
        )
        p.orb(dark, *place(s * 37.8, -9, 117), 4.06, 14.57, 20.41, 24, s * 0.87)
    rows = []
    for h, w, d, f in spline(
        [
            (70, 9, 14, -12),
            (76, 24, 24, -10),
            (92, 31, 31, -10),
            (111, 37, 42, -6),
            (120, 39, 45, -4),
            (133, 40, 45, -4),
            (143, 38, 41, -4),
        ]
    ):
        rows.append([place(w * sin(a), f + d * cos(a), h - 14.7 * max(0, cos(a)) ** 2) for a in circle(128)])
    p.loft(rows, lambda i, j: dark if i < 19 or i > 25 else copper)
    for i in (-1, 1):
        link(
            gilt,
            [
                (0, 42, 113 + 4 * i, 1.4),
                (19, 36.6, 116 + 4 * i, 1.3),
                (33, 24, 122 + 4 * i, 1.42),
                (39, 1, 128 + 4 * i, 1.2),
            ]
            if i == 1
            else [(0, 42, 115, 1.15), (-19, 36, 117, 1.1), (-33, 24, 123, 1.42), (-39, 1, 128, 1.07)],
        )
    # A curved, forward-turning crest with a rounded top roll.
    rows = []
    for h, w, d, f in spline(
        [
            (32, 27, 7, 22),
            (39, 29, 10, 21),
            (50, 28, 12, 15),
            (61, 25, 17, 3),
            (73, 24, 23, 1),
            (89, 26, 28, -3),
            (100, 28, 30, -6),
            (110, 28, 28, -4),
        ],
        8,
    ):
        rows.append([place(w * sin(a) - 1.4, d * cos(a) + f, h - 0.05 * w * sin(a)) for a in circle(96)])
    p.loft(rows, lambda i, j: moss if i < 24 else copper)
    link(
        copper,
        [
            (-30, 21, 36, 0.9),
            (-29, 22, 34, 4.65),
            (-17, 22, 33, 5.4),
            (0, 22, 32.5, 5.33),
            (19, 22, 31.6, 5.58),
            (26, 22, 31.6, 4.8),
            (28, 22, 33, 1.4),
        ],
    )
    for t, m in ((36.34, gilt), (38.11, dark), (39.7, cinnabar)):
        link(
            m,
            [
                (-29, 24, t + 1, 0.4),
                (-16, 27, t + 0.76, 0.97),
                (0, 28.1, t, 0.92),
                (16, 27, t - 0.72, 0.96),
                (26, 25, t - 1, 0.55),
            ],
        )
    for s in (-1, 1):
        for i in range(3):
            x = s * (21 + i * 5)
            h = 77 + i * 10
            link(
                copper,
                [
                    (x * 0.72, 21, h + 18, 4.5),
                    (x, 18, h + 14, 5),
                    (x, 12, h + 3, 4.4),
                    (x * 0.91, 11, h - 5, 0.5),
                ],
            )
            p.orb(gilt, *place(x, 22, h + 9), 2.21, 2.4, 2.52, 14)
        link(
            copper,
            [
                (s * 4, 32, 88, 3.7),
                (s * 14, 29, 88, 3.55),
                (s * 18, 27, 81, 3.4),
                (s * 21, 25, 71, 2.1),
                (s * 15, 25, 57, 0.44),
            ],
        )
        link(
            dust,
            [(s * 4, 35, 88, 1.1), (s * 16, 31, 85, 0.98), (s * 18, 30, 76, 0.8), (s * 16, 26, 61, 0.31)],
        )
    for j in range(-4, 5):
        a = j * 0.367
        sx = sin(a)
        link(
            bronze,
            [
                (sx * 3, 30, 82, 1.28),
                (sx * 8, 31, 81 - 7 * cos(a), 2.54),
                (sx * 14, 29, 79 - 12 * cos(a), 2.9),
                (sx * 16, 26, 77 - 17 * cos(a), 0.31),
            ],
        )
        link(
            gilt,
            [
                (sx * 4, 33, 81, 0.33),
                (sx * 9, 33, 80 - 8 * cos(a), 0.62),
                (sx * 14, 31, 79 - 12 * cos(a), 0.19),
            ],
        )
    p.orb(gilt, *place(0, 34.9, 82), 5.8, 5.2, 5.73)
    p.orb(copper, *place(0, 39.3, 107.6), 12.1, 5.23, 11.99)
    for i in range(12):
        a = i * tau / 12
        x, t = sin(a), cos(a)
        link(
            copper,
            [
                (x * 8, 40, 107.6 + t * 7, 3.49),
                (x * 14, 37, 107.6 + t * 12, 4.52),
                (x * 18, 33, 107.6 + t * 15, 1.3),
            ],
        )
        p.orb(gilt, *place(14 * x, 41, 107.6 + 12 * t), 1.61, 1.44, 1.74, 15)
    for r, m, v in ((10.88, dark, 1.6), (9.51, gilt, 1.17), (7.81, bronze, 1.07)):
        link(m, [(r * sin(a), 44.2, 107.6 + r * cos(a), v) for a in circle(32) + [tau]], 2, 8)
    p.orb(dust, *place(0, 44.7, 107.6), 7.94, 3.46, 7.49)
    p.emit("冠饰 · 折面、花钿与交叠浅带")


def sun_disk():
    """A shallow cockerel relief on a vermilion disk, cradled in green cloud scrolls."""
    p = Sculpture()
    red = pigment("日轮 · 朱髹", (0.303, 0.041, 0.069), 0.025)
    plumage = pigment("鸡羽 · 乌褐", (0.059, 0.038, 0.032), 0.024)
    ridge = pigment("羽脊 · 灰赭", (0.158, 0.101, 0.072), 0.028)
    pale = pigment("云头 · 粉绿", (0.227, 0.514, 0.324), 0.043)
    middle = pigment("云气 · 石绿", (0.073, 0.284, 0.167), 0.05)

    # The rounded lip blends into the face, just under the feather roots.
    sections = [
        (180.8, 1),
        (180.8, 31.4),
        (181, 33.25),
        (182.3, 34.7),
        (184.2, 35.1),
        (188.4, 35),
        (190.1, 34.55),
        (190.83, 33.5),
        (191, 31.4),
        (191.06, 24),
        (191.1, 10),
        (191.1, 1),
    ]
    p.loft([[(-111 + r * cos(a), f, 288 + r * sin(a)) for a in circle(112)] for f, r in sections], red)

    def relief(m, path, bed=190.87):
        # Each sweep intersects the bed. Width and projection vary independently.
        curve = spline(path, 5)
        rows = []
        for i, (x, y, w, h) in enumerate(curve):
            a, b = curve[max(0, i - 1)], curve[min(len(curve) - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = max(0.0001, sqrt(dx * dx + dy * dy))
            w = max(0.016, w)
            rows.append(
                [
                    (-111 + x - dy * w * sin(v) / d, bed + h * cos(v), 288 + y + dx * w * sin(v) / d)
                    for v in circle(16)
                ]
            )
        p.loft(rows, m, flip=False)

    # Legs and toes, in two slightly offset planes.
    for x, k in ((2, -1), (10, 1)):
        foot = x - 3.5
        relief(
            ridge,
            [
                (x, -1, 1.28, 1.58),
                (x + 0.64, 3.84, 0.86, 1.17),
                (x + 0.28, 5.05, 1.03, 1.28),
                (foot, 11.84, 0.55, 1.02),
                (foot - 0.23, 12.92, 0.68, 0.98),
            ],
        )
        for j in (-1, 1):
            relief(
                plumage,
                [
                    (foot, 12.48, 0.5, 0.9),
                    (foot - 1.48 + j, 12.83 + j * 0.5, 0.41, 0.77),
                    (foot - 4.64 + 1.32 * j, 13.57 + j * 0.78, 0.09, 0.44),
                ],
            )
        relief(
            plumage,
            [(foot, 12.6, 0.47, 0.81), (foot + 1.63, 12.48, 0.28, 0.65), (foot + 2.62, 13, 0.06, 0.33)],
        )
    # The tail rises from the rump before fanning down the right side of the disk.
    for i in range(6):
        x = 27.4 + 2.64 * sin(0.8 * i)
        y = -16.3 + i * 5.05
        relief(
            plumage if i % 2 else ridge,
            [
                (6, -6, 0.85, 1.18),
                (12.3, -11 + 0.78 * i, 2.03, 1.83),
                (18.4, -16.69 + 1.58 * i, 1.61, 1.64),
                (x - 3.5, -17.29 + 3.61 * i, 0.86, 1.07),
                (x, y, 0.14, 0.61),
            ],
        )
    # Round breast and short arched neck.
    relief(
        plumage,
        [
            (-18.3, -16.97, 1.17, 1.22),
            (-15.99, -17.23, 2.79, 2.54),
            (-12.13, -15.19, 2.28, 2.56),
            (-9.64, -11.45, 2.58, 2.88),
            (-8.27, -6.16, 3.58, 3.08),
            (-5.76, -3.93, 3.09, 2.94),
        ],
    )
    relief(
        plumage,
        [
            (-11, -6.5, 1.08, 1.33),
            (-8.16, -5.23, 5.12, 2.58),
            (-2.11, -5.06, 7.17, 3.32),
            (5.82, -4.81, 6.92, 3.18),
            (11.17, -5.88, 4.23, 2.58),
            (15.31, -9.55, 0.3, 1.26),
        ],
    )
    # Axial feathering on the folded wing.
    for i in range(4):
        y = -10.04 + 2.46 * i
        relief(
            ridge,
            [
                (-9.07 + 0.62 * i, y, 0.22, 0.71),
                (-5 + i, y + 0.89, 0.88, 1.63),
                (3.5 + i, y + 0.89, 1.01, 1.84),
                (10.8, y + 0.49, 0.74, 1.44),
                (15.78 - 1.26 * i, y - 0.73, 0.086, 0.63),
            ],
            192.96 - 0.17 * abs(i - 1),
        )
    relief(ridge, [(-23.21, -13.21, 0.09, 0.49), (-21.34, -16.39, 1.23, 1.41), (-17.25, -16.32, 1.04, 1.8)])
    p.orb(plumage, -128.51, 191.59, 271.18, 3.88, 2.29, 3.19)
    for i in range(4):
        p.orb(ridge, -130.08 + 1.37 * i, 191.46, 268.73 - 0.58 * sin(i), 1.15, 1.21, 1.15 + 0.27 * sin(i), 14)
    p.orb(ridge, -128.64, 193.66, 270.32, 1.05, 0.48, 1.01, 18)
    p.orb(ink, -128.93, 194, 270.33, 0.53, 0.25, 0.59, 16)
    p.emit("日轮 · 鸡纹浅浮雕")

    p = Sculpture()
    p.cord(
        middle,
        [
            (-147, 184, 313, 2.04),
            (-135, 185, 316, 6.33),
            (-118, 185, 310, 6.93),
            (-106, 185, 308, 6.81),
            (-88, 186, 313, 7.33),
            (-78, 184, 319, 5.51),
            (-67, 183, 328, 3.66),
            (-63, 181, 329, 1.26),
        ],
        sides=18,
    )
    for i, (x, y, r, hand) in enumerate(
        ((-145, 311, 5.73, -1), (-129, 309, 8.12, -1), (-107, 307, 6.63, 1), (-87, 311, 8.41, 1))
    ):
        p.orb(middle, x, 187.5, y, r, 7.59, r * 0.94)
        spiral, highlight = [], []
        for j in range(30):
            u = j / 29
            a = 0.5 * pi + u * 2.42 * pi
            d = r * (0.944 - 0.853 * u)
            f = 192.45 + 2.51 * u
            w = r * (0.329 - 0.196 * u)
            spiral.append((x + hand * d * cos(a), f, y + d * sin(a), w))
            highlight.append(
                (x + hand * (d + 0.21 * w) * cos(a), f + 0.882 * w, y + (d + 0.21 * w) * sin(a), w * 0.246)
            )
        p.cord(pale, spiral, n=2, sides=12)
        p.cord(lining, highlight, n=2, sides=7)
    p.cord(
        pale,
        [
            (-97, 191, 316, 2.02),
            (-88, 192, 317, 3.63),
            (-77, 189, 323, 2.77),
            (-68, 186, 329, 1.96),
            (-63, 182, 329, 0.24),
        ],
    )
    p.emit("日轮 · 层云")


# Horizontal stations of the torso, including the seated lap and the falling hem.
ROBE = [
    (229, 30, 31, 3),
    (242, 44, 43, 3),
    (268, 91, 64, 5),
    (288, 108, 73, 6),
    (322, 115, 81, 9),
    (362, 109, 82, 9),
    (404, 99, 78, 7),
    (448, 87, 78, 8),
    (487, 94, 88, 12),
    (540, 116, 105, 23),
    (589, 148, 139, 40),
    (632, 164, 153, 44),
    (695, 164, 149, 46),
    (748, 157, 143, 48),
    (809, 144, 144, 42),
    (844, 144, 136, 46),
]


def drape(a, t):
    w, d, c = section(ROBE, t)
    s = max(0, min(1, (t - 458) / 166))
    c += max(0, cos(a)) * (17 * bell(abs(a) - 0.56, 0.35) - 11 * bell(a, 0.42)) * s
    v = (1.78 + 4.39 * s) * (
        sin(9 * a + 0.011 * t) + 0.619 * sin(15 * a - 0.005 * t) + 0.22 * sin(27 * a + 0.027 * t)
    )
    return (5 + (w + v) * sin(a), c + (d + v) * cos(a), t)


def front(x, t, delta=0):
    w = section(ROBE, t)[0]
    a = asin(max(-0.999, min(0.999, (x - 5) / w)))
    for i in range(4):
        a = max(-1.54, min(1.54, a + (x - drape(a, t)[0]) / (w * max(0.3, cos(a)))))
    return x, drape(a, t)[1] + delta, t


def costume():
    p = Sculpture()
    volume(
        p,
        flesh,
        [
            (181, 5, 17, 21, 18),
            (204, 7, 15, 31, 34),
            (227, 9, 11, 32, 38),
            (247, 9, 14, 34, 42),
            (264, 9, 19, 32, 45),
            (282, 9, 17, 38, 45),
            (309, 7, 6, 37, 52),
        ],
    )
    for x in (-1, 1):
        p.cord(
            flesh,
            [
                (10 + x * 27, 32, 209, 4.3),
                (7 + x * 24, 42, 229, 4.7),
                (9 + x * 18, 53, 248, 5.13),
                (7 + x * 18, 55, 269, 4.3),
                (5 + x * 24, 49, 287, 0.74),
            ],
        )
    for y, w in ((239, 19), (251, 21), (266, 18)):
        p.cord(
            flesh,
            [
                (8 - w, 51, y - 4, 0.49),
                (8 - w * 0.51, 55, y, 1.06),
                (8, 56, y + 0.67, 1.23),
                (8 + w * 0.74, 53, y - 0.91, 1.19),
                (8 + w, 48, y - 4, 0.17),
            ],
        )
    p.emit("颈项")
    p = Sculpture()
    rows = []
    for i in range(152):
        t = 229 + (844 - 229) * i / 151
        row = []
        for a in circle(220):
            x, f, _ = drape(a, t)
            open_neck = max(0, 1 - (t - 229) / 82) ** 2
            f -= open_neck * 51 * max(0, cos(a)) ** 4
            h = t - max(0, (t - 715) / 129) ** 2 * (31 * (1 - cos(a) ** 6) + 18 * sin(a * 5))
            row.append((x, f, h))
        rows.append(row)

    def coat(i, j):
        t = 229 + (844 - 229) * i / 151
        a = min(j, 220 - j) * tau / 220
        if t < 448:
            if a > 0.665:
                return wine if t < 390 else dark
            if t < 326:
                return dark
            return lining
        if t < 483:
            return jade
        if t < 766:
            return jade if a > 0.96 else leaf
        if t < 769:
            return edge
        if t < 781:
            return cinnabar
        if t < 789:
            return dust
        if t < 838:
            return copper
        return dust

    p.loft(rows, coat)

    # Repeated fan-shaped motifs on the hem follow the underlying folds.
    def hem(a, t):
        x, f, _ = drape(a, t)
        return (
            x + 1.59 * sin(a),
            f + 1.59 * cos(a),
            t - ((t - 715) / 129) ** 2 * (31 * (1 - cos(a) ** 6) + 18 * sin(a * 5)),
        )

    for k in range(-7, 8):
        a = k * 0.234
        for j in range(14):
            u = pi * 0.097 + j * pi * 0.806 / 13
            p.cord(
                dust,
                [
                    (*hem(a + 0.1 * q * cos(u), 820 + 14 * q * sin(u)), 0.41 if q else 0.23)
                    for q in (-1, -0.4, 0, 0.4, 1)
                ],
                n=2,
                sides=6,
            )
    for i in range(-13, 14):
        a = i * 0.119
        p.cord(
            dust,
            [
                (*hem(a + da, h), r)
                for da, h, r in (
                    (-0.067, 806, 0.45),
                    (-0.052, 798, 0.65),
                    (0, 794, 0.81),
                    (0.052, 798, 0.63),
                    (0.067, 806, 0.38),
                )
            ],
            sides=7,
        )
    p.emit("衣身 · 膝褶和裙襕")
    p = Sculpture()
    # Each lapel curls around the neck and then turns out over the shoulder.
    stripe(
        p,
        [
            (-26, -8, 221, -19, 34, 231),
            (-39, 24, 248, -23, 62, 269),
            (-79, 52, 272, -14, 90, 301),
            (-64, 89, 310, 5, 102, 331),
            (-44, 102, 349, 29, 104, 364),
            (-21, 97, 379, 43, 86, 385),
        ],
        [dark, leaf, copper, dark, dust],
        [1, 4, 2, 23, 1],
        8,
        9,
    )
    stripe(
        p,
        [
            (29, 31, 222, 37, 3, 218),
            (30, 61, 269, 53, 28, 244),
            (17, 93, 313, 93, 58, 269),
            (1, 112, 348, 76, 86, 319),
            (-8, 112, 383, 51, 106, 354),
            (-14, 102, 415, 23, 107, 398),
        ],
        [dust, dark, copper, forest, gilt, leaf, dark],
        [1, 22, 5, 2, 1, 4, 1],
        9,
        11,
    )
    stripe(
        p,
        [
            (-72, 56, 384, -77, 54, 418),
            (-39, 86, 366, -43, 85, 402),
            (-11, 108, 347, -11, 107, 383),
            (14, 105, 332, 19, 104, 372),
            (40, 94, 329, 49, 92, 366),
        ],
        [copper, ivory, leaf, forest, edge, dark],
        [1, 5, 6, 1, 5, 1],
        4,
    )
    stripe(
        p,
        [
            (-81, 58, 392, -74, 65, 425),
            (-53, 87, 418, -53, 91, 453),
            (-18, 92, 435, -18, 99, 471),
            (11, 94, 439, 11, 97, 473),
            (56, 89, 426, 58, 86, 461),
            (86, 58, 396, 86, 61, 441),
        ],
        [shadow, copper, leaf, forest, dark],
        [1, 3, 12, 3, 1],
        7,
        3,
    )
    # Two falling triangular flaps, split at the waist.
    for s in [-1, 1]:
        path = []
        for left, right, t, tilt in [
            (12, 68, 452, 3),
            (24, 82, 506, -19),
            (37, 102, 571, -24),
            (57, 119, 639, -38),
            (68, 71, 665, -4),
        ]:
            path.append((*front(s * left, t, 16), *front(s * right, t + tilt, 15)))
        stripe(p, path, [dust, copper, dark, copper, dust], [1, 2, 20, 2, 1], 8, 15)
    p.emit("交领 · 右衽与腰封")


def streamers():
    p = Sculpture()
    tie(p, 0, 115, 448, 0.94)
    for s in (-1, 1):
        path = []
        for t, u, f, w in [
            (452, 9, 112, 5),
            (510, 16, 131, 7),
            (567, 20, 175, 7),
            (607, 17, 206, 7),
            (632, 7, 215, 6),
            (659, 20, 226, 7),
            (737, 31, 236, 7),
            (820, 38, 237, 8),
            (873 + 23 * s, 45, 248, 8),
        ]:
            x = u * s + 0.073 * (t - 451) - 3
            path.append((x - w, f, t, x + w, f - 2, t + s * 2))
        stripe(p, path, [dark, dust, lining if s < 0 else copper, dust, dark], [1, 1, 7, 1, 1], 12)
    tie(p, 9, 216, 634, 0.55)
    for i in range(-3, 4):
        p.cord(
            copper,
            [
                (17 + 3 * i, 172, 817, 4),
                (19 + i * 4, 213, 864, 5.11),
                (17 + 6 * i, 219, 926, 6.37),
                (12 + i * 9, 222, 949 - abs(i) * 4, 5.9),
            ],
            sides=12,
        )
        p.cord(
            dust,
            [
                (17 + 3 * i, 178, 818, 0.6),
                (19 + i * 4, 218, 864, 1.18),
                (17 + 6 * i, 225, 926, 1.1),
                (12 + i * 9, 227, 949 - abs(i) * 4, 0.71),
            ],
        )
    p.emit("绦结 · 双环与垂穗")


def sleeves():
    # The red sleeve is curved around the hidden raised forearm.
    p = Sculpture()
    p.cord(
        wine,
        [
            (-58, -4, 296, 42),
            (-88, 18, 322, 48),
            (-106, 39, 408, 44),
            (-116, 75, 455, 39),
            (-114, 125, 408, 36),
            (-111, 165, 336, 33),
        ],
        sides=52,
    )

    def ripples(a, t):
        return 5.73 * sin(6 * a + t * 0.01) + 2.3 * cos(10 * a - t * 0.013) + 1.2 * sin(17 * a)

    volume(
        p,
        forest,
        [
            (323, -116, 75, 9, 9),
            (361, -115, 73, 32, 52),
            (451, -122, 79, 38, 71),
            (555, -125, 93, 36, 81),
            (625, -156, 104, 26, 52),
            (683, -161, 91, 25, 53),
            (734, -169, 65, 21, 36),
            (788, -186, 45, 7, 4),
        ],
        120,
        9,
        ripples,
    )
    stripe(
        p,
        [
            (-138, 129, 373, -77, 92, 364),
            (-137, 147, 446, -71, 126, 432),
            (-131, 159, 514, -53, 130, 505),
            (-134, 172, 584, -61, 166, 558),
            (-168, 165, 630, -102, 184, 613),
            (-172, 153, 708, -125, 178, 688),
            (-163, 126, 781, -110, 183, 761),
            (-164, 117, 830, -118, 171, 805),
            (-154, 127, 859, -151, 129, 857),
        ],
        [dark, dust, copper, forest, leaf, dark, jade, dust],
        [1, 1, 4, 9, 5, 4, 9, 1],
        25,
        13,
    )
    # A deep, flaring mouth edged in blue-green. Light lining curls around the cut.
    rows = []
    for j in range(86):
        t = j / 85
        row = []
        for a in circle(124):
            sa, ca = sin(a), cos(a)
            k = 1 + 0.12 * cos(4 * a + 0.61 * t) + 0.064 * sin(7 * a - 0.4)
            x = -111 - 7.5 * sin(pi * t) + 23 * t**3 + k * (36 + 7 * t) * sa
            f = 181 - 21 * t + (35 + 12 * t) * ca * k
            h = 307 + 14 * (1 - ca) + t * (186 + 32 * sa - 70 * ca) + 7 * t * sin(3 * a)
            row.append((x, f, h))
        rows.append(row)
    for j in range(3):
        rows[j] = [
            (-111 + (x + 111) * (0.36 + 0.213 * j), 181 + (f - 181) * (0.36 + 0.213 * j), t)
            for x, f, t in rows[j]
        ]
    p.loft(
        rows, lambda i, k: maroon if i < 72 else (dust if i < 74 else jade if i < 82 else lining), caps=False
    )
    p.loft([rows[0], [(x, f, h + 9) for x, f, h in rows[0]]], maroon)
    low = rows[-1]
    p.loft(
        [
            low,
            [(x + (1 if x < -95 else -1) * 4, f - 4, h + 5) for x, f, h in low],
            [(x, f - 21, h + 12) for x, f, h in low],
            [(x, f - 36, h + 19) for x, f, h in low],
        ],
        dark,
        caps=False,
    )
    stripe(
        p,
        [
            (-127, 193, 419, -105, 186, 416),
            (-137, 182, 455, -83, 180, 468),
            (-126, 174, 492, -72, 165, 506),
            (-94, 175, 537, -65, 163, 541),
            (-69, 166, 565, -63, 161, 569),
        ],
        [forest, leaf, shadow, dark, dust],
        [1, 6, 13, 2, 1],
        18,
        7,
    )
    p.emit("右袖 · 承日的绛袖和翻口")
    p = Sculpture()
    # Folds from the far shoulder turn forward and fall beside the knees.
    p.cord(
        jade,
        [
            (62, -4, 288, 39),
            (91, 4, 325, 46),
            (106, 40, 390, 46),
            (89, 98, 438, 43),
            (59, 139, 394, 41),
            (38, 152, 365, 33),
        ],
        sides=54,
    )
    volume(
        p,
        lambda i, j: [forest, moss, jade, forest][int(j / 17) % 4],
        [
            (322, 103, 37, 23, 11),
            (341, 107, 47, 34, 47),
            (398, 105, 56, 39, 69),
            (474, 111, 67, 42, 78),
            (531, 119, 86, 37, 69),
            (612, 145, 88, 41, 68),
            (663, 172, 59, 44, 62),
            (720, 178, 43, 33, 57),
            (759, 170, 42, 13, 12),
        ],
        102,
        9,
        ripples,
    )
    for i in range(3):
        p.cord(
            dark if i != 1 else forest,
            [
                (43, 104, 367 + 9 * i, 4.68),
                (69, 96, 347 + 9 * i, 6.21),
                (104, 66, 318 + 12 * i, 10.19),
                (123, 24, 309 + 17 * i, 7.53),
                (109, -25, 337 + 15 * i, 3.66),
            ],
            sides=20,
        )
    # Undersleeve and doubled cuff.
    stripe(
        p,
        [
            (12, 143, 341, 65, 142, 348),
            (4, 166, 335, 59, 151, 372),
            (-8, 138, 408, 52, 155, 403),
            (6, 123, 408, 62, 161, 478),
            (21, 118, 462, 58, 179, 550),
            (19, 151, 519, 40, 179, 539),
        ],
        [copper, edge, dark, ivory, dust, dark],
        [2, 5, 3, 15, 2, 3],
        6,
        7,
    )
    stripe(
        p,
        [
            (14, 156, 337, 26, 159, 329),
            (15, 162, 346, 37, 169, 338),
            (3, 151, 381, 20, 167, 375),
            (-6, 139, 411, 8, 145, 403),
        ],
        [dark, dust, copper, bronze, dark],
        [1, 1, 6, 2, 1],
        6,
    )
    path = [
        (43, 168, 338, 107, 88, 345),
        (40, 183, 365, 136, 91, 372),
        (42, 188, 431, 149, 107, 444),
        (48, 197, 526, 153, 116, 519),
        (77, 222, 616, 181, 159, 605),
        (118, 226, 688, 201, 170, 685),
        (143, 211, 751, 213, 148, 730),
        (168, 176, 825, 205, 137, 795),
        (188, 169, 849, 191, 157, 845),
    ]
    # Subdivide the broad cloth along its fall to carry real rolling folds and painted borders.
    centers = spline(path, 11)
    cuts = [0, 0.027, 0.065, 0.327, 0.356, 0.439, 0.516, 0.561, 0.65, 0.789, 0.895, 0.965, 1]
    mats = [dark, dust, copper, dust, cinnabar, lining, forest, leaf, jade, forest, moss, dark]
    rows = []
    for i, (x, f, t, u, v, h) in enumerate(centers):
        row = []
        for j in range(101):
            q = j / 100
            w = sin(pi * q)
            fold = w * (17 + 15.2 * cos(q * 7.31 * pi + i * 0.014) + 5.8 * sin(13 * q * pi + 0.08 * i))
            row.append((x + (u - x) * q, f + (v - f) * q + fold * (1 - bell(i - 88, 9)), t + (h - t) * q))
        rows.append(row)
    surface(p, rows, lambda i, j: mats[sum(j + 0.5 >= v * 100 for v in cuts[1:-1])], 32)
    # Small spirals spaced on the dark brocade border.
    for j in range(4, 79, 4):
        for k in (12, 25):
            spiral = []
            for u in range(19):
                a = u * pi / 6
                r = 1 - 0.88 * u / 18
                track = [sample(line, k + 5 * cos(a) * r) for line in rows[j - 2 : j + 3]]
                x, f, h = sample(track, 2 + r * sin(a) * 1.65)
                spiral.append((x, f + 0.52, h, 0.61))
            p.cord(dust, spiral, n=1, sides=6)
    # Rolled cuff, cut obliquely around the emerging wrist.
    rows = []
    for k, (x, f, h, r) in enumerate(
        [
            (12, 145, 330, 17.81),
            (14.8, 145, 331, 21.3),
            (19, 145, 334, 22.7),
            (23, 144, 338, 25),
            (32, 142, 350, 30.8),
            (41, 132, 366, 33),
        ]
    ):
        rows.append([(x + 0.731 * r * sin(a), f + r * cos(a), h - 0.691 * r * sin(a)) for a in circle(88)])
    p.loft(rows, lambda i, j: [dark, dust, copper, ivory, dark][i], caps=False)
    p.emit("左袖 · 宽边与卷纹")


def gesture():
    p = Sculpture()
    # Bare arm, narrowing across the wrist before it emerges from the broad pale cuff.
    p.cord(
        flesh,
        [
            (50, 120, 372, 21),
            (33, 139, 351, 20),
            (19, 147, 336, 16.6),
            (-0.1, 140, 321, 13.5),
            (-5.6, 136, 304, 10.6),
            (-5.3, 136, 286, 10.4),
        ],
        sides=42,
    )
    volume(
        p,
        flesh,
        [
            (249, -4, 136, 5, 5),
            (258, -6, 137, 15, 8),
            (269, -6, 137, 16, 9),
            (281, -6.2, 137, 12.56, 9.8),
            (294, -5, 136, 10.4, 9.43),
            (302, -5.7, 136, 9.6, 9.1),
        ],
    )

    def digit(path, nail=None):
        p.cord(flesh, path, n=7, sides=18)
        if nail:
            x, f, h, rx, rt, slant = nail
            p.orb(pigment_nail, x, f, h, rx, 0.72, rt, 16, slant)

    pigment_nail = pigment("甲色", (0.612, 0.389, 0.313), 0.001)
    digit(
        [
            (-12, 138, 278, 6.91),
            (-22, 142, 271, 5.26),
            (-25, 144, 261, 4.11),
            (-28, 146, 252, 3.49),
            (-29, 146, 248, 2.01),
        ],
        (-28.4, 149.28, 252.6, 2.21, 3.38, 0.71),
    )
    digit(
        [
            (-7, 132, 264, 5.1),
            (-7, 119, 245, 4.73),
            (-10, 104, 234, 4.06),
            (-13, 86, 227, 3.8),
            (-16.6, 76, 221.8, 2.53),
            (-16.68, 72, 221.7, 0.87),
        ]
    )
    digit(
        [
            (-5, 143, 268, 5.28),
            (-1, 148, 256, 4.38),
            (-5.47, 151, 247.1, 4.4),
            (-15, 153.5, 244.1, 3.87),
            (-23.2, 153.2, 243.5, 3.02),
            (-25.15, 152.3, 243.5, 1.38),
        ],
        (-20.61, 156.32, 243.12, 3.33, 1.94, 0.45),
    )
    digit(
        [
            (1.5, 140, 267.38, 4.97),
            (3.1, 143, 253, 4.04),
            (-0.6, 141, 241.55, 3.82),
            (-4.54, 140, 234.85, 3.09),
            (-5.2, 139, 233.2, 1.1),
        ],
        (-3.5, 143, 236.7, 2.05, 2.81, 0.93),
    )
    digit(
        [
            (5.53, 133.71, 270, 4.2),
            (9.7, 136, 258.4, 3.6),
            (9.1, 134, 247.2, 3.17),
            (6.9, 132.2, 239, 2.91),
            (6.07, 131.24, 237.21, 1.27),
        ],
        (7.43, 135.4, 240.77, 1.82, 2.53, 0.52),
    )
    for i in range(3):
        p.cord(
            lid,
            [
                (-12, 145, 284 + i * 1.9, 0.11),
                (-6, 146.8, 285 + i * 1.9, 0.23),
                (1, 145, 284 + i * 1.88, 0.08),
            ],
        )
    p.emit("左手 · 指抵颏下")


def base():
    p = Sculpture()
    rock(p, plinth, 11, -62, 594, 155, 114, 337)
    for s in (-1, 1):
        x = 104 * s + 5
        volume(
            p,
            wine,
            [(703, x, 60, 37, 31), (782, x, 71, 43, 41), (850, x, 108, 48, 65), (890, x, 124, 42, 66)],
        )
        volume(
            p,
            dark,
            [(820, x, 93, 33, 52), (872, x, 139, 49, 86), (900, x, 137, 55, 89), (926, x, 136, 49, 83)],
        )
        p.orb(lining if s == 1 else copper, x, 188, 888, 49.1, 60, 31, 58, -5 * s)
        p.cord(
            leaf if s == 1 else dark,
            [
                (x - 42, 222, 897, 5.11),
                (x - 29, 230, 875, 7.29),
                (x - 3, 239, 869, 8.42),
                (x + 24, 230, 876, 7.12),
                (x + 41, 219, 904, 4.08),
            ],
            sides=18,
        )
        for i in range(4):
            p.cord(
                dust,
                [
                    (x - 21, 226, 872 + i * 3, 1),
                    (x, 241, 874 + i * 4, 1.59),
                    (x + 15, 240, 882 + i * 4, 1.26),
                    (x + 18, 235, 894 + i * 3, 0.71),
                ],
            )
    rock(p, plinth, 14, 53, 909, 227, 210, 91)
    rock(p, clay, 15, 53, 964, 225, 206, 35)
    p.emit("足履 · 岩座")


def photography():
    from shared.blender.exhibit import studio_world

    studio_world(scene, strength=0.97)
    # The curved sweep keeps the horizon out of the portrait.
    ground = bpy.data.materials.new("中性暖灰 · 无缝背景")
    ground.use_nodes = True
    ground.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (
        0.289,
        0.282,
        0.264,
        1,
    )
    sweep = Sculpture()
    sweep.loft(
        [
            [(r * sin(a) / UNIT, r * cos(a) / UNIT, 1000 + 0.002 / UNIT) for a in circle(176)]
            for r in (0.001, 1.44, 2.14)
        ],
        ground,
        True,
        False,
    )
    arc = [(2.14 + 1.29 * sin(a), 1.288 - 1.29 * cos(a)) for a in (j * pi / 64 for j in range(33))] + [
        (3.43, 9.1)
    ]
    sweep.loft(
        [
            [
                (r * sin(a) / UNIT, r * cos(a) / UNIT, 1000 - z / UNIT)
                for a in (0.0 + tau * i / 168 for i in range(169))
            ]
            for r, z in arc
        ],
        ground,
        False,
        False,
    )
    sweep.emit("展陈背景").hide_set(True)

    def lamp(name, loc, power, size, color):
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size, data.color = power, "DISK", size, color
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, -0.14, 0.92)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    lamp("柔光 · 侧窗", (-1.64, -1.76, 2.59), 105, 1.09, (1, 0.875, 0.768))
    lamp("柔光 · 反射", (1.83, -1.53, 1.7), 29, 1.6, (0.775, 0.882, 1))
    lamp("逆光 · 衣缘", (0.64, 0.91, 2.42), 84, 1.51, (1, 0.893, 0.716))

    lamp("柔光 · 前庭", (-0.15, -1.87, 0.634), 18, 1.12, (1, 0.91, 0.81))

    def camera(name, loc, aim, lens):
        data = bpy.data.cameras.new(name)
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        data.clip_start = max(0.018, (Vector(loc) - Vector(aim)).length - 1.63)
        data.lens, data.sensor_fit = lens, "VERTICAL"
        return ob

    main = camera("正面", (0, -8.21, 0.99), (0, -0.089, 0.817), 107)
    camera("侧望", (-3.12, -4.78, 1.411), (0, -0.08, 0.821), 72)
    camera("面相", (-0.49, -1.93, 1.494), (-0.039, -0.176, 1.342), 59)
    camera("日轮", (-0.385, -1.45, 1.248), (-0.16, -0.303, 1.182), 77)
    camera("衣缘", (1.98, -3.51, 1.44), (0.07, -0.19, 0.877), 58)
    camera("背面", (3.061, 3.28, 1.21), (0, -0.11, 0.79), 55)

    scene.camera = main
    configure_preview(scene, main, (0, -0.06, 0.82), distance=2.35, strength=1.27, rotation=1.13)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 14 if "--preview" in sys.argv else 56
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.sample_clamp_indirect = 3
    scene.cycles.adaptive_threshold = 0.028
    scene.render.resolution_x, scene.render.resolution_y = (
        (912, 1320) if "--preview" in sys.argv else (2070, 2990)
    )


def build():
    base()
    costume()
    streamers()
    sleeves()
    portrait()
    headdress()
    gesture()
    sun_disk()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
