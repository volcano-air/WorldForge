"""WorldForge / 兵器馆：清乾隆天字三号“孔纯”腰刀（艺术化数字展示模型）。

参考北京故宫博物院藏品描述（通长约 94 cm、青玉柄长 12.5 cm、铁鋄金镂空如意圆盘
护手内设四条可活动奔龙、木胎金桃皮鞘、近根处嵌“天字三号”及金银铜丝云花鹿龙纹）。
本作品所有几何、铭文轮廓与材质均由代码程序化生成，不使用任何位图贴图、外部模型或
图像资产；比例、浮雕与复原外观为艺术视觉推想，并非文物精密测绘或制造文件。

运行：
  python build.py                 # 自动调用 Blender 生成现存版与复原版 .blend
  blender -b -P build.py -- --preview
  blender -b -P build.py -- --preview --restored
"""

from __future__ import annotations

import os
import sys
from math import cos, hypot, pi, sin, sqrt
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent
PROJECT = next((p for p in MODEL_DIR.parents if (p / "shared" / "blender" / "launcher.py").is_file()), None)
if PROJECT is None:
    raise SystemExit("请保留 WorldForge 仓库目录及 shared/blender/launcher.py。")
sys.path.insert(0, str(PROJECT))

try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:]))

import bmesh
from mathutils import Vector

from shared.blender.exhibit import configure_preview, save_exhibit, studio_lighting

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
RESTORED = "--restored" in sys.argv
PREVIEW = "--preview" in sys.argv
BUILD_ONLY = "--build-only" in sys.argv
STEM = f"{MODEL_DIR.name}-{'复原版' if RESTORED else '现存版'}"

# Reset scene for a clean deterministic build.
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for datablocks in (
    bpy.data.meshes,
    bpy.data.curves,
    bpy.data.materials,
    bpy.data.lights,
    bpy.data.cameras,
    bpy.data.fonts,
):
    for item in list(datablocks):
        datablocks.remove(item)

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene["exhibit_title"] = "乾隆天字三号“孔纯”腰刀"
scene["visual_variant"] = "推想复原版" if RESTORED else "现存版"
scene["source_note"] = "故宫博物院藏品描述参考，艺术化数字展示，非精密测绘模型"

col = bpy.data.collections.new("乾隆孔纯腰刀 · 数字藏品")
scene.collection.children.link(col)
root = bpy.data.objects.new("展品坐标", None)
col.objects.link(root)


# ---------------------------------------------------------------------------
# Procedural Material Library (Blender 4.x / 5.x, zero TEX_IMAGE)
# ---------------------------------------------------------------------------
def _new_material(name: str, viewport_color: tuple[float, float, float]):
    mat = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0) or mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    out.location = (640, 0)
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (280, 0)
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    mat.diffuse_color = (*viewport_color, 1.0)
    return mat, nodes, links, bsdf


def _set_input(node, name: str, value) -> None:
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def _mix_rgba(nodes, links, fac, a, b, blend: str = "MIX"):
    m = nodes.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend
    m.clamp_factor = True
    if isinstance(fac, (int, float)):
        m.inputs["Factor"].default_value = fac
    else:
        links.new(fac, m.inputs["Factor"])
    if isinstance(a, tuple):
        m.inputs["A"].default_value = (*a, 1.0)
    else:
        links.new(a, m.inputs["A"])
    if isinstance(b, tuple):
        m.inputs["B"].default_value = (*b, 1.0)
    else:
        links.new(b, m.inputs["B"])
    return m.outputs["Result"]


def _ramp(nodes, links, src, stops, interpolation: str = "LINEAR"):
    node = nodes.new("ShaderNodeValToRGB")
    cr = node.color_ramp
    cr.interpolation = interpolation
    for idx, (pos, col_rgb) in enumerate(stops):
        el = (
            cr.elements[0]
            if idx == 0
            else cr.elements[-1]
            if idx == len(stops) - 1
            else cr.elements.new(pos)
        )
        el.position = pos
        el.color = (*col_rgb, 1.0)
    links.new(src, node.inputs["Fac"])
    return node.outputs["Color"]


def _map_range(nodes, links, src, fmin: float, fmax: float, tmin: float, tmax: float, smooth: bool = False):
    mr = nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
    mr.inputs["From Min"].default_value = fmin
    mr.inputs["From Max"].default_value = fmax
    mr.inputs["To Min"].default_value = tmin
    mr.inputs["To Max"].default_value = tmax
    links.new(src, mr.inputs["Value"])
    return mr.outputs["Result"]


def _noise(nodes, links, vec, scale: float, detail: float = 4.0, rough: float = 0.6, dist: float = 0.0):
    n = nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = dist
    links.new(vec, n.inputs["Vector"])
    return n.outputs["Fac"]


def _bump(nodes, links, height, strength: float, distance: float, normal_in=None):
    b = nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    links.new(height, b.inputs["Height"])
    if normal_in is not None:
        links.new(normal_in, b.inputs["Normal"])
    return b.outputs["Normal"]


def _build_jade_material():
    """Rich Hotan celadon nephrite (`青玉`) with waxy grease luster and soft cloud veining."""
    name = "青玉柄 · 新琢脂光" if RESTORED else "青玉柄 · 传世温润"
    vp = (0.38, 0.48, 0.37) if RESTORED else (0.28, 0.36, 0.27)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.012
    cloud = _noise(n, l, tc.outputs["Object"], 24.0, 5.0, 0.60, dist=1.25)
    vein = _noise(n, l, tc.outputs["Object"], 68.0, 5.5, 0.64, dist=1.85)
    fleck = _noise(n, l, tc.outputs["Object"], 180.0, 3.0, 0.62)
    combo = _mix_rgba(n, l, 0.36, cloud, vein)
    if RESTORED:
        stops = [
            (0.16, (0.18, 0.27, 0.20)),
            (0.45, (0.28, 0.39, 0.30)),
            (0.72, (0.39, 0.50, 0.40)),
            (0.92, (0.50, 0.59, 0.48)),
        ]
        crevice = (0.11, 0.17, 0.12)
        f_col = (0.56, 0.64, 0.53)
        r_lo, r_hi = 0.11, 0.20
        sss_w, coat_w = 0.38, 0.42
    else:
        # Deep antique olive-celadon nephrite with subtle warm amber skinning in recesses.
        stops = [
            (0.16, (0.125, 0.185, 0.135)),
            (0.45, (0.205, 0.285, 0.215)),
            (0.70, (0.285, 0.365, 0.280)),
            (0.89, (0.375, 0.435, 0.340)),
        ]
        crevice = (0.085, 0.115, 0.080)
        f_col = (0.43, 0.44, 0.34)
        r_lo, r_hi = 0.15, 0.26
        sss_w, coat_w = 0.30, 0.34
    base = _ramp(n, l, combo, stops, "EASE")
    fleck_mask = _map_range(n, l, fleck, 0.66, 0.88, 0.0, 0.32, smooth=True)
    base = _mix_rgba(n, l, fleck_mask, base, f_col)
    ao_fac = _map_range(n, l, ao.outputs["AO"], 0.28, 0.94, 0.48 if RESTORED else 0.58, 0.0, smooth=True)
    base = _mix_rgba(n, l, ao_fac, base, crevice)
    l.new(base, p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.0)
    _set_input(p, "IOR", 1.61)
    _set_input(p, "Specular IOR Level", 0.58)
    _set_input(p, "Subsurface Weight", sss_w)
    _set_input(p, "Subsurface Scale", 0.010)
    _set_input(p, "Subsurface Radius", (0.55, 0.95, 0.50))
    _set_input(p, "Coat Weight", coat_w)
    _set_input(p, "Coat Roughness", 0.10 if RESTORED else 0.16)
    l.new(_map_range(n, l, vein, 0.20, 0.80, r_lo, r_hi), p.inputs["Roughness"])
    micro = _noise(n, l, tc.outputs["Object"], 340.0, 2.5, 0.58)
    norm = _bump(n, l, cloud, 0.025 if RESTORED else 0.036, 0.00022)
    norm = _bump(n, l, micro, 0.018 if RESTORED else 0.030, 0.00010, norm)
    l.new(norm, p.inputs["Normal"])
    return mat


def _build_steel_material():
    """Silky forged Chinese pattern steel (`百炼花纹钢`) — whisper-subtle watered sheen."""
    name = "百炼花纹钢 · 寒锋" if RESTORED else "百炼花纹钢 · 传世"
    vp = (0.62, 0.65, 0.70) if RESTORED else (0.43, 0.45, 0.48)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")

    # Whisper-subtle tight folded-steel watered-silk ripples (never blotchy camo!).
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.5, 1.0, 14.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    wave = n.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "DIAGONAL"
    wave.wave_profile = "SIN"
    wave.inputs["Scale"].default_value = 26.0
    wave.inputs["Distortion"].default_value = 4.6
    wave.inputs["Detail"].default_value = 4.5
    wave.inputs["Detail Scale"].default_value = 2.0
    l.new(mp.outputs["Vector"], wave.inputs["Vector"])

    # Fine lengthwise whetstone polish sheen.
    pm = n.new("ShaderNodeMapping")
    pm.inputs["Scale"].default_value = (0.6, 12.0, 90.0)
    l.new(tc.outputs["Object"], pm.inputs["Vector"])
    polish = _noise(n, l, pm.outputs["Vector"], 20.0, 2.5, 0.50)
    age = _noise(n, l, tc.outputs["Object"], 18.0, 3.5, 0.58)

    if RESTORED:
        stops = [
            (0.18, (0.56, 0.59, 0.64)),
            (0.50, (0.63, 0.66, 0.71)),
            (0.84, (0.70, 0.73, 0.78)),
        ]
        r_lo, r_hi = 0.08, 0.14
        b_pol, b_wave = 0.012, 0.006
    else:
        stops = [
            (0.18, (0.35, 0.365, 0.385)),
            (0.50, (0.41, 0.425, 0.445)),
            (0.84, (0.47, 0.485, 0.505)),
        ]
        r_lo, r_hi = 0.14, 0.24
        b_pol, b_wave = 0.020, 0.010

    steel_col = _ramp(n, l, wave.outputs["Fac"], stops, "EASE")
    if not RESTORED:
        veil = _ramp(n, l, age, [(0.25, (0.82, 0.80, 0.76)), (0.82, (1.0, 0.99, 0.97))])
        steel_col = _mix_rgba(n, l, 0.22, steel_col, veil, "MULTIPLY")
    l.new(steel_col, p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.97 if RESTORED else 0.95)
    _set_input(p, "Anisotropic", 0.52)
    _set_input(p, "Coat Weight", 0.16 if RESTORED else 0.08)
    _set_input(p, "Coat Roughness", 0.10)
    rough = _map_range(n, l, _mix_rgba(n, l, 0.58, wave.outputs["Fac"], polish), 0.18, 0.82, r_lo, r_hi)
    l.new(rough, p.inputs["Roughness"])
    norm = _bump(n, l, wave.outputs["Fac"], b_wave, 0.00008)
    norm = _bump(n, l, polish, b_pol, 0.00007, norm)
    l.new(norm, p.inputs["Normal"])
    return mat


def _build_blued_ground_material():
    """Subtle darkened blued-steel / aged-gunmetal inlay ground inside the forte cartouche."""
    name = "开光发蓝钢底" if RESTORED else "开光暗钢地"
    vp = (0.052, 0.062, 0.088) if RESTORED else (0.048, 0.050, 0.058)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 160.0, 3.2, 0.62)
    c1 = (0.032, 0.042, 0.068) if RESTORED else (0.032, 0.033, 0.039)
    c2 = (0.072, 0.086, 0.122) if RESTORED else (0.068, 0.068, 0.076)
    l.new(_mix_rgba(n, l, gr, c1, c2), p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.86 if RESTORED else 0.78)
    l.new(_map_range(n, l, gr, 0.2, 0.8, 0.28 if RESTORED else 0.36, 0.42 if RESTORED else 0.50), p.inputs["Roughness"])
    l.new(_bump(n, l, gr, 0.05, 0.00014), p.inputs["Normal"])
    return mat


def _build_iron_material():
    name = "熟铁鋄底 · 乌铁" if RESTORED else "熟铁鋄底 · 古锈"
    vp = (0.045, 0.047, 0.054) if RESTORED else (0.068, 0.056, 0.047)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    big = _noise(n, l, tc.outputs["Object"], 42.0, 4.0, 0.64)
    fine = _noise(n, l, tc.outputs["Object"], 280.0, 3.6, 0.70)
    combo = _mix_rgba(n, l, 0.44, big, fine)
    if RESTORED:
        stops = [
            (0.18, (0.022, 0.025, 0.034)),
            (0.55, (0.042, 0.046, 0.056)),
            (0.88, (0.072, 0.075, 0.084)),
        ]
        r_lo, r_hi = 0.26, 0.40
        met = 0.91
    else:
        stops = [
            (0.18, (0.028, 0.022, 0.019)),
            (0.50, (0.058, 0.046, 0.038)),
            (0.76, (0.095, 0.070, 0.052)),
            (0.92, (0.130, 0.098, 0.072)),
        ]
        r_lo, r_hi = 0.36, 0.56
        met = 0.82
    l.new(_ramp(n, l, combo, stops, "EASE"), p.inputs["Base Color"])
    _set_input(p, "Metallic", met)
    l.new(_map_range(n, l, combo, 0.20, 0.80, r_lo, r_hi), p.inputs["Roughness"])
    norm = _bump(n, l, big, 0.08 if RESTORED else 0.14, 0.00040)
    norm = _bump(n, l, fine, 0.07 if RESTORED else 0.12, 0.00016, norm)
    l.new(norm, p.inputs["Normal"])
    return mat


