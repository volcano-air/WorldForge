"""祈年殿与祈谷坛 | WorldForge 建筑馆。计量单位米，南向为 -Y。

按现状外观独立创作。屋面曲线、彩画、匾字与雕饰是几何拟写，详见 README。
"""

import sys
from math import cos, sin, pi, tau, sqrt, radians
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
scene["exhibit_title"] = "北京天坛 · 祈年殿"
scene["source_note"] = "祈谷坛顶面 5.20 m，宝顶 36.80 m。按现存外观艺术建模，非实测成果。"
DECK = 5.2
BAY = tau / 12
# 柱圈、檐口、瓦面起止标高、瓦垄分段与斗拱分攒，均以坛面为零点。
TIERS = (
    (12.28, 15.10, 7.80, 10.26, 9.85, 324, 84),
    (10.03, 12.90, 13.85, 6.91, 16.25, 288, 72),
    (6.64, 9.72, 20.89, 1.18, 27.13, 216, 60),
)


def group(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def finish(name, rgb, roughness, metal=0.0, scale=12.0, variation=0.11, coat=0.0):
    """Linear albedo. Very fine mottling and broken gloss, no external images."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    nodes, connect = mat.node_tree.nodes, mat.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = roughness
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Coat Roughness"].default_value = 0.24
    tex = nodes.new("ShaderNodeTexCoord")
    tex.location = (-850, 120)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-650, 120)
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 3.2
    noise.inputs["Roughness"].default_value = 0.65
    connect(tex.outputs["Object"], noise.inputs["Vector"])
    color = nodes.new("ShaderNodeValToRGB")
    color.location = (-400, 230)
    for element, k, t in zip(color.color_ramp.elements, (-1, 1), (0.24, 0.76)):
        element.position = t
        element.color = (*(v * (1 + k * variation) for v in rgb), 1)
    connect(noise.outputs["Fac"], color.inputs[0])
    connect(color.outputs[0], bs.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-360, -100)
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.015 / scale
    connect(noise.outputs["Fac"], bump.inputs["Height"])
    connect(bump.outputs[0], bs.inputs["Normal"])
    return mat


red = finish("大漆 · 朱砂", (0.323, 0.028, 0.013), 0.39, coat=0.18)
wine = finish("木胎 · 深绛", (0.193, 0.016, 0.009), 0.52)
persimmon = finish("连檐 · 丹", (0.58, 0.092, 0.032), 0.44)
shadow = finish("格心 · 内影", (0.023, 0.015, 0.011), 0.74)
gold = finish("鎏金 · 宝顶与匾额", (0.942, 0.467, 0.069), 0.345, 0.79, 7.0, 0.12, 0.08)
leaf = finish("贴金 · 纹样", (0.902, 0.529, 0.084), 0.415, 0.39, 26.0)
brass = finish("金铜 · 暗部", (0.44, 0.182, 0.035), 0.42, 0.68)
jade = finish("石绿", (0.013, 0.235, 0.166), 0.51)
cyan = finish("二绿", (0.035, 0.462, 0.351), 0.49)
mint = finish("粉青", (0.36, 0.723, 0.582), 0.49)
ink = finish("群青", (0.015, 0.059, 0.275), 0.49)
blue = finish("石青", (0.014, 0.086, 0.326), 0.51)
deep = finish("靛蓝", (0.007, 0.025, 0.087), 0.53)
lapis = finish("匾心 · 宝蓝髹漆", (0.004, 0.026, 0.356), 0.38, coat=0.17)
glaze = [
    finish("霁蓝琉璃 · " + tag, (0.010 * k, 0.038 * k, 0.120 * k), 0.354, 0.10, 5.6, 0.27, 0.21)
    for tag, k in (("筒瓦", 1.0), ("板瓦", 0.72), ("瓦当", 1.27), ("博脊", 0.84))
]
stone = finish("青白石柱础", (0.50, 0.49, 0.445), 0.69, scale=7.0)
slate = finish("殿内墁地", (0.088, 0.082, 0.072), 0.68, scale=4.0)
framing = group("01  殿身 · 楠木柱网与天花")
openings = group("02  殿身 · 明间格扇与次间槛窗")
roofs = [group(f"0{i + 3}  {name}檐 · 彩画、斗拱与琉璃") for i, name in enumerate("下中上")]
trim = group("06  正南匾额与鎏金宝顶")


def polar(r, z, a):
    return (r * sin(a), r * cos(a), z)


def spline(points, steps=5):
    """Uniform Catmull–Rom through the control points, including brush width."""
    p = [points[0], *points, points[-1]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for j in range(steps):
            t = j / steps
            out.append(
                tuple(
                    b0
                    + 0.5
                    * t
                    * ((c0 - a0) + t * ((2 * a0 - 5 * b0 + 4 * c0 - d0) + t * (-a0 + 3 * b0 - 3 * c0 + d0)))
                    for a0, b0, c0, d0 in zip(a, b, c, d)
                )
            )
    return out + [points[-1]]


class Parts:
    """Batch in local (east, outward, height). Instance identical bays around Z."""

    def __init__(self):
        self.v, self.f, self.materials, self.ids, self.smooth = [], [], [], [], []

    def face(self, indices, mat, smooth=False):
        self.f.append(indices)
        if mat not in self.materials:
            self.materials.append(mat)
        self.ids.append(self.materials.index(mat))
        self.smooth.append(smooth)

    def sheet(self, rows, mat, wrap=False, caps=False, smooth=False):
        n, start = len(rows[0]), len(self.v)
        for row in rows:
            self.v.extend(row)
        end = start + n * (len(rows) - 1)
        for i in range(start, end, n):
            for j in range(n if wrap else n - 1):
                a, b = i + j, i + (j + 1) % n
                self.face((a, b, b + n, a + n), mat, smooth)
        if caps:
            self.face(tuple(reversed(range(start, start + n))), mat)
            self.face(tuple(range(end, end + n)), mat)

    def box(self, mat, x, r, z, w, d, h, rise=0, angle=0):
        c, s = cos(angle), sin(angle)
        rows = [
            [
                (
                    c * (x + i * w / 2) + s * (r + j * d / 2),
                    c * (r + j * d / 2) - s * (x + i * w / 2),
                    z + k * h / 2 + j * rise / 2,
                )
                for i, j in ((-1, 1), (1, 1), (1, -1), (-1, -1))
            ]
            for k in (-1, 1)
        ]
        self.sheet(rows, mat, True, True)

    def relief(self, mat, pts, r, depth, angle=0):
        """Extrusion of an XZ polygon in the direction of the viewer."""
        c, s = cos(angle), sin(angle)
        self.sheet(
            [[(x * c + d * s, d * c - x * s, z) for x, z in pts] for d in (r, r + depth)], mat, True, True
        )

    def disk(self, mat, x, r, z, w, d, h, n=16, angle=0):
        self.relief(mat, [(x + w * cos(tau * i / n), z + h * sin(tau * i / n)) for i in range(n)], r, d, angle)

    def lathe(self, mat, profile, n=192, x=0, r=0, smooth=True, caps=True):
        circle = [(sin(j * tau / n), cos(j * tau / n)) for j in range(n)]
        self.sheet(
            [[(x + w * u, r + w * v, z) for u, v in circle] for w, z in profile], mat, True, caps, smooth
        )

    def band(self, mat, r, z, h, d=0.16, n=240):
        self.lathe(
            mat,
            [(r - d, z - h / 2), (r, z - h / 2), (r, z + h / 2), (r - d, z + h / 2), (r - d, z - h / 2)],
            n,
            smooth=False,
            caps=False,
        )

    def stroke(self, mat, path, mapper, steps=3):
        """Draw a tapered stroke on a curved or planar ground."""
        samples = spline(path, steps)
        rows = []
        for i, (x, z, w) in enumerate(samples):
            a, b = samples[max(0, i - 1)], samples[min(i + 1, len(samples) - 1)]
            dx, dz = b[0] - a[0], b[1] - a[1]
            k = w / max(sqrt(dx * dx + dz * dz), 1e-7)
            rows.append([mapper(x + dz * k, z - dx * k), mapper(x - dz * k, z + dx * k)])
        self.sheet(rows, mat)

    def emit(self, name, col, count=1, offset=0, bevel=0, angles=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x, -r, z + DECK) for x, r, z in self.v], [], self.f)
        for mat in self.materials:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", self.ids)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        if angles is None:
            angles = [offset + j * tau / count for j in range(count)]
        for a in angles:
            obj = bpy.data.objects.new(name, mesh)
            col.objects.link(obj)
            obj.rotation_euler.z = a
            if bevel:
                mod = obj.modifiers.new("边棱微倒角", "BEVEL")
                mod.width, mod.segments, mod.harden_normals = bevel, 2, True
        return obj


def tile_roof(level):
    """Separate pan and cap sections. Both diminish in width towards the apex."""
    pier, edge, z0, neck, z1, ribs, _ = TIERS[level]
    col = roofs[level]
    run = edge - neck

    def height(t):
        curve = (0.59 * t + 0.41 * t * t) if level < 2 else (0.49 * t + 0.31 * t * t + 0.20 * t**4)
        return z0 + (z1 - z0) * curve

    base = Parts()
    profile = [(edge - run * j / 36, height(j / 36) - 0.044) for j in range(37)]
    soffit = [(r, z - 0.257) for r, z in profile]
    base.lathe(deep, list(reversed(soffit)) + profile + [soffit[-1]], 360, smooth=False, caps=False)
    base.band(persimmon, edge - 0.038, z0 - 0.228, 0.29, 0.30)
    base.band(wine, edge - 0.080, z0 - 0.39, 0.055, 0.26)
    base.band(glaze[1], edge - 0.01, z0 - 0.085, 0.09, 0.13)
    base.band(jade, edge - 0.95, z0 - 0.31, 0.29, 0.29)
    base.band(leaf, edge - 0.941, z0 - 0.37, 0.026, 0.026)
    base.emit("连檐、望板与挑檐枋", col)

    q = Parts()
    # A shallow shoulder at each overlap catches a thin line of light.
    pitch = tau / ribs
    courses = (15, 18, 28)[level]
    for k in range(ribs // 12):
        a = (k - 0.5 * (ribs // 12 - 1)) * pitch
        pans, caps = [], []
        for i in range(courses):
            for u, lip in ((0, 0.014), (0.14, 0.011), (0.92, 0), (0.996, -0.005)):
                t = (i + u) / courses
                r, z = edge - run * t, height(t) + lip
                scale = r / edge
                pans.append(
                    [
                        polar(r, z + (0.039 * scale * (j / 3) ** 2), a + (0.5 + 0.12 * j) * pitch)
                        for j in range(-3, 4)
                    ]
                )
                caps.append(
                    [
                        polar(
                            r,
                            z + (0.024 + 0.086 * sin(j * pi / 8)) * scale,
                            a + 0.267 * pitch * cos(j * pi / 8),
                        )
                        for j in range(9)
                    ]
                )
        q.sheet(pans, glaze[1], smooth=True)
        q.sheet([list(reversed(row)) for row in caps], glaze[2 if k % 3 == 2 else 0], smooth=True)
        # The pendant sits between, and lower than, the round antefixes.
        q.relief(
            glaze[0],
            [
                (-0.127, z0 + 0.032),
                (-0.117, z0 - 0.069),
                (-0.068, z0 - 0.100),
                (0, z0 - 0.149),
                (0.068, z0 - 0.100),
                (0.117, z0 - 0.069),
                (0.127, z0 + 0.032),
            ],
            edge - 0.09,
            0.19,
            a + pitch / 2,
        )
        for d, h, r, mat in (
            (-0.045, 0.151, 0.094, glaze[0]),
            (0.105, 0.015, 0.080, glaze[2]),
            (0.120, 0.008, 0.066, glaze[1]),
        ):
            q.disk(mat, 0, edge + d, z0 + 0.039, r, h, r, 20, a)
        for j in range(6):
            b = j * pi / 3
            q.disk(
                glaze[2], 0.037 * cos(b), edge + 0.127, z0 + 0.039 + 0.037 * sin(b), 0.016, 0.008, 0.015, 7, a
            )
        q.disk(glaze[2], 0, edge + 0.129, z0 + 0.039, 0.019, 0.012, 0.019, 9, a)
        q.disk(glaze[2], 0, edge + 0.096, z0 - 0.05, 0.056, 0.012, 0.038, 10, a + pitch / 2)
        q.disk(glaze[1], 0, edge + 0.108, z0 - 0.05, 0.041, 0.006, 0.025, 10, a + pitch / 2)
        # Yellow tile nails just inboard of the lip.
        q.lathe(
            leaf,
            [(0.034, z0 + 0.13), (0.032, z0 + 0.172), (0.017, z0 + 0.193)],
            8,
            (edge - 0.12) * sin(a),
            (edge - 0.12) * cos(a),
        )
        q.box(jade, 0, edge - 0.67, z0 - 0.324, 0.135, 1.17, 0.145, -0.27, a)
        q.box(mint, 0, edge - 0.079, z0 - 0.46, 0.136, 0.018, 0.143, angle=a)
        q.box(cyan, 0, edge - 0.066, z0 - 0.46, 0.091, 0.015, 0.095, angle=a)
        q.box(leaf, 0, edge - 0.055, z0 - 0.46, 0.039, 0.014, 0.039, angle=a)
        q.disk(jade, 0, edge - 0.835, z0 - 0.456, 0.078, 0.23, 0.079, 10, a + pitch / 2)
        q.disk(mint, 0, edge - 0.604, z0 - 0.456, 0.057, 0.012, 0.057, 10, a + pitch / 2)
    q.emit("收分筒板瓦、花头瓦当、滴水与飞椽", col, 12)

    if level < 2:
        b = Parts()
        b.lathe(
            glaze[3],
            [
                (neck + 0.13, z1 - 0.15),
                (neck + 0.13, z1 + 0.06),
                (neck + 0.075, z1 + 0.135),
                (neck + 0.045, z1 + 0.55),
                (neck + 0.006, z1 + 0.68),
                (neck - 0.34, z1 + 0.68),
                (neck - 0.34, z1 - 0.15),
                (neck + 0.13, z1 - 0.15),
            ],
            caps=False,
        )
        for offset, d in ((0.017, 0.158), (0.136, 0.097), (0.48, 0.088), (0.582, 0.042), (0.658, 0.02)):
            b.band(glaze[0], neck + d, z1 + offset, 0.065, 0.12)
        b.emit("琉璃博脊", col)
        joints = Parts()
        for j in range(10):
            a = j * BAY / 10
            joints.box(glaze[1], 0, neck + 0.056, z1 + 0.314, 0.014, 0.013, 0.30, angle=a)
        joints.emit("博脊分缝", col, 12)


BEAMS = ((4.75, 6.37), (10.50, 11.81), (16.90, 18.34))


def dougong(level):
    pier, edge, eave, _, _, _, count = TIERS[level]
    lo, base = BEAMS[level]
    col = roofs[level]
    trimwork = Parts()
    trimwork.band(ink, pier + 0.37, base + 0.065, 0.135, 0.72)
    trimwork.band(leaf, pier + 0.378, base + 0.009, 0.022, 0.025)
    trimwork.band(deep, pier + 0.14, (base + eave + 0.65) / 2, eave + 0.65 - base, 0.37)
    trimwork.band(deep, edge - 1.06, eave - 0.30, 0.43, 0.38)
    trimwork.band(cyan, edge - 1.025, eave - 0.458, 0.064, 0.26)
    trimwork.band(leaf, edge - 1.012, eave - 0.498, 0.018, 0.19)
    trimwork.emit("平板枋、垫板与外拽枋", col)
    # Profile through the upturned arms of a transverse gong.
    arm = [
        (-1, 1),
        (-1, 0.39),
        (-0.87, 0.39),
        (-0.81, 0.16),
        (-0.72, 0.16),
        (-0.61, 0),
        (0.61, 0),
        (0.72, 0.16),
        (0.81, 0.16),
        (0.87, 0.39),
        (1, 0.39),
        (1, 1),
    ]
    q = Parts()
    steps = 3 + level
    rise = (eave - 0.49 - base - 0.13) / steps
    run = (edge - pier - 1.34) / steps
    for k in range(count // 12):
        a = BAY / 2 - k * tau / count
        main = k == 0
        hue = jade if main else ink
        for i in range(steps):
            z = base + 0.13 + i * rise
            r = pier + 0.21 + i * run
            w = (0.373 if main else 0.302) + i * 0.029
            # Square bearing block with a splayed underside.
            h = rise * 0.38
            for side in (-1, 1) if i else (0,):
                x = 0.195 * side
                for size, zc, hh, ma in (
                    (0.186, z + h * 0.235, 0.47 * h, jade),
                    (0.242, z + h * 0.733, 0.55 * h, hue),
                    (0.246, z + h * 0.53, 0.015, leaf),
                ):
                    q.box(ma, x, r, zc, size, 0.248, hh, angle=a)
            for d, scale, ma in ((0.16, 1, leaf), (0.17, 0.89, hue)):
                q.relief(
                    ma,
                    [(x * w * scale, z + h + rise * 0.59 * (0.50 + (y - 0.50) * scale)) for x, y in arm],
                    r - 0.16,
                    d + 0.16,
                    a,
                )
            # Interlocking radial arm, angled tail, gold borders and inlaid end.
            tip = r + run + 0.12
            length = tip - pier + 0.09
            for width, height, mat in (
                (0.197, rise * 0.54, leaf),
                (0.199, rise * 0.45, jade if i % 2 else blue),
            ):
                q.box(mat, 0, tip - length / 2, z + rise * 0.718, width, length, height, angle=a)
            q.box(hue, 0, tip + 0.007, z + rise * 0.715, 0.162, 0.025, rise * 0.421, angle=a)
            q.disk(mint, 0, tip + 0.022, z + rise * 0.72, 0.028, 0.009, 0.028, 8, a)
            if i < steps - 1:
                q.box(hue, 0, tip - 0.113, z + rise * 0.86, 0.598, 0.219, rise * 0.24, angle=a)
                q.box(mint, 0, tip - 0.113, z + rise * 0.969, 0.59, 0.222, 0.012, angle=a)
            if i >= 1:
                q.box(hue, 0, r - 0.09, z + 0.025, 0.139, 0.72, 0.116, -0.11, a)
        for s in (-1, 1):
            q.box(jade, s * 0.24, edge - 1.21, eave - 0.447, 0.22, 0.34, 0.176, angle=a)
        if main:
            q.box(jade, 0, edge - 1.115, eave - 0.43, 0.31, 1.12, 0.308, -0.215, a)
            q.box(mint, 0, edge - 0.537, eave - 0.536, 0.287, 0.061, 0.264, angle=a)
            q.box(jade, 0, edge - 0.497, eave - 0.536, 0.244, 0.031, 0.222, angle=a)
            q.disk(leaf, 0, edge - 0.475, eave - 0.536, 0.047, 0.01, 0.047, 10, a)
    q.emit("柱头科与平身科 · 斗、拱、翘", col, 12)


def painted_animal(q, mapper, bird):
    """Original gold linework in a unit square. Facing right."""

    def draw(path, mat=leaf, step=3):
        def inlay(u, v):
            x, d, z = mapper(u, v)
            pad = 0.002 if mat is not leaf else 0
            return x, d + pad, z

        q.stroke(mat, [(x, z, w * 0.76) for x, z, w in path], inlay, step)

    if bird:
        draw(
            [
                (0.02, 0.26, 0.008),
                (0.28, 0.34, 0.04),
                (0.53, 0.45, 0.082),
                (0.72, 0.48, 0.088),
                (0.79, 0.64, 0.045),
                (0.76, 0.76, 0.041),
                (0.83, 0.82, 0.058),
                (0.94, 0.77, 0.005),
            ]
        )
        for i in range(6):
            draw(
                [
                    (0.67, 0.47, 0.041),
                    (0.53 - i * 0.046, 0.80 - i * 0.051, 0.023),
                    (0.23 - i * 0.03, 0.974 - i * 0.084, 0.002),
                ]
            )
            draw(
                [
                    (0.67, 0.44, 0.026),
                    (0.57 + i * 0.051, 0.32, 0.017),
                    (0.51 + i * 0.061, 0.16 + i * 0.02, 0.002),
                ]
            )
        for i in range(3):
            draw(
                [
                    (0.56, 0.46, 0.027),
                    (0.31, 0.21 + i * 0.132, 0.02),
                    (0.12, 0.06 + i * 0.15, 0.014),
                    (0.03, 0.10 + i * 0.15, 0.012),
                    (0.101, 0.15 + i * 0.15, 0.006),
                ]
            )
            draw(
                [
                    (0.81, 0.831, 0.009),
                    (0.70, 0.86 + i * 0.03, 0.014),
                    (0.64 - i * 0.063, 0.98 - i * 0.04, 0.002),
                ]
            )
        draw([(0.816, 0.821, 0.014), (0.84, 0.818, 0.014)], deep)
    else:
        draw(
            [
                (0.035, 0.81, 0.003),
                (0.076, 0.65, 0.02),
                (0.251, 0.66, 0.041),
                (0.34, 0.53, 0.05),
                (0.18, 0.24, 0.053),
                (0.22, 0.13, 0.051),
                (0.408, 0.21, 0.052),
                (0.57, 0.53, 0.057),
                (0.736, 0.42, 0.06),
                (0.87, 0.2, 0.061),
                (0.91, 0.37, 0.062),
                (0.83, 0.6, 0.055),
                (0.747, 0.68, 0.06),
                (0.788, 0.80, 0.064),
                (0.919, 0.778, 0.031),
                (0.94, 0.741, 0.01),
            ],
            step=6,
        )
        for j, (x, z, dx, dz) in enumerate(
            (
                (0.293, 0.58, 0.23, 0.23),
                (0.38, 0.19, 0.18, -0.088),
                (0.745, 0.44, -0.14, -0.24),
                (0.871, 0.48, 0.065, 0.107),
            )
        ):
            draw([(x, z, 0.022), (x + dx * 0.43, z + dz, 0.024), (x + dx, z + dz, 0.017)])
            for k in (-1, 0, 1):
                draw(
                    [
                        (x + dx, z + dz, 0.013),
                        (x + dx + 0.047 * k, z + dz + 0.052, 0.009),
                        (x + dx + 0.06 * k, z + dz + 0.11, 0.002),
                    ]
                )
        for j in range(3):
            draw(
                [
                    (0.795, 0.806, 0.017),
                    (0.703, 0.83 + 0.037 * j, 0.017),
                    (0.64, 0.822 + 0.048 * j, 0.018),
                    (0.51, 0.98 - 0.051 * j, 0.002),
                ]
            )
        draw([(0.777, 0.801, 0.015), (0.803, 0.804, 0.013)], deep)
        draw([(0.928, 0.757, 0.008), (0.86, 0.611, 0.008), (0.697, 0.603, 0.008), (0.652, 0.56, 0.001)])
        draw([(0.056, 0.58, 0.004), (0.122, 0.47, 0.012), (0.063, 0.404, 0.012), (0.097, 0.357, 0.002)])
        for j in range(9):
            x = 0.404 + 0.025 * j
            z = 0.208 + 0.355 * sin(0.14 * j)
            draw([(x - 0.01, z, 0.005), (x + 0.022, z - 0.03, 0.001)], brass)


def paintings(level):
    pier = TIERS[level][0]
    r = pier + 0.31
    col = roofs[level]
    lo, hi = BEAMS[level]
    frame, q = Parts(), Parts()
    frame.band(jade, r, (lo + hi) / 2, hi - lo, 0.64)
    for z in (lo + 0.016, hi - 0.02):
        frame.band(leaf, r + 0.028, z, 0.036, 0.072)
    # All outer contours and gilded strokes follow the curved timber.
    width = pier * BAY

    def wrap(x, z, d):
        return polar(r + d, z, x / pier)

    def stripe(z, h, w, bg, fg, kind):
        frame.band(bg, r + 0.008, z, h, 0.029)

        def lozenge(x, wide, ht, fill, d):
            q.sheet(
                [
                    [
                        wrap(x + s * wide / 2 - 0.068 * (1 - abs(t)) * s, z + t * ht / 2, d)
                        for s in (i / 14 for i in range(-14, 15))
                    ]
                    for t in (-1.0, 0.0, 1.0)
                ],
                fill,
            )

        for k, (dw, dh, m) in enumerate(
            ((0.097, 0.95, mint), (0.05, 0.905, fg), (0.014, 0.849, leaf), (0, 0.81, fg))
        ):
            lozenge(0, w + dw, h * dh, m, 0.011 + k * 0.004)
        for sign in (-1, 1):

            def center(x, v):
                return wrap(sign * (x * 0.457 - 0.480) * w, z + (v - 0.5) * h * 0.715, 0.035)

            painted_animal(q, center, kind)
            if level != 2 or h > 0.7:
                x0 = sign * w * 0.698
                lozenge(x0, w * 0.341, h * 0.919, mint, 0.013)
                lozenge(x0, w * 0.322, h * 0.865, bg, 0.019)

                def side(x, v):
                    return wrap(x0 + sign * (x - 0.5) * w * 0.239, z + (v - 0.5) * h * 0.72, 0.04)

                painted_animal(q, side, not kind)
            for j in range(2):
                x0 = sign * width * (0.410 + j * 0.036)
                q.sheet(
                    [[wrap(x0 + u, z + t * h, 0.033) for u in (-0.022, 0.022)] for t in (-0.49, 0.49)], leaf
                )
            for turn in (-1, 1):

                def volute(u, v):
                    return wrap(sign * width * (0.353 + u * 0.046), z + turn * h * (0.247 + v * 0.118), 0.049)

                q.stroke(
                    leaf,
                    [
                        (-0.89, 0.82, 0.055),
                        (-0.32, 0.42, 0.079),
                        (-0.21, -0.53, 0.064),
                        (0.24, -0.57, 0.074),
                        (0.41, 0.12, 0.052),
                        (0.13, 0.49, 0.056),
                        (0.056, 0.04, 0.038),
                    ],
                    volute,
                    5,
                )
                q.stroke(
                    mint,
                    [(-0.92, 0.92, 0.039), (-0.54, 0.88, 0.041), (0.39, 0.82, 0.046), (0.73, 0.24, 0.028)],
                    volute,
                    3,
                )
            x0 = sign * width * 0.428
            for j in range(7):
                a = tau * j / 7.0
                q.stroke(
                    leaf,
                    [
                        (x0, z, 0.014),
                        (x0 + 0.058 * cos(a), z + h * 0.123 * sin(a), 0.023),
                        (x0 + 0.096 * cos(a), z + h * 0.196 * sin(a), 0.002),
                    ],
                    lambda x, v: wrap(x, v, 0.047),
                )

    if level == 0:
        stripe(lo + 0.339, 0.61, width * 0.358, blue, jade, True)
        stripe(hi - 0.387, 0.731, width * 0.358, jade, ink, False)
        frame.band(persimmon, r + 0.02, lo + 0.773, 0.25, 0.04)
        for k in range(6):

            def band_dragon(x, v):
                return wrap(width * ((x + k) / 6 - 0.5), lo + 0.765 + (v - 0.5) * 0.229, 0.037)

            painted_animal(q, band_dragon, False)
    else:
        stripe(
            (lo + hi) * 0.5,
            hi - lo - 0.075,
            width * 0.39,
            blue if level == 1 else jade,
            jade if level == 1 else ink,
            level == 1,
        )
    for i in range(12):
        x = width * ((i + 0.5) / 12 - 0.5)
        for sign in (-1, 1):
            q.stroke(
                leaf,
                [
                    (x - 0.086, hi + 0.068 + sign * 0.035, 0.004),
                    (x, hi + 0.089 + sign * 0.035, 0.01),
                    (x + 0.086, hi + 0.068 + sign * 0.035, 0.005),
                ],
                lambda u, v: wrap(u, v, 0.077),
            )
    frame.emit("弧形额枋与金线", col)
    q.emit("和玺彩画 · 枋心龙凤与找头", col, 12)
    b = Parts()
    b.box(deep, 0, r - 0.035, (lo + hi) / 2, 0.46, 0.25, hi - lo + 0.03)
    b.box(jade, 0, r + 0.10, (lo + hi) / 2, 0.404, 0.039, hi - lo - 0.068)
    for s in (-1, 1):
        b.box(leaf, s * 0.175, r + 0.124, (lo + hi) / 2, 0.019, 0.019, hi - lo - 0.104)
        b.disk(leaf, 0, r + 0.124, (lo + hi) / 2 + s * 0.26, 0.137, 0.02, 0.137)
        b.disk(ink, 0, r + 0.144, (lo + hi) / 2 + s * 0.26, 0.119, 0.02, 0.119)
        b.disk(leaf, 0, r + 0.164, (lo + hi) / 2 + s * 0.26, 0.057, 0.018, 0.057)
    b.emit("箍头 · 贴金抱框", col, 12, BAY / 2, 0.003)


def facade():
    radius = TIERS[0][0]
    width = radius * BAY - 0.60

    def frame(q, x, z, w, h, lattice=True):
        # Molded lacquer stiles, gilded returns and the diagonal openwork.
        for s in (-1, 1):
            q.box(wine, x + s * w / 2, radius + 0.05, z, 0.099, 0.142, h + 0.094)
            q.box(wine, x, radius + 0.05, z + s * h / 2, w, 0.142, 0.096)
            for offset, ma in ((0.036, persimmon), (0.061, brass)):
                q.box(ma, x + s * (w / 2 - offset), radius + 0.122, z, 0.025, 0.037, h - 0.01)
                q.box(ma, x, radius + 0.122, z + s * (h / 2 - offset), w - 0.097, 0.037, 0.025)
            for t in (-1, 1):
                q.box(
                    leaf,
                    x + s * w / 2,
                    radius + 0.136,
                    z + t * (h / 2 - min(0.145, h * 0.164)),
                    0.086,
                    0.029,
                    min(0.29, h * 0.328),
                )
                q.box(leaf, x + s * (w / 2 - 0.133), radius + 0.136, z + t * h / 2, 0.266, 0.029, 0.088)
                q.disk(
                    brass,
                    x + s * (w / 2 - 0.011),
                    radius + 0.152,
                    z + t * (h / 2 - 0.025),
                    0.019,
                    0.014,
                    0.019,
                    9,
                )
        if not lattice:
            q.box(wine, x, radius + 0.007, z, w, 0.083, h)
            for sy in (-1, 1):
                for sx in (-1, 1):
                    q.stroke(
                        brass,
                        [
                            (0.04, 0.03, 0.015),
                            (0.21, 0.10, 0.025),
                            (0.28, 0.017, 0.027),
                            (0.25, -0.029, 0.016),
                            (0.22, -0.01, 0.006),
                        ],
                        lambda u, v: (x + sx * u, radius + 0.054, z + sy * v),
                    )
            q.disk(leaf, x, radius + 0.057, z, 0.052, 0.017, 0.052, 14)
            return
        # A second, recessed lattice is visible through the red grille.
        w, h = w - 0.072, h - 0.072
        nx, ny = max(5, round(w / 0.148)), max(3, round(h / 0.128))
        dx, dy = w / nx, h / ny
        for i in range(nx + 1):
            xx = x - w / 2 + i * dx
            q.box(wine, xx, radius - 0.019, z, 0.024, 0.071, h)
            for j in range(ny + 1):
                zz = z - h / 2 + j * dy
                q.disk(leaf, xx, radius + 0.073, zz, 0.018, 0.012, 0.018, 6)
                if i < nx and j < ny:
                    for sign in (-1, 1):
                        q.relief(
                            red,
                            [
                                (xx, zz + dy * (1 - sign) / 2 - 0.019),
                                (xx + dx, zz + dy * (1 + sign) / 2 - 0.019),
                                (xx + dx, zz + dy * (1 + sign) / 2 + 0.019),
                                (xx, zz + dy * (1 - sign) / 2 + 0.019),
                            ],
                            radius + 0.012,
                            0.061,
                        )
        for i in range(ny + 1):
            q.box(red, x, radius + 0.035, z - h / 2 + i * dy, w, 0.049, 0.022)

    for door in (True, False):
        subdivision = 4
        gap = width / subdivision
        rot = [-BAY, 0, BAY] if door else [k * BAY for k in range(2, 11)]
        # All panels stand on chords of the circle, not a flat bay tangent.
        q = Parts()
        q.box(red, 0, radius - 0.045, 0.502, gap, 0.154, 0.961)
        frame(q, 0, 2.499, gap - 0.244, 2.021)
        frame(q, 0, 1.183, gap - 0.244, 0.361, False)
        if door:
            frame(q, 0, 0.598, gap - 0.244, 0.57, False)
            q.box(leaf, 0, radius + 0.079, 0.19, gap - 0.189, 0.038, 0.034)
        else:
            q.box(red, 0, radius + 0.10, 0.492, gap, 0.135, 0.97)
            q.box(wine, 0, radius + 0.146, 0.967, gap, 0.20, 0.119)
        for s in (-1, 1):
            q.box(red, s * (gap / 2 - 0.061), radius - 0.015, 2.30, 0.128, 0.195, 2.87)
            q.box(red, 0, radius - 0.015, 2.50 + s * 1.119, gap, 0.196, 0.21)
        q.box(red, 0, radius - 0.025, 0.944, gap, 0.191, 0.122)
        q.box(red, 0, radius - 0.023, 1.39, gap, 0.195, 0.113)
        q.box(wine, 0, radius - 0.10, 0.119, gap, 0.49, 0.19)
        q.emit(
            "五抹格扇" if door else "三抹槛窗",
            openings,
            angles=[a + (j - 1.5) * gap / radius for a in rot for j in range(4)],
        )
    q = Parts()
    gap = width / 3
    frame(q, 0, 4.211, gap - 0.26, 0.671)
    for s in (-1, 1):
        q.box(red, s * (gap / 2 - 0.064), radius - 0.022, 4.207, 0.137, 0.204, 1.063)
        q.box(red, 0, radius - 0.035, 4.207 + s * 0.438, gap, 0.221, 0.212)
    q.emit("横披窗", openings, angles=[k * BAY + j * gap / radius for k in range(12) for j in (-1, 0, 1)])
    q = Parts()
    for s in (-1, 1):
        q.box(red, s * 0.334, radius - 0.004, 2.37, 0.174, 0.244, 4.748)
    q.emit("贴柱门框", openings, 12, BAY / 2)


def timber():
    floor = Parts()
    floor.lathe(slate, [(12.24, -0.012), (12.24, 0.058)])
    floor.lathe(stone, [(1.16, 0.058), (1.16, 0.064)])
    floor.emit("墁地与殿心石", framing)
    for k, (n, a, h, w) in enumerate(
        ((12, BAY / 2, 6.37, 0.378), (12, BAY / 2, 11.81, 0.447), (4, pi / 4, 19.2, 0.60))
    ):
        r = TIERS[k][0] - (0, 0.235, 0.394)[k]
        q = Parts()
        q.lathe(stone, [(w * 1.23, 0.034), (w * 1.23, 0.127), (w * 1.11, 0.158), (w * 1.08, 0.183)], 40, 0, r)
        q.lathe(red, [(w, 0.174), (w, h * 0.33), (w * 0.968, h - 0.56), (w * 0.961, h + 0.174)], 48, 0, r)
        for z in (0.195, 0.28, h - 0.815, h - 0.667):
            q.lathe(
                brass,
                [(w + 0.005, z), (w + 0.016, z + 0.017), (w + 0.016, z + 0.041), (w + 0.005, z + 0.048)],
                48,
                0,
                r,
            )
        if k:
            # Gilt climbing tendrils on the inner columns.
            for j in range(7):
                for s in (-1, 1):
                    rows = []
                    for i in range(191):
                        v = i / 190
                        z = 0.40 + v * (h - 1.59)
                        d = w * (1 - 0.032 * max(0, (z - h * 0.33) / (h * 0.67 - 0.56))) + 0.002
                        a0 = tau * j / 7 + s * (0.28 + 0.213 * sin(z * 3.8))
                        rows.append([(sin(t) * d, r + d * cos(t), z) for t in (a0 - 0.023, a0 + 0.023)])
                    q.sheet(rows, leaf)
        q.emit(("檐柱", "金柱", "龙井柱")[k], framing, n, a)
    q = Parts()
    q.lathe(red, [(0.25, 12.76), (0.235, 18.55)], 32, 0, 6.47)
    q.emit("童柱", framing, angles=[BAY / 2 + i * BAY for i in range(12) if i % 3 != 1])
    q = Parts()
    for k, (r1, r2, h) in enumerate(((9.83, 12.37, 6.18), (6.47, 10.20, 12.73), (0.03, 6.78, 19.12))):
        q.band(deep, r2, h, 0.26, r2 - r1)
        for rad in (r1 + 0.09, r2 - 0.14, (r1 + r2) / 2):
            q.band(jade, rad, h - 0.175, 0.165, 0.137)
            q.band(leaf, rad - 0.028, h - 0.256, 0.022, 0.075)
        for i in range(60):
            q.box(ink, 0, (r1 + r2) * 0.5, h - 0.174, 0.11, r2 - r1, 0.128, angle=tau * i / 60)
    q.lathe(gold, [(0.82, 18.56), (1.68, 18.65), (2.22, 18.98)], 96)
    q.emit("内檐与天花 · 分圈示意", framing)


def calligraphy(q, distance):
    """Hand-constructed brush strokes, in a 100 by 100 writing square."""
    qi = [
        [(19, 8, 2), (30, 15, 7), (31, 24, 3)],
        [(6, 38, 2), (14, 39, 5), (36, 30, 6), (37, 34, 5), (23, 54, 4), (4, 72, 0.5)],
        [(25, 51, 4), (26, 62, 5), (25, 88, 5), (26, 96, 0.3)],
        [(31, 52, 1), (42, 59, 5), (42, 66, 1)],
        [(83, 6, 1), (78, 13, 6), (66, 19, 5), (49, 24, 2)],
        [(46, 20, 1), (51, 27, 5), (49, 54, 5), (44, 75, 4), (34, 92, 0.4)],
        [(50, 45, 3), (57, 46, 4), (87, 39, 5.5), (96, 41, 1)],
        [(71, 44, 4), (74, 50, 5), (74, 86, 5), (73, 98, 0.5)],
    ]
    nian = [
        [(31, 4, 2), (32, 11, 6), (25, 23, 5), (10, 40, 0.4)],
        [(27, 25, 2), (39, 25, 4), (72, 19, 5), (87, 20, 0.5)],
        [(29, 44, 2), (37, 45, 4), (68, 40, 5), (81, 42, 1)],
        [(24, 44, 2), (29, 50, 5), (30, 65, 4)],
        [(4, 69, 1), (12, 72, 5), (48, 66, 4), (83, 62, 5), (98, 65, 1)],
        [(49, 26, 3), (54, 31, 6), (53, 51, 5), (54, 88, 5), (52, 99, 0.3)],
    ]
    dian = [
        [(10, 13, 1), (16, 20, 4), (14, 58, 4), (8, 79, 3), (2, 91, 0.4)],
        [(16, 18, 3), (44, 11, 4), (48, 15, 4), (45, 30, 4)],
        [(16, 34, 3), (43, 30, 3.5), (49, 32, 0.5)],
        [(15, 51, 2), (23, 52, 3), (45, 48, 3.4), (51, 49, 0.3)],
        [(23, 37, 2), (26, 42, 3.5), (24, 68, 3)],
        [(39, 34, 1), (40, 42, 3.6), (38, 66, 3)],
        [(12, 70, 2), (19, 71, 3.6), (45, 66, 3.8), (51, 68, 0.2)],
        [(26, 75, 2), (24, 81, 4), (12, 94, 0.5)],
        [(35, 75, 0.4), (44, 81, 4), (46, 88, 1)],
        [(59, 13, 1), (61, 21, 4), (59, 33, 3), (51, 44, 0.4)],
        [(60, 15, 2), (76, 10, 4), (81, 12, 4), (80, 32, 3.6), (91, 33, 4), (96, 30, 0.4)],
        [(52, 52, 0.5), (59, 53, 4), (83, 45, 4.8), (85, 49, 3), (76, 69, 4), (63, 85, 3), (47, 95, 0.3)],
        [(57, 58, 0.7), (63, 67, 3), (76, 80, 4), (89, 88, 6), (99, 89, 0.4)],
    ]
    for i, letter in enumerate((qi, nian, dian)):
        for j, path in enumerate(letter):
            # Rounded sectional strokes with a brass shadow edge.
            samples = spline(path, 5)
            rows = []
            for k, (u, v, w) in enumerate(samples):
                a, b = samples[max(0, k - 1)], samples[min(k + 1, len(samples) - 1)]
                du, dv = b[0] - a[0], b[1] - a[1]
                t = max(0.45, w) * 0.0070 / max(0.001, sqrt(du * du + dv * dv))
                x, z = (u - 50) * 0.00665, 19.048 - i * 0.995 + (50 - v) * 0.00695
                rows.append(
                    [
                        (x + dv * t * s, distance + depth + 0.00045 * j, z + du * t * s)
                        for s, depth in (
                            (-1, 0.002),
                            (-1, 0.041),
                            (-0.76, 0.058),
                            (0.16, 0.063),
                            (0.84, 0.056),
                            (1, 0.038),
                            (1, 0.002),
                        )
                    ]
                )
            q.sheet(rows, gold, True, True, True)


def plaque():
    face, mid = 9.035, 18.053
    q = Parts()
    q.box(wine, 0, face - 0.188, mid, 2.77, 0.30, 4.00)
    q.box(lapis, 0, face - 0.046, mid, 2.16, 0.092, 3.38)
    for s in (-1, 1):
        q.box(gold, s * 1.086, face + 0.03, mid, 0.082, 0.153, 3.37)
        q.box(gold, 0, face + 0.03, mid + s * 1.651, 2.19, 0.153, 0.081)
        q.box(brass, s * 1.34, face + 0.007, mid, 0.43, 0.16, 4.08)
        q.box(brass, 0, face + 0.007, mid + s * 1.89, 2.62, 0.16, 0.397)
        q.box(gold, s * 1.525, face + 0.074, mid, 0.053, 0.096, 3.95)
        q.box(gold, 0, face + 0.077, mid + s * 2.075, 2.83, 0.098, 0.056)
        q.box(wine, s * 1.21, 7.70, 17.68, 0.118, 2.05, 0.16)
        q.box(wine, s * 1.09, 8.45, 19.48, 0.135, 0.58, 0.196)
    q.emit("青地金书 · 华带匾胎", trim, bevel=0.012)
    q = Parts()
    calligraphy(q, face + 0.001)
    q.emit("祈年殿 · 手写金字", trim)
    q = Parts()
    # Raised scroll and pearl frieze. Two dragons down either side,
    # two below, and a central frontal dragon flanked by a pair above.
    for s in (-1, 1):
        for j in range(15):
            z = mid + (j - 7) * 0.256
            q.disk(gold, s * 1.502, face - 0.081, z, 0.135, 0.184, 0.16, 16)
            q.disk(brass, s * 1.502, face + 0.102, z, 0.092, 0.026, 0.118, 16)
            q.disk(gold, s * 1.524, face + 0.128, z, 0.058, 0.051, 0.081, 12)
        for j in range(-6, 7):
            x = j * 0.226
            q.disk(gold, x, face - 0.045, mid + s * 2.033, 0.135, 0.163, 0.127)
            q.disk(brass, x, face + 0.12, mid + s * 2.033, 0.099, 0.027, 0.084)
            q.disk(gold, x, face + 0.148, mid + s * 2.033, 0.043, 0.039, 0.056)
        q.disk(gold, s * 1.717, face - 0.13, mid + 1.908, 0.309, 0.225, 0.221, 28)
        q.disk(brass, s * 1.717, face + 0.097, mid + 1.908, 0.249, 0.035, 0.165)
        q.disk(gold, s * 1.769, face + 0.13, mid + 1.912, 0.153, 0.087, 0.128)
        for t in (-1, 1):
            for vertical in (False, True):

                def place(u, v):
                    if vertical:
                        return s * (1.335 + v * 0.185), mid + t * (0.062 + u * 1.724)
                    return s * (0.13 + u * 1.311), mid + t * (1.89 + v * 0.167)

                spine = []
                for i in range(75):
                    u = i / 74.0
                    x, z = place(u, 0.59 * sin(5 * pi * u))
                    w = 0.036 + 0.028 * u
                    spine.append(
                        [
                            (x + w * cos(a), face + 0.162 + 0.018 * sin(4 * pi * u) + w * sin(a), z)
                            if vertical
                            else (x, face + 0.162 + 0.018 * sin(4 * pi * u) + w * sin(a), z + w * cos(a))
                            for a in [j * pi / 4 for j in range(8)]
                        ]
                    )
                    if i % 3 == 0:
                        q.disk(gold, x, face + 0.192, z, w * 0.65, 0.039, w * 0.66, 8)
                    if i % 6 == 0:
                        for k in (-1, 1):
                            xx, zz = place(u, k * 0.693)
                            q.disk(gold, xx, face + 0.086, zz, 0.043, 0.049, 0.048, 8)
                q.sheet(spine, gold, True, True, True)
                x, z = place(0.902, 0.004)
                q.disk(gold, x, face + 0.134, z, 0.105, 0.129, 0.112)
                for k in (-1, 1):
                    xx, zz = place(0.918, k * 0.328)
                    q.disk(brass, xx, face + 0.264, zz, 0.028, 0.017, 0.028, 10)
                    q.disk(leaf, xx, face + 0.284, zz, 0.013, 0.012, 0.013, 10)
                    q.stroke(
                        gold,
                        [(0.922, k * 0.42, 0.023), (0.81, k * 0.79, 0.024), (0.774, k * 0.44, 0.005)],
                        lambda u, v: (place(u, v)[0], face + 0.266, place(u, v)[1]),
                    )
    q.disk(gold, 0, face + 0.126, mid + 1.91, 0.148, 0.132, 0.157, 20)
    # Flaming brows, horns and whiskers of the frontal dragon.
    for sign in (-1, 1):

        def at_face(u, v):
            return sign * u, face + 0.308, mid + 1.906 + v

        q.stroke(
            gold,
            [(0.02, 0.021, 0.013), (0.093, 0.118, 0.038), (0.194, 0.124, 0.022), (0.235, 0.168, 0.005)],
            at_face,
            5,
        )
        q.stroke(
            gold,
            [
                (0.05, -0.073, 0.019),
                (0.173, -0.103, 0.02),
                (0.301, 0.002, 0.017),
                (0.392, -0.036, 0.018),
                (0.318, -0.10, 0.006),
            ],
            at_face,
            6,
        )
        q.stroke(
            gold,
            [(0.071, 0.103, 0.024), (0.135, 0.214, 0.014), (0.236, 0.192, 0.012), (0.270, 0.219, 0.004)],
            at_face,
            5,
        )
        for j in range(4):
            q.stroke(
                gold,
                [
                    (0.031 * j, -0.056, 0.018),
                    (0.025 + 0.044 * j, -0.147, 0.023),
                    (0.034 * j, -0.239 + 0.035 * j, 0.003),
                ],
                at_face,
                5,
            )
        q.disk(brass, sign * 0.046, face + 0.332, mid + 1.89, 0.019, 0.011, 0.021, 10)
    for s in (-1, 1):
        q.disk(brass, 0.083 * s, face + 0.26, mid + 1.95, 0.044, 0.019, 0.037)
        q.disk(leaf, 0.083 * s, face + 0.282, mid + 1.95, 0.02, 0.016, 0.019)
    q.disk(gold, 0, face + 0.248, mid + 1.867, 0.103, 0.081, 0.067)
    q.emit("九龙华带 · 卷草、龙身与金珠", trim)


def finial():
    q = Parts()
    q.lathe(
        glaze[3],
        [
            (1.41, 26.83),
            (1.48, 26.95),
            (1.48, 27.03),
            (1.39, 27.11),
            (1.35, 27.77),
            (1.27, 28.06),
            (1.10, 28.22),
        ],
        128,
    )
    for r, z in ((1.49, 27.01), (1.39, 27.30), (1.38, 27.71), (1.29, 28.01)):
        q.band(glaze[0], r, z, 0.063)
    q.lathe(
        gold,
        spline(
            [
                (1.08, 28.12),
                (1.12, 28.24),
                (0.99, 28.33),
                (0.76, 28.46),
                (0.61, 28.77),
                (0.64, 29.05),
                (0.76, 29.22),
                (0.815, 29.28),
                (0.807, 29.37),
                (0.723, 29.44),
                (0.826, 29.62),
                (0.998, 30.31),
                (1.018, 30.94),
                (0.957, 31.22),
                (0.755, 31.42),
                (0.465, 31.55),
                (0.016, 31.60),
            ],
            5,
        ),
        144,
    )
    for r, z in ((1.065, 28.38), (0.723, 28.99), (0.863, 29.245), (0.823, 29.48)):
        q.band(brass, r, z, 0.043)
        q.band(gold, r + 0.016, z + 0.039, 0.04)
    q.emit("琉璃须弥座与鎏金宝顶", trim)


def make_altar():
    """祈谷坛。南为 −Y，标高以坛下地坪为零，尺寸单位为米。"""
    import bpy
    from math import sin, cos, sqrt, pi, tau, asin, radians
    from mathutils import Vector

    altar = bpy.data.collections.new("祈谷坛 · 三成圆台")
    bpy.context.scene.collection.children.link(altar)
    materials = []

    def stone(name, tint, tile=0, meander=False):
        """用物体空间的米制坐标对齐砖缝，金砖呈烧成的青灰色。"""
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*tint, 1)
        mat.use_nodes = True
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        bsdf = nodes.get("Principled BSDF")
        bsdf.inputs["Roughness"].default_value = 0.68
        bsdf.inputs["Specular IOR Level"].default_value = 0.29

        def node(kind, x, y):
            n = nodes.new("ShaderNode" + kind)
            n.location = (x, y)
            return n

        coords = node("TexCoord", -1280, 100).outputs["Object"]
        noise = node("TexNoise", -1040, 160)
        noise.inputs["Scale"].default_value = 2.75
        noise.inputs["Detail"].default_value = 5
        noise.inputs["Roughness"].default_value = 0.62
        link(coords, noise.inputs["Vector"])
        tone = node("ValToRGB", -800, 160)
        for e, value, scale in zip(tone.color_ramp.elements, (0.24, 0.76), (0.77, 1.08)):
            e.position = value
            e.color = (*(c * scale for c in tint), 1)
        link(noise.outputs["Fac"], tone.inputs["Fac"])
        grain = node("TexNoise", -800, -160)
        grain.inputs["Scale"].default_value = 145
        grain.inputs["Detail"].default_value = 2.5
        link(coords, grain.inputs["Vector"])
        bump = node("Bump", -490, -260)
        bump.inputs["Strength"].default_value = 0.24
        bump.inputs["Distance"].default_value = 0.004
        link(grain.outputs["Fac"], bump.inputs["Height"])
        normal, color = bump.outputs["Normal"], tone.outputs["Color"]
        if tile:
            brick = node("TexBrick", -460, 220)
            brick.offset = 0  # 方砖通缝
            brick.inputs["Scale"].default_value = 1
            brick.inputs["Brick Width"].default_value = tile
            brick.inputs["Row Height"].default_value = tile
            brick.inputs["Mortar Size"].default_value = 0.006
            brick.inputs["Mortar Smooth"].default_value = 0.65
            brick.inputs["Mortar"].default_value = (*(c * 0.38 for c in tint), 1)
            brick.inputs["Color2"].default_value = (*(c * 0.82 for c in tint), 1)
            link(coords, brick.inputs["Vector"])
            link(color, brick.inputs["Color1"])
            seam = node("Bump", -215, -90)
            seam.invert = True
            seam.inputs["Strength"].default_value = 0.62
            seam.inputs["Distance"].default_value = 0.005
            link(brick.outputs["Fac"], seam.inputs["Height"])
            link(normal, seam.inputs["Normal"])
            normal, color = seam.outputs["Normal"], brick.outputs["Color"]
        if meander:
            # 双回纹浅刻。取石面在水平面上的投影，四方连续，缝高仅毫米级。
            xy = node("SeparateXYZ", -2870, -480)
            link(coords, xy.inputs[0])

            def op(operation, a, b, column, row):
                n = node("Math", -2680 + 165 * column, -480 - 172 * row)
                n.operation = operation
                link(a, n.inputs[0])
                if isinstance(b, (float, int)):
                    n.inputs[1].default_value = b
                else:
                    link(b, n.inputs[1])
                return n.outputs[0]

            axes = []
            for i, period in enumerate((0.112, 0.102)):
                index = op("DIVIDE", xy.outputs[i], period, 0, i)
                f = op("FRACT", index, 0, 1, i)
                axes.append(op("ABSOLUTE", op("SUBTRACT", f, 0.5, 2, i), 0, 3, i))
            r = op("MAXIMUM", axes[0], axes[1], 4, 0)
            wave = op("COSINE", op("MULTIPLY", r, 38.0, 5, 0), 0, 6, 0)
            groove = node("Bump", -470, -550)
            link(wave, groove.inputs["Height"])
            link(normal, groove.inputs["Normal"])
            groove.inputs["Strength"].default_value = 0.55
            groove.inputs["Distance"].default_value = 0.0017
            normal = groove.outputs["Normal"]
        link(color, bsdf.inputs["Base Color"])
        link(normal, bsdf.inputs["Normal"])
        materials.append(mat)
        return len(materials) - 1

    white = stone("汉白玉 · 细晶", (0.71, 0.675, 0.60))
    worn = stone("石垣 · 微蚀", (0.453, 0.426, 0.378))
    carved = stone("御路 · 回纹地", (0.59, 0.546, 0.467), meander=True)
    sill = stone("石陛 · 踏面", (0.415, 0.400, 0.372))
    pavement = stone("坛面 · 灰方砖", (0.34, 0.343, 0.34), 0.58)
    fired = stone("坛面 · 澄浆方砖", (0.228, 0.243, 0.26), 0.64)

    def curve(points, count=5):
        """分段三次插值，端点钳制。"""
        padded = [points[0], *points, points[-1]]
        result = []
        for i in range(len(points) - 1):
            for j in range(count):
                t = j / count
                result.append(
                    tuple(
                        b + 0.5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
                        for a, b, c, d in zip(*padded[i : i + 4])
                    )
                )
        return result + [points[-1]]

    # 按层和构件批量组网。局部坐标 X 沿栏，Y 向栏内，Z 向上。
    class Masonry:
        def __init__(self):
            self.verts, self.faces, self.indices, self.smooth = [], [], [], []

        def finish(self, group, name):
            me = bpy.data.meshes.new(name)
            me.from_pydata(self.verts, [], self.faces)
            for m in materials:
                me.materials.append(m)
            me.polygons.foreach_set("material_index", self.indices)
            me.polygons.foreach_set("use_smooth", self.smooth)
            me.update()
            group.objects.link(bpy.data.objects.new(name, me))

        def face(self, indices, mat=white, smooth=False):
            self.faces.append(indices)
            self.indices.append(mat)
            self.smooth.append(smooth)

        def loft(self, rows, mat=white, smooth=False):
            size = len(rows[0])
            base = len(self.verts)
            for i, row in enumerate(rows):
                k = len(self.verts)
                self.verts.extend(row)
                if i:
                    for j in range(size):
                        p, q = k + j, k + (j + 1) % size
                        self.face((p - size, q - size, q, p), mat, smooth)
            self.face(tuple(range(base + size - 1, base - 1, -1)), mat)
            self.face(tuple(range(k, k + size)), mat)

        def beam(self, frame, x0, x1, y, z0, z1, width, mat=white, bevel=0):
            # 横向通长石材的端面，削去顶面两角以接住侧光。
            a = width / 2
            section = [(-a, z0), (a, z0)]
            if bevel:
                section.extend([(a, z1 - bevel), (a - bevel, z1), (-a + bevel, z1), (-a, z1 - bevel)])
            else:
                section.extend([(a, z1), (-a, z1)])
            self.loft([[frame(x, y + dy, z) for dy, z in section] for x in (x0, x1)], mat)

        def round(self, frame, x, y, profile, n=10, mat=white):
            self.loft([[frame(x + r * a, y + r * b, z) for a, b in ring(n)] for z, r in profile], mat, True)

        def stroke(self, points, radius, n=5, mat=white):
            """以渐变截面沿折线起伏，生成浅浮雕。"""
            rows = []
            path = [Vector(p) for p in points]
            normal = Vector((0, 0, 1))
            for i, p in enumerate(path):
                d = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized()
                if abs(d.dot(normal)) > 0.97:
                    normal = Vector((1, 0, 0))
                v = d.cross(normal).normalized()
                normal = v.cross(d)
                r = radius[i] if isinstance(radius, list) else radius
                rows.append([tuple(p + (normal * a + v * b) * r) for a, b in ring(n)])
            self.loft(rows, mat, True)

    rings = {}

    def ring(n):
        if n not in rings:
            rings[n] = [(cos(tau * k / n), sin(tau * k / n)) for k in range(n)]
        return rings[n]

    def local(angle, radius, height, cross=0):
        a, b = cos(angle), sin(angle)

        def position(x, y, z):
            return (a * (cross + x) + b * (radius - y), b * (cross + x) - a * (radius - y), height + z)

        return position

    def post(frame, tier, with_spout):
        fence.beam(frame, -0.124, 0.124, 0, -0.004, 0.99, 0.248, bevel=0.014)
        for side in (-1, 1):
            # 柱身线脚的窄边收分。
            fence.beam(frame, -0.07, 0.07, side * 0.123, 0.035, 0.89, 0.024, bevel=0.009)
            fence.beam(frame, -0.044, 0.044, side * 0.136, 0.065, 0.84, 0.012)
        fence.round(
            frame,
            0,
            0,
            [
                (0.978, 0.109),
                (1.01, 0.128),
                (1.037, 0.116),
                (1.332, 0.116),
                (1.352, 0.125),
                (1.376, 0.108),
                (1.38, 0.08),
            ],
            12,
        )
        # 柱头以卷云、飞羽与蟠曲龙身的起伏区分三层。
        for side in (-1, 1):
            if tier == 2:
                path = [
                    (
                        side * 0.119 * cos(0.39 * i),
                        side * 0.119 * sin(0.39 * i),
                        1.055 + 0.0155 * i + 0.018 * sin(i * 0.75),
                    )
                    for i in range(17)
                ]
                fence.stroke([frame(*p) for p in path], [0.011 + 0.017 * sin(i * 0.153) for i in range(17)])
            else:
                for j in range(2):
                    path = []
                    for i in range(10):
                        t = i / 9
                        u = (1 - t) * 0.91 * cos(6.6 * t) + 0.35 if tier == 0 else 1.3 - 2.5 * t
                        z = (
                            1.116 + 0.139 * j + 0.067 * (1 - t) * sin(6.6 * t)
                            if tier == 0
                            else 1.065 + 0.088 * j + 0.153 * t + 0.03 * sin(5 * t)
                        )
                        path.append(frame(0.117 * side * sin(u), 0.117 * side * cos(u), z))
                    fence.stroke(path, 0.015 if tier == 0 else 0.017, 4)
        # 在轮廓的其余位置补入绕柱的浅刻流云、羽纹或龙鳍。
        for j in range(4):
            for k in (0, 1):
                points = []
                for i in range(9):
                    t = i / 8
                    u = pi * 0.5 * (j + 0.08 + 0.5 * k) + 0.729 * (1 - t) * cos(t * 6)
                    z = 1.11 + 0.144 * k + 0.074 * (1 - t) * sin(6 * t)
                    if tier == 1:
                        u = 0.5 * j * pi + 1.24 * t
                        z = 1.052 + 0.115 * k + 0.129 * t + 0.017 * sin(6 * t)
                    points.append(frame(0.116 * cos(u), 0.116 * sin(u), z))
                fence.stroke(points, 0.009, 4)
        if not with_spout:
            return

        # 望柱下的出水。断面沿径向收尖，凤喙下弯，螭首额鼻上昂。
        profiles = (
            [(0.21, 0.14, -0.128, 0.123), (0.5, 0.14, -0.116, 0.11), (0.62, 0.095, -0.119, 0.086)],
            [
                (0.22, 0.13, -0.122, 0.115),
                (0.38, 0.135, -0.10, 0.122),
                (0.49, 0.114, -0.10, 0.092),
                (0.56, 0.063, -0.12, 0.065),
                (0.65, 0.023, -0.188, 0.029),
            ],
            [
                (0.21, 0.14, -0.125, 0.12),
                (0.41, 0.14, -0.105, 0.13),
                (0.48, 0.102, -0.13, 0.10),
                (0.565, 0.135, -0.101, 0.12),
                (0.64, 0.096, -0.108, 0.086),
            ],
        )
        shape = list(profiles[tier])
        r, w, z, h = shape[-1]
        shape.extend(
            [
                (r + 0.024, w * 0.75, z, h * 0.77),
                (r + 0.019, w * 0.46, z, h * 0.42),
                (r - 0.062, w * 0.40, z, h * 0.38),
            ]
        )
        drains.loft([[frame(x * w, -r, z + y * h) for x, y in ring(12)] for r, w, z, h in shape], white, True)
        for side in (-1, 1):
            if tier:
                drains.round(
                    frame,
                    side * 0.112,
                    -0.409,
                    [(-0.115, 0.02), (-0.08, 0.052), (-0.04, 0.037), (-0.025, 0.01)],
                    7,
                )
                drains.stroke(
                    [
                        frame(side * x, -y, z)
                        for x, y, z in [
                            (0.101, 0.29, -0.03),
                            (0.097, 0.39, 0.004),
                            (0.124, 0.463, -0.064),
                            (0.106, 0.52, -0.117),
                        ]
                    ],
                    [0.015, 0.03, 0.03, 0.01],
                )
            else:
                drains.stroke(
                    [
                        frame(
                            side * 0.133,
                            -0.42 + 0.12 * (1 - i / 15) * cos(i * 0.66),
                            -0.115 + 0.084 * (1 - i / 15) * sin(i * 0.66),
                        )
                        for i in range(12)
                    ],
                    0.021,
                )
            if tier == 0:
                for sign in (-1, 1):
                    drains.stroke(
                        [
                            frame(
                                side * 0.134,
                                -0.423 + 0.102 * sign + 0.046 * cos(i * 0.75),
                                -0.13 + 0.03 * sign + 0.047 * sin(i * 0.75),
                            )
                            for i in range(8)
                        ],
                        0.013,
                        4,
                    )
            if tier == 2:
                drains.round(frame, side * 0.065, -0.568, [(-0.047, 0.046), (0.007, 0.04), (0.033, 0.018)], 7)

    def panel(frame, half):
        """带寻杖、净瓶、华板与透空的栏板，斜栏由 frame 剪切。"""
        h = half - 0.117
        fence.beam(frame, -h, h, 0, 0.002, 0.537, 0.15)
        fence.beam(frame, -h, h, 0, 0.00, 0.094, 0.201, bevel=0.018)
        fence.beam(frame, -h, h, 0, 0.486, 0.562, 0.182, bevel=0.012)
        fence.beam(frame, -h, h, 0, 0.813, 0.969, 0.18, bevel=0.03)
        for side in (-1, 1):
            y = 0.076 * side
            for z in (0.16, 0.422):
                fence.beam(frame, -h + 0.055, h - 0.055, y, z - 0.012, z + 0.012, 0.026)
            for x in (-h + 0.068, h - 0.068):
                fence.beam(frame, x - 0.013, x + 0.013, y, 0.172, 0.41, 0.026)
        # 华板外侧如意开光。
        for side in (-1, 1):
            shape = [
                (-0.67, -0.08),
                (-0.41, -0.08),
                (-0.29, -0.05),
                (-0.22, -0.083),
                (0, -0.105),
                (0.22, -0.083),
                (0.29, -0.05),
                (0.41, -0.08),
                (0.67, -0.08),
            ]
            fence.stroke([frame(x * h, -0.078, 0.291 + side * z) for x, z in shape], 0.012, 4)
        fence.round(
            frame,
            0,
            0,
            [
                (0.55, 0.075),
                (0.573, 0.088),
                (0.61, 0.058),
                (0.682, 0.084),
                (0.753, 0.053),
                (0.8, 0.109),
                (0.82, 0.112),
            ],
            8,
        )
        for x in (-h, 0, h):
            w = min(0.203, h * 0.41)
            profile = [
                (-w, 0.82),
                (-w, 0.785),
                (-0.61 * w, 0.774),
                (-0.46 * w, 0.726),
                (0, 0.706),
                (0.46 * w, 0.726),
                (0.61 * w, 0.774),
                (w, 0.785),
                (w, 0.82),
            ]
            # 靠柱的两端只取半瓣。
            if x == -h:
                profile = profile[4:] + [(0, 0.82)]
            elif x == h:
                profile = profile[:5] + [(0, 0.82)]
            fence.loft([[frame(x + dx, y, z) for dx, z in profile] for y in (0.077, -0.077)])

    def imperial_path(frame, tier, run, rise):
        # 由下端向上刻画，v 为坡面实长，w 为垂直于石面的浮雕深度。
        def slab(u, v, w):
            return frame(u, -run + (run * v - rise * w) / 4.24, 0.091 - rise + (rise * v + run * w) / 4.24)

        relief.beam(slab, -0.875, 0.875, 2.12, -0.235, 0, 4.24, carved, bevel=0.014)
        fill = [(-run, -rise), (0.01, -rise), (0.01, 0.02), (-run, 0.02 - rise)]
        relief.loft([[frame(x, y, z) for y, z in fill] for x in (-0.872, 0.872)], sill)
        for s in (-1, 1):
            for x in (0.733, 0.845):
                relief.beam(slab, x * s - 0.015, x * s + 0.015, 2.12, -0.01, 0.02, 4.18)
            relief.stroke(
                [slab(s * (0.79 + 0.033 * sin(0.5 * i)), 0.06 + 4.12 * i / 128, 0.001) for i in range(129)],
                0.015,
            )
        for y in (0.05, 4.19):
            relief.beam(slab, -0.75, 0.75, y, -0.01, 0.019, 0.031)

            for j in range(16):
                v, d = 0.194 + j * 0.255, 0.026 * (-1) ** j
                relief.stroke(
                    [
                        slab(s * (0.79 + d - d * cos(i * 0.63)), v + 0.056 * sin(i * 0.63), 0.004)
                        for i in range(9)
                    ],
                    0.01,
                    4,
                )

        def cloud(u, v, scale):
            """如意云头，三瓣云心、两端卷尾与下方的云脚。"""
            for dx, dy, size, sign in (
                (0, 0.11, 0.135, 1),
                (-0.09, 0.01, 0.103, -1),
                (0.09, 0.01, 0.103, 1),
                (-0.25, 0, 0.087, -1),
                (0.25, 0, 0.087, 1),
                (-0.076, -0.155, 0.085, -1),
                (0.076, -0.155, 0.085, 1),
            ):
                points = []
                for i in range(13):
                    a = i * 0.556 - 2.4
                    r = size * (1 - i / 16)
                    points.append(
                        slab(u + (dx + sign * r * cos(a)) * scale, v + (dy + r * sin(a)) * scale, 0.009)
                    )
                relief.stroke(points, 0.036 * scale, 5)
            for s in (-1, 1):
                relief.stroke(
                    [
                        slab(u + s * x * scale, v + y * scale, 0.005)
                        for x, y in ((0.10, 0.003), (0.23, 0.006), (0.31, -0.025), (0.39, 0), (0.46, -0.024))
                    ],
                    [w * scale for w in (0.051, 0.047, 0.04, 0.024, 0.004)],
                )

        # 江崖与水波。三座山峰层层收分，峰麓衔接一排浪涡。
        for x in (-0.466, 0, 0.466):
            for i in range(4):
                height = (0.674 - abs(x) * 0.28) * (1 - i * 0.217)
                contour = []
                for j in range(29):
                    a = j * pi / 28
                    w = (0.226 - 0.054 * i) * cos(a) * (1 - 0.68 * sin(a) ** 2)
                    contour.append(slab(x + w + 0.012 * sin(a * 16), 0.162 + height * sin(a), 0.014 + 0.01 * i))
                relief.stroke(contour, 0.049, 7)
        for j in range(9):
            relief.stroke(
                [
                    slab(
                        (j - 4) * 0.152 + (0.088 - i * 0.0038) * cos(i * 0.5),
                        0.144 + (0.088 - i * 0.0038) * sin(i * 0.5),
                        0.045,
                    )
                    for i in range(16)
                ],
                0.02,
                5,
            )

        if tier == 0:
            for i in range(10):
                for x in (-0.348, 0.348) if i % 2 == 0 else (0,):
                    cloud(x, 0.975 + i * 0.327, 0.75)
                if i % 2:
                    for s in (-1, 1):
                        cloud(s * 0.513, 0.975 + i * 0.327, 0.435)
            return

        relief.round(slab, 0, 2.36, [(0, 0.107), (0.067, 0.091), (0.102, 0.059), (0.123, 0.014)], 16)
        for i in range(8):

            def curl(a, r):
                return slab(r * sin(a + i * pi / 4), 2.36 + r * cos(a + i * pi / 4), 0.014)

            relief.stroke([curl(0, 0.092), curl(0.1, 0.135), curl(0.45, 0.171)], [0.015, 0.022, 0.003])
        for s in (-1, 1):
            # 以火珠为心，两只瑞兽左升右降。
            def animal(u, v, w=0.009):
                return slab(s * u, 2.36 + s * v, w)

            def line(points, widths, w=0.009, n=6):
                path = curve([(*p, r) for p, r in zip(points, widths)])
                relief.stroke([animal(x, y, w) for x, y, _ in path], [r for _, _, r in path], n)

            if tier == 2:
                spine = curve(
                    [
                        (-0.53, -1.273, 0.012),
                        (-0.54, -1.058, 0.04),
                        (-0.34, -0.991, 0.059),
                        (-0.255, -0.803, 0.075),
                        (-0.46, -0.687, 0.083),
                        (-0.571, -0.432, 0.092),
                        (-0.489, -0.25, 0.095),
                        (-0.31, -0.018, 0.096),
                        (-0.329, 0.146, 0.094),
                        (-0.563, 0.437, 0.092),
                        (-0.539, 0.721, 0.088),
                        (-0.388, 0.872, 0.082),
                        (-0.282, 0.799, 0.073),
                        (-0.219, 0.632, 0.071),
                    ],
                    8,
                )
                relief.stroke([animal(x, y) for x, y, _ in spine], [r for _, _, r in spine], 12)
                # 沿龙身的法截面铺交叠鳞弧，使各处鳞甲跟随躯体转折。
                for i in range(18, len(spine) - 5, 2):
                    x, y, radius = spine[i]
                    dx, dy = spine[i + 1][0] - x, spine[i + 1][1] - y
                    length = sqrt(dx * dx + dy * dy)
                    dx, dy = dx / length, dy / length
                    for j in (-1, 0, 1):
                        arc = []
                        for k in (-2, -1, 0, 1, 2):
                            a = j * 0.723 + k * 0.198
                            side = radius * sin(a)
                            travel = 0.005 * k * k - 0.019 + 0.007 * abs(j)
                            arc.append(
                                animal(
                                    x + side * dy + travel * dx,
                                    y - side * dx + travel * dy,
                                    0.009 + radius * cos(a),
                                )
                            )
                        relief.stroke(arc, 0.007, 4)
                for a, b, c, d, e, f in [
                    (-0.424, -0.677, -0.349, -0.531, -0.162, -0.576),
                    (-0.509, -0.272, -0.569, -0.072, -0.504, 0.093),
                    (-0.492, 0.356, -0.335, 0.339, -0.275, 0.224),
                ]:
                    line([(a, b), (c, d), (e, f)], [0.052, 0.036, 0.02])
                    for j in (-1, 0, 1):
                        line(
                            [(e, f), (e + 0.065, f + 0.04 * j), (e + 0.087, f + 0.09 * j - 0.024)],
                            [0.023, 0.015, 0.004],
                        )
                line(
                    [(-0.22, 0.67), (-0.18, 0.544), (-0.067, 0.426), (-0.052, 0.367)],
                    [0.082, 0.122, 0.066, 0.074],
                    0.034,
                    9,
                )
                line([(-0.166, 0.49), (-0.162, 0.418), (-0.099, 0.298)], [0.049, 0.032, 0.027])
                for j in (-1, 1):
                    line(
                        [(-0.221 + 0.067 * j, 0.545), (-0.347 + 0.115 * j, 0.753), (-0.309 + 0.133 * j, 0.979)],
                        [0.032, 0.022, 0.003],
                        0.069,
                    )
                    line(
                        [
                            (-0.059, 0.393),
                            (-0.137, 0.349),
                            (-0.23, 0.423 + 0.062 * j),
                            (-0.303, 0.401 + 0.06 * j),
                        ],
                        [0.019, 0.014, 0.01, 0.003],
                        0.07,
                    )
                    relief.round(
                        animal, -0.182 + j * 0.04, 0.536, [(0.101, 0.032), (0.156, 0.031), (0.181, 0.011)], 9
                    )
                    line(
                        [(-0.183 + j * 0.027, 0.548), (-0.19 + j * 0.077, 0.581), (-0.253 + j * 0.089, 0.618)],
                        [0.013, 0.019, 0.006],
                        0.134,
                    )
                    line(
                        [(-0.21, 0.629), (-0.358, 0.72 + j * 0.048), (-0.387, 0.843 + j * 0.044)],
                        [0.015, 0.02, 0.003],
                        0.092,
                    )
                cloud(s * 0.24, 2.36 + s * 1.095, 0.455)
                cloud(s * 0.57, 2.36 + s * 0.953, 0.279)
            else:
                line(
                    [
                        (-0.432, -0.425),
                        (-0.47, -0.155),
                        (-0.311, 0.115),
                        (-0.195, 0.173),
                        (-0.125, 0.351),
                        (-0.174, 0.481),
                    ],
                    [0.038, 0.163, 0.127, 0.065, 0.049, 0.077],
                    0.021,
                    10,
                )
                line([(-0.175, 0.481), (-0.079, 0.406), (-0.055, 0.341)], [0.048, 0.024, 0.003], 0.023)
                relief.round(animal, -0.143, 0.463, [(0.076, 0.023), (0.11, 0.022), (0.129, 0.006)], 8)
                for i in range(3):
                    line(
                        [(-0.173, 0.497), (-0.265, 0.62 + i * 0.045), (-0.36, 0.566 + i * 0.076)],
                        [0.02, 0.013, 0.003],
                        0.036,
                    )
                for j in range(6):
                    line(
                        [
                            (-0.435, -0.115),
                            (-0.575 + 0.053 * j, 0.164),
                            (-0.623 + 0.045 * j, 0.559),
                            (-0.518 + 0.061 * j, 0.972 - 0.044 * j),
                        ],
                        [0.041, 0.046, 0.033, 0.004],
                        0.046,
                    )
                    line(
                        [
                            (-0.45, -0.283),
                            (-0.213 - 0.067 * j, -0.437),
                            (-0.187 - 0.065 * j, -0.7),
                            (-0.301 - 0.067 * j, -0.867),
                            (-0.189 - 0.078 * j, -1.102),
                            (-0.093 - 0.101 * j, -1.225),
                        ],
                        [0.034, 0.036, 0.036, 0.033, 0.031, 0.005],
                        0.03,
                    )
                    line(
                        [(-0.359, -0.034), (-0.279 + 0.019 * j, -0.14), (-0.262 + 0.032 * j, -0.303)],
                        [0.045, 0.035, 0.006],
                        0.026,
                    )
                cloud(s * 0.457, 2.36 + s * 1.078, 0.488)
            cloud(s * 0.236, 2.36 + s * 1.397, 0.475)
            cloud(-s * 0.323, 2.36 + s * 1.446, 0.573)

    directions = [
        (0, 3.063),
        (30, 2.56),
        (90, 2.9),
        (167, 2.17),
        (180, 3.063),
        (193, 2.17),
        (270, 2.9),
        (330, 2.56),
    ]

    def stairs(angle, width, tier):
        run = sqrt(4.24**2 - rise**2)
        step = run / 9
        frame = local(angle, landing, top)
        main = angle in (0, pi)
        if main:
            imperial_path(frame, tier, run, rise)
        flights = (
            [(-width + 0.172, -0.875), (0.875, width - 0.172)] if main else [(-width + 0.172, width - 0.172)]
        )
        for left, right in flights:
            for j in range(9):
                access.beam(
                    frame, left, right, -(j + 0.5) * step, -rise, -j * rise / 9, step, sill, bevel=0.009
                )

        for side in (-1, 1):
            # 垂带石上表面沿坡抬起，栏板与瓶柱保持直立。
            x = side * width
            profile = [(-run, -rise), (0.01, -rise), (0.01, 0.185), (-run, 0.185 - rise)]
            access.loft([[frame(x + dx, y, z) for y, z in profile] for dx in (-0.172, 0.172)], worn)
            for j in range(3):
                distance = j * run / 2
                height = 0.185 - j * rise / 2
                post(local(angle, landing + distance, top + height, x), tier, False)
                if j != 2:

                    def slope(a, b, c):
                        shift = a - run / 4
                        return frame(x - b, shift - distance, height + shift * rise / run + c)

                    panel(slope, run / 4)
            for i in range(3):
                access.round(
                    frame,
                    x,
                    -0.045 - run - 0.081 * i,
                    [
                        (-rise, 0.128),
                        (-rise + 0.76 - i * 0.21, 0.132),
                        (-rise + 0.88 - i * 0.21, 0.108),
                        (-rise + 0.93 - i * 0.21, 0.04),
                    ],
                    9,
                )

    rise = 5.2 / 3
    for tier, radius in enumerate((45.15, 39.65, 34.1)):
        top = (tier + 1) * rise
        landing = radius - 0.253
        group = bpy.data.collections.new(("下成 · 云", "中成 · 凤", "上成 · 龙")[tier])
        altar.children.link(group)
        platform, fence, drains, access, relief = (Masonry() for _ in range(5))

        # 将须弥座在出陛处切平，避免圆台上枋穿出斜坡。
        profile = [
            (-0.07, 0),
            (-0.07, 0.14),
            (-0.12, 0.164),
            (-0.12, 0.257),
            (-0.19, 0.298),
            (-0.21, 0.392),
            (-0.277, 0.443),
            (-0.294, 0.509),
            (-0.31, 0.571),
            (-0.31, 0.924),
            (-0.285, 0.973),
            (-0.233, 1.01),
            (-0.22, 1.106),
            (-0.14, 1.17),
            (-0.115, 1.244),
            (-0.113, 1.36),
            (-0.032, 1.396),
            (0, 1.431),
            (0, rise - 0.026),
            (-0.025, rise),
        ]
        border = []
        for j, (bearing, width) in enumerate(directions):
            next_bearing, next_width = directions[(j + 1) % len(directions)]
            angle = radians(bearing)
            end = radians(next_bearing) if next_bearing else tau
            stairs(angle, width, tier)
            a = angle + asin(width / landing)
            b = end - asin(next_width / landing)
            bays = max(1, round((b - a) * landing / 1.78))
            # 柱头中心对准首末垂带，余者按弧长等分。
            for i in range(bays):
                d = (b - a) / bays
                u = a + d * i
                if i:
                    post(local(u, landing, top), tier, True)
                panel(local(u + d * 0.5, landing * cos(d * 0.5), top), landing * sin(d * 0.5))

            face_frame = local(angle, landing, top)
            for offset in (-width, 0, width):
                border.append([face_frame(offset, 0, z - rise) for _, z in profile])
            for k in range(1 + 2 * bays):
                phi = a + (b - a) * k / (2 * bays)
                border.append([local(phi, radius + dr, top)(0, 0, z - rise) for dr, z in profile])
        for row in border:
            platform.verts.extend(row)
        count = len(profile)
        center = len(platform.verts)
        platform.verts.append((0, 0, top))
        for j, row in enumerate(border):
            i0, i1 = j * count, ((j + 1) % len(border)) * count
            for k in range(count - 1):
                platform.face((i0 + k, i1 + k, i1 + k + 1, i0 + k + 1), white if k >= 17 else worn)
            material = (
                fired if tier == 2 and row[-1][1] + border[(j + 1) % len(border)][-1][1] < 0 else pavement
            )
            platform.face((center, i0 + count - 1, i1 + count - 1), material)
        platform.face(tuple(reversed(range(0, center, count))), worn)

        if tier == 2:
            road = local(0, landing, top)
            for low, high, centerline in [(-2.20, -0.85, False), (-0.85, 0.85, True), (0.85, 2.20, False)]:
                n = 15 if centerline else 22
                stride = (landing - 12.32) / n
                for k in range(n):
                    platform.beam(
                        road,
                        low,
                        high,
                        stride * (k + 0.5),
                        -0.022,
                        0.012,
                        stride,
                        worn if centerline else sill,
                        bevel=0.007,
                    )
        platform.finish(group, "须弥座与铺墁")
        fence.finish(group, "石望柱与透雕栏板")
        drains.finish(group, ("朵云出水", "凤首出水", "螭首出水")[tier])
        access.finish(group, "八向出陛 · 每陛九级")
        relief.finish(group, ("南北御路 · 云海", "南北御路 · 双凤", "南北御路 · 双龙")[tier])


def photography():
    studio = group("07  日光摄影 · 柔光与反射")
    floor = Parts()
    floor.box(
        finish("展台地面 · 雾青", (0.33, 0.392, 0.414), 0.94, scale=0.17, variation=0.025),
        0,
        0,
        -DECK - 0.09,
        5000,
        5000,
        0.16,
    )
    ground = floor.emit("摄影地坪", studio)
    ground.hide_set(True)
    # Let the ground recede into the same horizon colour as the studio sky.
    surface = ground.data.materials[0].node_tree
    n, l = surface.nodes, surface.links.new
    falloff = n.new("ShaderNodeMapRange")
    falloff.interpolation_type = "SMOOTHSTEP"
    falloff.inputs[1].default_value, falloff.inputs[2].default_value = 52, 320
    length = n.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    position = n.new("ShaderNodeNewGeometry")
    l(position.outputs[0], length.inputs[0])
    l(length.outputs["Value"], falloff.inputs[0])
    fade = n.new("ShaderNodeMixShader")
    bg_light = n.new("ShaderNodeEmission")
    bg_light.inputs[0].default_value = (0.636, 0.719, 0.825, 1)
    rays = n.new("ShaderNodeLightPath")
    visible = n.new("ShaderNodeMath")
    visible.operation = "MULTIPLY"
    l(rays.outputs[0], visible.inputs[0])
    l(falloff.outputs[0], visible.inputs[1])
    l(visible.outputs[0], fade.inputs[0])
    l(n.get("Principled BSDF").outputs[0], fade.inputs[1])
    l(bg_light.outputs[0], fade.inputs[2])
    l(fade.outputs[0], n.get("Material Output").inputs[0])
    for j, node in enumerate((position, length, falloff, rays, visible, bg_light, fade)):
        node.location = (-840 + 210 * (j % 4), 620 + 465 * (j // 4))
    scene.world = world = bpy.data.worlds.new("天光 · 远处渐明")
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    bg = nodes.get("Background")
    bg.inputs["Strength"].default_value = 0.76
    normal = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    normal.location, sep.location, ramp.location = (-915, 100), (-705, 100), (-485, 100)
    link(normal.outputs["Generated"], sep.inputs[0])
    link(sep.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.837, 0.946, 1.086, 1.0)
    ramp.color_ramp.elements[1].color = (0.135, 0.324, 0.65, 1.0)
    ramp.color_ramp.elements.new(0.46).color = (0.17, 0.41, 0.79, 1.0)
    link(ramp.outputs[0], bg.inputs[0])

    def light(name, xyz, energy, size, color, sun=False):
        lamp = bpy.data.lights.new(name, "SUN" if sun else "AREA")
        lamp.color, lamp.energy = color, energy
        if sun:
            lamp.angle = radians(size)
        else:
            lamp.shape, lamp.size = "DISK", size
        obj = bpy.data.objects.new(name, lamp)
        obj.location = xyz
        obj.rotation_euler = (Vector((0, 0, 14)) - Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
        studio.objects.link(obj)

    light("斜阳主光", (-46, -49, 55), 4.46, 4.2, (1, 0.835, 0.66), True)
    light("东侧柔光", (32, -41, 24), 6100, 32, (0.84, 0.92, 1))
    light("屋脊轮廓", (10, 27, 52), 20100, 29, (1, 0.915, 0.781))

    def camera(name, xyz, focus, lens):
        data = bpy.data.cameras.new(name)
        obj = bpy.data.objects.new(name, data)
        studio.objects.link(obj)
        obj.location = xyz
        obj.rotation_euler = (Vector(focus) - Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
        data.lens, data.sensor_fit, data.clip_end = lens, "HORIZONTAL", 1600
        return obj

    main = camera("全坛", (42, -177, 49), (0, 0, 11.9), 60)
    camera("南立面", (-4.5, -72, 12.1), (0, 0, 19.16), 66)
    camera("上檐匾额", (2.8, -24.1, 20.1), (0, -8.9, 23.32), 54)
    camera("檐下彩画", (-2.4, -22.1, 9.40), (0, -12.9, 10.87), 40)
    camera("俯瞰", (51, -79, 66), (0, 0, 18.0), 75)
    camera("御路石刻", (5.4, -56, 6), (0, -43.4, 2.3), 35)
    scene.camera = main
    configure_preview(scene, main, (0, 0, 15), distance=92, strength=1.23, rotation=1.22)
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = 3
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 3.0
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.use_denoising = True
    scene.cycles.samples = 14 if "--preview" in sys.argv else 56
    scene.cycles.adaptive_threshold = 0.024
    scene.render.resolution_x, scene.render.resolution_y = (
        (1500, 900) if "--preview" in sys.argv else (3200, 1920)
    )


def build():
    make_altar()
    timber()
    facade()
    for level in range(3):
        tile_roof(level)
        dougong(level)
        paintings(level)
    plaque()
    finial()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
