"""亢金龙 · 晋城府城玉皇庙二十八宿殿。按现存彩塑拟写，以 -Y 为前方。"""

import sys
from math import cos, sin, pi, tau, sqrt, radians, exp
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

scene["exhibit_title"] = "府城玉皇庙 · 亢金龙"


UNIT = 0.00224
scene["source_note"] = "发尖至座底约 1.69 米供展示，背面按实物可见部分推想。"


def xyz(x, f, t):
    return ((x - 500) * UNIT, -f * UNIT, (780 - t) * UNIT)


def place(u, d, h):
    # The crown leans to the left in the frontal view, the gaze turns down.
    a = radians(-6.7)
    return (
        473 + 0.684 * (u * cos(a) + d * sin(a)) + 0.102 * (h - 163),
        39 + 0.692 * (d * cos(a) - u * sin(a)) - 0.068 * (h - 163),
        186 + 0.628 * (h - 163) - 0.093 * u + 0.058 * (d - 18),
    )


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


flesh = pigment("粉面", (0.575, 0.485, 0.365), 0)
powder = pigment("粉底 · 浅赭", (0.434, 0.311, 0.217), 0)
lining = pigment("米白 · 里衣", (0.521, 0.434, 0.379), 0.046)
edge = pigment("象牙色 · 帛", (0.627, 0.523, 0.434), 0.045)
brow = pigment("黛色", (0.066, 0.026, 0.018), 0)
ink = pigment("墨线", (0.012, 0.007, 0.006), 0, rough=0.48)
iris = pigment("瞳仁", (0.027, 0.011, 0.006), 0, rough=0.32)
eye = pigment("眼白", (0.822, 0.737, 0.614), 0, rough=0.39)
rouge = pigment("淡绛 · 唇", (0.266, 0.109, 0.061), 0)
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
    (96, 1, 2, -7),
    (101, 22, 33, -7),
    (114, 33, 44, -4),
    (134, 38.1, 47, -3),
    (149, 39.2, 48.8, -2),
    (165, 39.8, 49.1, 0),
    (181, 39.4, 48.3, 2.1),
    (195, 37.2, 47, 4.1),
    (205, 35.7, 44, 6.7),
    (215, 32.42, 38.1, 11.82),
    (225, 26.9, 29.7, 17.7),
    (232, 17, 18.5, 28),
    (235.1, 2, 3, 36),
]


def shape(u, h):
    x = abs(u)

    def g(a, b, w, d):
        return bell(x - a, w) * bell(h - b, d)

    f = (
        5.81 * g(15, 160.3 - 0.533 * x, 16, 6.17)
        - 5.67 * g(17.6, 163, 12.9, 7.6)
        + 3.34 * g(17.8, 164.7, 8.7, 4.6)
    )
    f += 5.1 * g(22, 177, 11.5, 11.3) + 1.6 * g(27, 188, 11, 16)
    f += (
        10.42 * g(0, 174.5, 5.48, 16.11)
        + 10.18 * g(0, 182.64, 6.45, 5.44)
        + 6.88 * g(5.96, 184.15, 3.73, 3.78)
    )
    f -= 2.74 * g(4.6, 186.36, 2.1, 1.07) + 1.19 * g(8.21, 181.59, 1.8, 4.64)
    f += 1.19 * g(1.72, 190.91, 1.13, 3.57) + 3.37 * g(0, 199.22, 12.74, 7.05) - 0.71 * g(8.7, 199.1, 2, 1.9)
    f += (
        2.76 * g(5.62, 156.8, 4.21, 5)
        - 1.67 * g(0, 152.4, 1, 6.7)
        - 1.94 * g(10.2 + 0.42 * (h - 187), 195, 1.54, 10.2)
    )
    return f + 3.73 * g(0, 215.83, 14.1, 9.31) - 1.33 * g(0, 206.71, 7.91, 2.45)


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
        p.cord(m, [(*skin(x, h, v), 0.686 * r) for x, h, v, r in spline(path, n)], 1, 10)

    for s in (-1, 1):
        p.orb(flesh, *place(38 * s, -0.3, 180), 4.17, 5.96, 11.89, 32, -s * 0.61)

        def ear(m, pts):
            p.cord(m, [(*place(x * s, f, h), r * 0.681) for x, f, h, r in pts], 6)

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
            mid = 166.64 - 7.33 * a + 0.44 * sin(pi * a)
            h = mid + r * (-3.25 + 6.21 * b)
            v = 0.25 + 1.34 * r * sin(pi * b)
            return x, h, v

        p.loft(
            [[skin(*lidpoint(0.001 + 0.998 * i / 54, j / 16)) for i in range(55)] for j in range(17)],
            eye,
            False,
            False,
            s == 1,
        )
        for m, r, add in ((iris, 3.9, 0.1), (ink, 2.04, 0.18)):
            rows = []
            for i in range(25):
                a = 0.446 - 0.143 * s + r / 16.15 * cos(pi * (0.006 + 0.988 * i / 24))
                x, h, _ = lidpoint(a, 0.45)
                rad = r * sin(pi * (0.006 + 0.988 * i / 24))
                lo, hi = lidpoint(a, 0)[1], lidpoint(a, 1)[1]
                y = 163.53 + s * 0.82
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
                (s * 10, 163.1, 0.07, 0.08),
                (s * 14.1, 159, 0.01, 0.27),
                (s * 19.5, 157, 0.03, 0.31),
                (s * 25, 156.3, 0.03, 0.08),
            ],
        )
        trace(
            flesh,
            [
                (s * 3, 159, 0.31, 0.14),
                (s * 8, 156.4, 0.08, 1.8),
                (s * 17, 151, 0.02, 2.14),
                (s * 23, 146, 0.02, 1.54),
                (s * 30.7, 144, 0.03, 0.055),
            ],
        )
        trace(
            pale,
            [
                (s * 4.1, 159, 0.28, 0.3),
                (s * 11, 155.3, 1.65, 0.91),
                (s * 17, 151.14, 2.04, 0.82),
                (s * 23, 146.17, 1.53, 0.74),
                (s * 31.4, 143, 0.28, 0.12),
            ],
        )
        trace(
            powder,
            [
                (s * 7, 183, 0.17, 0.09),
                (s * 10.42, 187, 0.21, 0.49),
                (s * 12.2, 192, 0.18, 0.34),
                (s * 13, 197, 0.06, 0.04),
            ],
        )
        # The broad rings hang from the earlobes and curl back behind them.
        x, f, t = place(s * 38, 1.5, 198)
        p.cord(
            copper,
            [
                (x + s * (2.1 + 4.89 * sin(a)), f + 3.94 * sin(a), t + 9.62 - 11.35 * cos(a), 0.617)
                for a in circle(48) + [tau]
            ],
            2,
            9,
        )
        p.orb(gilt, x + s * 1.58, f, t - 0.62, 1.81, 1.97, 2.12, 14)

    # Recessed corners, a small dark interval and the surviving line of teeth.
    def mouth(u, v):
        arch = sqrt(max(0, 1 - u * u))
        return skin(
            u * 10.02, 198.3 + 1.75 * u * u + (v - 0.5) * 6.17 * arch, 0.144 + 0.61 * arch * sin(pi * v)
        )

    p.loft(
        [[mouth(0.999 * (i / 30 - 1), j / 12) for i in range(61)] for j in range(13)], lip_inner, False, False
    )
    for k in (-1, 1):
        for x, r, h in ((1.74, 1.18, 1.185), (4.72, 0.89, 1.13), (7.17, 0.72, 0.97)):
            p.orb(teeth, *skin(k * x, 198.18 + 0.018 * x * x, 1.24), r, 0.71, h, 20)
        trace(
            lip_inner,
            [(k * 9.5, 200.75, 0.14, 0.38), (k * 8.38, 199.21, 0.267, 1.33), (k * 6.5, 201.16, 0.198, 0.13)],
        )
    trace(
        rouge,
        [
            (-10.03, 199.77, 0.22, 0.38),
            (-5.72, 196.7, 0.4, 1.05),
            (-2.7, 195.7, 0.61, 1.03),
            (0.1, 196.13, 0.7, 0.99),
            (3.63, 195.71, 0.51, 1.14),
            (7.22, 197.3, 0.67, 0.82),
            (9.6, 199.77, 0.11, 0.2),
        ],
    )
    trace(
        powder,
        [
            (-9.23, 201.1, 0.18, 0.18),
            (-5.4, 201.51, 0.62, 1.7),
            (-0.6, 201.88, 0.82, 1.63),
            (4.96, 201.31, 0.51, 1.54),
            (9.23, 201.09, 0.09, 0.22),
        ],
    )
    trace(rouge, [(-7, 201.08, 1.51, 0.26), (0, 201.02, 2.17, 0.48), (7, 200.94, 1.17, 0.25)])
    # Small losses of ground and pigment near the cheek and nose.
    for x, h, scale in [
        (10, 182, 2.23),
        (11.39, 186.48, 2.57),
        (12.94, 191.2, 1.48),
        (-22, 176, 1.45),
        (19, 157, 1.13),
        (-19, 181, 1.16),
        (2.92, 199, 0.96),
    ]:
        for j in range(8):
            u = x + scale * (1.16 * sin(j * 3.59) + 0.42 * cos(j))
            v = h + scale * (1.67 * cos(j * 1.92) + 0.83 * sin(j))
            p.orb(
                clay if j % 3 else powder,
                *skin(u, v, 0.059),
                (0.37 + 0.17 * cos(j * 0.72)) * scale,
                0.13,
                0.37 * scale,
                8,
            )
    p.emit("面塑 · 眉眼与微启的唇")