def _build_gilt_material(richer: bool = False):
    tag = "错金" if richer else "鋄金"
    name = f"{tag} · {'新造赤金' if RESTORED else '古朴老金'}"
    vp = (0.88, 0.62, 0.21) if RESTORED else (0.76, 0.53, 0.18)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.007
    patina = _noise(n, l, tc.outputs["Object"], 62.0, 4.0, 0.64)
    micro = _noise(n, l, tc.outputs["Object"], 360.0, 2.8, 0.58)
    if RESTORED:
        g_stops = [
            (0.20, (0.76, 0.52, 0.16)),
            (0.55, (0.90, 0.65, 0.23)),
            (0.88, (0.98, 0.76, 0.31)),
        ]
        crevice = (0.28, 0.18, 0.055)
        r_lo, r_hi = 0.13, 0.23
        ao_mix = 0.38 if not richer else 0.20
    else:
        g_stops = [
            (0.18, (0.56, 0.38, 0.125)),
            (0.52, (0.76, 0.53, 0.185)),
            (0.86, (0.88, 0.65, 0.245)),
        ]
        crevice = (0.14, 0.095, 0.044)
        r_lo, r_hi = 0.19, 0.34
        ao_mix = 0.54 if not richer else 0.26
    gold_col = _ramp(n, l, patina, g_stops, "EASE")
    ao_fac = _map_range(n, l, ao.outputs["AO"], 0.18, 0.90, ao_mix, 0.0, smooth=True)
    l.new(_mix_rgba(n, l, ao_fac, gold_col, crevice), p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.98 if RESTORED else 0.94)
    l.new(_map_range(n, l, _mix_rgba(n, l, 0.4, patina, micro), 0.2, 0.8, r_lo, r_hi), p.inputs["Roughness"])
    norm = _bump(n, l, patina, 0.038 if RESTORED else 0.068, 0.00022)
    norm = _bump(n, l, micro, 0.030 if RESTORED else 0.055, 0.00010, norm)
    l.new(norm, p.inputs["Normal"])
    return mat


def _build_silver_material():
    name = "错银 · 新亮" if RESTORED else "错银 · 温亮"
    vp = (0.92, 0.92, 0.90) if RESTORED else (0.84, 0.83, 0.79)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 180.0, 3.0, 0.55)
    c1 = (0.84, 0.84, 0.83) if RESTORED else (0.68, 0.67, 0.63)
    c2 = (0.97, 0.97, 0.95) if RESTORED else (0.88, 0.87, 0.83)
    l.new(_mix_rgba(n, l, gr, c1, c2), p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.98 if RESTORED else 0.95)
    l.new(_map_range(n, l, gr, 0.2, 0.8, 0.12 if RESTORED else 0.18, 0.21 if RESTORED else 0.30), p.inputs["Roughness"])
    l.new(_bump(n, l, gr, 0.028, 0.00010), p.inputs["Normal"])
    return mat


def _build_copper_material():
    name = "错红铜 · 新琢" if RESTORED else "错红铜 · 熟氧化"
    vp = (0.82, 0.39, 0.21) if RESTORED else (0.66, 0.31, 0.165)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 170.0, 3.0, 0.60)
    c1 = (0.70, 0.30, 0.145) if RESTORED else (0.46, 0.21, 0.11)
    c2 = (0.90, 0.46, 0.26) if RESTORED else (0.72, 0.35, 0.19)
    l.new(_mix_rgba(n, l, gr, c1, c2), p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.97 if RESTORED else 0.93)
    l.new(_map_range(n, l, gr, 0.2, 0.8, 0.16 if RESTORED else 0.24, 0.26 if RESTORED else 0.36), p.inputs["Roughness"])
    l.new(_bump(n, l, gr, 0.032, 0.00012), p.inputs["Normal"])
    return mat


def _build_peach_bark_material():
    """Organic hand-laid herringbone golden-peach-bark (`金桃皮`) scabbard cover."""
    name = "金桃皮鞘 · 新制人字纹" if RESTORED else "金桃皮鞘 · 传世包浆"
    vp = (0.45, 0.24, 0.085) if RESTORED else (0.30, 0.155, 0.056)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["UV"], sep.inputs["Vector"])

    def math_op(op_name: str, a, b=None):
        m = n.new("ShaderNodeMath")
        m.operation = op_name
        if isinstance(a, (int, float)):
            m.inputs[0].default_value = a
        else:
            l.new(a, m.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                m.inputs[1].default_value = b
            else:
                l.new(b, m.inputs[1])
        return m.outputs["Value"]

    # Subtle organic warp so bark strips look hand-laid from real tree bark, never CAD tiles!
    warp_n = _noise(n, l, tc.outputs["Object"], 28.0, 3.0, 0.55)
    u_warp = math_op("ADD", sep.outputs["X"], math_op("MULTIPLY", math_op("SUBTRACT", warp_n, 0.5), 0.0032))
    v_warp = math_op("ADD", sep.outputs["Y"], math_op("MULTIPLY", math_op("SUBTRACT", warp_n, 0.5), 0.0045))

    # Finer imperial weaving density: 76 strips along length, 8 chevron columns around girth.
    u_scaled = math_op("MULTIPLY", u_warp, 76.0)
    v_cols = math_op("MULTIPLY", v_warp, 8.0)
    v_col_id = math_op("FLOOR", v_cols)
    v_local = math_op("FRACT", v_cols)
    parity = math_op("MODULO", v_col_id, 2.0)
    sign = math_op("SUBTRACT", math_op("MULTIPLY", parity, 2.0), 1.0)
    diag = math_op("ADD", u_scaled, math_op("MULTIPLY", sign, math_op("MULTIPLY", v_local, 1.15)))

    strip_id = math_op("FLOOR", diag)
    strip_phase = math_op("FRACT", diag)
    # Narrow, soft-beveled mahogany overlap seam (NO harsh black marker lines!).
    dist_strip = math_op("ABSOLUTE", math_op("SUBTRACT", strip_phase, 0.5))
    seam_strip = _map_range(n, l, dist_strip, 0.455, 0.500, 1.0, 0.0, smooth=True)
    dist_col = math_op("ABSOLUTE", math_op("SUBTRACT", v_local, 0.5))
    seam_col = _map_range(n, l, dist_col, 0.468, 0.500, 1.0, 0.0, smooth=True)
    strip_body = math_op("MULTIPLY", seam_strip, seam_col)

    # Rich per-strip amber-gold vs deep-russet natural bark variation.
    comb = n.new("ShaderNodeCombineXYZ")
    l.new(strip_id, comb.inputs["X"])
    l.new(v_col_id, comb.inputs["Y"])
    l.new(math_op("MULTIPLY", strip_id, 0.43), comb.inputs["Z"])
    strip_tone = _noise(n, l, comb.outputs["Vector"], 4.3, 1.5, 0.5)

    # Fine silky diagonal bark grain running along every strip.
    fiber_vec = n.new("ShaderNodeCombineXYZ")
    l.new(math_op("MULTIPLY", diag, 5.2), fiber_vec.inputs["X"])
    l.new(math_op("MULTIPLY", v_local, 2.4), fiber_vec.inputs["Y"])
    fiber = _noise(n, l, fiber_vec.outputs["Vector"], 10.5, 5.0, 0.68, dist=0.55)

    # Authentic golden peach-bark horizontal lenticel dashes.
    lent_vec = n.new("ShaderNodeCombineXYZ")
    l.new(math_op("MULTIPLY", diag, 2.8), lent_vec.inputs["X"])
    l.new(math_op("MULTIPLY", v_local, 22.0), lent_vec.inputs["Y"])
    lent = _noise(n, l, lent_vec.outputs["Vector"], 4.8, 2.5, 0.55)
    lent_mask = _map_range(n, l, lent, 0.68, 0.79, 0.0, 0.58, smooth=True)

    patina = _noise(n, l, tc.outputs["Object"], 18.0, 4.0, 0.62)

    if RESTORED:
        stops = [
            (0.16, (0.20, 0.088, 0.022)),
            (0.42, (0.40, 0.210, 0.060)),
            (0.68, (0.60, 0.365, 0.118)),
            (0.89, (0.76, 0.505, 0.175)),
        ]
        seam_col_rgb = (0.125, 0.052, 0.016)
        lent_col = (0.86, 0.61, 0.24)
        r_lo, r_hi = 0.22, 0.36
        coat_w, coat_r = 0.44, 0.18
    else:
        stops = [
            (0.15, (0.110, 0.044, 0.015)),
            (0.42, (0.255, 0.125, 0.040)),
            (0.68, (0.405, 0.222, 0.074)),
            (0.88, (0.545, 0.330, 0.115)),
        ]
        seam_col_rgb = (0.072, 0.030, 0.011)
        lent_col = (0.64, 0.42, 0.16)
        r_lo, r_hi = 0.29, 0.46
        coat_w, coat_r = 0.30, 0.25

    tone = _mix_rgba(n, l, 0.46, fiber, strip_tone)
    bark_col = _ramp(n, l, tone, stops, "EASE")
    bark_col = _mix_rgba(n, l, lent_mask, bark_col, lent_col)
    if not RESTORED:
        age_tint = _ramp(n, l, patina, [(0.18, (0.72, 0.65, 0.56)), (0.82, (1.0, 0.96, 0.90))])
        bark_col = _mix_rgba(n, l, 0.36, bark_col, age_tint, "MULTIPLY")
    # Blend softly into warm mahogany seams (0.76 strength so seams never look like black ink!).
    seam_blend = math_op("ADD", 0.22, math_op("MULTIPLY", strip_body, 0.78))
    bark_col = _mix_rgba(n, l, seam_blend, seam_col_rgb, bark_col)
    l.new(bark_col, p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.05)
    _set_input(p, "Specular IOR Level", 0.56)
    _set_input(p, "Coat Weight", coat_w)
    _set_input(p, "Coat Roughness", coat_r)
    rough = _map_range(n, l, _mix_rgba(n, l, 0.38, fiber, patina), 0.18, 0.82, r_lo, r_hi)
    l.new(rough, p.inputs["Roughness"])

    crown = math_op("MULTIPLY", strip_body, math_op("ADD", 0.58, math_op("MULTIPLY", fiber, 0.42)))
    norm = _bump(n, l, crown, 0.20 if RESTORED else 0.26, 0.00042)
    norm = _bump(n, l, fiber, 0.10 if RESTORED else 0.14, 0.00016, norm)
    l.new(norm, p.inputs["Normal"])
    return mat


def _build_silk_material():
    name = "明黄丝绦 · 御用新织" if RESTORED else "明黄丝绦 · 古雅"
    vp = (0.78, 0.54, 0.075) if RESTORED else (0.59, 0.40, 0.068)
    mat, n, l, p = _new_material(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    w1 = n.new("ShaderNodeTexWave")
    w1.wave_type = "BANDS"
    w1.bands_direction = "DIAGONAL"
    w1.inputs["Scale"].default_value = 140.0
    w1.inputs["Distortion"].default_value = 1.6
    l.new(tc.outputs["Object"], w1.inputs["Vector"])
    w2 = n.new("ShaderNodeTexWave")
    w2.wave_type = "BANDS"
    w2.bands_direction = "Z"
    w2.inputs["Scale"].default_value = 210.0
    w2.inputs["Distortion"].default_value = 1.1
    l.new(tc.outputs["Object"], w2.inputs["Vector"])
    weave = _mix_rgba(n, l, 0.48, w1.outputs["Fac"], w2.outputs["Fac"])
    if RESTORED:
        stops = [(0.15, (0.56, 0.35, 0.038)), (0.55, (0.80, 0.55, 0.075)), (0.88, (0.92, 0.68, 0.130))]
    else:
        stops = [(0.15, (0.36, 0.22, 0.034)), (0.55, (0.57, 0.39, 0.066)), (0.88, (0.70, 0.49, 0.105))]
    l.new(_ramp(n, l, weave, stops, "EASE"), p.inputs["Base Color"])
    _set_input(p, "Metallic", 0.0)
    _set_input(p, "Roughness", 0.44 if RESTORED else 0.54)
    _set_input(p, "Sheen Weight", 0.78)
    _set_input(p, "Sheen Roughness", 0.28)
    _set_input(p, "Sheen Tint", (1.0, 0.90, 0.55, 1.0))
    l.new(_bump(n, l, weave, 0.14, 0.00022), p.inputs["Normal"])
    return mat


def _build_coral_material():
    mat, n, l, p = _new_material("红珊瑚结珠", (0.58, 0.095, 0.06) if RESTORED else (0.46, 0.088, 0.056))
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 160.0, 3.0, 0.55)
    c1 = (0.45, 0.060, 0.036) if RESTORED else (0.33, 0.054, 0.035)
    c2 = (0.70, 0.138, 0.078) if RESTORED else (0.54, 0.118, 0.072)
    l.new(_mix_rgba(n, l, gr, c1, c2), p.inputs["Base Color"])
    _set_input(p, "Roughness", 0.17 if RESTORED else 0.25)
    _set_input(p, "Subsurface Weight", 0.24)
    _set_input(p, "Subsurface Scale", 0.004)
    _set_input(p, "Coat Weight", 0.38)
    l.new(_bump(n, l, gr, 0.028, 0.00011), p.inputs["Normal"])
    return mat


def _build_turquoise_material():
    mat, n, l, p = _new_material("绿松石隔珠", (0.09, 0.43, 0.40) if RESTORED else (0.08, 0.35, 0.32))
    tc = n.new("ShaderNodeTexCoord")
    vein = _noise(n, l, tc.outputs["Object"], 190.0, 4.5, 0.72, dist=1.2)
    stops = (
        [(0.18, (0.05, 0.04, 0.03)), (0.31, (0.075, 0.40, 0.38)), (0.85, (0.145, 0.54, 0.49))]
        if RESTORED
        else [(0.22, (0.04, 0.035, 0.028)), (0.35, (0.068, 0.32, 0.30)), (0.86, (0.125, 0.44, 0.39))]
    )
    l.new(_ramp(n, l, vein, stops, "EASE"), p.inputs["Base Color"])
    _set_input(p, "Roughness", 0.20 if RESTORED else 0.29)
    _set_input(p, "Coat Weight", 0.24)
    l.new(_bump(n, l, vein, 0.055, 0.00015), p.inputs["Normal"])
    return mat


def _build_inner_wood_material():
    mat, n, l, p = _new_material("鞘胎内壁 · 暗漆木", (0.022, 0.015, 0.011))
    _set_input(p, "Base Color", (0.018, 0.012, 0.008, 1.0))
    _set_input(p, "Roughness", 0.50)
    return mat


MAT_JADE = _build_jade_material()
MAT_STEEL = _build_steel_material()
MAT_BLUED = _build_blued_ground_material()
MAT_IRON = _build_iron_material()
MAT_GILT = _build_gilt_material(richer=False)
MAT_GOLD_INLAY = _build_gilt_material(richer=True)
MAT_SILVER = _build_silver_material()
MAT_COPPER = _build_copper_material()
MAT_BARK = _build_peach_bark_material()
MAT_SILK = _build_silk_material()
MAT_CORAL = _build_coral_material()
MAT_TURQ = _build_turquoise_material()
MAT_WOOD_INNER = _build_inner_wood_material()


# ---------------------------------------------------------------------------
# Geometry Helpers
# ---------------------------------------------------------------------------
def _attach(obj):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    col.objects.link(obj)
    obj.parent = root
    return obj


def make_mesh(name: str, verts, faces, mat, smooth: bool = True, uvs=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    if uvs is not None:
        layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                layer.data[li].uv = uvs[mesh.loops[li].vertex_index]
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    return _attach(ob)


def make_curve_tube(
    name: str,
    points,
    mat,
    radius: float = 0.0005,
    closed: bool = False,
    bevel_res: int = 4,
    radii=None,
    smooth_u: int = 4,
    poly_mode: bool = False,
):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = smooth_u
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    sp_type = "POLY" if poly_mode or len(points) < 4 else "NURBS"
    sp = cu.splines.new(sp_type)
    sp.points.add(len(points) - 1)
    for i, (pt, q) in enumerate(zip(points, sp.points)):
        q.co = (pt[0], pt[1], pt[2], 1.0)
        if radii is not None:
            q.radius = radii[i]
    sp.use_cyclic_u = closed
    if sp.type == "NURBS":
        sp.use_endpoint_u = not closed
        sp.order_u = min(4, len(points))
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    return _attach(ob)


def make_ellipsoid(name: str, loc, scale, mat, rot=(0.0, 0.0, 0.0), segs: int = 28, rings: int = 16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _attach(ob)


def sweep_variable_oval(name: str, controls, mat, n: int = 24, flatten: float = 1.0, ridge: float = 0.0, steps: int = 6):
    """Sweep a sculpted elliptical (optionally dorsal-ridged/scaled) solid along (x, y, z, r)."""
    pts = [Vector(c[:3]) for c in controls]
    rads = [float(c[3]) for c in controls]
    samples = []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
        r0, r1, r2, r3 = rads[max(0, i - 1)], rads[i], rads[i + 1], rads[min(len(rads) - 1, i + 2)]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            pos = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            rad = 0.5 * ((2 * r1) + (-r0 + r2) * t + (2 * r0 - 5 * r1 + 4 * r2 - r3) * t2 + (-r0 + 3 * r1 - 3 * r2 + r3) * t3)
            samples.append((pos, max(0.00018, rad)))
    samples.append((pts[-1], max(0.00018, rads[-1])))

    verts, faces = [], []
    ax = Vector((1.0, 0.0, 0.0))
    for i, (ctr, rad) in enumerate(samples):
        tang = samples[min(i + 1, len(samples) - 1)][0] - samples[max(i - 1, 0)][0]
        if tang.length < 1e-8:
            tang = Vector((0.0, 1.0, 0.0))
        tang.normalize()
        ref = ax if abs(tang.dot(ax)) < 0.985 else Vector((0.0, 0.0, 1.0))
        ax = (ref - tang * ref.dot(tang)).normalized()
        ay = tang.cross(ax).normalized()
        for j in range(n):
            a = 2.0 * pi * j / n
            fin = ridge * (max(0.0, sin(a)) ** 5) * (0.60 + 0.40 * sin(i * 1.15)) if ridge > 0 else 0.0
            verts.append(tuple(ctr + rad * (ax * cos(a) * flatten + ay * (sin(a) + fin))))
    for i in range(len(samples) - 1):
        for j in range(n):
            k = (j + 1) % n
            faces.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range((len(samples) - 1) * n, len(samples) * n)))
    return make_mesh(name, verts, faces, mat, smooth=True)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def catmull_scalar(vals, u: float) -> float:
    u = max(0.0, min(1.0, u))
    seg = u * (len(vals) - 1)
    i = min(len(vals) - 2, int(seg))
    t = seg - i
    a, b, c, d = (vals[max(0, i - 1)], vals[i], vals[i + 1], vals[min(len(vals) - 1, i + 2)])
    return 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t**3)


