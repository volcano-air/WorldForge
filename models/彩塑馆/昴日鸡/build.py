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


def _ensure_nodes(m):
    if bpy.app.version < (5, 0, 0) or m.node_tree is None:
        m.use_nodes = True
    return m.node_tree.nodes, m.node_tree.links.new


def _mix_rgba(nodes, link, blend_type, fac, a, b, loc, clamp_factor=True):
    n = nodes.new("ShaderNodeMix")
    n.data_type = "RGBA"
    n.blend_type = blend_type
    n.clamp_factor = clamp_factor
    n.location = loc
    if isinstance(fac, (int, float)):
        n.inputs[0].default_value = fac
    else:
        link(fac, n.inputs[0])
    if isinstance(a, tuple):
        n.inputs[6].default_value = a
    else:
        link(a, n.inputs[6])
    if isinstance(b, tuple):
        n.inputs[7].default_value = b
    else:
        link(b, n.inputs[7])
    return n.outputs[2]


def _ao_node(nodes, distance, samples, loc):
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = samples
    ao.only_local = False
    ao.location = loc
    ao.inputs["Distance"].default_value = distance
    return ao.outputs["AO"]


def pigment(name, rgb, loss=0.05, metal=0, rough=0.72, clay_rgb=(0.24, 0.125, 0.072)):
    """Authentic Yuan mineral pigment over red-ochre clay ground (红泥地仗) with AO & edge wear."""
    m = bpy.data.materials.new(name)
    nodes, link = _ensure_nodes(m)
    m.diffuse_color = (*rgb, 1)
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Specular IOR Level"].default_value = 0.22 if metal < 0.15 else 0.40

    def node(k, x, y):
        ob = nodes.new("ShaderNode" + k)
        ob.location = x, y
        return ob

    geo = node("NewGeometry", -1320, 220)
    pos = geo.outputs["Position"]
    pointy = geo.outputs["Pointiness"]

    def noise(scale, detail, rough_n, y):
        n = node("TexNoise", -1060, y)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough_n
        link(pos, n.inputs[0])
        return n.outputs["Fac"]

    broad = noise(5.2, 5.0, 0.64, 520)
    patina = noise(23.0, 7.0, 0.68, 240)
    edge_n = noise(42.0, 6.0, 0.72, -40)
    pore = noise(380.0, 5.0, 0.70, -320)

    broad_mr = node("MapRange", -760, 520)
    link(broad, broad_mr.inputs[0])
    for i, v in enumerate((0.26, 0.74, 0.72, 1.15), 1):
        broad_mr.inputs[i].default_value = v
    base_col = _mix_rgba(nodes, link, "MULTIPLY", 1.0, (*rgb, 1), broad_mr.outputs["Result"], (-520, 480))

    patina_mr = node("MapRange", -760, 240)
    link(patina, patina_mr.inputs[0])
    for i, v in enumerate((0.24, 0.78, 0.74, 1.10), 1):
        patina_mr.inputs[i].default_value = v
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.88, base_col, patina_mr.outputs["Result"], (-300, 460))

    pore_mr = node("MapRange", -760, -320)
    link(pore, pore_mr.inputs[0])
    for i, v in enumerate((0.24, 0.76, 0.80, 1.05), 1):
        pore_mr.inputs[i].default_value = v
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.72, col, pore_mr.outputs["Result"], (-100, 460))

    if loss > 0.005:
        edge_mr = node("MapRange", -760, -40)
        link(pointy, edge_mr.inputs[0])
        edge_mr.inputs[1].default_value = 0.506
        edge_mr.inputs[2].default_value = 0.558
        edge_mr.inputs[3].default_value = 0.0
        edge_mr.inputs[4].default_value = 1.0

        patch_mr = node("MapRange", -760, 100)
        link(edge_n, patch_mr.inputs[0])
        thresh = max(0.50, 0.66 - loss * 1.45)
        patch_mr.inputs[1].default_value = thresh
        patch_mr.inputs[2].default_value = min(0.92, thresh + 0.14)
        patch_mr.inputs[3].default_value = 0.0
        patch_mr.inputs[4].default_value = 1.0

        wear_mul = node("Math", -500, 40)
        wear_mul.operation = "MULTIPLY"
        link(edge_mr.outputs["Result"], wear_mul.inputs[0])
        link(patch_mr.outputs["Result"], wear_mul.inputs[1])

        wear_scale = node("Math", -330, 40)
        wear_scale.operation = "MULTIPLY"
        wear_scale.inputs[1].default_value = min(0.72, 0.36 + loss * 3.8)
        link(wear_mul.outputs["Value"], wear_scale.inputs[0])

        rub_mr = node("MapRange", -520, -160)
        link(patina, rub_mr.inputs[0])
        rub_mr.inputs[1].default_value = max(0.68, 0.80 - loss * 1.1)
        rub_mr.inputs[2].default_value = max(0.79, 0.91 - loss * 1.0)
        rub_mr.inputs[3].default_value = 0.0
        rub_mr.inputs[4].default_value = min(0.32, loss * 3.5)

        wear_add = node("Math", -160, -20)
        wear_add.operation = "MAXIMUM"
        link(wear_scale.outputs["Value"], wear_add.inputs[0])
        link(rub_mr.outputs["Result"], wear_add.inputs[1])

        col = _mix_rgba(nodes, link, "MIX", wear_add.outputs["Value"], col, (*clay_rgb, 1), (80, 420))

        rough_mr = node("MapRange", -60, -140)
        link(wear_add.outputs["Value"], rough_mr.inputs[0])
        rough_mr.inputs[1].default_value = 0.0
        rough_mr.inputs[2].default_value = 1.0
        rough_mr.inputs[3].default_value = max(0.30, rough - 0.05)
        rough_mr.inputs[4].default_value = min(0.95, rough + 0.19)
        link(rough_mr.outputs["Result"], bs.inputs["Roughness"])
    else:
        rough_mr = node("MapRange", -120, -140)
        link(patina, rough_mr.inputs[0])
        rough_mr.inputs[1].default_value = 0.25
        rough_mr.inputs[2].default_value = 0.78
        rough_mr.inputs[3].default_value = max(0.18, rough - 0.06)
        rough_mr.inputs[4].default_value = min(0.95, rough + 0.06)
        link(rough_mr.outputs["Result"], bs.inputs["Roughness"])

    ao = _ao_node(nodes, 0.095, 8, (-120, 680))
    ao_mr = node("MapRange", 60, 660)
    link(ao, ao_mr.inputs[0])
    ao_mr.inputs[1].default_value = 0.18
    ao_mr.inputs[2].default_value = 0.96
    ao_mr.inputs[3].default_value = 0.0
    ao_mr.inputs[4].default_value = 1.0
    crevice_rgb = (rgb[0] * 0.28 + 0.025, rgb[1] * 0.23 + 0.015, rgb[2] * 0.20 + 0.012, 1)
    col = _mix_rgba(nodes, link, "MIX", ao_mr.outputs["Result"], crevice_rgb, col, (280, 440))
    link(col, bs.inputs["Base Color"])

    grain = None
    for tex, distance, strength, x in [
        (pore, 0.00072, 0.34 if loss else 0.16, -320),
        (patina, 0.0024, 0.28 if loss else 0.14, -80),
    ]:
        bump = node("Bump", x, -320)
        bump.inputs["Distance"].default_value = distance
        bump.inputs["Strength"].default_value = strength
        link(tex, bump.inputs["Height"])
        if grain is not None:
            link(grain, bump.inputs["Normal"])
        grain = bump.outputs["Normal"]
    link(grain, bs.inputs["Normal"])
    return m