def hair_locks():
    p = Sculpture()
    lead = pigment("发髻 · 铅灰", (0.041, 0.033, 0.026), 0.043)
    ashen = pigment("发绺 · 灰白", (0.227, 0.208, 0.161), 0.047)
    warm = pigment("绺间 · 褐墨", (0.071, 0.058, 0.045), 0.036)
    pale_tip = pigment("发梢 · 残粉", (0.381, 0.336, 0.261), 0.04)
    # A shaped hairline falls at the middle of the brow and descends behind both ears.
    rows = []
    stations = [
        (189, 469, 29, 24, 24),
        (171, 466, 30, 35.47, 41),
        (152, 464, 28, 37.54, 42.84),
        (133, 462, 22, 34.71, 36.13),
        (116, 460, 16, 28, 27),
        (98, 454, 15, 19, 18),
        (82, 449, 14, 6, 8),
        (79, 448, 14, 0.5, 0.5),
    ]
    for i, (h, x, f, w, d) in enumerate(spline(stations, 10)):
        row = []
        for a in circle(152):
            b = cos(a)
            u = sin(a)
            lower = 191 - 39 * max(0, b) ** 1.51 + 7.61 * bell(u, 0.197) * max(0, b) - 4.48 * u
            v = max(0, 1 - i / 42)
            t = h + v * (lower - 192)
            q = 1.03 * sin(43 * a + t * 0.056) + 0.42 * sin(71 * a)
            row.append((x + u * (w + 0.69 * q), f + b * (d + q), t))
        rows.append(row)
    p.loft(rows, lambda i, j: warm if j % 5 < 2 else lead, flip=False)

    # The parted locks rise in unequal, curving groups. Grooves follow each twist.
    def lock(m, path, phase, k=8):
        curve = [
            (
                x + (0.68 * sin(t * 0.183 + phase) + 0.27 * cos(t * 0.421 + phase)),
                f,
                t,
                r * (0.66 + 0.34 * max(0, min(1, (t - 76) / 54))),
            )
            for x, f, t, r in spline(path, 6)
        ]
        rows = []
        n = k * 6
        for j, (x, f, t, r) in enumerate(curve):
            p0, p1 = curve[max(0, j - 1)], curve[min(j + 1, len(curve) - 1)]
            u = Vector((p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])).normalized()
            a = u.cross(Vector((0, 1, 0))).normalized()
            b = u.cross(a)
            row = []
            for ang in circle(n):
                q = ang + 0.2 * sin(j * 0.093 + phase)
                rr = max(0.07, r) * (
                    1 + 0.149 * cos(ang * k) + 0.054 * cos(2 * ang * k) + 0.06 * sin(3 * ang + phase)
                )
                row.append(Vector((x, f, t)) + rr * (cos(q) * a + 0.917 * sin(q) * b))
            rows.append(row)
        p.loft(rows, lambda i, j: m if j % 6 in (0, 1, 4, 5) else lead, flip=False)
        for idx in (0, 1, 2, 3, 4, 5, 6, 7):
            j = 6 * idx % n
            pts = [(*row[j], min(0.398, 0.09 * abs(curve[i][3]))) for i, row in enumerate(rows)]
            p.cord(pale_tip if (idx + int(phase)) % 3 == 1 else ashen, pts, 1, 6)

    locks = [
        [(454, 3, 167, 14), (439, -7, 146, 16), (432, -7, 109, 11), (427, -6, 83, 5), (423, -1, 75, 0.43)],
        [(469, -2, 160, 23), (462, -8, 120, 17), (467, -14, 87, 12), (470, -10, 65, 5), (471, -8, 45, 0.91)],
        [(487, 4, 162, 13), (490, -1, 139, 11), (486, -3, 117, 9), (478, 0, 93, 1.21)],
        [(437, 25, 182, 6), (433, 34, 164, 8), (429, 36, 141, 6), (426, 37, 122, 1.14)],
        [(450, 31, 167, 13), (437, 44, 137, 11), (441, 41, 106, 7), (435, 43, 77, 4), (424, 46, 55, 0.56)],
        [
            (458, 48, 155, 11),
            (454, 45, 131, 14),
            (447, 41, 91, 9),
            (445, 41, 61, 5),
            (433, 42, 42, 3.24),
            (428, 44, 27, 0.33),
        ],
        [(468, 43, 157, 10), (473, 35, 126, 9.4), (464, 33, 95, 7.3), (459, 37, 67, 0.82)],
        [(486, 37, 163, 9), (493, 33, 147, 10), (492, 30, 127, 7.1), (481, 28, 100, 1.52)],
        [(498, 29, 183, 4.66), (499, 41, 158, 5.12), (496, 46, 137, 3.29), (492, 45, 121, 0.84)],
        [(452, 59, 154, 4), (442, 56, 145, 8.5), (438, 59, 124, 8), (436, 62, 94, 4.2), (430, 62, 80, 0.52)],
        [
            (466, 64, 155, 4),
            (453, 63, 140, 8.7),
            (451, 62, 121, 7.83),
            (443, 56, 105, 4.2),
            (439, 60, 86, 0.73),
        ],
        [
            (466, 62, 155, 2.14),
            (469, 63, 145, 6.42),
            (479, 59, 127, 7.73),
            (479, 61, 105, 4.94),
            (475, 61, 94, 0.52),
        ],
        [
            (462, 60, 148, 5.35),
            (464, 60, 136, 6.73),
            (463, 58, 113, 4.67),
            (457, 56, 95, 2.84),
            (455, 59, 77, 0.55),
        ],
    ]
    locks.extend(
        [
            [
                (440, 35, 166, 5.3),
                (435, 44, 149, 5.4),
                (429, 48, 126, 3.6),
                (423, 49, 102, 2.32),
                (425, 51, 93, 0.6),
            ],
            [
                (474, 39, 147, 5.8),
                (470, 48, 116, 6.9),
                (466, 49, 94, 3.1),
                (464, 49, 81, 1.83),
                (464, 48, 72, 0.65),
            ],
            [
                (466, 49, 161, 5.4),
                (457, 58, 125, 5.2),
                (449, 59, 89, 4.1),
                (443, 62, 69, 1.83),
                (444, 61, 60, 0.47),
            ],
            [
                (448, 34, 171, 4.7),
                (440, 40, 157, 6.3),
                (435, 39, 138, 4.8),
                (427, 36, 121, 2.4),
                (423, 35, 114, 0.39),
            ],
        ]
    )
    for i, path in enumerate(locks):
        lock((warm, warm, lead)[i % 3], path, i)
    for s in [-1, 1]:
        for j in range(12):
            x = 465 + s * (3 + 0.96 * j)
            h = 156 - 2.1 * sin(j * 0.32) - 1.61 * s
            m = (ashen, lead, pale_tip, warm)[j % 4]
            p.cord(
                m,
                [
                    (x, 66, h, 0.61),
                    (x + s * 9, 65, h - 5, 1.11),
                    (x + s * 17, 55, h - 9 + j * 0.86, 1.27),
                    (x + s * (18 + j * 0.26), 48, h - 18 + j * 0.8, 0.68),
                    (x + s * 16, 34, h - 28, 0.23),
                ],
                sides=7,
            )
        for j in range(11):
            p.cord(
                (lead, ashen, warm, pale_tip)[j % 4],
                [
                    (466 + s * 26, 51, 165 + j * 1.42 - 3 * s, 0.55),
                    (466 + s * 31.9, 44, 159 + j * 1.51 - 3 * s, 0.97),
                    (466 + s * 34, 31, 145 + j * 1.5 - 4 * s, 0.86),
                    (466 + s * 31, 27, 135 + j * 0.91, 0.17),
                ],
                sides=7,
            )
    for j in range(-4, 5):
        p.cord(
            ashen if j % 2 else warm,
            [
                (464 + j, 65, 157, 0.67),
                (462 + 1.47 * j, 67, 148, 1.29),
                (462 + 1.65 * j, 68.1, 136, 1.44),
                (465 + 1.28 * j, 64, 119, 0.94),
                (462 + j, 61, 102, 0.19),
            ],
            sides=9,
        )
    p.emit("冲发 · 分绺与刻纹")


