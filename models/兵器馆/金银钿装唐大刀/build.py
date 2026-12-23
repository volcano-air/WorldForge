"""WorldForge / 兵器馆：盛唐·金银钿装唐大刀（唐横刀，艺术化数字展示模型）。

参考日本奈良正仓院北仓（第 38 号）公开尺寸与形制描述：全长 99.9 cm、刃长 78.2 cm、
把长 18.5 cm、鞘长 81.5 cm；直身微弧锋两刃造、白鲛鱼皮包柄、银底鎏金透雕唐草与六叶
花饰装具、镶嵌蓝琉璃/绿琉璃/天然水晶、黑漆末金镂花纹鞘、山形/葛形佩带箍与紫皮带执。
全部几何、末金镂暗纹与材质均由代码程序化生成，无位图贴图或外部模型；并非精密测绘文件。

运行：
  python build.py                 # 自动调用 Blender 生成现存版与复原版 .blend
  blender -b -P build.py -- --preview
  blender -b -P build.py -- --preview --restored
"""

from __future__ import annotations

import sys
from math import cos, pi, sin, sqrt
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

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for datablocks in (
    bpy.data.meshes, bpy.data.curves, bpy.data.materials,
    bpy.data.lights, bpy.data.cameras,
):
    for item in list(datablocks):
        datablocks.remove(item)

scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0
scene["exhibit_title"] = "金银钿装唐大刀（唐横刀）"
scene["visual_variant"] = "推想复原版" if RESTORED else "现存版"
scene["source_note"] = "正仓院北仓第38号公开尺寸与文字资料参考，艺术化数字展示"

col = bpy.data.collections.new("金银钿装唐大刀 · 数字藏品")
scene.collection.children.link(col)
root = bpy.data.objects.new("展品坐标", None)
col.objects.link(root)


# ---------------------------------------------------------------------------
# Procedural Material Library (zero TEX_IMAGE)
# ---------------------------------------------------------------------------
def _new_mat(name: str, vp: tuple[float, float, float]):
    m = bpy.data.materials.new(name)
    if bpy.app.version < (5, 0, 0) or m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bsdf = n.new("ShaderNodeBsdfPrincipled")
    l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    m.diffuse_color = (*vp, 1.0)
    return m, n, l, bsdf


def _set(node, key: str, val):
    sock = node.inputs.get(key)
    if sock is not None:
        sock.default_value = val


def _mix(n, l, fac, a, b, blend="MIX"):
    m = n.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = blend
    m.clamp_factor = True
    if isinstance(fac, (int, float)):
        m.inputs["Factor"].default_value = fac
    else:
        l.new(fac, m.inputs["Factor"])
    for k, v in (("A", a), ("B", b)):
        if isinstance(v, tuple):
            m.inputs[k].default_value = (*v, 1.0)
        else:
            l.new(v, m.inputs[k])
    return m.outputs["Result"]


def _ramp(n, l, src, stops, interp="EASE"):
    o = n.new("ShaderNodeValToRGB")
    cr = o.color_ramp
    cr.interpolation = interp
    for i, (pos, rgb) in enumerate(stops):
        e = cr.elements[0] if i == 0 else cr.elements[-1] if i == len(stops) - 1 else cr.elements.new(pos)
        e.position = pos
        e.color = (*rgb, 1.0)
    l.new(src, o.inputs["Fac"])
    return o.outputs["Color"]


def _mr(n, l, src, lo, hi, a, b, smooth=False):
    o = n.new("ShaderNodeMapRange")
    o.clamp = True
    o.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
    o.inputs["From Min"].default_value = lo
    o.inputs["From Max"].default_value = hi
    o.inputs["To Min"].default_value = a
    o.inputs["To Max"].default_value = b
    l.new(src, o.inputs["Value"])
    return o.outputs["Result"]


def _noise(n, l, vec, scale, detail=4.0, rough=0.62, dist=0.0):
    o = n.new("ShaderNodeTexNoise")
    o.inputs["Scale"].default_value = scale
    o.inputs["Detail"].default_value = detail
    o.inputs["Roughness"].default_value = rough
    o.inputs["Distortion"].default_value = dist
    l.new(vec, o.inputs["Vector"])
    return o.outputs["Fac"]


def _bump(n, l, h, strength, distance, prev=None):
    b = n.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    l.new(h, b.inputs["Height"])
    if prev is not None:
        l.new(prev, b.inputs["Normal"])
    return b.outputs["Normal"]


def _build_steel():
    m, n, l, p = _new_mat("盛唐百炼钢 · 切刃", (0.64, 0.68, 0.74) if RESTORED else (0.46, 0.48, 0.52))
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.9, 1.0, 32.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    grain = _noise(n, l, mp.outputs["Vector"], 36.0, 3.2, 0.54, dist=0.25)
    age = _noise(n, l, tc.outputs["Object"], 22.0, 3.2, 0.58)
    if RESTORED:
        c = _ramp(n, l, grain, [(0.2, (0.58, 0.62, 0.68)), (0.55, (0.70, 0.74, 0.80)), (0.88, (0.82, 0.85, 0.90))])
        r_lo, r_hi = 0.06, 0.12
        met = 0.99
    else:
        c = _ramp(n, l, grain, [(0.2, (0.36, 0.375, 0.40)), (0.55, (0.48, 0.50, 0.53)), (0.88, (0.60, 0.61, 0.63))])
        tint = _ramp(n, l, age, [(0.2, (0.82, 0.78, 0.72)), (0.8, (1.0, 0.99, 0.96))])
        c = _mix(n, l, 0.22, c, tint, "MULTIPLY")
        r_lo, r_hi = 0.11, 0.20
        met = 0.96
    l.new(c, p.inputs["Base Color"])
    _set(p, "Metallic", met)
    _set(p, "Anisotropic", 0.56)
    _set(p, "Coat Weight", 0.22 if RESTORED else 0.12)
    _set(p, "Coat Roughness", 0.06 if RESTORED else 0.12)
    l.new(_mr(n, l, grain, 0.2, 0.8, r_lo, r_hi), p.inputs["Roughness"])
    l.new(_bump(n, l, grain, 0.010 if RESTORED else 0.018, 0.00006), p.inputs["Normal"])
    return m


