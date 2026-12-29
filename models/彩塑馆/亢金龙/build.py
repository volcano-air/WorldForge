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

    # Richer aged temple polychrome mottling (avoids smooth CG-fondant look without white confetti!).
    broad_mr = node("MapRange", -760, 520)
    link(broad, broad_mr.inputs[0])
    for i, v in enumerate((0.26, 0.74, 0.72, 1.15), 1):
        broad_mr.inputs[i].default_value = v
    base_col = _mix_rgba(
        nodes,
        link,
        "MULTIPLY",
        1.0,
        (*rgb, 1),
        broad_mr.outputs["Result"],
        (-520, 480),
    )

    patina_mr = node("MapRange", -760, 240)
    link(patina, patina_mr.inputs[0])
    for i, v in enumerate((0.24, 0.78, 0.74, 1.10), 1):
        patina_mr.inputs[i].default_value = v
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.88, base_col, patina_mr.outputs["Result"], (-300, 460))

    # Fine mineral grain darkening (no chalky confetti!).
    pore_mr = node("MapRange", -760, -320)
    link(pore, pore_mr.inputs[0])
    for i, v in enumerate((0.24, 0.76, 0.80, 1.05), 1):
        pore_mr.inputs[i].default_value = v
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.72, col, pore_mr.outputs["Result"], (-100, 460))

    # Convex edge wear exposing muted warm red-ochre under-clay (红泥地仗), NOT white dots.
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

        # Also rare soft rubbed patches on broad surfaces (warm ochre-red clay, never stark white).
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

        # Clay color gently blended via a tiny gesso-warm transition on outer edge.
        col = _mix_rgba(nodes, link, "MIX", wear_add.outputs["Value"], col, (*clay_rgb, 1), (80, 420))

        # Slight matte roughness increase where exposed clay peeks through.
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

    # Ambient occlusion crevice deepening (warm soot-umber dust inside folds & carved grooves).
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


def flesh_material(name, base_rgb, blush_rgb, crevice_rgb, rough=0.64, sss=0.04):
    """Warm aged Yuan clay-polychrome flesh (铅粉底 + 微暖赭红晕染 + AO 褶皱阴沉)."""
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

    # Gentle warm ochre-rose glaze modulation across broad planes.
    w_mr = node("MapRange", -680, 320)
    link(wash, w_mr.inputs[0])
    w_mr.inputs[1].default_value = 0.28
    w_mr.inputs[2].default_value = 0.72
    w_mr.inputs[3].default_value = 0.0
    w_mr.inputs[4].default_value = 0.44
    col = _mix_rgba(nodes, link, "MIX", w_mr.outputs["Result"], (*base_rgb, 1), (*blush_rgb, 1), (-420, 280))

    # Subtle micro-grain pigment variation (keeps luminance warm & grounded — never chalk white).
    m_mr = node("MapRange", -680, -80)
    link(micro, m_mr.inputs[0])
    m_mr.inputs[1].default_value = 0.25
    m_mr.inputs[2].default_value = 0.75
    m_mr.inputs[3].default_value = 0.90
    m_mr.inputs[4].default_value = 1.04
    col = _mix_rgba(nodes, link, "MULTIPLY", 0.65, col, m_mr.outputs["Result"], (-180, 280))

    # Ambient occlusion gives soft depth inside orbital sockets, nostrils, mouth corners, ear hollows, under chin.
    ao = _ao_node(nodes, 0.055, 8, (-420, 520))
    ao_mr = node("MapRange", -180, 520)
    link(ao, ao_mr.inputs[0])
    ao_mr.inputs[1].default_value = 0.26
    ao_mr.inputs[2].default_value = 0.96
    ao_mr.inputs[3].default_value = 0.0
    ao_mr.inputs[4].default_value = 1.0
    col = _mix_rgba(nodes, link, "MIX", ao_mr.outputs["Result"], (*crevice_rgb, 1), col, (80, 300))
    link(col, bs.inputs["Base Color"])

    # Delicate slightly burnished sheen on forehead/cheek/nose high points.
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


def gilt_material(name, gold_rgb=(0.68, 0.49, 0.21), bole_rgb=(0.24, 0.085, 0.045), wear=0.22, rough=0.38):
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
    n_wear.inputs["Scale"].default_value = 26.0
    n_wear.inputs["Detail"].default_value = 5.0
    n_wear.inputs["Roughness"].default_value = 0.62
    link(pos, n_wear.inputs[0])

    n_fine = node("TexNoise", -900, -140)
    n_fine.inputs["Scale"].default_value = 320.0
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