def dragon():
    """臂下盘龙。四趾前爪举起，颈项折回，鬣毛从颊后翻出。"""
    p = Sculpture()
    pale = pigment("盘龙 · 银灰", (0.356, 0.317, 0.266), 0.074)
    smoke = pigment("盘龙 · 腹白", (0.463, 0.413, 0.324), 0.063)
    umber = pigment("盘龙 · 鳞缝", (0.132, 0.079, 0.045), 0.046)
    rind = pigment("盘龙 · 苍绿", (0.137, 0.241, 0.183), 0.081)
    horn = pigment("盘龙 · 磨损角质", (0.503, 0.365, 0.249), 0.077)
    sienna = pigment("盘龙 · 褪朱", (0.388, 0.118, 0.066), 0.074)
    bone = pigment("盘龙 · 牙白", (0.669, 0.570, 0.435), 0.047)

    # Parallel-transport frame along the neck, belly and the return behind the arm.
    axis = spline(
        [
            (361, 209, 493, 14),
            (369, 192, 470, 16),
            (388, 168, 457, 18),
            (415, 145, 463, 18.5),
            (423, 133, 480, 20),
            (412, 134, 507, 22),
            (389, 149, 531, 25),
            (352, 163, 540, 28),
            (316, 149, 525, 27),
            (298, 115, 501, 24),
            (298, 77, 483, 22),
            (322, 47, 483, 20),
            (365, 36, 504, 18),
            (390, 36, 549, 17),
            (382, 44, 588, 13),
            (362, 63, 606, 8),
            (349, 71, 619, 2),
        ],
        12,
    )
    table = []
    length = 0
    radial = Vector((0, 1, 0))
    for i, pt in enumerate(axis):
        a = Vector(axis[max(0, i - 1)][:3])
        b = Vector(axis[min(i + 1, len(axis) - 1)][:3])
        t = (b - a).normalized()
        radial = (radial - t * t.dot(radial)).normalized()
        length += (Vector(pt[:3]) - a).length
        table.append((length, *pt, *radial, *t.cross(radial)))

    def surface(frame, a, d):
        x, f, t, r, u, v, w, i, j, k = frame
        s = (r + d) * cos(a)
        q = (r + d) * sin(a)
        return (x + s * u + q * i, f + s * v + q * j, t + s * w + q * k)

    p.loft([[surface(row[1:], a, 0) for a in circle(56)] for row in table], umber, flip=False)

    # Round-ended staggered lamellae. Each is sunk into the darker clay at the root.
    def station(dist):
        lo, hi = 0, len(table) - 1
        while hi - lo > 1:
            mid = (hi + lo) // 2
            if table[mid][0] > dist:
                hi = mid
            else:
                lo = mid
        return sample(table, lo + (dist - table[lo][0]) / (table[hi][0] - table[lo][0]))[1:]

    s = 15
    row = 0
    while s < length - 16:
        base = station(s)
        spacing = 3.5 + 0.215 * base[3]
        for j in range(18):
            a = (j + 0.5 * (row % 2)) * tau / 18 + 0.014 * sin(row * 1.7 + j)
            levels = []
            for v, w, z in (
                (-0.86, 0.41, -0.49),
                (-0.56, 0.84, 0.51),
                (-0.20, 1, 1.41),
                (0.23, 0.95, 1.90),
                (0.61, 0.68, 2.04),
                (0.82, 0.32, 1.83),
                (0.91, 0.057, 1.38),
                (0.92, 0.05, -0.48),
            ):
                frame = station(s + v * spacing)
                curved = []
                for k in range(-4, 5):
                    u = k / 4
                    d = z * (0.53 + 0.47 * (1 - u * u)) - 0.68 * u**8
                    curved.append(surface(frame, a + 0.186 * u * w, d))
                levels.append(curved)
            mat = smoke if cos(a + 0.045 * row) < -0.47 else pale
            if (row * 7 + j * 13) % 17 == 1:
                mat = silver
            p.loft(levels, mat, False, False, flip=False)
        s += spacing
        row += 1
    p.emit("盘龙 · 回身与交叠鳞甲")

    # Wrist and four separated digits. The visible high points are the claws, not horns.
    p = Sculpture()

    def cord(m, *path, ratio=1):
        p.cord(m, path, n=4, sides=12, ratio=ratio)

    cord(
        pale,
        (317, 83, 492, 10),
        (328, 106, 471, 15),
        (328, 122, 450, 12),
        (323, 139, 419, 10),
        (322, 144, 406, 14),
        (321, 145, 396, 17),
        (320, 146, 387, 13),
        (319, 147, 384, 6),
        ratio=0.88,
    )
    for i in range(6):
        t = 417 + i * 6.2
        f = 139 - i * 2.6
        x = 323 + 0.92 * i
        cord(
            smoke,
            (x - 9, f + 4, t - 3, 1),
            (x - 5, f + 9, t, 1.53),
            (x + 1, f + 10, t + 1, 1.73),
            (x + 10, f + 4, t - 3, 0.65),
        )
    digits = [
        [(315, 143, 398, 7.2), (305, 146, 398, 5.5), (298, 151, 402, 5.6), (292, 156, 401, 4.3)],
        [(317, 143, 391, 8), (307, 145, 382, 5.9), (301, 145, 377, 5.8), (295, 150, 371, 4.1)],
        [(326, 146, 390, 7.9), (331, 148, 381, 5.7), (333, 152, 374, 5.1), (337, 155, 366, 4.3)],
        [(330, 143, 394, 7.6), (341, 146, 396, 5.7), (350, 149, 395, 5.0), (358, 153, 390, 4.2)],
    ]
    hooks = [
        [(283, 163, 399, 2.4), (276, 172, 392, 0.4)],
        [(290, 156, 364, 2.6), (287, 165, 354, 0.42)],
        [(340, 160, 357, 2.2), (342, 170, 349, 0.4)],
        [(362, 159, 385, 2.2), (364, 169, 377, 0.37)],
    ]
    for finger, hook in zip(digits, hooks):
        cord(pale, *finger)
        for i, (x, f, t, r) in enumerate(finger[1:]):
            p.orb(horn if i == 2 else pale, x, f, t, r * 1.11, r * 1.03, r * 1.09, n=13)
        x, f, t, r = finger[-1]
        cord(bone, (x, f + 1, t, r * 0.84), *hook)
        x, f, t, r = finger[1]
        cord(smoke, (320, 156, 399, 1.1), (x, f + 0.8 * r, t, 1.45), (*finger[2][:3], 0.41))

    # A second, lowered limb disappears against the cloud support.
    cord(
        pale,
        (332, 147, 533, 15),
        (329, 145, 562, 17),
        (316, 142, 581, 14),
        (304, 136, 594, 11),
        (318, 131, 604, 10.4),
        (341, 130, 608, 10),
        (360, 132, 620, 14),
        (370, 137, 637, 18),
        (374, 140, 651, 16),
        (374, 140, 660, 8),
    )
    for i in range(7):
        x, f, t = (329 - i * 3.63, 145 - i * 1.25, 564 + i * 4.8)
        cord(
            silver,
            (x - 10, f + 7, t - 5, 1),
            (x - 6, f + 12, t - 1, 1.54),
            (x, f + 13, t + 2, 1.25),
            (x + 9, f + 9, t + 2, 0.84),
        )
    for i in range(4):
        x = 357 + i * 11
        t = [664, 672, 673, 663][i]
        dx = (i - 1.5) * 5
        cord(
            pale,
            (367 + i * 4, 137, 639, 7),
            (x, 143, 649, 6.7),
            (x + 0.47 * dx, 147, t - 5, 5.1),
            (x + dx, 151, t, 4.0),
        )
        cord(horn, (x + dx, 151, t, 3.4), (x + dx, 156, t + 4, 2.1), (x + dx - 2, 163, t + 6, 0.5))
    cord(pale, (363, 136, 636, 6.7), (348, 140, 635, 6), (337, 143, 641, 4.5))
    cord(horn, (337, 143, 641, 3.8), (332, 148, 645, 2.1), (331, 154, 650, 0.3))

    # Turned-back fin, laid in two unequal tongues over the upper shank.
    def plume(m, path, width, accent):
        # Flat, swept leaves with a central fold in the sliver of surviving paint.
        rows = []
        crest = []
        curve = spline(path, 4)
        for j, (x, f, t, r) in enumerate(curve):
            a, b = curve[max(j - 1, 0)], curve[min(j + 1, len(curve) - 1)]
            dx, dt = b[0] - a[0], b[2] - a[2]
            norm = sqrt(dx * dx + dt * dt) or 1
            ww = max(0.12, width * r)
            rows.append(
                [
                    (
                        x - dt * ww * sin(theta) / norm,
                        f + 0.41 * ww * cos(theta),
                        t + dx * ww * sin(theta) / norm,
                    )
                    for theta in circle(14)
                ]
            )
            crest.append((x, f + 0.38 * ww, t, max(0.12, 0.138 * ww)))
        p.loft(rows, m, flip=False)
        p.cord(accent, crest, n=1, sides=7)

    plume(
        sienna,
        [
            (344, 148, 588, 0.04),
            (344, 156, 579, 0.67),
            (329, 168, 566, 0.93),
            (303, 170, 547, 0.89),
            (281, 160, 525, 0.66),
            (272, 147, 504, 0.03),
        ],
        8.4,
        horn,
    )
    plume(
        sienna,
        [(333, 159, 570, 0.6), (320, 171, 549, 0.63), (313, 177, 534, 0.49), (301, 168, 528, 0.04)],
        6.5,
        horn,
    )
    plume(
        horn,
        [(290, 164, 535, 0.42), (280, 159, 523, 0.41), (279, 152, 511, 0.18), (276, 145, 503, 0.03)],
        5.5,
        pale,
    )
    plume(ochre, [(319, 134, 412, 0.82), (310, 142, 426, 0.94), (295, 146, 436, 0.06)], 5.8, bronze)
    p.emit("盘龙 · 扬爪与鳍")

    p = Sculpture()

    # Local longitudinal stations in the tilted skull. Positive u runs from poll to snout,
    # positive v towards the visible cheek. The upper and lower jaws leave a real gape.
    def head(u, v, h):
        return (
            361 - 0.888 * u + 0.391 * v - 0.228 * h,
            210 + 0.381 * u + 0.92 * v + 0.098 * h,
            494 - 0.248 * u + 0.968 * h,
        )

    def ridge(m, *pts, ratio=1):
        cord(m, *[(*head(u, v, h), r) for u, v, h, r in pts], ratio=ratio)

    def muzzle(m, sections):
        rows = []
        for u, h, w, d in spline(sections, 4):
            rows.append([head(u, w * sin(a), h + d * cos(a)) for a in circle(28)])
        p.loft(rows, m, flip=False)

    muzzle(
        horn,
        [
            (-24, 2, 5, 7),
            (-18, 1, 14, 13),
            (-6, -2, 19, 15),
            (4, -3, 18, 14),
            (14, -4, 13, 10),
            (22, -7, 11, 6.8),
            (30, -7, 11.3, 6.3),
            (38, -10, 13.2, 7.8),
            (44, -10, 10, 6.4),
            (46, -9, 4, 4.4),
        ],
    )
    muzzle(umber, [(8, 2, 11, 3.8), (14, 4, 10, 5.6), (23, 6, 8, 5.4), (32, 6, 7.5, 5.3), (39, 6, 6, 4.7)])
    muzzle(
        pale,
        [
            (1, 7, 12, 4),
            (12, 12, 12, 4.7),
            (25, 15.4, 10, 4.6),
            (35, 15.8, 9, 4.3),
            (41, 12.5, 6.3, 3.6),
            (43, 11, 3.5, 2.6),
        ],
    )
    ridge(sienna, (13, 10, 6, 2.3), (24, 8.8, 9.8, 2.6), (32, 7.8, 9.8, 2.4), (40, 4.8, 7, 0.9))
    for side in (-1, 1):

        def relief(mat, *pts, ratio=1):
            ridge(mat, *[(u, v * side, h, r) for u, v, h, r in pts], ratio=ratio)

        def bump(mat, u, v, h, w, d, height):
            p.orb(mat, *head(u, v * side, h), w, d, height, n=18)

        # Brow shelves, round eyes in dark sockets, swept-back lashes.
        bump(umber, 4, 15, -6.6, 7.9, 5.18, 6)
        bump(horn, 5, 16.8, -6.7, 5.7, 4.7, 5.1)
        bump(brow, 7.3, 20.8, -6.5, 2.83, 1.78, 2.95)
        bump(ink, 7.8, 21.9, -6.6, 1.72, 1.07, 2.12)
        relief(
            ochre,
            (13, 12, -8, 2.1),
            (8, 16, -12, 3.5),
            (3, 17, -14, 3.4),
            (-5, 17, -14.4, 2.1),
            (-12, 16.1, -17, 0.5),
        )
        relief(horn, (12, 16, -7, 1.4), (7, 18, -11.7, 2), (0, 19, -12.5, 1.85), (-7, 18.1, -13, 0.5))
        relief(umber, (11, 15, -5, 0.63), (4, 19, -1, 1.08), (-2, 19, -1.4, 0.9), (-10, 17, -7, 0.31))
        relief(pale, (11, 15, -5, 0.78), (4, 19, 0.3, 1.35), (-4, 19, 0.2, 1.5), (-11, 15, -5, 0.48))

        # Nose, folded lips and a few uneven teeth.
        bump(ochre, 38, 7, -14.4, 7.25, 6.37, 6.31)
        bump(umber, 40.5, 11.4, -16.2, 3.38, 2.2, 2.87)
        relief(horn, (35, 12, -15, 0.78), (38, 13, -18.6, 1.38), (42, 11, -19, 1.15), (45, 8, -15, 0.87))
        relief(
            ochre,
            (3, 17, 7, 1.4),
            (14, 13, 3.6, 1.62),
            (23, 11, -1, 1.8),
            (34, 11.6, -2.6, 1.5),
            (42, 8, -3.7, 0.92),
        )
        relief(horn, (3, 16, 8, 1.47), (15, 12, 11.7, 1.93), (29, 10.1, 13, 1.8), (40, 7, 10.7, 1.12))
        for u in (17, 22, 27, 32, 38):
            v = 10.4 - 0.089 * (u - 17)
            h = 2.12 - 0.19 * (u - 17)
            relief(
                bone,
                (u, v, h - 2.75, 1.88),
                (u - 0.21, v + 0.32, h + 0.6, 1.43),
                (u - 1.8, v - 0.02, h + (7 if u in (17, 38) else 3.84), 0.18),
            )
        for u in (19, 24, 29, 35):
            relief(bone, (u, 9, 13.2, 1.49), (u + 0.63, 9.3, 11, 1.09), (u + 0.4, 9.64, 8.8, 0.17))
        # Short, worn tines, ear and cheek whiskers seen against the coils.
        relief(
            horn,
            (-5, 9, -12, 4.32),
            (-11, 10, -19, 4.13),
            (-23, 11, -21.6, 3.38),
            (-36, 12, -25, 2.76),
            (-45, 14, -24, 1.96),
            (-52, 14, -27, 0.68),
        )
        relief(horn, (-25, 11, -22, 2.98), (-29, 10, -28.7, 2.05), (-38, 9, -30, 0.45))
        relief(
            ochre,
            (-6, 12, -9, 4.73),
            (-14, 19, -8, 5.68),
            (-22, 22, -13, 3.32),
            (-24, 24, -19, 0.72),
            ratio=0.62,
        )
        relief(umber, (-12, 21, -8, 1.47), (-17, 22, -9, 1.5), (-21, 24, -14, 0.42))
        relief(
            pale,
            (34, 11, -8, 2.81),
            (29, 14, -2, 2.52),
            (24, 17, 5, 2.17),
            (12, 20, 10, 1.82),
            (2, 22, 11.8, 1.66),
            (-7, 23, 17, 1.17),
            (-16, 20, 16, 0.43),
        )
        relief(smoke, (10, 11, 12, 3.71), (5, 14, 16, 3.27), (-5, 16, 19, 2.89), (-13, 18, 17, 0.23))
        for k in range(3):
            relief(
                ochre,
                (-5 - k * 4, 16, 4, 2.49),
                (-11 - k * 4, 19, 6, 3.28),
                (-9 - k * 4, 21, 10 + k, 2.72),
                (-5 - k * 4, 21, 9 + k, 1.65),
                (-6 - k * 4, 20.6, 6.5 + k, 0.5),
            )
    ridge(horn, (3, 0, -16, 2.42), (11, 0, -13, 3.51), (21, 0, -14.5, 2.72), (31, 0, -15, 1.42))
    plume(
        rind,
        [
            (370, 211, 505, 0.62),
            (389, 214, 506, 0.89),
            (408, 208, 494, 0.8),
            (410, 201, 479, 0.48),
            (419, 190, 469, 0.06),
        ],
        6.73,
        smoke,
    )
    plume(
        rind,
        [
            (375, 210, 511, 0.73),
            (391, 214, 515, 1.07),
            (419, 206, 504, 0.97),
            (435, 192, 488, 0.7),
            (445, 176, 476, 0.04),
        ],
        7.83,
        smoke,
    )
    plume(
        rind,
        [(372, 205, 518, 0.53), (394, 208, 523, 0.71), (416, 205, 515, 0.81), (429, 195, 514, 0.02)],
        5.36,
        smoke,
    )
    plume(
        rind,
        [(353, 191, 500, 0.67), (331, 193, 511, 0.64), (309, 185, 509, 0.58), (291, 169, 500, 0.04)],
        5.71,
        pale,
    )
    p.emit("盘龙 · 角吻与翻鬣")


