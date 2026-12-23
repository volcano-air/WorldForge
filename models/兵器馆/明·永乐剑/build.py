"""WorldForge / 兵器馆：明·永乐剑（藏汉工艺融合 · 艺术化数字展示模型）。

参考英国皇家军械博物馆（Royal Armouries，馆藏编号 XXVIS.295，约公元 1420 年）公开档案：
全长 90.3 cm、剑刃长 76.0 cm、铁质鎏金鼓腹长方鱼子点纹剑柄、三瓣如意云头火焰龙纹剑首、
高浮雕凶猛兽面护格（鎏金眉须、镀银獠牙、钳状角、爪饰及卷鬃）、菱形截面双刃直剑（据档案
无官方文字铭文，故不添加伪造款识）、木胎绿染革包鎏金铁边与红丝喉衬剑鞘。
全部几何、浮雕与材质均由代码程序化生成，无位图贴图或外部模型；并非馆藏精密测绘文件。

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
scene["exhibit_title"] = "明·永乐剑"
scene["visual_variant"] = "推想复原版" if RESTORED else "现存版"
scene["source_note"] = "Royal Armouries XXVIS.295 公开档案参考，艺术化数字展示，无伪造铭文"

col = bpy.data.collections.new("明·永乐剑 · 数字藏品")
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


def _build_steel():
    m, n, l, p = _new_mat("精钢 · 菱脊双刃", (0.64, 0.68, 0.74) if RESTORED else (0.46, 0.48, 0.52))
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.8, 1.0, 34.0)
    l.new(tc.outputs["Object"], mp.inputs["Vector"])
    gr = _noise(n, l, mp.outputs["Vector"], 34.0, 3.0, 0.54)
    c = _ramp(
        n, l, gr,
        [(0.2, (0.58, 0.62, 0.68)), (0.55, (0.70, 0.74, 0.80)), (0.88, (0.82, 0.85, 0.90))]
        if RESTORED
        else [(0.2, (0.37, 0.39, 0.42)), (0.55, (0.48, 0.50, 0.53)), (0.88, (0.60, 0.61, 0.63))],
    )
    l.new(c, p.inputs["Base Color"])
    _set(p, "Metallic", 0.99 if RESTORED else 0.96)
    _set(p, "Anisotropic", 0.56)
    _set(p, "Coat Weight", 0.22 if RESTORED else 0.12)
    _set(p, "Coat Roughness", 0.06 if RESTORED else 0.12)
    l.new(_mr(n, l, gr, 0.2, 0.8, 0.07 if RESTORED else 0.12, 0.13 if RESTORED else 0.20), p.inputs["Roughness"])
    l.new(_bump(n, l, gr, 0.010 if RESTORED else 0.018, 0.00006), p.inputs["Normal"])
    return m


def _build_gilt_iron(is_punched_grip: bool = False):
    name = "铁质鎏金 · 鱼子柄" if is_punched_grip else ("铁质鎏金 · 明初赤金" if RESTORED else "铁质鎏金 · 古金露铁")
    vp = (0.87, 0.61, 0.19) if RESTORED else (0.71, 0.49, 0.16)
    m, n, l, p = _new_mat(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.014
    pat = _noise(n, l, tc.outputs["Object"], 64.0, 4.0, 0.64)
    micro = _noise(n, l, tc.outputs["Object"], 340.0, 2.8, 0.6)
    if RESTORED:
        gold = _ramp(n, l, pat, [(0.2, (0.76, 0.50, 0.14)), (0.55, (0.90, 0.63, 0.21)), (0.88, (0.98, 0.75, 0.30))])
        crev = (0.20, 0.11, 0.032)
        r_lo, r_hi = 0.12, 0.22
        ao_s = 0.52
    else:
        gold = _ramp(n, l, pat, [(0.2, (0.48, 0.32, 0.105)), (0.55, (0.69, 0.47, 0.155)), (0.88, (0.82, 0.58, 0.22))])
        iron_wear = _mr(n, l, _noise(n, l, tc.outputs["Object"], 48.0, 3.8, 0.65), 0.65, 0.80, 0.0, 0.46, smooth=True)
        gold = _mix(n, l, iron_wear, gold, (0.088, 0.068, 0.052))
        crev = (0.052, 0.038, 0.026)
        r_lo, r_hi = 0.20, 0.34
        ao_s = 0.72
    ao_fac = _mr(n, l, ao.outputs["AO"], 0.16, 0.88, ao_s, 0.0, smooth=True)
    col_out = _mix(n, l, ao_fac, gold, crev)
    norm = _bump(n, l, pat, 0.045 if RESTORED else 0.08, 0.00022)
    norm = _bump(n, l, micro, 0.035 if RESTORED else 0.06, 0.00010, norm)
    if is_punched_grip:
        # Fine densely-packed hammered royal goldsmith fish-roe dimples (`铁锤细鱼子纹`).
        vor = n.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 820.0
        vor.inputs["Randomness"].default_value = 0.78
        l.new(tc.outputs["Object"], vor.inputs["Vector"])
        dots = _mr(n, l, vor.outputs["Distance"], 0.12, 0.42, 0.0, 1.0, smooth=True)
        col_out = _mix(n, l, dots, (0.30, 0.21, 0.082) if not RESTORED else (0.50, 0.34, 0.105), col_out)
        norm = _bump(n, l, dots, 0.38, 0.00028, norm)
    l.new(col_out, p.inputs["Base Color"])
    _set(p, "Metallic", 0.96 if RESTORED else 0.90)
    l.new(_mr(n, l, _mix(n, l, 0.4, pat, micro), 0.2, 0.8, r_lo, r_hi), p.inputs["Roughness"])
    l.new(norm, p.inputs["Normal"])
    return m


def _build_silver_fang():
    m, n, l, p = _new_mat("镀银 · 獠牙", (0.94, 0.94, 0.92) if RESTORED else (0.76, 0.74, 0.69))
    _set(p, "Base Color", ((0.94, 0.94, 0.92) if RESTORED else (0.75, 0.73, 0.67)) + (1.0,))
    _set(p, "Metallic", 0.98 if RESTORED else 0.92)
    _set(p, "Roughness", 0.12 if RESTORED else 0.24)
    return m


def _build_dark_iron_recess():
    m, n, l, p = _new_mat("乌铁 · 眼眸暗底", (0.035, 0.032, 0.030))
    _set(p, "Base Color", (0.032, 0.028, 0.025, 1.0))
    _set(p, "Metallic", 0.85)
    _set(p, "Roughness", 0.36)
    return m


def _build_green_leather():
    """Green-dyed pebbled leather scabbard cover (`绿色染色皮革`)."""
    name = "绿革鞘衣 · 翡翠新染" if RESTORED else "绿革鞘衣 · 古沉橄榄"
    vp = (0.065, 0.24, 0.14) if RESTORED else (0.062, 0.135, 0.088)
    m, n, l, p = _new_mat(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 320.0
    vor.inputs["Randomness"].default_value = 0.85
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    cloud = _noise(n, l, tc.outputs["Object"], 26.0, 4.0, 0.64)
    pebble = _mr(n, l, vor.outputs["Distance"], 0.0, 0.56, 1.0, 0.0, smooth=True)
    if RESTORED:
        c = _ramp(n, l, cloud, [(0.18, (0.018, 0.110, 0.058)), (0.55, (0.044, 0.215, 0.118)), (0.90, (0.082, 0.295, 0.165))])
        r_lo, r_hi = 0.30, 0.45
        coat = 0.32
    else:
        c = _ramp(n, l, cloud, [(0.18, (0.018, 0.046, 0.028)), (0.55, (0.044, 0.105, 0.064)), (0.90, (0.082, 0.152, 0.092))])
        r_lo, r_hi = 0.38, 0.54
        coat = 0.20
    c = _mix(n, l, 0.24, c, _mix(n, l, pebble, (0.012, 0.024, 0.015), (0.14, 0.30, 0.18)), "MULTIPLY")
    l.new(c, p.inputs["Base Color"])
    _set(p, "Coat Weight", coat)
    _set(p, "Coat Roughness", 0.22)
    _set(p, "Sheen Weight", 0.16)
    l.new(_mr(n, l, cloud, 0.2, 0.8, r_lo, r_hi), p.inputs["Roughness"])
    l.new(_bump(n, l, pebble, 0.38, 0.00038), p.inputs["Normal"])
    return m


def _build_red_silk():
    m, n, l, p = _new_mat("朱红丝衬", (0.48, 0.052, 0.042) if RESTORED else (0.28, 0.045, 0.036))
    _set(p, "Base Color", ((0.48, 0.052, 0.042) if RESTORED else (0.28, 0.045, 0.036)) + (1.0,))
    _set(p, "Roughness", 0.54)
    _set(p, "Sheen Weight", 0.62)
    return m


MAT_STEEL = _build_steel()
MAT_GILT = _build_gilt_iron(False)
MAT_GRIP = _build_gilt_iron(True)
MAT_SILVER = _build_silver_fang()
MAT_IRON = _build_dark_iron_recess()
MAT_GREEN = _build_green_leather()
MAT_SILK = _build_red_silk()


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


def make_tube_batch(name, paths, mat, radius=0.0008, res=3, bevel_res=3):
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
# Exact Museum Proportions (Total 0.903 m, Blade 0.760 m, Hilt 0.143 m)
# Guard centered at X = 0.0; pommel top at X = -0.143; blade tip at X = +0.760.
# ---------------------------------------------------------------------------
BLADE_LEN = 0.760
SCABBARD_LEN = 0.790
SCABBARD_DZ = -0.118


def blade_half_w(u: float) -> float:
    keys = [0.0202, 0.0192, 0.0182, 0.0172, 0.0162, 0.0152, 0.0141, 0.0128, 0.0108, 0.0068, 0.0008]
    return catmull(keys, u)


def blade_half_thick(u: float) -> float:
    keys = [0.0052, 0.0047, 0.0043, 0.0039, 0.0036, 0.0032, 0.0029, 0.0025, 0.0021, 0.0015, 0.0006]
    return catmull(keys, u)


def build_blade():
    """Straight, clean, double-edged diamond-section jian blade (NO fabricated inscriptions)."""
    nu = 140
    # Crisp 8-facet diamond section (`菱形截面`) with slender flat edge bevels.
    s_list = [1.0, 0.85, 0.42, 0.0, -0.42, -0.85, -1.0]
    ring = [(s, -1) for s in s_list] + [(s, 1) for s in reversed(s_list[1:-1])]
    nr = len(ring)
    verts, faces = [], []
    for i in range(nu + 1):
        u = i / nu
        x = BLADE_LEN * u
        hw = blade_half_w(u)
        ht = blade_half_thick(u)
        for s, sg in ring:
            a = abs(s)
            y = sg * max(0.00024, ht * (1.0 - 0.92 * a))
            verts.append((x, y, s * hw))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, (i + 1) * nr + j, (i + 1) * nr + k, i * nr + k))
    faces.append(tuple(reversed(range(nr))))
    faces.append(tuple(range(nu * nr, (nu + 1) * nr)))
    make_mesh("永乐剑 · 菱脊双刃钢身", verts, faces, MAT_STEEL, smooth=True)


def build_kirtimukha_guard():
    """Fierce Ming imperial Kirtimukha guard faithful to XXVIS.295 (crescent/disc, crab-claw horns, silver fangs, mane curls)."""
    # Solid ornate flame-lobed guard plate wrapping blade root.
    nr, n_p = 96, 6
    prof = [(0.0, -0.0135), (0.82, -0.0124), (1.0, -0.0052), (1.0, 0.0052), (0.82, 0.0124), (0.0, 0.0135)]
    gv, gf = [], []
    for i in range(nr):
        a = 2.0 * pi * i / nr
        sc = 1.0 + 0.14 * (sin(8.0 * a) ** 2) + 0.07 * cos(2.0 * a)
        for rf, xo in prof:
            gv.append((xo + 0.007 * rf * (abs(sin(a)) ** 1.4), 0.0235 * sc * rf * cos(a), 0.0470 * sc * rf * sin(a)))
    for i in range(nr):
        ni = (i + 1) % nr
        for j in range(n_p):
            nj = (j + 1) % n_p
            gf.append((i * n_p + j, ni * n_p + j, ni * n_p + nj, i * n_p + nj))
    make_mesh("剑格 · 饕餮兽面基盘", gv, gf, MAT_GILT, smooth=True)

    # Swirling carved mane curls hugging outer flame halo (`卷鬃火焰`).
    mane_curls = []
    for m_i in range(12):
        a = 2.0 * pi * (m_i + 0.5) / 12.0
        if abs(cos(a)) > 0.72:
            continue
        sc = 1.0 + 0.14 * (sin(8.0 * a) ** 2) + 0.07 * cos(2.0 * a)
        sg_z = 1.0 if sin(a) >= 0 else -1.0
        cx_m = 0.002 + 0.004 * abs(sin(a))
        cy_m = 0.0138 * cos(a)
        cz_m = 0.0445 * sc * sin(a)
        mane_curls.append(([
            (cx_m - 0.005, cy_m, cz_m - sg_z * 0.006),
            (cx_m - 0.006, cy_m * 1.08, cz_m + sg_z * 0.001),
            (cx_m + 0.002, cy_m * 1.05, cz_m + sg_z * 0.006),
            (cx_m + 0.007, cy_m * 0.96, cz_m + sg_z * 0.001),
            (cx_m + 0.003, cy_m * 0.92, cz_m - sg_z * 0.002),
        ], False))
    make_tube_batch("兽面 · 卷鬃旋纹", mane_curls, MAT_GILT, radius=0.0034, res=5, bevel_res=4)

    for side in (-1.0, 1.0):
        yc = side * 0.0155
        # Sculpted angular mask forehead & brow shield (less pug-like rounded ball!).
        make_ellipsoid("兽面 · 颅额", (0.000, yc, 0.0), (0.0170, 0.0088, 0.0275), MAT_GILT, segs=26, rings=16)
        # Authentic XXVIS.295 silvered crescent + golden solar disc (`银弯月与金日轮`) on crown!
        cres = [
            (-0.0045, yc + side * 0.0086, -0.0058),
            (-0.0020, yc + side * 0.0092, -0.0032),
            (-0.0012, yc + side * 0.0094, 0.0000),
            (-0.0020, yc + side * 0.0092, 0.0032),
            (-0.0045, yc + side * 0.0086, 0.0058),
        ]
        make_tube_batch("兽面 · 银新月", [(cres, False)], MAT_SILVER, radius=0.00135, res=5, bevel_res=4)
        make_ellipsoid("兽面 · 金日轮", (-0.0065, yc + side * 0.0094, 0.0), (0.0034, 0.0022, 0.0034), MAT_GILT, segs=18, rings=10)

        # Chiselled flared lion-dragon snout with distinct nostrils & scalloped upper lip!
        make_ellipsoid("兽面 · 鼻脊", (0.0115, yc + side * 0.0068, 0.0), (0.0088, 0.0058, 0.0072), MAT_GILT, segs=18, rings=12)
        make_ellipsoid("兽面 · 上颚唇", (0.0220, yc + side * 0.0032, 0.0), (0.0068, 0.0066, 0.0218), MAT_GILT, segs=20, rings=12)
        # Deep roaring mouth cavity hugging blade shoulder.
        make_ellipsoid("兽面 · 口腔暗槽", (0.0268, yc * 0.72, 0.0), (0.0068, 0.0062, 0.0182), MAT_IRON, segs=16, rings=10)

        for sz in (-1.0, 1.0):
            # Flared nostril curls flanking snout tip!
            make_ellipsoid("兽面 · 鼻翼", (0.0168, yc + side * 0.0066, sz * 0.0064), (0.0046, 0.0040, 0.0042), MAT_GILT, segs=14, rings=10)
            make_ellipsoid("兽面 · 鼻孔", (0.0195, yc + side * 0.0068, sz * 0.0066), (0.0020, 0.0022, 0.0018), MAT_IRON, segs=10, rings=8)

            # Fierce slanted almond-shaped eyes with raised sculpted golden eyelids (NOT round marbles!).
            tilt = -sz * 0.36
            make_ellipsoid("兽面 · 怒目眶", (0.0042, yc + side * 0.0066, sz * 0.0155), (0.0034, 0.0038, 0.0072), MAT_IRON, rot=(0.0, tilt, 0.0), segs=18, rings=10)
            make_ellipsoid("兽面 · 怒目珠", (0.0048, yc + side * 0.0082, sz * 0.0155), (0.0024, 0.0024, 0.0042), MAT_GILT, rot=(0.0, tilt, 0.0), segs=16, rings=10)
            make_ellipsoid("兽面 · 瞳仁", (0.0052, yc + side * 0.0098, sz * 0.0155), (0.0012, 0.0013, 0.0018), MAT_IRON, rot=(0.0, tilt, 0.0), segs=12, rings=8)
            make_tube_batch(
                "兽面 · 雕睑",
                [([
                    (0.0088, yc + side * 0.0074, sz * 0.0098),
                    (0.0032, yc + side * 0.0088, sz * 0.0155),
                    (0.0010, yc + side * 0.0076, sz * 0.0222),
                ], False)],
                MAT_GILT, radius=0.0016, res=5, bevel_res=3,
            )

            # Sharp conical curved SILVERED canine fangs (`镀银獠牙`)!
            for fz, fx, f_len, f_rad in ((0.0138, 0.0252, 0.0108, 0.0027), (0.0074, 0.0256, 0.0074, 0.0020)):
                bpy.ops.mesh.primitive_cone_add(
                    vertices=14, radius1=f_rad, radius2=0.00035, depth=f_len,
                    location=(fx + f_len * 0.35, yc + side * 0.0024, sz * fz),
                    rotation=(0.0, pi / 2.0 - sz * 0.14, 0.0),
                )
                fg = bpy.context.object
                fg.name = "兽面 · 镀银獠牙"
                fg.data.materials.append(MAT_SILVER)
                for poly in fg.data.polygons:
                    poly.use_smooth = True
                _attach(fg)

            # Sweeping chiselled flame brow curving smoothly into compact NURBS crab-claw horns (`蟹钳角`)!
            brow = [
                (0.010, yc + side * 0.0068, sz * 0.006),
                (0.002, yc + side * 0.0088, sz * 0.015),
                (-0.005, yc + side * 0.0076, sz * 0.024),
                (-0.006, yc + side * 0.0052, sz * 0.031),
            ]
            make_tube_batch("兽面 · 浓眉棱", [(brow, False)], MAT_GILT, radius=0.0026, res=6, bevel_res=4)
            claw_a = [
                (-0.005, yc + side * 0.0052, sz * 0.030),
                (-0.006, yc + side * 0.0046, sz * 0.0345),
                (-0.004, yc + side * 0.0040, sz * 0.0385),
                (0.000, yc + side * 0.0036, sz * 0.0398),
            ]
            claw_b = [
                (-0.003, yc + side * 0.0052, sz * 0.030),
                (0.001, yc + side * 0.0048, sz * 0.0335),
                (0.003, yc + side * 0.0044, sz * 0.0372),
                (0.002, yc + side * 0.0038, sz * 0.0395),
            ]
            make_tube_batch("兽面 · 蟹钳角", [(claw_a, False), (claw_b, False)], MAT_GILT, radius=0.0021, res=6, bevel_res=4)

            # Sculpted curled cheek whiskers hugging jaw smoothly + clenched paw-flange beside mouth.
            cheek = [
                (0.014, yc + side * 0.0056, sz * 0.016),
                (0.015, yc + side * 0.0066, sz * 0.025),
                (0.010, yc + side * 0.0056, sz * 0.032),
                (0.004, yc + side * 0.0042, sz * 0.031),
            ]
            make_tube_batch("兽面 · 卷须颊", [(cheek, False)], MAT_GILT, radius=0.0024, res=6, bevel_res=4)
            make_ellipsoid("兽面 · 护口爪掌", (0.0215, yc + side * 0.0030, sz * 0.0228), (0.0056, 0.0042, 0.0046), MAT_GILT, segs=14, rings=10)


def build_hilt_and_pommel():
    """Gibbous rectangular gilt-iron punched-rayskin grip (`鱼子点纹`) + trilobed flame pommel (`三叶剑首`)."""
    # Gibbous rectangular-oval grip (x = -0.012 .. -0.108).
    nu, nr = 44, 48
    verts, faces = [], []
    for i in range(nu + 1):
        t = i / nu
        x = -0.012 - 0.096 * t
        # Swollen mid-belly (`鼓腹`) characteristic of XXVIS.295!
        swell = 1.0 + 0.12 * sin(pi * t)
        hz = 0.0168 * swell
        hy = 0.0112 * swell
        for j in range(nr):
            a = 2.0 * pi * j / nr
            verts.append((x, hy * (abs(cos(a)) ** 0.56) * (1 if cos(a) >= 0 else -1), hz * (abs(sin(a)) ** 0.62) * (1 if sin(a) >= 0 else -1)))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, i * nr + k, (i + 1) * nr + k, (i + 1) * nr + j))
    faces.extend([tuple(reversed(range(nr))), tuple(range(nu * nr, (nu + 1) * nr))])
    make_mesh("永乐剑柄 · 鎏金鱼子纹", verts, faces, MAT_GRIP, smooth=True)

    # Central raised spine ridge flanked by SOLID sculpted teardrop flame-tongue buds along grip!
    flames = []
    for side in (-1.0, 1.0):
        spine = [(-0.016 - 0.088 * k / 24.0, side * (0.0114 * (1.0 + 0.12 * sin(pi * k / 24.0)) + 0.0009), 0.0) for k in range(25)]
        flames.append((spine, False))
        for k in range(7):
            fx = -0.025 - 0.0124 * k
            t = (-fx - 0.012) / 0.096
            fy = side * (0.0114 * (1.0 + 0.12 * sin(pi * t)) + 0.0004)
            for sz in (-1.0, 1.0):
                make_ellipsoid(
                    "剑柄 · 火焰脊苞",
                    (fx - 0.0030, fy, sz * 0.0046),
                    (0.0044, 0.0014, 0.0024),
                    MAT_GILT,
                    rot=(0.0, sz * 0.56, 0.0),
                    segs=14,
                    rings=8,
                )
    make_tube_batch("剑柄 · 火焰脊线", flames, MAT_GILT, radius=0.00088)

    # Stepped lotus collar transitioning grip into the iconic trilobed pommel (`三叶剑首`).
    for cx, hz, hy, dep in ((-0.109, 0.0205, 0.0138, 0.008), (-0.116, 0.0238, 0.0152, 0.006)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=44, radius=1.0, depth=dep, location=(cx, 0.0, 0.0), rotation=(0.0, pi / 2.0, 0.0))
        col_r = bpy.context.object
        col_r.name = "剑首 · 莲瓣承座"
        col_r.scale = (hz, hy, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        col_r.data.materials.append(MAT_GILT)
        bev = col_r.modifiers.new("Bevel", "BEVEL")
        bev.width = 0.0009
        bev.segments = 3
        for poly in col_r.data.polygons:
            poly.use_smooth = True
        _attach(col_r)

    # Iconic trilobed pommel (`三叶如意云头`) — central tall arch flanked by twin side lobes + pearl beading!
    make_ellipsoid("剑首 · 主叶", (-0.132, 0.0, 0.0), (0.0185, 0.0142, 0.0215), MAT_GILT, segs=26, rings=16)
    for sz in (-1.0, 1.0):
        make_ellipsoid("剑首 · 侧叶", (-0.125, 0.0, sz * 0.0185), (0.0125, 0.0120, 0.0145), MAT_GILT, segs=20, rings=12)
    # Fine pearl bead ring around stepped neck collar.
    for k in range(24):
        a = 2.0 * pi * k / 24.0
        make_ellipsoid("剑首 · 珠链", (-0.109, 0.0144 * cos(a), 0.0210 * sin(a)), (0.0011, 0.0011, 0.0011), MAT_GILT, segs=10, rings=6)
    # Sculpted lotus rosette framed inside a recessed dark-iron ring on both faces of the trilobed pommel!
    p_paths = []
    p_dark = []
    for side in (-1.0, 1.0):
        py = side * 0.0138
        make_ellipsoid("剑首 · 宝珠芯", (-0.132, py, 0.0), (0.0042, 0.0028, 0.0042), MAT_GILT, segs=18, rings=10)
        p_dark.append(([(-0.132 + 0.0138 * cos(2 * pi * k / 28), py - side * 0.0003, 0.0138 * sin(2 * pi * k / 28)) for k in range(28)], True))
        for p_i in range(8):
            a = 2.0 * pi * p_i / 8.0
            ca, sa, na, nb = cos(a), sin(a), -sin(a), cos(a)
            pts = [
                (-0.132 + 0.0042 * ca, py + side * 0.0005, 0.0042 * sa),
                (-0.132 + 0.0086 * ca + 0.0030 * na, py + side * 0.0008, 0.0086 * sa + 0.0030 * nb),
                (-0.132 + 0.0128 * ca, py + side * 0.0003, 0.0128 * sa),
                (-0.132 + 0.0086 * ca - 0.0030 * na, py + side * 0.0008, 0.0086 * sa - 0.0030 * nb),
            ]
            p_paths.append((pts, True))
        # Raised gold ruyi lip hugging both side lobes smoothly (no thin floating wire!).
        for sz in (-1.0, 1.0):
            p_paths.append(([(-0.120, py * 0.62, sz * 0.019), (-0.128, py * 0.56, sz * 0.0305), (-0.140, py * 0.42, sz * 0.023), (-0.149, py * 0.22, sz * 0.006)], False))
    make_tube_batch("剑首 · 莲纹暗圈", p_dark, MAT_IRON, radius=0.00075)
    make_tube_batch("剑首 · 盘龙八宝火焰纹", p_paths, MAT_GILT, radius=0.00125)


# ---------------------------------------------------------------------------
# Green-Dyed Leather Scabbard (`绿染革鞘`) + Gilt-Iron Edge Framing + Red Silk Mouth
# ---------------------------------------------------------------------------
def scabbard_dims(u: float) -> tuple[float, float]:
    hz = 0.0260 * (1.0 - 0.34 * u)
    hy = 0.0112 * (1.0 - 0.26 * u)
    return hz, hy


def _scab_shell(name, u0, u1, mat, expand=0.0, nu=64, nr=44, close_hi=False, lotus_lo=False, lotus_hi=False):
    verts, faces = [], []
    for i in range(nu + 1):
        t = i / nu
        for j in range(nr):
            a = 2.0 * pi * j / nr
            sz, sy = sin(a), cos(a)
            u_loc = u0 + (u1 - u0) * t
            # Scalloped lotus-arch cuffs on gilt mounts!
            if lotus_hi:
                u_loc += 0.012 * (1.0 - abs(sz) ** 1.4) * (t**1.8)
            if lotus_lo:
                u_loc -= 0.012 * (1.0 - abs(sz) ** 1.4) * ((1.0 - t) ** 1.8)
            u_loc = max(0.0, min(1.0, u_loc))
            hz, hy = scabbard_dims(u_loc)
            cap = 1.0 if (not close_hi or t < 0.90) else sqrt(max(0.06, 1.0 - ((t - 0.90) / 0.105) ** 2))
            verts.append((u_loc * SCABBARD_LEN, (hy + expand) * cap * (abs(sy) ** 0.72) * (1 if sy >= 0 else -1), SCABBARD_DZ + (hz + expand) * cap * (abs(sz) ** 0.85) * (1 if sz >= 0 else -1)))
    for i in range(nu):
        for j in range(nr):
            k = (j + 1) % nr
            faces.append((i * nr + j, (i + 1) * nr + j, (i + 1) * nr + k, i * nr + k))
    if close_hi:
        faces.append(tuple(range(nu * nr, (nu + 1) * nr)))
    return make_mesh(name, verts, faces, mat, smooth=True)


def build_scabbard():
    # Green-dyed pebbled leather wood core.
    _scab_shell("绿染革 · 剑鞘", 0.0, 0.996, MAT_GREEN, expand=0.0, nu=110, nr=48, close_hi=True)
    # Crimson silk lining peeking inside the scabbard mouth (`红色丝绸内衬`)!
    _scab_shell("鞘口 · 朱红丝衬", 0.0, 0.036, MAT_SILK, expand=-0.0020, nu=10, nr=36, close_hi=True)

    # Full-length gilt-iron edge straps framing spine & bottom edges!
    strap_paths = []
    for s_val in (-1.0, 1.0):
        strap_paths.append(([(u * SCABBARD_LEN, 0.0, SCABBARD_DZ + s_val * (scabbard_dims(u)[0] + 0.0006)) for u in [k / 60.0 for k in range(61)]], False))
    make_tube_batch("剑鞘 · 鎏金包边铁条", strap_paths, MAT_GILT, radius=0.0022)

    # Gilt-iron locket (`琫`), dual suspension bands, and ornate lotus chape (`珌`).
    for m_name, u0, u1, lo_s, hi_s in (
        ("鞘口琫 · 鎏金铁", 0.000, 0.145, False, True),
        ("佩箍一 · 鎏金铁", 0.255, 0.305, True, True),
        ("佩箍二 · 鎏金铁", 0.525, 0.575, True, True),
        ("鞘尾珌 · 鎏金铁", 0.815, 1.000, True, False),
    ):
        _scab_shell(m_name, u0, u1, MAT_GILT, expand=0.00145, nu=26, nr=48, close_hi=(u1 >= 0.999), lotus_lo=lo_s, lotus_hi=hi_s)
        # Beaded horizontal pearl rings framing each gilt fitting (`横向珠串纹`).
        for ub in (u0 + 0.006, min(0.955, u1 - 0.006)):
            hz, hy = scabbard_dims(ub)
            for k in range(28):
                a = 2.0 * pi * k / 28.0
                make_ellipsoid(
                    "鞘件 · 珠串纹",
                    (ub * SCABBARD_LEN, (hy + 0.0018) * cos(a), SCABBARD_DZ + (hz + 0.0018) * sin(a)),
                    (0.0010, 0.0011, 0.0011),
                    MAT_GILT,
                    segs=10,
                    rings=6,
                )
        # Carved dark-iron lotus & diamond-lattice framing panels on locket, bands & chape!
        panels = []
        ua_p, ub_p = u0 + 0.015, min(0.945, u1 - 0.015)
        n_cells = 3 if (ub_p - ua_p) > 0.08 else 1
        du = (ub_p - ua_p) / n_cells
        for side in (-1.0, 1.0):
            for c_i in range(n_cells):
                uc = ua_p + (c_i + 0.5) * du
                hz_c, hy_c = scabbard_dims(uc)
                cy_s = side * (hy_c + 0.00165)
                xc = uc * SCABBARD_LEN
                dx = du * SCABBARD_LEN * 0.36
                dz = hz_c * 0.56
                # Stepped diamond cartouche + recessed inner ring with dark iron contrast.
                frame = [(xc - dx, cy_s, SCABBARD_DZ), (xc, cy_s, SCABBARD_DZ + dz), (xc + dx, cy_s, SCABBARD_DZ), (xc, cy_s, SCABBARD_DZ - dz)]
                panels.append((frame, True))
                # Lotus petal cross inside every panel.
                for p_a in range(4):
                    ang = p_a * pi / 2.0
                    rx, rz = dx * 0.62, dz * 0.62
                    panels.append(([
                        (xc + rx * 0.25 * cos(ang), cy_s, SCABBARD_DZ + rz * 0.25 * sin(ang)),
                        (xc + rx * 0.72 * cos(ang) - rx * 0.20 * sin(ang), cy_s, SCABBARD_DZ + rz * 0.72 * sin(ang) + rz * 0.20 * cos(ang)),
                        (xc + rx * 1.0 * cos(ang), cy_s, SCABBARD_DZ + rz * 1.0 * sin(ang)),
                        (xc + rx * 0.72 * cos(ang) + rx * 0.20 * sin(ang), cy_s, SCABBARD_DZ + rz * 0.72 * sin(ang) - rz * 0.20 * cos(ang)),
                    ], True))
                make_ellipsoid("鞘件 · 莲心暗底", (xc, cy_s - side * 0.0002, SCABBARD_DZ), (min(0.006, dx * 0.42), 0.0008, min(0.006, dz * 0.42)), MAT_IRON, segs=12, rings=8)
            # Crisp unbroken double-ruled dark-iron scalloped border rails framing medallions!
            if n_cells >= 2:
                xa_f, xb_f = ua_p * SCABBARD_LEN, ub_p * SCABBARD_LEN
                hz_m, hy_m = scabbard_dims(0.5 * (ua_p + ub_p))
                cy_f = side * (hy_m + 0.00160)
                for sz_f in (-1.0, 1.0):
                    vine = [(xa_f + (xb_f - xa_f) * k / 32.0, cy_f, SCABBARD_DZ + sz_f * (hz_m * 0.72 + 0.0018 * sin(3 * pi * k / 32.0))) for k in range(33)]
                    panels.append((vine, False))
                    inner_line = [(xa_f + (xb_f - xa_f) * k / 32.0, cy_f, SCABBARD_DZ + sz_f * hz_m * 0.58) for k in range(33)]
                    panels.append((inner_line, False))
        make_tube_batch("鞘件 · 暗铁开光纹", panels, MAT_IRON, radius=0.00072)

    # Suspension arches & hanging rings on the twin bands!
    for b_idx, ub in enumerate((0.280, 0.550), start=1):
        hz, _ = scabbard_dims(ub)
        bx = ub * SCABBARD_LEN
        tz = SCABBARD_DZ + hz + 0.0018
        arch = [(bx - 0.015, 0.0, tz - 0.001), (bx - 0.010, 0.0, tz + 0.009), (bx, 0.0, tz + 0.012), (bx + 0.010, 0.0, tz + 0.009), (bx + 0.015, 0.0, tz - 0.001)]
        make_tube_batch(f"佩箍{b_idx} · 提梁", [(arch, False)], MAT_GILT, radius=0.0023)
        bpy.ops.mesh.primitive_torus_add(
            major_segments=32, minor_segments=12, major_radius=0.0090, minor_radius=0.0019,
            location=(bx, 0.0, tz + 0.016), rotation=(pi / 2.0, 0.0, 0.0),
        )
        rg = bpy.context.object
        rg.name = f"佩箍{b_idx} · 吊环"
        rg.data.materials.append(MAT_GILT)
        for poly in rg.data.polygons:
            poly.use_smooth = True
        _attach(rg)


build_blade()
build_kirtimukha_guard()
build_hilt_and_pommel()
build_scabbard()

root.rotation_euler = (0.0, -0.04, 0.0)
center = Vector((0.320, 0.0, -0.052))

cam_data = bpy.data.cameras.new("展品相机")
cam = bpy.data.objects.new("展品相机", cam_data)
scene.collection.objects.link(cam)
# Slight 3/4 view highlights the embossed Kirtimukha monster mask & silver fangs,
# trilobed flame pommel, diamond steel blade, and green leather gilt-framed scabbard!
cam.location = Vector((-0.24, -1.60, 0.21))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.type = "ORTHO"
cam_data.ortho_scale = 1.07
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 64 if PREVIEW else 160
scene.cycles.use_denoising = not PREVIEW
scene.render.resolution_x = 2200 if PREVIEW else 2800
scene.render.resolution_y = 1050 if PREVIEW else 1340

studio_lighting(scene, cam, center, power=16.5)
configure_preview(scene, cam, center, distance=1.05, strength=1.25, rotation=0.22)
save_exhibit(scene, OUT / STEM, build_only=BUILD_ONLY)