flesh = flesh_material("粉面", (0.492, 0.362, 0.268), (0.452, 0.265, 0.192), (0.198, 0.125, 0.088), rough=0.68, sss=0.04)
powder = flesh_material("粉底 · 浅赭", (0.372, 0.252, 0.178), (0.325, 0.195, 0.135), (0.155, 0.096, 0.065), rough=0.72, sss=0.025)
lining = pigment("米白 · 里衣", (0.468, 0.392, 0.326), 0.036, rough=0.80)
edge = pigment("象牙色 · 帛", (0.535, 0.448, 0.362), 0.034, rough=0.78)
brow = pigment("黛色", (0.048, 0.022, 0.015), 0, rough=0.62)
ink = pigment("墨线", (0.010, 0.006, 0.005), 0, rough=0.45)
iris = glazed_material("瞳仁 · 琥珀釉", (0.052, 0.021, 0.010), rough=0.14, coat=0.92, coat_rough=0.05)
pupil = glazed_material("瞳孔 · 黑釉", (0.006, 0.004, 0.004), rough=0.06, coat=0.98, coat_rough=0.03)
eye = glazed_material("眼白", (0.635, 0.568, 0.472), rough=0.30, coat=0.40, coat_rough=0.14)
rouge = glazed_material("淡绛 · 唇", (0.248, 0.086, 0.056), rough=0.48, coat=0.16, coat_rough=0.32)
hair = pigment("褪墨 · 鬓发", (0.115, 0.086, 0.068), 0.022, rough=0.58)
silver = pigment("发丝 · 粉化", (0.235, 0.192, 0.155), 0.016, rough=0.62)
cinnabar = pigment("朱砂", (0.265, 0.045, 0.038), 0.048, rough=0.66)
wine = pigment("绛", (0.196, 0.024, 0.031), 0.030, rough=0.68)
rose = pigment("胭脂", (0.376, 0.035, 0.054), 0.030, rough=0.66)
jade = pigment("石绿", (0.052, 0.145, 0.088), 0.048, rough=0.72)
azurite = pigment("石青", (0.018, 0.112, 0.118), 0.036, rough=0.70)
forest = pigment("衣褶 · 深绿", (0.042, 0.098, 0.068), 0.034, rough=0.74)
patina = pigment("地仗 · 褐", (0.115, 0.052, 0.034), 0.052, rough=0.80)
ochre = pigment("裙地 · 土红", (0.238, 0.098, 0.058), 0.042, rough=0.74)
bronze = gilt_material("赭金", (0.44, 0.275, 0.125), (0.18, 0.072, 0.038), wear=0.38, rough=0.46)
gilt = gilt_material("残金", (0.72, 0.515, 0.215), (0.25, 0.092, 0.046), wear=0.22, rough=0.36)
plinth = pigment("座 · 岩绿", (0.055, 0.098, 0.082), 0.058, rough=0.82, clay_rgb=(0.20, 0.112, 0.065))
clay = pigment("旧泥", (0.185, 0.118, 0.074), 0.025, rough=0.88, clay_rgb=(0.14, 0.085, 0.052))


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


copper = pigment("冠带 · 乌金", (0.145, 0.092, 0.054), 0.042, 0.22, rough=0.58)
dark = pigment("重赭 · 衣缘", (0.068, 0.046, 0.033), 0.036, rough=0.76)
leaf = pigment("浅绿", (0.118, 0.245, 0.168), 0.044, rough=0.72)
moss = pigment("青灰", (0.098, 0.148, 0.112), 0.036, rough=0.76)
ivory = pigment("粉白", (0.62, 0.545, 0.435), 0.015, rough=0.68)
flax = pigment("银白", (0.48, 0.455, 0.382), 0.018, 0.14, rough=0.60)
shadow = pigment("褶内", (0.032, 0.019, 0.016), 0.012, rough=0.84)
maroon = pigment("胭脂 · 袍", (0.245, 0.032, 0.044), 0.042, rough=0.68)
dust = gilt_material("灰金 · 细线", (0.58, 0.425, 0.195), (0.20, 0.088, 0.045), wear=0.34, rough=0.42)
pale = pigment("彩绘 · 眉", (0.078, 0.046, 0.032), 0, rough=0.60)
lid = flesh_material("眼缘", (0.375, 0.225, 0.172), (0.32, 0.162, 0.122), (0.16, 0.085, 0.062), rough=0.60, sss=0.03)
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


# A continuous face cut through horizontal sections, sculpted brow, deep orbits, nose alae, fierce parted mouth.
HEAD = [
    (96, 1, 2, -6.5),
    (101, 21.5, 32, -6.5),
    (114, 32.5, 43, -3.5),
    (134, 37.8, 46.5, -2.5),
    (149, 39.0, 48.2, -1.6),
    (165, 39.5, 48.6, 0.0),
    (181, 38.6, 47.4, 2.0),
    (195, 35.4, 45.2, 4.0),
    (205, 32.6, 41.8, 6.8),
    (215, 28.4, 36.2, 11.4),
    (225, 22.8, 28.2, 16.9),
    (232, 14.5, 17.5, 25.5),
    (235.1, 2, 3, 33.5),
]


