"""虚日鼠 · 晋城府城玉皇庙二十八宿殿。按现存彩塑拟写，以 -Y 为前方。"""

import sys
from math import cos, sin, pi, tau, sqrt, radians, exp, asin, floor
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

scene["exhibit_title"] = "府城玉皇庙 · 虚日鼠"
scene["source_note"] = "按现存彩塑拟写。设像高约 1.65 米用于展示，非原件测量值。"
# Sculpture coordinates. Height measured down from the crown, positive depth towards the viewer.
UNIT = 0.00165


def xyz(x, f, t):
    # Let the head take a little more of the silhouette than a naturalistic portrait.
    weight = max(0, min(1, (250 - t) / 92))
    return (
        x * UNIT * (1 + 0.058 * weight),
        -f * UNIT,
        (1000 - t - 9.5 * min(1, t / 161) * max(0, min(1, (620 - t) / 365))) * UNIT,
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
        n.inputs["Roughness"].default_value = 0.675
        link(pos, n.inputs[0])
        return n.outputs[0]

    patina = noise(17.7, 7, 603)
    tint = noise(4.6, 4, 161)
    pore = noise(528, 4, -212)
    ramp = node("ValToRGB", -608, 640)
    link(patina, ramp.inputs[0])

    def scaled(v):
        return (*(c * v for c in rgb), 1)

    for e, t, v in zip(ramp.color_ramp.elements, (0.235, 0.824), (0.39, 1.28)):
        e.position = t
        e.color = scaled(v)
    if loss:
        loss = min(0.101, loss * 1.23 + 0.006)
        for t, color in [
            (0.674 - loss, scaled(0.72)),
            (0.695 - loss, (0.091, 0.055, 0.038, 1)),
            (0.724 - loss, (0.54, 0.424, 0.334, 1)),
            (0.762 - loss, (0.338, 0.245, 0.16, 1)),
        ]:
            ramp.color_ramp.elements.new(t).color = color
    fade = node("MapRange", -614, 202)
    link(tint, fade.inputs[0])
    for i, v in enumerate((0.265, 0.717, 0.48, 1.43), 1):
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


flesh = pigment("粉面", (0.698, 0.591, 0.535), 0)
powder = pigment("粉底 · 浅赭", (0.434, 0.311, 0.217), 0)
lining = pigment("米白 · 里衣", (0.521, 0.434, 0.379), 0.046)
edge = pigment("象牙色 · 帛", (0.627, 0.523, 0.434), 0.045)
brow = pigment("黛色", (0.066, 0.026, 0.018), 0)
ink = pigment("墨线", (0.012, 0.007, 0.006), 0, rough=0.48)
iris = pigment("瞳仁", (0.027, 0.011, 0.006), 0, rough=0.32)
eye = pigment("眼白", (0.822, 0.737, 0.614), 0, rough=0.39)
rouge = pigment("淡绛 · 唇", (0.381, 0.147, 0.112), 0)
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
rat = pigment("鼠 · 灰赭", (0.173, 0.102, 0.066), 0.046)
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


# Sagittal stations: level, half breadth, depth and offset.
SKULL = [
    (2, 0.5, 1, -14),
    (5, 22, 32, -10),
    (12, 35, 44, -7),
    (21, 43, 54, -4),
    (35, 49, 61, -3),
    (50, 51.4, 63, -1),
    (67, 50.9, 64, 0),
    (85, 48.1, 62, 0),
    (103, 46.2, 60, 1),
    (116, 43.3, 57.3, 2.5),
    (127, 40.6, 53, 4.5),
    (139, 34.58, 45.4, 10),
    (149, 27.4, 35, 18),
    (156.3, 17.3, 21, 28),
    (159.8, 1, 2.2, 38),
]


def features(x, t):
    def bell(c, z, w, h):
        return exp(-(((abs(x) - c) / w) ** 2) - ((t - z) / h) ** 2)

    value = -3.6 * bell(18, 84, 11.9, 8.8) + 1.15 * bell(17, 84, 8, 4.9)
    value += 2.83 * bell(15.3, 74, 14.5, 6.2) + 3.59 * bell(26, 99.2, 14, 12.4)
    value += 10.81 * bell(0, 96.6, 6.38, 20.3)
    value += 12.64 * bell(0, 111.49, 5.51, 5.99) + 7.21 * bell(6.47, 111.49, 3.88, 4.69)
    value -= 2.12 * bell(4.8, 116.25, 3.83, 1.71)
    value += 1.18 * bell(1.95, 121.72, 1.37, 4.5)
    value += 3.57 * bell(0, 129, 15, 8.38)
    return value + 3.92 * bell(0, 143.3, 15.8, 8.55)


def portrait():
    p = Sculpture()
    turn = radians(11.19)

    def head(x, f, t):
        return 3 + x * cos(turn) + f * sin(turn), 15 + f * cos(turn) - x * sin(turn), t + 0.016 * x

    def surface(x, t, offset=0):
        w, d, b = section(SKULL, t)
        f = b + d * sqrt(max(0, 1 - (x / w) ** 2))
        return head(x, f + features(x, t) + offset, t)

    def line(mat, points, n=4):
        p.cord(mat, [(*surface(x, t, off), r) for x, t, off, r in points], n)

    rows = []
    for i in range(256):
        t = 2 + 157.8 * i / 255
        w, d, b = section(SKULL, t)
        row = []
        for a in circle(232):
            x = w * sin(a)
            f = b + d * cos(a)
            row.append(head(x, f + (features(x, t) if cos(a) > 0 else 0), t))
        rows.append(row)
    p.loft(rows, flesh)
    for side in (-1, 1):

        def eyelid(t, upper):
            x = side * (10.2 + 18.41 * t)
            arc = sin(pi * t) ** 0.76
            y = 86.79 - 3.56 * t + (-4.42 if upper else 2.12) * arc
            return x, y

        grid = []
        for i in range(13):
            v = i / 12
            row = []
            for j in range(41):
                u = 0.002 + 0.996 * j / 40
                x, y = eyelid(u, True)
                h = eyelid(u, False)[1] - y
                row.append(surface(x, y + h * v, 0.38 + 1.28 * sin(pi * u) * sin(pi * v)))
            grid.append(row)
        p.loft(grid, eye, False, False)
        for upper, mat in ((True, ink), (False, powder)):
            points = []
            for j in range(13):
                u = j / 12
                x, y = eyelid(u, upper)
                points.append((x, y, 0.46, 0.13 + sin(pi * u) ** 0.54 * (0.717 if upper else 0.352)))
            line(mat, points, 2)
            line(
                flesh,
                [(x, y + (-1.25 if upper else 0.73), 0.22, 0.086 + r * 1.22) for x, y, of, r in points],
                3,
            )
        cx = 19.12 * side + 1.2
        for size, mat, boost in ((3.38, iris, 2.37), (2.36, ink, 2.81)):
            p.loft(
                [
                    [
                        surface(
                            cx + size * q * sin(t), 84.02 + size * 0.841 * q * cos(t), boost - q * q * 0.61
                        )
                        for t in circle(36)
                    ]
                    for q in (0.006, 0.49, 0.83, 1)
                ],
                mat,
                True,
                False,
            )
        p.orb(eye, *surface(cx - 0.69, 83.33, 3.01), 0.349, 0.307, 0.33, 14)
        line(
            powder,
            [
                (side * x, t, 0.27, r)
                for x, t, r in (
                    (9, 83, 0.1),
                    (14.7, 80, 0.354),
                    (20, 78.53, 0.271),
                    (26, 78.83, 0.173),
                    (28, 79.96, 0.05),
                )
            ],
        )
        line(
            powder,
            [
                (side * x, t, 0.12, r)
                for x, t, r in (
                    (7.07, 79.45, 0.127),
                    (10.79, 75.42, 0.574),
                    (18, 70.5, 0.631),
                    (24, 68.6, 0.41),
                    (31.37, 72.7, 0.042),
                )
            ],
        )
        line(
            brow,
            [
                (side * x, t, 0.24, r)
                for x, t, r in (
                    (1.6, 117.58, 0.11),
                    (3.52, 115.69, 0.616),
                    (6.41, 114.65, 0.88),
                    (8.45, 114.61, 0.12),
                )
            ],
        )
        line(
            powder,
            [
                (side * x, t, 0.14, r)
                for x, t, r in (
                    (8.4, 115.57, 0.07),
                    (9.54, 113.67, 0.431),
                    (9.16, 110.16, 0.24),
                    (8.2, 109.41, 0.04),
                )
            ],
        )
        p.orb(flesh, *head(46.48 * side, 5, 92), 6.97, 7.87, 19.1, 32, side * -1.82)
        p.cord(
            powder,
            [
                (*head(side * x, f, t), r)
                for x, f, t, r in (
                    (44, 11, 87, 0.47),
                    (47, 12.65, 79, 1.1),
                    (51, 10.18, 81, 1.43),
                    (49.4, 10.56, 93, 1.51),
                    (46.83, 12.02, 100, 0.657),
                )
            ],
            5,
        )
        p.orb(brow, *head(45.27 * side, 11.26, 105), 0.94, 1.23, 1.31, 18)
    mouth = []
    for i in range(41):
        u = i / 20 - 1
        q = abs(u)
        mouth.append((u * 10.1, 129.64 + 1.21 * cos(2 * pi * q) - 2.26 * q**3 - 0.46 * u))
    for side in (-1, 1):
        p.loft(
            [
                [
                    surface(
                        x,
                        t + side * (1.1 + 0.213 * side) * (1 - abs(x / 10.31) ** 1.45) * j / 6 * 2.2,
                        0.23 + 1.35 * (1 - abs(x / 10.45) ** 2) * sin(0.32 + j / 6 * 2.63),
                    )
                    for x, t in mouth
                ]
                for j in range(7)
            ],
            rouge,
            False,
            False,
        )
    line(ink, [(x, t, 1.01, 0.504 - 0.031 * abs(x)) for x, t in mouth[::2]], 2)
    line(rouge, [(-5.3, 134.23, 0.17, 0.07), (0, 135.3, 0.183, 0.27), (4, 134.43, 0.16, 0.04)])
    # The uneven trace of old paint along the bridge and the brows.
    line(
        powder,
        [
            (-10, 64, 0.07, 0.04),
            (-8, 70, 0.08, 0.32),
            (-6, 71, 0.14, 0.42),
            (-5, 75, 0.22, 0.25),
            (-2, 81, 0.01, 0.13),
            (-3, 86, 0.08, 0.47),
            (-4, 89, 0.10, 0.14),
            (-2, 96, 0.19, 0.74),
            (-2, 102, 0.24, 0.08),
        ],
    )
    for j in range(73):
        z = 68 + 43 * (0.5 + 0.5 * sin(27.61 * j))
        x = -2.61 - (max(0, 81 - z) * 0.47) + 2.1 * cos(8 * j) + 0.46 * sin(j)
        w = 0.13 + 0.31 * sin(j * 6.62) ** 4
        p.orb(powder if j % 3 else lining, *surface(x, z, 0.09), w, w * 0.72, w * 1.53, 8)
    p.emit("一 · 面相与五官")

    p = Sculpture()

    def throat(a, v):
        s, c = sin(a), cos(a)
        at_rest = 142 + 2 * c
        z = 176 + 31 * max(c, 0) + min(0, 11 * c)
        # Match the last section exactly to the rounded edging of the robe.
        y = cloth(49 * s, z, 12)[1] if c >= 0 else cloth(49 * s, 176, 12)[1] + c * 37
        t = at_rest + (z - at_rest) * v
        q = v * v
        depth = 6 + 42 * c + (y - 6 - 42 * c) * (0.4 * v + 0.6 * q)
        fold = 0.91 * exp(-(((v - 0.427) / 0.029) ** 2)) + 1.19 * exp(-(((v - 0.731) / 0.037) ** 2))
        return (33 + (16 - 13 * max(0, -c)) * q + fold) * s, depth + c * fold, t

    rows = [
        [(r * sin(a), b + d * cos(a), t) for a in circle(144)]
        for t, r, b, d in ((83, 33, 2, 32), (114, 33, 4, 36), (131, 33, 5, 40))
    ]
    rows.extend([[throat(a, i / 82) for a in circle(144)] for i in range(83)])
    rows.append([(x, f - 8, t + 2) for x, f, t in rows[-1]])
    p.loft(rows, flesh)
    for v in (0.458, 0.77):
        p.cord(
            lining,
            [(*throat(a, v), 0.09 + 0.314 * cos(a) ** 2) for a in (-1.3 + 2.6 * j / 58 for j in range(59))],
            2,
            8,
        )
    p.emit("二 · 颈")
    p = Sculpture()

    def cap(a, u):
        # Roll the locks out over the temples and carry each strand back across the crown.
        stop = 81 - 51 * cos(a) + 4 * cos(2 * a) - 4 * cos(3 * a)
        t = 1.7 + (stop - 1.7) * u**1.74
        w, d, b = section(SKULL, t)
        h = u**0.61
        peak = sin(pi * u)
        scallop = 1.07 * cos(38 * a - 3.2 * u) + 1.33 * cos(17 * a + u) + 0.84 * sin(11 * a - 2.29 * u)
        extra = 1.71 + 6.23 * peak + scallop * peak * 1.78
        return head(
            (w + extra * h) * sin(a),
            b + (d + extra * h) * cos(a),
            t - 2.97 * (1 - u) - 1.92 * scallop * (1 - u) * h,
        )

    p.loft([[cap(a, j / 53) for a in circle(320)] for j in range(54)], hair)
    p.loft(
        [
            [cap(a, 1) for a in circle(320)],
            [(x * 0.911, f * 0.917, t + 0.75) for x, f, t in (cap(a, 1) for a in circle(320))],
        ],
        hair,
    )
    for j in range(87):
        a = -2.36 + 4.72 * j / 86
        p.cord(
            silver if j % 4 in (0, 1, 2) else hair,
            [
                (
                    *cap(a - 0.536 * sin(a) * u + 0.016 * sin(u * 5 + j), u),
                    0.22 + (0.728 + 0.21 * cos(j * 2.1)) * sin(pi * u) ** 0.71,
                )
                for u in (0.085, 0.17, 0.31, 0.47, 0.61, 0.757, 0.88, 0.953, 1)
            ],
            4,
        )
    for side in (-1, 1):
        for j in range(9):
            a0 = side * (0.72 + 0.119 * j)
            p.cord(
                silver if j % 2 else hair,
                [
                    (*cap(a0 + side * 0.417 * (1 - u), u), 0.1 + 1.31 * sin(pi * v / 5) ** 0.86)
                    for v, u in enumerate((0.99, 0.91, 0.84, 0.787, 0.71, 0.685))
                ],
                5,
            )
        for j in range(17):
            start = j / 16
            path = [
                (43 + start * 8, -9 + start * 18, 60, 3),
                (48 + start * 4, -15 + start * 16, 96, 4.1),
                (43 + start * 9, -5 + start * 18, 136, 4.5),
                (42 + start * 13, 32 + start * 14 + 2.72 * cos(j), 163, 4.34),
                (46 + start * 16, 72 + start * 8 + sin(j * 1.54) * 3.24, 191, 3.99),
                (56 + start * 16, 94 + cos(j * 0.71) * 3, 220, 4.6),
                (68 + start * 10, 103 + sin(j) * 3, 252, 3.941),
                (66 + start * 13, 104 + sin(j) * 3, 275 + 8 * start + cos(j * 3.3) * 5, 0.27),
            ]
            p.cord(silver if j % 5 == 0 else hair, [(side * x, f, t, w * 0.904) for x, f, t, w in path])
    # The two loose strands in front turn into thicker locks on the nape.
    for j in range(-14, 15):
        x = j * 2.92
        p.cord(
            hair if j % 3 else silver,
            [
                (x, -38, 47, 1.91),
                (x, -53 + 0.018 * x * x, 81, 3.4),
                (x, -45 + 0.013 * x * x, 126, 4.21),
                (x + 2 * sin(j), -52 + 0.01 * x * x, 159, 4.5),
                (x * 1.16, -73 + 0.007 * x * x, 191, 4.1),
                (x * 1.54, -85 + 0.004 * x * x, 237 + 6 * sin(j * 3.7), 0.27),
            ],
            5,
        )
    p.emit("三 · 后梳的头发与两鬓")


# Seated volume, with knees projecting in front of the waist.
BODY = [
    (136, 32, 37, -11),
    (165, 47, 45, -9),
    (211, 113, 81, -5),
    (242, 132, 94, -4),
    (310, 143, 117, 9),
    (379, 138, 146, 26),
    (455, 133, 157, 38),
    (492, 146, 156, 33),
    (531, 178, 162, 46),
    (577, 209, 193, 54),
    (624, 226, 212, 54),
    (689, 234, 217, 51),
    (754, 231, 213, 50),
    (825, 224, 210, 51),
    (883, 219, 204, 54),
    (941, 215, 204, 48),
    (966, 192, 185, 45),
    (983, 134, 132, 46),
]


def drape(a, t):
    w, d, b = section(BODY, t)
    low = max(0, min(1, (t - 401) / 237))
    crease = (2.1 + low * 4.3) * (
        sin(8 * a + t * 0.012) + 0.58 * sin(14 * a - t * 0.017) + 0.18 * sin(26 * a + t * 0.021)
    )
    x = w * sin(a)
    f = b + d * cos(a) + low * 15.5 * exp(-(((abs(x) - 112) / 54) ** 2)) * max(cos(a), 0)
    return x + sin(a) * crease, f + cos(a) * crease, t


def cloth(x, t, d=0):
    w = section(BODY, t)[0]
    a = asin(max(-0.998, min(0.998, x / w)))
    for i in range(3):
        px = drape(a, t)[0]
        a = max(-1.509, min(1.509, a + (x - px) / (w * max(0.4, cos(a)))))
    return x, drape(a, t)[1] + d, t


def ribbon(p, tracks, colors, steps=5, thickness=0):
    """Sweep a band over the transverse sections, preserving its colored borders."""
    sections = [spline([track[i] for track in tracks], steps) for i in range(len(tracks[0]))]
    rows = []
    for pts in zip(*sections):
        row = []
        for i in range(len(pts) - 1):
            row.extend(sample(pts, i + j / 4) for j in range(4))
        rows.append(row + [pts[-1]])
    p.loft(rows, lambda i, j: colors[min(j // 4, len(colors) - 1)], False, False)
    if thickness:
        back = [[(x, f - thickness, t) for x, f, t in row] for row in rows]
        p.loft(back, colors[len(colors) // 2], False, False, False)
        for k in (0, -1):
            p.loft([rows[k], back[k]], lambda i, j: colors[min(j // 4, len(colors) - 1)], False, False)
            p.loft(
                [[(r[k][0], r[k][1] + offset, r[k][2]) for offset in (0, -thickness)] for r in rows],
                colors[k],
                False,
                False,
            )


def body():
    p = Sculpture()

    def robe_section(a, i):
        # Register the change of paint to the braid instead of the rectangular mesh grid.
        join = 281 + 19 * cos(2 * a) + 6 * sin(3 * a) + max(0, cos(a) - 0.42) * 104
        t = (136 + (join - 136) * i / 46) if i <= 46 else join + (983 - join) * (i - 46) / 158
        x, f, t = drape(a, t)
        if 143 < t < 210 and cos(a) > 0:
            f -= 11 * max(0, 1 - (x / 52) ** 4) * sin(pi * (t - 143) / 67)
        return x, f, t

    rows = [[robe_section(a, i) for a in circle(208)] for i in range(205)]

    def color(i, j):
        t = rows[i][j][2]
        side = cos(j * tau / 208)
        if i < 46:
            return cinnabar if side > -0.39 else wine
        if t < 511 + 14 * cos(3 * j * tau / 208):
            return jade if side > 0.26 else forest
        if t < 803 + 20 * cos(4 * j * tau / 208):
            return ochre if side > 0.67 else forest
        return lining if side > 0.34 else patina

    p.loft(rows, color)

    def bib(u, v):
        x = 86 * u
        top = 289 + 31 * u * u
        t = top + (503 - 85 * u + 9 * sin(4 * u) - top) * v
        return cloth(
            x,
            t,
            16
            + (31 + 23 * (1 - u * u)) * sin(v * pi) ** 1.41
            + 17 * v
            + 2.1 * sin(11 * u + 5 * v)
            + 3.43 * sin(15 * v + 3.9 * u),
        )

    p.loft([[bib(j / 32 - 1, i / 45) for j in range(65)] for i in range(46)], lining, False, False)
    for v, w, m in (
        (0, 4.9, patina),
        (0.025, 1.56, bronze),
        (0.307, 1.37, powder),
        (0.681, 1.82, powder),
        (0.978, 2.98, cinnabar),
        (1, 6.09, patina),
    ):
        p.cord(m, [(*bib(i / 22, v), w) for i in range(-22, 23)], 2, 9)
    # Carry the edge of the broad undergarment over the waistband.
    for d, m, r in ((3, bronze, 2.88), (7, wine, 3.41), (13, patina, 6.62)):
        p.cord(
            m,
            [
                (
                    *cloth(98 * u, 503 - 100 * u + 9 * sin(4.72 * u) + d, 27 - d * 0.23 - 19 * abs(u) ** 14),
                    r * (1 - 0.79 * abs(u) ** 12),
                )
                for u in (i / 32 for i in range(-32, 33))
            ],
            2,
        )
    for sign in (1, -1):
        tracks = []
        for x, t, angle in (
            (24, 143, 0.12),
            (38, 170, 0.46),
            (56, 211, 0.89),
            (38, 239, 1.08),
            (16, 262, 1.15),
            (-14, 285, 1.19),
            (-42, 304, 1.23),
        ):
            row = []
            for delta, h in ((-15, 6), (-12, 8), (-9, 7), (4, 7), (11, 9), (14, 11), (21, 7), (24, 4)):
                if t < 150:
                    row.append((sign * (18 + delta * 0.41), 6, 151 + delta * 0.12))
                else:
                    row.append(
                        cloth(
                            sign * (x + delta * cos(angle)),
                            t + delta * sin(angle),
                            h + (0.3 if sign > 0 else 6.3) - max(0, 183 - t) * 1.09,
                        )
                    )
            tracks.append(row)
        ribbon(p, tracks, [gilt, patina, bronze, patina, gilt, cinnabar, wine], 7, 6)
    for j in range(3):
        p.cord(
            [patina, bronze, gilt][j],
            [
                (*cloth(49 * sin(a), 176 + 31 * cos(a) + j * 4, 12 + j * 1.6), [7, 4, 1.6][j])
                for a in (-1.4 + 2.8 * i / 36 for i in range(37))
            ],
            2,
        )
    for x, t in ((-10, 228), (8, 247), (24, 265)):
        p.orb(bronze, *cloth(x, t, 16), 7.88, 6, 6.5)
        p.orb(gilt, *cloth(x - 1, t - 1, 20), 3.91, 3.85, 3.51)
    for j in range(5):

        def wrap(a):
            x, y, t = drape(a, 269 + j * 6 + 19 * cos(2 * a) + 6 * sin(3 * a))
            return x * (1 - 0.113 * max(0, cos(a) - 0.18) * 3), y, t + 48 * max(0, cos(a) - 0.19)

        p.cord(
            (patina, bronze, wine, rose, forest)[j],
            [
                (*wrap(a), 1.1 + 5.46 * sin(pi * i / 64) ** 0.24)
                for i, a in enumerate(1.026 + (tau - 2.052) * i / 64 for i in range(65))
            ],
            2,
        )
    for k in range(8):
        a0 = 1.62 + k * 0.44
        p.cord(
            forest,
            [
                (*drape(a0 + 0.084 * sin(t * 0.016 + k), t), w)
                for t, w in (
                    (291, 1.36),
                    (336, 6.62),
                    (413, 7.22),
                    (497, 3.2),
                    (542, 6.41),
                    (633, 4.83),
                    (723, 2.4),
                    (774, 0.5),
                )
            ],
            7,
            14,
        )
    for j in range(3):
        p.cord(
            (patina, bronze, wine)[j],
            [(*drape(a, 795 + 8 * j + 20 * cos(4 * a)), 5) for a in (tau * i / 134 for i in range(135))],
            2,
        )
    p.emit("四 · 交领、内衣与外袍胎体")


def apron():
    p = Sculpture()

    def skirt(u, v, depth=0):
        x = u * (124 + 58 * sin(v * pi * 0.69))
        end = 871 + 47 * sin(4.44 * u + 0.34) + 10 * cos(7.3 * u)
        t = 479 - 23 * u + 16 * cos(3 * u)
        t = t + (end - t) * v
        x += 8 * sin(v * 4.8 + 1)
        f = cloth(x, t, 14)[1] + 4.5 * sin(12.4 * u + v * 2.4) + 3.57 * sin(22 * u - 2 * v)
        return x, f + depth, t

    p.loft(
        [[skirt(u / 80, v / 140) for u in range(-80, 81)] for v in range(141)],
        lambda i, j: ochre if i < 111 else patina,
        False,
        False,
    )
    for v, w, m in (
        (0.772, 3.68, lining),
        (0.793, 3.84, wine),
        (0.811, 1.6, bronze),
        (0.982, 2.1, gilt),
        (0.997, 5.8, patina),
    ):
        p.cord(m, [(*skirt(u / 50, v, 1.5), w) for u in range(-50, 51)], 1, 12)

    def seal(u, v, w, h, count, m, thick):
        path = []
        for j in range(count * 4 + 1):
            a = (floor(j / 4) + 0.5) * tau / count
            b = a + tau / count
            s = (j % 4) * 0.25
            path.append(
                (
                    *skirt(
                        u + w * (cos(a) * (1 - s) + cos(b) * s), v + h * (sin(a) * (1 - s) + sin(b) * s), 0.58
                    ),
                    thick,
                )
            )
        p.cord(m, path, 1, 7)

    for i in range(-5, 6):
        for j in range(2, 8):
            u, v = i * 0.165, 0.012 + j * 0.089
            if (i + j) % 2:
                seal(u, v, 0.099, 0.052, 8, patina, 0.935)
                seal(u, v, 0.082, 0.0435, 8, bronze, 0.67)
                seal(u, v, 0.039, 0.021, 8, gilt, 0.79)
                seal(u, v, 0.021, 0.0101, 4, patina, 0.94)
            else:
                seal(u, v, 0.077, 0.036, 4, patina, 0.85)
                seal(u, v, 0.051, 0.025, 4, bronze, 0.91)
                p.orb(gilt, *skirt(u, v, 1.1), 1.5, 1, 1.9, 10)
    for j in range(16):
        u = -0.89 + j * 0.114
        for s in (-1, 1):
            p.cord(
                bronze,
                [
                    (
                        *skirt(u + 0.058 * cos(t) * s, 0.889 + 0.056 * sin(t), 2.4),
                        1.45 + 1.39 * sin(t * 0.85) ** 2,
                    )
                    for t in [i * pi / 23 for i in range(24)]
                ],
                1,
                8,
            )
            p.cord(
                patina,
                [
                    (
                        *skirt(u + 0.046 * cos(t) * s, 0.889 + 0.035 * sin(t), 2.4),
                        1.54 + 1.18 * sin(t * 2) ** 2,
                    )
                    for t in [i * pi / 23 for i in range(24)]
                ],
                1,
                8,
            )
        for k in range(6):
            p.cord(
                bronze,
                [
                    (*skirt(u + w * cos(k * tau / 6), 0.889 + w * 0.86 * sin(k * tau / 6), 3.8), r)
                    for w, r in ((0.004, 0.75), (0.018, 1.7), (0.026, 0.71))
                ],
                3,
                7,
            )
        p.orb(gilt, *skirt(u, 0.889, 4.3), 2.1, 1.9, 2.16, 12)
    for v, m, w in ((0.12, patina, 1.1), (0.134, bronze, 0.74)):
        p.cord(m, [(*skirt(u / 45, v, 2.6), w) for u in range(-42, 43)], 2, 8)
    p.cord(patina, [(*skirt(-0.218 + 0.27 * v, v, 2), 2.4) for v in (i / 40 for i in range(41))], 2)
    p.orb(bronze, *skirt(-0.12, 0.107, 5), 10.54, 6.12, 7.96)
    for s in (-1, 1):
        p.cord(edge, [(*skirt(0.035 * s + 0.025, v, 12), 2.7) for v in (i / 100 for i in range(41))], 1)
        for v, d, w in ((0.389, 21, 3.55), (0.43, 22, 3.76), (0.509, 19, 5.41)):
            p.cord(
                lining,
                [
                    (
                        *skirt(
                            0.054 + s * 0.179 * sin(a) * (1 if w < 5 else 0.913),
                            v + (0.056 if w < 5 else 0.124) * sin(2 * a) * 0.71 + 0.017 * sin(a),
                            d,
                        ),
                        w,
                    )
                    for a in (i * pi / 18 for i in range(19))
                ],
                3,
            )
        p.cord(
            edge,
            [
                (*skirt(0.056 + 0.018 * s + 0.018 * sin(12 * v), v, 26), 2.62)
                for v in (0.409, 0.445, 0.522, 0.58, 0.645, 0.698)
            ],
            4,
        )
    p.orb(lining, *skirt(0.054, 0.417, 28), 9.074, 5, 6.91)
    for i in range(-3, 4):
        p.cord(
            bronze,
            [(*skirt(0.061 + i * 0.005 + v * 0.014, v, 22), 1.25) for v in (0.665, 0.702, 0.809, 0.967)],
            5,
        )
    for s in (-1, 1):
        p.cord(
            patina,
            [
                (*skirt(0.062 + 0.038 * s + 0.002 * sin(v * 7), v, 22), 1.41)
                for v in (0.681, 0.702, 0.809, 0.967)
            ],
            5,
        )
        p.cord(
            bronze,
            [
                (*skirt(0.062 + 0.036 * s + 0.183 * sin(t) * s, 0.417 - 0.051 * cos(t), 18), 2.36)
                for t in (pi * j / 23 for j in range(24))
            ],
            2,
        )
    p.emit("五 · 团窠八角纹、裙缘与绦结")


def sleeves():
    # Level, inner and outer x, inner and outer depth, fold amplitude.
    right = [
        (298, -4, 77, 209, 40, 32),
        (307, -12, 111, 235, 22, 40),
        (337, -6, 138, 239, 1, 56),
        (391, 7, 147, 238, 13, 61),
        (477, 17, 150, 235, 28, 64),
        (547, 26, 177, 258, 49, 61),
        (598, 27, 213, 286, 83, 56),
        (666, 51, 234, 302, 109, 39),
        (737, 83, 228, 294, 123, 34),
        (791, 115, 222, 266, 138, 28),
        (836, 141, 210, 240, 141, 20),
        (889, 179, 190, 204, 161, 6),
    ]
    left = [
        (292, 111, 140, 186, 51, 24),
        (314, 92, 169, 222, 35, 31),
        (356, 85, 180, 222, 35, 36),
        (438, 86, 183, 216, 39, 37),
        (511, 81, 189, 220, 62, 50),
        (545, 80, 200, 227, 81, 42),
        (592, 93, 221, 261, 115, 40),
        (654, 106, 238, 262, 121, 38),
        (736, 127, 234, 254, 123, 29),
        (812, 138, 225, 248, 142, 26),
        (873, 161, 213, 222, 129, 15),
        (916, 188, 201, 186, 148, 4),
    ]

    def robe(sign, table):
        p = Sculpture()

        def seam(v, u):
            t, x, outer, f, back, rise = sample(table, v * (len(table) - 1))
            bend = (1 - u) * u * 4
            x = x + (outer - x) * sin(u * pi / 2)
            y = f + (back - f) * (1 - cos(u * pi / 2)) + rise * bend
            z = t + 7.56 * bend * sin(t * 0.011)
            folds = (sin(12 * u + v * 5) + 0.31 * sin(27 * u - 7 * v) + 0.23 * sin(33 * u + 6 * v)) * (
                4 + 8 * v
            )
            folds += 11 * exp(-(((t - (416 + u * 172)) / 13) ** 2)) + 12 * exp(
                -(((t - (503 + u * 127)) / 15) ** 2)
            )
            return x * sign, y + folds * sin(pi * u), z + folds * 0.51

        def section_row(v):
            row = [seam(v, u / 72) for u in range(73)]
            x, f, t = row[-1]
            px, pf, pt = row[0]
            for j in range(1, 17):
                a = pi * j / 17
                row.append(
                    (
                        x + (px - x) * (0.5 - 0.5 * cos(a)),
                        f + (pf - f) * (0.5 - 0.5 * cos(a)) - 89 * sin(a),
                        t + (pt - t) * j / 17,
                    )
                )
            return row

        rows = [section_row(i / 148) for i in range(149)]

        def mat(i, j):
            if j > 72:
                return forest
            if j < 2:
                return wine
            if j < 5:
                return rose
            if j < 7:
                return edge
            if j < 18:
                return patina
            if j < 20:
                return bronze
            return jade if j < 52 else forest

        p.loft(rows, mat, caps=False, flip=sign > 0)
        # Rounded returns at either end of each hollow sleeve.
        for k in (0, -1):
            rim = rows[k]
            cx = sum(pt[0] for pt in rim) / len(rim)
            cf = sum(pt[1] for pt in rim) / len(rim)
            ct = sum(pt[2] for pt in rim) / len(rim)
            cap = []
            for j in range(15):
                a = j * pi / 28
                cap.append(
                    [
                        (
                            cx + (x - cx) * max(0.002, cos(a)),
                            cf + (y - cf) * max(0.002, cos(a)),
                            ct + (t - ct) * cos(a) + (-14 if k == 0 else 9) * sin(a),
                        )
                        for x, y, t in rim
                    ]
                )
            p.loft(cap, mat, caps=False, flip=(sign > 0) == (k < 0))
            p.face(tuple(range(len(p.v) - len(rim), len(p.v))), forest)
        for j, m, w in [
            (0, patina, 3.68),
            (3, rose, 2.72),
            (5, lining, 1.63),
            (7, gilt, 1.1),
            (18, bronze, 1.51),
            (20, azurite, 1.32),
        ]:
            p.cord(m, [(*row[j], max(0.3, w * sin(pi * i / 148) ** 0.4)) for i, row in enumerate(rows)], 1)
        for j in range(24):
            v = 0.063 + j * 0.037
            for s in (-1, 1):
                p.cord(
                    bronze,
                    [
                        (*seam(v + 0.0114 * cos(a), 0.172 + 0.047 * sin(a) * s), 0.84 + 0.5 * sin(4 * a) ** 2)
                        for a in (i * pi / 20 for i in range(21))
                    ],
                    1,
                    8,
                )
                p.cord(
                    gilt,
                    [
                        (*seam(v + 0.0074 * cos(a), 0.172 + 0.024 * sin(a) * s), 0.65)
                        for a in (i * pi / 16 for i in range(17))
                    ],
                    1,
                    7,
                )
            p.cord(
                bronze,
                [
                    (*seam(v + dv, 0.172 + du), w)
                    for dv, du, w in ((-0.017, -0.026, 0.24), (-0.012, 0.042, 0.85), (-0.004, 0.054, 0.25))
                ],
                4,
            )
        p.emit("六 · 垂袖" if sign < 0 else "七 · 掩袖")

    robe(1, right)
    robe(-1, left)
    p = Sculpture()
    for j, m in enumerate((bronze, patina, rose, wine, gilt)):
        points = [
            (40, 217, 311 + j * 2, 3.1),
            (80, 201, 304 + j * 5, 6.82),
            (117, 161, 295 + j * 10, 8.7),
            (133, 102, 282 + j * 15, 8.1),
            (139, 40, 273 + j * 14, 7.54),
            (139, 7, 265 + j * 10, 6.34),
            (129, -15, 261 + j * 7, 5.4),
            (112, -29, 257 + j * 6, 2.31),
        ]
        p.cord(m, points, 7, 18)
    for j, m in enumerate((wine, cinnabar, cinnabar, wine, patina)):
        p.cord(
            m,
            [
                (-59 - j * 4, 47, 190 + j * 3, 2),
                (-83 - j * 7, 61 - j * 3, 217 + j * 6, 7 + j * 0.85),
                (-110 - j * 7, 74 - j * 4, 251 + j * 6, 9.8),
                (-120 - j * 6, 97 - j * 5, 264 + j * 3, 9.8),
                (-123 - j * 4, 97 - j * 6, 273 + j * 3, 9),
                (-110 - j * 2, 80 - j * 5, 291 + j * 4, 2.17),
            ],
            7,
            20,
        )
    for i, m in enumerate((patina, gilt, wine, forest, azurite)):
        p.cord(
            m,
            [
                (-99, 193, 307 + i * 3, 4),
                (-133, 177, 297 + i * 3, 6),
                (-144, 128, 283 + i * 4, 7.2),
                (-147, 73, 278 + i * 6, 7),
                (-143, 8, 281 + i * 7, 6),
                (-122, -42, 298 + i * 5, 3),
            ],
            6,
            14,
        )
    # Rounded roll from the cuff over the forearm.
    for j, m in enumerate((patina, gilt, rose, lining, patina)):
        p.cord(
            m,
            [
                (-10 + j * 3, 230, 328, 3),
                (-3 + j * 4, 216, 306 - j * 1.5, 5.8),
                (j * 6, 197, 293 - j * 1.8, 7),
                (4 + j * 8, 172, 289 - j * 0.5, 6.7),
                (31 + j * 6, 148, 294 + j * 1.74, 7),
                (88 + j * 2, 112, 298 + j * 3, 5),
                (117, 94, 313 + j * 5, 2),
            ],
            6,
            14,
        )
    # Pale cuff lining, turned back around the wrist.
    for sign in (-1, 1):
        tracks = []
        track = (
            [
                (11, 247, 310),
                (10, 262, 357),
                (8, 263, 392),
                (8, 268, 412),
                (10, 269, 462),
                (12, 281, 526),
                (17, 317, 594),
            ]
            if sign == 1
            else [
                (-117, 238, 317),
                (-114, 251, 348),
                (-119, 247, 387),
                (-121, 245, 430),
                (-122, 244, 488),
                (-121, 269, 540),
                (-123, 291, 570),
            ]
        )
        for i, (x, f, t) in enumerate(track):
            group = []
            for dx, h, dt in (
                (-30, -6, -5),
                (-28, -2, -8),
                (-24, 1, -10),
                (-16, 4, -9),
                (-3, 1, 3),
                (3, -5, 2),
                (10, -1, -3),
                (20, 5, -13),
                (27, 3, -14),
                (31, -1, -12),
            ):
                fac = 0.46 if i == 0 else 0.77 if i < 3 else 1
                group.append(
                    (x + dx * fac, f + h, t + dt * fac + (abs(dx) * 0.3 if sign < 0 else dx * -0.21))
                )
            tracks.append(group)
        ribbon(p, tracks, [patina, gilt, lining, edge, powder, lining, edge, bronze, patina], 8, 12)
        p.cord(bronze, [(*pt, 2.71) for pt in tracks[-1]], 4)
        p.cord(patina, [(*row[-1], 3.9) for row in tracks], 6)
    p.cord(
        lining,
        [
            (-26, 226, 306, 8.4),
            (-33, 238, 351, 10.5),
            (-41, 239, 395, 9.7),
            (-20, 247, 404, 8.7),
            (-5, 252, 360, 7.4),
            (9, 256, 312, 5.2),
        ],
        6,
        18,
    )
    p.cord(
        patina,
        [
            (-36, 225, 306, 4.48),
            (-43, 240, 350, 5.1),
            (-49, 240, 395, 4.96),
            (-18, 247, 412, 4.6),
            (3, 253, 370, 4.6),
            (15, 259, 320, 3.05),
        ],
        6,
        16,
    )
    p.cord(
        edge,
        [
            (1, 258, 370, 1),
            (0, 270, 391, 3.8),
            (-13, 268, 408, 3.5),
            (-28, 260, 410, 3.6),
            (-39, 243, 401, 3),
            (-40, 241, 386, 0.7),
        ],
        7,
    )
    p.emit("八 · 帔帛、袖缘与翻口")


def hands():
    p = Sculpture()
    # Proper left hand, edge-on with the thumb folded in.
    hand = [
        (-14, 218, 328, 16, 17),
        (-24, 225, 317, 16.5, 17.4),
        (-35, 229, 302, 16.76, 18.5),
        (-39, 232, 291, 17.8, 20.8),
        (-39, 235, 279, 15, 21.81),
        (-36, 239, 265, 10.5, 20.4),
        (-34, 240, 254, 8.2, 17),
        (-34, 237, 246, 5.2, 14.6),
    ]
    p.loft(
        [[(x + w * sin(a), f + d * cos(a), t) for a in circle(48)] for x, f, t, w, d in spline(hand)],
        flesh,
        flip=False,
    )
    for x, f, t, dx, dh in [
        (-37, 226, 253, -8, 28),
        (-34, 233, 250, -15, 39),
        (-32, 241, 253, -10, 38),
        (-32, 249, 257, -3, 25),
    ]:
        tip = (x + dx, f + 2, t - dh)
        p.cord(
            flesh,
            [
                (x - 1, f - 2, t + 9, 6.38),
                (x, f, t, 5.06),
                (x + dx * 0.19, f + 0.8, t - dh * 0.47, 4.47),
                (x + dx * 0.81, f + 1, t - dh * 0.846, 3.922),
                (*tip, 3.282),
            ],
            6,
            16,
        )
        p.orb(flesh, *tip, 3.44, 3.192, 3.34, 18)
    p.cord(
        flesh,
        [
            (-40, 242, 300, 6.84),
            (-39, 249, 291, 8.4),
            (-38, 254, 276, 7.19),
            (-31, 257, 260, 5.83),
            (-27, 255, 244, 5.04),
            (-30, 252, 232, 4.6),
        ],
        7,
        18,
    )
    p.orb(flesh, -30, 252, 232, 4.4, 4.82, 4.86)
    for i in range(5):
        x, y, t = -32 + i * 3.27, 228 - i * 0.79, 306 + i * 4.06
        p.cord(
            gilt if i in (0, 4) else bronze,
            [(x + 16.252 * sin(a), y + 18.5 * cos(a), t - 11.876 * sin(a), 3.34) for a in circle(40) + [tau]],
            1,
            12,
        )
    for i in range(3):
        p.cord(
            powder,
            [(-42, 249, 264 + i * 2, 0.112), (-37, 254, 261 + i * 2, 0.23), (-33, 255, 257 + i * 2, 0.09)],
            4,
            7,
        )
    p.emit("九 · 左手与腕钏")
    p = Sculpture()
    p.orb(flesh, -121, 193, 313, 29, 37, 18, 48, -4)
    for j in range(4):
        x = -139 + j * 12
        tip = (x + 5, 246 - 1.8 * abs(j - 1.35), 299 + 1.85 * abs(j - 1.33))
        p.cord(
            flesh,
            [
                (x - 3, 194, 316, 7.12),
                (x - 2, 216, 317, 7.3),
                (x, 233, 313, 6.64),
                (x + 2, 244, 307, 6.45),
                (*tip, 5.6),
            ],
            5,
            18,
        )
        p.orb(flesh, *tip, 5.63, 5.41, 5.71, 20)
        xx, yy, zz = tip
        p.cord(
            powder,
            [
                (xx + 3.61 * sin(a), yy + 4.7 * cos(a * 0.78), zz - 3.7 * cos(a) + 1, 0.273)
                for a in (k * 0.14 for k in range(-9, 10))
            ],
            1,
            7,
        )
        p.cord(
            powder,
            [
                (xx - 4, yy + 4.88, zz + 6, 0.056),
                (xx - 1, yy + 6.27, zz + 7, 0.312),
                (xx + 3, yy + 4.2, zz + 7, 0.087),
            ],
            5,
            7,
        )
    p.cord(
        flesh,
        [(-141, 185, 312, 11), (-150, 201, 306, 9), (-152, 218, 295, 7.08), (-145, 227, 290, 6.7)],
        5,
        18,
    )
    p.orb(flesh, -145, 227, 290, 6.71, 6.47, 6.35)
    paths = []
    for x, f, t, d in [
        (-120, 174, 324, 8),
        (-119, 195, 291, 22),
        (-118, 221, 293, 26),
        (-118, 228, 308, 23),
        (-107, 262, 346, 23),
        (-113, 272, 389, 19),
        (-104, 276, 424, 21),
    ]:
        paths.append(
            [
                (x + u * d, f + 2.7 * cos(u * 6), t + sin(5 * u) * (2 if t < 312 else 6) + u * 3)
                for u in (-1, -0.86, -0.73, -0.46, -0.18, 0.12, 0.45, 0.71, 0.86, 1)
            ]
        )
    ribbon(p, paths, [patina, bronze, lining, powder, edge, lining, edge, bronze, patina], 6, 13)
    p.cord(
        lining,
        [
            (-102, 256, 341, 2),
            (-100, 269, 354, 5),
            (-96, 275, 381, 6),
            (-106, 282, 403, 7),
            (-114, 285, 423, 9),
            (-109, 284, 435, 13),
            (-94, 279, 431, 6),
            (-97, 265, 418, 3),
        ],
        7,
    )
    p.cord(
        patina,
        [
            (-103, 253, 339, 2),
            (-92, 263, 348, 3.2),
            (-85, 270, 377, 4),
            (-94, 278, 405, 4),
            (-103, 275, 417, 4),
            (-91, 279, 428, 3.4),
            (-98, 278, 447, 3.78),
            (-120, 282, 443, 4),
            (-123, 282, 427, 3.5),
            (-113, 277, 399, 1.9),
        ],
        6,
        12,
    )
    p.emit("十 · 右手与帕")
    p = Sculpture()
    p.orb(rat, -124, 207, 277, 21.91, 16.3, 14.44, 36, 2.7)
    p.orb(clay, -106, 216, 280, 12.4, 12.68, 9.11, 32, 3.3)
    p.cord(rat, [(-108, 216, 279, 9.6), (-100, 222, 280, 6.95), (-92, 225, 282, 2.61)], 5, 18)
    p.orb(patina, -92, 225, 282, 2.5, 2.4, 1.9)
    for s in (-1, 1):
        p.orb(rat, -111, 215 + s * 7.73, 272, 4.96, 2.91, 5.171)
        p.orb(patina, -110, 215 + s * 9.61, 271.51, 3.17, 1.47, 3.068)
        p.orb(ink, -101, 220 + s * 7.137, 278.24, 1.46, 1.26, 1.36)
        p.orb(clay, -124 + s * 9, 219, 287, 5.62, 6.71, 3.49)
        for k in range(3):
            p.orb(patina, -121 + s * 9 + k * 2, 223, 289, 1.42, 3.28, 1.44, 12)
    p.cord(
        patina,
        [
            (-135, 198, 275, 2.31),
            (-145, 197, 280, 2.11),
            (-149, 207, 286, 1.56),
            (-151, 224, 299, 1.31),
            (-146, 238, 311, 0.69),
        ],
        5,
    )
    # Small torn contours in the grey-brown modelling of the mouse.
    for j in range(23):
        t0 = 270 + 0.58 * j
        path = []
        for k in range(10):
            x = -129 + k * 1.5 + j * 0.09 + 2.37 * cos(j)
            t = t0 + 1.09 * sin(k * 0.57 + j)
            y = 207 + 16.3 * sqrt(
                max(0.0, 1 - ((x + 124 - 2.7 * (t - 277) / 14.44) / 21.91) ** 2 - ((t - 277) / 14.44) ** 2)
            )
            path.append((x, y, t, 0.06 + 0.25 * sin(pi * k / 9)))
        p.cord(rat if j % 3 else clay, path, 2, 6)
    for s in (-1, 1):
        for i in range(3):
            p.cord(
                clay,
                [
                    (-97, 225 + s * 3, 282, 0.32),
                    (-96, 225 + s * 6, 281 + i, 0.254),
                    (-96 - i * 2, 225 + s * 10, 279 + i * 2, 0.061),
                ],
                4,
                6,
            )
    p.emit("十一 · 伏鼠")


def seat():
    p = Sculpture()
    for s in (-1, 1):
        for i in range(3):
            p.cord(
                [lining, powder, forest][i],
                [
                    (*cloth(x * s, t + 21 * i, 3.2), w)
                    for x, t, w in (
                        (177, 788, 4),
                        (149, 838, 8),
                        (131, 869, 11),
                        (86, 907, 9),
                        (26, 929, 5),
                        (4, 936, 1.7),
                    )
                ],
                7,
                18,
            )
    p.loft(
        [
            [(w * sin(a), 48 + d * cos(a), t) for a in circle(128)]
            for t, w, d in (
                (943, 201, 215),
                (952, 228, 218),
                (965, 229, 222),
                (977, 211, 203),
                (990, 228, 217),
                (1000, 228, 217),
            )
        ],
        plinth,
    )
    p.emit("十二 · 衣摆与展座")


def photography():
    from shared.blender.exhibit import studio_world

    studio_world(scene, strength=1.32)
    # The curved sweep keeps the horizon out of the portrait.
    ground = bpy.data.materials.new("中性暖灰 · 无缝背景")
    ground.use_nodes = True
    ground.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.342, 0.326, 0.29, 1)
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
                for a in (0.461 + (tau - 1.138) * i / 168 for i in range(169))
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

    lamp("柔光 · 侧窗", (-1.64, -1.76, 2.59), 107, 1.34, (1, 0.875, 0.768))
    lamp("柔光 · 反射", (1.83, -1.53, 1.7), 41, 1.9, (0.775, 0.882, 1))
    lamp("逆光 · 衣缘", (0.64, 0.91, 2.42), 84, 1.51, (1, 0.893, 0.716))

    lamp("柔光 · 前庭", (-0.15, -1.87, 0.634), 18, 1.12, (1, 0.91, 0.81))

    def camera(name, loc, aim, lens):
        data = bpy.data.cameras.new(name)
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        data.lens, data.sensor_fit = lens, "VERTICAL"
        return ob

    main = camera("正面", (0.06, -5.7, 1.17), (0, -0.108, 0.826), 69)
    camera("侧望", (-2.48, -4.37, 1.57), (0, -0.09, 0.84), 61)
    camera("面相", (0.22, -1.94, 1.546), (0.013, -0.117, 1.438), 84)
    camera("捧鼠", (-0.98, -1.58, 1.48), (-0.135, -0.37, 1.137), 79)
    camera("裙饰", (0.16, -2, 0.655), (0, -0.42, 0.487), 55)
    camera("衣背", (2.93, 0.409, 1.265), (0, -0.09, 0.82), 35)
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
        (900, 1300) if "--preview" in sys.argv else (2070, 2990)
    )


def build():
    portrait()
    body()
    apron()
    sleeves()
    hands()
    seat()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