coral = pigment("绛帔 · 朱地", (0.372, 0.100, 0.065), 0.051, 0.1, 0.59)
oxide = pigment("绛帔 · 旧朱", (0.255, 0.064, 0.041), 0.065)
brick = pigment("衣褶 · 暗朱", (0.161, 0.045, 0.028), 0.038)
umber = pigment("赭褐", (0.161, 0.088, 0.047), 0.054)
dun = pigment("纱衣 · 缯黄", (0.309, 0.185, 0.104), 0.06)
trim = pigment("裙缘 · 褪金", (0.378, 0.241, 0.14), 0.07, 0.182, 0.658)
gray = pigment("裙裾 · 灰白", (0.434, 0.378, 0.294), 0.065)
smalt = pigment("裙边 · 松绿", (0.055, 0.204, 0.132), 0.054)
aqua = pigment("云头 · 霁绿", (0.122, 0.306, 0.227), 0.061)


def gown():
    p = Sculpture()
    volume(
        p,
        flesh,
        [
            (197, 475, 37, 17, 19),
            (213, 477, 34, 22, 23),
            (232, 478, 33, 21.62, 24.54),
            (249, 478, 32, 23.22, 26.3),
            (265, 479, 28, 26, 29),
        ],
    )
    for j in range(3):
        p.cord(
            flesh,
            [
                (454, 40, 228 + j * 5, 0.27),
                (464, 54, 233 + j * 5, 1.52),
                (483, 57, 234 + j * 5, 1.29),
                (496, 49, 230 + j * 5, 1.27),
                (498, 41, 225 + j * 5, 0.34),
            ],
        )
    p.emit("颈项")
    p = Sculpture()

    def folds(a, t):
        return 2.7 * sin(8 * a + t * 0.01) + 1.32 * sin(17 * a - t * 0.034) + 0.71 * cos(21 * a + t * 0.009)

    body = [
        (238, 479, 2, 32, 30),
        (252, 480, 3, 63, 47),
        (278, 476, 6, 78, 67),
        (309, 472, 9, 84, 69),
        (353, 471, 14, 84, 66),
        (395, 474, 17, 86, 69),
        (424, 492, 17, 97, 84),
        (461, 515, 7, 119, 82),
        (511, 538, 4, 121, 86),
        (547, 551, 3, 114, 91),
        (568, 555, 1, 89, 66),
    ]
    volume(p, lambda i, j: (forest if j < 30 or j > 132 else umber) if i < 48 else umber, body, 164, 8, folds)
    # Underfold at the neck and the return below the scalloped brim.
    p.cord(
        copper,
        [
            (447, 48, 249, 7),
            (460, 71, 264, 8.42),
            (477, 69, 262, 7.2),
            (495, 63, 247, 5.91),
            (506, 34, 234, 4.83),
        ],
        sides=24,
    )
    # Two projecting knees, backing for the skirt panels.
    volume(
        p,
        umber,
        [
            (437, 584, -5, 39, 51),
            (472, 608, 6, 71, 85),
            (519, 631, 4, 78, 109),
            (581, 636, 9, 77, 101),
            (636, 631, 16, 68, 83),
            (668, 625, 16, 52, 65),
            (687, 619, 15, 19, 23),
        ],
        124,
        10,
        folds,
    )
    volume(
        p,
        gray,
        [
            (473, 503, 82, 39, 36),
            (511, 497, 88, 56, 62),
            (559, 501, 87, 66, 68),
            (625, 514, 91, 66, 61),
            (684, 520, 94, 59, 47),
            (704, 520, 90, 39, 33),
        ],
        124,
        10,
        lambda a, t: 5.17 * cos(17 * a + t * 0.017) + 1.59 * sin(27 * a + t * 0.013),
    )
    p.emit("衣身 · 膝部与衬裙")
    p = Sculpture()
    stripe(
        p,
        [
            (405, 65, 289, 411, 66, 276),
            (411, 73, 316, 422, 80, 306),
            (420, 82, 332, 441, 105, 319),
            (441, 94, 336, 451, 108, 325),
        ],
        [shadow, bronze, dark, brick, dust],
        [1, 5, 8, 3, 1],
        11,
        5,
    )
    # The raised throat band and the patterned bib are separate layers.
    stripe(
        p,
        [
            (415, 29, 279, 437, 54, 260),
            (428, 69, 301, 450, 74, 267),
            (453, 89, 316, 466, 81, 271),
            (477, 89, 308, 487, 77, 259),
            (508, 66, 278, 503, 48, 237),
            (516, 33, 262, 501, 19, 222),
        ],
        [brick, gilt, dun, bronze, dark],
        [1, 1, 10, 2, 1],
        6,
        4,
    )
    stripe(
        p,
        [
            (450, 31, 225, 443, 26, 235),
            (452, 50, 243, 443, 62, 254),
            (462, 58, 250, 452, 78, 264),
            (477, 61, 250, 467, 84, 266),
            (492, 56, 241, 489, 76, 259),
            (500, 39, 226, 505, 51, 238),
            (494, 12, 214, 504, 18, 223),
        ],
        [dark, dust, copper, bronze, gilt, dark],
        [1, 2, 4, 2, 1, 1],
        5,
        6,
    )
    stripe(
        p,
        [
            (379, -3, 347, 404, 55, 355),
            (386, 25, 309, 409, 76, 324),
            (416, 44, 273, 423, 71, 280),
            (449, 25, 242, 446, 49, 257),
        ],
        [dark, dust, copper, gilt, forest, bronze],
        [1, 1, 4, 1, 6, 1],
        7,
        6,
    )
    stripe(
        p,
        [
            (502, 2, 225, 530, 3, 241),
            (510, 40, 239, 546, 34, 255),
            (496, 69, 279, 533, 65, 294),
            (471, 93, 311, 504, 93, 317),
            (448, 104, 319, 467, 106, 338),
        ],
        [dark, dust, copper, bronze, trim, shadow, copper, gilt, dark],
        [1, 1, 6, 2, 2, 2, 4, 1, 1],
        7,
        5,
    )
    # A thin curling cord crosses into free space on the observer's left.
    for x, f, h, s in ((432, 80, 265, -1), (514, 63, 249, 1)):
        pts = []
        for j in range(32):
            a = j * pi / 13
            r = 13.84 - 0.28 * j
            pts.append((x + s * r * cos(a), f + j * 0.272, h + r * 0.76 * sin(a), 2.47))
        p.cord(bronze, pts, n=2)
        p.cord(dust, [(u, v + 2.15, z, 0.51) for u, v, z, _ in pts], 2, 7)
        p.orb(brick, x - 6 * s, f + 2, h - 8, 4.89, 5.11, 4.91)
    cord = [
        (435, 78, 260, 3.6),
        (420, 77, 276, 3.4),
        (400, 69, 284, 3.57),
        (390, 62, 275, 3.42),
        (383, 61, 260, 3.89),
        (368, 56, 253, 2.89),
        (352, 61, 244, 3.13),
        (342, 64, 237, 4.11),
        (331, 65, 241, 2.74),
        (321, 66, 244, 0.56),
    ]
    p.cord(brick, cord, sides=16)
    p.cord(trim, [(x, f + r * 0.85, t - 0.34 * r, 0.24 * r) for x, f, t, r in cord], sides=8)
    p.emit("领饰 · 卷扣与风带")


