"""WorldForge / 兵器馆：春秋·吴王夫差矛（艺术化数字展示模型）。

参考湖北省博物馆藏品公开信息（1983 年江陵马山 5 号楚墓出土，通长 29.5 cm、
最宽约 5.5 cm，短阔柳叶矛锋、锐利中脊、双面通长血槽、槽尾浮雕兽首、扁圆内凹
燕尾骹带双耳、吴越菱形暗格纹与“吴王夫差自作用鈼”两行八字错金鸟虫篆铭文）。

重要说明：
- 铭文摒弃现代简化印刷体，改用程序化绘制的**古文字/鸟虫篆风格矢量曲线**（繁体古构
  「吳王夫差 / 自乍甬鈼」，中粗端锐、带鸟喙回折饰笔），属依据公开描述所作的**艺术化
  鸟虫篆视觉近似，并非考古拓本精确描摹**。
- 全部几何、浮雕与材质由代码程序化生成，无位图贴图、外部模型或字体依赖。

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
scene["exhibit_title"] = "吴王夫差矛"
scene["visual_variant"] = "推想复原版" if RESTORED else "现存版"
scene["source_note"] = "湖北省博物馆馆藏信息参考，鸟虫篆为艺术化视觉近似，非精密测绘/拓本"

col = bpy.data.collections.new("吴王夫差矛 · 数字藏品")
scene.collection.children.link(col)
root = bpy.data.objects.new("展品坐标", None)
col.objects.link(root)


# ---------------------------------------------------------------------------
# Crisp Metallic Bronze Material Library (ZERO foggy matte haze, zero TEX_IMAGE)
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


def _build_bronze_plain(name: str, is_dark_trim: bool = False):
    """High-density burnished Wu-Yue tin bronze with crisp micro-casting texture & dark crevices."""
    vp = (0.40, 0.27, 0.115) if RESTORED else (0.18, 0.145, 0.080)
    m, n, l, p = _new_mat(name, vp)
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.011
    big = _noise(n, l, tc.outputs["Object"], 24.0, 4.0, 0.62)
    fine = _noise(n, l, tc.outputs["Object"], 290.0, 3.8, 0.68)
    vor = n.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 460.0
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    pores = _mr(n, l, vor.outputs["Distance"], 0.05, 0.26, 0.0, 1.0, smooth=True)
    f = _mix(n, l, 0.36, big, fine)
    if RESTORED:
        stops = (
            [(0.18, (0.16, 0.105, 0.044)), (0.54, (0.28, 0.188, 0.082)), (0.88, (0.40, 0.275, 0.125))]
            if is_dark_trim
            else [(0.18, (0.31, 0.205, 0.088)), (0.54, (0.45, 0.310, 0.140)), (0.88, (0.56, 0.400, 0.190))]
        )
        crevice = (0.095, 0.062, 0.028)
        r_lo, r_hi = 0.16, 0.27
        met = 0.96
    else:
        # Deep museum black-lacquer-bronze patina (`黑漆古` + warm bronze highlights + sparse green specks).
        stops = (
            [(0.18, (0.036, 0.030, 0.020)), (0.50, (0.082, 0.068, 0.040)), (0.86, (0.140, 0.112, 0.062))]
            if is_dark_trim
            else [
                (0.16, (0.058, 0.048, 0.029)),
                (0.46, (0.145, 0.112, 0.058)),
                (0.72, (0.225, 0.172, 0.088)),
                (0.89, (0.092, 0.132, 0.092)),
            ]
        )
        crevice = (0.028, 0.042, 0.030)
        r_lo, r_hi = 0.22, 0.37
        met = 0.89
    base = _ramp(n, l, f, stops)
    ao_fac = _mr(n, l, ao.outputs["AO"], 0.18, 0.86, 0.64 if not RESTORED else 0.44, 0.0, smooth=True)
    l.new(_mix(n, l, ao_fac, base, crevice), p.inputs["Base Color"])
    _set(p, "Metallic", met)
    l.new(_mr(n, l, f, 0.2, 0.8, r_lo, r_hi), p.inputs["Roughness"])
    norm = _bump(n, l, big, 0.06 if RESTORED else 0.12, 0.00028)
    norm = _bump(n, l, fine, 0.055 if RESTORED else 0.11, 0.00012, norm)
    norm = _bump(n, l, pores, 0.05 if RESTORED else 0.09, 0.00016, norm)
    l.new(norm, p.inputs["Normal"])
    return m


def _build_diamond_blade_mat():
    """RAZOR-SHARP Wu-Yue interlocking metallic diamond dark-grid (zero airbrushed fog!)."""
    name = "吴越青铜 · 锐利菱纹" if RESTORED else "吴越古铜 · 菱格暗纹"
    m, n, l, p = _new_mat(name, (0.44, 0.30, 0.13) if RESTORED else (0.21, 0.16, 0.085))
    tc = n.new("ShaderNodeTexCoord")
    ao = n.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 0.010
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["UV"], sep.inputs["Vector"])

    def op(kind, a, b=None):
        t = n.new("ShaderNodeMath")
        t.operation = kind
        if isinstance(a, (int, float)):
            t.inputs[0].default_value = a
        else:
            l.new(a, t.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                t.inputs[1].default_value = b
            else:
                l.new(b, t.inputs[1])
        return t.outputs["Value"]

    # Tight authentic interlocking rhombic lattice matching the real spear's proportions!
    # UV.x runs 0..1 along blade length (0.195 m); UV.y runs 0..1 across width (0.055 m max).
    # Use slight sinusoidal cast variation (like 越王勾践剑), NOT blurry smudges.
    u = op("MULTIPLY", sep.outputs["X"], 18.0)
    v = op("MULTIPLY", op("SUBTRACT", sep.outputs["Y"], 0.5), 5.2)
    wear = _noise(n, l, tc.outputs["Object"], 78.0, 3.2, 0.62)
    warp = op("MULTIPLY", op("SUBTRACT", wear, 0.5), 0.022 if RESTORED else 0.048)

    def dist_cell(val):
        return op("ABSOLUTE", op("SUBTRACT", op("FRACT", op("ADD", val, 0.5)), 0.5))

    d = op("MINIMUM", dist_cell(op("ADD", op("ADD", u, v), warp)), dist_cell(op("SUBTRACT", op("SUBTRACT", u, v), warp)))

    # CRISP unpatterned polished edge margin & central ridge margin (NO wide foggy feathering!).
    rim_y = op("ABSOLUTE", op("SUBTRACT", op("MULTIPLY", sep.outputs["Y"], 2.0), 1.0))
    edge_mask = _mr(n, l, rim_y, 0.785, 0.812, 1.0, 0.0, smooth=False)
    rib_mask = _mr(n, l, rim_y, 0.118, 0.145, 0.0, 1.0, smooth=False)
    # Also stop cleanly behind the beast mask & just shy of the needle point.
    len_mask = op("MULTIPLY", _mr(n, l, sep.outputs["X"], 0.068, 0.086, 0.0, 1.0), _mr(n, l, sep.outputs["X"], 0.88, 0.91, 1.0, 0.0))
    pat_zone = op("MULTIPLY", op("MULTIPLY", edge_mask, rib_mask), len_mask)

    # Real Wu-Yue interlocking rhomboid bands: sharp dark sulfurized/tin-poor border lines
    # framing gleaming burnished bronze diamond lozenges (NO foggy blur!).
    if RESTORED:
        pat_col = _ramp(
            n, l, d,
            [
                (0.000, (0.032, 0.038, 0.028)),
                (0.095, (0.045, 0.050, 0.036)),
                (0.115, (0.44, 0.305, 0.132)),
                (0.175, (0.50, 0.355, 0.160)),
                (0.195, (0.14, 0.105, 0.052)),
                (0.215, (0.48, 0.340, 0.152)),
                (0.450, (0.54, 0.390, 0.178)),
            ],
            interp="LINEAR",
        )
        edge_col = (0.60, 0.445, 0.205)
        r_lo, r_hi = 0.15, 0.24
        met = 0.96
        dark_met = 0.82
        ao_col = (0.11, 0.075, 0.034)
        ao_s = 0.38
    else:
        pat_col = _ramp(
            n, l, d,
            [
                (0.000, (0.024, 0.033, 0.026)),
                (0.098, (0.036, 0.048, 0.036)),
                (0.120, (0.205, 0.155, 0.078)),
                (0.180, (0.245, 0.188, 0.095)),
                (0.202, (0.068, 0.064, 0.040)),
                (0.222, (0.235, 0.180, 0.092)),
                (0.450, (0.275, 0.212, 0.108)),
            ],
            interp="LINEAR",
        )
        edge_col = (0.315, 0.240, 0.124)
        r_lo, r_hi = 0.21, 0.34
        met = 0.90
        dark_met = 0.68
        ao_col = (0.036, 0.058, 0.040)
        ao_s = 0.56

    age = _noise(n, l, tc.outputs["Object"], 28.0, 3.8, 0.62)
    col_out = _mix(n, l, pat_zone, edge_col, pat_col)
    if not RESTORED:
        tint = _ramp(n, l, age, [(0.20, (0.64, 0.58, 0.48)), (0.80, (1.0, 0.97, 0.90))])
        col_out = _mix(n, l, 0.30, col_out, tint, "MULTIPLY")
        verd = _mr(n, l, _noise(n, l, tc.outputs["Object"], 52.0, 4.0, 0.66), 0.72, 0.86, 0.0, 0.30, smooth=True)
        col_out = _mix(n, l, verd, col_out, (0.095, 0.165, 0.115))
    ao_fac = _mr(n, l, ao.outputs["AO"], 0.18, 0.86, ao_s, 0.0, smooth=True)
    l.new(_mix(n, l, ao_fac, col_out, ao_col), p.inputs["Base Color"])

    # Dark inlaid grid bands are slightly rougher & less metallic so they CATCH angle contrast!
    band_dark = op("MULTIPLY", op("LESS_THAN", d, 0.112), pat_zone)
    met_out = op("ADD", op("MULTIPLY", op("SUBTRACT", 1.0, band_dark), met), op("MULTIPLY", band_dark, dark_met))
    l.new(met_out, p.inputs["Metallic"])
    rough_base = _mr(n, l, age, 0.2, 0.8, r_lo, r_hi)
    l.new(op("ADD", rough_base, op("MULTIPLY", band_dark, 0.13)), p.inputs["Roughness"])

    fine = _noise(n, l, tc.outputs["Object"], 380.0, 2.8, 0.6)
    norm = _bump(n, l, fine, 0.032 if RESTORED else 0.068, 0.00010)
    norm = _bump(n, l, op("MULTIPLY", band_dark, -1.0), 0.075 if RESTORED else 0.095, 0.00014, norm)
    l.new(norm, p.inputs["Normal"])
    return m


def _build_gold_inlay_mat():
    m, n, l, p = _new_mat("错金 · 鸟虫篆铭文", (0.94, 0.69, 0.23) if RESTORED else (0.82, 0.59, 0.20))
    tc = n.new("ShaderNodeTexCoord")
    gr = _noise(n, l, tc.outputs["Object"], 260.0, 3.0, 0.55)
    c1 = (0.82, 0.57, 0.18) if RESTORED else (0.64, 0.45, 0.145)
    c2 = (1.00, 0.79, 0.32) if RESTORED else (0.91, 0.69, 0.255)
    l.new(_mix(n, l, gr, c1, c2), p.inputs["Base Color"])
    _set(p, "Metallic", 0.99 if RESTORED else 0.96)
    l.new(_mr(n, l, gr, 0.2, 0.8, 0.11 if RESTORED else 0.18, 0.19 if RESTORED else 0.29), p.inputs["Roughness"])
    l.new(_bump(n, l, gr, 0.025, 0.00009), p.inputs["Normal"])
    return m


MAT_BRONZE = _build_bronze_plain("青铜 · 骹与兽首", is_dark_trim=False)
MAT_BRONZE_DARK = _build_bronze_plain("青铜 · 凹棱深铜", is_dark_trim=True)
MAT_BLADE = _build_diamond_blade_mat()
MAT_GOLD = _build_gold_inlay_mat()


# ---------------------------------------------------------------------------
# Geometry Helpers
# ---------------------------------------------------------------------------
def _attach(ob):
    for old in list(ob.users_collection):
        old.objects.unlink(ob)
    col.objects.link(ob)
    ob.parent = root
    return ob


def make_mesh(name, verts, faces, mat, smooth=True, uvs=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    if uvs is not None:
        lay = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                lay.data[li].uv = uvs[mesh.loops[li].vertex_index]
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


def make_curve_tube(name, pts, mat, radius=0.0005, closed=False, res=4, radii=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = res
    cu.bevel_depth = radius
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("NURBS" if len(pts) >= 4 else "POLY")
    sp.points.add(len(pts) - 1)
    for i, (pt, q) in enumerate(zip(pts, sp.points)):
        q.co = (pt[0], pt[1], pt[2], 1.0)
        if radii is not None:
            q.radius = radii[i]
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
# Spearhead Proportions (Exact museum size: length = 0.295 m, max width = 0.055 m)
# ---------------------------------------------------------------------------
X_SOCKET = -0.145
X_NECK = -0.045
X_TIP = 0.150
BLADE_LEN = X_TIP - X_NECK


def blade_half_width(u: float) -> float:
    keys = [0.0155, 0.0258, 0.0275, 0.0252, 0.0220, 0.0185, 0.0148, 0.0108, 0.0066, 0.0028, 0.0005]
    return catmull(keys, u)


def blade_spine_z(u: float) -> float:
    return 0.0110 * (1.0 - 0.72 * (u**1.12))


def blade_section_z(u: float, s: float) -> float:
    a = abs(s)
    sp = blade_spine_z(u)
    if a < 0.11:
        t = a / 0.11
        base = sp * (1.0 - 0.08 * t * t)
    else:
        t = (a - 0.11) / 0.89
        base = sp * (0.92 * ((1.0 - t) ** 1.04)) + 0.00028 * (1.0 - 0.4 * u)
    f_u = smoothstep(0.03, 0.09, u) * (1.0 - smoothstep(0.68, 0.80, u))
    if f_u > 0.001:
        g_pos = max(0.0, 1.0 - ((a - 0.28) / 0.13) ** 2)
        base = max(0.0008, base * (1.0 - 0.56 * (g_pos**1.35) * f_u))
    return base


def build_blade():
    nu = 148
    s_half = [
        -1.0, -0.94, -0.84, -0.78, -0.68, -0.56, -0.45, -0.37, -0.31, -0.26, -0.21, -0.15, -0.11, -0.05, 0.0,
    ]
    s_list = s_half + [-x for x in reversed(s_half[:-1])]
    ring = [(s, 1) for s in s_list] + [(s, -1) for s in reversed(s_list[1:-1])]
    n_r = len(ring)
    verts, faces, uvs = [], [], []
    for i in range(nu + 1):
        u = i / nu
        x = X_NECK + BLADE_LEN * u
        w = blade_half_width(u)
        for s, sg in ring:
            verts.append((x, s * w, sg * blade_section_z(u, s)))
            uvs.append((u, (s + 1.0) * 0.5))
    for i in range(nu):
        for j in range(n_r):
            k = (j + 1) % n_r
            faces.append((i * n_r + j, (i + 1) * n_r + j, (i + 1) * n_r + k, i * n_r + k))
    faces.append(tuple(reversed(range(n_r))))
    faces.append(tuple(range(nu * n_r, (nu + 1) * n_r)))
    make_mesh("吴王夫差矛 · 菱纹矛锋", verts, faces, MAT_BLADE, smooth=True, uvs=uvs)


def build_socket_and_ears():
    nu, nr = 48, 60
    wall = 0.0028
    verts, faces = [], []

    def sock_dims(t: float):
        return (
            0.0168 * (1.0 - 0.14 * t) + 0.0011 * sin(pi * t),
            0.0132 * (1.0 - 0.18 * t) + 0.0005 * sin(pi * t),
        )

    def mouth_x(ang: float) -> float:
        return X_SOCKET + 0.015 * (sin(ang) ** 2)

    for layer in (0, 1):
        for i in range(nu + 1):
            t = i / nu
            ry, rz = sock_dims(t)
            if layer == 1:
                ry -= wall
                rz -= wall
            for j in range(nr):
                ang = 2.0 * pi * j / nr
                x0 = mouth_x(ang)
                x = x0 + (X_NECK + 0.014 - x0) * t
                verts.append((x, ry * cos(ang), rz * sin(ang) * (1.0 + 0.08 * t * (abs(sin(ang)) ** 2))))

    blk = (nu + 1) * nr

    def idx(ly, i, j):
        return ly * blk + i * nr + j

    for ly in (0, 1):
        for i in range(nu):
            for j in range(nr):
                nj = (j + 1) % nr
                q = (idx(ly, i, j), idx(ly, i + 1, j), idx(ly, i + 1, nj), idx(ly, i, nj))
                faces.append(q if ly == 0 else tuple(reversed(q)))
    for j in range(nr):
        nj = (j + 1) % nr
        faces.append((idx(0, 0, j), idx(0, 0, nj), idx(1, 0, nj), idx(1, 0, j)))
    faces.append(tuple(idx(1, nu, j) for j in range(nr)))
    faces.append(tuple(idx(0, nu, j) for j in reversed(range(nr))))
    make_mesh("吴王夫差矛 · 中空扁圆骹", verts, faces, MAT_BRONZE, smooth=True)

    for t_ring, rad in ((0.014, 0.00088), (0.94, 0.00080)):
        pts = []
        ry, rz = sock_dims(t_ring)
        for j in range(nr):
            ang = 2.0 * pi * j / nr
            x0 = mouth_x(ang)
            x = x0 + (X_NECK + 0.014 - x0) * t_ring
            pts.append((x, (ry + 0.00018) * cos(ang), (rz + 0.00018) * sin(ang) * (1.0 + 0.08 * t_ring * (abs(sin(ang)) ** 2))))
        make_curve_tube("骹口 · 凸棱", pts, MAT_BRONZE_DARK, radius=rad, closed=True)

    # Sleek tapered ears flaring organically into the socket wall.
    for side in (-1.0, 1.0):
        ear_pts = [
            (-0.108, side * 0.0132, 0.0),
            (-0.103, side * 0.0220, 0.0),
            (-0.088, side * 0.0240, 0.0),
            (-0.073, side * 0.0218, 0.0),
            (-0.068, side * 0.0132, 0.0),
        ]
        make_curve_tube("骹 · 双耳", ear_pts, MAT_BRONZE, radius=0.0026, res=6, radii=[1.48, 0.96, 0.88, 0.96, 1.48])


def build_beast_masks():
    """Fierce low-cast Wu-Yue taotie beast mask integrated seamlessly into mid-rib root."""
    for sg in (-1.0, 1.0):
        # Tapered cast relief shield flowing organically from socket collar into the mid-rib.
        outline = [
            (-0.049, -0.0126), (-0.049, 0.0126),
            (-0.039, 0.0160), (-0.028, 0.0138),
            (-0.019, 0.0082), (-0.013, 0.0030),
            (-0.013, -0.0030), (-0.019, -0.0082),
            (-0.028, -0.0138), (-0.039, -0.0160),
        ]
        verts, faces = [], []
        n_o = len(outline)
        for z_off in (0.0074, 0.0113):
            for x, y in outline:
                arch = max(0.0, 1.0 - (y / 0.0175) ** 2)
                t_tip = max(0.0, min(1.0, (x + 0.049) / 0.036))
                h = (z_off * (0.74 + 0.26 * arch)) * (1.0 - 0.16 * t_tip)
                verts.append((x, y, sg * h))
        faces.append(tuple(reversed(range(n_o))))
        faces.append(tuple(range(n_o, 2 * n_o)))
        for k in range(n_o):
            nk = (k + 1) % n_o
            faces.append((k, nk, n_o + nk, n_o + k))
        make_mesh("兽首 · 浮雕底", verts, faces, MAT_BRONZE, smooth=True)

        # Raised stepped bronze rim border framing the mask shield tightly.
        rim_pts = []
        for x, y in outline:
            arch = max(0.0, 1.0 - (y / 0.0175) ** 2)
            t_tip = max(0.0, min(1.0, (x + 0.049) / 0.036))
            h = (0.0113 * (0.74 + 0.26 * arch)) * (1.0 - 0.16 * t_tip)
            rim_pts.append((x, y, sg * (h + 0.00018)))
        make_curve_tube("兽首 · 铸边", rim_pts, MAT_BRONZE_DARK, radius=0.00058, closed=True, res=4)

        # Broad tapered cast nose bridge (flared snout blending into sharp mid-rib, no stick rod!).
        make_curve_tube(
            "兽首 · 鼻梁",
            [(-0.047, 0.0, sg * 0.0114), (-0.036, 0.0, sg * 0.0124), (-0.025, 0.0, sg * 0.0118), (-0.014, 0.0, sg * 0.0103)],
            MAT_BRONZE,
            radius=0.0021,
            res=6,
            radii=[0.78, 1.15, 1.08, 0.56],
        )
        # Flared brow-crest diamond boss (`眉心棱`) anchoring the symmetry.
        make_ellipsoid("兽首 · 额棱", (-0.040, 0.0, sg * 0.0119), (0.0038, 0.0022, 0.0010), MAT_BRONZE, segs=14, rings=8)

        for sy in (-1.0, 1.0):
            # Fierce tilted almond-shaped taotie eyes (`臣字目` — NOT flat owl buttons!).
            eye_ang = sy * 0.34
            make_ellipsoid("兽首 · 眼眶", (-0.0345, sy * 0.0072, sg * 0.0107), (0.0024, 0.0052, 0.0011), MAT_BRONZE_DARK, rot=(0.0, 0.0, eye_ang), segs=18, rings=10)
            make_ellipsoid("兽首 · 睛珠", (-0.0345, sy * 0.0072, sg * 0.0113), (0.0015, 0.0026, 0.0009), MAT_BRONZE, rot=(0.0, 0.0, eye_ang), segs=14, rings=8)
            make_ellipsoid("兽首 · 眼帘上缘", (-0.0365, sy * 0.0070, sg * 0.0114), (0.0008, 0.0046, 0.0007), MAT_BRONZE, rot=(0.0, 0.0, eye_ang), segs=12, rings=6)
            # Bold tapered cast-relief C-scroll horns wrapping the forehead crisply.
            brow = [
                (-0.0405, sy * 0.0022, sg * 0.0117),
                (-0.0445, sy * 0.0068, sg * 0.0113),
                (-0.0440, sy * 0.0124, sg * 0.0102),
                (-0.0365, sy * 0.0144, sg * 0.0094),
                (-0.0305, sy * 0.0122, sg * 0.0097),
                (-0.0320, sy * 0.0096, sg * 0.0102),
            ]
            make_curve_tube("兽首 · 卷云角", brow, MAT_BRONZE, radius=0.00115, res=6, radii=[0.65, 1.15, 1.25, 1.05, 0.78, 0.45])
            # Flared nostril & snout scroll hugging lower cheek seamlessly.
            make_curve_tube(
                "兽首 · 鼻翼卷纹",
                [(-0.0255, sy * 0.0018, sg * 0.0114), (-0.0215, sy * 0.0058, sg * 0.0107), (-0.0225, sy * 0.0095, sg * 0.0098), (-0.0275, sy * 0.0102, sg * 0.0096)],
                MAT_BRONZE_DARK,
                radius=0.00095,
                res=6,
                radii=[0.55, 1.18, 1.02, 0.45],
            )
            # Tapered tusk/fang crease bracketing the snout base.
            make_curve_tube(
                "兽首 · 颌棱",
                [(-0.0205, sy * 0.0036, sg * 0.0106), (-0.0165, sy * 0.0046, sg * 0.0098), (-0.0145, sy * 0.0024, sg * 0.0094)],
                MAT_BRONZE,
                radius=0.00072,
                res=5,
                radii=[0.95, 1.05, 0.42],
            )


# ---------------------------------------------------------------------------
# Flush-Inlaid Artistic Bird-Worm Seal Script (`错金鸟虫篆` · 艺术化矢量近似)
# Traditional ancient bronze glyph forms: 「吳王夫差 / 自乍甬鈼」
# Built as smooth Catmull-Rom FLAT RIBBONS embedded flush in the bronze socket
# (ZERO round wire cast-shadows, swollen fleshy bellies, knife-sharp bird-beak tails!).
# (Explicitly artistic visual approximations, NOT exact archaeological tracings.)
# ---------------------------------------------------------------------------
# Each glyph sits inside normalized local cell u ∈ [-0.5, 0.5] (along spear axis, tall)
# and v ∈ [-0.5, 0.5] (across flank, narrow). Tuple: (control_pts, mid_width_scale, is_closed)
_BIRD_WORM_GLYPHS: dict[str, list[tuple[list[tuple[float, float]], float, bool]]] = {
    # 吳: stately rounded ancient 口 tilted gently atop sweeping wide-shouldered 大 + crest plume.
    "吳": [
        ([(-0.44, -0.02), (-0.42, 0.16), (-0.29, 0.24), (-0.19, 0.10), (-0.20, -0.11), (-0.33, -0.18)], 0.92, True),
        ([(-0.46, -0.22), (-0.40, -0.34), (-0.29, -0.26), (-0.24, -0.16)], 0.72, False),  # bird crest curl
        ([(-0.20, 0.01), (-0.06, 0.00), (0.14, 0.00)], 1.15, False),                      # sturdy neck/spine
        ([(-0.10, -0.36), (-0.06, -0.14), (-0.04, 0.00), (-0.06, 0.18), (-0.14, 0.36), (-0.22, 0.34)], 1.02, False),  # arched arms
        ([(0.06, 0.00), (0.24, -0.16), (0.40, -0.32), (0.47, -0.26), (0.44, -0.14)], 1.06, False),  # left stride
        ([(0.06, 0.00), (0.24, 0.16), (0.40, 0.32), (0.47, 0.26), (0.44, 0.14)], 1.06, False),      # right stride
    ],
    # 王: Zhou/Wu ceremonial battle-axe 王 — curved wide crest bar, mid bar, concave axe base + spine.
    "王": [
        ([(-0.42, -0.32), (-0.37, -0.12), (-0.36, 0.00), (-0.37, 0.12), (-0.42, 0.32)], 1.08, False),
        ([(-0.46, 0.28), (-0.37, 0.40), (-0.28, 0.34)], 0.65, False),                     # delicate bird beak
        ([(-0.11, -0.25), (-0.07, 0.00), (-0.11, 0.25)], 1.02, False),
        ([(0.38, -0.38), (0.28, -0.14), (0.26, 0.00), (0.28, 0.14), (0.38, 0.38)], 1.28, False),  # flared axe base
        ([(-0.40, 0.00), (-0.09, 0.00), (0.30, 0.00)], 1.18, False),
    ],
    # 夫: tall slender pictograph with twin curved cross-bars & sweeping arched stance.
    "夫": [
        ([(-0.45, 0.00), (-0.18, 0.00), (0.12, 0.00)], 1.15, False),
        ([(-0.32, -0.28), (-0.29, 0.00), (-0.32, 0.28), (-0.38, 0.34)], 0.96, False),
        ([(-0.11, -0.36), (-0.05, 0.00), (-0.11, 0.36), (-0.18, 0.38)], 1.05, False),
        ([(0.04, 0.00), (0.24, -0.18), (0.43, -0.34), (0.47, -0.24)], 1.06, False),
        ([(0.04, 0.00), (0.24, 0.18), (0.43, 0.34), (0.47, 0.24)], 1.06, False),
    ],
    # 差: symmetric crowning ram-horn plumes over triple curved bars descending cleanly into 左.
    "差": [
        ([(-0.46, -0.28), (-0.38, -0.14), (-0.42, 0.00), (-0.38, 0.14), (-0.46, 0.28)], 0.88, False),
        ([(-0.30, -0.34), (-0.26, 0.00), (-0.30, 0.34)], 1.00, False),
        ([(-0.15, -0.26), (-0.12, 0.00), (-0.15, 0.26)], 0.96, False),
        ([(-0.38, 0.00), (-0.12, 0.00), (0.14, -0.12), (0.36, -0.28), (0.46, -0.22)], 1.08, False),
        ([(0.04, -0.06), (0.02, 0.16), (0.06, 0.34)], 0.94, False),
        ([(0.04, 0.14), (0.22, 0.14), (0.38, 0.14)], 0.95, False),
        ([(0.39, -0.08), (0.35, 0.14), (0.39, 0.36)], 1.06, False),
    ],
    # 自: stately thick double-curved bronze nose-shield oval with clean triple inner crossbars.
    "自": [
        ([(-0.45, 0.00), (-0.36, -0.19), (-0.14, -0.25), (0.18, -0.24), (0.41, -0.15), (0.45, 0.00),
          (0.41, 0.15), (0.18, 0.24), (-0.14, 0.25), (-0.36, 0.19)], 1.05, True),
        ([(-0.20, -0.21), (-0.18, 0.00), (-0.20, 0.21)], 0.88, False),
        ([(0.02, -0.22), (0.04, 0.00), (0.02, 0.22)], 0.88, False),
        ([(0.23, -0.20), (0.24, 0.00), (0.23, 0.20)], 0.88, False),
        ([(-0.46, -0.10), (-0.42, -0.28), (-0.30, -0.34)], 0.68, False),                 # upper bird tail
    ],
    # 乍: classic bronze 作 — sweeping arched crest hook meeting vertical stem + twin angled teeth.
    "乍": [
        ([(-0.45, -0.14), (-0.30, -0.30), (-0.10, -0.26), (0.06, -0.12)], 1.04, False),
        ([(-0.28, -0.24), (-0.25, 0.04), (-0.29, 0.34), (-0.21, 0.39)], 1.06, False),
        ([(-0.26, 0.02), (0.06, 0.02), (0.42, 0.02), (0.46, -0.06)], 1.15, False),
        ([(-0.04, 0.02), (-0.02, 0.28), (0.04, 0.32)], 0.92, False),
        ([(0.18, 0.02), (0.20, 0.28), (0.26, 0.32)], 0.92, False),
        ([(0.28, -0.32), (0.40, -0.24), (0.42, -0.08)], 0.72, False),                     # graceful plume curl
    ],
    # 甬: slender bronze bell-handle 用 — domed arch cap, graceful tapered walls, spine & crossbars.
    "甬": [
        ([(-0.45, -0.20), (-0.38, -0.02), (-0.39, 0.14), (-0.44, 0.28)], 0.95, False),
        ([(-0.36, -0.24), (-0.02, -0.27), (0.34, -0.25), (0.45, -0.16)], 1.04, False),
        ([(-0.36, 0.24), (-0.02, 0.27), (0.36, 0.25), (0.46, 0.14)], 1.04, False),
        ([(-0.10, -0.24), (-0.08, 0.00), (-0.10, 0.24)], 0.92, False),
        ([(0.16, -0.24), (0.18, 0.00), (0.16, 0.24)], 0.92, False),
        ([(-0.38, 0.00), (0.04, 0.00), (0.44, 0.00)], 1.08, False),
    ],
    # 鈼: balanced ancient 金 radical (left) + crisp matching 乍 (right)!
    "鈼": [
        ([(-0.44, -0.19), (-0.28, -0.35), (-0.16, -0.39)], 0.94, False),                  # 金 apex left
        ([(-0.44, -0.19), (-0.28, -0.03), (-0.16, 0.01)], 0.94, False),                   # 金 apex right
        ([(-0.19, -0.32), (-0.16, -0.19), (-0.19, -0.06)], 0.88, False),                  # 金 bar 1
        ([(0.04, -0.35), (0.02, -0.19), (0.04, -0.03)], 0.88, False),                     # 金 bar 2
        ([(-0.26, -0.19), (0.10, -0.19), (0.36, -0.19)], 1.04, False),                    # 金 spine
        ([(0.40, -0.36), (0.32, -0.19), (0.40, -0.02)], 1.04, False),                     # 金 flared base
        ([(-0.42, 0.12), (-0.24, 0.04), (-0.20, 0.24), (-0.24, 0.37)], 0.92, False),      # 乍 hook
        ([(-0.22, 0.19), (0.12, 0.19), (0.44, 0.19), (0.47, 0.10)], 1.04, False),         # 乍 spine
        ([(-0.01, 0.19), (0.01, 0.38)], 0.88, False),
        ([(0.22, 0.19), (0.24, 0.38)], 0.88, False),
    ],
}


def _eval_catmull_pts(pts: list[tuple[float, float]], closed: bool, samples_per_seg: int = 8) -> list[tuple[float, float]]:
    n = len(pts)
    if n < 2:
        return pts
    if n == 2 and not closed:
        return [(pts[0][0] + (pts[1][0] - pts[0][0]) * k / 6, pts[0][1] + (pts[1][1] - pts[0][1]) * k / 6) for k in range(7)]
    segs = n if closed else n - 1
    out = []
    for i in range(segs):
        def get(idx):
            if closed:
                return pts[idx % n]
            return pts[max(0, min(n - 1, idx))]
        p0, p1, p2, p3 = get(i - 1), get(i), get(i + 1), get(i + 2)
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2, t3 = t * t, t * t * t
            u = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            v = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((u, v))
    if not closed:
        out.append(pts[-1])
    return out


def _sock_surface_pt(x: float, y: float) -> Vector:
    # Exact match to build_socket_and_ears() including concave swallowtail mouth_x(ang)!
    t = max(0.0, min(1.0, (x - X_SOCKET) / (X_NECK + 0.014 - X_SOCKET)))
    for _ in range(5):
        ry = 0.0168 * (1.0 - 0.14 * t) + 0.0011 * sin(pi * t)
        rz = 0.0132 * (1.0 - 0.18 * t) + 0.0005 * sin(pi * t)
        yc = max(-ry * 0.90, min(ry * 0.90, y))
        sin_a2 = max(0.04, 1.0 - (yc / ry) ** 2)
        x0 = X_SOCKET + 0.015 * sin_a2
        t = max(0.0, min(1.0, (x - x0) / (X_NECK + 0.014 - x0)))
    ry = 0.0168 * (1.0 - 0.14 * t) + 0.0011 * sin(pi * t)
    rz = 0.0132 * (1.0 - 0.18 * t) + 0.0005 * sin(pi * t)
    yc = max(-ry * 0.90, min(ry * 0.90, y))
    q = max(0.04, 1.0 - (yc / ry) ** 2)
    z = rz * sqrt(q) * (1.0 + 0.08 * t * q)
    return Vector((x, yc, z))


def build_inscriptions():
    """Two longitudinal columns of FLUSH-INLAID ribbon bird-worm gold seal script (`吳王夫差 / 自乍甬鈼`)."""
    columns = [
        (["吳", "王", "夫", "差"], 0.0068),
        (["自", "乍", "甬", "鈼"], -0.0068),
    ]
    x_start, x_end = -0.118, -0.054
    char_len = (x_end - x_start) / 4.0 * 0.87
    char_wid = 0.0094
    base_half_w = 0.00058

    verts: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int, int]] = []
    for chars, y_c in columns:
        for idx, ch in enumerate(chars):
            xc = x_start + (x_end - x_start) * ((idx + 0.5) / 4.0)
            for stroke_pts, w_scale, is_closed in _BIRD_WORM_GLYPHS[ch]:
                dense = _eval_catmull_pts(stroke_pts, is_closed, samples_per_seg=6)
                m = len(dense)
                if m < 2:
                    continue
                ring_start = len(verts)
                for k, (su, sv) in enumerate(dense):
                    p_prev = dense[(k - 1) % m] if is_closed else dense[max(0, k - 1)]
                    p_next = dense[(k + 1) % m] if is_closed else dense[min(m - 1, k + 1)]
                    tu = (p_next[0] - p_prev[0]) * char_len
                    tv = (p_next[1] - p_prev[1]) * char_wid
                    norm_len = max(1e-6, sqrt(tu * tu + tv * tv))
                    nu, nv = -tv / norm_len, tu / norm_len
                    if is_closed:
                        prof = 0.82 + 0.24 * sin(2.0 * pi * k / m)
                    else:
                        pt_t = k / (m - 1)
                        # Authentic swollen fleshy mid-belly tapering sharp to needle terminals!
                        prof = 0.26 + 0.92 * (sin(pi * pt_t) ** 0.72)
                    hw = base_half_w * w_scale * prof
                    cx = xc + su * char_len
                    cy = y_c + sv * char_wid
                    p_l = _sock_surface_pt(cx + nu * hw, cy + nv * hw)
                    p_r = _sock_surface_pt(cx - nu * hw, cy - nv * hw)
                    # Flush inlay seated right atop exact socket surface (+0.18 mm clearance prevents clipping).
                    verts.append((p_l.x, p_l.y, p_l.z + 0.00018))
                    verts.append((p_r.x, p_r.y, p_r.z + 0.00018))
                seg_n = m if is_closed else m - 1
                for k in range(seg_n):
                    nk = (k + 1) % m
                    a, b = ring_start + 2 * k, ring_start + 2 * k + 1
                    c, d = ring_start + 2 * nk + 1, ring_start + 2 * nk
                    faces.append((a, b, c, d))
    make_mesh("错金铭文 · 鸟虫篆带状镶嵌", verts, faces, MAT_GOLD, smooth=True)


build_blade()
build_socket_and_ears()
build_beast_masks()
build_inscriptions()

# Clean poised horizontal presentation showing full concave swallowtail mouth to needle tip!
root.rotation_euler = (0.0, 0.0, 0.08)
center = Vector((0.004, 0.0, 0.0))

cam_data = bpy.data.cameras.new("展品相机")
cam = bpy.data.objects.new("展品相机", cam_data)
scene.collection.objects.link(cam)
cam.location = Vector((-0.05, -0.14, 0.62))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.type = "ORTHO"
cam_data.ortho_scale = 0.345
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 64 if PREVIEW else 160
scene.cycles.use_denoising = not PREVIEW
scene.render.resolution_x = 2200 if PREVIEW else 2800
scene.render.resolution_y = 1050 if PREVIEW else 1340

studio_lighting(scene, cam, center, power=15.0)
configure_preview(scene, cam, center, distance=0.33, strength=1.25, rotation=0.22)
save_exhibit(scene, OUT / STEM, build_only=BUILD_ONLY)