def shape(u, h):
    x = abs(u)

    def g(a, b, w, d):
        return bell(x - a, w) * bell(h - b, d)

    # Strong sculpted brow ridge (眉弓) + fierce pinched frown glabella (印堂川字纹).
    f = 7.4 * g(15.2, 155.2 - 0.36 * x, 13.5, 5.2)
    f += 3.1 * g(5.6, 154.0, 3.6, 5.5) - 2.6 * g(0.0, 153.5, 1.9, 5.2)
    # Deeper orbital sockets (眼窝) framing recessed glazed eyes.
    f -= 8.8 * g(17.4, 164.0 - 0.14 * x, 11.8, 6.9)
    f += 1.9 * g(17.5, 164.8 - 0.12 * x, 7.2, 3.6)
    # Sculpted noble cheekbones (颧骨) & soft hollow below zygoma into sleek jawline.
    f += 6.2 * g(21.5, 177.8, 10.6, 9.8) - 1.9 * g(22.0, 195.5, 8.8, 8.2)
    # Sculpted nose bridge, rounded tip, flared alae (鼻翼), dark recessed nostrils (鼻孔).
    f += 11.6 * g(0.0, 175.0, 4.9, 15.2) + 11.4 * g(0.0, 183.4, 5.6, 5.0)
    f += 7.8 * g(6.3, 184.6, 3.9, 3.9) - 2.2 * g(9.4, 182.2, 2.0, 4.2)
    f -= 4.8 * g(4.3, 186.9, 2.05, 1.18)
    # Distinct philtrum (人中) groove & ridges.
    f += 1.65 * g(1.9, 191.2, 1.05, 3.4) - 1.35 * g(0.0, 191.6, 1.15, 3.1)
    # Nasolabial scowl folds (法令纹) flanking the flared snarling mouth.
    f -= 2.9 * g(10.6 + 0.36 * (h - 187.0), 193.5, 1.85, 9.8)
    f += 1.9 * g(13.4 + 0.34 * (h - 187.0), 193.5, 2.4, 9.2)
    # Recessed oral mouth depression & sculpted chin.
    f += 3.1 * g(0.0, 199.6, 12.2, 6.2) - 4.2 * g(0.0, 199.0, 8.4, 2.1)
    f -= 2.0 * g(9.9, 199.5, 2.0, 2.0)
    f += 3.4 * g(0.0, 215.2, 11.4, 7.6) - 2.1 * g(0.0, 206.8, 7.2, 2.4)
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
        p.cord(m, [(*skin(x, h, v), 0.686 * r) for x, h, v, r in spline(path, n)], 1, 12)

    for s in (-1, 1):
        # Refined jaw/ear-root transition and sculpted Yuan ear (helix, antihelix, recessed concha).
        p.orb(flesh, *place(36.8 * s, 0.2, 181), 3.6, 5.4, 11.2, 28, -s * 0.55)

        def ear(m, pts):
            p.cord(m, [(*place(x * s, f, h), r * 0.681) for x, f, h, r in pts], 6, sides=12)

        ear(
            flesh,
            [
                (35.5, 4.2, 173, 2.0),
                (38.8, 6.2, 165, 2.1),
                (43.2, 3.2, 164.8, 1.85),
                (44.2, 0.2, 170.5, 1.95),
                (43.1, 2.2, 181.5, 1.72),
                (40.7, 4.2, 192.2, 1.82),
                (38.0, 4.0, 199.2, 2.55),
                (35.8, 3.0, 196.0, 2.3),
            ],
        )
        ear(
            powder,
            [(39.0, 7.1, 169, 1.05), (41.3, 6.9, 174.5, 2.25), (40.7, 7.6, 181.5, 2.0), (39.9, 6.2, 188, 0.55)],
        )
        ear(
            flesh,
            [(40.2, 8.2, 173, 0.85), (39.8, 8.8, 177.2, 1.08), (41.0, 8.7, 180.5, 0.92), (40.0, 8.4, 184, 0.62)],
        )

        # Recessed dark nostrils inside the carved alae.
        p.orb(lip_inner, *skin(s * 4.25, 186.95, 0.12), 1.48, 0.85, 0.82, 16)
        trace(
            powder,
            [
                (s * 2.2, 186.9, 0.04, 0.15),
                (s * 4.3, 186.4, 0.22, 0.72),
                (s * 6.4, 186.45, 0.14, 0.58),
                (s * 7.8, 187.1, 0.05, 0.12),
            ],
        )

        # Real recessed glazed eyeball orb sized strictly inside the sculpted orbital aperture (zero sclera poke-through!).
        ex, eh = s * 17.6, 162.8
        e_base = skin(ex, eh, -2.65)
        p.orb(eye, *e_base, 4.1, 3.3, 2.70, 32)
        # Anchor iris & pupil directly off e_base in raw sculpture coords (avoids 0.692 place()-scale mismatch).
        p.orb(iris, e_base[0] - s * 0.62, e_base[1] + 2.76, e_base[2] + 0.04, 2.38, 0.72, 2.12, 28)
        p.orb(pupil, e_base[0] - s * 0.66, e_base[1] + 3.04, e_base[2] + 0.05, 1.32, 0.54, 1.20, 22)

        def lidpoint(a, b):
            # Commanding tilted phoenix eye aperture (丹凤怒眼), cleanly wrapping the recessed eyeball.
            x = s * (9.2 + 17.6 * a)
            r = sin(pi * a) ** 0.78
            mid = 166.1 - 7.1 * a + 0.35 * sin(pi * a)
            h = mid + r * (-2.35 + 4.35 * b)
            v = 0.72 + 1.65 * r * sin(pi * b)
            return x, h, v

        # Sculpted fleshy upper & lower eyelid shells hugging the orb tightly with zero gap.
        for lower in (0, 1):
            lid_rows = []
            for j in range(29):
                a = 0.002 + 0.996 * j / 28
                x, h, v = lidpoint(a, lower)
                k = sin(pi * a) ** 0.56
                ring = []
                for q in range(13):
                    th = tau * q / 12
                    rad_h = (0.95 if lower else 1.18) * (0.28 + 0.95 * k)
                    rad_v = (1.12 if lower else 1.38) * (0.24 + 0.95 * k)
                    shift_h = (0.95 if lower else -1.02) * k
                    ring.append(skin(x, h + shift_h + rad_h * cos(th), (0.65 + 0.35 * k) + rad_v * sin(th)))
                lid_rows.append(ring)
            p.loft(lid_rows, flesh, True, True, flip=False)
            if not lower:
                arc = []
                for j in range(25):
                    a = 0.004 + 0.992 * j / 24
                    x, h, v = lidpoint(a, lower)
                    k = sin(pi * a) ** 0.52
                    arc.append((x, h - 0.08 * k, 1.28 + 0.52 * k, 0.14 + 0.62 * k))
                trace(ink, arc, 2)
            else:
                arc = []
                for j in range(25):
                    a = 0.004 + 0.992 * j / 24
                    x, h, v = lidpoint(a, lower)
                    k = sin(pi * a) ** 0.52
                    arc.append((x, h + 0.18 * k, 1.12 + 0.42 * k, 0.10 + 0.22 * k))
                trace(powder, arc, 2)

        # Tear-duct shadow & subtle upper-eyelid fold.
        trace(
            powder,
            [
                (s * 9.2, 163.0, 0.65, 0.12),
                (s * 13.8, 158.9, 0.95, 0.28),
                (s * 20.0, 156.6, 0.88, 0.30),
                (s * 26.6, 155.6, 0.45, 0.12),
            ],
        )
        # Sculpted angry brow ridge & layered tapered ink-umber brush-painted eyebrows (怒眉倒竖).
        trace(
            flesh,
            [
                (s * 3.0, 159.2, 0.55, 0.55),
                (s * 8.4, 155.6, 0.35, 2.05),
                (s * 16.5, 150.2, 0.25, 2.35),
                (s * 23.8, 145.6, 0.15, 1.65),
                (s * 31.2, 143.6, 0.05, 0.45),
            ],
        )
        trace(
            brow,
            [
                (s * 4.2, 158.4, 0.95, 0.55),
                (s * 9.6, 154.6, 1.85, 1.48),
                (s * 16.8, 149.8, 2.25, 1.26),
                (s * 24.4, 145.2, 1.55, 0.92),
                (s * 31.8, 142.0, 0.35, 0.22),
            ],
            n=6,
        )
        trace(
            ink,
            [
                (s * 5.2, 157.8, 1.25, 0.35),
                (s * 11.4, 153.6, 2.15, 0.95),
                (s * 18.8, 148.6, 2.38, 0.72),
                (s * 26.2, 144.3, 1.45, 0.42),
                (s * 31.6, 142.2, 0.42, 0.14),
            ],
            n=6,
        )
        # Subtle angry glabella vertical furrow & nasolabial crease shadow.
        trace(
            powder,
            [
                (s * 2.5, 149.5, 0.05, 0.18),
                (s * 2.9, 153.8, 0.02, 0.48),
                (s * 2.7, 157.8, 0.04, 0.18),
            ],
        )
        trace(
            powder,
            [
                (s * 7.6, 183.8, 0.08, 0.16),
                (s * 10.6, 187.8, 0.06, 0.46),
                (s * 12.6, 192.6, 0.04, 0.36),
                (s * 13.4, 197.2, 0.02, 0.12),
            ],
        )
        # Broad antique-gilt hoop earrings cleanly hanging from earlobes.
        x, f, t = place(s * 38.0, 1.6, 198.2)
        p.cord(
            gilt,
            [
                (x + s * (2.0 + 4.9 * sin(a)), f + 3.85 * sin(a), t + 9.6 - 11.2 * cos(a), 0.68)
                for a in circle(56) + [tau]
            ],
            2,
            10,
        )
        p.orb(gilt, x + s * 1.55, f, t - 0.6, 1.9, 2.0, 2.15, 16)

    # Fierce slightly parted mouth: dark cavity seated cleanly on the sculpted recess floor + recessed teeth arch.
    def mouth(u, v):
        arch = sqrt(max(0, 1 - u * u))
        return skin(
            u * 10.6, 198.6 + 2.05 * u * u + (v - 0.5) * 6.0 * arch, 0.12 + 0.45 * arch * sin(pi * v)
        )

    p.loft(
        [[mouth(0.999 * (i / 30 - 1), j / 12) for i in range(61)] for j in range(13)], lip_inner, False, False
    )
    # Continuous subtly grooved upper teeth arch recessed inside the mouth shadow (no floating chicklet beads!).
    tooth_rows = []
    for i in range(41):
        u = -0.78 + 1.56 * i / 40
        arch = sqrt(max(0, 1 - u * u))
        groove = 0.20 * (1 - abs(sin(u * 4.5 * pi)) ** 0.75)
        col_pts = []
        for j in range(7):
            v = j / 6
            h_t = 197.0 + 1.45 * u * u + v * 2.45 * arch
            off = 0.65 - groove + 0.38 * sin(pi * v)
            col_pts.append(skin(u * 9.5, h_t, off))
        tooth_rows.append(col_pts)
    p.loft(tooth_rows, teeth, False, False, flip=False)

    # Sculpted tense lips framing the snarl (soft natural lower lip transition, no comic dark outline).
    for k in (-1, 1):
        trace(
            lip_inner,
            [(k * 10.2, 200.8, 0.18, 0.30), (k * 9.0, 199.5, 0.28, 0.68), (k * 7.2, 201.0, 0.22, 0.18)],
        )
    trace(
        rouge,
        [
            (-10.6, 200.4, 0.45, 0.38),
            (-6.2, 197.2, 0.92, 1.24),
            (-2.6, 195.8, 1.22, 1.22),
            (0.0, 196.45, 1.30, 1.12),
            (2.8, 195.75, 1.22, 1.24),
            (6.8, 197.3, 0.98, 1.18),
            (10.4, 200.4, 0.42, 0.36),
        ],
        n=6,
    )
    trace(
        rouge,
        [
            (-9.6, 201.5, 0.48, 0.42),
            (-5.4, 201.9, 1.20, 1.66),
            (0.0, 202.25, 1.52, 1.80),
            (5.4, 201.9, 1.18, 1.60),
            (9.6, 201.5, 0.45, 0.38),
        ],
        n=6,
    )
    p.emit("面塑 · 眉眼与微启的唇")