def front_skirt():
    p = Sculpture()
    # Carved hem stiffened by embroidered bands, narrowing at the ankle.
    for k in range(2):
        path = (
            [
                (437, 123, 512, 524, 156, 499),
                (449, 137, 568, 551, 177, 524),
                (462, 141, 642, 550, 168, 611),
                (471, 133, 691, 546, 139, 667),
                (489, 120, 697, 531, 121, 686),
            ]
            if not k
            else [
                (590, 136, 495, 667, 112, 514),
                (589, 154, 541, 687, 117, 559),
                (602, 143, 593, 701, 99, 609),
                (614, 131, 647, 691, 81, 657),
                (626, 118, 672, 662, 99, 664),
            ]
        )
        rows = []
        for i, (x, f, t, u, v, h) in enumerate(spline(path, 14)):
            row = []
            for j in range(91):
                q = j / 90
                bow = sin(pi * q)
                d = bow * (18 + 4 * sin(q * tau * 3 + i * 0.044) + 2.4 * cos(q * tau * 8 + 0.02 * i))
                row.append(
                    (
                        x + (u - x) * q,
                        f + (v - f) * q + d,
                        t + (h - t) * q + 3.46 * sin(4 * pi * q + i * 0.03),
                    )
                )
            rows.append(row)

        def colors(i, j):
            if i >= 48:
                return gray
            if j < 3 or j >= 87:
                return trim
            if j < 9 or j >= 81:
                return copper
            if j < 12 or j >= 78:
                return trim
            return umber if i in (44, 45, 46, 47) else dun

        surface(p, rows, colors, 13)

        # Undulating raised scrolls follow the actual folds, including the narrow hem.
        def motif(u, v, w):
            x, f, t = sample([sample(line, u) for line in rows], v)
            return x, f + 0.59, t, w

        for j in (21, 47, 69):
            p.cord(trim, [motif(j + 3.61 * sin(i * 0.72), 9 + i, 0.75) for i in range(38)], 2, 6)
            for h in (13, 22, 31, 40):
                for s in (-1, 1):
                    path = []
                    for k1 in range(17):
                        a = k1 * pi / 8
                        q = 1 - 0.82 * k1 / 17
                        path.append(
                            motif(j + s * (6.96 - 6.62 * q * cos(a)), h + 3.29 * q * sin(a), 0.37 + 0.85 * q)
                        )
                    p.cord(trim, path, 1, 7)
    # The underskirt curls out below the two stiff borders.
    for x, f in [(493, 134), (637, 107)]:
        for j in range(-4, 5):
            u = x + j * 7.4
            t = 692 - abs(j) * 1.1 if x < 500 else 672 - abs(j) * 1.9
            p.cord(
                gray if j % 2 else lining,
                [
                    (u, f - 21, t - 40, 6.8),
                    (u, f, t - 12, 6.11),
                    (u + 1, f + 2.44, t, 5.9),
                    (u + 3, f - 4, t + 4.76, 4.21),
                ],
                sides=9,
            )
    # Pale folds on the dragon side.
    for i in range(7):
        x = 408 + i * 6
        p.cord(
            gray if i % 2 else lining,
            [
                (451, 123, 513, 5.06),
                (421 + 0.65 * i * 5, 122, 554, 5.25),
                (x, 118, 592, 6.21),
                (x + 11, 104, 610 + i * 4, 5.8),
                (x + 14, 98, 613 + i * 4, 0.89),
            ],
            sides=12,
        )
    stripe(
        p,
        [
            (532, 18, 380, 558, -12, 421),
            (569, 92, 407, 581, 47, 459),
            (617, 132, 451, 624, 113, 499),
            (661, 141, 486, 678, 97, 536),
            (692, 103, 521, 707, 71, 567),
            (709, 65, 567, 728, 32, 599),
            (707, 28, 610, 717, 17, 617),
        ],
        [dust, copper, dun, umber, dust, bronze, trim],
        [1, 2, 12, 5, 1, 5, 1],
        12,
        12,
    )
    p.emit("裙襕 · 贴金卷草和褶裥")