def _build_gilt_silver(gold_primary: bool = True):
    name = "银底鎏金 · 盛唐赤金" if (RESTORED and gold_primary) else ("银底鎏金 · 露银" if not gold_primary else "银底鎏金 · 古金")
    vp = (0.88, 0.64, 0.23) if (RESTORED and gold_primary) else ((0.76, 0.75, 0.72) if not gold_primary else (0.72, 0.53, 0.22))
    m, n, l, p = _new_mat(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.008
    pat = _noise(n, l, tc.outputs["Object"], 68.0, 4.0, 0.64)
    micro = _noise(n, l, tc.outputs["Object"], 320.0, 2.8, 0.6)
    if gold_primary:
        if RESTORED:
            base = _ramp(n, l, pat, [(0.2, (0.78, 0.55, 0.18)), (0.55, (0.91, 0.67, 0.25)), (0.88, (0.98, 0.78, 0.34))])
            crev = (0.30, 0.20, 0.07)
            r_lo, r_hi = 0.13, 0.23
        else:
            # Millennium-old worn gilt silver revealing warm pale silver undertones!
            gold = _ramp(n, l, pat, [(0.2, (0.56, 0.40, 0.15)), (0.55, (0.72, 0.53, 0.21)), (0.88, (0.84, 0.64, 0.27))])
            wear_m = _mr(n, l, _noise(n, l, tc.outputs["Object"], 46.0, 3.8, 0.62), 0.64, 0.80, 0.0, 0.55, smooth=True)
            base = _mix(n, l, wear_m, gold, (0.68, 0.66, 0.61))
            crev = (0.14, 0.11, 0.075)
            r_lo, r_hi = 0.20, 0.36
    else:
        base = _ramp(n, l, pat, [(0.2, (0.68, 0.67, 0.64)), (0.6, (0.84, 0.83, 0.80)), (0.9, (0.94, 0.93, 0.90))] if RESTORED else [(0.2, (0.42, 0.40, 0.36)), (0.6, (0.60, 0.58, 0.53)), (0.9, (0.74, 0.72, 0.66))])
        crev = (0.15, 0.14, 0.12)
        r_lo, r_hi = (0.15, 0.24) if RESTORED else (0.24, 0.38)
    ao_fac = _mr(n, l, ao.outputs["AO"], 0.18, 0.88, 0.48 if not RESTORED else 0.30, 0.0, smooth=True)
    l.new(_mix(n, l, ao_fac, base, crev), p.inputs["Base Color"])
    _set(p, "Metallic", 0.97 if RESTORED else 0.93)
    l.new(_mr(n, l, _mix(n, l, 0.4, pat, micro), 0.2, 0.8, r_lo, r_hi), p.inputs["Roughness"])
    norm = _bump(n, l, pat, 0.04 if RESTORED else 0.07, 0.00020)
    norm = _bump(n, l, micro, 0.03 if RESTORED else 0.055, 0.00010, norm)
    l.new(norm, p.inputs["Normal"])
    return m


def _build_rayskin():
    """White pearl rayskin (`白鲛鱼皮`) with dense Voronoi dermal denticles!"""
    name = "白鲛鱼皮 · 新琢" if RESTORED else "白鲛鱼皮 · 象牙包浆"
    vp = (0.82, 0.79, 0.71) if RESTORED else (0.62, 0.55, 0.43)
    m, n, l, p = _new_mat(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 390.0
    vor.inputs["Randomness"].default_value = 0.82
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    pearls = _mr(n, l, vor.outputs["Distance"], 0.0, 0.48, 1.0, 0.0, smooth=True)
    cloud = _noise(n, l, tc.outputs["Object"], 36.0, 3.0, 0.58)
    if RESTORED:
        c = _mix(n, l, pearls, (0.60, 0.57, 0.50), (0.89, 0.86, 0.79))
        c = _mix(n, l, 0.14, c, _ramp(n, l, cloud, [(0.2, (0.72, 0.69, 0.62)), (0.8, (0.94, 0.92, 0.85))]))
        r_lo, r_hi = 0.24, 0.40
    else:
        c = _mix(n, l, pearls, (0.36, 0.30, 0.22), (0.70, 0.63, 0.49))
        c = _mix(n, l, 0.22, c, _ramp(n, l, cloud, [(0.2, (0.46, 0.39, 0.29)), (0.8, (0.76, 0.69, 0.54))]))
        r_lo, r_hi = 0.30, 0.48
    l.new(c, p.inputs["Base Color"])
    _set(p, "Subsurface Weight", 0.12)
    _set(p, "Subsurface Scale", 0.0025)
    _set(p, "Coat Weight", 0.26)
    _set(p, "Coat Roughness", 0.22)
    l.new(_mr(n, l, pearls, 0.0, 1.0, r_hi, r_lo), p.inputs["Roughness"])
    l.new(_bump(n, l, pearls, 0.58, 0.00055), p.inputs["Normal"])
    return m


def _build_makkinro_lacquer():
    """Black push-polished lacquer with delicate sprinkled gold dust (`末金镂`)."""
    name = "黑漆末金镂 · 盛唐" if RESTORED else "黑漆末金镂 · 千年"
    vp = (0.045, 0.036, 0.025) if RESTORED else (0.068, 0.052, 0.036)
    m, n, l, p = _new_mat(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    dust = _noise(n, l, tc.outputs["Object"], 520.0, 3.0, 0.72)
    swirl = _noise(n, l, tc.outputs["Object"], 28.0, 4.5, 0.62, dist=1.35)
    dust_mask = _mr(n, l, dust, 0.64, 0.78, 0.0, 1.0, smooth=True)
    swirl_zone = _mr(n, l, swirl, 0.42, 0.66, 0.0, 0.62 if RESTORED else 0.34, smooth=True)
    sprinkle = n.new("ShaderNodeMath")
    sprinkle.operation = "MULTIPLY"
    l.new(dust_mask, sprinkle.inputs[0])
    l.new(swirl_zone, sprinkle.inputs[1])

    lac_base = (0.007, 0.007, 0.007) if RESTORED else (0.017, 0.014, 0.012)
    lac_var = (0.016, 0.014, 0.011) if RESTORED else (0.032, 0.025, 0.019)
    gold_dust = (0.92, 0.68, 0.24) if RESTORED else (0.72, 0.52, 0.19)
    base = _mix(n, l, swirl, lac_base, lac_var)
    l.new(_mix(n, l, sprinkle.outputs["Value"], base, gold_dust), p.inputs["Base Color"])
    l.new(_mr(n, l, sprinkle.outputs["Value"], 0.0, 1.0, 0.0, 0.92), p.inputs["Metallic"])
    l.new(_mr(n, l, swirl, 0.2, 0.8, 0.09 if RESTORED else 0.16, 0.17 if RESTORED else 0.26), p.inputs["Roughness"])
    _set(p, "Coat Weight", 0.88 if RESTORED else 0.64)
    _set(p, "Coat Roughness", 0.05 if RESTORED else 0.11)
    l.new(_bump(n, l, dust, 0.028 if RESTORED else 0.055, 0.00010), p.inputs["Normal"])
    return m


def _build_jewel(name: str, rgb_hi: tuple[float, float, float], rgb_lo: tuple[float, float, float], rough: float, trans: float = 0.45):
    m, n, l, p = _new_mat(name, rgb_hi)
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 160.0, 3.0, 0.52)
    l.new(_mix(n, l, gr, rgb_lo, rgb_hi), p.inputs["Base Color"])
    _set(p, "Roughness", rough)
    _set(p, "IOR", 1.54)
    _set(p, "Transmission Weight", trans)
    _set(p, "Coat Weight", 0.65)
    _set(p, "Coat Roughness", 0.05)
    return m


def _build_purple_leather():
    m, n, l, p = _new_mat("紫皮带执 · 染革", (0.24, 0.085, 0.155) if RESTORED else (0.14, 0.062, 0.095))
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 180.0, 4.0, 0.65)
    c1 = (0.16, 0.050, 0.10) if RESTORED else (0.095, 0.042, 0.066)
    c2 = (0.31, 0.115, 0.20) if RESTORED else (0.19, 0.088, 0.125)
    l.new(_mix(n, l, gr, c1, c2), p.inputs["Base Color"])
    _set(p, "Roughness", 0.48 if RESTORED else 0.58)
    _set(p, "Sheen Weight", 0.24)
    l.new(_bump(n, l, gr, 0.12, 0.00022), p.inputs["Normal"])
    return m


MAT_STEEL = _build_steel()
MAT_GILT = _build_gilt_silver(True)
MAT_SILVER = _build_gilt_silver(False)
MAT_RAYSKIN = _build_rayskin()
MAT_LACQUER = _build_makkinro_lacquer()
MAT_BLUE_GLASS = _build_jewel(
    "蓝琉璃", (0.040, 0.24, 0.84) if RESTORED else (0.036, 0.165, 0.56),
    (0.015, 0.09, 0.42) if RESTORED else (0.018, 0.075, 0.28),
    0.04 if RESTORED else 0.09, trans=0.44 if RESTORED else 0.30,
)
MAT_GREEN_GLASS = _build_jewel(
    "绿琉璃", (0.055, 0.58, 0.30) if RESTORED else (0.050, 0.37, 0.20),
    (0.02, 0.28, 0.14) if RESTORED else (0.025, 0.18, 0.10),
    0.045 if RESTORED else 0.10, trans=0.42 if RESTORED else 0.26,
)
MAT_CRYSTAL = _build_jewel(
    "天然水晶", (0.96, 0.98, 1.00) if RESTORED else (0.84, 0.84, 0.82),
    (0.78, 0.83, 0.90) if RESTORED else (0.66, 0.65, 0.62),
    0.03 if RESTORED else 0.07, trans=0.78 if RESTORED else 0.58,
)
MAT_PURPLE = _build_purple_leather()
JEWEL_CYCLE = (MAT_BLUE_GLASS, MAT_GREEN_GLASS, MAT_CRYSTAL)


# ---------------------------------------------------------------------------
# Geometry Helpers
# ---------------------------------------------------------------------------
def _attach(ob):
    for old in list(ob.users_collection):
        old.objects.unlink(ob)
    col.objects.link(ob)
    ob.parent = root
    return ob


def make_mesh(name, verts, faces, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    mesh.materials.append(mat)
    return _attach(bpy.data.objects.new(name, mesh))


def make_ellipsoid(name, loc, scale, mat, rot=(0.0, 0.0, 0.0), segs=22, rings=14):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _attach(ob)


def make_tube_batch(name, paths, mat, radius=0.0005, bevel_res=3, res=3):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = res
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    for pts, closed in paths:
        if len(pts) < 2:
            continue
        sp = cu.splines.new("NURBS" if len(pts) >= 4 else "POLY")
        sp.points.add(len(pts) - 1)
        for pt, q in zip(pts, sp.points):
            q.co = (pt[0], pt[1], pt[2], 1.0)
        sp.use_cyclic_u = closed
        if sp.type == "NURBS":
            sp.use_endpoint_u = not closed
            sp.order_u = min(4, len(pts))
    cu.materials.append(mat)
    return _attach(bpy.data.objects.new(name, cu))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def catmull(vals, u: float) -> float:
    u = max(0.0, min(1.0, u))
    seg = u * (len(vals) - 1)
    i = min(len(vals) - 2, int(seg))
    t = seg - i
    a, b, c, d = vals[max(0, i - 1)], vals[i], vals[i + 1], vals[min(len(vals) - 1, i + 2)]
    return 0.5 * ((2 * b) + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (-a + 3 * b - 3 * c + d) * t**3)


def make_bezel_jewel(name, center, normal_y, mat_jewel, rx=0.0036, rz=0.0036):
    """Raised double-stepped gilt bezel housing a glossy high-dome cabochon glass/crystal jewel."""
    cx, cy, cz = center
    bpy.ops.mesh.primitive_torus_add(
        major_segments=26, minor_segments=12, major_radius=rx * 1.04, minor_radius=0.00088,
        location=(cx, cy + normal_y * 0.00055, cz), rotation=(pi / 2.0, 0.0, 0.0),
    )
    bz = bpy.context.object
    bz.name = name + " · 托"
    bz.scale = (1.0, rz / rx, 1.0)
    bz.data.materials.append(MAT_GILT)
    for poly in bz.data.polygons:
        poly.use_smooth = True
    _attach(bz)
    make_ellipsoid(name, (cx, cy + normal_y * 0.00105, cz), (rx * 0.96, 0.0029, rz * 0.96), mat_jewel, segs=22, rings=14)


# ---------------------------------------------------------------------------
# Shōsō-in Exact Proportions (Total 0.999 m, Blade 0.782 m, Hilt 0.185 m, Scabbard 0.815 m)
# X = hilt left (-0.185 .. 0.0), blade right (0.0 .. +0.782); very faint ~9 mm graceful curve!
# ---------------------------------------------------------------------------
BLADE_LEN = 0.782
HILT_LEN = 0.185
SCABBARD_LEN = 0.815
SCABBARD_DZ = -0.105


def spine_z(u: float) -> float:
    """Near-straight Tang Hengdao with subtle aristocratic ~9 mm lift toward the kissaki."""
    return 0.009 * (u**2.1)


def blade_half_w(u: float) -> float:
    keys = [0.0172, 0.0165, 0.0156, 0.0148, 0.0142, 0.0138, 0.0135, 0.0132, 0.0124, 0.0086, 0.00006]
    return catmull(keys, u)


def blade_half_thick(u: float) -> float:
    keys = [0.0040, 0.0036, 0.0032, 0.0029, 0.0026, 0.0023, 0.0021, 0.0018, 0.0015, 0.0011, 0.00008]
    return catmull(keys, u)


def build_blade():
    """Kiriha-zukuri / double-edged kissaki (`锋两刃造`) straight Tang saber blade."""
    nu = 150
    s_list = [1.0, 0.92, 0.62, 0.25, -0.15, -0.58, -0.88, -1.0]
    ring = [(s, -1) for s in s_list] + [(s, 1) for s in reversed(s_list[1:-1])]
    nr = len(ring)
    verts, faces = [], []
    for i in range(nu + 1):
        u = i / nu
        x = BLADE_LEN * u
        zc = spine_z(u)
        hw = blade_half_w(u)
        ht = blade_half_thick(u)
        # Transition smoothly from single-edged flat-backed blade to symmetrical double-edged tip (`锋两刃造`)!
        dbl = smoothstep(0.76, 0.92, u)
        tip_shift = 0.0055 * smoothstep(0.84, 1.0, u)
        for s, sg in ring:
            if s >= 0.25:
                single_y = ht * (0.98 - 0.14 * ((s - 0.25) / 0.75) ** 2)
            else:
                t = max(0.0, (s + 1.0) / 1.25)
                single_y = 0.00024 + (ht * 0.98 - 0.00024) * (t**0.92)
            # Double-edged diamond section near the point (`锋两刃`).
            sym_y = 0.00022 + (ht * 0.95 - 0.00022) * (1.0 - abs(s)) ** 0.95
            y = sg * (single_y * (1.0 - dbl) + sym_y * dbl)
            verts.append((x, y, zc + tip_shift + s * hw))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, (i + 1) * nr + j, (i + 1) * nr + k, i * nr + k))
    faces.append(tuple(reversed(range(nr))))
    faces.append(tuple(range(nu * nr, (nu + 1) * nr)))
    make_mesh("盛唐大刀 · 锋两刃钢身", verts, faces, MAT_STEEL, smooth=True)

    # Silver-gilt collar (habaki / `吞口鎺`) hugging blade root snugly.
    def _collar_box(x0, x1, hz0, hy0, hz1, hy1, mat, name):
        vv, ff = [], []
        nr_c = 40
        for i in range(2):
            t = float(i)
            x = x0 + (x1 - x0) * t
            hz = hz0 + (hz1 - hz0) * t
            hy = hy0 + (hy1 - hy0) * t
            for j in range(nr_c):
                a = 2.0 * pi * j / nr_c
                vv.append((x, hy * (abs(cos(a)) ** 0.70) * (1 if cos(a) >= 0 else -1), hz * (abs(sin(a)) ** 0.85) * (1 if sin(a) >= 0 else -1)))
        for j in range(nr_c):
            k = (j + 1) % nr_c
            ff.append((j, nr_c + j, nr_c + k, k))
        ff.extend([tuple(reversed(range(nr_c))), tuple(range(nr_c, 2 * nr_c))])
        return make_mesh(name, vv, ff, mat, smooth=True)

    _collar_box(0.002, 0.036, 0.0202, 0.0068, 0.0185, 0.0056, MAT_GILT, "刀挡 · 银底鎏金")
    _collar_box(0.002, 0.008, 0.0212, 0.0076, 0.0208, 0.0073, MAT_SILVER, "刀挡 · 银垫圈")