def hair_locks():
    p = Sculpture()
    lead = pigment("发髻 · 铅灰", (0.036, 0.028, 0.023), 0.024, rough=0.52)
    ashen = pigment("发绺 · 灰白", (0.105, 0.088, 0.072), 0.020, rough=0.54)
    warm = pigment("绺间 · 褐墨", (0.056, 0.042, 0.032), 0.018, rough=0.49)
    pale_tip = pigment("发梢 · 残粉", (0.165, 0.138, 0.112), 0.016, rough=0.58)
    # Shaped hairline lowered slightly on the forehead for natural classical proportions.
    rows = []
    stations = [
        (189, 469, 29, 24.5, 24.5),
        (171, 466, 30, 35.8, 41.5),
        (152, 464, 28, 37.8, 43.2),
        (133, 462, 22, 34.4, 36.2),
        (116, 460, 16, 27.6, 27.0),
        (98, 454, 15, 18.2, 17.5),
        (82, 449, 14, 5.5, 7.5),
        (79, 448, 14, 0.5, 0.5),
    ]
    for i, (h, x, f, w, d) in enumerate(spline(stations, 10)):
        row = []
        for a in circle(160):
            b = cos(a)
            u = sin(a)
            # Soft widow's peak sweeping down gently at the temples to avoid a blank egg forehead.
            lower = 191 - 31 * max(0, b) ** 1.38 + 5.8 * bell(u, 0.22) * max(0, b) - 3.6 * u
            v = max(0, 1 - i / 46)
            t = h + v * (lower - 192)
            q = 0.62 * sin(51 * a + t * 0.052) + 0.28 * sin(83 * a)
            row.append((x + u * (w + 0.55 * q), f + b * (d + q), t))
        rows.append(row)
    p.loft(rows, lambda i, j: warm if j % 4 < 2 else lead, flip=False)

    # Multi-layered tapered S-curve hair locks with soft ink-lacquer grooves (no harsh zebra pinstripes!).
    def lock(m, path, phase, k=10):
        curve = [
            (
                x + (1.05 * sin(t * 0.145 + phase) + 0.35 * cos(t * 0.31 + phase)),
                f + 0.42 * cos(t * 0.12 + phase),
                t,
                r * (0.58 + 0.42 * max(0, min(1, (t - 68) / 62)) ** 0.85),
            )
            for x, f, t, r in spline(path, 7)
        ]
        rows = []
        n = k * 5
        for j, (x, f, t, r) in enumerate(curve):
            p0, p1 = curve[max(0, j - 1)], curve[min(j + 1, len(curve) - 1)]
            u = Vector((p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])).normalized()
            a = u.cross(Vector((0, 1, 0))).normalized()
            b = u.cross(a)
            row = []
            for ang in circle(n):
                q = ang + 0.24 * sin(j * 0.085 + phase)
                rr = max(0.06, r) * (
                    1 + 0.072 * cos(ang * k) + 0.028 * cos(2 * ang * k) + 0.045 * sin(3 * ang + phase)
                )
                row.append(Vector((x, f, t)) + rr * (cos(q) * a + 0.88 * sin(q) * b))
            rows.append(row)
        p.loft(rows, lambda i, j: m if j % 5 in (0, 1, 3, 4) else lead, flip=False)
        for idx in (0, 2, 4, 6, 8):
            j = 5 * idx % n
            pts = [(*row[j], min(0.28, 0.055 * abs(curve[i][3]))) for i, row in enumerate(rows)]
            p.cord(pale_tip if (idx + int(phase)) % 4 == 1 else ashen, pts, 1, 5)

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
    # Delicate temple-framing swept wisps soften the forehead transition.
    for s in [-1, 1]:
        for j in range(12):
            x = 465 + s * (3 + 1.05 * j)
            h = 152.5 - 2.0 * sin(j * 0.34) - 1.5 * s
            m = (ashen, lead, pale_tip, warm)[j % 4]
            p.cord(
                m,
                [
                    (x, 66.5, h, 0.58),
                    (x + s * 9.5, 65.5, h - 5.5, 1.04),
                    (x + s * 17.5, 55.5, h - 9.5 + j * 0.85, 1.15),
                    (x + s * (18.5 + j * 0.28), 48, h - 18.5 + j * 0.8, 0.62),
                    (x + s * 16.5, 34, h - 28.5, 0.22),
                ],
                sides=7,
            )
        for j in range(12):
            p.cord(
                (lead, ashen, warm, pale_tip)[j % 4],
                [
                    (466 + s * 25.5, 52.0, 166.5 + j * 1.42 - 2.8 * s, 0.52),
                    (466 + s * 31.8, 44.5, 160.0 + j * 1.50 - 2.8 * s, 0.90),
                    (466 + s * 34.0, 31.5, 145.5 + j * 1.50 - 3.6 * s, 0.78),
                    (466 + s * 31.0, 27.0, 135.0 + j * 0.92, 0.16),
                ],
                sides=7,
            )
    for j in range(-5, 6):
        p.cord(
            ashen if j % 2 else warm,
            [
                (464 + j * 0.9, 65.2, 152.0, 0.62),
                (462 + 1.45 * j, 67.2, 143.5, 1.18),
                (462 + 1.62 * j, 68.0, 132.0, 1.28),
                (465 + 1.25 * j, 64.0, 116.0, 0.84),
                (462 + j, 61.0, 100.0, 0.18),
            ],
            sides=9,
        )
    # Remove abrupt horizontal cut at the nape of the skull so 衣背 looks natural from behind.
    p.orb(lead, 466, 9, 178, 26.5, 21.0, 23.5, 28)
    for j in range(-4, 5):
        p.cord(
            warm if j % 2 else lead,
            [
                (466 + j * 4.5, -2, 165, 5.2),
                (468 + j * 4.2, -1, 185, 4.6),
                (471 + j * 3.8, 4, 202, 3.2),
                (473 + j * 3.2, 8, 214, 1.2),
            ],
            sides=10,
        )
    p.emit("冲发 · 分绺与刻纹")