def mantle():
    p = Sculpture()
    # Right arm under the crossing hand. The ivory edge surrounds a deep opening.
    p.cord(
        forest,
        [(425, 16, 289, 31), (407, 33, 323, 32), (387, 59, 365, 24), (391, 98, 381, 23), (392, 124, 384, 16)],
        sides=52,
    )
    for i, m in enumerate((dark, dun, copper, oxide, trim)):
        p.cord(
            m,
            [
                (376, 90 + i * 6, 381, 3.5),
                (385, 95 + i * 6, 368 + i * 2, 4.9),
                (399, 99 + i * 6, 364 + i * 2, 5.1),
                (413, 100 + i * 6, 370 + i * 2, 3.7),
                (417, 99 + i * 6, 384 + i * 2, 3.81),
            ],
            sides=16,
        )
    p.cord(dark, [(391, 97, 386, 21.2), (390, 127, 391, 18), (394, 138, 393, 16.4)], sides=40)
    # Bound cuff beneath the fingers, sculpted around the exposed wrist.
    cuff = []
    for x, f, h, r in [
        (386, 92, 371, 25),
        (387, 105, 373, 25),
        (390, 118, 377, 23.91),
        (390, 122, 378, 24.72),
        (391, 125, 379, 23.74),
        (392, 127, 380, 22.7),
        (393, 128, 381, 20),
        (394, 130, 382, 17.1),
        (394, 125, 382, 15),
    ]:
        cuff.append([(x + r * sin(a), f - 0.51 * r * cos(a), h + 0.83 * r * cos(a)) for a in circle(80)])
    p.loft(cuff, lambda i, j: [dark, copper, trim, brick, oxide, copper, gilt, shadow][i], caps=False)
    # Mantle wrapping around the left shoulder. Nested catenaries open at the shoulder.
    p.cord(
        oxide,
        [
            (517, 16, 271, 27),
            (530, 33, 308, 28),
            (531, 59, 367, 27),
            (509, 73, 399, 31),
            (477, 93, 360, 30),
            (441, 106, 351, 22),
        ],
        sides=58,
    )
    anchors = [
        (464, 88, 316, 546, 18, 263, 9),
        (455, 103, 324, 553, 28, 286, 14),
        (450, 114, 332, 560, 37, 316, 17),
        (450, 126, 341, 558, 52, 351, 23),
        (459, 139, 363, 562, 68, 396, 31),
        (481, 160, 397, 567, 89, 435, 25),
        (509, 179, 446, 576, 114, 480, 15),
        (547, 193, 509, 585, 147, 522, 9),
        (579, 185, 546, 587, 171, 539, 1),
    ]
    rows = []
    for i, (x, f, t, u, v, h, b) in enumerate(spline(anchors, 12)):
        a = i / 96
        row = []
        for j in range(121):
            q = j / 120
            r = sin(pi * q) ** 0.794
            d = r * (
                36.4
                + 12.27 * cos(7 * pi * a - 0.2 * q)
                + 5.59 * sin(13 * pi * a + 0.22 * q)
                + 2.7 * sin(6.55 * q + 4 * a)
            )
            row.append((x + (u - x) * q, f + (v - f) * q + d * (1 - a**6), t + (h - t) * q + r * b))
        rows.append(row)

    def mantle_color(i, j):
        if j < 2:
            return trim
        if j < 6:
            return oxide
        if i < 6:
            return copper
        if i < 8:
            return trim
        if i < 12:
            return jade
        if i < 14:
            return lining
        return coral if i < 88 else oxide

    surface(p, rows, mantle_color, 26)
    for i in (14, 22, 32, 46):
        p.cord(
            trim if i == 14 else coral,
            [(*rows[i][k], 0.39 + 1.83 * sin(k * pi / 120)) for k in range(0, 121, 5)],
            2,
            9,
        )
    stripe(
        p,
        [
            (427, 115, 338, 470, 102, 322),
            (424, 146, 384, 476, 147, 373),
            (446, 157, 445, 504, 164, 419),
            (469, 167, 480, 543, 179, 476),
            (513, 185, 525, 577, 196, 529),
            (535, 197, 591, 595, 162, 606),
            (556, 187, 646, 603, 147, 655),
            (574, 161, 697, 597, 142, 699),
            (579, 150, 711, 585, 148, 708),
        ],
        [trim, umber, smalt, dust, copper, trim, dun, dust, oxide],
        [1, 3, 3, 1, 13, 1, 5, 1, 5],
        14,
        10,
    )
    stripe(
        p,
        [
            (421, 111, 331, 430, 132, 330),
            (418, 151, 366, 439, 168, 356),
            (431, 167, 405, 464, 184, 388),
            (449, 179, 446, 484, 196, 422),
            (462, 180, 470, 495, 201, 457),
        ],
        [dark, trim, edge, lining, trim, copper],
        [1, 1, 1, 13, 1, 2],
        12,
        4,
    )
    p.cord(
        copper,
        [(461, 180, 471, 2.74), (469, 190, 466, 2.2), (483, 199, 463, 2.06), (495, 201, 457, 2.42)],
        sides=10,
    )
    # Small band on the crossing forearm.
    stripe(
        p,
        [
            (421, 76, 320, 436, 85, 327),
            (416, 111, 336, 443, 132, 330),
            (421, 130, 360, 446, 149, 348),
            (422, 128, 378, 444, 147, 372),
        ],
        [dark, gilt, dun, bronze, dark],
        [1, 1, 4, 3, 1],
        8,
        5,
    )
    p.cord(copper, [(428, 80, 338, 15), (433, 101, 343, 14), (431, 122, 351, 13.61)], sides=26)
    tie(p, 451, 128, 327, 1.15)
    for i in range(4):
        x = 447 + 3.24 * i
        p.cord(
            smalt if i % 2 else jade,
            [(450, 137, 334, 2.82), (x, 140, 328, 3.23), (x - 3, 138, 320, 2.74)],
            sides=12,
        )
    p.emit("绛帔 · 折袖和胸结")
    p = Sculpture()
    # Ribbon in the air behind the left elbow, then turning down by the knee.
    path = [
        (534, 7, 366, 527, -8, 384),
        (566, 7, 402, 557, -6, 431),
        (604, 23, 423, 595, 7, 449),
        (622, 34, 418, 621, 19, 446),
        (635, 38, 401, 641, 21, 422),
        (654, 42, 407, 649, 28, 431),
        (670, 34, 427, 657, 23, 439),
        (677, 26, 459, 657, 14, 462),
        (708, 13, 481, 688, -3, 498),
        (730, 6, 522, 709, -6, 526),
        (729, 16, 563, 705, -3, 555),
        (728, 38, 590, 717, 22, 589),
        (735, 57, 619, 730, 59, 618),
    ]
    stripe(p, path, [trim, dun, copper, gray, umber, dust, bronze], [1, 5, 1, 2, 4, 2, 1], 7, 4)
    p.emit("飘带 · 膝后回折")