def _six_petal_rosette_paths(cx, cy, cz, rx, rz, side):
    """Authentic Tang six-lobed floral motif (`六叶宝相花`)."""
    paths = []
    paths.append(([(cx + rx * 0.28 * cos(2 * pi * k / 12), cy + side * 0.0004, cz + rz * 0.28 * sin(2 * pi * k / 12)) for k in range(12)], True))
    for i in range(6):
        a = 2.0 * pi * i / 6.0
        ca, sa, na, nb = cos(a), sin(a), -sin(a), cos(a)
        pts = [
            (cx + rx * 0.28 * ca, cy + side * 0.0004, cz + rz * 0.28 * sa),
            (cx + rx * 0.72 * ca + rx * 0.28 * na, cy + side * 0.0004, cz + rz * 0.72 * sa + rz * 0.28 * nb),
            (cx + rx * 1.05 * ca, cy + side * 0.0004, cz + rz * 1.05 * sa),
            (cx + rx * 0.72 * ca - rx * 0.28 * na, cy + side * 0.0004, cz + rz * 0.72 * sa - rz * 0.28 * nb),
        ]
        paths.append((pts, True))
    return paths


def _tang_scroll_paths(x0, x1, z_lo, z_hi, y_fn, side, waves=3, counter_phase=False):
    """Flowing plump Tang arabesque scroll (`唐草卷云纹`) with optional mirrored counter-vine."""
    paths = []
    zc = 0.5 * (z_lo + z_hi)
    amp = 0.36 * (z_hi - z_lo)
    ph = pi if counter_phase else 0.0
    main = [
        (
            x0 + (x1 - x0) * k / (waves * 16),
            y_fn(x0 + (x1 - x0) * k / (waves * 16), zc + amp * sin(waves * pi * k / (waves * 16) + ph)) * side,
            zc + amp * sin(waves * pi * k / (waves * 16) + ph),
        )
        for k in range(waves * 16 + 1)
    ]
    paths.append((main, False))
    for i in range(waves):
        tc = (i + 0.5) / waves
        xc = x0 + (x1 - x0) * tc
        sg = (-1.0 if counter_phase else 1.0) * (1.0 if i % 2 == 0 else -1.0)
        dx = (x1 - x0) / waves
        curl = []
        for k in range(16):
            t = k / 15.0
            ang = 2.0 * pi * (1.28 * t) * sg
            r = 1.0 - 0.78 * t
            xx = xc + dx * 0.32 * r * cos(ang)
            zz = zc + sg * amp * 0.50 + amp * 0.62 * r * sin(ang)
            curl.append((xx, y_fn(xx, zz) * side, zz))
        paths.append((curl, False))
    return paths