def dragon():
    """臂下盘龙。四趾前爪举起，颈项折回，鬣毛从颊后翻出。"""
    p = Sculpture()
    pale = pigment("盘龙 · 银灰", (0.378, 0.342, 0.286), 0.046, rough=0.68)
    smoke = pigment("盘龙 · 腹白", (0.482, 0.432, 0.346), 0.038, rough=0.66)
    umber = pigment("盘龙 · 鳞缝", (0.098, 0.056, 0.034), 0.030, rough=0.80)
    rind = pigment("盘龙 · 苍绿", (0.118, 0.258, 0.186), 0.048, rough=0.68)
    horn = pigment("盘龙 · 磨损角质", (0.488, 0.352, 0.236), 0.046, rough=0.58)
    sienna = pigment("盘龙 · 褪朱", (0.398, 0.112, 0.058), 0.046, rough=0.62)
    bone = pigment("盘龙 · 牙白", (0.685, 0.592, 0.458), 0.022, rough=0.36)
    dragon_eye = glazed_material("盘龙 · 琥珀眼釉", (0.068, 0.026, 0.008), rough=0.10, coat=0.95, coat_rough=0.04)
    tongue_mat = glazed_material("盘龙 · 朱舌", (0.36, 0.065, 0.052), rough=0.45, coat=0.25, coat_rough=0.28)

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
                (-0.88, 0.42, -0.58),
                (-0.56, 0.86, 0.62),
                (-0.18, 1.0, 1.72),
                (0.24, 0.94, 2.38),
                (0.62, 0.66, 2.65),
                (0.84, 0.30, 2.24),
                (0.92, 0.055, 1.56),
                (0.94, 0.045, -0.56),
            ):
                frame = station(s + v * spacing)
                curved = []
                for k in range(-4, 5):
                    u = k / 4
                    # Slightly sharper beveled median keel per scale for crisp carved Yuan relief.
                    keel = 0.28 * (1.0 - abs(u))
                    d = z * (0.52 + 0.48 * (1 - u * u)) + keel - 0.72 * u**8
                    curved.append(surface(frame, a + 0.19 * u * w, d))
                levels.append(curved)
            mat = smoke if cos(a + 0.045 * row) < -0.47 else pale
            if (row * 7 + j * 13) % 17 == 1:
                mat = silver
            p.loft(levels, mat, False, False, flip=False)
        # Carved overlapping dorsal ridge spines along the outer spine crest.
        if 20 < s < length - 28 and row % 2 == 0:
            spine_a = 0.35 + 0.05 * sin(row * 0.2)
            p_base = surface(base, spine_a, 1.6)
            p_mid = surface(station(min(length - 1, s + 4.0)), spine_a, 6.2 + 0.09 * base[3])
            p_tip = surface(station(min(length - 1, s + 11.5)), spine_a, 8.8 + 0.14 * base[3])
            p.cord(rind if row % 4 else horn, [(p_base[0], p_base[1], p_base[2], 3.1), (p_mid[0], p_mid[1], p_mid[2], 2.0), (p_tip[0], p_tip[1], p_tip[2], 0.35)], n=3, sides=8)
        s += spacing
        row += 1
    p.emit("盘龙 · 回身与交叠鳞甲")

    # Wrist and four separated lean articulated digits with curved hooked talons.
    p = Sculpture()

    def cord(m, *path, ratio=1):
        p.cord(m, path, n=4, sides=12, ratio=ratio)

    cord(
        pale,
        (317, 83, 492, 10),
        (328, 106, 471, 14.2),
        (328, 122, 450, 11.4),
        (323, 139, 419, 9.6),
        (322, 144, 406, 13.0),
        (321, 145, 396, 15.8),
        (320, 146, 387, 12.2),
        (319, 147, 384, 5.5),
        ratio=0.86,
    )
    # Soft carved forearm wrist folds blended smoothly in dragon pale tone (no white stripes!).
    for i in range(4):
        t = 421 + i * 7.8
        f = 138 - i * 3.0
        x = 323.5 + 1.0 * i
        cord(
            pale,
            (x - 7.0, f + 4.4, t - 2.0, 0.7),
            (x - 3.2, f + 8.0, t + 0.5, 1.05),
            (x + 2.0, f + 8.4, t + 0.8, 0.98),
            (x + 7.5, f + 4.2, t - 2.0, 0.45),
        )
    digits = [
        [(315, 143, 398, 6.2), (304, 146, 398, 4.9), (296, 152, 402, 4.4), (290, 157, 401, 3.4)],
        [(317, 143, 391, 6.8), (306, 145, 382, 5.1), (300, 146, 376, 4.5), (294, 151, 370, 3.3)],
        [(326, 146, 390, 6.7), (331, 148, 380, 5.0), (333, 152, 373, 4.2), (337, 156, 365, 3.4)],
        [(330, 143, 394, 6.5), (341, 146, 396, 4.9), (350, 150, 395, 4.2), (358, 154, 390, 3.3)],
    ]
    hooks = [
        [(282, 162, 399, 2.5), (275, 170, 393, 1.2), (272, 176, 386, 0.25)],
        [(289, 156, 363, 2.5), (285, 165, 354, 1.2), (284, 172, 347, 0.25)],
        [(340, 161, 356, 2.3), (342, 170, 349, 1.1), (343, 177, 344, 0.25)],
        [(362, 160, 384, 2.3), (365, 169, 377, 1.1), (366, 175, 371, 0.25)],
    ]
    for finger, hook in zip(digits, hooks):
        cord(pale, *finger)
        for i, (x, f, t, r) in enumerate(finger[1:]):
            p.orb(horn if i == 2 else pale, x, f, t, r * 1.06, r * 0.96, r * 1.02, n=14)
        x, f, t, r = finger[-1]
        cord(bone, (x, f + 0.8, t, r * 0.82), *hook)
        x, f, t, r = finger[1]
        cord(smoke, (320, 155, 398, 0.95), (x, f + 0.72 * r, t, 1.15), (*finger[2][:3], 0.35))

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
    # Soft tonal elbow tendons (no harsh white caterpillar lines!).
    for i in range(5):
        x, f, t = (327 - i * 4.2, 144 - i * 1.4, 566 + i * 5.8)
        cord(
            pale,
            (x - 8.5, f + 6.5, t - 4.0, 0.75),
            (x - 4.8, f + 10.6, t - 0.8, 1.15),
            (x + 0.5, f + 11.4, t + 1.8, 0.95),
            (x + 7.5, f + 8.2, t + 1.6, 0.60),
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
    ridge(tongue_mat, (12, 0, 5.5, 2.9), (22, 0, 7.6, 2.6), (32, 0, 6.2, 1.9), (38, 0, 4.2, 0.7))
    ridge(sienna, (13, 10, 6, 2.3), (24, 8.8, 9.8, 2.6), (32, 7.8, 9.8, 2.4), (40, 4.8, 7, 0.9))
    for side in (-1, 1):

        def relief(mat, *pts, ratio=1):
            ridge(mat, *[(u, v * side, h, r) for u, v, h, r in pts], ratio=ratio)

        def bump(mat, u, v, h, w, d, height):
            p.orb(mat, *head(u, v * side, h), w, d, height, n=20)

        # Brow shelves, glossy inlaid dragon eyes inside recessed sockets, swept-back lashes.
        bump(umber, 4, 15, -6.6, 8.2, 5.4, 6.2)
        bump(bone, 5.2, 17.2, -6.7, 5.6, 4.6, 5.0)
        bump(dragon_eye, 6.9, 20.6, -6.5, 3.3, 2.2, 3.2)
        bump(pupil, 7.5, 22.1, -6.6, 1.85, 1.15, 2.1)
        relief(
            ochre,
            (14, 12, -8.5, 2.3),
            (8.5, 16.5, -12.6, 3.8),
            (2.5, 17.5, -14.8, 3.6),
            (-5.5, 17.5, -15.2, 2.3),
            (-13, 16.5, -17.5, 0.6),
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
        # Graceful tapering S-curve whiskers sweeping outward beyond the coils.
        relief(
            bone,
            (35, 11.2, -8.5, 2.6),
            (29.5, 14.5, -2.5, 2.3),
            (23.5, 18.2, 4.2, 1.9),
            (12.0, 22.0, 9.6, 1.5),
            (1.5, 25.0, 11.4, 1.25),
            (-8.5, 27.5, 15.8, 0.85),
            (-18.5, 24.5, 14.2, 0.28),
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
    # Smooth anatomically sculpted neck replacing the 3 rigid stacked rubber torus rings.
    neck_rows = []
    neck_profile = [
        (197, 475, 37, 17.5, 19.2),
        (210, 476.5, 34.8, 20.5, 22.0),
        (222, 477.5, 33.4, 21.4, 23.8),
        (233, 478, 32.8, 21.8, 24.6),
        (244, 478.2, 32.4, 22.8, 25.8),
        (255, 478.6, 30.8, 24.6, 27.6),
        (265, 479, 28, 26.2, 29.2),
    ]
    for t, x, f, w, d in spline(neck_profile, 6):
        row = []
        # Very subtle soft horizontal creases integrated right into the neck skin (not rubber rings!).
        fold_wave = 0.0
        for z0 in (228.0, 237.0, 245.5):
            fold_wave += 0.42 * exp(-((t - z0) / 1.8) ** 2)
        for a in circle(96):
            ca, sa = cos(a), sin(a)
            # Soft sternocleidomastoid V-muscles sweeping gently inward down the throat.
            v_pos = abs(sa) - 0.18 - 0.44 * max(0.0, (254.0 - t) / 48.0)
            scm = 1.05 * max(0.0, ca) * exp(-(v_pos / 0.18) ** 2)
            crease = fold_wave * max(0.0, ca) ** 1.6
            row.append((x + (w + scm + crease) * sa, f + (d + scm + crease) * ca, t))
        neck_rows.append(row)
    p.loft(neck_rows, flesh)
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
    # Softly remove hard collar-line gap at back of neck seen in 衣背.
    p.cord(
        umber,
        [
            (450, 26, 240, 14),
            (465, 10, 236, 15),
            (485, 8, 236, 15),
            (504, 18, 242, 14),
        ],
        sides=20,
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
    hand = flesh_material("双手 · 旧粉地", (0.375, 0.278, 0.195), (0.335, 0.215, 0.148), (0.165, 0.105, 0.072), rough=0.66, sss=0.025)
    nail = glazed_material("指甲 · 浅赭", (0.455, 0.352, 0.268), rough=0.38, coat=0.22, coat_rough=0.24)
    # Upper hand resting across the opposite wrist: flatter sculpted metacarpal palm & graceful tapered fingers.
    p.cord(
        hand,
        [(439, 97, 359, 10.6), (424, 118, 356, 9.8), (411, 126, 354, 10.4), (402, 129, 354, 9.8)],
        sides=32,
        ratio=0.78,
    )
    p.orb(hand, 404, 127, 354, 14.2, 8.6, 9.4, 28, 1.0)
    for j in range(4):
        h = 349.6 + j * 4.28
        x = 400 + 1.65 * j
        width = 2.28 - 0.15 * abs(j - 1)
        p.cord(
            hand,
            [
                (x + 8, 129 + 1.45 * j, h + 1.5, width * 1.38),
                (x, 132.5 + 1.31 * j, h, width * 1.22),
                (x - 10, 134 + 1.38 * j, h + 0.85, width * 0.98),
                (x - 16, 130 + 1.84 * j, h + 3.15, width * 0.86),
                (x - 22 + abs(j - 1), 123 + 2.09 * j, h + 6.08, width * 0.68),
                (x - 23 + abs(j - 1), 122 + 2.09 * j, h + 6.86, 0.62),
            ],
            sides=16,
        )
        p.orb(nail, x - 19.6 + abs(j - 1), 126.2 + 2.09 * j, h + 5.38, 2.05, 0.42, 0.92, 16, -0.95)
    p.cord(
        hand,
        [(407, 127, 351, 4.4), (402, 122, 343, 3.7), (395, 115, 344, 3.1), (390, 111, 349, 1.8)],
        sides=16,
    )
    # Lower hand emerging past the rolled sleeve cuff: articulated phalanges & integrated almond nails.
    p.cord(
        hand,
        [(386, 125, 389, 10.6), (390, 140, 394, 10.3), (399, 151, 399, 11.4), (410, 153, 400, 9.8)],
        sides=32,
        ratio=0.80,
    )
    p.orb(hand, 404, 154.5, 400, 13.6, 8.4, 12.1, 32, -1.2)
    for j in range(4):
        x = 410 - 1.45 * j
        h = 393.8 + j * 5.95
        d = 159.5 + 1.85 * sin(j)
        w = 2.94 - 0.22 * abs(1 - j)
        p.cord(
            hand,
            [
                (x - 7, d, h - 2, 1.28 * w),
                (x, d + 2, h, 1.22 * w),
                (x + 9, d + 1.65, h + 0.35, 0.96 * w),
                (x + 17 - j, d - 1.85, h + 1.18, 0.80 * w),
                (x + 18.8 - j, d - 4.9, h + 2.26, 0.56 * w),
                (x + 18.9 - j, d - 5.9, h + 2.66, 0.68),
            ],
            sides=16,
        )
        p.orb(nail, x + 15.8 - j, d - 0.15, h + 1.15, 2.05, 0.42, 1.25, 16)
    p.cord(
        hand,
        [
            (397, 150, 397, 6.1),
            (399, 151, 386, 4.5),
            (410, 154, 383, 4.0),
            (418, 156, 385, 3.4),
            (423, 154, 388, 1.9),
        ],
        sides=18,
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
