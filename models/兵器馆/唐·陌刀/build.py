"""WorldForge / 兵器馆：唐·陌刀（仅复原版 · 据史料考证推想）。

唐代实行严格兵器禁令与不随葬制度，迄今尚无无争议的陌刀实物出土。本作品依据
《唐六典》（“刀之制有四……四曰陌刀，长刀也，步兵所持，盖古之断马剑”）、
《旧唐书·阚棱传》（“长一丈，施两刃”）、《旧唐书·李嗣业传》（“如墙而进，人马俱碎”）
及《新唐书·张兴传》（“重十五斤”）所作的写实军阵重兵器艺术复原。
取通长 2.46 m（双刃长锋 1.04 m + 双手防旋长柄 1.32 m + 配重尾鐏 0.10 m），
全部几何与材质程序化生成，无位图贴图或外部模型。

运行：
  python build.py                 # 自动调用 Blender 生成唐·陌刀-复原版.blend
  blender -b -P build.py -- --preview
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

    raise SystemExit(launch_artwork(__file__, sys.argv[1:], defaults=[["--build-only"]]))

import bmesh
from mathutils import Vector

from shared.blender.exhibit import configure_preview, save_exhibit, studio_lighting

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
PREVIEW = "--preview" in sys.argv
BUILD_ONLY = "--build-only" in sys.argv
STEM = f"{MODEL_DIR.name}-复原版"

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
scene["exhibit_title"] = "唐·陌刀"
scene["visual_variant"] = "史料推想复原版（无确凿存世实物）"
scene["source_note"] = "据《唐六典》《旧唐书》《新唐书》记载所作写实艺术复原"

col = bpy.data.collections.new("唐·陌刀 · 史料复原")
scene.collection.children.link(col)
root = bpy.data.objects.new("展品坐标", None)
col.objects.link(root)


# ---------------------------------------------------------------------------
# Procedural Material Library (austere High Tang military aesthetic, zero TEX_IMAGE)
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


def _set(node, key, val):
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


def _build_heavy_steel():
    m, n, l, p = _new_mat("重钢 · 陌刀双刃", (0.54, 0.57, 0.63))
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.022
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.8, 1.0, 32.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    grain = _noise(n, l, mp.outputs["Vector"], 34.0, 3.6, 0.55, dist=0.28)
    polish = _noise(n, l, mp.outputs["Vector"], 90.0, 2.5, 0.50)
    base = _ramp(n, l, grain, [(0.18, (0.45, 0.48, 0.54)), (0.52, (0.56, 0.59, 0.65)), (0.86, (0.67, 0.70, 0.76))])
    ao_fac = _mr(n, l, ao.outputs["AO"], 0.15, 0.85, 0.48, 0.0, smooth=True)
    l.new(_mix(n, l, ao_fac, base, (0.10, 0.11, 0.14)), p.inputs["Base Color"])
    _set(p, "Metallic", 0.98)
    _set(p, "Anisotropic", 0.56)
    _set(p, "Coat Weight", 0.18)
    _set(p, "Coat Roughness", 0.08)
    l.new(_mr(n, l, polish, 0.2, 0.8, 0.09, 0.17), p.inputs["Roughness"])
    norm = _bump(n, l, grain, 0.012, 0.00010)
    norm = _bump(n, l, polish, 0.014, 0.00007, norm)
    l.new(norm, p.inputs["Normal"])
    return m


def _build_forged_iron():
    m, n, l, p = _new_mat("乌铁 · 军阵锻具", (0.075, 0.076, 0.084))
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.018
    big = _noise(n, l, tc.outputs["Object"], 24.0, 4.2, 0.66)
    fine = _noise(n, l, tc.outputs["Object"], 160.0, 3.6, 0.70)
    f = _mix(n, l, 0.45, big, fine)
    base = _ramp(n, l, f, [(0.18, (0.032, 0.034, 0.042)), (0.55, (0.068, 0.070, 0.078)), (0.88, (0.115, 0.116, 0.124))])
    ao_fac = _mr(n, l, ao.outputs["AO"], 0.2, 0.85, 0.45, 0.0, smooth=True)
    l.new(_mix(n, l, ao_fac, base, (0.018, 0.018, 0.022)), p.inputs["Base Color"])
    _set(p, "Metallic", 0.90)
    l.new(_mr(n, l, f, 0.2, 0.8, 0.30, 0.46), p.inputs["Roughness"])
    norm = _bump(n, l, big, 0.14, 0.00060)
    norm = _bump(n, l, fine, 0.12, 0.00022, norm)
    l.new(norm, p.inputs["Normal"])
    return m


def _build_military_brass():
    m, n, l, p = _new_mat("暗铜 · 包边饰钉", (0.64, 0.45, 0.16))
    tc = n.new("ShaderNodeTexCoord")
    pat = _noise(n, l, tc.outputs["Object"], 48.0, 4.0, 0.64)
    l.new(_ramp(n, l, pat, [(0.18, (0.38, 0.25, 0.088)), (0.55, (0.62, 0.43, 0.155)), (0.88, (0.76, 0.56, 0.22))]), p.inputs["Base Color"])
    _set(p, "Metallic", 0.94)
    l.new(_mr(n, l, pat, 0.2, 0.8, 0.22, 0.36), p.inputs["Roughness"])
    l.new(_bump(n, l, pat, 0.06, 0.00025), p.inputs["Normal"])
    return m


def _build_dark_wood():
    m, n, l, p = _new_mat("黑漆梣木 · 长柄", (0.085, 0.052, 0.032))
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.5, 22.0, 22.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    grain = _noise(n, l, mp.outputs["Vector"], 14.0, 5.0, 0.66, dist=0.8)
    l.new(_ramp(n, l, grain, [(0.16, (0.036, 0.022, 0.014)), (0.55, (0.078, 0.046, 0.027)), (0.88, (0.130, 0.080, 0.046))]), p.inputs["Base Color"])
    _set(p, "Coat Weight", 0.28)
    _set(p, "Coat Roughness", 0.28)
    l.new(_mr(n, l, grain, 0.2, 0.8, 0.36, 0.54), p.inputs["Roughness"])
    l.new(_bump(n, l, grain, 0.18, 0.00045), p.inputs["Normal"])
    return m


def _build_leather_wrap():
    m, n, l, p = _new_mat("深褐牛革 · 双握缠带", (0.17, 0.088, 0.042))
    tc = n.new("ShaderNodeTexCoord")
    w = _noise(n, l, tc.outputs["Object"], 160.0, 4.0, 0.68)
    l.new(_ramp(n, l, w, [(0.2, (0.095, 0.046, 0.022)), (0.6, (0.175, 0.092, 0.044)), (0.9, (0.245, 0.132, 0.064))]), p.inputs["Base Color"])
    _set(p, "Roughness", 0.56)
    _set(p, "Sheen Weight", 0.18)
    l.new(_bump(n, l, w, 0.20, 0.00035), p.inputs["Normal"])
    return m


MAT_STEEL = _build_heavy_steel()
MAT_IRON = _build_forged_iron()
MAT_BRASS = _build_military_brass()
MAT_WOOD = _build_dark_wood()
MAT_LEATHER = _build_leather_wrap()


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


def make_tube_batch(name, paths, mat, radius=0.001, res=3, bevel_res=3):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = res
    cu.bevel_depth = radius
    cu.bevel_resolution = bevel_res
    cu.use_fill_caps = True
    for pts, closed in paths:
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


def make_ellipsoid(name, loc, scale, mat, segs=18, rings=10):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.data.materials.append(mat)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return _attach(ob)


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


# ---------------------------------------------------------------------------
# Modao Proportions (Total 2.46 m: spike 0.10 + shaft 1.32 + blade 1.04)
# Guard centered at X = 0.0; butt spike tip at X = -1.42; blade tip at X = +1.04.
# ---------------------------------------------------------------------------
BLADE_LEN = 1.040
SHAFT_LEN = 1.320


def blade_half_w(u: float) -> float:
    """Colossal symmetrical double-edged (`施两刃`) Modao blade flaring slightly before armor-piercing tip."""
    keys = [0.0335, 0.0320, 0.0318, 0.0326, 0.0342, 0.0362, 0.0378, 0.0370, 0.0310, 0.0178, 0.00008]
    return catmull(keys, u)


def blade_half_thick(u: float) -> float:
    """Heavy rigid central spine tapering smoothly to the point."""
    keys = [0.0072, 0.0067, 0.0062, 0.0058, 0.0053, 0.0049, 0.0044, 0.0038, 0.0031, 0.0022, 0.00010]
    return catmull(keys, u)


def build_blade():
    nu = 160
    s_half = [-1.0, -0.92, -0.76, -0.56, -0.40, -0.29, -0.21, -0.13, -0.05, 0.0]
    s_list = s_half + [-x for x in reversed(s_half[:-1])]
    ring = [(s, -1) for s in s_list] + [(s, 1) for s in reversed(s_list[1:-1])]
    nr = len(ring)

    verts, faces = [], []
    for i in range(nu + 1):
        u = i / nu
        x = BLADE_LEN * u
        hw = blade_half_w(u)
        ht = blade_half_thick(u)
        # Twin deep parallel I-beam fullers (`双面工字减重血槽`) from u=0.10..0.76!
        f_u = smoothstep(0.08, 0.13, u) * (1.0 - smoothstep(0.71, 0.78, u))
        for s, sg in ring:
            a = abs(s)
            # Crisp hexagonal-diamond double-edged section.
            if a <= 0.12:
                base = ht * (1.0 - 0.06 * (a / 0.12) ** 2)
            else:
                t = (a - 0.12) / 0.88
                base = max(0.00038, ht * 0.94 * ((1.0 - t) ** 0.95))
            if f_u > 0.001:
                g = max(0.0, 1.0 - ((a - 0.28) / 0.13) ** 2)
                base = max(0.0011, base * (1.0 - 0.48 * (g**1.35) * f_u))
            verts.append((x, sg * base, s * hw))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, (i + 1) * nr + j, (i + 1) * nr + k, i * nr + k))
    faces.append(tuple(reversed(range(nr))))
    faces.append(tuple(range(nu * nr, (nu + 1) * nr)))
    make_mesh("唐陌刀 · 双刃重锋", verts, faces, MAT_STEEL, smooth=True)


def build_collar_and_guard():
    """Austere forged-iron beast-shoulder blade collar (`吞口`) & thick octagonal infantry guard."""
    # Heavy forged-iron tunkou collar (x = 0.014 .. 0.095).
    nr_c = 44
    vv, ff = [], []
    for i in range(18):
        t = i / 17.0
        x = 0.014 + 0.082 * t
        flare = 1.0 + 0.16 * ((1.0 - t) ** 1.4)
        hz = 0.0365 * flare
        hy = 0.0122 * flare
        for j in range(nr_c):
            a = 2.0 * pi * j / nr_c
            sz, sy = sin(a), cos(a)
            xs = x - 0.012 * (1.0 - abs(sz)) * smoothstep(0.62, 1.0, t)
            vv.append((xs, hy * (abs(sy) ** 0.72) * (1 if sy >= 0 else -1), hz * (abs(sz) ** 0.86) * (1 if sz >= 0 else -1)))
    for i in range(17):
        for j in range(nr_c):
            k = (j + 1) % nr_c
            ff.append((i * nr_c + j, (i + 1) * nr_c + j, (i + 1) * nr_c + k, i * nr_c + k))
    ff.extend([tuple(reversed(range(nr_c))), tuple(range(17 * nr_c, 18 * nr_c))])
    make_mesh("吞口 · 乌铁厚包", vv, ff, MAT_IRON, smooth=True)
    # Restrained brass framing borders conforming flush to the collar super-ellipse!
    for t_b in (0.08, 0.88):
        flare = 1.0 + 0.16 * ((1.0 - t_b) ** 1.4)
        hz_b, hy_b = 0.0365 * flare + 0.0005, 0.0122 * flare + 0.0005
        xb = 0.014 + 0.082 * t_b
        pts = []
        for k in range(44):
            a = 2.0 * pi * k / 44.0
            sz, sy = sin(a), cos(a)
            xs = xb - (0.012 * (1.0 - abs(sz)) * smoothstep(0.62, 1.0, t_b) if t_b > 0.5 else 0.0)
            pts.append((xs, hy_b * (abs(sy) ** 0.72) * (1 if sy >= 0 else -1), hz_b * (abs(sz) ** 0.86) * (1 if sz >= 0 else -1)))
        make_tube_batch("吞口 · 暗铜箍线", [(pts, True)], MAT_BRASS, radius=0.0014)
    # Central archaic ridge crest & twin boss studs (`兽额棱纹`).
    for side in (-1.0, 1.0):
        make_ellipsoid("吞口 · 护脊棱", (0.048, side * 0.0135, 0.0), (0.024, 0.0030, 0.0085), MAT_IRON)
        for sz in (-0.016, 0.016):
            make_ellipsoid("吞口 · 暗铜铆钉", (0.052, side * 0.0132, sz), (0.0035, 0.0022, 0.0035), MAT_BRASS)

    # Heavy octagonal Tang infantry crossguard (`重铁厚格`, 12.6 cm tall × 3.2 cm thick, crisp chamfered forged iron!).
    nr_g = 96
    prof = [(0.0, -0.0160), (0.86, -0.0156), (0.98, -0.0118), (1.0, -0.0062), (1.0, 0.0062), (0.98, 0.0118), (0.86, 0.0156), (0.0, 0.0160)]
    gv, gf = [], []
    for i in range(nr_g):
        a = 2.0 * pi * i / nr_g
        oct_r = 1.0 - 0.068 * (sin(4.0 * a) ** 2)
        for rf, xo in prof:
            gv.append((xo, 0.0272 * oct_r * rf * cos(a), 0.0628 * oct_r * rf * sin(a)))
    for i in range(nr_g):
        ni = (i + 1) % nr_g
        for j in range(len(prof)):
            nj = (j + 1) % len(prof)
            gf.append((i * len(prof) + j, ni * len(prof) + j, ni * len(prof) + nj, i * len(prof) + nj))
    make_mesh("护格 · 重铁八角", gv, gf, MAT_IRON, smooth=True)
    for xo in (-0.0152, 0.0152):
        rim = [(xo, 0.0252 * (1.0 - 0.068 * sin(4 * 2 * pi * k / 64) ** 2) * cos(2 * pi * k / 64), 0.0582 * (1.0 - 0.068 * sin(4 * 2 * pi * k / 64) ** 2) * sin(2 * pi * k / 64)) for k in range(64)]
        make_tube_batch("护格 · 暗铜包棱", [(rim, True)], MAT_BRASS, radius=0.0017)


def build_long_shaft_and_butt():
    """1.32 m oval anti-rotation hardwood shaft, 4 riveted iron hoops, dual grip wraps & butt spike."""
    nu, nr = 80, 48
    verts, faces = [], []
    for i in range(nu + 1):
        t = i / nu
        x = -0.015 - SHAFT_LEN * t
        # Oval section keeps blade edge orientation tactically true in both hands!
        hz = 0.0252 - 0.0032 * t
        hy = 0.0195 - 0.0022 * t
        for j in range(nr):
            a = 2.0 * pi * j / nr
            verts.append((x, hy * cos(a), hz * sin(a)))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, i * nr + k, (i + 1) * nr + k, (i + 1) * nr + j))
    faces.extend([tuple(reversed(range(nr))), tuple(range(nu * nr, (nu + 1) * nr))])
    make_mesh("陌刀长柄 · 黑漆梣木", verts, faces, MAT_WOOD, smooth=True)

    # 4 heavy forged-iron strengthening hoops with raised brass rivets!
    for hx, hw in ((-0.055, 0.068), (-0.435, 0.044), (-0.855, 0.044), (-1.295, 0.072)):
        t = (-hx - 0.015) / SHAFT_LEN
        hz = 0.0252 - 0.0032 * t + 0.0026
        hy = 0.0195 - 0.0022 * t + 0.0026
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.0, depth=hw, location=(hx, 0.0, 0.0), rotation=(0.0, pi / 2.0, 0.0))
        hp = bpy.context.object
        hp.name = "长柄 · 乌铁加固箍"
        hp.scale = (hz, hy, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        hp.data.materials.append(MAT_IRON)
        bev = hp.modifiers.new("Bevel hoop", "BEVEL")
        bev.width = 0.0020
        bev.segments = 3
        for poly in hp.data.polygons:
            poly.use_smooth = True
        _attach(hp)
        # Flanking brass rim moldings & rivet pins.
        for dx in (-hw * 0.48, hw * 0.48):
            pts = [(hx + dx, (hy + 0.0005) * cos(2 * pi * k / 36), (hz + 0.0005) * sin(2 * pi * k / 36)) for k in range(36)]
            make_tube_batch("铁箍 · 暗铜边", [(pts, True)], MAT_BRASS, radius=0.0011)
        for side in (-1.0, 1.0):
            make_ellipsoid("铁箍 · 铆钉", (hx, side * (hy + 0.0005), 0.0), (0.0034, 0.0024, 0.0034), MAT_BRASS)

    # Twin tightly-abutted leather grip wraps seated FLUSH against iron ferrules (zero bare wood gap!).
    wrap_paths = []
    for xa, xb, turns in ((-0.091, -0.411, 38), (-0.879, -1.257, 45)):
        pts = []
        n_steps = turns * 16
        for k in range(n_steps + 1):
            u = k / n_steps
            x = xa + (xb - xa) * u
            t = (-x - 0.015) / SHAFT_LEN
            hz = 0.0252 - 0.0032 * t + 0.0020
            hy = 0.0195 - 0.0022 * t + 0.0020
            a = 2.0 * pi * turns * u
            pts.append((x, hy * cos(a), hz * sin(a)))
        wrap_paths.append((pts, False))
    make_tube_batch("双握区 · 深褐缠革", wrap_paths, MAT_LEATHER, radius=0.0044, res=2, bevel_res=2)

    # Heavy faceted armor-piercing butt spike (`铁鐏`, counterweight & rear thrusting point!).
    x0 = -1.330
    x1 = -1.425
    sv, sf = [], []
    nr_s = 8  # crisp octagonal iron spike
    for i, (t, r_sc) in enumerate(((0.0, 1.0), (0.28, 0.94), (0.42, 0.72), (0.94, 0.16), (1.0, 0.03))):
        x = x0 + (x1 - x0) * t
        for j in range(nr_s):
            a = 2.0 * pi * j / nr_s + pi / 8.0
            sv.append((x, 0.0195 * r_sc * cos(a), 0.0242 * r_sc * sin(a)))
    for i in range(4):
        for j in range(nr_s):
            k = (j + 1) % nr_s
            sf.append((i * nr_s + j, i * nr_s + k, (i + 1) * nr_s + k, (i + 1) * nr_s + j))
    sf.extend([tuple(reversed(range(nr_s))), tuple(range(4 * nr_s, 5 * nr_s))])
    make_mesh("尾鐏 · 八棱重铁", sv, sf, MAT_IRON, smooth=False)
    # Brass collar flange between rear hoop & spike.
    pts_f = [(x0 - 0.028, 0.0200 * cos(2 * pi * k / 32), 0.0245 * sin(2 * pi * k / 32)) for k in range(32)]
    make_tube_batch("尾鐏 · 暗铜箍", [(pts_f, True)], MAT_BRASS, radius=0.0022)


build_blade()
build_collar_and_guard()
build_long_shaft_and_butt()

root.rotation_euler = (0.0, -0.025, 0.0)
center = Vector((-0.19, 0.0, 0.0))

cam_data = bpy.data.cameras.new("展品相机")
cam = bpy.data.objects.new("展品相机", cam_data)
scene.collection.objects.link(cam)
# Dynamic slightly angled 3/4 view conveying the sheer 2.46 m anti-cavalry reach & crisp double fullers!
cam.location = Vector((-0.82, -3.55, 0.44))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.type = "ORTHO"
cam_data.ortho_scale = 2.66
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 64 if PREVIEW else 160
scene.cycles.use_denoising = not PREVIEW
scene.render.resolution_x = 2400 if PREVIEW else 3200
scene.render.resolution_y = 760 if PREVIEW else 1010

studio_lighting(scene, cam, center, power=16.5)
configure_preview(scene, cam, center, distance=2.55, strength=1.25, rotation=0.22)
save_exhibit(scene, OUT / STEM, build_only=BUILD_ONLY)