def build_hilt_and_guard():
    """Compact scalloped Tang guard (`小镡`), white rayskin grip (`白鲛鱼皮`), & inlaid pommel cap."""
    # Compact thick oval Tang guard (no huge Ming/Qing disc!).
    nr, n_p = 64, 6
    prof = [(0.0, -0.0050), (0.86, -0.0046), (1.0, -0.0022), (1.0, 0.0022), (0.86, 0.0046), (0.0, 0.0050)]
    verts, faces = [], []
    for i in range(nr):
        a = 2.0 * pi * i / nr
        sc = 1.0 + 0.045 * cos(6.0 * a)  # subtle 6-lobe Tang floral silhouette
        for rf, xo in prof:
            verts.append((xo, 0.0205 * sc * rf * cos(a), 0.0315 * sc * rf * sin(a)))
    for i in range(nr):
        ni = (i + 1) % nr
        for j in range(n_p):
            nj = (j + 1) % n_p
            faces.append((i * n_p + j, ni * n_p + j, ni * n_p + nj, i * n_p + nj))
    make_mesh("小镡 · 银底鎏金", verts, faces, MAT_GILT, smooth=True)
    # Recessed silver inner flange ring & tiny jewel studs around guard face.
    for xo in (-0.0048, 0.0048):
        rim = [(xo, 0.0175 * (1.0 + 0.045 * cos(6 * 2 * pi * i / 48)) * cos(2 * pi * i / 48), 0.0272 * (1.0 + 0.045 * cos(6 * 2 * pi * i / 48)) * sin(2 * pi * i / 48)) for i in range(48)]
        make_tube_batch("小镡 · 银圈", [(rim, True)], MAT_SILVER, radius=0.00075)

    # White pearl rayskin wooden hilt (length 0.180 m, graceful slight downward poise).
    nu, nr_h = 56, 48
    verts, faces = [], []
    for i in range(nu + 1):
        t = i / nu
        x = -0.005 - (HILT_LEN - 0.006) * t
        zc = -0.0045 * (t**1.65)
        hz = 0.0168 - 0.0014 * sin(pi * t) - 0.0010 * t
        hy = 0.0108 - 0.0008 * t
        for j in range(nr_h):
            a = 2.0 * pi * j / nr_h
            verts.append((x, hy * (abs(cos(a)) ** 0.78) * (1 if cos(a) >= 0 else -1), zc + hz * (abs(sin(a)) ** 0.88) * (1 if sin(a) >= 0 else -1)))
    for i in range(nu):
        for j in range(nr_h):
            k = (j + 1) % nr_h
            faces.append((i * nr_h + j, i * nr_h + k, (i + 1) * nr_h + k, (i + 1) * nr_h + j))
    faces.extend([tuple(reversed(range(nr_h))), tuple(range(nu * nr_h, (nu + 1) * nr_h))])
    make_mesh("白鲛鱼皮 · 刀柄", verts, faces, MAT_RAYSKIN, smooth=True)

    # Silver-gilt openwork ferrule (`柄箍`), mid collar & Tang domed pommel cap (`柄首`)!
    def _hilt_sleeve(x0, x1, expand, name, mat=MAT_GILT):
        vv, ff = [], []
        for i in range(16):
            tt = i / 15.0
            x = x0 + (x1 - x0) * tt
            u_h = min(1.0, max(0.0, (-x - 0.005) / (HILT_LEN - 0.006)))
            zc = -0.0045 * (u_h**1.65)
            hz = 0.0168 - 0.0014 * sin(pi * u_h) - 0.0010 * u_h + expand
            hy = 0.0108 - 0.0008 * u_h + expand
            end_cap = 1.0 if (x1 > -0.17 or tt < 0.76) else sqrt(max(0.08, 1.0 - ((tt - 0.76) / 0.25) ** 2))
            for j in range(44):
                a = 2.0 * pi * j / 44.0
                vv.append((x, hy * end_cap * (abs(cos(a)) ** 0.78) * (1 if cos(a) >= 0 else -1), zc + hz * end_cap * (abs(sin(a)) ** 0.88) * (1 if sin(a) >= 0 else -1)))
        for i in range(15):
            for j in range(44):
                k = (j + 1) % 44
                ff.append((i * 44 + j, i * 44 + k, (i + 1) * 44 + k, (i + 1) * 44 + j))
        ff.extend([tuple(reversed(range(44))), tuple(range(15 * 44, 16 * 44))])
        return make_mesh(name, vv, ff, mat, smooth=True)

    _hilt_sleeve(-0.005, -0.036, 0.0011, "柄箍 · 银底鎏金")
    _hilt_sleeve(-0.146, -0.192, 0.0014, "柄首 · 银底鎏金")
    # Decorative silver rivets / `六叶` rosettes & glass jewels on hilt mounts!
    for j_i, (jx, jz, j_mat) in enumerate(((-0.020, 0.0, MAT_BLUE_GLASS), (-0.163, -0.0035, MAT_GREEN_GLASS), (-0.176, -0.0040, MAT_CRYSTAL))):
        for side in (-1.0, 1.0):
            make_bezel_jewel(f"柄饰 · 琉璃水晶{j_i}", (jx, side * 0.0114, jz), side, j_mat, rx=0.0032, rz=0.0032)
    # Tang scrollwork wrapping ferrule & pommel cap (lush twin interwoven vines!).
    all_scrolls = []
    for side in (-1.0, 1.0):
        for cp in (False, True):
            all_scrolls.extend(_tang_scroll_paths(-0.034, -0.007, -0.0115, 0.0115, lambda x, z: 0.0124, side, waves=2, counter_phase=cp))
            all_scrolls.extend(_tang_scroll_paths(-0.181, -0.149, -0.014, 0.006, lambda x, z: 0.0122, side, waves=2, counter_phase=cp))
        all_scrolls.extend(_six_petal_rosette_paths(-0.095, side * 0.0108, -0.0018, 0.0068, 0.0068, side))
    make_tube_batch("柄部 · 鎏金唐草与六叶", all_scrolls, MAT_SILVER if not RESTORED else MAT_GILT, radius=0.00046)
    # Subtle twin silver-gilt peg pins (`目钉`) anchoring white rayskin hilt.
    for px, pz, jm in ((-0.068, -0.0008, MAT_CRYSTAL), (-0.122, -0.0024, MAT_BLUE_GLASS)):
        for side in (-1.0, 1.0):
            make_bezel_jewel("柄钉 · 嵌宝", (px, side * 0.0102, pz), side, jm, rx=0.0024, rz=0.0024)
    # Silver-gilt cord ring at pommel butt end with delicate braided purple silk cord stub.
    bpy.ops.mesh.primitive_torus_add(
        major_segments=28, minor_segments=10, major_radius=0.0072, minor_radius=0.00135,
        location=(-0.191, 0.0, -0.0046), rotation=(pi / 2.0, 0.0, 0.0),
    )
    pring = bpy.context.object
    pring.name = "柄首 · 系环"
    pring.data.materials.append(MAT_GILT)
    for poly in pring.data.polygons:
        poly.use_smooth = True
    _attach(pring)