def hands():
    p = Sculpture()
    hand = pigment("双手 · 旧粉地", (0.331, 0.238, 0.152), 0.044)
    nail = pigment("指甲 · 浅赭", (0.424, 0.327, 0.242), 0.027)
    # Upper hand on the opposite wrist. The fingertips recede past the near edge.
    p.cord(
        hand,
        [(439, 97, 359, 11), (424, 118, 356, 10.2), (411, 126, 354, 11.16), (402, 129, 354, 10.81)],
        sides=30,
    )
    p.orb(hand, 404, 127, 354, 14.9, 10.6, 9.95, 28, 1.2)
    for j in range(4):
        h = 349.73 + j * 4.24
        x = 400 + 1.69 * j
        width = 2.34 - 0.136 * abs(j - 1)
        p.cord(
            hand,
            [
                (x + 8, 129 + 1.45 * j, h + 1.6, width * 1.41),
                (x, 132.5 + 1.31 * j, h, width * 1.25),
                (x - 10, 134 + 1.38 * j, h + 0.87, width),
                (x - 16, 130 + 1.84 * j, h + 3.21, width * 0.946),
                (x - 22 + abs(j - 1), 123 + 2.09 * j, h + 6.14, width * 0.79),
                (x - 23 + abs(j - 1), 122 + 2.09 * j, h + 6.94, 0.79),
            ],
            sides=14,
        )
        p.orb(nail, x - 19.82 + abs(j - 1), 127.1 + 2.09 * j, h + 5.51, 2.34, 0.68, 1.17, 15, -1.11)
    p.cord(
        hand,
        [(407, 127, 351, 4.53), (402, 122, 343, 3.83), (395, 115, 344, 3.32), (390, 111, 349, 1.94)],
        sides=15,
    )
    # Lower hand extends past the turn of the sleeve, thumb slightly raised.
    p.cord(
        hand,
        [(386, 125, 389, 11), (390, 140, 394, 10.89), (399, 151, 399, 12.36), (410, 153, 400, 10.65)],
        sides=32,
    )
    p.orb(hand, 404, 155, 400, 14.22, 10.11, 12.73, 32, -1.44)
    for j in range(4):
        x = 410 - 1.47 * j
        h = 394 + j * 5.94
        d = 159.7 + 2 * sin(j)
        w = 3.06 - 0.24 * abs(1 - j)
        p.cord(
            hand,
            [
                (x - 7, d, h - 2, 1.3 * w),
                (x, d + 2, h, 1.28 * w),
                (x + 9, d + 1.7, h + 0.37, w),
                (x + 17 - j, d - 1.79, h + 1.22, w * 0.87),
                (x + 18.7 - j, d - 5, h + 2.31, w * 0.59),
                (x + 18.8 - j, d - 6, h + 2.72, 0.87),
            ],
            sides=16,
        )
        p.orb(nail, x + 16 - j, d + 0.54, h + 1.26, 2.49, 0.67, 1.61, 18)
        p.cord(
            powder,
            [
                (x + 6, d + 4.4, h - 1.44, 0.14),
                (x + 5.62, d + 4.81, h, 0.21),
                (x + 6.36, d + 4.47, h + 1.23, 0.13),
            ],
            sides=7,
        )
    p.cord(
        hand,
        [
            (397, 150, 397, 6.45),
            (399, 151, 386, 4.79),
            (410, 154, 383, 4.23),
            (418, 156, 385, 3.68),
            (423, 154, 388, 2.17),
        ],
        sides=17,
    )
    p.emit("双手 · 搭腕与舒指")