def flesh_material(name, base_rgb, blush_rgb, crevice_rgb, rough=0.62, sss=0.042):
    """Warm aged Yuan clay-polychrome flesh (铅粉底 + 微暖赭红面颊晕染 + AO 褶皱阴沉)."""
    m = bpy.data.materials.new(name)
    nodes, link = _ensure_nodes(m)
    m.diffuse_color = (*base_rgb, 1)
    bs = nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.28
    bs.inputs["Subsurface Weight"].default_value = sss
    if "Subsurface Scale" in bs.inputs:
        bs.inputs["Subsurface Scale"].default_value = 0.009
    if "Subsurface Radius" in bs.inputs:
        bs.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)

    def node(k, x, y):
        ob = nodes.new("ShaderNode" + k)
        ob.location = x, y
        return ob

    pos = node("NewGeometry", -1180, 140).outputs["Position"]

    def noise(scale, detail, y):
        n = node("TexNoise", -940, y)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = 0.58
        link(pos, n.inputs[0])
        return n.outputs["Fac"]

    wash = noise(6.5, 3.0, 320)
    micro = noise(280.0, 4.0, -80)

    w_mr = node("MapRange", -680, 320)
    link(wash, w_mr.inputs[0])
    w_mr.inputs[1].default_value = 0.28
    w_mr.inputs[2].default_value = 0.72
    w_mr.inputs[3].default_value = 0.0
    w_mr.inputs[4].default_value = 0.46
    col = _mix_rgba(nodes, link, "MIX", w_mr.outputs["Result"], (*base_rgb, 1), (*blush_rgb, 1), (-420, 280))

    m_mr = node("MapRange", -680, -80)
    link(micro, m_mr.inputs[0])
    m_mr.inputs[1].default_value = 0.25
    m_mr.inputs[2].default_value = 0.75
    m_mr.inputs[3].default_value = 0.90
    m_mr.inputs[4].default_value = 1.04
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.65, col, m_mr.outputs["Result"], (-180, 280))

    ao = _ao_node(nodes, 0.055, 8, (-420, 520))
    ao_mr = node("MapRange", -180, 520)
    link(ao, ao_mr.inputs[0])
    ao_mr.inputs[1].default_value = 0.26
    ao_mr.inputs[2].default_value = 0.96
    ao_mr.inputs[3].default_value = 0.0
    ao_mr.inputs[4].default_value = 1.0
    col = _mix_rgba(nodes, link, "MIX", ao_mr.outputs["Result"], (*crevice_rgb, 1), col, (80, 300))
    link(col, bs.inputs["Base Color"])

    r_mr = node("MapRange", -420, -240)
    link(wash, r_mr.inputs[0])
    r_mr.inputs[1].default_value = 0.28
    r_mr.inputs[2].default_value = 0.74
    r_mr.inputs[3].default_value = max(0.46, rough - 0.11)
    r_mr.inputs[4].default_value = min(0.84, rough + 0.09)
    link(r_mr.outputs["Result"], bs.inputs["Roughness"])

    bump = node("Bump", -120, -260)
    bump.inputs["Distance"].default_value = 0.00045
    bump.inputs["Strength"].default_value = 0.09
    link(micro, bump.inputs["Height"])
    link(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def gilt_material(name, gold_rgb=(0.72, 0.52, 0.21), bole_rgb=(0.25, 0.088, 0.046), wear=0.20, rough=0.36):
    """Antique 沥粉贴金 gold leaf over warm vermilion-ochre bole (朱红金胶地)."""
    m = bpy.data.materials.new(name)
    nodes, link = _ensure_nodes(m)
    m.diffuse_color = (*gold_rgb, 1)
    bs = nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.55

    def node(k, x, y):
        ob = nodes.new("ShaderNode" + k)
        ob.location = x, y
        return ob

    geo = node("NewGeometry", -1140, 120)
    pos = geo.outputs["Position"]
    n_wear = node("TexNoise", -900, 180)
    n_wear.inputs["Scale"].default_value = 28.0
    n_wear.inputs["Detail"].default_value = 5.0
    n_wear.inputs["Roughness"].default_value = 0.62
    link(pos, n_wear.inputs[0])

    n_fine = node("TexNoise", -900, -140)
    n_fine.inputs["Scale"].default_value = 340.0
    n_fine.inputs["Detail"].default_value = 4.0
    link(pos, n_fine.inputs[0])

    w_mr = node("MapRange", -640, 180)
    link(n_wear.outputs["Fac"], w_mr.inputs[0])
    w_mr.inputs[1].default_value = max(0.32, 0.72 - wear)
    w_mr.inputs[2].default_value = min(0.95, 0.88 - wear * 0.6)
    w_mr.inputs[3].default_value = 0.0
    w_mr.inputs[4].default_value = 0.85

    ao = _ao_node(nodes, 0.045, 8, (-640, 420))
    ao_mr = node("MapRange", -400, 420)
    link(ao, ao_mr.inputs[0])
    ao_mr.inputs[1].default_value = 0.25
    ao_mr.inputs[2].default_value = 0.95
    ao_mr.inputs[3].default_value = 0.28
    ao_mr.inputs[4].default_value = 1.0

    col = _mix_rgba(nodes, link, "MIX", w_mr.outputs["Result"], (*gold_rgb, 1), (*bole_rgb, 1), (-340, 180))
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.85, col, ao_mr.outputs["Result"], (-100, 220))
    link(col, bs.inputs["Base Color"])

    met_mr = node("MapRange", -340, -10)
    link(w_mr.outputs["Result"], met_mr.inputs[0])
    met_mr.inputs[1].default_value = 0.0
    met_mr.inputs[2].default_value = 1.0
    met_mr.inputs[3].default_value = 0.88
    met_mr.inputs[4].default_value = 0.06
    link(met_mr.outputs["Result"], bs.inputs["Metallic"])

    r_mr = node("MapRange", -340, -210)
    link(w_mr.outputs["Result"], r_mr.inputs[0])
    r_mr.inputs[1].default_value = 0.0
    r_mr.inputs[2].default_value = 1.0
    r_mr.inputs[3].default_value = rough
    r_mr.inputs[4].default_value = 0.78
    link(r_mr.outputs["Result"], bs.inputs["Roughness"])

    bump = node("Bump", -100, -220)
    bump.inputs["Distance"].default_value = 0.0005
    bump.inputs["Strength"].default_value = 0.14
    link(n_fine.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def glazed_material(name, rgb, rough=0.14, coat=0.90, coat_rough=0.06):
    """Glazed inlaid glass/obsidian eye or lacquered lip detail."""
    m = bpy.data.materials.new(name)
    nodes, link = _ensure_nodes(m)
    m.diffuse_color = (*rgb, 1)
    bs = nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Specular IOR Level"].default_value = 0.62
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = coat_rough
    return m


flesh = flesh_material("粉面", (0.495, 0.348, 0.268), (0.452, 0.245, 0.182), (0.205, 0.118, 0.088), rough=0.68, sss=0.042)
powder = flesh_material("粉底 · 浅赭", (0.372, 0.252, 0.178), (0.325, 0.195, 0.138), (0.155, 0.096, 0.065), rough=0.72, sss=0.025)
lining = pigment("米白 · 里衣", (0.472, 0.398, 0.336), 0.036, rough=0.80)
edge = pigment("象牙色 · 帛", (0.538, 0.452, 0.366), 0.034, rough=0.78)
brow = pigment("黛色", (0.048, 0.022, 0.015), 0, rough=0.62)
ink = pigment("墨线", (0.010, 0.006, 0.005), 0, rough=0.45)
iris = glazed_material("瞳仁 · 琥珀釉", (0.052, 0.021, 0.010), rough=0.14, coat=0.92, coat_rough=0.05)
pupil = glazed_material("瞳孔 · 黑釉", (0.006, 0.004, 0.004), rough=0.06, coat=0.98, coat_rough=0.03)
eye = glazed_material("眼白", (0.642, 0.578, 0.482), rough=0.30, coat=0.40, coat_rough=0.14)
rouge = glazed_material("淡绛 · 唇", (0.238, 0.072, 0.052), rough=0.48, coat=0.18, coat_rough=0.30)
hair = pigment("褪墨 · 鬓发", (0.225, 0.175, 0.152), 0.024, rough=0.64)
silver = pigment("发丝 · 粉化", (0.375, 0.322, 0.275), 0.018, rough=0.66)
cinnabar = pigment("朱砂", (0.265, 0.046, 0.038), 0.042, rough=0.66)
wine = pigment("绛", (0.215, 0.028, 0.034), 0.028, rough=0.68)
rose = pigment("胭脂", (0.385, 0.035, 0.054), 0.028, rough=0.66)
jade = pigment("石绿", (0.055, 0.145, 0.088), 0.042, rough=0.72)
azurite = pigment("石青", (0.018, 0.112, 0.118), 0.034, rough=0.70)
forest = pigment("衣褶 · 深绿", (0.044, 0.102, 0.070), 0.030, rough=0.74)
patina = pigment("地仗 · 褐", (0.115, 0.052, 0.034), 0.048, rough=0.80)
ochre = pigment("裙地 · 土红", (0.238, 0.098, 0.058), 0.038, rough=0.74)
bronze = gilt_material("赭金", (0.46, 0.288, 0.128), (0.19, 0.075, 0.040), wear=0.35, rough=0.44)
gilt = gilt_material("残金", (0.74, 0.535, 0.220), (0.25, 0.092, 0.046), wear=0.20, rough=0.34)
plinth = pigment("座 · 岩绿", (0.055, 0.098, 0.082), 0.054, rough=0.82, clay_rgb=(0.20, 0.112, 0.065))
clay = pigment("旧泥", (0.185, 0.118, 0.074), 0.024, rough=0.88, clay_rgb=(0.14, 0.085, 0.052))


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


copper = pigment("冠带 · 乌金", (0.145, 0.092, 0.054), 0.038, 0.22, rough=0.58)
dark = pigment("重赭 · 衣缘", (0.068, 0.046, 0.033), 0.034, rough=0.76)
leaf = pigment("浅绿", (0.118, 0.245, 0.168), 0.040, rough=0.72)
moss = pigment("青灰", (0.098, 0.148, 0.112), 0.034, rough=0.76)
ivory = pigment("粉白", (0.625, 0.548, 0.438), 0.015, rough=0.68)
flax = pigment("银白", (0.495, 0.468, 0.392), 0.016, 0.14, rough=0.60)
shadow = pigment("褶内", (0.032, 0.019, 0.016), 0.010, rough=0.84)
maroon = pigment("胭脂 · 袍", (0.245, 0.032, 0.044), 0.034, rough=0.66)
dust = gilt_material("灰金 · 细线", (0.64, 0.468, 0.205), (0.22, 0.090, 0.045), wear=0.30, rough=0.40)
pale = pigment("彩绘 · 眉", (0.075, 0.044, 0.030), 0, rough=0.60)
lid = flesh_material("眼缘", (0.378, 0.225, 0.172), (0.325, 0.162, 0.122), (0.16, 0.085, 0.062), rough=0.60, sss=0.03)
lip = glazed_material("唇线", (0.148, 0.028, 0.026), rough=0.46, coat=0.18, coat_rough=0.32)
lip_inner = pigment("口腔", (0.018, 0.004, 0.005), 0, rough=0.82)
teeth = pigment("牙", (0.56, 0.495, 0.392), 0, rough=0.38)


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


# A continuous face cut through horizontal sections, sculpted brow, deep orbits, dignified scholar jaw & chin.
HEAD = [
    (96, 1, 2, 0),
    (101, 19, 29, -4),
    (114, 33, 43, -4),
    (134, 38.2, 47, -2),
    (149, 39.4, 48.5, -1),
    (165, 39.6, 49.0, 0.8),
    (181, 38.0, 47.4, 2.4),
    (195, 35.6, 45.0, 4.4),
    (205, 32.8, 39.6, 8.2),
    (215, 27.6, 32.6, 14.0),
    (225, 20.6, 24.4, 21.4),
    (232, 12.2, 15.2, 27.5),
    (235.1, 2, 3, 33.5),
]


def shape(u, h):
    x = abs(u)

    def g(a, b, w, d):
        return bell(x - a, w) * bell(h - b, d)

    # Gentle noble brow ridge (眉弓) + deeper orbital sockets (眼窝) for serene scholar eyes.
    f = 5.6 * g(15.5, 151.5, 14.2, 5.4) + 1.8 * g(0.0, 152.5, 7.2, 5.0)
    f -= 7.4 * g(17.4, 162.5, 11.8, 6.8)
    f += 1.7 * g(17.6, 163.5, 7.4, 3.6)
    # Soft warm cheekbones (颧骨) & tapered dignified jawline.
    f += 4.9 * g(21.8, 177.2, 11.0, 10.6) - 1.5 * g(23.5, 195.8, 8.5, 8.5)
    # Smooth nose bridge, rounded tip, flared alae (鼻翼), recessed nostrils (鼻孔).
    f += 10.0 * g(0.0, 174.5, 5.0, 15.5) + 10.6 * g(0.0, 183.4, 5.1, 4.8)
    f += 6.8 * g(5.9, 184.5, 3.5, 3.7) - 1.9 * g(8.6, 181.8, 1.9, 4.2)
    f -= 4.4 * g(4.2, 186.6, 1.95, 1.12)
    # Philtrum (人中) groove & subtle smiling cheek lift.
    f += 1.55 * g(1.8, 190.8, 1.05, 3.5) - 1.15 * g(0.0, 191.2, 1.05, 3.2)
    f += 1.45 * g(12.2, 195.5, 3.4, 4.6) - 1.25 * g(9.8, 198.2, 2.0, 2.1)
    # Soft lip cushion with recessed inner oral cavity & balanced noble chin (no bloated bulge).
    f += 3.2 * g(0.0, 199.0, 11.8, 6.4) - 3.8 * g(0.0, 198.2, 7.4, 1.95)
    f += 3.1 * g(0.0, 214.2, 11.2, 7.4) - 1.8 * g(0.0, 206.4, 7.4, 2.2)
    return f


def skin(u, h, offset=0):
    w, d, b = section(HEAD, h)
    return place(u, b + d * sqrt(max(0.001, 1 - (u / w) ** 2)) + shape(u, h) + offset, h)


def portrait():
    p = Sculpture()
    rows = []
    for j in range(289):
        h = 96 + 139.1 * j / 288
        w, d, b = section(HEAD, h)
        row = []
        for a in circle(288):
            u = w * sin(a)
            f = b + d * cos(a) + shape(u, h) * min(1, max(0, cos(a) * 3))
            row.append(place(u, f, h))
        rows.append(row)
    p.loft(rows, flesh)

    def trace(m, path, n=5):
        p.cord(m, [(*skin(x, h, v), r) for x, h, v, r in spline(path, n)], 1, 12)

    for s in (-1, 1):
        p.orb(flesh, *place(36.8 * s, 0.0, 180.5), 4.6, 7.6, 15.8, 28, -s * 0.72)

        def ear(m, pts):
            p.cord(m, [(*place(x * s, f, h), r) for x, f, h, r in pts], 6, sides=12)

        ear(
            flesh,
            [
                (35.8, 4.2, 173, 2.0),
                (39.0, 6.2, 165, 2.1),
                (43.0, 3.2, 165, 1.85),
                (44.0, 0.2, 170.2, 1.95),
                (43.1, 2.2, 181, 1.7),
                (40.7, 4.2, 192, 1.8),
                (38.0, 4.0, 199, 2.55),
                (35.8, 3.0, 196, 2.35),
            ],
        )
        ear(
            powder,
            [(39.0, 7.0, 169, 1.08), (41.4, 6.9, 174.2, 2.22), (40.8, 7.6, 181, 2.0), (40.0, 6.2, 188, 0.55)],
        )
        ear(
            flesh,
            [(40.2, 8.15, 173, 0.85), (39.8, 8.75, 177, 1.08), (41.0, 8.65, 180.2, 0.92), (40.0, 8.35, 184, 0.62)],
        )
        # Recessed dark nostrils inside sculpted alae.
        p.orb(lip_inner, *skin(s * 4.15, 186.65, 0.12), 1.38, 0.82, 0.78, 16)
        trace(
            powder,
            [
                (s * 2.2, 186.8, 0.04, 0.14),
                (s * 4.1, 186.3, 0.22, 0.70),
                (s * 5.9, 186.35, 0.14, 0.54),
                (s * 7.2, 186.9, 0.05, 0.12),
            ],
        )

        # Serene alert inlaid glazed scholar eyes inside deep orbital sockets (no stark comic outline!).
        ex, eh = s * 17.5, 162.8
        e_base = skin(ex, eh, -2.45)
        p.orb(eye, *e_base, 5.2, 4.0, 4.1, 32)
        gx, gh = ex - s * 0.35, eh - 0.15
        p.orb(iris, *skin(gx, gh, 0.96), 2.95, 1.32, 2.70, 28)
        p.orb(pupil, *skin(gx, gh, 1.52), 1.56, 0.68, 1.46, 22)

        def lidpoint(a, b):
            x = s * (8.6 + 18.4 * a)
            r = sin(pi * a) ** 0.78
            mid = 164.4 - 2.6 * a + 0.25 * sin(pi * a) - 0.40 * a * a
            h = mid + r * (-2.25 + 4.25 * b)
            v = 0.80 + 1.95 * r * sin(pi * b)
            return x, h, v

        for lower in (0, 1):
            lid_rows = []
            for j in range(29):
                a = 0.002 + 0.996 * j / 28
                x, h, v = lidpoint(a, lower)
                k = sin(pi * a) ** 0.56
                ring = []
                for q in range(13):
                    th = tau * q / 12
                    rad_h = (0.76 if lower else 1.04) * (0.25 + 0.92 * k)
                    rad_v = (0.90 if lower else 1.34) * (0.22 + 0.92 * k)
                    shift_h = (0.80 if lower else -0.98) * k
                    ring.append(skin(x, h + shift_h + rad_h * cos(th), (0.86 + 0.40 * k) + rad_v * sin(th)))
                lid_rows.append(ring)
            p.loft(lid_rows, flesh, True, True, flip=False)
            if not lower:
                arc = []
                for j in range(25):
                    a = 0.004 + 0.992 * j / 24
                    x, h, v = lidpoint(a, lower)
                    k = sin(pi * a) ** 0.52
                    arc.append((x, h - 0.10 * k, 1.40 + 0.58 * k, 0.14 + 0.60 * k))
                trace(ink, arc, 2)
            else:
                arc = []
                for j in range(25):
                    a = 0.004 + 0.992 * j / 24
                    x, h, v = lidpoint(a, lower)
                    k = sin(pi * a) ** 0.52
                    arc.append((x, h + 0.14 * k, 1.24 + 0.44 * k, 0.08 + 0.22 * k))
                trace(powder, arc, 2)

        # Gentle eyelid crease (眼褶) & smiling lower-lid cushion (卧蚕).
        trace(
            powder,
            [
                (s * 9.5, 160.8, 0.65, 0.12),
                (s * 14.0, 158.1, 0.90, 0.22),
                (s * 19.6, 157.0, 0.84, 0.24),
                (s * 25.8, 158.3, 0.42, 0.10),
            ],
        )
        # Graceful smooth arched willow-leaf eyebrows (柳叶儒眉) without inner peak kink.
        trace(
            flesh,
            [
                (s * 6.0, 153.2, 0.42, 0.55),
                (s * 11.4, 149.4, 0.30, 1.75),
                (s * 18.0, 147.6, 0.22, 1.95),
                (s * 24.8, 147.8, 0.16, 1.45),
                (s * 30.8, 150.2, 0.05, 0.35),
            ],
        )
        trace(
            brow,
            [
                (s * 6.8, 152.9, 0.80, 0.44),
                (s * 12.2, 149.2, 1.42, 1.08),
                (s * 18.6, 147.6, 1.66, 1.04),
                (s * 25.2, 147.9, 1.28, 0.72),
                (s * 31.2, 150.4, 0.28, 0.16),
            ],
            n=6,
        )
        trace(
            ink,
            [
                (s * 7.8, 152.6, 0.98, 0.22),
                (s * 13.4, 148.8, 1.62, 0.66),
                (s * 19.8, 147.3, 1.74, 0.56),
                (s * 26.0, 147.9, 1.32, 0.34),
                (s * 30.8, 150.2, 0.35, 0.10),
            ],
            n=6,
        )

    # Refined slightly parted speaking scholar mouth: dark recessed cavity + continuous sculpted teeth ridge.
    def mouth(u, v):
        arch = sqrt(max(0, 1 - u * u))
        return skin(
            u * 9.0, 198.2 - 0.78 * u * u + (v - 0.5) * 4.8 * arch, 0.12 + 0.42 * arch * sin(pi * v)
        )

    p.loft(
        [[mouth(0.999 * (i / 30 - 1), j / 12) for i in range(61)] for j in range(13)], lip_inner, False, False
    )
    tooth_rows = []
    for i in range(37):
        u = -0.74 + 1.48 * i / 36
        arch = sqrt(max(0, 1 - u * u))
        groove = 0.16 * (1 - abs(sin(u * 4.0 * pi)) ** 0.78)
        col_pts = []
        for j in range(7):
            v = j / 6
            h_t = 196.7 - 0.45 * u * u + v * 2.15 * arch
            off = 0.58 - groove + 0.30 * sin(pi * v)
            col_pts.append(skin(u * 8.2, h_t, off))
        tooth_rows.append(col_pts)
    p.loft(tooth_rows, teeth, False, False, flip=False)

    # Softly modeled scholar lips (removed stark outer dark liner so lips look sculpted, not drawn!).
    trace(
        rouge,
        [
            (-9.2, 197.2, 0.45, 0.40),
            (-6.0, 195.9, 0.94, 1.24),
            (-2.6, 195.5, 1.22, 1.24),
            (0.0, 195.85, 1.30, 1.06),
            (2.8, 195.45, 1.22, 1.26),
            (6.4, 195.8, 0.90, 1.20),
            (9.2, 197.3, 0.42, 0.38),
        ],
        n=6,
    )
    trace(
        rouge,
        [
            (-8.6, 199.1, 0.46, 0.44),
            (-5.2, 200.85, 1.18, 1.48),
            (0.2, 200.88, 1.42, 1.52),
            (5.6, 200.80, 1.16, 1.36),
            (8.9, 198.4, 0.44, 0.32),
        ],
        n=6,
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
    # Back hair mass beneath the crown cap (darker ink-brown shade matching traditional Yuan bun).
    p.orb(brow, *place(0, -15, 158), 37.8, 36.2, 48.5, 36)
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
            gilt,
            [
                (sx * 3, 30.2, 82, 1.2),
                (sx * 8, 31.2, 81 - 7 * cos(a), 2.35),
                (sx * 14, 29.5, 79 - 12 * cos(a), 2.55),
                (sx * 16, 26.2, 77 - 17 * cos(a), 0.35),
            ],
        )
        link(
            bronze,
            [
                (sx * 4, 33.1, 81, 0.38),
                (sx * 9, 33.1, 80 - 8 * cos(a), 0.72),
                (sx * 14, 31.2, 79 - 12 * cos(a), 0.25),
            ],
        )
    p.orb(gilt, *place(0, 35.0, 82), 5.6, 5.0, 5.5, 24)
    p.orb(copper, *place(0, 39.3, 107.6), 12.1, 5.23, 11.99, 28)
    for i in range(12):
        a = i * tau / 12
        x, t = sin(a), cos(a)
        link(
            copper,
            [
                (x * 8, 40, 107.6 + t * 7, 3.3),
                (x * 14, 37, 107.6 + t * 12, 4.25),
                (x * 18, 33, 107.6 + t * 15, 1.15),
            ],
        )
        p.orb(gilt, *place(14 * x, 41.2, 107.6 + 12 * t), 1.65, 1.48, 1.78, 16)
    for r, m, v in ((10.88, dark, 1.55), (9.51, gilt, 1.20), (7.81, bronze, 1.05)):
        link(m, [(r * sin(a), 44.3, 107.6 + r * cos(a), v) for a in circle(40) + [tau]], 2, 10)
    p.orb(gilt, *place(0, 44.7, 107.6), 7.6, 3.2, 7.2, 24)
    p.emit("冠饰 · 折面、花钿与交叠浅带")


def sun_disk():
    """Museum-grade Yuan Dynasty 沥粉贴金 high-relief solar rooster inside a crimson lacquer sun disk."""
    p = Sculpture()
    cx, cz = -111.0, 288.0
    red = pigment("日轮 · 朱髹", (0.315, 0.036, 0.044), 0.018, rough=0.46, clay_rgb=(0.22, 0.095, 0.055))
    red_comb = glazed_material("鸡冠 · 朱漆", (0.42, 0.042, 0.040), rough=0.38, coat=0.45, coat_rough=0.18)
    rooster_gold = gilt_material("金鸡 · 贴金", (0.76, 0.56, 0.22), (0.24, 0.09, 0.042), wear=0.16, rough=0.30)
    rooster_bronze = gilt_material("金鸡 · 赭铜", (0.36, 0.225, 0.105), (0.12, 0.055, 0.030), wear=0.30, rough=0.42)
    rooster_dark = pigment("金鸡 · 乌漆羽地", (0.068, 0.038, 0.028), 0.012, rough=0.52)
    beak_mat = gilt_material("鸡喙 · 赭金", (0.64, 0.44, 0.17), (0.22, 0.10, 0.045), wear=0.15, rough=0.36)
    bird_eye = glazed_material("鸡眸 · 黑釉", (0.008, 0.005, 0.004), rough=0.05, coat=0.98, coat_rough=0.03)
    rim_gold = gilt_material("日轮 · 沥粉金边", (0.78, 0.57, 0.225), (0.26, 0.095, 0.048), wear=0.14, rough=0.32)
    pale = pigment("云头 · 粉绿", (0.215, 0.495, 0.308), 0.026, rough=0.66)
    middle = pigment("云气 · 石绿", (0.068, 0.265, 0.158), 0.032, rough=0.68)

    # Gently domed vermilion lacquer disk framed by a crisp stepped antique-gold sun rim (沥粉贴金).
    sections = [
        (180.6, 1.0),
        (180.6, 31.8),
        (180.9, 33.6),
        (182.2, 35.1),
        (184.4, 35.4),
        (188.6, 35.3),
        (190.4, 34.8),
        (191.2, 33.6),
        (191.3, 31.4),
        (191.6, 22.0),
        (191.8, 10.0),
        (191.8, 1.0),
    ]
    p.loft([[(cx + r * cos(a), f, cz + r * sin(a)) for a in circle(128)] for f, r in sections], red)

    # Seamless closed torus rings (no 3 o'clock cord cap pinch seam!).
    for rad, f_off, thick in ((34.1, 191.85, 1.38), (32.3, 191.70, 0.52), (30.9, 191.60, 0.30)):
        ring_rows = []
        n_seg = 112
        for i in range(n_seg + 1):
            a = tau * (i % n_seg) / n_seg
            ca, sa = cos(a), sin(a)
            ring_rows.append(
                [
                    (cx + (rad + thick * cos(th)) * ca, f_off + thick * 0.72 * sin(th), cz + (rad + thick * cos(th)) * sa)
                    for th in circle(12)
                ]
            )
        p.loft(ring_rows, rim_gold, closed=True, caps=False, flip=False)

    def relief_coord(x, y, f_add=0.0):
        return (cx + x, 191.65 + f_add, cz + y)

    def feather_blade(mat, spine_pts, width_pts, h_pts, ridge_mat=None, bed=191.55):
        """Sculpted curved tapered feather blade with optional raised central rachis quill spine."""
        n_s = len(spine_pts)
        packed = [(spine_pts[i][0], spine_pts[i][1], width_pts[i], h_pts[i]) for i in range(n_s)]
        curve = spline(packed, 6)
        rows = []
        ridge_pts = []
        for i, (x, y, w, h) in enumerate(curve):
            a, b = curve[max(0, i - 1)], curve[min(len(curve) - 1, i + 1)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            d = max(0.0001, sqrt(dx * dx + dy * dy))
            nx, ny = -dy / d, dx / d
            ww = max(0.08, w)
            hh = max(0.06, h)
            ring = []
            for k in range(16):
                th = tau * k / 16
                ct, st = cos(th), sin(th)
                # Slightly flattened, softly keeled blade profile.
                arch = (1.0 - 0.18 * st * st) if ct > 0 else 0.45
                ring.append((cx + x + nx * ww * st, bed + hh * ct * arch, cz + y + ny * ww * st))
            rows.append(ring)
            ridge_pts.append((cx + x, bed + hh * 0.96, cz + y, max(0.08, ww * 0.18)))
        p.loft(rows, mat, flip=False)
        if ridge_mat is not None:
            p.cord(ridge_mat, ridge_pts, n=1, sides=6, ratio=0.7)

    # Low sculpted cloud crest inside bottom of sun disk so claws stand firmly on cloud, not floating!
    for ux, uy, rx, ry, h in (
        (-5.5, 13.8, 5.2, 2.2, 1.5),
        (1.0, 14.3, 6.2, 2.4, 1.65),
        (7.2, 13.9, 4.8, 2.1, 1.45),
    ):
        p.orb(middle, *relief_coord(ux, uy, 0.45), rx, h, ry, 18)
        p.cord(
            pale,
            [
                (*relief_coord(ux - rx * 0.72, uy - 0.25, 0.95), 0.35),
                (*relief_coord(ux, uy - 0.75, 1.25), 0.52),
                (*relief_coord(ux + rx * 0.72, uy - 0.15, 0.92), 0.32),
            ],
            n=2,
            sides=8,
        )

    # Sturdy avian legs: feathered thighs, hock joint, scaled tarsi, rear spur & splayed clawed toes.
    for hip_x, knee_x, foot_x, f_bias in ((-1.8, -0.4, -4.2, 0.55), (5.8, 7.6, 4.4, 0.0)):
        # Feathered drumstick thigh emerging naturally from lower belly plumage.
        feather_blade(
            rooster_bronze,
            [(hip_x, -0.8), (hip_x + 0.6, 2.2), (knee_x, 4.8)],
            [3.2, 2.5, 1.35],
            [2.05, 1.85, 1.35],
            ridge_mat=rooster_gold,
            bed=191.55 + f_bias * 0.5,
        )
        # Articulated scaled tarsus descending to the cloud crest.
        tarsus = [
            (*relief_coord(knee_x, 4.6, 0.55 + f_bias), 1.05),
            (*relief_coord(knee_x - 1.1, 7.8, 0.65 + f_bias), 0.85),
            (*relief_coord(foot_x + 0.2, 11.4, 0.62 + f_bias), 0.78),
            (*relief_coord(foot_x, 12.6, 0.60 + f_bias), 0.85),
        ]
        p.cord(beak_mat, tarsus, n=3, sides=10, ratio=0.72)
        # Fine rear spur (鸡距).
        p.cord(
            beak_mat,
            [(*relief_coord(foot_x + 1.0, 9.8, 0.65 + f_bias), 0.52), (*relief_coord(foot_x + 2.8, 9.3, 0.72 + f_bias), 0.14)],
            n=2,
            sides=7,
        )
        # Three splayed front toes + one rear hallux gripping the cloud crest.
        for dx, dy, w0 in ((-5.2, 1.3, 0.58), (-4.0, 2.1, 0.54), (-2.1, 2.5, 0.48), (3.1, 1.3, 0.52)):
            p.cord(
                beak_mat,
                [
                    (*relief_coord(foot_x, 12.5, 0.65 + f_bias), w0),
                    (*relief_coord(foot_x + dx * 0.62, 12.5 + dy * 0.55, 0.72 + f_bias), w0 * 0.72),
                    (*relief_coord(foot_x + dx, 12.5 + dy, 0.42 + f_bias), 0.16),
                ],
                n=2,
                sides=8,
                ratio=0.75,
            )

    # Full proud torso volume (deep dark lacquer base beneath overlapping golden feathers).
    feather_blade(
        rooster_dark,
        [(-12.2, -5.8), (-6.8, -4.6), (0.8, -3.9), (8.2, -5.2), (13.4, -8.2)],
        [4.8, 7.6, 8.2, 6.2, 2.6],
        [2.7, 3.6, 3.8, 3.1, 1.6],
        bed=191.50,
    )

    # Sweeping multi-layered arched sickle tail plumes (major + lesser sickles & coverts).
    major_sickles = [
        ([(8.0, -7.8), (14.6, -15.4), (22.8, -17.2), (27.6, -10.8), (28.2, -1.8)], [2.1, 2.35, 2.05, 1.35, 0.25], rooster_gold),
        ([(8.6, -7.0), (16.4, -13.2), (24.4, -12.6), (28.6, -4.8), (28.0, 4.4)], [1.9, 2.15, 1.85, 1.25, 0.24], rooster_gold),
        ([(9.2, -6.2), (17.2, -10.2), (24.8, -7.8), (28.2, 0.8), (26.4, 9.2)], [1.75, 1.95, 1.68, 1.12, 0.22], rooster_bronze),
    ]
    for pts, ws, mat in major_sickles:
        feather_blade(mat, pts, ws, [1.05, 1.75, 1.65, 1.15, 0.32], ridge_mat=rooster_gold if mat is rooster_bronze else rim_gold, bed=191.52)

    lesser_sickles = [
        ([(7.2, -7.2), (13.8, -12.6), (20.4, -12.2), (23.8, -6.4)], [1.6, 1.8, 1.4, 0.25], rooster_dark),
        ([(8.0, -6.0), (14.6, -9.2), (20.8, -6.6), (23.4, 0.2)], [1.5, 1.68, 1.3, 0.22], rooster_gold),
        ([(8.2, -4.8), (14.0, -6.0), (19.4, -1.8), (21.6, 4.8)], [1.35, 1.55, 1.18, 0.22], rooster_bronze),
        ([(7.5, -4.0), (12.8, -3.5), (17.0, 1.2), (18.2, 6.2)], [1.25, 1.4, 1.05, 0.20], rooster_dark),
        ([(6.5, -3.4), (11.2, -1.8), (14.6, 2.8)], [1.2, 1.25, 0.3], rooster_bronze),
    ]
    for i, (pts, ws, mat) in enumerate(lesser_sickles):
        feather_blade(mat, pts, ws, [1.2, 1.6, 1.2, 0.35][: len(pts)], ridge_mat=rooster_gold, bed=191.68 + 0.08 * (i % 2))

    # Puffed sculpted breast with overlapping antique-gold scalloped chest plumage.
    for row_i, (bx, by, n_sc, rad) in enumerate([(-11.2, -6.0, 4, 2.0), (-8.8, -3.0, 4, 2.2), (-5.8, -0.4, 4, 2.1)]):
        for k in range(n_sc):
            ang = -0.35 + k * 0.42
            px = bx + rad * 1.15 * sin(ang)
            py = by + rad * 0.65 * cos(ang)
            feather_blade(
                rooster_bronze if (row_i + k) % 2 else rooster_gold,
                [(px - 1.4, py - 1.6), (px + 0.4, py + 0.4), (px + 1.8, py + 2.0)],
                [1.4, 1.8, 0.55],
                [1.2, 1.65, 0.65],
                bed=192.25 + 0.12 * row_i,
            )

    # 3-tier carved overlapping folded wing (scapulars, mid coverts, curved primary flights).
    # Tier 3 (back): 6 sweeping curved tapered primary flight feathers (staggered length, no blocky chop!).
    for i in range(6):
        wy = -7.6 + i * 1.36
        tip_x = 16.4 - i * 0.85 + 0.8 * sin(i)
        feather_blade(
            rooster_gold if i % 2 == 0 else rooster_bronze,
            [(-4.5 + i * 0.32, wy - 0.5), (3.6 + i * 0.38, wy + 0.6), (10.8 + i * 0.22, wy + 1.4), (tip_x, wy + 1.75 + 0.15 * i)],
            [1.15, 1.46, 1.15, 0.10],
            [1.25, 1.72, 1.25, 0.20],
            ridge_mat=rim_gold,
            bed=192.95 + 0.08 * (i % 3),
        )
    # Tier 2 (middle): 5 overlapping curved secondary covert blades.
    for i in range(5):
        wy = -8.2 + i * 1.42
        feather_blade(
            rooster_bronze if i % 2 == 0 else rooster_dark,
            [(-7.6 + i * 0.3, wy - 0.2), (-2.0 + i * 0.35, wy + 0.72), (4.2 + i * 0.22, wy + 1.05)],
            [1.25, 1.58, 0.22],
            [1.25, 1.78, 0.34],
            ridge_mat=rooster_gold,
            bed=193.55 + 0.07 * (i % 2),
        )
    # Tier 1 (upper shoulder): tight overlapping antique-gold scapular scales.
    for i in range(4):
        wy = -8.6 + i * 1.45
        feather_blade(
            rooster_gold,
            [(-9.4, wy - 0.2), (-5.8, wy + 0.45), (-2.4, wy + 0.72)],
            [1.2, 1.55, 0.4],
            [1.1, 1.68, 0.5],
            bed=194.15,
        )

    # Proud arched S-curve neck blending seamlessly into chest + fuller cascading golden hackle plumes (颈羽).
    feather_blade(
        rooster_bronze,
        [(-18.2, -17.2), (-15.8, -14.5), (-12.8, -9.8), (-9.4, -4.8), (-5.5, -2.5)],
        [2.6, 3.1, 4.1, 4.9, 4.2],
        [2.0, 2.4, 3.0, 3.1, 2.2],
        bed=191.75,
    )
    for i in range(7):
        t = i / 6.0
        sx0 = -17.0 + 5.8 * t
        sy0 = -15.8 + 7.2 * t
        feather_blade(
            rooster_gold if i % 2 == 0 else rooster_bronze,
            [(sx0, sy0), (sx0 + 2.8, sy0 + 2.2), (sx0 + 6.2, sy0 + 3.6)],
            [1.05, 1.40, 0.16],
            [1.15, 1.62, 0.32],
            ridge_mat=rim_gold,
            bed=193.05 + 0.16 * t,
        )

    # Regal head, sharp parted crowing beak, 5-tooth serrated crimson comb, wattles & inlaid eye.
    p.orb(rooster_gold, *relief_coord(-18.1, -17.7, 1.85), 3.6, 2.3, 3.1, 24)
    # Slightly parted curved upper & lower golden beak (昂首欲啼).
    p.cord(
        beak_mat,
        [
            (*relief_coord(-20.8, -18.2, 1.9), 1.35),
            (*relief_coord(-23.8, -17.4, 2.0), 0.92),
            (*relief_coord(-26.1, -15.8, 1.9), 0.18),
        ],
        n=3,
        sides=10,
        ratio=0.72,
    )
    p.cord(
        beak_mat,
        [
            (*relief_coord(-20.8, -16.9, 1.8), 1.02),
            (*relief_coord(-23.2, -16.1, 1.85), 0.68),
            (*relief_coord(-24.8, -15.2, 1.78), 0.16),
        ],
        n=3,
        sides=10,
        ratio=0.68,
    )
    # Crisp 5-tooth serrated crimson-lacquer comb (鸡冠).
    for i, (ox, oy, rx, ry) in enumerate(
        [
            (-20.8, -20.6, 1.05, 1.55),
            (-19.2, -21.7, 1.15, 2.05),
            (-17.4, -21.9, 1.22, 2.18),
            (-15.6, -21.2, 1.18, 1.95),
            (-14.0, -19.8, 1.05, 1.55),
        ]
    ):
        p.orb(red_comb, *relief_coord(ox, oy, 1.95), rx, 1.05, ry, 14, slant=-0.35 + i * 0.18)
    # Twin sculpted wattles (肉垂) under chin + subtle pale ear lobe patch.
    p.orb(red_comb, *relief_coord(-20.1, -14.7, 2.05), 1.15, 0.95, 1.95, 14, slant=-0.18)
    p.orb(red_comb, *relief_coord(-18.6, -14.2, 1.90), 1.05, 0.85, 1.65, 14, slant=0.12)
    p.orb(ivory, *relief_coord(-16.1, -16.9, 3.05), 0.88, 0.42, 1.02, 12)
    # Glossy dark inlaid bead eye framed by raised gilt orbital ring.
    p.orb(rim_gold, *relief_coord(-18.9, -18.0, 3.45), 1.18, 0.55, 1.14, 18)
    p.orb(bird_eye, *relief_coord(-19.1, -18.0, 3.82), 0.68, 0.38, 0.70, 16)
    p.emit("日轮 · 鸡纹浅浮雕")

    # Crisp beveled Yuan 如意云头 layered green cloud scrolls with antique-gilt crest piping.
    p = Sculpture()
    p.cord(
        middle,
        [
            (-148, 184, 313, 2.2),
            (-135, 185, 316, 6.4),
            (-118, 185, 310, 7.0),
            (-106, 185, 308, 6.9),
            (-88, 186, 313, 7.3),
            (-78, 184, 319, 5.5),
            (-67, 183, 328, 3.7),
            (-63, 181, 329, 1.3),
        ],
        sides=20,
    )
    for x, y, r, hand in ((-145, 311, 5.8, -1), (-129, 309, 8.2, -1), (-107, 307, 6.7, 1), (-87, 311, 8.4, 1)):
        p.orb(middle, x, 187.4, y, r, 7.2, r * 0.94, 24)
        spiral, highlight, gold_edge = [], [], []
        for j in range(34):
            u = j / 33
            a = 0.5 * pi + u * 2.48 * pi
            d = r * (0.94 - 0.85 * u)
            f = 192.6 + 2.55 * u
            w = r * (0.31 - 0.18 * u)
            spiral.append((x + hand * d * cos(a), f, y + d * sin(a), w))
            highlight.append((x + hand * (d + 0.22 * w) * cos(a), f + 0.84 * w, y + (d + 0.22 * w) * sin(a), w * 0.24))
            gold_edge.append((x + hand * (d + 0.34 * w) * cos(a), f + 0.96 * w, y + (d + 0.34 * w) * sin(a), w * 0.13))
        p.cord(pale, spiral, n=2, sides=12)
        p.cord(lining, highlight, n=2, sides=7)
        p.cord(rim_gold, gold_edge, n=2, sides=6)
    p.cord(
        pale,
        [
            (-97, 191, 316, 2.0),
            (-88, 192, 317, 3.6),
            (-77, 189, 323, 2.8),
            (-68, 186, 329, 1.9),
            (-63, 182, 329, 0.25),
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
    # Smooth anatomically sculpted neck replacing protruding vertical rods & stacked horizontal rings.
    neck_rows = []
    neck_profile = [
        (181, 5.2, 17, 21.5, 19.0),
        (202, 6.8, 15.2, 29.5, 32.5),
        (224, 8.2, 12.2, 31.4, 36.8),
        (244, 8.6, 14.5, 32.6, 40.5),
        (264, 8.8, 18.2, 32.8, 43.2),
        (284, 8.4, 16.5, 37.0, 44.2),
        (309, 7.2, 6.5, 37.5, 51.0),
    ]
    for t, x, f, w, d in spline(neck_profile, 6):
        row = []
        fold_wave = 0.0
        for z0 in (238.0, 250.5, 263.5):
            fold_wave += 0.36 * exp(-((t - z0) / 2.2) ** 2)
        for a in circle(96):
            ca, sa = cos(a), sin(a)
            # Soft integrated sternocleidomastoid muscle contour.
            v_pos = abs(sa) - 0.16 - 0.48 * max(0.0, (272.0 - t) / 68.0)
            scm = 1.45 * max(0.0, ca) * exp(-(v_pos / 0.22) ** 2)
            crease = fold_wave * max(0.0, ca) ** 1.5
            row.append((x + (w + scm + crease) * sa, f + (d + scm + crease) * ca, t))
        neck_rows.append(row)
    p.loft(neck_rows, flesh)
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
            # Keep the crimson capelet draped harmoniously on the upper back too (eliminate hard flat brown band!).
            if a > 0.665:
                return wine if t < 428 else forest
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
    # Right shoulder sleeve smoothly tucked beneath the collar lapel so no jagged red seam cuts through.
    p = Sculpture()
    p.cord(
        wine,
        [
            (-56, -8, 306, 34),
            (-85, 16, 330, 42),
            (-104, 39, 408, 42),
            (-115, 75, 455, 39),
            (-114, 125, 408, 36),
            (-111, 165, 336, 33),
        ],
        sides=56,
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
    # Taper forearm cord cleanly inside the palm volume so no flat end-cap line crosses the wrist!
    p.cord(
        flesh,
        [
            (50, 120, 372, 20.5),
            (33, 139, 351, 19.2),
            (19, 147, 336, 15.6),
            (0.0, 140, 321, 12.6),
            (-5.0, 136.5, 304, 8.9),
            (-5.4, 136.0, 286, 6.2),
        ],
        sides=44,
        ratio=0.86,
    )
    # Smooth continuous wrist-to-palm transition (no sharp horizontal cutoff ring!).
    volume(
        p,
        flesh,
        [
            (250, -4.5, 136, 5.2, 4.8),
            (258, -6.0, 137, 13.6, 7.2),
            (269, -6.2, 137, 14.5, 7.8),
            (281, -6.0, 136.8, 11.4, 8.6),
            (294, -5.5, 136.2, 9.7, 9.1),
            (305, -5.2, 136.0, 8.8, 8.6),
            (314, -4.2, 136.8, 6.2, 6.2),
        ],
    )
    # Soft thenar pad tucked seamlessly into palm & thumb root.
    p.orb(flesh, -9.8, 138.2, 275.5, 5.8, 4.2, 7.2, 20, -0.35)

    def digit(path, nail=None):
        p.cord(flesh, path, n=8, sides=20)
        if nail:
            x, f, h, rx, rt, slant = nail
            p.orb(pigment_nail, x, f, h, rx, 0.42, rt, 16, slant)

    pigment_nail = glazed_material("甲色", (0.565, 0.365, 0.295), rough=0.36, coat=0.26, coat_rough=0.22)
    digit(
        [
            (-12.2, 138, 278, 6.2),
            (-21.5, 141.8, 271, 4.7),
            (-25.2, 144, 261, 3.7),
            (-28.0, 146, 252, 3.05),
            (-29.0, 146, 248.2, 1.65),
        ],
        (-28.3, 148.6, 252.4, 1.85, 2.75, 0.65),
    )
    digit(
        [
            (-7.0, 132, 264, 4.65),
            (-7.0, 119, 245, 4.25),
            (-10.0, 104, 234, 3.65),
            (-13.0, 86, 227, 3.30),
            (-16.5, 76, 221.8, 2.20),
            (-16.65, 72, 221.7, 0.72),
        ]
    )
    digit(
        [
            (-4.8, 143, 268, 4.80),
            (-1.2, 147.8, 256, 3.95),
            (-5.5, 150.8, 247.2, 3.78),
            (-14.8, 153.2, 244.2, 3.30),
            (-23.0, 153.0, 243.5, 2.55),
            (-25.0, 152.2, 243.5, 1.15),
        ],
        (-20.4, 155.3, 243.2, 2.65, 1.55, 0.42),
    )
    digit(
        [
            (1.4, 140, 267.4, 4.55),
            (3.0, 143, 253, 3.68),
            (-0.6, 141, 241.6, 3.38),
            (-4.4, 140, 234.9, 2.68),
            (-5.1, 139, 233.3, 0.95),
        ],
        (-3.4, 142.3, 236.5, 1.65, 2.25, 0.85),
    )
    digit(
        [
            (5.5, 133.8, 270, 3.88),
            (9.6, 136, 258.4, 3.28),
            (9.0, 134, 247.2, 2.82),
            (6.9, 132.2, 239.2, 2.50),
            (6.1, 131.3, 237.3, 1.05),
        ],
        (7.35, 134.6, 240.5, 1.48, 2.05, 0.48),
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
    _ensure_nodes(ground)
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