# ---------------------------------------------------------------------------
# Black Lacquer `末金镂` Scabbard + Silver-Gilt Jewel Mounts + `紫皮带执`
# ---------------------------------------------------------------------------
def scabbard_dims(u: float) -> tuple[float, float, float]:
    """Return (z_center, half_height, half_thickness) matching 0.815 m Shōsō-in scabbard."""
    zc = SCABBARD_DZ + spine_z(u) * 0.96
    hz = 0.0228 - 0.0036 * u - 0.0022 * smoothstep(0.88, 1.0, u)
    hy = 0.0106 - 0.0018 * u - 0.0012 * smoothstep(0.90, 1.0, u)
    return zc, hz, hy


def _scabbard_shell(name, u0, u1, mat, expand=0.0, nu=72, nr=48, close_hi=False, mountain_hi=False, mountain_lo=False):
    verts, faces = [], []
    for i in range(nu + 1):
        t = i / nu
        for j in range(nr):
            a = 2.0 * pi * j / nr
            sz, sy = sin(a), cos(a)
            u_loc = u0 + (u1 - u0) * t
            # Authentic Shōsō-in `山形 / 葛形` pointed mountain scalloped mount borders!
            if mountain_hi:
                u_loc += 0.011 * (1.0 - abs(sz)) * (t**1.8)
            if mountain_lo:
                u_loc -= 0.011 * (1.0 - abs(sz)) * ((1.0 - t) ** 1.8)
            u_loc = max(0.0, min(1.0, u_loc))
            zc, hz, hy = scabbard_dims(u_loc)
            end_cap = 1.0 if (not close_hi or t < 0.92) else sqrt(max(0.06, 1.0 - ((t - 0.92) / 0.085) ** 2))
            rz = (hz + expand) * end_cap * (abs(sz) ** 0.86) * (1 if sz >= 0 else -1)
            ry = (hy + expand) * end_cap * (abs(sy) ** 0.78) * (1 if sy >= 0 else -1)
            verts.append((u_loc * SCABBARD_LEN, ry, zc + rz))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, (i + 1) * nr + j, (i + 1) * nr + k, i * nr + k))
    if close_hi:
        faces.append(tuple(range(nu * nr, (nu + 1) * nr)))
    return make_mesh(name, verts, faces, mat, smooth=True)