def spiral_2d(cx: float, cy: float, rx: float, ry: float, turns: float = 1.08, phase: float = 0.0, n: int = 20):
    return [
        (
            cx + rx * (1.0 - 0.80 * k / (n - 1)) * cos(phase + turns * 2.0 * pi * k / (n - 1)),
            cy + ry * (1.0 - 0.80 * k / (n - 1)) * sin(phase + turns * 2.0 * pi * k / (n - 1)),
        )
        for k in range(n)
    ]


# ---------------------------------------------------------------------------
# Master Saber & Scabbard Centerlines (total length ≈ 0.94 m, hilt = 0.125 m)
# ---------------------------------------------------------------------------
BLADE_LEN = 0.798
SCABBARD_DZ = -0.118
SCABBARD_DX = -0.002


def blade_xy(u: float) -> tuple[float, float]:
    x = BLADE_LEN * u
    z = -0.004 * sin(pi * min(1.0, u * 1.45)) * (1.0 - u) + 0.068 * (u**2.15)
    return x, z


def blade_frame(u: float) -> tuple[Vector, Vector, Vector]:
    eps = 1e-4
    x0, z0 = blade_xy(max(0.0, u - eps))
    x1, z1 = blade_xy(min(1.0, u + eps))
    t = Vector((x1 - x0, 0.0, z1 - z0)).normalized()
    n_up = Vector((-t.z, 0.0, t.x)).normalized()
    x, z = blade_xy(u)
    return Vector((x, 0.0, z)), t, n_up


def blade_width(u: float) -> float:
    w_keys = [0.0170, 0.0164, 0.0156, 0.0153, 0.0157, 0.0164, 0.0160, 0.0144, 0.0110, 0.0062, 0.0010]
    return catmull_scalar(w_keys, u)


def blade_tip_offset(u: float) -> float:
    if u < 0.80:
        return 0.0
    return 0.0105 * (((u - 0.80) / 0.20) ** 1.85)


def blade_half_thick(u: float) -> float:
    t_keys = [0.00385, 0.00345, 0.00310, 0.00280, 0.00255, 0.00232, 0.00208, 0.00178, 0.00142, 0.00105, 0.00055]
    return catmull_scalar(t_keys, u)


def blade_section_y(u: float, s: float) -> float:
    ht = blade_half_thick(u)
    if s >= 0.82:
        t = (s - 0.82) / 0.18
        base = ht * (1.0 - 0.12 * t * t)
    elif s >= 0.12:
        base = ht * (0.94 + 0.06 * (s - 0.12) / 0.70)
    else:
        t = max(0.0, (s + 1.0) / 1.12)
        edge_min = min(0.00028, ht * 0.42)
        base = edge_min + (ht * 0.94 - edge_min) * (t**0.92)
    fade_u = smoothstep(0.325, 0.365, u) * (1.0 - smoothstep(0.79, 0.845, u))
    if fade_u > 0.001:
        d1 = max(0.0, 1.0 - ((s - 0.69) / 0.095) ** 2)
        d2 = max(0.0, 1.0 - ((s - 0.40) / 0.145) ** 2)
        groove = (0.34 * (d1**1.4) + 0.44 * (d2**1.35)) * fade_u
        base = max(0.00042, base * (1.0 - groove))
    return base


def blade_surface_pt(u: float, s: float, side: int, offset: float = 0.0) -> Vector:
    c, _, n_up = blade_frame(u)
    w = blade_width(u)
    y = side * (blade_section_y(u, s) + offset)
    return c + n_up * (blade_tip_offset(u) + s * w) + Vector((0.0, y, 0.0))