def support():
    p = Sculpture()
    rock(p, plinth, 518, 4, 700, 195, 173, 80)
    rock(p, umber, 555, -59, 475, 133, 102, 246)
    rock(p, clay, 513, 8, 756, 189, 168, 24)

    volume(
        p,
        cinnabar,
        [(654, 544, 99, 31, 21), (683, 548, 129, 29, 36), (706, 549, 148, 35, 39), (720, 548, 138, 24, 21)],
        56,
    )
    p.cord(
        gray,
        [
            (520, 152, 706, 7.4),
            (529, 176, 697, 7.61),
            (547, 188, 695, 7.1),
            (564, 178, 698, 7.31),
            (571, 163, 707, 6.35),
        ],
        sides=16,
    )
    # Folds and green scrolls beneath the dragon, supported from behind.
    volume(
        p,
        moss,
        [
            (395, 375, 72, 29, 32),
            (413, 368, 65, 42, 55),
            (468, 385, 47, 44, 53),
            (528, 392, 37, 42, 78),
            (604, 391, 62, 34, 74),
            (673, 375, 62, 42, 67),
            (704, 374, 47, 41, 68),
        ],
        80,
        6,
        lambda a, t: 4 * sin(7 * a + 0.019 * t),
    )
    p.cord(
        aqua, [(396, 78, 414, 21), (370, 116, 413, 19), (357, 136, 410, 15), (348, 139, 402, 7.8)], sides=28
    )
    # The compact folds that partially conceal the return of the dragon's neck.
    for i in range(3):
        p.cord(
            dun,
            [
                (362 + 5 * i, 108, 444, 6),
                (368 + 7 * i, 143, 443 - i * 6, 8),
                (375 + 7 * i, 148, 444 - i * 6, 7),
                (381 + 7 * i, 151, 438 - i * 6, 7),
                (379 + 7 * i, 150, 434 - i * 6, 4),
                (376 + 7 * i, 149, 434 - i * 6, 2.3),
            ],
            sides=16,
        )
    p.cord(
        smalt,
        [
            (344, 131, 407, 4.3),
            (345, 139, 419, 6),
            (357, 153, 413, 4.7),
            (376, 144, 411, 5),
            (385, 115, 418, 3.2),
        ],
        sides=14,
    )
    for j in range(3):
        x = 351 + j * 12
        p.cord(
            leaf,
            [
                (x + 7.3 * cos(a), 147 + 5 * sin(0.6 * a) + j, x * 0.061 + 388 + 4.14 * sin(a), 1.74)
                for a in circle(24) + [tau]
            ],
            2,
            7,
        )
    for i in range(4):
        path = []
        for j in range(37):
            a = 0.083 * pi * j
            r = 42 - 0.93 * j
            path.append(
                (
                    347 + 28 * i + r * cos(a),
                    130 - 11 * i + 0.88 * j,
                    685 + 5 * sin(i) + 0.78 * r * sin(a),
                    14.62 - 0.297 * j,
                )
            )
        p.cord([forest, aqua, jade, leaf][i], path, n=2, sides=17)
        p.cord(dust, [(x, f + r * 0.92, t - r * 0.2, 0.15 * r) for x, f, t, r in path], 2, 8)
    p.cord(forest, [(479, 104, 645, 21), (456, 99, 687, 25), (437, 113, 704, 14)], sides=22)
    p.emit("座石 · 卷云与足履")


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
            [(500 + r * sin(a) / UNIT, r * cos(a) / UNIT, 780 + 0.002 / UNIT) for a in circle(176)]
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
                (500 + r * sin(a) / UNIT, r * cos(a) / UNIT, 780 - z / UNIT)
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

    main = camera("正面", (0.046, -8.56, 1.121), (0.017, -0.142, 0.833), 108)
    camera("侧望", (-3.64, -4.56, 1.404), (0, -0.095, 0.825), 71.6)
    camera("面相", (-0.374, -1.962, 1.431), (-0.071, -0.151, 1.337), 58.8)
    camera("盘龙", (-0.731, -2.39, 1.078), (-0.286, -0.337, 0.648), 53)
    camera("交腕", (-0.511, -1.898, 1.216), (-0.198, -0.289, 0.914), 55)
    camera("衣背", (3.61, 3.552, 1.41), (0, -0.096, 0.842), 62)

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
    support()
    gown()
    front_skirt()
    mantle()
    hands()
    portrait()
    hair_locks()
    dragon()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
