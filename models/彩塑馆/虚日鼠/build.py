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


def _make_node(nodes, kind, x, y):
    ob = nodes.new("ShaderNode" + kind)
    ob.location = (x, y)
    return ob


def pigment(
    name,
    rgb,
    loss=0.04,
    metal=0.0,
    rough=0.74,
    *,
    weave=0.0,
    spec=0.30,
    coat=0.0,
    coat_rough=0.22,
    ao_dist=0.055,
    ao_dark=0.52,
    crackle=0.14,
    clay_rgb=(0.24, 0.115, 0.068),
    use_tint=False,
):
    """Museum-grade Yuan mineral pigment over aged terracotta clay ground.

    Weathering concentrates along convex ridges (Pointiness) and lower areas,
    crevices accumulate warm incense-soot AO, and modulation stays balanced
    around 1.0 to avoid AgX blowout.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb, 1)
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Specular IOR Level"].default_value = spec
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = coat
        bs.inputs["Coat Roughness"].default_value = coat_rough

    geo = _make_node(nodes, "NewGeometry", -1550, 260)
    pos = geo.outputs["Position"]
    pointiness = geo.outputs["Pointiness"]

    def noise(scale, detail, y, rough_n=0.62, distort=0.0):
        n = _make_node(nodes, "TexNoise", -1220, y)
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough_n
        n.inputs["Distortion"].default_value = distort
        link(pos, n.inputs["Vector"])
        return n.outputs["Fac"]

    broad = noise(4.2, 4, 620, 0.55)
    patina = noise(14.5, 6, 360, 0.62, 0.35)
    grain_fine = noise(310.0, 4, -220, 0.60)
    edge_noise = noise(28.0, 6, 80, 0.68, 0.55)

    # Subtle domain-warped Voronoi hairline craquelure (冰裂开片)
    vec_noise = _make_node(nodes, "TexNoise", -1280, -480)
    vec_noise.inputs["Scale"].default_value = 34.0
    vec_noise.inputs["Detail"].default_value = 3
    link(pos, vec_noise.inputs["Vector"])
    warp = _make_node(nodes, "Mix", -1040, -460)
    warp.data_type = "VECTOR"
    warp.inputs["Factor"].default_value = 0.08
    link(pos, warp.inputs["A"])
    link(vec_noise.outputs["Color"], warp.inputs["B"])

    vor = _make_node(nodes, "TexVoronoi", -820, -460)
    vor.feature = "DISTANCE_TO_EDGE"
    vor.inputs["Scale"].default_value = 115.0
    vor.inputs["Randomness"].default_value = 0.92
    link(warp.outputs["Result"], vor.inputs["Vector"])

    crack_map = _make_node(nodes, "MapRange", -580, -460)
    crack_map.inputs["From Min"].default_value = 0.0
    crack_map.inputs["From Max"].default_value = 0.048
    crack_map.inputs["To Min"].default_value = 1.0
    crack_map.inputs["To Max"].default_value = 0.0
    link(vor.outputs["Distance"], crack_map.inputs["Value"])

    # Subtle warm mineral aging modulation (richer authentic 700-year patina, never blowing out)
    ramp = _make_node(nodes, "ValToRGB", -880, 560)
    link(patina, ramp.inputs["Fac"])
    e0, e1 = ramp.color_ramp.elements[0], ramp.color_ramp.elements[1]
    e0.position, e0.color = 0.22, (*(c * 0.72 for c in rgb), 1)
    e1.position, e1.color = 0.80, (*(min(0.95, c * 1.12) for c in rgb), 1)

    fade = _make_node(nodes, "MapRange", -880, 310)
    link(broad, fade.inputs["Value"])
    fade.inputs["From Min"].default_value = 0.25
    fade.inputs["From Max"].default_value = 0.75
    fade.inputs["To Min"].default_value = 0.80
    fade.inputs["To Max"].default_value = 1.09

    mix_tone = _make_node(nodes, "MixRGB", -560, 520)
    mix_tone.blend_type = "MULTIPLY"
    mix_tone.inputs[0].default_value = 1.0
    link(ramp.outputs["Color"], mix_tone.inputs[1])
    link(fade.outputs["Result"], mix_tone.inputs[2])

    cur_col = mix_tone.outputs["Color"]

    # Optional anatomical / hand-placed vertex color tint (blush, eye socket, nail tint, hairline fade)
    if use_tint:
        attr = _make_node(nodes, "Attribute", -880, 820)
        attr.attribute_name = "Tint"
        mix_vcol = _make_node(nodes, "MixRGB", -360, 620)
        mix_vcol.blend_type = "MULTIPLY"
        mix_vcol.inputs[0].default_value = 1.0
        link(cur_col, mix_vcol.inputs[1])
        link(attr.outputs["Color"], mix_vcol.inputs[2])
        cur_col = mix_vcol.outputs["Color"]

    # Physically plausible edge & abrasion wear exposing muted red-ochre clay ground (红泥底子)
    if loss > 0:
        pt_map = _make_node(nodes, "MapRange", -900, 90)
        pt_map.inputs["From Min"].default_value = 0.495
        pt_map.inputs["From Max"].default_value = 0.558
        pt_map.inputs["To Min"].default_value = 0.0
        pt_map.inputs["To Max"].default_value = 1.0
        link(pointiness, pt_map.inputs["Value"])

        # Combine ridge pointiness with organic mottled wear noise
        en_map = _make_node(nodes, "MapRange", -900, -110)
        en_map.inputs["From Min"].default_value = 0.56 - min(0.12, loss * 1.4)
        en_map.inputs["From Max"].default_value = 0.75 - min(0.08, loss * 0.8)
        en_map.inputs["To Min"].default_value = 0.0
        en_map.inputs["To Max"].default_value = 1.0
        link(edge_noise, en_map.inputs["Value"])

        wear_mul = _make_node(nodes, "Math", -660, 40)
        wear_mul.operation = "MULTIPLY"
        link(pt_map.outputs["Result"], wear_mul.inputs[0])
        link(en_map.outputs["Result"], wear_mul.inputs[1])

        # Gentle broad pigment-thinning abrasion on exposed drapery surfaces
        rub_map = _make_node(nodes, "MapRange", -660, -150)
        rub_map.inputs["From Min"].default_value = 0.65 - min(0.09, loss * 1.2)
        rub_map.inputs["From Max"].default_value = 0.82
        rub_map.inputs["To Min"].default_value = 0.0
        rub_map.inputs["To Max"].default_value = min(0.62, loss * 8.5)
        link(edge_noise, rub_map.inputs["Value"])

        wear_max = _make_node(nodes, "Math", -440, 20)
        wear_max.operation = "MAXIMUM"
        wear_max.use_clamp = True
        link(wear_mul.outputs["Value"], wear_max.inputs[0])
        link(rub_map.outputs["Result"], wear_max.inputs[1])

        # Subtle warm terracotta clay exposure, NOT bright white confetti dots!
        clay_col = _make_node(nodes, "ValToRGB", -440, -180)
        link(patina, clay_col.inputs["Fac"])
        clay_col.color_ramp.elements[0].position = 0.25
        clay_col.color_ramp.elements[0].color = (*(c * 0.78 for c in clay_rgb), 1)
        clay_col.color_ramp.elements[1].position = 0.80
        clay_col.color_ramp.elements[1].color = (*(min(0.85, c * 1.18) for c in clay_rgb), 1)

        mix_clay = _make_node(nodes, "MixRGB", -190, 480)
        link(wear_max.outputs["Value"], mix_clay.inputs[0])
        link(cur_col, mix_clay.inputs[1])
        link(clay_col.outputs["Color"], mix_clay.inputs[2])
        cur_col = mix_clay.outputs["Color"]

    # Darken hairline craquelure subtly
    if crackle > 0:
        crack_fac = _make_node(nodes, "Math", -190, 120)
        crack_fac.operation = "MULTIPLY"
        crack_fac.inputs[1].default_value = crackle * 0.55
        link(crack_map.outputs["Result"], crack_fac.inputs[0])
        mix_crk = _make_node(nodes, "MixRGB", -10, 430)
        mix_crk.inputs[2].default_value = (0.095, 0.062, 0.044, 1)
        link(crack_fac.outputs["Value"], mix_crk.inputs[0])
        link(cur_col, mix_crk.inputs[1])
        cur_col = mix_crk.outputs["Color"]

    # Soft fine mineral speckle (subtle, realistic)
    stipple = _make_node(nodes, "MapRange", -580, -250)
    link(grain_fine, stipple.inputs["Value"])
    stipple.inputs["From Min"].default_value = 0.28
    stipple.inputs["From Max"].default_value = 0.72
    stipple.inputs["To Min"].default_value = 0.93
    stipple.inputs["To Max"].default_value = 1.04
    mix_grain = _make_node(nodes, "MixRGB", 160, 440)
    mix_grain.blend_type = "MULTIPLY"
    mix_grain.inputs[0].default_value = 1.0
    link(cur_col, mix_grain.inputs[1])
    link(stipple.outputs["Result"], mix_grain.inputs[2])
    cur_col = mix_grain.outputs["Color"]

    # Ambient occlusion incense-soot crevice darkening
    ao = _make_node(nodes, "AmbientOcclusion", -180, 740)
    ao.samples = 12
    ao.inputs["Distance"].default_value = ao_dist
    link(cur_col, ao.inputs["Color"])
    ao_ramp = _make_node(nodes, "MapRange", 30, 720)
    ao_ramp.inputs["From Min"].default_value = 0.05
    ao_ramp.inputs["From Max"].default_value = 0.96
    ao_ramp.inputs["To Min"].default_value = ao_dark
    ao_ramp.inputs["To Max"].default_value = 1.0
    link(ao.outputs["AO"], ao_ramp.inputs["Value"])

    mix_ao = _make_node(nodes, "MixRGB", 330, 460)
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = 1.0
    link(cur_col, mix_ao.inputs[1])
    link(ao_ramp.outputs["Result"], mix_ao.inputs[2])
    link(mix_ao.outputs["Color"], bs.inputs["Base Color"])

    # Natural roughness variation (burnished raised ridges vs matte recesses)
    r_map = _make_node(nodes, "MapRange", -160, 260)
    link(patina, r_map.inputs["Value"])
    r_map.inputs["From Min"].default_value = 0.25
    r_map.inputs["From Max"].default_value = 0.78
    r_map.inputs["To Min"].default_value = max(0.08, rough - 0.11)
    r_map.inputs["To Max"].default_value = min(0.95, rough + 0.09)
    link(r_map.outputs["Result"], bs.inputs["Roughness"])

    # Layered micro-bump: fine mineral tooth + soft clay irregularity + delicate craquelure + optional silk weave
    normal_out = None
    bump_layers = [
        (grain_fine, 0.00058, 0.22 if loss else 0.16, -280),
        (patina, 0.0017, 0.22 if loss else 0.11, -60),
    ]
    if crackle > 0:
        inv_crk = _make_node(nodes, "Math", -350, -560)
        inv_crk.operation = "SUBTRACT"
        inv_crk.inputs[0].default_value = 1.0
        link(crack_map.outputs["Result"], inv_crk.inputs[1])
        bump_layers.append((inv_crk.outputs["Value"], 0.00055, crackle * 0.65, 140))

    for tex, dist, strength, bx in bump_layers:
        b = _make_node(nodes, "Bump", bx, -240)
        b.inputs["Distance"].default_value = dist
        b.inputs["Strength"].default_value = strength
        link(tex, b.inputs["Height"])
        if normal_out is not None:
            link(normal_out, b.inputs["Normal"])
        normal_out = b.outputs["Normal"]

    if weave > 0:
        wv1 = _make_node(nodes, "TexWave", -580, -760)
        wv1.wave_type = "BANDS"
        wv1.bands_direction = "X"
        wv1.inputs["Scale"].default_value = 185.0
        wv1.inputs["Distortion"].default_value = 1.6
        wv1.inputs["Detail"].default_value = 1.5
        link(pos, wv1.inputs["Vector"])
        wv2 = _make_node(nodes, "TexWave", -580, -980)
        wv2.wave_type = "BANDS"
        wv2.bands_direction = "Z"
        wv2.inputs["Scale"].default_value = 195.0
        wv2.inputs["Distortion"].default_value = 1.4
        wv2.inputs["Detail"].default_value = 1.5
        link(pos, wv2.inputs["Vector"])
        w_mix = _make_node(nodes, "Math", -320, -860)
        w_mix.operation = "MULTIPLY_ADD"
        w_mix.inputs[1].default_value = 0.5
        link(wv1.outputs["Fac"], w_mix.inputs[0])
        link(wv2.outputs["Fac"], w_mix.inputs[2])
        bw = _make_node(nodes, "Bump", 320, -240)
        bw.inputs["Distance"].default_value = 0.00038
        bw.inputs["Strength"].default_value = weave
        link(w_mix.outputs["Value"], bw.inputs["Height"])
        link(normal_out, bw.inputs["Normal"])
        normal_out = bw.outputs["Normal"]

    link(normal_out, bs.inputs["Normal"])
    return m


def eye_inlay_material(name):
    """Yuan Dynasty black-glazed amber/obsidian inlaid glass bead eye (嵌琉璃珠眸)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.008, 0.005, 0.003, 1)
    bs.inputs["Roughness"].default_value = 0.16
    bs.inputs["Specular IOR Level"].default_value = 0.36
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.22
        bs.inputs["Coat Roughness"].default_value = 0.055
    geo = _make_node(nodes, "NewGeometry", -580, 120)
    noise = _make_node(nodes, "TexNoise", -380, 120)
    noise.inputs["Scale"].default_value = 85.0
    noise.inputs["Detail"].default_value = 2
    link(geo.outputs["Position"], noise.inputs["Vector"])
    ramp = _make_node(nodes, "ValToRGB", -180, 120)
    link(noise.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.003, 0.002, 0.002, 1)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.020, 0.010, 0.005, 1)
    link(ramp.outputs["Color"], bs.inputs["Base Color"])
    return m