# ---------------------------------------------------------------------------
# Conformal Ornament Engine (dense Qing `铁鋄金` arabesques, lotus, key-fret & scrolls)
# ---------------------------------------------------------------------------
def _batch_wire_mesh(name: str, paths_3d, mat, radius: float = 0.00038):
    """Merge many 3D decorative ribbons into a single clean curve object (fast & sleek)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 3
    cu.bevel_depth = radius
    cu.bevel_resolution = 2
    cu.use_fill_caps = True
    for pts, closed in paths_3d:
        if len(pts) < 2:
            continue
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for pt, q in zip(pts, sp.points):
            q.co = (pt[0], pt[1], pt[2], 1.0)
        sp.use_cyclic_u = closed
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name, cu)
    return _attach(ob)


def _populate_qing_frieze(mapper, u0: float, u1: float, s_lo: float, s_hi: float, n_units: int, key_fret: bool = True):
    """Generate rich interconnected Qing court lotus-arabesque & key-fret paths in (u, s) space."""
    paths = []
    # Top & bottom horizontal gilt border rails.
    for sb in (s_lo, s_hi):
        paths.append(([mapper(u0 + (u1 - u0) * k / 24.0, sb) for k in range(25)], False))

    if key_fret:
        # Interlocking rectangular key-fret (`回纹`) frieze band near both borders.
        band_h = (s_hi - s_lo) * 0.14
        n_kf = max(4, int(n_units * 3))
        du = (u1 - u0) / n_kf
        for s_base, sign in ((s_lo + band_h * 0.25, 1.0), (s_hi - band_h * 0.25, -1.0)):
            for i in range(n_kf):
                ua = u0 + i * du + du * 0.12
                ub = u0 + (i + 1) * du - du * 0.12
                um = 0.5 * (ua + ub)
                sa = s_base
                sb = s_base + sign * band_h * 0.85
                sm = 0.5 * (sa + sb)
                kf = [
                    (ua, sa), (ua, sb), (ub, sb), (ub, sa),
                    (ua + du * 0.24, sa), (ua + du * 0.24, sm), (um + du * 0.12, sm),
                ]
                paths.append(([mapper(u, s) for u, s in kf], False))
        s_mid_lo, s_mid_hi = s_lo + band_h * 1.45, s_hi - band_h * 1.45
    else:
        s_mid_lo, s_mid_hi = s_lo + (s_hi - s_lo) * 0.12, s_hi - (s_hi - s_lo) * 0.12

    # Central undulating vine stem (`缠枝莲`) + CONNECTED lotus blossoms & branching leaf scrolls!
    s_center = 0.5 * (s_mid_lo + s_mid_hi)
    s_amp = 0.42 * (s_mid_hi - s_mid_lo)
    du = (u1 - u0) / n_units
    vine_pts = []
    for k in range(n_units * 16 + 1):
        t = k / (n_units * 16.0)
        uu = u0 + (u1 - u0) * t
        ss = s_center + s_amp * 0.56 * sin(n_units * pi * t)
        vine_pts.append(mapper(uu, ss))
    paths.append((vine_pts, False))

    for i in range(n_units):
        t_c = (i + 0.5) / n_units
        uc = u0 + (u1 - u0) * t_c
        fl_s = s_center + s_amp * 0.56 * sin(n_units * pi * t_c)
        r_fl_u = du * 0.21
        r_fl_s = (s_mid_hi - s_mid_lo) * 0.24
        # Sculpted double-ring lotus core.
        paths.append(([mapper(uc + r_fl_u * 0.30 * cos(2 * pi * k / 12), fl_s + r_fl_s * 0.34 * sin(2 * pi * k / 12)) for k in range(12)], True))
        # 8 overlapping rounded teardrop lotus petals.
        for p_idx in range(8):
            ang = 2.0 * pi * p_idx / 8.0 + 0.12
            ca, sa = cos(ang), sin(ang)
            na, nb = -sa, ca
            p_pts = [
                (uc + r_fl_u * 0.30 * ca, fl_s + r_fl_s * 0.34 * sa),
                (uc + r_fl_u * 0.72 * ca + r_fl_u * 0.24 * na, fl_s + r_fl_s * 0.72 * sa + r_fl_s * 0.24 * nb),
                (uc + r_fl_u * 1.12 * ca, fl_s + r_fl_s * 1.12 * sa),
                (uc + r_fl_u * 0.72 * ca - r_fl_u * 0.24 * na, fl_s + r_fl_s * 0.72 * sa - r_fl_s * 0.24 * nb),
                (uc + r_fl_u * 0.30 * ca, fl_s + r_fl_s * 0.34 * sa),
            ]
            paths.append(([mapper(u, s) for u, s in p_pts], True))
        # Connected branching ruyi tendrils springing directly off the main vine!
        for lr in (-1.0, 1.0):
            tb = 1.0 if ((i % 2 == 0) == (lr > 0)) else -1.0
            t_root = max(0.02, min(0.98, t_c + lr * 0.28 / n_units))
            u_root = u0 + (u1 - u0) * t_root
            s_root = s_center + s_amp * 0.56 * sin(n_units * pi * t_root)
            u_tip = u_root + lr * du * 0.17
            s_tip = s_center + tb * (s_mid_hi - s_mid_lo) * 0.32
            # Flowing curved stem into tight inward curl.
            stem = [
                (u_root, s_root),
                (0.55 * u_root + 0.45 * u_tip, s_root + tb * (s_mid_hi - s_mid_lo) * 0.14),
                (u_tip, s_tip),
                (u_tip - lr * du * 0.08, s_tip + tb * (s_mid_hi - s_mid_lo) * 0.07),
                (u_tip - lr * du * 0.11, s_tip - tb * (s_mid_hi - s_mid_lo) * 0.03),
                (u_tip - lr * du * 0.05, s_tip - tb * (s_mid_hi - s_mid_lo) * 0.07),
            ]
            paths.append(([mapper(u, s) for u, s in stem], False))
            # Secondary leaf bud sprouting opposite side.
            s_bud = s_root - tb * (s_mid_hi - s_mid_lo) * 0.20
            bud = [
                (u_root, s_root),
                (u_root + lr * du * 0.07, s_root - tb * (s_mid_hi - s_mid_lo) * 0.14),
                (u_root + lr * du * 0.12, s_bud),
            ]
            paths.append(([mapper(u, s) for u, s in bud], False))
    return paths


# ---------------------------------------------------------------------------
# 1. Steel Blade (`百炼花纹钢刀身`) with Double Fuller & Swept Tip
# ---------------------------------------------------------------------------
def build_blade():
    nu = 196
    s_samples = [
        1.0, 0.96, 0.88, 0.82, 0.78, 0.74, 0.69, 0.64, 0.59, 0.54,
        0.48, 0.40, 0.32, 0.25, 0.18, 0.12, 0.0, -0.18, -0.40, -0.64, -0.84, -0.95, -1.0,
    ]
    ring_spec = [(s, -1) for s in s_samples] + [(s, 1) for s in reversed(s_samples[1:-1])]
    n_ring = len(ring_spec)
    verts, faces = [], []
    for i in range(nu + 1):
        u = i / nu
        for s, side in ring_spec:
            verts.append(tuple(blade_surface_pt(u, s, side)))
    for i in range(nu):
        for j in range(n_ring):
            k = (j + 1) % n_ring
            faces.append((i * n_ring + j, (i + 1) * n_ring + j, (i + 1) * n_ring + k, i * n_ring + k))
    faces.append(tuple(reversed(range(n_ring))))
    faces.append(tuple(range(nu * n_ring, (nu + 1) * n_ring)))
    return make_mesh("百炼花纹钢 · 刀身", verts, faces, MAT_STEEL, smooth=True)


# ---------------------------------------------------------------------------
# 2. Tunkou Collar (`铁鋄金吞口`) & Forte Inlay Cartouche + Calligraphy + Motifs
# ---------------------------------------------------------------------------
def build_tunkou():
    nu = 36
    u0, u1 = 0.006, 0.044
    n_ring = 44
    verts, faces = [], []
    for i in range(nu + 1):
        t = i / nu
        u = u0 + (u1 - u0) * t
        flare = 1.0 + 0.14 * ((1.0 - t) ** 1.5)
        for j in range(n_ring):
            ang = 2.0 * pi * j / n_ring
            sz, sy = sin(ang), cos(ang)
            u_sc = max(u0, u - (0.0055 * (1.0 - abs(sz)) * smoothstep(0.65, 1.0, t)))
            cs, _, n_s = blade_frame(u_sc)
            w, ht = blade_width(u_sc), blade_half_thick(u_sc)
            hz = (w * 1.08 + 0.0022) * flare * (abs(sz) ** 0.88) * (1 if sz >= 0 else -1)
            hy = (ht + 0.0025 + 0.0007 * (1.0 - sz * sz)) * flare * (abs(sy) ** 0.72) * (1 if sy >= 0 else -1)
            verts.append(tuple(cs + n_s * hz + Vector((0.0, hy, 0.0))))
    for i in range(nu):
        for j in range(n_ring):
            k = (j + 1) % n_ring
            faces.append((i * n_ring + j, (i + 1) * n_ring + j, (i + 1) * n_ring + k, i * n_ring + k))
    faces.append(tuple(reversed(range(n_ring))))
    faces.append(tuple(range(nu * n_ring, (nu + 1) * n_ring)))
    collar = make_mesh("铁鋄金 · 吞口", verts, faces, MAT_IRON, smooth=True)

    # Raised gilt rims and pearl beading.
    for t in (0.06, 0.88):
        pts = []
        for j in range(n_ring):
            ang = 2.0 * pi * j / n_ring
            sz, sy = sin(ang), cos(ang)
            u_loc = u0 + (u1 - u0) * t
            if t > 0.7:
                u_loc -= 0.0050 * (1.0 - abs(sz))
            cs, _, n_s = blade_frame(u_loc)
            w, ht = blade_width(u_loc), blade_half_thick(u_loc)
            flare = 1.0 + 0.14 * ((1.0 - t) ** 1.5)
            hz = (w * 1.08 + 0.00230) * flare * (abs(sz) ** 0.88) * (1 if sz >= 0 else -1)
            hy = (ht + 0.00260 + 0.0007 * (1.0 - sz * sz)) * flare * (abs(sy) ** 0.72) * (1 if sy >= 0 else -1)
            pts.append(tuple(cs + n_s * hz + Vector((0.0, hy, 0.0))))
        make_curve_tube("吞口 · 鋄金边线", pts, MAT_GILT, radius=0.00062 if t < 0.2 else 0.00050, closed=True)

    # Rich interconnected gilt lotus-arabesque relief on both collar faces!
    all_paths = []
    for side in (-1, 1):
        def _mp(uu, ss, sd=side):
            t_loc = (uu - u0) / (u1 - u0)
            flare = 1.0 + 0.14 * ((1.0 - max(0.0, min(1.0, t_loc))) ** 1.5)
            cs, _, n_s = blade_frame(uu)
            w, ht = blade_width(uu), blade_half_thick(uu)
            hz = (w * 1.08 + 0.0023) * flare * ss
            hy = (ht + 0.0029 + 0.0007 * (1.0 - ss * ss)) * flare * (1.0 - 0.10 * ss * ss)
            return tuple(cs + n_s * hz + Vector((0.0, sd * hy, 0.0)))
        all_paths.extend(_populate_qing_frieze(_mp, 0.011, 0.036, -0.70, 0.70, n_units=1, key_fret=False))
    _batch_wire_mesh("吞口 · 鋄金缠枝纹", all_paths, MAT_GILT, radius=0.00038)
    return collar


def _find_chinese_font() -> Path | None:
    windir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    for path in (
        windir / "SIMLI.TTF",
        windir / "STLITI.TTF",
        windir / "STKAITI.TTF",
        windir / "simkai.ttf",
        windir / "STSONG.TTF",
        windir / "simsun.ttc",
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc"),
    ):
        if path.is_file():
            return path
    return None


def _place_inlay_text(
    name: str,
    text: str,
    u_center: float,
    s_center: float,
    height_m: float,
    side: int,
    mat,
    font_data,
    space_char: float = 1.16,
    lift: float = 0.00026,
    depth: float = 0.00036,
):
    if font_data is None:
        return None
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.font = font_data
    cu.size = height_m
    cu.space_character = space_char
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 3
    cu.extrude = depth * 0.5
    cu.bevel_depth = 0.000045
    cu.bevel_resolution = 1
    ob = bpy.data.objects.new(name, cu)
    col.objects.link(ob)

    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.object
    ob.name = name

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.beautify_fill(bm, faces=list(bm.faces), edges=list(bm.edges))
    bm.to_mesh(ob.data)
    bm.free()

    for v in ob.data.vertices:
        lx, ly, lz = v.co.x, v.co.y, v.co.z
        u = max(0.048, min(0.95, u_center + (-side * lx) / BLADE_LEN))
        w = blade_width(u)
        s = max(-0.88, min(0.90, s_center + ly / w))
        v.co = blade_surface_pt(u, s, side, offset=lift + lz)
    ob.data.update()
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.use_smooth = False
    return _attach(ob)


def _wire_on_blade(name: str, uv_pts, side: int, mat, radius: float = 0.00036, closed: bool = False, lift: float = 0.00024):
    pts = [tuple(blade_surface_pt(u, s, side, offset=lift)) for u, s in uv_pts]
    return make_curve_tube(name, pts, mat, radius=radius, closed=closed, bevel_res=3, smooth_u=3)


def _blade_ribbon(name: str, spine_uv_widths, side: int, mat, lift: float = 0.00020, thickness: float = 0.00024):
    """Build a crisp filled conformal metallic inlay ribbon on the blade face."""
    # Interpolate smooth centerline & half-width in (u, s).
    dense = []
    n_in = len(spine_uv_widths)
    for i in range(n_in - 1):
        p0 = spine_uv_widths[max(0, i - 1)]
        p1 = spine_uv_widths[i]
        p2 = spine_uv_widths[i + 1]
        p3 = spine_uv_widths[min(n_in - 1, i + 2)]
        steps = 8
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            u = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            s = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            hw = 0.5 * ((2 * p1[2]) + (-p0[2] + p2[2]) * t + (2 * p0[2] - 5 * p1[2] + 4 * p2[2] - p3[2]) * t2 + (-p0[2] + 3 * p1[2] - 3 * p2[2] + p3[2]) * t3)
            dense.append((u, s, max(0.015, hw)))
    dense.append(spine_uv_widths[-1])

    verts, faces = [], []
    for i, (u, s, hw) in enumerate(dense):
        a = dense[max(0, i - 1)]
        b = dense[min(len(dense) - 1, i + 1)]
        # Convert tangent into isotropic metre space before finding perpendicular.
        du_m = (b[0] - a[0]) * BLADE_LEN
        ds_m = (b[1] - a[1]) * blade_width(u)
        ln = max(1e-7, hypot(du_m, ds_m))
        nx_m, ns_m = -ds_m / ln, du_m / ln
        nu_off = (nx_m * hw * 0.016) / BLADE_LEN
        ns_off = (ns_m * hw * 0.016) / blade_width(u)
        for sign_w in (-1.0, 1.0):
            verts.append(tuple(blade_surface_pt(u + sign_w * nu_off, s + sign_w * ns_off, side, offset=lift + thickness)))
        for sign_w in (1.0, -1.0):
            verts.append(tuple(blade_surface_pt(u + sign_w * nu_off * 1.12, s + sign_w * ns_off * 1.12, side, offset=lift - 0.00004)))
    for i in range(len(dense) - 1):
        b0, b1 = i * 4, (i + 1) * 4
        for j in range(4):
            nj = (j + 1) % 4
            faces.append((b0 + j, b1 + j, b1 + nj, b0 + nj))
    faces.append((3, 2, 1, 0))
    eb = (len(dense) - 1) * 4
    faces.append((eb, eb + 1, eb + 2, eb + 3))
    return make_mesh(name, verts, faces, mat, smooth=True)


def _blade_disc(name: str, u_c: float, s_c: float, ru: float, rs: float, side: int, mat, lift: float = 0.00022, thick: float = 0.00024, n: int = 20):
    verts, faces = [], []
    for z_off in (lift - 0.00004, lift + thick):
        for k in range(n):
            a = 2.0 * pi * k / n
            verts.append(tuple(blade_surface_pt(u_c + ru * cos(a), s_c + rs * sin(a), side, offset=z_off)))
    for k in range(n):
        nk = (k + 1) % n
        faces.append((k, nk, n + nk, n + k))
    faces.append(tuple(reversed(range(n))))
    faces.append(tuple(range(n, 2 * n)))
    return make_mesh(name, verts, faces, mat, smooth=True)


def _build_cartouche_ground(side: int):
    """Conformal darkened blued-steel inlay plaque inside the forte cartouche so gold/silver POP!"""
    ua, ub = 0.056, 0.194
    sa, sb = -0.58, 0.78
    ch_u, ch_s = 0.0072, 0.11
    nu, ns = 30, 14
    verts, faces = [], []
    for layer, off in ((0, 0.00003), (1, 0.00011)):
        for i in range(nu + 1):
            t_u = i / nu
            u = ua + (ub - ua) * t_u
            # Chamfer top/bottom smoothly at rounded corners.
            edge_dist = min(u - ua, ub - u)
            trim = max(0.0, 1.0 - edge_dist / ch_u) * ch_s
            for j in range(ns + 1):
                t_s = j / ns
                s = (sa + trim) + ((sb - trim) - (sa + trim)) * t_s
                verts.append(tuple(blade_surface_pt(u, s, side, offset=off)))
    blk = (nu + 1) * (ns + 1)

    def idx(ly, i, j):
        return ly * blk + i * (ns + 1) + j

    for i in range(nu):
        for j in range(ns):
            faces.append((idx(1, i, j), idx(1, i + 1, j), idx(1, i + 1, j + 1), idx(1, i, j + 1)))
    for i in range(nu):
        for j in (0, ns):
            faces.append((idx(0, i, j), idx(0, i + 1, j), idx(1, i + 1, j), idx(1, i, j)))
    for i in (0, nu):
        for j in range(ns):
            faces.append((idx(0, i, j), idx(1, i, j), idx(1, i, j + 1), idx(0, i, j + 1)))
    make_mesh("开光 · 发蓝暗钢地", verts, faces, MAT_BLUED, smooth=True)


def build_forte_inlays():
    font_path = _find_chinese_font()
    font_data = bpy.data.fonts.load(str(font_path), check_existing=True) if font_path else None

    for side in (-1, 1):
        _build_cartouche_ground(side)

        # Double gold/silver ruyi-cornered frame hugging the darkened cartouche.
        for inset, mat, rad in ((0.0, MAT_GOLD_INLAY, 0.00048), (0.0042, MAT_SILVER, 0.00028)):
            ua = 0.056 + inset
            ub = 0.194 - inset
            sa = -0.58 + inset * 14.0
            sb = 0.78 - inset * 14.0
            ch_u, ch_s = 0.0072, 0.11
            frame = [
                (ua + ch_u, sb), (ub - ch_u, sb), (ub, sb - ch_s), (ub, sa + ch_s),
                (ub - ch_u, sa), (ua + ch_u, sa), (ua, sa + ch_s), (ua, sb - ch_s),
            ]
            _wire_on_blade("铭文开光框", frame, side, mat, radius=rad, closed=True, lift=0.00025)

        _wire_on_blade("开光中分线", [(0.119, -0.56), (0.119, 0.76)], side, MAT_GOLD_INLAY, radius=0.00032, lift=0.00025)
        # Ornate lotus-tip spearhead bracket & copper cloud ear.
        _wire_on_blade(
            "开光莲头饰",
            [(0.194, 0.44), (0.205, 0.25), (0.217, 0.10), (0.205, -0.05), (0.194, -0.24)],
            side,
            MAT_GOLD_INLAY,
            radius=0.00042,
        )
        _blade_disc("开光莲头金珠", 0.205, 0.10, 0.0030, 0.12, side, MAT_GOLD_INLAY)
        _wire_on_blade(
            "开光云耳",
            [(0.056, 0.36), (0.048, 0.20), (0.051, 0.10), (0.048, 0.00), (0.056, -0.16)],
            side,
            MAT_COPPER,
            radius=0.00036,
        )

        if side == -1:
            _place_inlay_text("铭文 · 孔纯", "孔纯", 0.088, 0.10, 0.0138, side, MAT_GOLD_INLAY, font_data, space_char=1.18)
            _place_inlay_text("铭文 · 天字", "天字", 0.156, 0.36, 0.0086, side, MAT_SILVER, font_data, space_char=1.30)
            _place_inlay_text("铭文 · 三号", "三号", 0.156, -0.16, 0.0086, side, MAT_SILVER, font_data, space_char=1.30)
        else:
            _place_inlay_text("款识 · 乾隆", "乾隆", 0.156, 0.10, 0.0102, side, MAT_GOLD_INLAY, font_data, space_char=1.24)
            _place_inlay_text("款识 · 年制", "年制", 0.088, 0.10, 0.0102, side, MAT_GOLD_INLAY, font_data, space_char=1.24)

        # Rich three-metal traditional Qing wire-inlay medallion (`错金银铜丝云花鹿龙`, u = 0.214 .. 0.326).
        def _ruyi_cloud_loop(uc: float, sc: float, ru: float, rs: float, flip: float = 1.0):
            # Classical closed multi-lobed Chinese ruyi auspicious cloud outline.
            return [
                (uc - ru * 1.0, sc - rs * 0.18 * flip),
                (uc - ru * 0.72, sc + rs * 0.48 * flip),
                (uc - ru * 0.28, sc + rs * 0.62 * flip),
                (uc + ru * 0.05, sc + rs * 0.92 * flip),
                (uc + ru * 0.56, sc + rs * 0.70 * flip),
                (uc + ru * 0.88, sc + rs * 0.22 * flip),
                (uc + ru * 1.02, sc - rs * 0.24 * flip),
                (uc + ru * 0.48, sc - rs * 0.42 * flip),
                (uc - ru * 0.12, sc - rs * 0.30 * flip),
                (uc - ru * 0.65, sc - rs * 0.52 * flip),
            ]

        if side == -1:
            # Obverse: fine classical Qing gold-wire coiled dragon chasing flaming pearl amidst ruyi clouds!
            dr_upper = [
                (0.226, 0.44), (0.238, 0.58), (0.251, 0.40), (0.262, 0.12),
                (0.275, 0.20), (0.289, 0.52), (0.303, 0.42), (0.314, 0.16), (0.322, 0.26),
            ]
            dr_lower = [
                (0.227, 0.22), (0.239, 0.36), (0.250, 0.16), (0.262, -0.10),
                (0.277, -0.02), (0.288, 0.28), (0.301, 0.20), (0.312, 0.00), (0.322, 0.26),
            ]
            _wire_on_blade("刀身错金 · 飞龙上廓", dr_upper, side, MAT_GOLD_INLAY, radius=0.00034)
            _wire_on_blade("刀身错金 · 飞龙下廓", dr_lower, side, MAT_GOLD_INLAY, radius=0.00030)
            # Crisp chased dragon scale ticks & dorsal fins between the twin outlines.
            scale_paths = []
            for k in range(1, 8):
                t = k / 8.0
                pu = dr_upper[k][0]
                su, sl = dr_upper[k][1], dr_lower[k][1]
                scale_paths.append(([tuple(blade_surface_pt(pu, sl, side, 0.00024)), tuple(blade_surface_pt(pu + 0.002, su + 0.08, side, 0.00024))], False))
            _batch_wire_mesh("刀身错金 · 龙鳞脊鳍", scale_paths, MAT_GOLD_INLAY, radius=0.00022)
            # Refined dragon head outline, jaw, horns & sweeping whiskers.
            head_loop = [
                (0.227, 0.44), (0.222, 0.52), (0.214, 0.48), (0.210, 0.38),
                (0.217, 0.34), (0.212, 0.26), (0.220, 0.20), (0.227, 0.22),
            ]
            _wire_on_blade("刀身错金 · 龙头廓", head_loop, side, MAT_GOLD_INLAY, radius=0.00032, closed=True)
            _blade_disc("刀身错银 · 龙目", 0.221, 0.40, 0.0012, 0.055, side, MAT_SILVER)
            _wire_on_blade("刀身错金 · 龙角", [(0.225, 0.50), (0.233, 0.72), (0.241, 0.68)], side, MAT_GOLD_INLAY, radius=0.00026)
            _wire_on_blade("刀身错银 · 龙须", [(0.211, 0.42), (0.205, 0.58), (0.211, 0.70)], side, MAT_SILVER, radius=0.00022)
            # Bent imperial legs with splayed 3-prong claw strokes.
            claws = []
            for leg in (
                [(0.243, 0.22), (0.237, -0.04), (0.231, -0.18)],
                [(0.260, -0.08), (0.255, -0.32), (0.246, -0.40)],
                [(0.285, 0.22), (0.290, -0.08), (0.298, -0.22)],
            ):
                claws.append(([tuple(blade_surface_pt(u, s, side, 0.00024)) for u, s in leg], False))
                eu, es = leg[-1]
                for du_c, ds_c in ((-0.004, -0.08), (-0.001, -0.12), (0.003, -0.09)):
                    claws.append(([tuple(blade_surface_pt(eu, es, side, 0.00024)), tuple(blade_surface_pt(eu + du_c, es + ds_c, side, 0.00024))], False))
            _batch_wire_mesh("刀身错金 · 龙爪", claws, MAT_GOLD_INLAY, radius=0.00026)
            # Flaming copper pearl with gold halo swirl.
            _blade_disc("刀身错红铜 · 火珠", 0.211, 0.60, 0.0030, 0.125, side, MAT_COPPER)
            _wire_on_blade("刀身错金 · 珠焰", [(0.210, 0.44), (0.205, 0.60), (0.211, 0.78), (0.216, 0.62)], side, MAT_GOLD_INLAY, radius=0.00022)
            # Closed classic ruyi auspicious clouds in silver & copper wire!
            c_paths = [
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in _ruyi_cloud_loop(0.240, -0.32, 0.011, 0.16, 1.0)], True),
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in _ruyi_cloud_loop(0.270, 0.56, 0.012, 0.16, -1.0)], True),
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in _ruyi_cloud_loop(0.304, -0.26, 0.011, 0.18, 1.0)], True),
            ]
            _batch_wire_mesh("刀身错银 · 祥云", c_paths, MAT_SILVER, radius=0.00026)
            cu_paths = [
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in spiral_2d(0.228, -0.34, 0.005, 0.10, 0.9, 0.2, 14)], False),
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in spiral_2d(0.312, -0.02, 0.007, 0.14, 0.95, 2.0, 14)], False),
            ]
            _batch_wire_mesh("刀身错红铜 · 云尾", cu_paths, MAT_COPPER, radius=0.00024)
        else:
            # Reverse: classical fine wire-inlaid auspicious cloud-flower-scroll & delicate double-outline leaping stag!
            # Continuous scrolling vine & graceful 8-petal copper-and-gold lotus blossoms (`灵花`).
            for fu, fs, sc in ((0.228, 0.08, 1.0), (0.306, -0.04, 0.86)):
                _blade_disc("刀身错金 · 莲芯", fu, fs, 0.0024 * sc, 0.10 * sc, side, MAT_GOLD_INLAY)
                petals = []
                for p_i in range(8):
                    a = 2.0 * pi * p_i / 8.0
                    ca, sa, na, nb = cos(a), sin(a), -sin(a), cos(a)
                    ru, rs = 0.0085 * sc, 0.34 * sc
                    petals.append(([
                        tuple(blade_surface_pt(fu + ru * 0.28 * ca, fs + rs * 0.28 * sa, side, 0.00023)),
                        tuple(blade_surface_pt(fu + ru * 0.68 * ca + ru * 0.22 * na, fs + rs * 0.68 * sa + rs * 0.22 * nb, side, 0.00023)),
                        tuple(blade_surface_pt(fu + ru * 1.0 * ca, fs + rs * 1.0 * sa, side, 0.00023)),
                        tuple(blade_surface_pt(fu + ru * 0.68 * ca - ru * 0.22 * na, fs + rs * 0.68 * sa - rs * 0.22 * nb, side, 0.00023)),
                    ], True))
                _batch_wire_mesh("刀身错红铜 · 莲花瓣", petals, MAT_COPPER, radius=0.00025)
            # Graceful leaping stag wireframe silhouette (clean anatomical contour, NO sausage blob!).
            stag_outline = [
                (0.246, 0.44), (0.251, 0.49), (0.256, 0.40), (0.260, 0.22),
                (0.273, 0.16), (0.286, 0.22), (0.293, 0.12), (0.290, -0.02),
                (0.282, -0.08), (0.268, -0.10), (0.259, -0.02), (0.254, 0.14),
                (0.249, 0.30), (0.242, 0.38),
            ]
            _wire_on_blade("刀身错金 · 瑞鹿廓", stag_outline, side, MAT_GOLD_INLAY, radius=0.00028, closed=True)
            _wire_on_blade("刀身错金 · 鹿角A", [(0.251, 0.49), (0.255, 0.72), (0.248, 0.66)], side, MAT_GOLD_INLAY, radius=0.00023)
            _wire_on_blade("刀身错金 · 鹿角B", [(0.253, 0.60), (0.262, 0.70)], side, MAT_GOLD_INLAY, radius=0.00020)
            stag_legs = [
                [(0.260, -0.04), (0.252, -0.26), (0.245, -0.40)],
                [(0.265, -0.08), (0.261, -0.32), (0.268, -0.44)],
                [(0.281, -0.08), (0.287, -0.30), (0.295, -0.42)],
                [(0.287, -0.02), (0.280, -0.26), (0.283, -0.40)],
                [(0.293, 0.12), (0.298, 0.20)],  # short upturned tail
            ]
            _batch_wire_mesh("刀身错金 · 瑞鹿足尾", [([tuple(blade_surface_pt(u, s, side, 0.00024)) for u, s in lg], False) for lg in stag_legs], MAT_GOLD_INLAY, radius=0.00025)
            # Closed classic silver ruyi clouds framing both edges!
            rc_paths = [
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in _ruyi_cloud_loop(0.278, 0.56, 0.011, 0.16, -1.0)], True),
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in _ruyi_cloud_loop(0.232, -0.38, 0.010, 0.15, 1.0)], True),
                ([tuple(blade_surface_pt(u, s, side, 0.00022)) for u, s in _ruyi_cloud_loop(0.312, 0.42, 0.009, 0.15, -1.0)], True),
            ]
            _batch_wire_mesh("刀身错银 · 瑞云", rc_paths, MAT_SILVER, radius=0.00026)

        # Spine gold border & tip-side closing ruyi chevron.
        _wire_on_blade("刀脊错金线", [(0.050, 0.90), (0.324, 0.90)], side, MAT_GOLD_INLAY, radius=0.00028)
        _wire_on_blade("刀身饰区收尾", [(0.326, 0.78), (0.336, 0.46), (0.336, 0.12), (0.326, -0.24)], side, MAT_SILVER, radius=0.00026)


# ---------------------------------------------------------------------------
# 3. Signature Guard (`铁鋄金镂空如意圆盘，内设四条奔龙`) — SCULPTED 5-CLAWED DRAGONS!
# ---------------------------------------------------------------------------
def build_guard():
    gx = 0.0
    th = 0.0046
    ry_out, rz_out = 0.0372, 0.0445
    ry_in, rz_in = 0.0172, 0.0222

    def _ruyi_scale(ang: float) -> float:
        return 1.0 + 0.050 * cos(8.0 * ang)

    n_seg = 128
    ring_thick_r = 0.0049
    rim_prof = [
        (0.0, -th * 0.72),
        (0.0014, -th * 0.98),
        (0.0035, -th * 0.98),
        (ring_thick_r, -th * 0.66),
        (ring_thick_r, th * 0.66),
        (0.0035, th * 0.98),
        (0.0014, th * 0.98),
        (0.0, th * 0.72),
    ]
    np_r = len(rim_prof)
    verts, faces = [], []
    for i in range(n_seg):
        ang = 2.0 * pi * i / n_seg
        sc = _ruyi_scale(ang)
        cy, cz = cos(ang), sin(ang)
        for ro, xo in rim_prof:
            verts.append((gx + xo, (ry_out * sc - ring_thick_r + ro) * cy, (rz_out * sc - ring_thick_r + ro) * cz))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        for j in range(np_r):
            nj = (j + 1) % np_r
            faces.append((i * np_r + j, ni * np_r + j, ni * np_r + nj, i * np_r + nj))
    make_mesh("护手 · 铁鋄金如意圈", verts, faces, MAT_IRON, smooth=True)

    for xo in (-th * 0.96, th * 0.96):
        outer_pts = [
            (gx + xo, (ry_out * _ruyi_scale(2 * pi * i / n_seg) - 0.0005) * cos(2 * pi * i / n_seg),
             (rz_out * _ruyi_scale(2 * pi * i / n_seg) - 0.0005) * sin(2 * pi * i / n_seg))
            for i in range(n_seg)
        ]
        make_curve_tube("护手 · 鋄金外圈", outer_pts, MAT_GILT, radius=0.00112, closed=True)
        inner_pts = [
            (gx + xo * 0.88, (ry_out * _ruyi_scale(2 * pi * i / n_seg) - ring_thick_r + 0.0006) * cos(2 * pi * i / n_seg),
             (rz_out * _ruyi_scale(2 * pi * i / n_seg) - ring_thick_r + 0.0006) * sin(2 * pi * i / n_seg))
            for i in range(n_seg)
        ]
        make_curve_tube("护手 · 鋄金内沿", inner_pts, MAT_GILT, radius=0.00075, closed=True)
        for b in range(48):
            ang = 2.0 * pi * b / 48.0
            sc = _ruyi_scale(ang)
            make_ellipsoid(
                "护手 · 鋄金连珠",
                (gx + xo * 1.04, (ry_out * sc - 0.0024) * cos(ang), (rz_out * sc - 0.0024) * sin(ang)),
                (0.00056, 0.00076, 0.00076),
                MAT_GILT,
                segs=12,
                rings=8,
            )

    # Central stepped iron-gilt collar hub.
    hub_prof = [
        (0.0, -th * 1.36),
        (ry_in * 0.72, -th * 1.28),
        (ry_in, -th * 0.88),
        (ry_in, th * 0.88),
        (ry_in * 0.72, th * 1.28),
        (0.0, th * 1.36),
    ]
    n_h, nh_p = 64, len(hub_prof)
    hv, hf = [], []
    for i in range(n_h):
        ang = 2.0 * pi * i / n_h
        cy, cz = cos(ang), sin(ang)
        for rad_y, xo in hub_prof:
            hv.append((gx + xo, rad_y * cy, rad_y * (rz_in / ry_in) * cz))
    for i in range(n_h):
        ni = (i + 1) % n_h
        for j in range(nh_p):
            nj = (j + 1) % nh_p
            hf.append((i * nh_p + j, ni * nh_p + j, ni * nh_p + nj, i * nh_p + nj))
    make_mesh("护手 · 中心盘芯", hv, hf, MAT_IRON, smooth=True)
    for xo in (-th * 1.04, th * 1.04):
        make_curve_tube(
            "护手 · 盘芯鋄金圈",
            [(gx + xo, ry_in * 0.96 * cos(2 * pi * i / 48), rz_in * 0.96 * sin(2 * pi * i / 48)) for i in range(48)],
            MAT_GILT,
            radius=0.00095,
            closed=True,
        )

    def ring_pt(ang: float, r_frac: float, x_off: float = 0.0) -> tuple[float, float, float]:
        sc = _ruyi_scale(ang)
        ry = (ry_in - 0.0008) + ((ry_out * sc - ring_thick_r + 0.0010) - (ry_in - 0.0008)) * r_frac
        rz = (rz_in - 0.0008) + ((rz_out * sc - ring_thick_r + 0.0010) - (rz_in - 0.0008)) * r_frac
        return (gx + x_off, ry * cos(ang), rz * sin(ang))

    # FOUR Sculpted Running Imperial Dragons (`四条奔龙`) with dorsal spines, jaws, horns & clawed paws!
    for d_idx in range(4):
        base_ang = d_idx * (pi / 2.0) + 0.14
        parity = 1.0 if d_idx % 2 == 0 else -1.0
        body_ctrls = []
        for k in range(13):
            tt = k / 12.0
            ang = base_ang + tt * 1.24
            r_frac = 0.50 + 0.30 * sin(2.35 * pi * tt + 0.30)
            x_wave = 0.0020 * parity * sin(2.0 * pi * tt)
            rad = 0.0010 + 0.0023 * (1.0 - 0.68 * tt) * (0.76 + 0.28 * sin(pi * min(1.0, tt * 1.15)))
            if k == 0:
                rad = 0.0024
            body_ctrls.append((*ring_pt(ang, r_frac, x_wave), rad))
        sweep_variable_oval(f"护手奔龙{d_idx + 1} · 龙身", body_ctrls, MAT_GILT, n=24, flatten=0.86, ridge=0.22, steps=6)

        # Sculpted dragon head: cranium, upturned snout, open lower jaw, brow, eye, swept forked horns!
        h_ctr = Vector(ring_pt(base_ang - 0.03, 0.53, 0.0005 * parity))
        t_dir = (Vector(ring_pt(base_ang - 0.16, 0.53, 0.0005 * parity)) - h_ctr).normalized()
        rad_out = (Vector(ring_pt(base_ang - 0.03, 0.90, 0.0005 * parity)) - h_ctr).normalized()
        side_x = Vector((1.0, 0.0, 0.0))

        # Cranium & fierce snout!
        sweep_variable_oval(
            f"护手奔龙{d_idx + 1} · 龙头吻",
            [
                (*(h_ctr - t_dir * 0.0018), 0.0026),
                (*(h_ctr + t_dir * 0.0016 + rad_out * 0.0005), 0.0024),
                (*(h_ctr + t_dir * 0.0046 + rad_out * 0.0003), 0.0017),
                (*(h_ctr + t_dir * 0.0066 + rad_out * 0.0010), 0.0013),
            ],
            MAT_GILT,
            n=16,
            flatten=0.90,
            steps=4,
        )
        # Open lower jaw!
        sweep_variable_oval(
            f"护手奔龙{d_idx + 1} · 龙下颚",
            [
                (*(h_ctr + t_dir * 0.0005 - rad_out * 0.0012), 0.0012),
                (*(h_ctr + t_dir * 0.0034 - rad_out * 0.0018), 0.00095),
                (*(h_ctr + t_dir * 0.0052 - rad_out * 0.0015), 0.00065),
            ],
            MAT_GILT,
            n=12,
            steps=3,
        )
        # Eye beads on both faces of head.
        for sx in (-1.0, 1.0):
            make_ellipsoid(
                f"护手奔龙{d_idx + 1} · 龙眼",
                h_ctr + t_dir * 0.0016 + rad_out * 0.0014 + side_x * (sx * 0.0019),
                (0.00075, 0.00080, 0.00080),
                MAT_IRON,
                segs=10,
                rings=8,
            )
        # Curved swept-back forked antler horns & flowing mane curls!
        for hr, h_span, sx in ((0.84, 0.22, 0.0014), (0.28, 0.22, -0.0014)):
            p0 = ring_pt(base_ang + 0.01, 0.56 if hr > 0.5 else 0.48, sx * parity)
            p1 = ring_pt(base_ang + h_span * 0.55, 0.56 + (hr - 0.56) * 0.65, sx * 1.3 * parity)
            p2 = ring_pt(base_ang + h_span, hr, sx * 0.9 * parity)
            sweep_variable_oval(f"护手奔龙{d_idx + 1} · 龙角", [(*p0, 0.00095), (*p1, 0.00068), (*p2, 0.00038)], MAT_GILT, n=10, steps=4)

        # Articulated bent limbs with splayed clawed paws bracing cleanly onto inner/outer rims!
        claw_paths = []
        for l_t, target_r, ang_shift in ((0.22, 0.98, -0.07), (0.27, 0.03, 0.06), (0.68, 0.98, 0.07), (0.73, 0.03, -0.05)):
            body_r = 0.50 + 0.30 * sin(2.35 * pi * l_t + 0.30)
            p_hip = Vector(ring_pt(base_ang + l_t * 1.24, body_r, 0.0009 * parity))
            p_elbow = Vector(ring_pt(base_ang + (l_t + ang_shift * 0.45) * 1.24, body_r + (target_r - body_r) * 0.58, 0.0016 * parity))
            p_wrist = Vector(ring_pt(base_ang + (l_t + ang_shift) * 1.24, body_r + (target_r - body_r) * 0.90, 0.0005 * parity))
            sweep_variable_oval(
                f"护手奔龙{d_idx + 1} · 龙肢",
                [(*p_hip, 0.00135), (*p_elbow, 0.00105), (*p_wrist, 0.00088)],
                MAT_GILT,
                n=12,
                steps=3,
            )
            # Three visible fanned talons gripping rim edge.
            for f_off in (-0.035, 0.0, 0.035):
                p_tip = ring_pt(base_ang + (l_t + ang_shift) * 1.24 + f_off, target_r, 0.0002 * parity)
                claw_paths.append(([tuple(p_wrist), p_tip], False))
        _batch_wire_mesh(f"护手奔龙{d_idx + 1} · 龙爪", claw_paths, MAT_GILT, radius=0.00044)

        # Flowing sculpted flame-cloud scroll framing each golden pearl (NO plain straight stick!).
        p_ang = base_ang + 1.38
        pearl_p = ring_pt(p_ang, 0.50, 0.0)
        make_ellipsoid(f"护手 · 火珠{d_idx + 1}", pearl_p, (0.0022, 0.0023, 0.0023), MAT_GOLD_INLAY, segs=18, rings=12)
        fl_pts = [
            (*ring_pt(p_ang - 0.06, 0.03, 0.0), 0.00085),
            (*ring_pt(p_ang + 0.05, 0.28, 0.0008 * parity), 0.00075),
            (*ring_pt(p_ang - 0.04, 0.52, 0.0), 0.00075),
            (*ring_pt(p_ang + 0.06, 0.76, -0.0008 * parity), 0.00075),
            (*ring_pt(p_ang - 0.05, 0.97, 0.0), 0.00085),
        ]
        sweep_variable_oval(f"护手 · 火焰云托{d_idx + 1}", fl_pts, MAT_GILT, n=12, steps=4)


# ---------------------------------------------------------------------------
# 4. Celadon Jade Hilt (`青玉柄`, 12.5 cm) + Carved Rosette + Clean Silk Tassel
# ---------------------------------------------------------------------------
def build_hilt_and_tassel():
    ctrl = [
        (0.000, 0.0, 0.000),
        (-0.022, 0.0, -0.001),
        (-0.050, 0.0, -0.005),
        (-0.080, 0.0, -0.012),
        (-0.105, 0.0, -0.022),
        (-0.121, 0.0, -0.036),
        (-0.126, 0.0, -0.052),
        (-0.119, 0.0, -0.065),
        (-0.106, 0.0, -0.066),
    ]
    dims = [
        (0.0156, 0.0103),
        (0.0138, 0.0094),
        (0.0133, 0.0092),
        (0.0145, 0.0097),
        (0.0170, 0.0107),
        (0.0188, 0.0112),
        (0.0172, 0.0106),
        (0.0134, 0.0094),
        (0.0088, 0.0074),
    ]
    ns = 96
    pts_v = [Vector(p) for p in ctrl]
    samples = []
    for k in range(ns + 1):
        u = k / ns
        seg = u * (len(pts_v) - 1)
        i = min(len(pts_v) - 2, int(seg))
        t = seg - i
        a, b, c, d = pts_v[max(0, i - 1)], pts_v[i], pts_v[i + 1], pts_v[min(len(pts_v) - 1, i + 2)]
        pos = 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t**3)
        samples.append((pos, catmull_scalar([x[0] for x in dims], u), catmull_scalar([x[1] for x in dims], u)))

    n_ring = 56
    verts, faces = [], []
    for k, (ctr, rz, ry) in enumerate(samples):
        tang = (samples[min(k + 1, ns)][0] - samples[max(k - 1, 0)][0]).normalized()
        n_up = Vector((tang.z, 0.0, -tang.x)).normalized()
        if n_up.z < 0 and k < ns * 0.6:
            n_up = -n_up
        for j in range(n_ring):
            ang = 2.0 * pi * j / n_ring
            # Crisp Mughal/Qing chamfered oval cross-section catching clean specular ridges!
            facet = 1.0 - 0.045 * (cos(4.0 * ang) ** 2)
            end_cap = 1.0 if k < ns - 4 else sqrt(max(0.08, 1.0 - ((k - (ns - 4)) / 4.5) ** 2))
            verts.append(tuple(ctr + n_up * (rz * facet * end_cap * sin(ang)) + Vector((0.0, ry * facet * end_cap * cos(ang), 0.0))))
    for k in range(ns):
        for j in range(n_ring):
            nj = (j + 1) % n_ring
            faces.append((k * n_ring + j, k * n_ring + nj, (k + 1) * n_ring + nj, (k + 1) * n_ring + j))
    faces.append(tuple(reversed(range(n_ring))))
    faces.append(tuple(range(ns * n_ring, (ns + 1) * n_ring)))
    make_mesh("青玉 · 刀柄", verts, faces, MAT_JADE, smooth=True)

    # Carved 8-petal lotus rosette medallion on both faces of the volute scroll.
    vol_center = Vector((-0.111, 0.0, -0.052))
    for side in (-1, 1):
        # Slightly raised jade bezel ring framing the rosette.
        bpy.ops.mesh.primitive_torus_add(
            major_segments=36,
            minor_segments=12,
            major_radius=0.0094,
            minor_radius=0.00105,
            location=vol_center + Vector((0.0, side * 0.0108, 0.0)),
            rotation=(pi / 2.0, 0.0, 0.0),
        )
        rim = bpy.context.object
        rim.name = "玉柄 · 卷首花圈"
        rim.data.materials.append(MAT_JADE)
        for poly in rim.data.polygons:
            poly.use_smooth = True
        _attach(rim)
        for p_idx in range(8):
            ang = 2.0 * pi * p_idx / 8.0
            make_ellipsoid(
                "玉柄 · 八瓣莲纹",
                vol_center + Vector((0.0062 * cos(ang), side * 0.0110, 0.0062 * sin(ang))),
                (0.0033, 0.0013, 0.0019),
                MAT_JADE,
                rot=(0.0, -ang, 0.0),
                segs=16,
                rings=10,
            )
        # Clean gilt eyelet grommet right in the flower center (visible and unburied!).
        bpy.ops.mesh.primitive_torus_add(
            major_segments=28,
            minor_segments=12,
            major_radius=0.0029,
            minor_radius=0.00082,
            location=vol_center + Vector((0.0, side * 0.0120, 0.0)),
            rotation=(pi / 2.0, 0.0, 0.0),
        )
        eye = bpy.context.object
        eye.name = "玉柄 · 鋄金系孔"
        eye.data.materials.append(MAT_GILT)
        for poly in eye.data.polygons:
            poly.use_smooth = True
        _attach(eye)
        # Recessed dark inner eyelet core so the hole reads pierced!
        make_ellipsoid(
            "玉柄 · 孔眼内暗",
            vol_center + Vector((0.0, side * 0.0116, 0.0)),
            (0.0022, 0.0005, 0.0022),
            MAT_IRON,
            segs=16,
            rings=8,
        )

    # Iron-gilt bolster collar + delicate gilt acanthus/lotus petals embracing the jade base!
    for x_off, rad_z, rad_y, depth, mat in (
        (-0.0095, 0.0173, 0.0117, 0.013, MAT_IRON),
        (-0.0046, 0.0182, 0.0125, 0.0034, MAT_GILT),
        (-0.0156, 0.0159, 0.0109, 0.0028, MAT_GILT),
    ):
        bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=1.0, depth=depth, location=(x_off, 0.0, 0.0), rotation=(0.0, pi / 2.0, 0.0))
        bol = bpy.context.object
        bol.name = "柄箍 · 铁鋄金"
        bol.scale = (rad_z, rad_y, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        bol.data.materials.append(mat)
        bev = bol.modifiers.new("Soft collar edge", "BEVEL")
        bev.width = 0.0007
        bev.segments = 3
        for poly in bol.data.polygons:
            poly.use_smooth = True
        _attach(bol)
    # 10 snug gilt lotus-petal triangles hugging the bolster-to-jade collar edge flush!
    lotus_paths = []
    for k in range(10):
        ang = 2.0 * pi * k / 10.0
        p0 = (-0.0156, 0.0102 * cos(ang), 0.0148 * sin(ang))
        p1 = (-0.0195, 0.0098 * cos(ang + 0.17), 0.0142 * sin(ang + 0.17))
        p2 = (-0.0235, 0.0094 * cos(ang), 0.0138 * sin(ang))
        p3 = (-0.0195, 0.0098 * cos(ang - 0.17), 0.0142 * sin(ang - 0.17))
        lotus_paths.append(([p0, p1, p2, p3, p0], True))
    _batch_wire_mesh("柄箍 · 仰莲金叶", lotus_paths, MAT_GILT, radius=0.00044)

    # Clean non-clipping silk cord exiting outward from the ±Y gilt eyelets, curving straight down!
    for side in (-1, 1):
        loop_pts = [
            tuple(vol_center + Vector((0.0, side * 0.0124, 0.0))),
            tuple(vol_center + Vector((-0.001, side * 0.0168, -0.005))),
            tuple(vol_center + Vector((-0.004, side * 0.0148, -0.020))),
            tuple(vol_center + Vector((-0.006, side * 0.0062, -0.036))),
            tuple(vol_center + Vector((-0.006, side * 0.0012, -0.044))),
        ]
        make_curve_tube("明黄丝绦 · 系绳", loop_pts, MAT_SILK, radius=0.00128)

    knot_pos = vol_center + Vector((-0.006, 0.0, -0.047))
    # Woven double-loop pan-chang knot (`盘长结`) instead of a plain yellow sphere!
    for dx, dz, rx, rz in ((0.0, 0.0, 0.0042, 0.0038), (-0.003, 0.0, 0.0028, 0.0028), (0.003, 0.0, 0.0028, 0.0028)):
        bpy.ops.mesh.primitive_torus_add(
            major_segments=24,
            minor_segments=10,
            major_radius=rx,
            minor_radius=0.00145,
            location=knot_pos + Vector((dx, 0.0, dz)),
            rotation=(pi / 2.0, 0.0, 0.0),
        )
        kn = bpy.context.object
        kn.name = "丝绦 · 盘长结"
        kn.scale = (1.0, rz / rx, 1.0)
        kn.data.materials.append(MAT_SILK)
        for poly in kn.data.polygons:
            poly.use_smooth = True
        _attach(kn)

    # Coral bead framed by tiny gilt lotus bead-caps (`金托帽`) + turquoise spacer!
    coral_pos = knot_pos + Vector((0.0, 0.0, -0.0110))
    make_ellipsoid("丝绦 · 红珊瑚结珠", coral_pos, (0.0053, 0.0053, 0.0050), MAT_CORAL, segs=28, rings=18)
    for cz_off in (0.0046, -0.0046):
        bpy.ops.mesh.primitive_torus_add(
            major_segments=24,
            minor_segments=10,
            major_radius=0.0030,
            minor_radius=0.00068,
            location=coral_pos + Vector((0.0, 0.0, cz_off)),
        )
        bc = bpy.context.object
        bc.name = "丝绦 · 珠托金帽"
        bc.data.materials.append(MAT_GILT)
        for poly in bc.data.polygons:
            poly.use_smooth = True
        _attach(bc)

    turq_pos = coral_pos + Vector((0.0, 0.0, -0.0080))
    make_ellipsoid("丝绦 · 绿松石隔珠", turq_pos, (0.0038, 0.0038, 0.0026), MAT_TURQ, segs=22, rings=14)
    # Tightly wound gilt-banded silk tassel skirt header.
    cap_pos = turq_pos + Vector((0.0, 0.0, -0.0062))
    make_ellipsoid("丝绦 · 穗帽", cap_pos, (0.0044, 0.0044, 0.0050), MAT_SILK, segs=22, rings=14)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=24, minor_segments=10, major_radius=0.0042, minor_radius=0.00065, location=cap_pos + Vector((0.0, 0.0, -0.0024))
    )
    band = bpy.context.object
    band.name = "丝绦 · 金箍束线"
    band.data.materials.append(MAT_GILT)
    for poly in band.data.polygons:
        poly.use_smooth = True
    _attach(band)

    # Plush 32-strand soft flared silk tassel!
    strand_paths = []
    for s_idx in range(32):
        ring_layer = 0 if s_idx < 20 else 1
        ang = 2.0 * pi * (s_idx / 20.0 if ring_layer == 0 else (s_idx - 20) / 12.0 + 0.08)
        r0 = 0.0030 if ring_layer == 0 else 0.0018
        r1 = (0.0068 if ring_layer == 0 else 0.0038) + 0.0009 * sin(s_idx * 3.1)
        drift_x = 0.0010 * cos(s_idx * 2.3)
        length = 0.056 + 0.0035 * sin(s_idx * 1.7)
        pts = [
            (cap_pos.x + r0 * cos(ang), cap_pos.y + r0 * sin(ang), cap_pos.z - 0.002),
            (cap_pos.x + (r0 * 0.65 + r1 * 0.35) * cos(ang), cap_pos.y + (r0 * 0.65 + r1 * 0.35) * sin(ang), cap_pos.z - length * 0.38),
            (cap_pos.x + (r0 * 0.25 + r1 * 0.75) * cos(ang) + drift_x * 0.5, cap_pos.y + (r0 * 0.25 + r1 * 0.75) * sin(ang), cap_pos.z - length * 0.72),
            (cap_pos.x + r1 * cos(ang) + drift_x, cap_pos.y + r1 * sin(ang), cap_pos.z - length),
        ]
        strand_paths.append((pts, False))
    _batch_wire_mesh("丝绦 · 流苏穗丝", strand_paths, MAT_SILK, radius=0.00064)


# ---------------------------------------------------------------------------
# 5. Golden-Peach-Bark Scabbard (`木胎金桃皮鞘`) + Dense `铁鋄金` Fittings
# ---------------------------------------------------------------------------
def scabbard_frame(u: float) -> tuple[Vector, Vector, Vector]:
    c, t, n_up = blade_frame(u)
    return c + Vector((SCABBARD_DX, 0.0, SCABBARD_DZ)), t, n_up


def scabbard_dims(u: float) -> tuple[float, float, float]:
    """Smooth continuous taper without any pinched waist near the chape."""
    w = blade_width(u) + 0.0056 * (1.0 - 0.26 * u)
    # Smooth C1 almond taper along final 16%.
    tip_t = smoothstep(0.84, 1.0, u)
    hz = w * (1.0 - 0.42 * tip_t)
    hy = (0.0102 - 0.0020 * u) * (1.0 - 0.34 * tip_t)
    return max(0.0068, hz), max(0.0046, hy), blade_tip_offset(u) * 0.88


def _build_scabbard_shell(
    name: str, u0: float, u1: float, mat, expand: float = 0.0, nu: int = 80, n_ring: int = 48,
    scallop_lo: bool = False, scallop_hi: bool = False, close_lo: bool = False, close_hi: bool = False, with_uv: bool = False
):
    verts, faces, uvs = [], [], []
    for i in range(nu + 1):
        t = i / nu
        for j in range(n_ring):
            ang = 2.0 * pi * j / n_ring
            sz, sy = sin(ang), cos(ang)
            u_loc = u0 + (u1 - u0) * t
            if scallop_lo:
                u_loc -= 0.012 * (1.0 - abs(sz) ** 1.3) * ((1.0 - t) ** 1.6)
            if scallop_hi:
                u_loc += 0.012 * (1.0 - abs(sz) ** 1.3) * (t**1.6)
            u_loc = max(0.0, min(1.0, u_loc))
            cs, _, n_s = scabbard_frame(u_loc)
            hz, hy, z_sh = scabbard_dims(u_loc)
            rz = (hz + expand) * (abs(sz) ** 0.90) * (1 if sz >= 0 else -1)
            ry = (hy + expand) * (abs(sy) ** 0.82) * (1 if sy >= 0 else -1)
            if close_hi and t > 0.92:
                cap = sqrt(max(0.04, 1.0 - ((t - 0.92) / 0.085) ** 2))
                rz *= cap
                ry *= cap
            verts.append(tuple(cs + n_s * (z_sh + rz) + Vector((0.0, ry, 0.0))))
            if with_uv:
                uvs.append((u_loc, j / n_ring))
    for i in range(nu):
        for j in range(n_ring):
            nj = (j + 1) % n_ring
            faces.append((i * n_ring + j, (i + 1) * n_ring + j, (i + 1) * n_ring + nj, i * n_ring + nj))
    if close_lo:
        faces.append(tuple(reversed(range(n_ring))))
    if close_hi:
        faces.append(tuple(range(nu * n_ring, (nu + 1) * n_ring)))
    return make_mesh(name, verts, faces, mat, smooth=True, uvs=uvs if with_uv else None)


def _scabbard_band_ring(name: str, u: float, expand: float, radius: float, mat, n_ring: int = 52):
    pts = []
    cs, _, n_s = scabbard_frame(u)
    hz, hy, z_sh = scabbard_dims(u)
    for j in range(n_ring):
        ang = 2.0 * pi * j / n_ring
        sz, sy = sin(ang), cos(ang)
        rz = (hz + expand) * (abs(sz) ** 0.90) * (1 if sz >= 0 else -1)
        ry = (hy + expand) * (abs(sy) ** 0.82) * (1 if sy >= 0 else -1)
        pts.append(tuple(cs + n_s * (z_sh + rz) + Vector((0.0, ry, 0.0))))
    return make_curve_tube(name, pts, mat, radius=radius, closed=True)


def _scabbard_mapper(side: int, expand: float):
    def _mp(uu: float, ss: float):
        uu = max(0.0, min(1.0, uu))
        ss = max(-0.92, min(0.92, ss))
        cs, _, n_s = scabbard_frame(uu)
        hz, hy, z_sh = scabbard_dims(uu)
        # Follow the exact scabbard super-elliptic profile!
        sz = ss
        sy_abs = (max(0.04, 1.0 - abs(sz) ** (2.0 / 0.90))) ** (0.82 / 2.0)
        return tuple(cs + n_s * (z_sh + sz * (hz + expand)) + Vector((0.0, side * (hy + expand) * sy_abs, 0.0)))
    return _mp


def build_scabbard():
    # Wooden-core scabbard wrapped in fine organic herringbone golden-peach-bark (`金桃皮`).
    _build_scabbard_shell(
        "金桃皮 · 刀鞘", 0.006, 0.996, MAT_BARK, expand=0.0, nu=128, n_ring=56, close_hi=True, with_uv=True
    )
    # Dark lacquered interior lip visible at scabbard mouth.
    _build_scabbard_shell(
        "鞘口 · 暗漆内胎", 0.005, 0.032, MAT_WOOD_INNER, expand=-0.0022, nu=12, n_ring=36, close_hi=True
    )

    # 琫 (Locket collar, u = 0.004 .. 0.118) — dense imperial `铁鋄金` key-fret + lotus arabesque!
    _build_scabbard_shell("鞘口琫 · 铁鋄金", 0.004, 0.118, MAT_IRON, expand=0.00145, nu=38, n_ring=52, scallop_hi=True)
    _scabbard_band_ring("琫 · 鋄金口箍", 0.005, 0.0018, 0.00108, MAT_GILT)
    _scabbard_band_ring("琫 · 鋄金中边", 0.015, 0.0017, 0.00055, MAT_GILT)
    _scabbard_band_ring("琫 · 鋄金下箍", 0.116, 0.0017, 0.00068, MAT_GILT)
    pts_cuff = []
    for j in range(56):
        ang = 2.0 * pi * j / 56.0
        sz, sy = sin(ang), cos(ang)
        u_loc = 0.118 + 0.012 * (1.0 - abs(sz) ** 1.3)
        cs, _, n_s = scabbard_frame(u_loc)
        hz, hy, z_sh = scabbard_dims(u_loc)
        rz = (hz + 0.00175) * (abs(sz) ** 0.90) * (1 if sz >= 0 else -1)
        ry = (hy + 0.00175) * (abs(sy) ** 0.82) * (1 if sy >= 0 else -1)
        pts_cuff.append(tuple(cs + n_s * (z_sh + rz) + Vector((0.0, ry, 0.0))))
    make_curve_tube("琫 · 如意金边", pts_cuff, MAT_GILT, radius=0.00072, closed=True)
    locket_paths = []
    for side in (-1, 1):
        locket_paths.extend(_populate_qing_frieze(_scabbard_mapper(side, 0.00178), 0.018, 0.110, -0.76, 0.76, n_units=2, key_fret=True))
    _batch_wire_mesh("琫 · 鋄金缠枝回纹", locket_paths, MAT_GILT, radius=0.00038)

    # Two Suspension Bands (`双道鞘箍`), Stepped Bridges (`提梁`), Rings (`吊环`) & Clasp Knots!
    for idx, (u_a, u_b) in enumerate(((0.205, 0.239), (0.455, 0.489)), start=1):
        _build_scabbard_shell(f"鞘箍{idx} · 铁鋄金", u_a, u_b, MAT_IRON, expand=0.0016, nu=16, n_ring=52)
        _scabbard_band_ring(f"鞘箍{idx} · 金边前", u_a, 0.00190, 0.00072, MAT_GILT)
        _scabbard_band_ring(f"鞘箍{idx} · 金边后", u_b, 0.00190, 0.00072, MAT_GILT)
        band_paths = []
        for side in (-1, 1):
            band_paths.extend(_populate_qing_frieze(_scabbard_mapper(side, 0.00192), u_a + 0.005, u_b - 0.005, -0.74, 0.74, n_units=1, key_fret=False))
        _batch_wire_mesh(f"鞘箍{idx} · 鋄金莲纹", band_paths, MAT_GILT, radius=0.00038)

        um = 0.5 * (u_a + u_b)
        cm, t_m, n_m = scabbard_frame(um)
        hz, _, z_sh = scabbard_dims(um)
        top_c = cm + n_m * (z_sh + hz + 0.0015)
        # Stepped ruyi mounting plates seated flush on the band spine!
        make_ellipsoid(f"鞘箍{idx} · 提梁底座", top_c, (0.0155, 0.0052, 0.0026), MAT_GILT, segs=20, rings=10)
        bridge_pts = [
            tuple(top_c - t_m * 0.0105 - n_m * 0.0005),
            tuple(top_c - t_m * 0.0078 + n_m * 0.0068),
            tuple(top_c + n_m * 0.0086),
            tuple(top_c + t_m * 0.0078 + n_m * 0.0068),
            tuple(top_c + t_m * 0.0105 - n_m * 0.0005),
        ]
        make_curve_tube(f"鞘箍{idx} · 提梁", bridge_pts, MAT_GILT, radius=0.00215)
        # Neat circular suspension ring with clean gilt keeper loop (no floating thumb stub!).
        ring_c = top_c + n_m * 0.0132
        bpy.ops.mesh.primitive_torus_add(
            major_segments=38,
            minor_segments=14,
            major_radius=0.0084,
            minor_radius=0.00175,
            location=ring_c,
            rotation=(pi / 2.0, 0.0, 0.0),
        )
        ring = bpy.context.object
        ring.name = f"鞘箍{idx} · 吊环"
        ring.data.materials.append(MAT_GILT)
        for poly in ring.data.polygons:
            poly.use_smooth = True
        _attach(ring)

        # Snug flat gilt keeper clasp wrapping cleanly around the top of the suspension ring.
        bpy.ops.mesh.primitive_torus_add(
            major_segments=22,
            minor_segments=10,
            major_radius=0.0020,
            minor_radius=0.00082,
            location=ring_c + n_m * 0.0084,
            rotation=(0.0, pi / 2.0, 0.0),
        )
        wrap = bpy.context.object
        wrap.name = f"鞘箍{idx} · 丝绦束扣"
        wrap.scale = (1.0, 1.0, 0.72)
        wrap.data.materials.append(MAT_GILT)
        for poly in wrap.data.polygons:
            poly.use_smooth = True
        _attach(wrap)

    # 珌 (Chape sleeve, u = 0.875 .. 1.000) — smooth taper, dense `铁鋄金` arabesque & flanged lotus finial!
    _build_scabbard_shell(
        "鞘尾珌 · 铁鋄金", 0.878, 1.000, MAT_IRON, expand=0.00145, nu=44, n_ring=52, scallop_lo=True, close_hi=True
    )
    pts_chape = []
    for j in range(56):
        ang = 2.0 * pi * j / 56.0
        sz, sy = sin(ang), cos(ang)
        u_loc = 0.878 - 0.012 * (1.0 - abs(sz) ** 1.3)
        cs, _, n_s = scabbard_frame(u_loc)
        hz, hy, z_sh = scabbard_dims(u_loc)
        rz = (hz + 0.00175) * (abs(sz) ** 0.90) * (1 if sz >= 0 else -1)
        ry = (hy + 0.00175) * (abs(sy) ** 0.82) * (1 if sy >= 0 else -1)
        pts_chape.append(tuple(cs + n_s * (z_sh + rz) + Vector((0.0, ry, 0.0))))
    make_curve_tube("珌 · 如意金边", pts_chape, MAT_GILT, radius=0.00072, closed=True)
    chape_paths = []
    for side in (-1, 1):
        chape_paths.extend(_populate_qing_frieze(_scabbard_mapper(side, 0.00178), 0.888, 0.972, -0.74, 0.74, n_units=2, key_fret=True))
    _batch_wire_mesh("珌 · 鋄金缠枝纹", chape_paths, MAT_GILT, radius=0.00038)

    # Flush stepped gilt collar & flanged lotus-bud finial seamlessly crowning the chape tip!
    ct, tt, nt = scabbard_frame(0.992)
    hzt, hyt, z_sht = scabbard_dims(0.992)
    fin_c = ct + nt * z_sht
    _scabbard_band_ring("珌 · 尾端金箍", 0.986, 0.00165, 0.00078, MAT_GILT)
    make_ellipsoid("珌 · 莲苞尾托", fin_c + tt * 0.003, (0.0052, hyt * 0.95, hzt * 0.76), MAT_GILT, segs=22, rings=14)
    make_ellipsoid("珌 · 如意收珠", fin_c + tt * 0.0085, (0.0046, 0.0036, 0.0044), MAT_GILT, segs=20, rings=12)

    # Delicate gilt spine & belly trim beading along exposed golden-peach-bark panels.
    for s_val in (-1.0, 1.0):
        for ua, ub in ((0.126, 0.205), (0.239, 0.455), (0.489, 0.870)):
            trim_pts = []
            for k in range(30):
                uu = ua + (ub - ua) * k / 29.0
                cs, _, n_s = scabbard_frame(uu)
                hz, _, z_sh = scabbard_dims(uu)
                trim_pts.append(tuple(cs + n_s * (z_sh + s_val * (hz + 0.00028))))
            make_curve_tube("鞘身 · 细金边棱", trim_pts, MAT_GILT, radius=0.00044)


# ---------------------------------------------------------------------------
# Assemble, Frame, Light & Save
# ---------------------------------------------------------------------------
build_blade()
build_tunkou()
build_forte_inlays()
build_guard()
build_hilt_and_tassel()
build_scabbard()

root.location = (0.0, 0.0, 0.0)
root.rotation_euler = (0.0, -0.045, 0.0)

center = Vector((0.325, 0.0, -0.036))
cam_data = bpy.data.cameras.new("展品相机")
cam = bpy.data.objects.new("展品相机", cam_data)
scene.collection.objects.link(cam)
# Slight 3/4 view reveals the openwork 4-dragon guard, carved jade hilt,
# crisp blued-ground inlaid calligraphy, double fuller & golden-peach-bark scabbard.
cam.location = Vector((-0.34, -1.62, 0.23))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.type = "ORTHO"
cam_data.ortho_scale = 1.10
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 64 if PREVIEW else 160
scene.cycles.use_denoising = not PREVIEW
scene.render.resolution_x = 2200 if PREVIEW else 2800
scene.render.resolution_y = 1050 if PREVIEW else 1340

studio_lighting(scene, cam, center, power=16.5)
configure_preview(scene, cam, center, distance=1.08, strength=1.25, rotation=0.22)
save_exhibit(scene, OUT / STEM, build_only=BUILD_ONLY)