def build_scabbard():
    # Hollow-mouthed black lacquer wood scabbard with sprinkled gold dust (`末金镂`).
    _scabbard_shell("黑漆末金镂 · 刀鞘", 0.0, 0.996, MAT_LACQUER, expand=0.0, nu=128, nr=52, close_hi=True)
    # Dark interior sleeve visible at scabbard mouth.
    _scabbard_shell("鞘口 · 内膛", 0.0, 0.032, MAT_PURPLE, expand=-0.0022, nu=8, nr=32, close_hi=True)

    # Flush delicate gold `末金镂` cloud-bird-floral scrollwork scattered along lacquer body!
    makkin_paths = []
    for side in (-1.0, 1.0):
        for ua, ub, wv in ((0.135, 0.245, 2), (0.310, 0.495, 3), (0.560, 0.835, 4)):
            makkin_paths.extend(
                _tang_scroll_paths(
                    ua * SCABBARD_LEN, ub * SCABBARD_LEN,
                    SCABBARD_DZ - 0.009, SCABBARD_DZ + 0.015,
                    lambda x, z: scabbard_dims(min(1.0, max(0.0, x / SCABBARD_LEN)))[2] + 0.00022,
                    side, waves=wv,
                )
            )
            # Small graceful gold floral medallions between lacquer scrolls.
            mid_u = 0.5 * (ua + ub)
            zc_m, _, hy_m = scabbard_dims(mid_u)
            makkin_paths.extend(_six_petal_rosette_paths(mid_u * SCABBARD_LEN, side * (hy_m + 0.00018), zc_m, 0.0072, 0.0072, side))
    make_tube_batch("黑漆 · 末金镂唐草禽花", makkin_paths, MAT_GILT, radius=0.00032, bevel_res=2)

    # Full High Tang silver-gilt `钿装` mounts with `山形` borders, `六叶` rosettes & glass/crystal jewels!
    mounts = [
        ("鞘口金具 · 银底鎏金", 0.000, 0.118, False, True, 3),
        ("足金具一 · 山形佩箍", 0.258, 0.302, True, True, 2),
        ("足金具二 · 山形佩箍", 0.506, 0.550, True, True, 2),
        ("鞘中饰箍", 0.700, 0.734, True, True, 1),
        ("鞘尾金具 · 银底鎏金", 0.848, 1.000, True, False, 3),
    ]
    mount_scrolls = []
    for idx, (m_name, u0, u1, m_lo, m_hi, n_jewel) in enumerate(mounts):
        _scabbard_shell(m_name, u0, u1, MAT_GILT, expand=0.0014, nu=26, nr=48, close_hi=(u1 >= 0.999), mountain_lo=m_lo, mountain_hi=m_hi)
        # Contrasting silver rims conforming cleanly to the `山形` mount contour!
        for ue, m_flag in ((u0 + 0.0015, -1.0 if m_lo else 0.0), (u1 - 0.0015, 1.0 if m_hi else 0.0)):
            if ue >= 0.992:
                continue
            rim = []
            for k in range(48):
                a = 2.0 * pi * k / 48.0
                sz, sy = sin(a), cos(a)
                ul = max(0.0, min(1.0, ue + m_flag * 0.011 * (1.0 - abs(sz))))
                zc, hz, hy = scabbard_dims(ul)
                rz = (hz + 0.00175) * (abs(sz) ** 0.86) * (1 if sz >= 0 else -1)
                ry = (hy + 0.00175) * (abs(sy) ** 0.78) * (1 if sy >= 0 else -1)
                rim.append((ul * SCABBARD_LEN, ry, zc + rz))
            make_tube_batch("金具 · 银边", [(rim, True)], MAT_SILVER, radius=0.00060)
        # Stud with luminous alternating blue glass, green glass & crystal cabochons!
        for side in (-1.0, 1.0):
            for j in range(n_jewel):
                ju = u0 + (u1 - u0) * ((j + 0.5) / n_jewel)
                if ju > 0.96:
                    ju = 0.955
                zc, _, hy = scabbard_dims(ju)
                jmat = JEWEL_CYCLE[(idx + j) % 3]
                make_bezel_jewel(f"钿装 · 琉璃水晶_{idx}_{j}", (ju * SCABBARD_LEN, side * (hy + 0.0016), zc), side, jmat, rx=0.0038, rz=0.0038)
            # Keep intertwined vines snug inside tapered mount faces (tighter margin on chape!).
            z_span = 0.0076 if u1 >= 0.999 else 0.0092
            amp_band = 0.0052 if u1 >= 0.999 else 0.0064
            x_hi_s = (0.960 if u1 >= 0.999 else min(0.97, u1) - 0.006) * SCABBARD_LEN
            for z_off_s, w_mul in ((-z_span, 2), (z_span, 2)):
                for cp in (False, True):
                    mount_scrolls.extend(
                        _tang_scroll_paths(
                            (u0 + 0.007) * SCABBARD_LEN, x_hi_s,
                            SCABBARD_DZ + z_off_s - amp_band, SCABBARD_DZ + z_off_s + amp_band + 0.0015,
                            lambda x, z: scabbard_dims(min(1.0, max(0.0, x / SCABBARD_LEN)))[2] + 0.00162,
                            side, waves=max(1, n_jewel) * w_mul // 2, counter_phase=cp,
                        )
                    )
    make_tube_batch("金具 · 透雕唐草", mount_scrolls, MAT_SILVER, radius=0.00044)

    # Twin authentic `紫皮带执` suspension brackets & hanging rings (`山字形悬环`) on the spine!
    for b_idx, ub in enumerate((0.280, 0.528), start=1):
        zc, hz, _ = scabbard_dims(ub)
        bx = ub * SCABBARD_LEN
        top_z = zc + hz + 0.0016
        # Sculpted gilt mountain-arch bracket (`山形`).
        arch = [(bx - 0.014, 0.0, top_z - 0.001), (bx - 0.009, 0.0, top_z + 0.009), (bx, 0.0, top_z + 0.012), (bx + 0.009, 0.0, top_z + 0.009), (bx + 0.014, 0.0, top_z - 0.001)]
        make_tube_batch(f"佩箍{b_idx} · 山形提梁", [(arch, False)], MAT_GILT, radius=0.0024)
        bpy.ops.mesh.primitive_torus_add(
            major_segments=32, minor_segments=12, major_radius=0.0088, minor_radius=0.0018,
            location=(bx, 0.0, top_z + 0.016), rotation=(pi / 2.0, 0.0, 0.0),
        )
        ring = bpy.context.object
        ring.name = f"佩箍{b_idx} · 悬环"
        ring.data.materials.append(MAT_GILT)
        for poly in ring.data.polygons:
            poly.use_smooth = True
        _attach(ring)
        # Flat folded `紫皮带执` purple leather collar strap wrapping naturally around the upper ring rim!
        sv, sf = [], []
        n_arc, hw_s, th_s = 28, 0.0038, 0.0014
        r_ring = 0.0018 + th_s * 0.55
        for i in range(n_arc):
            ang = 2.0 * pi * i / n_arc
            # Center of strap encircles the suspension ring wire at the crown (z = top_z + 0.0248).
            cz_s = top_z + 0.0248 + r_ring * sin(ang)
            cy_s = r_ring * cos(ang)
            for sx_off in (-hw_s, hw_s):
                sv.append((bx + sx_off, cy_s, cz_s))
        for i in range(n_arc):
            ni = (i + 1) % n_arc
            sf.append((2 * i, 2 * i + 1, 2 * ni + 1, 2 * ni))
        strap_ob = make_mesh(f"佩箍{b_idx} · 紫皮带执", sv, sf, MAT_PURPLE, smooth=True)
        sol = strap_ob.modifiers.new("Thick strap", "SOLIDIFY")
        sol.thickness = 0.0015
        sol.offset = 1.0


build_blade()
build_hilt_and_guard()
build_scabbard()

root.rotation_euler = (0.0, -0.035, 0.0)
center = Vector((0.310, 0.0, -0.048))

cam_data = bpy.data.cameras.new("展品相机")
cam = bpy.data.objects.new("展品相机", cam_data)
scene.collection.objects.link(cam)
cam.location = Vector((-0.24, -1.72, 0.16))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.type = "ORTHO"
cam_data.ortho_scale = 1.15
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 64 if PREVIEW else 160
scene.cycles.use_denoising = not PREVIEW
scene.render.resolution_x = 2200 if PREVIEW else 2800
scene.render.resolution_y = 1000 if PREVIEW else 1280

studio_lighting(scene, cam, center, power=16.5)
configure_preview(scene, cam, center, distance=1.12, strength=1.25, rotation=0.22)
save_exhibit(scene, OUT / STEM, build_only=BUILD_ONLY)