def iris_amber_material(name):
    """Deep espresso-chestnut outer iris ring inside the glossy glazed eye."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes
    bs = nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.024, 0.012, 0.007, 1)
    bs.inputs["Roughness"].default_value = 0.22
    bs.inputs["Specular IOR Level"].default_value = 0.32
    if "Coat Weight" in bs.inputs:
        bs.inputs["Coat Weight"].default_value = 0.16
        bs.inputs["Coat Roughness"].default_value = 0.08
    return m


# Authentic aged Yuan Dynasty Jincheng Yuhuangmiao mineral pigment palette
flesh = pigment(
    "粉面 · 暖象牙铅粉",
    (0.558, 0.426, 0.342),
    loss=0.0,
    rough=0.76,
    spec=0.28,
    coat=0.0,
    ao_dist=0.045,
    ao_dark=0.52,
    crackle=0.17,
    use_tint=True,
)
powder = pigment("粉底 · 浅赭晕", (0.375, 0.248, 0.175), loss=0.0, rough=0.76, crackle=0.10)
lining = pigment(
    "米白 · 素帛里衣", (0.485, 0.405, 0.332), loss=0.028, rough=0.81, weave=0.18, crackle=0.16
)
edge = pigment(
    "象牙色 · 绢帛", (0.565, 0.478, 0.388), loss=0.024, rough=0.78, weave=0.20, crackle=0.15
)
silk_cord = pigment(
    "绦结 · 丝绳", (0.495, 0.412, 0.328), loss=0.014, rough=0.68, spec=0.34, weave=0.30, crackle=0.06, ao_dist=0.032, ao_dark=0.44
)
brow = pigment("黛眉 · 淡墨", (0.048, 0.030, 0.024), loss=0.0, rough=0.68, crackle=0.0)
ink = pigment("墨线 · 眼睑唇线", (0.015, 0.010, 0.008), loss=0.0, rough=0.50, crackle=0.0)
iris = iris_amber_material("瞳仁 · 深琥珀")
pupil_glass = eye_inlay_material("眸珠 · 嵌黑琉璃")
eye = pigment("眼白 · 温润釉白", (0.655, 0.585, 0.505), loss=0.0, rough=0.38, spec=0.44, coat=0.35, coat_rough=0.16, ao_dist=0.016, ao_dark=0.52, crackle=0.03)
rouge = pigment("淡朱 · 唇脂", (0.375, 0.115, 0.095), loss=0.0, rough=0.58, spec=0.34, coat=0.08, coat_rough=0.40, crackle=0.06)
# Matte rubbed ink-black hair with soft umber-charcoal variation (zero shiny silver wires!)
hair = pigment(
    "乌墨 · 鬓发", (0.048, 0.038, 0.033), loss=0.014, rough=0.66, spec=0.28, coat=0.0, ao_dist=0.035, ao_dark=0.42, crackle=0.05, clay_rgb=(0.14, 0.095, 0.068)
)
hair_deep = pigment(
    "浓墨 · 发底", (0.028, 0.023, 0.020), loss=0.0, rough=0.72, spec=0.24, ao_dist=0.038, ao_dark=0.38, crackle=0.0
)
silver = pigment(
    "微尘 · 乌发旧韵", (0.072, 0.058, 0.049), loss=0.0, rough=0.64, spec=0.30, coat=0.0, ao_dist=0.028, ao_dark=0.48, crackle=0.04
)
cinnabar = pigment(
    "朱砂 · 披帛肩衣", (0.235, 0.046, 0.040), loss=0.040, rough=0.76, weave=0.14, crackle=0.22, clay_rgb=(0.24, 0.11, 0.062)
)
wine = pigment("绛红 · 边饰", (0.175, 0.025, 0.030), loss=0.028, rough=0.72, weave=0.10, crackle=0.16)
rose = pigment("胭脂 · 贴边", (0.365, 0.045, 0.065), loss=0.024, rough=0.72, crackle=0.14)
jade = pigment(
    "石绿 · 外袍广袖", (0.056, 0.145, 0.090), loss=0.044, rough=0.78, weave=0.15, crackle=0.22, ao_dist=0.08, ao_dark=0.42, clay_rgb=(0.23, 0.11, 0.066)
)
azurite = pigment("石青 · 细缘", (0.018, 0.110, 0.120), loss=0.028, rough=0.74, crackle=0.14)
forest = pigment(
    "深石绿 · 衣褶", (0.033, 0.082, 0.058), loss=0.028, rough=0.80, weave=0.12, crackle=0.16, ao_dist=0.085, ao_dark=0.38
)
patina = pigment("地仗 · 褐漆", (0.115, 0.052, 0.035), loss=0.034, rough=0.70, crackle=0.16)
ochre = pigment(
    "裙地 · 赭黄土红", (0.252, 0.105, 0.050), loss=0.032, rough=0.76, weave=0.17, crackle=0.18, ao_dist=0.055, ao_dark=0.44
)
bronze = pigment(
    "赭金 · 沥粉地", (0.295, 0.156, 0.070), loss=0.030, metal=0.38, rough=0.50, spec=0.48, crackle=0.12, clay_rgb=(0.20, 0.09, 0.05)
)
gilt = pigment(
    "沥粉贴金 · 残金",
    (0.625, 0.422, 0.155),
    loss=0.022,
    metal=0.76,
    rough=0.36,
    spec=0.60,
    coat=0.08,
    coat_rough=0.28,
    ao_dist=0.026,
    ao_dark=0.50,
    crackle=0.10,
    clay_rgb=(0.26, 0.12, 0.06),
)
rat = pigment(
    "伏鼠 · 赭褐旧彩", (0.168, 0.095, 0.056), loss=0.016, rough=0.74, spec=0.30, ao_dist=0.026, ao_dark=0.42, crackle=0.08
)
rat_nose = pigment("鼠鼻 · 淡绛", (0.185, 0.090, 0.076), loss=0.0, rough=0.36, spec=0.48, coat=0.40, coat_rough=0.20, crackle=0.0)
rat_ear = pigment("鼠耳 · 暖赭", (0.195, 0.106, 0.074), loss=0.0, rough=0.72, ao_dist=0.014, ao_dark=0.42, crackle=0.0)
plinth = pigment(
    "座 · 岩绿石座", (0.050, 0.088, 0.075), loss=0.044, rough=0.80, ao_dist=0.095, ao_dark=0.38, crackle=0.22, clay_rgb=(0.18, 0.105, 0.068)
)
clay = pigment("旧泥 · 暖褐", (0.148, 0.086, 0.054), loss=0.018, rough=0.76, ao_dist=0.028, ao_dark=0.44, crackle=0.09)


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
        self.c = []

    def face(self, points, mat):
        self.f.append(points)
        self.m.append(self.slots.setdefault(mat, len(self.slots)))

    def loft(self, rows, m, closed=True, caps=True, flip=True, tint=None):
        n, start = len(rows[0]), len(self.v)
        for row in rows:
            for p in row:
                self.v.append(xyz(*p))
                self.c.append(tint(*p) if tint is not None else (1.0, 1.0, 1.0, 1.0))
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

    def orb(self, m, x, f, t, rx, rf, rt, n=28, slant=0, tint=None):
        rows = []
        for a in (-1.569 + 3.138 * i / 18 for i in range(19)):
            rows.append(
                [
                    (x + rx * cos(a) * sin(v) + slant * sin(a), f + rf * cos(a) * cos(v), t + rt * sin(a))
                    for v in circle(n)
                ]
            )
        self.loft(rows, m, tint=tint)

    def cord(self, m, points, n=4, sides=10, ratio=1, tint=None):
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
        self.loft(rows, m, flip=False, tint=tint)

    def emit(self, name, use_tint=False):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for m in self.slots:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.m)
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.f))
        if use_tint and len(self.c) == len(self.v):
            attr = mesh.color_attributes.new(name="Tint", type="FLOAT_COLOR", domain="POINT")
            flat = []
            for rgba in self.c:
                flat.extend(rgba)
            attr.data.foreach_set("color", flat)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(ob)
        return ob


# Sagittal stations: refined classical Yuan youthful maiden oval (瓜子/鹅蛋脸)
SKULL = [
    (2, 0.5, 1, -14),
    (5, 22, 32, -10),
    (12, 35, 44, -7),
    (21, 43.2, 54.5, -4.5),
    (35, 48.8, 61.2, -3),
    (50, 50.8, 63.4, -1.2),
    (67, 50.2, 64.2, -0.3),
    (85, 47.4, 62.2, 0.0),
    (103, 44.8, 59.6, 1.0),
    (116, 40.8, 56.4, 2.5),
    (127, 36.8, 51.8, 4.8),
    (139, 30.2, 43.8, 10.5),
    (149, 22.8, 33.4, 18.8),
    (156.2, 13.4, 19.6, 28.5),
    (159.8, 1.0, 2.2, 38.0),
]


def features(x, t):
    def bell(c, z, w, h):
        return exp(-(((abs(x) - c) / w) ** 2) - ((t - z) / h) ** 2)

    # Deeper sculpted eye sockets with gentle medial hollow & brow bone overhang
    value = -4.9 * bell(17.8, 84.5, 12.2, 9.2) - 1.5 * bell(11.5, 86.2, 5.2, 5.2)
    # Soft youthful upper eyelid fullness & delicate lower-lid contour (卧蚕)
    value += 1.45 * bell(17.8, 81.2, 8.8, 3.3) + 0.95 * bell(17.6, 89.4, 8.4, 2.5)
    # Gentle classical brow ridge & glabella smoothness
    value += 3.15 * bell(15.6, 73.2, 14.8, 5.8) - 0.85 * bell(0, 77.5, 6.2, 4.8)
    # Softly rounded youthful cheekbones (颧颊微丰)
    value += 4.25 * bell(25.2, 98.8, 14.8, 13.2) + 1.4 * bell(19.5, 106.5, 11.5, 10.5)
    # Slender refined classical nose bridge tapering into soft rounded tip & delicate wings
    value += 10.6 * bell(0, 96.2, 5.4, 20.5)
    value += 11.8 * bell(0, 110.9, 4.7, 5.4) + 5.8 * bell(6.1, 111.5, 3.4, 4.0)
    # Subtle recessed nostrils
    value -= 2.85 * bell(4.4, 115.6, 3.1, 1.55)
    # Gentle philtrum (人中沟) and subtle ridges
    value -= 0.72 * bell(0, 121.2, 1.8, 4.6) + 1.05 * bell(2.3, 121.5, 1.4, 4.4)
    # Soft cupid's bow lip mound, delicate oral parting hollow, and gentle chin crease (下唇沟)
    value += 3.8 * bell(0, 127.6, 10.6, 4.2) + 3.4 * bell(0, 132.4, 9.2, 3.9)
    value -= 1.35 * bell(0, 129.8, 10.2, 1.15) + 1.45 * bell(0, 137.4, 10.4, 2.7)
    # Subtle smiling corner dimples
    value -= 1.1 * bell(11.8, 129.5, 3.8, 3.2)
    # Soft graceful rounded chin ball
    return value + 4.35 * bell(0, 144.2, 12.6, 7.6)


def portrait():
    p = Sculpture()
    turn = radians(11.19)
    ct, st = cos(turn), sin(turn)

    def head(x, f, t):
        return 3 + x * ct + f * st, 15 + f * ct - x * st, t + 0.016 * x

    def unhead(hx, hf, ht):
        dx, df = hx - 3, hf - 15
        x = dx * ct - df * st
        f = dx * st + df * ct
        return x, f, ht - 0.016 * x

    def surface(x, t, offset=0):
        w, d, b = section(SKULL, t)
        f = b + d * sqrt(max(0, 1 - (x / w) ** 2))
        return head(x, f + features(x, t) + offset, t)

    def face_tint(hx, hf, ht):
        """Anatomical Yuan mineral blush (朱晕), warm eye-socket depth, and hairline shadow."""
        x, f, t = unhead(hx, hf, ht)
        if f < 4:
            return (0.86, 0.82, 0.78, 1.0)
        ax = abs(x)
        r, g, b = 1.0, 1.0, 1.0
        # Soft rosy-vermilion cheek apples (面颊朱晕)
        cheek = exp(-(((ax - 24.5) / 15.0) ** 2) - ((t - 102.5) / 14.2) ** 2)
        r += 0.095 * cheek
        g -= 0.165 * cheek
        b -= 0.195 * cheek
        # Subtle warm ochre-peach tint on eye sockets & nose sides
        socket = exp(-(((ax - 17.5) / 12.2) ** 2) - ((t - 82.8) / 9.2) ** 2)
        r -= 0.05 * socket
        g -= 0.155 * socket
        b -= 0.185 * socket
        nose_side = exp(-(((ax - 7.8) / 3.8) ** 2) - ((t - 100.0) / 12.5) ** 2)
        r -= 0.04 * nose_side
        g -= 0.085 * nose_side
        b -= 0.095 * nose_side
        nose_tip = exp(-((ax / 6.8) ** 2) - ((t - 111.5) / 5.5) ** 2)
        r += 0.045 * nose_tip
        g -= 0.095 * nose_tip
        b -= 0.115 * nose_tip
        # Gentle darkened nostril recesses
        nostril = exp(-(((ax - 4.4) / 2.6) ** 2) - ((t - 115.6) / 1.4) ** 2)
        r *= 1.0 - 0.56 * nostril
        g *= 1.0 - 0.66 * nostril
        b *= 1.0 - 0.68 * nostril
        # Soft blush around lips & gentle mental crease / chin warmth
        lip_halo = exp(-((ax / 12.8) ** 2) - ((t - 130.0) / 6.6) ** 2)
        r += 0.06 * lip_halo
        g -= 0.145 * lip_halo
        b -= 0.175 * lip_halo
        chin_blush = exp(-((ax / 11.5) ** 2) - ((t - 144.5) / 7.8) ** 2)
        r += 0.03 * chin_blush
        g -= 0.08 * chin_blush
        b -= 0.095 * chin_blush
        # Soft temple & forehead hairline feathering shadow
        hair_dist = (46.5 - 2.5 * cos(ax * 0.04) + 2.8 * exp(-((ax / 10.0) ** 2)) + 0.009 * x * x) - t
        hl = max(0.0, min(1.0, (hair_dist + 6.0) / 12.0))
        hl_s = hl * hl * (3.0 - 2.0 * hl)
        r *= 1.0 - 0.28 * hl_s
        g *= 1.0 - 0.34 * hl_s
        b *= 1.0 - 0.36 * hl_s
        # Subtle ear warmth so ears blend naturally behind hair
        ear_mask = max(0.0, min(1.0, (ax - 38.0) / 8.0))
        r *= 1.0 - 0.08 * ear_mask
        g *= 1.0 - 0.15 * ear_mask
        b *= 1.0 - 0.17 * ear_mask
        # Subtle jawline warmth grounding the lower face into neck
        jaw_t = max(0.0, min(1.0, (t - 139.0) / 21.0))
        r *= 1.0 - 0.10 * jaw_t
        g *= 1.0 - 0.14 * jaw_t
        b *= 1.0 - 0.15 * jaw_t
        return (max(0.1, min(1.10, r)), max(0.1, min(1.02, g)), max(0.1, min(1.0, b)), 1.0)

    def line(mat, points, n=4, sides=10, ratio=1.0, tint=None):
        p.cord(mat, [(*surface(x, t, off), r) for x, t, off, r in points], n, sides, ratio, tint=tint)

    rows = []
    for i in range(256):
        t = 2 + 157.8 * i / 255
        w, d, b = section(SKULL, t)
        row = []
        for a in circle(240):
            x = w * sin(a)
            f = b + d * cos(a)
            row.append(head(x, f + (features(x, t) if cos(a) > 0 else 0), t))
        rows.append(row)
    p.loft(rows, flesh, tint=face_tint)

    # Refined classical willow-leaf / phoenix eyes with real recessed depth & glazed inlaid pupils
    for side in (-1, 1):

        def eyelid(t, upper):
            x = side * (9.8 + 18.8 * t)
            arc = sin(pi * t) ** 0.78
            # Gentle graceful upward lilt toward the outer canthus (凤目微扬)
            tilt = -4.25 * t + 0.9 * (1.0 - t) * (1.0 - t)
            y = 86.4 + tilt + (-4.65 if upper else 2.25) * arc
            return x, y

        grid = []
        for i in range(15):
            v = i / 14
            row = []
            for j in range(45):
                u = 0.002 + 0.996 * j / 44
                x, y = eyelid(u, True)
                h = eyelid(u, False)[1] - y
                # Natural convex eyeball dome receding cleanly beneath the upper lid
                dome = 0.08 + 1.65 * sin(pi * u) * sin(pi * v)
                row.append(surface(x, y + h * v, dome))
            grid.append(row)
        p.loft(grid, eye, False, False, flip=(side > 0))

        # Sculpted upper & lower eyelid rolls cradling the eyeball (proud of iris rim for clean occlusion)
        for upper, mat in ((True, ink), (False, powder)):
            points = []
            for j in range(17):
                u = j / 16
                x, y = eyelid(u, upper)
                rad = 0.14 + sin(pi * u) ** 0.56 * (0.86 if upper else 0.36)
                points.append((x, y, 0.72 if upper else 0.42, rad))
            line(mat, points, 2, 10, 0.85)
            # Soft fleshy eyelid fold hugging above/below the lash line
            line(
                flesh,
                [
                    (x, y + (-1.45 if upper else 0.92), 0.56 if upper else 0.38, 0.16 + r * (1.62 if upper else 1.46))
                    for x, y, of, r in points
                ],
                3,
                10,
                0.78,
                tint=face_tint,
            )

        # Serene focused inlaid dark-lacquer/obsidian iris & pupil dome (steep convex curve, proud of sclera)
        cx = 18.45 * side + (0.55 if side < 0 else -0.25)
        cy = 84.35
        for size, mat, boost, drop in ((4.15, iris, 2.34, 0.52), (3.15, pupil_glass, 2.66, 0.72)):
            p.loft(
                [
                    [
                        surface(
                            cx + size * q * sin(t),
                            cy + size * 0.90 * q * cos(t),
                            boost - q * q * drop,
                        )
                        for t in circle(44)
                    ]
                    for q in (0.01, 0.38, 0.72, 1.0)
                ],
                mat,
                True,
                False,
            )

        # Soft double-eyelid crease (重睑) and warm brow-shadow arc
        line(
            powder,
            [
                (side * x, t, 0.20, r)
                for x, t, r in (
                    (9.0, 82.8, 0.09),
                    (14.5, 79.4, 0.38),
                    (20.2, 77.9, 0.32),
                    (26.4, 78.4, 0.22),
                    (29.8, 80.1, 0.08),
                )
            ],
        )

        # Graceful Yuan willow-leaf ink eyebrows (远山柳叶眉), gently lowered onto the brow ridge
        line(
            brow,
            [
                (side * x, t, 0.18, r)
                for x, t, r in (
                    (7.8, 77.6, 0.24),
                    (12.0, 74.8, 0.86),
                    (18.2, 71.8, 0.92),
                    (24.8, 70.9, 0.68),
                    (32.0, 74.2, 0.16),
                )
            ],
            4,
            10,
            0.64,
        )

        # Delicate nasal alae crease & soft dark nostril shading
        line(
            powder,
            [
                (side * x, t, 0.18, r)
                for x, t, r in (
                    (2.2, 115.8, 0.09),
                    (4.4, 114.6, 0.42),
                    (6.6, 114.2, 0.48),
                    (8.1, 114.2, 0.10),
                )
            ],
        )
        line(
            powder,
            [
                (side * x, t, 0.12, r)
                for x, t, r in (
                    (8.1, 114.8, 0.07),
                    (9.0, 112.9, 0.34),
                    (8.6, 109.8, 0.19),
                    (7.7, 108.9, 0.04),
                )
            ],
        )

        # Subtle refined sculpted ears tucked gently behind the sweeping temple locks
        p.orb(flesh, *head(45.6 * side, 4.2, 92.5), 6.2, 7.6, 18.2, 32, side * -1.4, tint=face_tint)
        p.cord(
            powder,
            [
                (*head(side * x, f, t), r)
                for x, f, t, r in (
                    (44.2, 10.2, 87.5, 0.42),
                    (46.8, 11.4, 80.0, 0.95),
                    (49.8, 9.6, 82.0, 1.18),
                    (48.6, 9.8, 93.0, 1.22),
                    (46.2, 11.0, 100.0, 0.56),
                )
            ],
            5,
        )
        # Tiny antique-gilt ear stud at lobe
        p.orb(gilt, *head(44.8 * side, 10.8, 105.0), 0.92, 1.05, 1.15, 16)

    # Softly rounded classical lips with gentle cupid's bow & serene warmth (含而不露)
    mouth = []
    for i in range(45):
        u = i / 22 - 1
        q = abs(u)
        mouth.append((u * 11.8, 129.9 + 0.55 * cos(2 * pi * q) - 1.65 * q**3 - 0.24 * u))

    # Upper lip mound
    p.loft(
        [
            [
                surface(
                    x,
                    t - (2.6 + 0.55 * exp(-((x / 4.2) ** 2))) * (1 - abs(x / 12.1) ** 1.38) * (j / 7),
                    0.22 + 1.65 * (1 - abs(x / 12.2) ** 1.85) * sin(0.28 + (j / 7) * 2.58),
                )
                for x, t in mouth
            ]
            for j in range(8)
        ],
        rouge,
        False,
        False,
    )
    # Fuller soft lower lip mound
    p.loft(
        [
            [
                surface(
                    x,
                    t + 3.45 * (1 - abs(x / 11.6) ** 1.52) * (j / 7),
                    0.26 + 1.95 * (1 - abs(x / 11.7) ** 1.82) * sin(0.26 + (j / 7) * 2.62),
                )
                for x, t in mouth
            ]
            for j in range(8)
        ],
        rouge,
        False,
        False,
    )
    # Delicate dark-ink lip parting line (kept crisp and recessed slightly between the sculpted lips)
    line(ink, [(x, t + 0.05, 0.85, 0.44 - 0.024 * abs(x)) for x, t in mouth[::2]], 2, 8, 0.72)
    # Very gentle shaded shadow under lower lip
    line(powder, [(-5.6, 134.8, 0.14, 0.08), (0, 135.75, 0.16, 0.32), (5.6, 134.8, 0.14, 0.08)])
    p.emit("一 · 面相与五官", use_tint=True)

    # Smooth graceful anatomical neck — replacing the 3 rigid horizontal incised rubber rings!
    p = Sculpture()

    def throat(a, v):
        s, c = sin(a), cos(a)
        at_rest = 142.0 + 2.0 * c
        z = 176.0 + 31.0 * max(c, 0.0) + min(0.0, 11.0 * c)
        y = cloth(49 * s, z, 12)[1] if c >= 0 else cloth(49 * s, 176, 12)[1] + c * 37
        t = at_rest + (z - at_rest) * v
        q = v * v
        # Gentle tapered center aligning cleanly under the head's subtle turn into the torso midline
        cx_shift = 2.6 * (1.0 - v)
        depth = 4.8 + 38.2 * c + (y - 4.8 - 38.2 * c) * (0.36 * v + 0.64 * q)
        # Ultra-soft subtle natural contour (no hard incised rubber bands!)
        soft_contour = 0.22 * exp(-(((v - 0.42) / 0.085) ** 2)) + 0.28 * exp(-(((v - 0.72) / 0.095) ** 2))
        rx = 28.8 + (19.6 - 12.2 * max(0.0, -c)) * q + soft_contour
        return cx_shift + rx * s, depth + c * soft_contour * 0.6, t

    def neck_tint(hx, hf, ht):
        # Soft warm shadow beneath the jawline tapering gently into luminous collarbone ivory
        under_chin = max(0.0, min(1.0, (166.0 - ht) / 24.0))
        s = under_chin * under_chin
        collar = max(0.0, min(1.0, (ht - 190.0) / 22.0))
        k = 1.0 - 0.19 * s - 0.07 * collar
        return (k * 1.03, k * 0.94, k * 0.90, 1.0)

    rows = [
        [(2.6 + r * sin(a), b + d * cos(a), t) for a in circle(144)]
        for t, r, b, d in ((92, 28.5, 4, 29), (120, 29.2, 6, 33.5), (134, 29.5, 7, 36.5))
    ]
    rows.extend([[throat(a, i / 72) for a in circle(144)] for i in range(73)])
    rows.append([(x, f - 8, t + 2) for x, f, t in rows[-1]])
    p.loft(rows, flesh, tint=neck_tint)
    p.emit("二 · 颈", use_tint=True)

    # Organic feathered hairline, rich ink-black layered hair, and softly draped shoulder locks
    p = Sculpture()

    def hairline_stop(a):
        # Smooth natural classical Yuan maiden hairline sweeping gracefully back toward the temples (中分后梳)
        return (
            80.2
            - 37.2 * cos(a)
            + 3.2 * exp(-((a / 0.26) ** 2))
            + 4.6 * cos(2 * a)
            - 2.8 * cos(3 * a)
        )

    def cap(a, u):
        stop = hairline_stop(a)
        t = 1.6 + (stop - 1.6) * u**1.60
        w, d, b = section(SKULL, t)
        h = u**0.52
        peak = sin(pi * u) ** 0.82
        # Softly feathered low edge hugging the forehead with ZERO jutting dark headband shelf!
        edge_taper = (1.0 - u) ** 0.42 if u < 1.0 else 0.0
        scallop = (
            0.55 * cos(32 * a - 2.4 * u)
            + 0.85 * cos(18 * a + 1.0 * u)
            + 0.50 * sin(12 * a - 1.6 * u)
        )
        crown_lift = 3.0 * (1.0 - u) * max(0.0, 1.0 - (t / 46.0))
        extra = (0.55 + 5.8 * peak + scallop * peak * 1.15) * (0.28 + 0.72 * edge_taper)
        return head(
            (w + extra * h) * sin(a),
            b + (d + extra * h) * cos(a),
            t - crown_lift - 2.2 * (1 - u) - 1.1 * scallop * (1 - u) * h,
        )

    p.loft([[cap(a, j / 53) for a in circle(320)] for j in range(54)], hair_deep)
    # Tuck the hairline return snugly inside the skull (no visible dark horizontal rim gap!)
    p.loft(
        [
            [cap(a, 1) for a in circle(320)],
            [
                head(
                    (section(SKULL, hairline_stop(a))[0] - 0.8) * sin(a),
                    section(SKULL, hairline_stop(a))[2]
                    + (section(SKULL, hairline_stop(a))[1] - 0.8) * cos(a),
                    hairline_stop(a) + 0.2,
                )
                for a in circle(320)
            ],
        ],
        hair_deep,
    )

    # Broad smoothly combed ink-black hair ribbons sweeping continuously across crown & forehead (no V-gap!)
    for j in range(96):
        a = -2.44 + 4.88 * j / 95
        mat_s = silver if j % 6 == 0 else (hair if j % 2 else hair_deep)
        # Smooth continuous curve without discontinuity at a=0
        p.cord(
            mat_s,
            [
                (
                    *cap(a - 0.18 * sin(a) * u + 0.010 * sin(u * 4.5 + j), min(1.0, u)),
                    0.35 + (1.16 + 0.22 * cos(j * 1.7)) * sin(pi * min(1.0, u * 0.97)) ** 0.68,
                )
                for u in (0.04, 0.16, 0.30, 0.46, 0.62, 0.76, 0.89, 0.96, 1.0)
            ],
            4,
            10,
            0.54,
        )

    # Gentle flush edge locks smoothing the forehead-to-hairline transition cleanly
    for j in range(36):
        a0 = -1.32 + 2.64 * j / 35
        mat_w = hair if j % 2 else hair_deep
        p.cord(
            mat_w,
            [
                (
                    *cap(a0 - 0.06 * sin(a0) * (1.0 - s), 0.985 - 0.15 * s),
                    (0.24 + 0.64 * sin(pi * s)) * 0.85,
                )
                for s in (0.0, 0.32, 0.68, 1.0)
            ],
            4,
            9,
            0.48,
        )

    # Sweeping side temple strands draping gracefully into cohesive softly tapered shoulder locks
    for side in (-1, 1):
        for j in range(11):
            a0 = side * (0.68 + 0.095 * j)
            p.cord(
                silver if j % 4 == 0 else hair,
                [
                    (*cap(a0 + side * 0.36 * (1 - u), u), 0.18 + 1.25 * sin(pi * v / 5) ** 0.88)
                    for v, u in enumerate((0.99, 0.91, 0.84, 0.78, 0.72, 0.67))
                ],
                5,
                9,
                0.55,
            )
        # Cohesive gently curving locks hugging the red shoulder contours (no spiky grey needles!)
        for j in range(17):
            start = j / 16
            sway = (start - 0.5) * 2.2
            path = [
                (43 + start * 7.5, -8 + start * 16, 60, 2.8),
                (47.5 + start * 4.5, -13 + start * 15, 96, 3.85),
                (43 + start * 8.5, -3 + start * 16, 136, 4.15),
                (42.5 + start * 11.5, 31 + start * 13 + 1.8 * cos(j), 165, 3.95),
                (46.5 + start * 13.0, 70 + start * 7 + sin(j * 1.4) * 2.2, 194, 3.65),
                (55 + start * 11.5, 89 + cos(j * 0.8) * 1.8, 224, 3.45),
                (63 + start * 6.0 + sway * 1.1, 95 + sin(j) * 1.6, 256, 2.35),
                (64 + start * 4.2 + sway * 1.5, 94 + sin(j) * 1.2, 276 + 3.5 * cos(j * 1.3), 0.55),
            ]
            p.cord(
                silver if j % 5 == 0 else (hair if j % 3 else hair_deep),
                [(side * x, f, t, w * 0.92) for x, f, t, w in path],
                5,
                10,
            )

    # Full draped back locks over the nape
    for j in range(-14, 15):
        x = j * 2.92
        p.cord(
            hair if j % 3 else silver,
            [
                (x, -38, 47, 1.95),
                (x, -53 + 0.018 * x * x, 81, 3.4),
                (x, -45 + 0.013 * x * x, 126, 4.21),
                (x + 1.8 * sin(j), -52 + 0.01 * x * x, 159, 4.45),
                (x * 1.16, -73 + 0.007 * x * x, 191, 4.0),
                (x * 1.50, -84 + 0.004 * x * x, 238 + 5 * sin(j * 3.7), 0.45),
            ],
            5,
            10,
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
        p.orb(bronze, *cloth(x, t, 16), 7.4, 5.6, 6.2)
        p.orb(gilt, *cloth(x - 0.8, t - 0.8, 19.6), 3.9, 3.6, 3.5)
        # Delicate raised 沥粉贴金 collar ring around each chest button
        p.cord(
            gilt,
            [
                (*cloth(x + 7.6 * cos(a), t + 6.4 * sin(a), 14.8), 1.05)
                for a in circle(24) + [0.0]
            ],
            1,
            8,
        )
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
                seal(u, v, 0.099, 0.052, 8, patina, 0.90)
                seal(u, v, 0.082, 0.0435, 8, bronze, 0.72)
                seal(u, v, 0.040, 0.0215, 8, gilt, 0.86)
                seal(u, v, 0.021, 0.0102, 4, patina, 0.88)
                p.orb(gilt, *skirt(u, v, 1.35), 1.55, 1.05, 1.65, 10)
            else:
                seal(u, v, 0.077, 0.036, 4, patina, 0.82)
                seal(u, v, 0.051, 0.025, 4, gilt, 0.84)
                p.orb(gilt, *skirt(u, v, 1.3), 1.85, 1.15, 2.1, 12)
    for j in range(16):
        u = -0.89 + j * 0.114
        for s in (-1, 1):
            p.cord(
                bronze,
                [
                    (
                        *skirt(u + 0.058 * cos(t) * s, 0.889 + 0.056 * sin(t), 2.4),
                        1.42 + 1.35 * sin(t * 0.85) ** 2,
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
                        1.48 + 1.12 * sin(t * 2) ** 2,
                    )
                    for t in [i * pi / 23 for i in range(24)]
                ],
                1,
                8,
            )
        for k in range(6):
            p.cord(
                gilt if k % 2 == 0 else bronze,
                [
                    (*skirt(u + w * cos(k * tau / 6), 0.889 + w * 0.86 * sin(k * tau / 6), 3.85), r)
                    for w, r in ((0.004, 0.72), (0.018, 1.65), (0.026, 0.68))
                ],
                3,
                8,
            )
        p.orb(gilt, *skirt(u, 0.889, 4.45), 2.25, 2.0, 2.3, 14)
    for v, m, w in ((0.12, patina, 1.1), (0.134, gilt, 0.82)):
        p.cord(m, [(*skirt(u / 45, v, 2.6), w) for u in range(-42, 43)], 2, 8)
    p.cord(patina, [(*skirt(-0.218 + 0.27 * v, v, 2), 2.2) for v in (i / 40 for i in range(41))], 2)
    p.orb(bronze, *skirt(-0.12, 0.107, 5), 10.2, 5.8, 7.6)
    # Refined slimmer braided silk knot tassel (绦结) with antique gilt aglet collars & silk fringes
    for s in (-1, 1):
        p.cord(silk_cord, [(*skirt(0.034 * s + 0.025, v, 13.0), 2.35) for v in (i / 100 for i in range(41))], 1, 10)
        for v, d, w in ((0.389, 21.5, 3.05), (0.43, 22.8, 3.25), (0.509, 19.8, 4.55)):
            p.cord(
                silk_cord,
                [
                    (
                        *skirt(
                            0.054 + s * 0.176 * sin(a) * (1 if w < 4.4 else 0.91),
                            v + (0.055 if w < 4.4 else 0.122) * sin(2 * a) * 0.71 + 0.017 * sin(a),
                            d,
                        ),
                        w,
                    )
                    for a in (i * pi / 22 for i in range(23))
                ],
                3,
                12,
            )
        p.cord(
            silk_cord,
            [
                (*skirt(0.056 + 0.018 * s + 0.014 * sin(11 * v), v, 26.8), 2.28)
                for v in (0.409, 0.445, 0.522, 0.58, 0.642, 0.692)
            ],
            4,
            10,
        )
        # Antique gilt ferrule collar (金箍) & delicate hanging silk tassel fringe (丝穗)
        tu = 0.056 + 0.018 * s + 0.014 * sin(11 * 0.692)
        p.orb(gilt, *skirt(tu, 0.695, 26.8), 3.1, 2.7, 2.9, 14)
        for f_idx in range(-2, 3):
            fu = tu + f_idx * 0.0055
            p.cord(
                silk_cord if f_idx % 2 else edge,
                [
                    (*skirt(fu, 0.702, 26.6), 1.05),
                    (*skirt(fu * 1.01 + f_idx * 0.002, 0.735, 26.0), 0.95),
                    (*skirt(fu * 1.015 + f_idx * 0.0035, 0.768, 25.0), 0.42),
                ],
                3,
                7,
            )
    p.orb(silk_cord, *skirt(0.054, 0.417, 28.5), 8.2, 4.6, 6.2)
    p.orb(gilt, *skirt(0.054, 0.417, 31.8), 2.8, 1.8, 2.4, 12)
    for i in range(-3, 4):
        p.cord(
            bronze,
            [(*skirt(0.061 + i * 0.005 + v * 0.014, v, 20.5), 1.15) for v in (0.695, 0.735, 0.809, 0.962)],
            5,
        )
    for s in (-1, 1):
        p.cord(
            patina,
            [
                (*skirt(0.062 + 0.038 * s + 0.002 * sin(v * 7), v, 19.5), 1.25)
                for v in (0.695, 0.735, 0.809, 0.962)
            ],
            5,
        )
        p.cord(
            gilt,
            [
                (*skirt(0.062 + 0.036 * s + 0.183 * sin(t) * s, 0.417 - 0.051 * cos(t), 18.2), 2.05)
                for t in (pi * j / 23 for j in range(24))
            ],
            2,
            10,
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
        ribbon(p, tracks, [patina, gilt, lining, edge, powder, lining, edge, bronze, patina], 10, 10)
        p.cord(gilt, [(*pt, 2.35) for pt in tracks[-1]], 5, 10)
        p.cord(patina, [(*row[-1], 3.35) for row in tracks], 7, 10)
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
    # Proper left hand (viewer's right): slender poised Yuan maiden palm, tapered fingers, antique gilt bangles
    p = Sculpture()

    def left_tint(x, f, t):
        tip = max(0.0, min(1.0, (242.0 - t) / 30.0))
        wrist = max(0.0, min(1.0, (t - 294.0) / 30.0))
        r = 1.0 + 0.03 * tip - 0.07 * wrist
        g = 1.0 - 0.075 * tip - 0.095 * wrist
        b = 1.0 - 0.09 * tip - 0.105 * wrist
        return (r, g, b, 1.0)

    hand = [
        (-16, 219, 326, 13.8, 14.8),
        (-24, 225, 316, 13.8, 15.6),
        (-34, 229, 302, 13.6, 16.8),
        (-38, 232, 290, 14.2, 18.8),
        (-38, 235, 278, 12.2, 19.8),
        (-35, 239, 265, 8.8, 18.6),
        (-33, 240, 254, 6.8, 15.8),
        (-33, 238, 246, 4.6, 13.6),
    ]
    p.loft(
        [[(x + w * sin(a), f + d * cos(a), t) for a in circle(48)] for x, f, t, w, d in spline(hand)],
        flesh,
        flip=False,
        tint=left_tint,
    )
    # Slender gracefully tapering fingers with subtle knuckle swellings & almond nails
    for idx, (x, f, t, dx, dh, scale_r) in enumerate([
        (-36, 227, 253, -7.5, 30, 0.90),
        (-33.5, 234, 249, -14.5, 42, 0.96),
        (-31.8, 241, 252, -10.5, 40, 0.92),
        (-31.5, 249, 257, -3.5, 27, 0.80),
    ]):
        tip = (x + dx, f + 2.8, t - dh)
        p.cord(
            flesh,
            [
                (x - 1, f - 1.5, t + 9, 4.9 * scale_r),
                (x, f, t, 4.15 * scale_r),
                (x + dx * 0.24, f + 0.8, t - dh * 0.42, 3.85 * scale_r),
                (x + dx * 0.56, f + 1.6, t - dh * 0.69, 3.25 * scale_r),
                (x + dx * 0.82, f + 2.1, t - dh * 0.88, 2.75 * scale_r),
                (*tip, 2.15 * scale_r),
            ],
            7,
            16,
            0.84,
            tint=left_tint,
        )
        p.orb(flesh, *tip, 2.25 * scale_r, 2.05 * scale_r, 2.65 * scale_r, 16, tint=left_tint)
        # Subtle delicate almond fingernail rim facing outward
        p.orb(
            powder,
            tip[0] - 1.2,
            tip[1] + 0.7,
            tip[2] + 1.3,
            1.05 * scale_r,
            1.15 * scale_r,
            1.75 * scale_r,
            12,
        )

    # Graceful slender thumb gently folded along palm edge
    p.cord(
        flesh,
        [
            (-38.5, 241, 298, 5.4),
            (-37.8, 248, 289, 6.2),
            (-36.5, 253, 275, 5.2),
            (-31.2, 255.5, 259, 4.25),
            (-27.8, 253.5, 244, 3.6),
            (-29.5, 251.0, 234, 2.95),
        ],
        7,
        18,
        0.86,
        tint=left_tint,
    )
    p.orb(flesh, -29.5, 251.0, 234, 2.95, 3.1, 3.55, 16, tint=left_tint)

    # 5 refined elliptical antique-gilt & burnished bronze wrist bangles hugging the slim wrist
    for i in range(5):
        x, y, t = -31.0 + i * 2.95, 228.0 - i * 0.72, 305.5 + i * 3.8
        mat_b = gilt if i in (0, 2, 4) else bronze
        p.cord(
            mat_b,
            [(x + 14.3 * sin(a), y + 16.5 * cos(a), t - 10.6 * sin(a), 2.55) for a in circle(44) + [tau]],
            1,
            14,
            0.66,
        )
    # Subtle fine palm creases (natural, delicate)
    for i in range(2):
        p.cord(
            powder,
            [(-40.5, 248, 265 + i * 3, 0.08), (-36.5, 253, 261 + i * 3, 0.16), (-32.5, 254, 258 + i * 3, 0.07)],
            4,
            7,
        )
    p.emit("九 · 左手与腕钏", use_tint=True)

    # Proper right hand (viewer's left): gracefully cupped fingers cradling the cloth & little mouse
    p = Sculpture()

    def right_tint(x, f, t):
        tip = max(0.0, min(1.0, (f - 230.0) / 18.0))
        low = max(0.0, min(1.0, (t - 314.0) / 22.0))
        r = 1.0 + 0.032 * tip - 0.06 * low
        g = 1.0 - 0.075 * tip - 0.085 * low
        b = 1.0 - 0.095 * tip - 0.095 * low
        return (r, g, b, 1.0)

    p.orb(flesh, -121, 193, 314, 26.5, 34.5, 16.0, 48, -3.5, tint=right_tint)
    for j in range(4):
        x = -137.5 + j * 10.6
        scale_r = 0.88 if j in (0, 3) else 0.96
        tip = (x + 4.2, 246.5 - 2.0 * abs(j - 1.35), 296.5 + 2.4 * abs(j - 1.35))
        p.cord(
            flesh,
            [
                (x - 2.5, 194, 316.5, 5.55 * scale_r),
                (x - 1.5, 214, 317.8, 5.25 * scale_r),
                (x + 0.2, 230, 313.2, 4.75 * scale_r),
                (x + 2.1, 241.5, 305.0, 4.15 * scale_r),
                (*tip, 3.45 * scale_r),
            ],
            6,
            18,
            0.86,
            tint=right_tint,
        )
        p.orb(flesh, *tip, 3.5 * scale_r, 3.45 * scale_r, 3.85 * scale_r, 18, tint=right_tint)
        xx, yy, zz = tip
        # Delicate almond fingernail contour tinted soft warm peach
        p.orb(powder, xx + 0.3, yy + 2.55, zz - 1.2, 1.85 * scale_r, 0.95 * scale_r, 1.95 * scale_r, 12)
        p.cord(
            powder,
            [
                (xx + 2.3 * sin(a), yy + 3.05 * cos(a * 0.78), zz - 2.35 * cos(a) + 0.6, 0.14)
                for a in (k * 0.14 for k in range(-9, 10))
            ],
            1,
            7,
        )
        # Subtle delicate knuckle crease
        p.cord(
            powder,
            [
                (xx - 2.8, yy + 3.2, zz + 5.2, 0.045),
                (xx - 0.5, yy + 4.1, zz + 5.8, 0.18),
                (xx + 2.0, yy + 3.0, zz + 5.2, 0.055),
            ],
            5,
            7,
        )

    # Refined slender thumb curving softly along the outer flank — clear of the mouse's tail!
    p.cord(
        flesh,
        [
            (-139.5, 186, 312.5, 8.2),
            (-148.5, 200, 307.0, 6.9),
            (-151.0, 217, 297.5, 5.6),
            (-145.5, 226.5, 291.5, 4.7),
        ],
        6,
        18,
        0.86,
        tint=right_tint,
    )
    p.orb(flesh, -145.5, 226.5, 291.5, 4.7, 4.6, 4.8, 18, tint=right_tint)

    # Smooth silk cuff cloth/handkerchief (帕) draped beneath the mouse
    paths = []
    for x, f, t, d in [
        (-120, 174, 324, 8),
        (-119, 195, 292, 21.5),
        (-118, 221, 294, 25.0),
        (-118, 228, 308, 22.5),
        (-107, 262, 346, 22.5),
        (-113, 272, 389, 18.8),
        (-104, 276, 424, 20.6),
    ]:
        paths.append(
            [
                (x + u * d, f + 2.4 * cos(u * 5.8), t + sin(4.8 * u) * (2 if t < 312 else 5.8) + u * 2.8)
                for u in (-1, -0.86, -0.73, -0.46, -0.18, 0.12, 0.45, 0.71, 0.86, 1)
            ]
        )
    ribbon(p, paths, [patina, gilt, lining, powder, edge, lining, edge, bronze, patina], 9, 10)
    p.cord(
        lining,
        [
            (-102, 256, 341, 2),
            (-100, 269, 354, 4.6),
            (-96, 275, 381, 5.4),
            (-106, 282, 403, 6.2),
            (-114, 285, 423, 7.8),
            (-109, 284, 435, 11.2),
            (-94, 279, 431, 5.2),
            (-97, 265, 418, 2.8),
        ],
        8,
        14,
    )
    p.cord(
        gilt,
        [
            (-103, 253, 339, 1.6),
            (-92, 263, 348, 2.6),
            (-85, 270, 377, 3.2),
            (-94, 278, 405, 3.2),
            (-103, 275, 417, 3.2),
            (-91, 279, 428, 2.8),
            (-98, 278, 447, 3.1),
            (-120, 282, 443, 3.2),
            (-123, 282, 427, 2.9),
            (-113, 277, 399, 1.6),
        ],
        7,
        12,
    )
    p.emit("十 · 右手与帕", use_tint=True)

    # Charming sculpted Yuan Dynasty clay little mouse (伏鼠) seated cleanly atop the palm/cloth
    p = Sculpture()
    # Arched crouched torso + warm haunch
    p.orb(rat, -124.5, 206.5, 276.5, 20.8, 15.6, 13.8, 40, 2.5)
    p.orb(rat, -133.5, 204.5, 278.5, 13.5, 13.8, 11.2, 32, -1.6)
    # Distinct gently domed head & alert muzzle
    p.orb(clay, -106.5, 215.5, 278.5, 11.8, 11.6, 8.6, 36, 2.8)
    p.cord(
        rat,
        [(-108.5, 215.5, 278.5, 8.8), (-100.2, 221.2, 279.8, 6.4), (-92.4, 224.8, 281.8, 2.7)],
        6,
        20,
    )
    # Subtle whisker pads & moist dark-rosy snout button
    for s in (-1, 1):
        p.orb(clay, -96.5, 222.5 + s * 3.1, 281.6, 3.2, 2.5, 2.2, 16)
    p.orb(rat_nose, -91.8, 225.2, 281.8, 2.2, 2.25, 1.75, 16)

    for s in (-1, 1):
        # Alert cupped rounded ears with warm hollowed inner concha (耳窝)
        p.orb(rat, -111.5, 214.8 + s * 7.6, 271.2, 5.2, 2.6, 5.5, 24)
        p.orb(rat_ear, -110.2, 214.8 + s * 9.3, 270.9, 3.4, 1.3, 3.3, 18)
        p.orb(patina, -109.6, 214.8 + s * 9.8, 271.0, 2.1, 0.9, 2.0, 14)
        # Lively glossy obsidian/amber glass bead eyes (嵌黑琉璃珠眸)
        p.orb(patina, -101.0, 219.6 + s * 6.8, 277.2, 2.1, 1.9, 1.9, 16)
        p.orb(pupil_glass, -100.6, 220.0 + s * 7.25, 277.0, 1.65, 1.55, 1.6, 20)

        # Articulated hind leg/haunch & fore-leg resting firmly on the palm/cloth with tiny sculpted toes
        # Hind paw
        p.orb(rat, -131.5, 214.5 + s * 3.2, 284.5, 6.2, 5.8, 4.6, 18)
        p.cord(
            clay,
            [(-131.0, 218.0 + s * 2.5, 287.2, 2.9), (-126.2, 221.2 + s * 3.2, 289.0, 2.2)],
            4,
            12,
        )
        # Fore paw tucked lightly forward
        p.cord(
            clay,
            [(-114.2, 217.5 + s * 2.5, 285.5, 2.8), (-110.8, 221.8 + s * 3.5, 289.0, 2.1)],
            4,
            12,
        )
        for base_x, base_f, base_t in ((-126.0, 222.0 + s * 3.2, 289.5), (-110.2, 222.5 + s * 3.5, 289.5)):
            for k in (-1, 0, 1):
                p.cord(
                    rat_ear,
                    [
                        (base_x, base_f, base_t, 1.05),
                        (base_x + 2.6, base_f + 2.2 + k * 1.15, base_t + 0.4, 0.72),
                    ],
                    3,
                    8,
                )

    # Graceful S-curved tapering tail curling cleanly around outer rear-left flank (clear of thumb!)
    p.cord(
        rat_ear,
        [
            (-141.5, 198.5, 279.0, 2.3),
            (-149.2, 195.5, 282.8, 1.95),
            (-153.8, 199.5, 287.2, 1.55),
            (-156.0, 205.5, 289.2, 1.18),
            (-156.5, 211.5, 289.8, 0.85),
            (-154.5, 216.2, 289.6, 0.52),
        ],
        7,
        12,
    )
    # Soft hand-tooled clay fur flow distributed evenly across dorsal back, nape & haunch (no patchy cluster!)
    for j in range(18):
        t0 = 266.0 + 0.95 * j
        path = []
        for k in range(12):
            x = -140.0 + k * 2.45 + 1.6 * cos(j * 1.1)
            t = t0 + 0.65 * sin(k * 0.5 + j)
            rad_q = 1 - ((x + 124.5 - 2.5 * (t - 276.5) / 13.8) / 20.8) ** 2 - ((t - 276.5) / 13.8) ** 2
            if rad_q <= 0.04:
                continue
            y = 206.5 + 15.4 * sqrt(rad_q)
            path.append((x, y, t, 0.05 + 0.14 * sin(pi * k / 11)))
        if len(path) >= 4:
            p.cord(rat, path, 2, 6)
    # Delicate sculpted whiskers swept gently backward
    for s in (-1, 1):
        for i in range(3):
            p.cord(
                clay,
                [
                    (-96.0, 223.0 + s * 3.0, 281.4 + i * 0.35, 0.24),
                    (-96.5, 223.2 + s * 6.2, 280.6 + i * 0.75, 0.17),
                    (-98.5, 222.5 + s * 9.8, 279.5 + i * 1.35, 0.06),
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

    lamp("柔光 · 侧窗", (-1.52, -1.82, 2.52), 118, 1.28, (1, 0.895, 0.80))
    lamp("柔光 · 反射", (1.85, -1.48, 1.72), 46, 1.85, (0.80, 0.89, 1))
    lamp("逆光 · 衣缘", (0.62, 0.92, 2.40), 92, 1.45, (1, 0.90, 0.74))
    lamp("柔光 · 前庭", (-0.12, -1.92, 0.64), 20, 1.15, (1, 0.92, 0.83))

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
