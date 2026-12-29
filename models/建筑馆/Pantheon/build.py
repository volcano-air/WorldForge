"""Pantheon · Roma | WorldForge 建筑馆。单位米，门廊在 -Y，圆厅地面为零。"""

import sys
from math import cos, sin, pi, tau, sqrt, radians, asin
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
scene["exhibit_title"] = "Roma · Pantheon"
scene["datum"] = "diametro 43,30 m · oculo 9 m ca. · 5 × 28 lacunari"
R, E, OCULUS = 21.65, 27.85, 4.50
SPAN = pi / 4
OPEN = asin(4.475 / R)
JAMB = R * cos(OPEN)


def group(name):
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def finish(
    name,
    rgb,
    roughness,
    metal=0.0,
    scale=12.0,
    variation=0.11,
    veins=False,
    brick=None,
    coat=None,
    macro=0.0,
    macro_var=0.0,
    bump_strength=0.18,
    speckle=0.0,
):
    """Linear albedo. Very fine mottling and broken gloss, no external images."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    nodes, connect = mat.node_tree.nodes, mat.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = roughness
    if coat is None:
        coat = 0.16 if veins else 0.0
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Coat Roughness"].default_value = 0.22 if coat > 0.2 else 0.24
    tex = nodes.new("ShaderNodeTexCoord")
    tex.location = (-850, 120)
    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-650, 120)
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.64
    connect(tex.outputs["Object"], noise.inputs["Vector"])
    color = nodes.new("ShaderNodeValToRGB")
    color.location = (-400, 230)
    for element, k, t in zip(color.color_ramp.elements, (-1, 1), (0.24, 0.76)):
        element.position = t
        element.color = (*(max(0.002, min(1.0, v * (1 + k * variation))) for v in rgb), 1)
    if veins:
        noise.inputs["Distortion"].default_value = 0.48
        for t, k in ((0.37, 0.32), (0.43, -0.14), (0.472, -0.82), (0.518, 0.36), (0.575, -0.09)):
            color.color_ramp.elements.new(t).color = (
                *(max(0.002, min(1.0, v * (1 + k * variation))) for v in rgb),
                1,
            )
    connect(noise.outputs["Fac"], color.inputs[0])
    out_col = color.outputs[0]
    if macro > 0 and macro_var > 0:
        mnoise = nodes.new("ShaderNodeTexNoise")
        mnoise.location = (-650, 420)
        mnoise.inputs["Scale"].default_value = macro
        mnoise.inputs["Detail"].default_value = 4.0
        mnoise.inputs["Roughness"].default_value = 0.58
        connect(tex.outputs["Object"], mnoise.inputs["Vector"])
        mrange = nodes.new("ShaderNodeMapRange")
        mrange.location = (-430, 420)
        mrange.inputs[1].default_value, mrange.inputs[2].default_value = 0.28, 0.72
        mrange.inputs[3].default_value, mrange.inputs[4].default_value = 1 - macro_var, 1 + macro_var
        connect(mnoise.outputs["Fac"], mrange.inputs[0])
        mmix = nodes.new("ShaderNodeMixRGB")
        mmix.location = (-215, 300)
        mmix.blend_type = "MULTIPLY"
        mmix.inputs[0].default_value = 1.0
        connect(out_col, mmix.inputs[1])
        connect(mrange.outputs[0], mmix.inputs[2])
        out_col = mmix.outputs[0]
    if speckle > 0:
        vor = nodes.new("ShaderNodeTexVoronoi")
        vor.location = (-650, -320)
        vor.inputs["Scale"].default_value = speckle
        connect(tex.outputs["Object"], vor.inputs["Vector"])
        srange = nodes.new("ShaderNodeMapRange")
        srange.location = (-430, -320)
        srange.inputs[1].default_value, srange.inputs[2].default_value = 0.15, 0.85
        srange.inputs[3].default_value, srange.inputs[4].default_value = 0.72, 1.38
        connect(vor.outputs["Color"], srange.inputs[0])
        smix = nodes.new("ShaderNodeMixRGB")
        smix.location = (-120, 260)
        smix.blend_type = "MULTIPLY"
        smix.inputs[0].default_value = 0.55
        connect(out_col, smix.inputs[1])
        connect(srange.outputs[0], smix.inputs[2])
        out_col = smix.outputs[0]
    rmap = nodes.new("ShaderNodeMapRange")
    rmap.location = (-360, -20)
    rmap.inputs[1].default_value, rmap.inputs[2].default_value = 0.25, 0.75
    rmap.inputs[3].default_value = max(0.03, roughness - 0.09)
    rmap.inputs[4].default_value = min(0.95, roughness + 0.09)
    connect(noise.outputs["Fac"], rmap.inputs[0])
    connect(rmap.outputs[0], bs.inputs["Roughness"])
    connect(out_col, bs.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.location = (-360, -180)
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.016 / scale
    connect(noise.outputs["Fac"], bump.inputs["Height"])
    connect(bump.outputs[0], bs.inputs["Normal"])
    if brick:
        # Lay real-scale courses on the unwrapped exterior cylinder or flat return.
        split = nodes.new("ShaderNodeSeparateXYZ")
        split.location = (-1530, 620)
        connect(tex.outputs["Object"], split.inputs[0])
        x, y, z = split.outputs
        coord = nodes.new("ShaderNodeMath")
        coord.location = (-1290, 630)
        coord.operation = "ARCTAN2" if brick == "drum" else "ADD"
        connect(y, coord.inputs[0])
        connect(x, coord.inputs[1])
        uv = nodes.new("ShaderNodeCombineXYZ")
        uv.location = (-1050, 610)
        if brick == "drum":
            arc = nodes.new("ShaderNodeMath")
            arc.location = (-1220, 885)
            arc.operation = "MULTIPLY"
            connect(coord.outputs[0], arc.inputs[0])
            arc.inputs[1].default_value = E
            connect(arc.outputs[0], uv.inputs[0])
        else:
            connect(coord.outputs[0], uv.inputs[0])
        connect(z, uv.inputs[1])
        bond = nodes.new("ShaderNodeTexBrick")
        bond.location = (-830, 660)
        connect(uv.outputs[0], bond.inputs["Vector"])
        for key, val in [
            ("Color1", (1.02, 0.87, 0.72, 1)),
            ("Color2", (0.52, 0.37, 0.29, 1)),
            ("Mortar", (0.62, 0.59, 0.56, 1)),
            ("Scale", 1.0),
            ("Brick Width", 0.42 if brick == "drum" else 0.38),
            ("Row Height", 0.082 if brick == "drum" else 0.072),
            ("Mortar Size", 0.011),
            ("Mortar Smooth", 0.58),
        ]:
            bond.inputs[key].default_value = val
        mix = nodes.new("ShaderNodeMixRGB")
        mix.location = (-95, 515)
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        connect(out_col, mix.inputs[1])
        connect(bond.outputs["Color"], mix.inputs[2])
        connect(mix.outputs[0], bs.inputs["Base Color"])
        connect(bond.outputs["Fac"], bump.inputs["Height"])
        bump.inputs["Strength"].default_value = 0.28
        bump.invert = True
    return mat


ivory = finish("Travertino", (0.665, 0.57, 0.455), 0.54, scale=3.8, variation=0.12, macro=0.22, macro_var=0.10, bump_strength=0.22)
lime = finish("Intonaco", (0.638, 0.548, 0.432), 0.76, scale=2.6, variation=0.16, macro=0.14, macro_var=0.14, bump_strength=0.20)
cavity = finish("Lacunari", (0.435, 0.348, 0.252), 0.82, scale=2.4, variation=0.22, macro=0.18, macro_var=0.18, bump_strength=0.24)
carrara = finish("Lunense", (0.78, 0.742, 0.665), 0.28, 0, 1.45, 0.22, True, coat=0.22, macro=0.20, macro_var=0.06)
giallo = finish("Giallo antico", (0.70, 0.40, 0.14), 0.27, 0, 1.35, 0.48, True, coat=0.26, macro=0.35, macro_var=0.12)
granite = finish("Granito", (0.215, 0.198, 0.182), 0.34, 0, 2.8, 0.36, True, coat=0.18, speckle=78.0)
verde = finish("Verde antico", (0.056, 0.118, 0.088), 0.26, 0, 1.25, 0.56, True, coat=0.28)
fior = finish("Pavonazzetto", (0.625, 0.545, 0.485), 0.30, 0, 0.92, 0.38, True, coat=0.24, macro=0.24, macro_var=0.08)
rosso = finish("Porfido", (0.22, 0.046, 0.036), 0.29, 0, 1.65, 0.32, True, coat=0.26, speckle=95.0)
cipol = finish("Cipollino", (0.245, 0.338, 0.282), 0.29, 0, 0.92, 0.46, True, coat=0.24)
nero = finish("Nero", (0.036, 0.029, 0.022), 0.42)
brick = finish("Laterizio · 筒墙", (0.335, 0.188, 0.128), 0.78, 0, 0.26, 0.52, brick="drum", macro=0.11, macro_var=0.18)
flatbrick = finish("Laterizio · 过渡墙", (0.348, 0.198, 0.135), 0.79, 0, 0.36, 0.44, brick="plane", macro=0.14, macro_var=0.15)
burnt = finish("Bipedales", (0.232, 0.095, 0.052), 0.77, 0, 2.8, 0.38, macro=0.35, macro_var=0.14, bump_strength=0.26)
dust = finish("Tufo", (0.265, 0.212, 0.168), 0.85, 0, 1.25, 0.46, macro=0.22, macro_var=0.16, bump_strength=0.25)
lead = finish("Piombo", (0.175, 0.184, 0.196), 0.50, 0.48, 1.5, 0.24, macro=0.18, macro_var=0.16, bump_strength=0.12)
lead_dark = finish("Piombo scuro", (0.128, 0.136, 0.148), 0.54, 0.44, 1.9, 0.26, macro=0.24, macro_var=0.18, bump_strength=0.14)
bronze = finish("Bronzo", (0.135, 0.098, 0.048), 0.34, 0.80, 4.6, 0.34, coat=0.12, macro=0.55, macro_var=0.16, bump_strength=0.14)
bronze_dark = finish("Bronzo ossidato", (0.072, 0.058, 0.036), 0.38, 0.78, 5.2, 0.36, coat=0.10, macro=0.45, macro_var=0.18, bump_strength=0.16)
gold = finish("Oro", (0.85, 0.48, 0.115), 0.28, 0.84, 5.6, 0.18, coat=0.18)
walnut = finish("Noce", (0.132, 0.044, 0.015), 0.42, 0, 2.2, 0.34, True, coat=0.14)
fresco_warm = finish("Affresco ocra", (0.34, 0.198, 0.118), 0.66, 0, 1.8, 0.24, macro=0.85, macro_var=0.20, bump_strength=0.15)
fresco_blue = finish("Affresco lapislazzuli", (0.128, 0.180, 0.252), 0.64, 0, 1.9, 0.22, macro=0.90, macro_var=0.20, bump_strength=0.14)
window_glass = finish("Vetro · Posi", (0.165, 0.215, 0.285), 0.055, 0.12, 6.5, 0.08, coat=1.0, bump_strength=0.03)
window_glass.node_tree.nodes.get("Principled BSDF").inputs["Coat Roughness"].default_value = 0.03
window_glass.node_tree.nodes.get("Principled BSDF").inputs["IOR"].default_value = 1.52

shell = group("01 · Tamburo e cupola")
entry = group("02 · Avancorpo e portale")
hall = group("03 · Rotonda")
studio = group("05 · Luce e fotografia")


def polar(r, z, a):
    return (r * sin(a), r * cos(a), z)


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

    def emit(self, name, col, count=1, offset=0, bevel=0, angles=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x, -r, z) for x, r, z in self.v], [], self.f)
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

    def segment(self, mat, profile, lo, hi, n=24, smooth=False):
        self.sheet(
            [[polar(r, z, lo + (hi - lo) * i / n) for i in range(n + 1)] for r, z in profile],
            mat,
            smooth=smooth,
        )

    def arch(self, mat, x, r, z, ri, ro, depth, n=48, start=0, stop=pi):
        self.sheet(
            [
                [
                    (x + radius * cos(a), y, z + radius * sin(a))
                    for radius, y in [(ri, r), (ro, r), (ro, r + depth), (ri, r + depth)]
                ]
                for a in (start + (stop - start) * j / n for j in range(n + 1))
            ],
            mat,
            True,
            True,
        )


def circle(count, phase=0):
    return [phase + j * tau / count for j in range(count)]


def cupola():
    # A perimeter shared between successive reveals. Each cell follows the sphere,
    # with wider bottom sills to compensate for the viewing angle from the floor.
    def point(u, v, cut=0):
        return polar((R + cut) * cos(v), R + (R + cut) * sin(v), u)

    def perimeter(du, v0, v1, depth):
        result = []
        for s, t in (
            ((-du, v0), (du, v0)),
            ((du, v0), (du, v1)),
            ((du, v1), (-du, v1)),
            ((-du, v1), (-du, v0)),
        ):
            result.extend(
                point(s[0] + (t[0] - s[0]) * i / 8, s[1] + (t[1] - s[1]) * i / 8, depth) for i in range(8)
            )
        return result

    edges = [radians(a) for a in (0, 12.55, 24.6, 36.1, 46.8, 56.45)]
    for band, (low, high) in enumerate(zip(edges, edges[1:])):
        p = Parts()
        rows = []
        for inset, depth in (
            (0, 0),
            (0.074, 0),
            (0.080, 0.21),
            (0.122, 0.225),
            (0.129, 0.405),
            (0.172, 0.42),
            (0.179, 0.585),
            (0.220, 0.60),
            (0.227, 0.74),
        ):
            half = pi / 28 * (1 - 2 * inset)
            v0 = low + inset * (high - low) * 1.24
            v1 = high - inset * (high - low) * 0.84
            cut = (1 - 0.082 * band) * depth
            rows.append(perimeter(half, v0, v1, cut))
        p.sheet(rows, lime, wrap=True)
        p.sheet(
            [[point(half - j * half / 4, v0 + (v1 - v0) * i / 8, cut) for j in range(9)] for i in range(9)],
            cavity,
            smooth=True,
        )
        p.emit(f"Lacunare {band + 1}", shell, 28)

    p = Parts()
    edge = pi / 2 - asin(OCULUS / R)
    p.lathe(
        lime,
        [((R) * cos(t), R + R * sin(t)) for t in (edge - (edge - edges[-1]) * i / 28 for i in range(29))],
        224,
        caps=False,
    )
    # Moulded cornice bead separating the coffers from the smooth saucer.
    rc = R * cos(edges[-1])
    zc = R + R * sin(edges[-1])
    p.lathe(
        ivory,
        [(rc + 0.04, zc - 0.14), (rc - 0.11, zc - 0.09), (rc - 0.12, zc + 0.08), (rc + 0.03, zc + 0.14)],
        224,
        smooth=False,
        caps=False,
    )
    # Subtle darker stucco wash halo encircling the rain-exposed oculus zone.
    halo = edge - radians(6.5)
    p.lathe(
        cavity,
        [((R - 0.014) * cos(t), R + (R - 0.014) * sin(t)) for t in (edge - (edge - halo) * i / 12 for i in range(13))],
        224,
        caps=False,
    )
    # Original-style channeled bronze compression ring lining the oculus throat & lip.
    p.lathe(
        bronze_dark,
        [
            (5.16, 42.66),
            (5.06, 42.58),
            (4.92, 42.59),
            (4.86, 42.68),
            (4.76, 42.69),
            (4.68, 42.60),
            (4.59, 42.64),
            (4.53, 42.73),
            (4.47, 42.77),
            (OCULUS - 0.02, 42.90),
            (OCULUS - 0.01, 43.30),
            (4.53, 43.46),
            (4.53, 44.62),
            (4.64, 44.78),
            (4.92, 44.80),
            (4.92, 44.92),
            (4.58, 44.94),
        ],
        224,
        smooth=True,
        caps=False,
    )
    # Subtle gilt-bronze inner astragal lip catching sky light from below.
    p.band(bronze, 4.78, 42.66, 0.075, 0.11, 224)
    p.band(gold, 4.66, 42.625, 0.042, 0.08, 224)
    # Stepped exterior travertine oculus curb ring.
    p.lathe(
        ivory,
        [
            (5.48, 44.32),
            (5.48, 44.58),
            (5.26, 44.62),
            (5.22, 44.80),
            (4.94, 44.84),
            (4.94, 44.95),
            (4.60, 44.96),
            (4.60, 44.34),
        ],
        224,
        smooth=False,
        caps=False,
    )
    p.emit("Anello dell’oculo", shell)

    # Stepped haunches and seamed upper lead cap. The opening stays clear through both skins.
    p = Parts()
    steps = [(28.35, 30.5), (28.35, 30.72), (26.65, 30.85)]
    for i in range(7):
        r, z = 26.65 - i * 1.02, 30.85 + i * 0.765
        steps.extend([(r, z + 0.62), (r + 0.09, z + 0.65), (r + 0.09, z + 0.765), (r - 1.02, z + 0.765)])
        p.band(ivory, r + 0.125, z + 0.705, 0.122, 0.145, 336)
        p.band(nero, r + 0.04, z + 0.625, 0.032, 0.06, 336)
    p.lathe(dust, steps, 336, smooth=False, caps=False)
    cap = [(19.51 - (19.51 - 4.86) * i / 42) for i in range(43)]

    def height(r):
        return 44.75 - 8.545 * (r * r - 4.59**2) / (19.51**2 - 4.59**2) - 0.43 * (19.51 - r) / 14.92

    # Stepped overlapping horizontal lead sheet courses alternating subtle patina tones.
    for idx in range(0, len(cap) - 1, 3):
        seg = cap[idx : min(len(cap), idx + 4)]
        ring_mat = lead if (idx // 3) % 2 == 0 else lead_dark
        lip = 0.042
        prof = [(seg[0], height(seg[0]) - 0.015)] + [(r, height(r) + lip) for r in seg] + [
            (seg[-1], height(seg[-1]) + lip + 0.018)
        ]
        p.lathe(ring_mat, prof, 336, caps=False)
        # Shadow seam band right under each horizontal overlap drip edge.
        p.band(lead_dark, seg[0] + 0.025, height(seg[0]) + 0.012, 0.052, 0.055, 336)
    p.emit("Calotta · gradoni e piombo", shell)
    p = Parts()
    p.sheet(
        [
            [
                (x, r, height(r) + z)
                for x, z in (
                    (-0.056, 0.01),
                    (-0.044, 0.092),
                    (-0.022, 0.128),
                    (0.022, 0.128),
                    (0.044, 0.092),
                    (0.056, 0.01),
                )
            ]
            for r in cap
        ],
        lead,
        True,
        True,
        True,
    )
    p.emit("Giunto radiale", shell, 112)


def drum():
    p = Parts()
    p.segment(brick, [(E, -0.35), (E, 17.55)], 0.19, tau - 0.19, 384, True)
    p.lathe(brick, [(E, 17.55), (E, 30.51)], 384, caps=False)
    # Subtle horizontal bipedales brick lacing courses (clipped around the entrance opening!).
    for z in (3.1, 6.2, 9.3, 14.8):
        p.segment(
            burnt,
            [(E - 0.02, z - 0.072), (E + 0.036, z - 0.072), (E + 0.036, z + 0.072), (E - 0.02, z + 0.072)],
            0.19,
            tau - 0.19,
            320,
        )
    for z in (18.2, 24.8, 27.6):
        p.band(burnt, E + 0.035, z, 0.145, 0.065, 384)
    for z, scale in ((11.92, 0.84), (21.98, 1.04), (30.36, 1.32)):
        p.lathe(
            ivory,
            [
                (E + scale * x, z + scale * h)
                for x, h in (
                    (-0.08, -0.48),
                    (0.08, -0.42),
                    (0.11, -0.26),
                    (0.26, -0.20),
                    (0.30, -0.10),
                    (0.56, 0.00),
                    (0.56, 0.17),
                    (0.64, 0.19),
                    (0.64, 0.29),
                    (-0.04, 0.36),
                )
            ],
            384,
            smooth=False,
            caps=False,
        )
        # Projecting corbels/modillions on upper & middle cornices, crisp dentils on lower.
        mod_count = 240 if scale > 0.9 else 320
        mod_w = 0.28 if scale > 0.9 else 0.14
        for a in circle(mod_count):
            p.box(
                ivory if scale > 0.9 else dust,
                0,
                E + 0.22 * scale,
                z - 0.24 * scale,
                mod_w,
                0.44 * scale,
                0.24 * scale,
                angle=a,
            )
    p.band(dust, E + 0.26, 0.22, 1.14, 0.36, 384)
    p.band(ivory, E + 0.31, 0.84, 0.195, 0.35, 384)
    p.band(ivory, E + 0.29, -0.28, 0.16, 0.32, 384)
    p.emit("Tamburo · cortina laterizia", shell)

    def framed_window(target, u_angle, z, w, h):
        # Projecting travertine sill on twin consoles, moulded jambs, lintel hood & bronze grille.
        target.box(ivory, 0, E + 0.13, z - h / 2 - 0.11, w + 0.34, 0.30, 0.16, angle=u_angle)
        for sx in (-1, 1):
            target.box(
                ivory,
                sx * (w / 2 - 0.05),
                E + 0.11,
                z - h / 2 - 0.28,
                0.15,
                0.24,
                0.21,
                angle=u_angle,
            )
            target.box(ivory, sx * (w / 2 + 0.085), E + 0.085, z, 0.17, 0.21, h + 0.08, angle=u_angle)
        target.box(ivory, 0, E + 0.11, z + h / 2 + 0.10, w + 0.38, 0.26, 0.15, angle=u_angle)
        target.box(ivory, 0, E + 0.155, z + h / 2 + 0.22, w + 0.50, 0.34, 0.11, angle=u_angle)
        target.box(nero, 0, E + 0.025, z, w, 0.04, h, angle=u_angle)
        for j in range(5):
            target.box(
                bronze_dark,
                (j - 2) * (w / 5.4),
                E + 0.095,
                z,
                0.036,
                0.05,
                h - 0.04,
                angle=u_angle,
            )
        for dz in (-h * 0.22, h * 0.22):
            target.box(bronze_dark, 0, E + 0.095, z + dz, w - 0.02, 0.05, 0.036, angle=u_angle)

    # Double-ring projecting brick relieving arches (bipedales) with shadow soffit groove.
    p = Parts()
    for u, z, r, count in (
        (0, 12.67, 6.96, 78),
        (-5, 3.51, 3.94, 49),
        (5, 3.51, 3.94, 49),
        (0, 22.68, 5.16, 56),
    ):
        for j in range(count):

            def pos(b, a, outer):
                return polar(E + outer, z + b * sin(a), (u + b * cos(a)) / E)

            # Outer & inner bipedales voussoir rings separated by a crisp mortar channel.
            p.sheet(
                [
                    [
                        pos(h, pi * (j + t) / count, d)
                        for h, d in ((r, -0.02), (r + 0.44, -0.02), (r + 0.44, 0.115), (r, 0.115))
                    ]
                    for t in (0.06, 0.94)
                ],
                burnt if j % 4 else dust,
                True,
                True,
            )
            p.sheet(
                [
                    [
                        pos(h, pi * (j + t) / count, d)
                        for h, d in ((r + 0.50, -0.02), (r + 0.92, -0.02), (r + 0.92, 0.095), (r + 0.50, 0.095))
                    ]
                    for t in (0.07, 0.93)
                ],
                burnt if (j + 1) % 5 else ivory,
                True,
                True,
            )
        # Subtle recessed shadow arc right beneath the inner voussoir ring.
        p.sheet(
            [
                [pos(h, pi * j / 48, d) for h, d in ((r - 0.14, 0.005), (r - 0.01, 0.005), (r - 0.01, 0.062), (r - 0.14, 0.062))]
                for j in range(49)
            ],
            nero,
            True,
            True,
        )
    for u, z, h in ((0, 7.68, 1.62), (-6.3, 13.8, 1.4), (6.3, 13.8, 1.4), (0, 23.4, 1.31)):
        framed_window(p, u / E, z, 0.68, h)
    p.emit("Archi di scarico", shell, angles=circle(8)[1:], bevel=0.009)
    p = Parts()
    for a in circle(8, pi / 8):
        if min(a, tau - a) < 0.5:
            continue
        framed_window(p, a, 7.8, 0.72, 1.46)
    p.emit("Finestrini", shell)


def pavement():
    p = Parts()
    p.lathe(fior, [(27.7, -0.35), (27.7, -0.029)], 224)
    module, width = 13 * 0.296, 10 * 0.296
    for i in range(-6, 7):
        for j in range(-6, 7):
            if i * i + j * j > 41:
                continue
            x, r = i * module, j * module
            p.box(carrara, x, r, -0.05, module - 0.008, module - 0.008, 0.078)
            disk = (i + j) % 2 == 0
            p.box(giallo if disk else rosso, x, r, -0.029, width, width, 0.048)
            if disk:
                p.lathe(rosso if (i - j) % 4 == 0 else granite, [(1.38, -0.013), (1.38, 0)], 96, x, r)
            else:
                p.box(fior if i % 2 else cipol, x, r, -0.014, 2.27, 2.27, 0.028)
    for a in circle(22):
        x, r, _ = polar(0.922, 0, a)
        p.lathe(nero, [(0.027, -0.005), (0.027, 0.002)], 16, x, r)
    p.band(verde, 21.19, 0.001, 0.006, 0.22)
    p.band(rosso, 21.56, 0.002, 0.008, 0.29)
    p.box(ivory, 0, 27.5, -0.045, 9, 1.0, 0.087)
    p.emit("Opus sectile", hall)


def column(p, x, y, base, height, mat, fluted=True):
    """Corinthian order, scaled for the screen and for the smaller aedicules."""
    k = height / 10

    def turned(material, profile):
        p.lathe(material, [(r * k, z * k + base) for r, z in profile], 64, x, y)

    p.box(carrara, x, y, base + 0.118 * k, 1.43 * k, 1.43 * k, 0.236 * k)
    turned(
        ivory,
        [
            (0.67, 0.22),
            (0.705, 0.275),
            (0.68, 0.333),
            (0.60, 0.365),
            (0.58, 0.396),
            (0.633, 0.44),
            (0.628, 0.485),
            (0.554, 0.52),
            (0.545, 0.592),
            (0.57, 0.607),
            (0.567, 0.665),
            (0.515, 0.69),
        ],
    )
    rows = []
    flute_n = 24
    sub = 8  # 2 fillet edge samples + 6 concave semicircular flute samples
    for z, radius, indent in (
        (0.665, 0.512, 0),
        (0.78, 0.51, 0.041),
        (2.98, 0.503, 0.046),
        (6.57, 0.463, 0.041),
        (8.43, 0.433, 0.037),
        (8.51, 0.432, 0),
    ):
        ring = []
        for f in range(flute_n):
            a0 = f * tau / flute_n
            da = tau / flute_n
            for s in range(sub):
                if fluted:
                    if s == 0:
                        frac, depth = 0.0, 0.0
                    elif s == 1:
                        frac, depth = 0.14, 0.0
                    elif s == sub - 1:
                        frac, depth = 0.86, 0.0
                    else:
                        u = (s - 1) / (sub - 2)
                        frac = 0.14 + 0.72 * u
                        depth = indent * sin(u * pi) ** 0.82
                else:
                    frac, depth = s / sub, 0.0
                a = a0 + frac * da
                d = k * (radius - depth)
                ring.append((x + d * sin(a), y + d * cos(a), base + k * z))
        rows.append(ring)
    if fluted:
        n_ring, start = len(rows[0]), len(p.v)
        for row in rows:
            p.v.extend(row)
        for r_idx in range(len(rows) - 1):
            base_i = start + r_idx * n_ring
            for j in range(n_ring):
                nxt = (j + 1) % n_ring
                # Crisp flat fillets between curved concave flutes.
                is_fillet = (j % sub) in (0, sub - 1)
                p.face((base_i + j, base_i + nxt, base_i + nxt + n_ring, base_i + j + n_ring), mat, not is_fillet)
        end = start + n_ring * (len(rows) - 1)
        p.face(tuple(reversed(range(start, start + n_ring))), mat)
        p.face(tuple(range(end, end + n_ring)), mat)
    else:
        p.sheet(rows, mat, True, True, True)
    turned(
        ivory,
        [
            (0.448, 8.505),
            (0.498, 8.54),
            (0.496, 8.598),
            (0.466, 8.636),
            (0.473, 8.92),
            (0.51, 9.24),
            (0.629, 9.68),
            (0.703, 9.75),
            (0.706, 9.845),
        ],
    )
    for layer in range(2):
        for a in circle(8, layer * pi / 8):
            petals = []
            for j, (z, radius, width) in enumerate(
                (
                    (0, 0.461, 0.108),
                    (0.14, 0.51, 0.151),
                    (0.275, 0.545, 0.172),
                    (0.331, 0.549, 0.124),
                    (0.428, 0.57, 0.161),
                    (0.478, 0.594, 0.093),
                    (0.536, 0.64, 0.127),
                    (0.61, 0.713, 0.084),
                    (0.532, 0.769, 0.018),
                )
            ):
                ring = []
                for t in range(-4, 5):
                    dx = t * width / 4
                    d = radius + 0.032 * layer + 0.023 * cos(3 * pi * t / 4)
                    ring.append(
                        (
                            x + k * (sin(a) * d + cos(a) * dx),
                            y + k * (cos(a) * d - sin(a) * dx),
                            base + k * (8.619 + 0.363 * layer + z - 0.0024 * t * t),
                        )
                    )
                petals.append(ring)
            p.sheet(petals, carrara, smooth=True)
    for side in (-1, 1):
        for back in (-1, 1):
            for outer in (0, 0.048):
                p.disk(
                    ivory if not outer else carrara,
                    x + side * 0.601 * k,
                    y + back * (0.59 + outer) * k,
                    base + 9.612 * k,
                    (0.158 - outer) * k,
                    0.108 * back * k,
                    (0.158 - outer) * k,
                    22,
                )
            p.disk(
                granite,
                x + side * 0.601 * k,
                y + back * 0.727 * k,
                base + 9.612 * k,
                0.047 * k,
                0.034 * back * k,
                0.047 * k,
            )
    for z, w, h in ((9.829, 1.439, 0.103), (9.911, 1.536, 0.066), (9.965, 1.573, 0.07)):
        p.box(ivory, x, y, base + z * k, k * w, k * w, k * h)


def frame(p, x, r, z, w, h, border, mat, thick=0.07, angle=0):
    for s in (-1, 1):
        p.box(mat, x + s * (w - border) * 0.5, r, z, border, thick, h, angle=angle)
        p.box(mat, x, r, z + s * (h - border) * 0.5, w - 2 * border, thick, border, angle=angle)


def panel(p, x, r, z, w, h, surface, trim=verde, angle=0):
    p.box(surface, x, r, z, w, 0.112, h, angle=angle)
    frame(p, x, r - 0.071, z, w, h, 0.115, trim, 0.06, angle)
    frame(p, x, r - 0.105, z, w - 0.246, h - 0.246, 0.05, carrara, 0.046, angle)


def pediment(p, r, z, w, rise, curved, material):
    """Alternating segmental and triangular crowns of the eight small shrines."""
    if curved:
        radius = w * w / (8 * rise) + rise / 2
        delta = asin(w / (2 * radius))
        start, stop = pi / 2 - delta, pi / 2 + delta
        center = z + rise - radius
        p.relief(
            material,
            [
                (radius * cos(t), center + radius * sin(t))
                for t in (start + 2 * delta * j / 40 for j in range(41))
            ],
            r - 0.15,
            0.69,
        )
        for offset, stone in ((0, ivory), (0.08, carrara), (0.19, granite)):
            p.arch(stone, 0, r - 0.23, center, radius + offset, radius + offset + 0.084, 0.98, 48, start, stop)
    else:
        p.relief(material, [(-w / 2, z), (w / 2, z), (0, z + rise)], r - 0.15, 0.77)
        for s in [-1, 1]:
            for i, stone in enumerate((carrara, ivory, granite)):
                b = z + i * 0.12
                p.relief(
                    stone,
                    [(0, b + rise), (s * w * 0.51, b - 0.02), (s * w * 0.51, b + 0.10), (0, b + rise + 0.12)],
                    r - 0.25,
                    0.94,
                )
    p.box(ivory, 0, r + 0.28, z - 0.035, w + 0.14, 1.071, 0.133)


def aedicules():
    for mode in (0, 1):
        p = Parts()
        for s in (-1, 1):
            column(p, s * 1.455, 20.09, 1.36, 5.095, rosso if mode else cipol, False)
        for z, w, h, r, d, stone in (
            (0.154, 4.37, 0.31, 20.48, 2, ivory),
            (0.764, 4, 1, 20.55, 1.65, fior),
            (1.27, 4.235, 0.196, 20.48, 1.93, carrara),
            (6.52, 3.99, 0.145, 20.25, 1.23, carrara),
            (6.679, 4.08, 0.173, 20.25, 1.29, verde),
            (6.86, 4.14, 0.21, 20.25, 1.34, granite),
            (7.044, 4.31, 0.16, 20.21, 1.428, ivory),
        ):
            p.box(stone, 0, r, z, w, d, h)
        panel(p, 0, 19.721, 0.785, 3.665, 0.83, carrara, rosso)
        # Flanking niche wall surround framing a genuinely deep recessed marble niche.
        for s in (-1, 1):
            p.box(fior, s * 1.19, 20.98, 3.985, 0.36, 0.46, 4.75)
            p.box(carrara, s * 1.045, 20.82, 3.22, 0.14, 0.24, 3.16)
            p.box(ivory, s * 1.05, 20.80, 4.86, 0.24, 0.34, 0.14)
        p.box(fior, 0, 20.98, 6.08, 2.72, 0.46, 0.56)
        p.box(ivory, 0, 20.84, 1.54, 2.72, 0.72, 0.22)
        p.arch(carrara, 0, 20.72, 4.86, 1.01, 1.17, 0.34, 48)
        p.arch(ivory, 0, 20.66, 4.86, 1.17, 1.29, 0.36, 48)
        # Curved marble-lined deep apse cavity (r = 20.78 receding to 21.56).
        nr, nc = 1.01, 20.55
        p.sheet(
            [
                [(nr * cos(t), nc + nr * sin(t), z) for t in (pi * j / 24 for j in range(25))]
                for z in (4.86, 1.62)
            ],
            giallo if mode else fior,
            smooth=True,
        )
        # Impost cornice inside niche curve.
        p.sheet(
            [
                [(rad * cos(t), nc + rad * sin(t), z) for t in (pi * j / 24 for j in range(25))]
                for rad, z in ((0.99, 4.74), (0.93, 4.79), (0.93, 4.88), (1.01, 4.90))
            ],
            ivory,
            smooth=False,
        )
        # Sculpted scalloped half-dome conch (conca) with fluted radiating shell ribs.
        conch = []
        for bi in range(13):
            b = bi * (pi / 2 - 0.002) / 12
            row = []
            for ti in range(37):
                t = pi * ti / 36
                rib = 0.075 * sin(t * 9) ** 2 * cos(b)
                rr = nr - rib
                row.append((rr * cos(t) * cos(b), nc + rr * sin(t) * cos(b), 4.86 + rr * sin(b)))
            conch.append(row)
        p.sheet(conch, carrara if mode else ivory, smooth=True)
        p.disk(gold, 0, nc + nr * 0.86, 4.94, 0.22, -0.09, 0.16, 16)
        # Gilded classical altarpiece relief panel set clearly inside the luminous curved niche.
        p.box(fresco_blue if mode else fresco_warm, 0, 21.17, 3.24, 1.24, 0.08, 2.38)
        frame(p, 0, 21.10, 3.24, 1.36, 2.52, 0.085, gold, 0.08)
        p.box(gold, 0, 21.11, 3.28, 0.095, 0.09, 1.24)
        p.box(gold, 0, 21.11, 3.50, 0.66, 0.09, 0.09)
        # Altar mensa ledge, gradine & pair of turned gilt candlesticks with wax tapers.
        p.box(carrara, 0, 20.55, 1.50, 2.02, 0.96, 0.14)
        for sx in (-0.64, 0.64):
            p.lathe(
                gold,
                [(0.14, 1.57), (0.08, 1.66), (0.05, 1.94), (0.10, 2.01), (0.105, 2.05)],
                20,
                sx,
                20.36,
            )
            p.lathe(carrara, [(0.042, 2.05), (0.040, 2.40)], 16, sx, 20.36)
        pediment(p, 19.87, 7.129, 4.15, 0.872, mode, cipol if mode else fior)
        p.emit(
            "Edicola · arco" if mode else "Edicola · timpano",
            hall,
            angles=[SPAN * (j + 0.5) for j in ((1, 2, 5, 6) if mode else (0, 3, 4, 7))],
            bevel=0.012,
        )


def lower_order():
    p = Parts()
    lo, hi = OPEN, SPAN - OPEN
    p.segment(fior, [(R, 10.65), (R, -0.07)], lo, hi, 32, True)
    for z, h, mat in (
        (0.38, 0.75, granite),
        (0.85, 0.18, carrara),
        (8.81, 0.14, giallo),
        (9.03, 0.27, verde),
        (10.39, 0.25, granite),
    ):
        p.segment(
            mat,
            [(R + 0.02, z + h / 2), (R - 0.12, z + h / 2), (R - 0.12, z - h / 2), (R + 0.02, z - h / 2)],
            lo,
            hi,
        )
    for i in range(5):
        a = lo + (i + 0.5) * (hi - lo) / 5
        panel(p, 0, R - 0.08, 4.78, 1.551, 7.51, fior if i % 2 else cipol, rosso, a)
        panel(p, 0, R - 0.08, 9.75, 1.527, 1.051, giallo, granite, a)
    p.emit("Pilone", hall, 8)

    for curved in (True, False):
        p = Parts()
        for side in (-1, 1):
            column(p, 1.64 * side, 21.55, 0, 10.56, giallo if not curved else fior)
            for z, w, h, mat in (
                (0.36, 1.456, 0.72, ivory),
                (4.97, 1.044, 8.5, giallo),
                (9.79, 1.35, 1.54, carrara),
            ):
                p.box(mat, side * 4.88, 21.05, z, w, 0.813, h)
            for j in range(6):
                p.box(fior, side * 4.88 + (j - 2.5) * 0.149, 20.632, 4.96, 0.044, 0.084, 8.47)
        if curved:
            curved_wall(p, 10.58)
        else:
            p.box(fior, 0, 25.366, 5.24, 9.13, 0.284, 10.61)
            for s in (-1, 1):
                p.box(cipol, s * 4.507, 23.22, 5.26, 0.159, 4.37, 10.6)
        p.box(ivory, 0, 23.1, 10.67, 9.74, 5.79, 0.34)
        panel(p, 0, 25.04, 5.35, 4.81, 8.91, fior, granite)
        panel(p, 0, 24.859, 5.98, 3.47, 5.26, rosso, ivory)
        p.box(fresco_warm if curved else fresco_blue, 0, 24.78, 5.96, 2.66, 0.06, 4.18)
        frame(p, 0, 24.72, 5.96, 2.82, 4.34, 0.11, gold, 0.08)
        for s in (-1, 1):
            column(p, 2.19 * s, 24.25, 1.3, 7.52, verde, False)
            p.lathe(gold, [(0.15, 1.40), (0.08, 1.52), (0.05, 1.88), (0.11, 1.98), (0.12, 2.02)], 20, s * 1.15, 23.62)
            p.lathe(carrara, [(0.045, 2.02), (0.043, 2.48)], 16, s * 1.15, 23.62)
        p.box(carrara, 0, 24.1, 0.686, 5.62, 1.91, 1.39)
        p.box(ivory, 0, 24.1, 8.94, 5.62, 1.92, 0.265)
        p.box(gold, 0, 24.66, 6.10, 0.129, 0.137, 2.04)
        p.box(gold, 0, 24.66, 6.54, 1.17, 0.157, 0.127)
        p.emit(
            "Esedra semicircolare" if curved else "Esedra rettangolare",
            hall,
            angles=[pi / 2, pi * 1.5] if curved else circle(4, SPAN),
            bevel=0.01,
        )


def curved_wall(p, h):
    for i in range(11):
        a = -pi / 2 + i * pi / 11
        p.sheet(
            [
                [(4.475 * sin(t), JAMB + 4.475 * cos(t), z) for t in (a + pi * j / 88 for j in range(9))]
                for z in (h, 0)
            ],
            fior if i % 2 else cipol,
            smooth=True,
        )
        for mat, z, dh in ((granite, 1.86, 0.17), (rosso, h - 0.69, 0.42), (ivory, h - 0.34, 0.26)):
            p.sheet(
                [
                    [(4.403 * sin(t), JAMB + 4.403 * cos(t), v) for t in (a + pi * j / 88 for j in range(9))]
                    for v in (z + dh, z)
                ],
                mat,
                smooth=True,
            )


def apse():
    p = Parts()
    curved_wall(p, 12.76)
    # Coffered gilded half-dome with recessed concentric ribs and 3D sculpted rosettes.
    def dome_pt(u, v, rad):
        return (rad * cos(v) * sin(u), JAMB + rad * cos(v) * cos(u), 12.74 + rad * sin(v))

    for i in range(25):
        a = i * pi / 50
        p.sheet(
            [
                [dome_pt(-pi / 2 + pi * j / 64, b, 4.49) for j in range(65)]
                for b in (a, min(pi / 2 - 0.0001, a + pi / 50))
            ],
            gold if i in (0, 1, 9, 10, 18, 19) else giallo,
            smooth=True,
        )
    # Recessed octagonal/curved coffer bands framing the gilded rosettes.
    for b0, b1, count in ((0.14, 0.58, 7), (0.64, 1.12, 5), (1.17, 1.44, 3)):
        for j in range(count):
            u0 = j * pi / count - pi / 2 + 0.045
            u1 = (j + 1) * pi / count - pi / 2 - 0.045
            p.sheet(
                [
                    [dome_pt(u0 + (u1 - u0) * t / 8, b0, rad) for t in range(9)]
                    for rad in (4.42, 4.49)
                ],
                gold,
                smooth=False,
            )
            p.sheet(
                [
                    [dome_pt(u0 + (u1 - u0) * t / 8, b1, rad) for t in range(9)]
                    for rad in (4.49, 4.42)
                ],
                gold,
                smooth=False,
            )
            for u in (u0, u1):
                p.sheet(
                    [[dome_pt(u, b0 + (b1 - b0) * t / 6, rad) for t in range(7)] for rad in (4.42, 4.49)],
                    gold,
                    smooth=False,
                )
    # Sculpted 3D double-tiered rosettes inside each apse coffer.
    for b, count in ((0.357, 7), (0.88, 5), (1.30, 3)):
        for j in range(count):
            a = (j + 0.5) * pi / count - pi / 2
            for width, mat, r_outer, r_inner in (
                (0.195, rosso, 4.475, 4.448),
                (0.155, gold, 4.448, 4.395),
                (0.095, gold, 4.415, 4.355),
                (0.048, verde, 4.365, 4.335),
            ):

                def petals(factor, rad):
                    row = []
                    for t in circle(48):
                        q = factor * width * (1 + 0.22 * cos(8 * t))
                        u, v = a + q * sin(t) / max(0.25, cos(b)), b + q * cos(t)
                        row.append(dome_pt(u, v, rad))
                    return row

                p.sheet(
                    [petals(0.05, r_inner), petals(0.45, r_inner + 0.012), petals(0.86, r_outer), petals(1.0, r_outer + 0.006)],
                    mat,
                    True,
                    False,
                    True,
                )
    for s in (-1, 1):
        column(p, s * 4.985, 20.53, 0, 10.56, granite, False)
        column(p, s * 2.64, 24.46, 0, 10.56, fior, False)
        for j in range(6):
            x = s * (0.39 + 0.65 * j)
            r = JAMB + sqrt(4.4**2 - x * x) - 0.28
            p.box(walnut, x, r, 2.27, 0.649, 0.54, 4.48)
            frame(p, x, r - 0.274, 2.75, 0.526, 2.58, 0.052, bronze)
            p.lathe(gold, [(0.146, 4.51), (0.077, 4.68), (0.102, 4.846), (0.023, 4.963)], 20, x, r)
    for j in range(3):
        p.box(carrara, 0, 20, 0.072 + 0.128 * j, 9.43 - 0.48 * j, 6.7 - 0.55 * j, 0.145)
    panel(p, 0, 25.19, 8.10, 2.018, 2.76, rosso, gold)
    panel(p, 0, 25.073, 8.1, 1.732, 2.41, giallo, granite)
    p.box(verde, 0, 19.55, 1.024, 3.88, 1.58, 1.296)
    panel(p, 0, 18.721, 1.023, 3.677, 1.146, fior, gold)
    p.box(carrara, 0, 19.55, 1.72, 4.174, 1.791, 0.172)
    p.box(gold, 0, 20.03, 2.908, 0.104, 0.099, 2.2)
    p.box(gold, 0, 20.03, 3.37, 1.025, 0.105, 0.11)
    for x in (-1.7, -1.23, 1.23, 1.7):
        p.lathe(
            gold, [(0.152, 1.79), (0.084, 1.91), (0.047, 2.33), (0.127, 2.42), (0.152, 2.461)], 24, x, 19.71
        )
        p.lathe(carrara, [(0.061, 2.46), (0.059, 2.966)], 16, x, 19.71)
    p.emit("Abside maggiore", hall, offset=pi, bevel=0.008)


def attic():
    p = Parts()
    # Interrupt the lower entablature at both great arches.
    for start in (0, pi):
        lo, hi = start + OPEN, start + pi - OPEN
        p.segment(fior, [(R, 20.98), (R, 10.56)], lo, hi, 192, True)
        for z, h, r, mat in [
            (10.64, 0.17, 20.81, ivory),
            (10.809, 0.192, 20.737, fior),
            (11.105, 0.461, 20.697, carrara),
            (11.649, 0.753, 20.69, rosso),
            (12.034, 0.106, 20.54, ivory),
            (12.199, 0.225, 20.473, cipol),
            (12.42, 0.269, 20.225, carrara),
            (12.651, 0.199, 20.163, granite),
            (12.832, 0.193, 20.07, carrara),
            (13.697, 1.56, 21.35, fior),
            (14.442, 0.154, 21.26, verde),
        ]:
            p.segment(
                mat, [(21.68, z + h / 2), (r, z + h / 2), (r, z - h / 2), (21.68, z - h / 2)], lo, hi, 172
            )
        for j in range(132):
            p.box(ivory, 0, 20.57, 12.177, 0.201, 0.397, 0.225, angle=lo + (hi - lo) * (j + 0.5) / 132)
    for z, h, r, mat in [
        (20.61, 0.593, 21.56, fior),
        (20.97, 0.166, 21.14, granite),
        (21.091, 0.12, 21.06, ivory),
        (21.23, 0.159, 20.944, carrara),
        (21.428, 0.251, 20.799, ivory),
        (21.603, 0.112, 20.688, carrara),
    ]:
        p.band(mat, 21.78, z, h, 21.78 - r, 384)
    p.emit("Trabeazione", hall)

    p = Parts()
    # Segmental spandrels and curved soffits on the long axis.
    for t in range(64):
        a, b = pi * t / 64, pi * (t + 1) / 64
        p.sheet(
            [
                [
                    (4.475 * cos(q), sqrt(R * R - (4.475 * cos(q)) ** 2), z)
                    for q in (a, b)
                    for z in [20.98 if top else 12.74 + 4.475 * sin(q)]
                ]
                for top in (0, 1)
            ],
            carrara,
        )
    p.arch(ivory, 0, 20.14, 12.74, 4.461, 4.657, 1.56)
    p.arch(granite, 0, 20.32, 12.74, 4.649, 4.856, 1.37)
    p.arch(carrara, 0, 20.23, 12.74, 4.831, 5.07, 1.505)
    for j in range(59):
        p.arch(ivory, 0, 20.347, 12.74, 5.09, 5.28, 1.43, 2, pi * (j + 0.18) / 59, pi * (j + 0.82) / 59)
    for s in (-1, 1):
        p.box(carrara, s * 4.985, 20.844, 11.608, 1.677, 1.9, 2.115)
        p.box(ivory, s * 4.985, 20.844, 12.7, 1.971, 2.149, 0.261)
    p.emit("Arcone", hall, 2, bevel=0.009)

    p = Parts()
    panel(p, 0, 21.441, 17.667, 4.611, 5.515, fior, granite)
    frame(p, 0, 21.297, 17.667, 4.112, 4.938, 0.081, verde)
    frame(p, 0, 21.249, 17.667, 3.952, 4.78, 0.094, carrara)
    p.emit(
        "Specchiatura",
        hall,
        angles=[a for j, a in enumerate(circle(16, pi / 16)) if j % 8 not in (0, 7)],
        bevel=0.015,
    )
    # Stop the adjacent panels above the crowns, preserving the full arch opening.
    p = Parts()
    for sign in (-1, 1):
        panel(p, 0, 21.406, 19.406, 4.611, 2.043, fior, granite, sign * pi / 16)
    p.emit("Soprarco", hall, 2, bevel=0.013)
    p = Parts()
    # 1757 Paolo Posi attic windows: pedimented moulded marble surrounds,
    # console-bracketed sills, reflective sky-tinted glazed panes & 3x4 mullions.
    # Outer marble reveal framing the recessed window niche.
    for s in (-1, 1):
        p.box(ivory, s * 1.62, 21.38, 17.196, 0.34, 0.52, 5.42)
        p.box(carrara, s * 1.44, 21.25, 17.196, 0.14, 0.30, 5.20)
        # Console scroll brackets supporting the projecting sill.
        p.box(ivory, s * 1.38, 21.17, 14.43, 0.24, 0.48, 0.36)
        p.box(carrara, s * 1.38, 21.02, 14.52, 0.20, 0.22, 0.16)
    p.box(ivory, 0, 21.38, 14.58, 3.58, 0.52, 0.28)
    p.box(ivory, 0, 21.38, 19.82, 3.58, 0.52, 0.28)
    # Recessed reflective crown-glass pane softly reflecting skylight from the oculus.
    p.box(window_glass, 0, 21.56, 17.20, 2.76, 0.05, 4.98)
    # Outer casement sash & crisp 3x4 bronze/walnut mullion-and-transom grid.
    frame(p, 0, 21.48, 17.20, 2.78, 5.02, 0.11, walnut, 0.10)
    for j in (1, 2):
        p.box(bronze, (j - 1.5) * (2.60 / 3.0), 21.47, 17.20, 0.072, 0.095, 4.94)
    for j in (1, 2, 3):
        p.box(bronze, 0, 21.465, 14.70 + j * (5.00 / 4.0), 2.70, 0.092, 0.072)
    # Fine secondary glazing muntins inside each pane for crisp scale.
    for j in range(3):
        cx = (j - 1) * (2.60 / 3.0)
        p.box(bronze_dark, cx, 21.505, 17.20, 0.024, 0.04, 4.92)
    for j in range(4):
        cz = 14.70 + (j + 0.5) * (5.00 / 4.0)
        p.box(bronze_dark, 0, 21.505, cz, 2.68, 0.04, 0.024)
    # Projecting sill, frieze band, entablature cornice & low triangular pediment hood.
    for z, w, d, h, mat in (
        (14.66, 3.68, 0.72, 0.18, carrara),
        (19.72, 3.52, 0.42, 0.20, verde),
        (19.90, 3.74, 0.62, 0.16, carrara),
        (20.04, 3.92, 0.74, 0.12, ivory),
    ):
        p.box(mat, 0, 21.26, z, w, d, h)
    # Pedimented hood (peaking at z=20.48, safely below upper cornice at 20.61).
    p.relief(carrara, [(-1.86, 20.06), (1.86, 20.06), (0, 20.48)], 21.08, 0.58)
    for s in (-1, 1):
        p.relief(
            ivory,
            [(0, 20.46), (s * 1.98, 20.02), (s * 1.98, 20.13), (0, 20.57)],
            20.92,
            0.74,
        )
    p.emit("Finestra cieca", hall, angles=[a for j, a in enumerate(circle(16)) if j % 8], bevel=0.014)


def votive_pair():
    """Dignified classical draped marble figures flanking the high altar (contrapposto)."""
    for sign, angle in ((-1, 3.5 * SPAN), (1, 4.5 * SPAN)):
        p = Parts()

        def limb(knots, material=carrara, sides=20):
            rows = []
            for i, (x, y, z, r) in enumerate(knots):
                a, b = knots[max(0, i - 1)], knots[min(len(knots) - 1, i + 1)]
                direction = (Vector(b[:3]) - Vector(a[:3])).normalized()
                ref = Vector((0, 1, 0)) if abs(direction.y) < 0.92 else Vector((1, 0, 0))
                u = direction.cross(ref).normalized()
                v = direction.cross(u)
                rows.append([Vector((x, y, z)) + r * (cos(t) * u + sin(t) * v) for t in circle(sides)])
            p.sheet(rows, material, True, True, True)

        # Refined stepped marble plinth pedestal with porphyry tablet.
        p.box(ivory, 0, 20.52, 1.92, 1.44, 0.94, 0.18)
        p.box(carrara, 0, 20.52, 2.13, 1.26, 0.80, 0.26)
        p.box(rosso, 0, 20.11, 2.13, 0.96, 0.04, 0.16)
        p.box(carrara, 0, 20.52, 2.30, 1.42, 0.92, 0.10)
        p.box(ivory, 0, 20.48, 2.38, 1.06, 0.66, 0.07)

        # Feet / classical sandals peeking forward on the plinth.
        for s, dy in ((-1, 0.0), (1, 0.06)):
            limb(
                [
                    (sign * s * 0.16, 20.48 + dy, 2.43, 0.085),
                    (sign * s * 0.17, 20.28 + dy, 2.44, 0.072),
                    (sign * s * 0.17, 20.18 + dy, 2.43, 0.048),
                ],
                carrara,
                14,
            )

        # Inner tunic (tunica) with 18 crisp vertical contrapposto fluted drapery folds.
        tunic_rows = []
        for dx, dz_y, z, w, d, shift, amp in (
            (0.02, 0.00, 2.395, 0.45, 0.30, 0.0, 0.11),
            (0.05, -0.02, 2.66, 0.42, 0.28, 0.15, 0.12),
            (0.09, -0.05, 2.98, 0.39, 0.26, 0.32, 0.12),  # bent knee break
            (0.09, -0.02, 3.30, 0.38, 0.25, 0.48, 0.10),
            (0.05, 0.00, 3.62, 0.34, 0.23, 0.72, 0.085),  # waist contrapposto
            (0.01, 0.01, 3.92, 0.35, 0.24, 0.90, 0.075),
            (-0.02, 0.02, 4.22, 0.42, 0.23, 1.05, 0.065),  # chest/shoulders
            (-0.04, 0.02, 4.44, 0.44, 0.19, 1.25, 0.045),
            (-0.05, 0.02, 4.54, 0.22, 0.14, 1.35, 0.02),
        ):
            ring = []
            for t in circle(96):
                # Deep vertical pleats on the lower hem tapering toward the shoulders.
                pleat = 1.0 + amp * (0.65 * sin(18 * t + shift) + 0.35 * cos(9 * t - shift * 0.6))
                # Forward knee prominence on relaxed leg side.
                knee = 0.06 * max(0.0, cos(t - sign * 0.45)) if 2.85 <= z <= 3.15 else 0.0
                ring.append(
                    (
                        sign * dx + pleat * w * sin(t),
                        20.47 + dz_y - (pleat * d + knee) * cos(t),
                        z + 0.018 * sin(9 * t + shift),
                    )
                )
            tunic_rows.append(ring)
        p.sheet(tunic_rows, carrara, True, True, True)

        # Heavy diagonal outer mantle (himation/toga) wrapping shoulder-to-hip with sweeping folds.
        mantle_rows = []
        for idx in range(11):
            frac = idx / 10.0
            z0 = 2.82 + 1.56 * frac
            # Diagonal roll rising from relaxed hip across chest to opposite shoulder.
            tilt = (0.34 - 0.12 * frac) * sign
            cx = sign * (0.09 - 0.13 * frac)
            rx = 0.45 - 0.05 * sin(pi * frac) + (0.05 if idx in (5, 6) else 0.0)
            ry = 0.30 + 0.04 * sin(pi * frac)
            ring = []
            for t in circle(72):
                # Only wrap heavily across front/sides and tuck seamlessly at back/shoulder.
                fold = 0.085 * sin(12 * t + frac * 4.5) * (0.6 + 0.4 * sin(pi * frac))
                diag_z = z0 + tilt * sin(t) * 0.85 + 0.025 * cos(6 * t + frac * 3.0)
                if diag_z > 4.48:
                    diag_z = 4.48
                ring.append(
                    (
                        cx + (rx + fold * 0.55) * sin(t),
                        20.47 - (ry + fold) * cos(t) - (0.045 if cos(t) > 0 and 0.42 < frac < 0.78 else 0.0),
                        diag_z,
                    )
                )
            mantle_rows.append(ring)
        p.sheet(mantle_rows, ivory, True, True, True)

        # Neck, sculpted classical oval head, brow/nose silhouette & layered wavy hair.
        hx, hy = -0.055 * sign, 20.46
        limb([(hx, hy, 4.48, 0.105), (hx * 1.15, hy - 0.01, 4.68, 0.088)], carrara, 18)
        # Head profile tilted subtly inward toward the high altar.
        yaw = -sign * 0.22
        cy, sy = cos(yaw), sin(yaw)
        head_rows = []
        for z, rx, ry, dy in (
            (4.65, 0.086, 0.095, -0.02),  # chin
            (4.71, 0.112, 0.128, -0.015),  # jaw
            (4.79, 0.126, 0.145, -0.005),  # cheeks
            (4.86, 0.130, 0.150, 0.005),  # brow
            (4.94, 0.122, 0.142, 0.012),  # forehead
            (5.01, 0.092, 0.112, 0.015),  # crown
            (5.04, 0.036, 0.045, 0.015),
        ):
            ring = []
            for t in circle(32):
                lx = rx * sin(t)
                ly = -(ry * cos(t)) + dy
                # Subtle nose bridge & brow contour facing forward.
                if cos(t) > 0.85 and 4.76 <= z <= 4.86:
                    ly -= 0.026 * (cos(t) - 0.85) / 0.15
                ring.append((hx + lx * cy + ly * sy, hy + ly * cy - lx * sy, z))
            head_rows.append(ring)
        p.sheet(head_rows, carrara, True, True, True)
        # Sculpted wavy classical hair crown / veil framing temples & nape.
        hair_rows = []
        for z, rx, ry, dy in (
            (4.73, 0.135, 0.142, 0.055),
            (4.84, 0.146, 0.156, 0.040),
            (4.95, 0.142, 0.154, 0.022),
            (5.04, 0.108, 0.122, 0.016),
            (5.08, 0.035, 0.042, 0.015),
        ):
            ring = []
            for t in circle(32):
                # Keep front face open.
                wave = 1.0 + 0.045 * sin(14 * t)
                if cos(t) > 0.45 and z < 4.94:
                    continue
                lx = rx * wave * sin(t)
                ly = -(ry * wave * cos(t)) + dy
                ring.append((hx + lx * cy + ly * sy, hy + ly * cy - lx * sy, z))
            if len(ring) >= 6:
                hair_rows.append(ring)
        if all(len(r) == len(hair_rows[0]) for r in hair_rows):
            p.sheet(hair_rows, ivory, True, False, True)
        else:
            p.lathe(ivory, [(0.146, 4.85), (0.154, 4.95), (0.126, 5.04), (0.04, 5.09)], 28, hx, hy + 0.025)

        # Graceful draped arms & hand poise (mirrored dignified variation).
        if sign == 1:
            # Right arm gently raised holding a classical scroll/blessing; left draped across chest.
            limb(
                [
                    (0.36, 20.46, 4.30, 0.13),
                    (0.49, 20.38, 4.02, 0.11),
                    (0.50, 20.21, 3.84, 0.095),
                    (0.43, 20.11, 4.08, 0.068),
                    (0.40, 20.09, 4.22, 0.052),
                ],
                ivory,
                16,
            )
            limb(
                [
                    (-0.37, 20.46, 4.28, 0.13),
                    (-0.47, 20.32, 3.92, 0.11),
                    (-0.24, 20.13, 3.88, 0.088),
                    (-0.08, 20.10, 3.94, 0.065),
                ],
                ivory,
                16,
            )
            # Subtle gilt scroll/codex in resting left hand (local coordinates, angle=0!).
            p.box(gold, -0.06, 20.08, 3.96, 0.11, 0.055, 0.24)
        else:
            # Left statue: right arm drawn across chest clutching mantle; left lowered holding palm/scroll.
            limb(
                [
                    (-0.36, 20.46, 4.30, 0.13),
                    (-0.50, 20.36, 3.98, 0.11),
                    (-0.38, 20.18, 3.80, 0.092),
                    (-0.32, 20.10, 3.60, 0.062),
                ],
                ivory,
                16,
            )
            limb(
                [
                    (0.36, 20.46, 4.28, 0.13),
                    (0.47, 20.32, 3.94, 0.11),
                    (0.24, 20.12, 3.90, 0.088),
                    (0.09, 20.09, 3.96, 0.064),
                ],
                ivory,
                16,
            )
            p.box(gold, 0.07, 20.08, 3.97, 0.11, 0.055, 0.22)
        p.emit("Figura in marmo", hall, offset=angle)


def portal():
    p = Parts()
    for s in (-1, 1):
        p.box(flatbrick, s * 10.76, 25.415, 8.747, 12.56, 8.451, 18.12)
        p.box(ivory, s * 4.67, 27.408, 6.3, 0.39, 12.516, 12.86)
        p.box(carrara, s * 3.49, 27.704, 5.499, 2.104, 0.69, 11.039)
        p.box(granite, s * 2.772, 27.876, 4.769, 0.661, 0.957, 9.53)
        for x, d, w, h, mat in (
            (2.494, 0.264, 0.094, 9.31, bronze),
            (2.609, 0.365, 0.098, 9.32, ivory),
            (2.876, 0.321, 0.198, 9.35, granite),
            (3.055, 0.495, 0.104, 9.418, ivory),
            (3.364, 0.371, 0.447, 9.17, fior),
            (3.636, 0.445, 0.094, 9.3, granite),
        ):
            p.box(mat, s * x, 28.085, h / 2, w, d, h)
        column(p, s * 4.985, 20.535, 0, 10.56, granite, False)
        # Flanking semicircular exedrae niches (ancient Augustus & Agrippa niches) open to the portico.
        x = s * 11.48
        for dx, w in ((6.568, 4.184), (15.671, 2.742)):
            p.box(flatbrick, s * dx, 31.577, 7.089, w, 4.085, 14.196)
        # Continuous horizontal travertine stringcourse tying across the portico brick wall.
        for dx, w in ((6.568, 4.24), (15.671, 2.78)):
            p.box(ivory, s * dx, 33.63, 8.76, w, 0.24, 0.30)
            p.box(carrara, s * dx, 33.67, 8.95, w, 0.32, 0.14)
        # Stepped granite/travertine floor slab extending inside each exedra niche.
        p.sheet(
            [
                [(x + 2.86 * cos(t), 33.64 - 2.86 * sin(t), 0.04) for t in (pi * j / 36 for j in range(37))],
                [(x, 33.64, 0.04) for _ in range(37)],
            ],
            granite,
            smooth=False,
        )
        # Curved marble-revetted exedra wall (normals facing -Y out into the portico!).
        nr = 2.824
        p.sheet(
            [
                [(x + nr * cos(t), 33.624 - nr * sin(t), z) for t in (pi * j / 48 for j in range(49))]
                for z in (8.755, 0.02)
            ],
            fior,
            smooth=True,
        )
        # Lower moulded dado plinth, vertical Cipollino/Pavonazzetto slabs, pilasters & frieze band.
        for rad, z0, z1, mat in (
            (2.74, 0.02, 0.42, granite),
            (2.77, 0.42, 1.24, rosso),
            (2.72, 1.24, 1.46, ivory),
            (2.77, 8.06, 8.54, rosso),
        ):
            p.sheet(
                [
                    [(x + rad * cos(t), 33.624 - rad * sin(t), z) for t in (pi * j / 48 for j in range(49))]
                    for z in (z1, z0)
                ],
                mat,
                smooth=True,
            )
        for j in range(7):
            t0 = pi * (j + 0.08) / 7
            t1 = pi * (j + 0.92) / 7
            p.sheet(
                [
                    [(x + 2.785 * cos(t), 33.624 - 2.785 * sin(t), z) for t in (t0, (t0 + t1) / 2, t1)]
                    for z in (7.94, 1.56)
                ],
                cipol if j % 2 else giallo,
                smooth=True,
            )
            if j > 0:
                ang = pi * j / 7
                # Local-centered rotated pilaster strips hugging the curved niche wall (NOT orbiting origin!).
                ca, sa = cos(ang), sin(ang)
                px_c, pr_c = x + 2.75 * ca, 33.624 - 2.75 * sa
                for zc, w_p, d_p, h_p, pmat in (
                    (4.75, 0.16, 0.22, 6.45, carrara),
                    (8.02, 0.22, 0.30, 0.20, ivory),
                ):
                    rows = [
                        [
                            (
                                px_c + i * (d_p / 2) * (-sa) + q * (w_p / 2) * ca,
                                pr_c - i * (d_p / 2) * ca + q * (w_p / 2) * (-sa),
                                zc + k * h_p / 2,
                            )
                            for i, q in ((-1, 1), (1, 1), (1, -1), (-1, -1))
                        ]
                        for k in (-1, 1)
                    ]
                    p.sheet(rows, pmat, True, True)
        # Continuous projecting moulded impost cornice wrapping the exedra at z=8.755.
        for rad, z0, z1, mat in (
            (2.72, 8.54, 8.66, carrara),
            (2.60, 8.66, 8.80, ivory),
            (2.54, 8.80, 8.92, carrara),
        ):
            p.sheet(
                [
                    [(x + rad * cos(t), 33.624 - rad * sin(t), z) for t in (pi * j / 48 for j in range(49))]
                    for z in (z1, z0)
                ],
                mat,
                smooth=False,
            )
        # Deeply coffered / ribbed marble half-dome conch (normals facing out into portico).
        conch_rows = []
        for bi in range(19):
            b = (pi / 2 - 0.002) * (1.0 - bi / 18.0)
            row = []
            for ti in range(55):
                t = pi * ti / 54.0
                # 3 concentric tiers x 9 recessed coffers framed by crisp raised ribs.
                rib_t = 0.14 if abs((t * 9 / pi) % 1.0 - 0.5) > 0.36 else 0.0
                rib_b = 0.14 if (b < 0.14 or 0.54 < b < 0.64 or 1.02 < b < 1.12 or b > 1.38) else 0.0
                recess = 0.0 if max(rib_t, rib_b) > 0 else 0.16 * cos(b * 0.4)
                rr = nr - 0.02 + recess
                row.append((x + rr * cos(t) * cos(b), 33.624 - rr * sin(t) * cos(b), 8.755 + rr * sin(b)))
            conch_rows.append(row)
        p.sheet(conch_rows, ivory, smooth=False)
        # Sculpted gilt shell boss tucked flush against the curved back of the conch + carved keystone.
        p.disk(gold, x, 30.89, 9.06, 0.42, 0.11, 0.26, 20)
        p.box(ivory, x, 33.86, 11.86, 0.44, 0.36, 0.66)
        # Moulded stepped marble archivolt framing the niche opening + outer bipedales brick ring.
        p.arch(carrara, x, 33.54, 8.755, 2.74, 2.94, 0.30, 48)
        p.arch(ivory, x, 33.58, 8.755, 2.94, 3.16, 0.34, 48)
        p.arch(carrara, x, 33.64, 8.755, 3.16, 3.28, 0.38, 48)
        for j in range(34):
            t0 = pi * (j + 0.06) / 34
            t1 = pi * (j + 0.94) / 34
            p.sheet(
                [
                    [
                        (x + rad * cos(t), yy, 8.755 + rad * sin(t))
                        for rad, yy in ((3.28, 33.60), (3.72, 33.60), (3.72, 33.80), (3.28, 33.80))
                    ]
                    for t in (t0, t1)
                ],
                burnt if j % 4 else dust,
                True,
                True,
            )
        # Framing vertical marble opening jamb pilasters flanking each exedra.
        for jx in (-2.86, 2.86):
            p.box(ivory, x + jx, 33.74, 0.36, 0.46, 0.46, 0.72)
            p.box(carrara, x + jx, 33.70, 4.55, 0.34, 0.36, 7.66)
            p.box(ivory, x + jx, 33.76, 8.58, 0.48, 0.48, 0.36)
        # Monumental empty statue plinth pedestal (ancient Augustus / Agrippa niche).
        p.box(ivory, x, 32.08, 0.20, 2.16, 1.38, 0.40)
        p.box(granite, x, 32.08, 0.50, 1.94, 1.22, 0.20)
        p.box(carrara, x, 32.08, 1.32, 1.72, 1.06, 1.44)
        p.box(rosso, x, 32.62, 1.32, 1.30, 0.05, 1.02)
        frame(p, x, 32.64, 1.32, 1.44, 1.16, 0.075, ivory, 0.07)
        p.box(ivory, x, 32.08, 2.14, 1.96, 1.26, 0.20)
        p.box(carrara, x, 32.08, 2.30, 2.10, 1.38, 0.14)
        for j in range(36):
            p.sheet(
                [
                    [
                        (x + 2.824 * cos(t), 33.625, 14.15 if k else 8.755 + 2.824 * sin(t))
                        for t in (pi * j / 36, pi * (j + 1) / 36)
                    ]
                    for k in (0, 1)
                ],
                flatbrick,
            )
        # Front marble anta pilasters with attic bases, crisp fluted shafts & tiered Corinthian caps.
        for dx in (6.96, 16.02):
            for z, w, d, h, stone in (
                (0.24, 2.12, 1.06, 0.48, ivory),
                (0.56, 1.88, 0.96, 0.20, carrara),
                (6.426, 1.506, 0.848, 11.48, fior),
                (12.22, 1.62, 0.90, 0.16, ivory),
                (12.76, 1.76, 0.95, 0.96, carrara),
                (13.48, 1.92, 1.02, 0.56, ivory),
                (13.98, 2.16, 1.10, 0.32, carrara),
            ):
                p.box(stone, dx * s, 33.608, z, w, d, h)
            # Carved stylized acanthus lobes & corner volutes on anta capital face.
            for j in range(5):
                lx = dx * s + (j - 2) * 0.30
                p.box(ivory, lx, 34.10, 12.66, 0.18, 0.12, 0.62)
                p.box(carrara, lx, 34.14, 13.06, 0.14, 0.14, 0.32)
            for sx_v in (-0.82, 0.82):
                p.disk(ivory, dx * s + sx_v, 34.14, 13.52, 0.19, 0.14, 0.19, 16)
            for j in range(7):
                p.box(ivory, dx * s + (j - 3) * 0.194, 34.038, 6.46, 0.058, 0.125, 11.315)
        # Flank brick pilasters with moulded travertine bases & caps (no blank grey slab!).
        for y in (23.31, 27.358, 32.152):
            p.box(flatbrick, 16.97 * s, y, 7.173, 0.96, 1.58, 14.946)
            p.box(ivory, 17.24 * s, y, 0.42, 0.68, 1.96, 0.84)
            p.box(carrara, 17.18 * s, y, 0.94, 0.56, 1.84, 0.22)
            p.box(ivory, 17.20 * s, y, 13.98, 0.62, 1.88, 0.46)
            # Upper flank pilasters continuing the rhythm across the middle brick tier.
            p.box(flatbrick, 17.08 * s, y, 18.80, 0.32, 1.48, 6.08)
            p.box(ivory, 17.16 * s, y, 21.56, 0.44, 1.72, 0.38)
        # Recessed blind framing panels & lacing bands on intermediate block flanks.
        for fy in (25.33, 29.75):
            p.box(burnt, 17.09 * s, fy, 18.80, 0.10, 2.38, 0.14)
            for dy in (-1.22, 1.22):
                p.box(burnt, 17.10 * s, fy + dy, 18.80, 0.12, 0.16, 4.96)
            for dz in (-2.42, 2.42):
                p.box(burnt, 17.10 * s, fy, 18.80 + dz, 0.12, 2.60, 0.16)
        for fz in (17.2, 20.1):
            p.box(burnt, 17.09 * s, 27.50, fz, 0.09, 12.18, 0.14)
        # Shorten upper attic lacing bands so they stay flush within the attic brick block.
        for fz in (24.4, 27.1):
            p.box(burnt, 16.95 * s, 27.78, fz, 0.09, 10.22, 0.14)
        # Proper brick side wall replacing the flat grey Tufo slab.
        p.box(flatbrick, 16.86 * s, 27.502, 18.80, 0.48, 12.24, 6.08)
    # Main portal barrel vault: deep coffered marble soffit, moulded imposts & framed piers.
    p.arch(ivory, 0, 21.15, 12.74, 4.475, 5.19, 12.47)
    for r in (21.43, 24.38, 27.33, 30.28, 33.25):
        p.arch(carrara, 0, r, 12.74, 4.35, 4.54, 0.42)
    # Recessed longitudinal coffers curving overhead inside the entrance barrel vault.
    for bi in range(4):
        ra = 21.92 + bi * 2.95
        rb = ra + 2.38
        for ci in range(9):
            t0 = pi * (ci + 0.10) / 9
            t1 = pi * (ci + 0.90) / 9
            p.sheet(
                [
                    [(4.52 * cos(t), rr, 12.74 + 4.52 * sin(t)) for t in (t0, t1)]
                    for rr in (ra, rb)
                ],
                cavity,
                smooth=False,
            )
            p.sheet(
                [
                    [(4.41 * cos(t), rr, 12.74 + 4.41 * sin(t)) for t in (t0, t1)]
                    for rr in (ra + 0.14, rb - 0.14)
                ],
                giallo,
                smooth=False,
            )
    # Moulded impost cornice & framed vertical marble panels on the big doorway piers.
    for s in (-1, 1):
        p.box(ivory, s * 4.48, 27.40, 12.74, 0.56, 12.56, 0.34)
        p.box(carrara, s * 4.44, 27.40, 12.50, 0.42, 12.52, 0.18)
        for ry in (24.0, 30.6):
            p.box(carrara, s * 4.46, ry, 6.20, 0.08, 4.10, 9.95)
            p.box(fior, s * 4.415, ry, 6.20, 0.06, 3.74, 9.52)
    for j in range(48):
        p.sheet(
            [
                [
                    (4.475 * cos(t), 33.626, 21.898 if k else 12.74 + 4.475 * sin(t))
                    for t in (pi * j / 48, pi * (j + 1) / 48)
                ]
                for k in (0, 1)
            ],
            flatbrick,
        )
    for side in (-1, 1):
        p.box(flatbrick, side * 10.765, 27.480, 18.025, 12.58, 12.283, 7.797)
    p.box(flatbrick, 0, 28.035, 19.592, 9.13, 11.172, 4.655)
    # Framed marble overdoor panel (sopraporta) & moulded cornice hood above bronze doors.
    p.box(ivory, 0, 27.717, 11.437, 9.018, 0.616, 3.261)
    panel(p, 0, 28.14, 11.42, 7.60, 1.92, fior, carrara)
    p.arch(burnt, 0, 27.513, 12.74, 4.08, 4.475, 0.64, 48)
    p.arch(flatbrick, 0, 27.513, 12.74, 0.022, 4.08, 0.508)
    p.box(granite, 0, 27.834, 9.61, 7.438, 1.01, 0.482)
    for z, w, h in ((9.28, 7.04, 0.165), (9.89, 7.81, 0.226), (10.119, 8.24, 0.22)):
        p.box(ivory, 0, 27.94, z, w, 1.62, h)
    for sx in (-3.25, 3.25):
        p.box(carrara, sx, 28.48, 9.62, 0.34, 0.48, 0.62)
    # Heavier moulded bronze transom grille (transenna) with rosette studs.
    frame(p, 0, 27.85, 8.46, 5.02, 1.92, 0.11, bronze_dark, 0.18)
    for j in range(19):
        p.box(bronze, (j - 9) * 0.261, 27.83, 8.43, 0.056, 0.17, 1.912)
    for j in range(6):
        p.box(bronze, 0, 27.826, 7.62 + j * 0.316, 4.94, 0.12, 0.070)
    for j in range(7):
        p.disk(gold, (j - 3) * 0.72, 27.91, 8.46, 0.05, 0.03, 0.05, 10)
    p.box(bronze_dark, 0, 27.853, 7.587, 4.98, 0.28, 0.17)
    # The higher, shallow pediment behind the tiled roof of the portico.
    p.box(flatbrick, 0, 27.78, 25.69, 33.868, 10.23, 7.78)
    # Continuous projecting upper cornice & dentils wrapping front & flanks.
    p.box(ivory, 0, 28.016, 21.937, 35.12, 12.66, 0.38)
    p.box(carrara, 0, 28.016, 22.19, 35.42, 12.92, 0.19)
    p.relief(flatbrick, [(-17.04, 22.01), (17.04, 22.01), (0, 29.54)], 32.73, 0.945)
    for s in (-1, 1):
        # Crisper stepped travertine raking cornice (geison + sima) & small modillions on upper pediment.
        for j, (mat, proj) in enumerate(((dust, 1.55), (ivory, 1.88), (carrara, 2.08))):
            z = 29.065 + j * 0.22
            p.relief(
                mat, [(0, z), (s * 17.68, z - 7.66), (s * 17.68, z - 7.42), (0, z + 0.24)], 32.52, proj
            )
        for j in range(18):
            mx = s * (0.85 + j * 0.92)
            mz = 29.18 - mx * s * (7.52 / 17.2)
            p.box(ivory, mx, 34.12, mz, 0.28, 0.42, 0.24)
        # Wrapped mid-tier travertine cornice matching the portico cornice return.
        p.box(ivory, s * 10.977, 27.49, 14.555, 13.08, 13.68, 0.72)
        p.box(dust, s * 10.977, 27.49, 15.22, 12.88, 13.42, 0.62)
        p.box(ivory, s * 10.977, 27.49, 15.69, 13.18, 13.78, 0.28)
        p.box(carrara, s * 10.977, 27.49, 15.92, 13.34, 13.94, 0.16)
    p.box(ivory, 0, 27.741, 29.62, 34.68, 11.12, 0.34)
    # Recessed weathered travertine/tufa parapet deck inside the coping rim (avoiding blown-out white top).
    p.box(ivory, 0, 27.741, 29.88, 34.92, 11.34, 0.22)
    p.box(dust, 0, 27.741, 29.96, 33.48, 9.92, 0.12)
    p.emit("Avancorpo", entry, bevel=0.014)

    for s in (-1, 1):
        p = Parts()
        # Monumental Roman bronze doors: 7.53 x 4.90 m total opening (2.45 m each leaf).
        p.box(bronze_dark, -s * 1.225, 0, 3.765, 2.45, 0.183, 7.53)
        for face in (-1, 1):
            # Stepped classical stiles/rails framing 2 tall panels + middle frieze panel.
            for z, ph in ((1.72, 2.86), (3.76, 0.56), (5.80, 2.86)):
                p.box(bronze_dark, -s * 1.225, face * 0.088, z, 2.02, 0.04, ph)
                for inset, mat, thick in ((0, bronze, 0.11), (0.125, gold, 0.085), (0.19, bronze, 0.105)):
                    frame(
                        p,
                        -s * 1.225,
                        face * (0.105 + inset * 0.14),
                        z,
                        2.18 - 2 * inset,
                        ph + 0.18 - 2 * inset,
                        0.036 if mat == gold else 0.122,
                        mat,
                        thick,
                    )
            # Sculpted 3D hemispherical bronze bosses (borchie) lining stiles & cross rails.
            for j in range(11):
                for bx in (0.145, 2.305):
                    p.disk(bronze, -s * bx, face * 0.095, 0.289 + 0.685 * j, 0.078, face * 0.135, 0.078, 16)
            for j in range(5):
                for bz in (0.19, 3.38, 4.14, 7.33):
                    p.disk(bronze, -s * (0.45 + 0.39 * j), face * 0.095, bz, 0.072, face * 0.125, 0.072, 14)
            # Lion-rosette ring pull.
            p.disk(gold, -s * 1.97, face * 0.098, 3.76, 0.145, face * 0.13, 0.145, 20)
            p.disk(bronze, -s * 1.97, face * 0.125, 3.76, 0.092, face * 0.09, 0.092, 16)
        ob = p.emit("Battente", entry, bevel=0.012)
        ob.location = (s * 2.45, -27.799, 0)
        ob.rotation_euler.z = -s * radians(67)


def portico():
    """Pronao, in metres above the threshold, entrance on the negative Y side."""
    import random
    import bpy
    from mathutils import Vector
    from math import sin, cos, pi, tau, sqrt

    rng = random.Random(202)
    collection = bpy.data.collections.new("Pronao | 庙前柱廊")
    bpy.context.scene.collection.children.link(collection)
    materials = []

    def stone(name, tint, depth=0.68, crystal=False, metal=0.0, rough=0.64):
        # World coordinates keep the weathering unique on each monolith.
        m = bpy.data.materials.new("Pronao · " + name)
        m.diffuse_color = (*tint, 1)
        m.use_nodes = True
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        shader = nodes.get("Principled BSDF")
        shader.inputs["Roughness"].default_value = rough
        shader.inputs["Metallic"].default_value = metal
        geo = nodes.new("ShaderNodeNewGeometry")
        geo.location = (-1240, 30)

        def grain(scale, y, detail):
            tex = nodes.new("ShaderNodeTexNoise")
            tex.location = (-1010, y)
            link(geo.outputs["Position"], tex.inputs["Vector"])
            tex.inputs["Scale"].default_value = scale
            tex.inputs["Detail"].default_value = detail
            tex.inputs["Roughness"].default_value = 0.67
            return tex.outputs["Fac"]

        depth *= 0.57 if crystal else 0.78
        broad = grain(0.79 if crystal else 1.36, 460, 6)
        fine = grain(66 if crystal else 35, 50, 3)
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-740, 475)
        ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
        for j, (f, scale) in enumerate(
            [(0.25, 1 - depth), (0.43, 1 - depth * 0.31), (0.58, 1 + depth * 0.21), (0.69, 1 + depth * 0.50)]
        ):
            e = ramp.color_ramp.elements.new(f) if j else ramp.color_ramp.elements[0]
            e.position = f
            e.color = (*[min(1, x * scale) for x in tint], 1.0)
        link(broad, ramp.inputs[0])
        mineral = nodes.new("ShaderNodeMapRange")
        mineral.location = (-740, 120)
        for i, v in enumerate((0.36, 0.65, 0.36 if crystal else 0.76, 1.64 if crystal else 1.24), start=1):
            mineral.inputs[i].default_value = v
        link(fine, mineral.inputs[0])
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.location = (-395, 415)
        mix.inputs[0].default_value = 1.0
        link(ramp.outputs[0], mix.inputs[1])
        link(mineral.outputs[0], mix.inputs[2])
        if crystal:
            # Fine crystalline quartz/feldspar/biotite Voronoi speckle for authentic Egyptian granite.
            vor = nodes.new("ShaderNodeTexVoronoi")
            vor.location = (-1010, -200)
            vor.inputs["Scale"].default_value = 92.0
            link(geo.outputs["Position"], vor.inputs["Vector"])
            fleck = nodes.new("ShaderNodeMapRange")
            fleck.location = (-740, -200)
            fleck.inputs[1].default_value, fleck.inputs[2].default_value = 0.14, 0.86
            fleck.inputs[3].default_value, fleck.inputs[4].default_value = 0.56, 1.52
            link(vor.outputs["Color"], fleck.inputs[0])
            fmix = nodes.new("ShaderNodeMixRGB")
            fmix.location = (-265, 340)
            fmix.blend_type = "MULTIPLY"
            fmix.inputs[0].default_value = 0.65
            link(mix.outputs[0], fmix.inputs[1])
            link(fleck.outputs[0], fmix.inputs[2])
            mix = fmix
            shader.inputs["Coat Weight"].default_value = 0.16
            shader.inputs["Coat Roughness"].default_value = 0.24
            sep = nodes.new("ShaderNodeSeparateXYZ")
            sep.location = (-990, -450)
            link(geo.outputs["Position"], sep.inputs[0])
            wash = nodes.new("ShaderNodeMath")
            wash.operation = "MULTIPLY_ADD"
            wash.location = (-720, -415)
            link(broad, wash.inputs[0])
            wash.inputs[1].default_value = 2.25
            link(sep.outputs["Z"], wash.inputs[2])
            veil = nodes.new("ShaderNodeMapRange")
            veil.location = (-465, -415)
            link(wash.outputs[0], veil.inputs[0])
            for i, v in enumerate((1.96, 3.12, 0.52, 1.0), 1):
                veil.inputs[i].default_value = v
            darken = nodes.new("ShaderNodeMixRGB")
            darken.location = (-110, 410)
            darken.blend_type = "MULTIPLY"
            darken.inputs[0].default_value = 1.0
            link(mix.outputs[0], darken.inputs[1])
            link(veil.outputs[0], darken.inputs[2])
            mix = darken
        link(mix.outputs[0], shader.inputs["Base Color"])
        bump = nodes.new("ShaderNodeBump")
        bump.location = (-225, 85)
        bump.inputs["Distance"].default_value = 0.005
        bump.inputs["Strength"].default_value = 0.34 if crystal else 0.30
        link(fine, bump.inputs["Height"])
        link(bump.outputs["Normal"], shader.inputs["Normal"])
        materials.append(m)
        return len(materials) - 1

    grey = stone("Granito grigio", (0.285, 0.262, 0.248), 0.78, True, rough=0.42)
    rose = stone("Granito rosa", (0.395, 0.215, 0.165), 0.84, True, rough=0.43)
    ivory = stone("Marmo · listello", (0.65, 0.548, 0.426))
    cream = stone("Marmo · fregio", (0.575, 0.468, 0.352), 0.84)
    ochre = stone("Marmo · patina", (0.42, 0.325, 0.238), 0.84)
    shade = stone("Incavo", (0.175, 0.122, 0.082))
    holes = stone("Fori", (0.055, 0.036, 0.025))
    dark = stone("Bronzo brunito", (0.085, 0.068, 0.044), metal=0.74, rough=0.42)
    timber = stone("Legno", (0.113, 0.055, 0.029))
    terra = [
        stone("Coppi " + str(i), c, rough=0.76)
        for i, c in enumerate(
            (
                (0.415, 0.175, 0.072),
                (0.245, 0.095, 0.042),
                (0.355, 0.138, 0.056),
                (0.465, 0.232, 0.098),
                (0.198, 0.080, 0.038),
            )
        )
    ]
    paving = stone("Pavimento", (0.416, 0.366, 0.309), rough=0.39)
    porphyry = stone("Intarsio", (0.181, 0.157, 0.154), rough=0.4)

    class Mesh:
        def __init__(self):
            self.v, self.f, self.ids, self.smooth = [], [], [], []

        def verts(self, pts):
            start = len(self.v)
            self.v.extend(tuple(p) for p in pts)
            return list(range(start, len(self.v)))

        def face(self, ids, mat, smooth=False):
            self.f.append(ids)
            self.ids.append(mat)
            self.smooth.append(smooth)

        def join(self, a, b, mat, smooth=False, wrap=True):
            for i in range(len(a) if wrap else len(a) - 1):
                j = (i + 1) % len(a)
                self.face((a[i], a[j], b[j], b[i]), mat, smooth)

        def bar(self, a, b, w, h, mat):
            axis = (Vector(b) - Vector(a)).normalized()
            u = axis.cross(Vector((0, 0, 1)) if abs(axis.z) < 0.98 else Vector((0, 1, 0)))
            u.normalize()
            v = axis.cross(u)
            corners = [u * (i * w / 2) + v * (j * h / 2) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            start, end = [self.verts(Vector(p) + c for c in corners) for p in (a, b)]
            self.join(start, end, mat)
            self.face(start[::-1], mat)
            self.face(end, mat)

        def box(self, x, y, z, dx, dy, dz, mat):
            self.bar((x - dx / 2, y, z), (x + dx / 2, y, z), dy, dz, mat)

        def panel(self, xz, y, thick, mat):
            # Counterclockwise outline, viewed from the piazza.
            a, b = [self.verts((x, d, z) for x, z in xz) for d in (y, y + thick)]
            self.face(a, mat)
            self.face(b[::-1], mat)
            self.join(b, a, mat)

        def sweep(self, pts, radii, mat, sides=8):
            pts = list(map(Vector, pts))
            if isinstance(radii, (float, int)):
                radii = [radii] * len(pts)
            prev = []
            for i, (p, r) in enumerate(zip(pts, radii)):
                axis = (pts[min(i + 1, len(pts) - 1)] - pts[max(0, i - 1)]).normalized()
                if i == 0:
                    u = axis.orthogonal().normalized()
                u = (u - axis.dot(u) * axis).normalized()
                v = axis.cross(u)
                ring = self.verts(
                    p + r * (u * cos(tau * j / sides) + v * sin(tau * j / sides)) for j in range(sides)
                )
                if i:
                    self.join(prev, ring, mat, True)
                else:
                    self.face(ring[::-1], mat)
                prev = ring
            self.face(prev, mat)

        def lathe(self, profile, mat, n=96):
            prev = []
            for i, (z, r) in enumerate(profile):
                ring = self.verts((r * cos(tau * j / n), r * sin(tau * j / n), z) for j in range(n))
                if i:
                    self.join(prev, ring, mat, True)
                else:
                    self.face(ring[::-1], mat)
                prev = ring
            self.face(prev, mat)

        def emit(self, name, bevel=0.0):
            data = bpy.data.meshes.new(name)
            data.from_pydata(self.v, [], self.f)
            used = sorted(set(self.ids))
            for ix in used:
                data.materials.append(materials[ix])
            data.polygons.foreach_set("material_index", [used.index(i) for i in self.ids])
            data.polygons.foreach_set("use_smooth", self.smooth)
            data.update()
            obj = bpy.data.objects.new(name, data)
            collection.objects.link(obj)
            if bevel:
                mod = obj.modifiers.new("Spigolo", "BEVEL")
                mod.width, mod.segments = bevel, 2
                mod.limit_method = "ANGLE"
                mod.harden_normals = True
            return obj

    # Smooth, slightly bowed shafts, tapering to about 87.6% of the lower
    # diameter. A linked mesh suffices for each of the sixteen columns.
    base = Mesh()
    base.box(0, 0, 0.115, 2.04, 2.04, 0.230, ochre)
    base.box(0, 0, 0.223, 2.015, 2.015, 0.035, cream)
    base.lathe(
        [
            (0.239, 0.955),
            (0.247, 0.992),
            (0.267, 1.002),
            (0.286, 1.002),
            (0.306, 0.987),
            (0.324, 0.959),
            (0.335, 0.934),
            (0.34, 0.932),
            (0.351, 0.931),
            (0.356, 0.941),
            (0.367, 0.941),
            (0.373, 0.896),
            (0.395, 0.871),
            (0.422, 0.861),
            (0.443, 0.866),
            (0.452, 0.889),
            (0.462, 0.893),
            (0.471, 0.883),
            (0.481, 0.881),
            (0.495, 0.892),
            (0.501, 0.883),
            (0.51, 0.869),
            (0.525, 0.848),
            (0.550, 0.844),
            (0.56, 0.852),
            (0.57, 0.878),
            (0.58, 0.885),
            (0.595, 0.886),
            (0.602, 0.872),
            (0.612, 0.886),
            (0.626, 0.901),
            (0.642, 0.906),
            (0.664, 0.905),
            (0.686, 0.891),
            (0.697, 0.869),
            (0.705, 0.822),
            (0.714, 0.803),
        ],
        ivory,
    )
    shaft = Mesh()
    shaft.lathe(
        [
            (0.71, 0.806),
            (0.726, 0.808),
            (0.74, 0.806),
            (0.751, 0.787),
            (0.763, 0.761),
            (0.802, 0.749),
            (0.88, 0.74),
        ]
        + [(0.88 + 11.35 * i / 36, 0.74 - 0.092 * (i / 36) ** 1.85) for i in range(1, 37)]
        + [
            (12.26, 0.651),
            (12.294, 0.658),
            (12.313, 0.679),
            (12.329, 0.69),
            (12.348, 0.69),
            (12.358, 0.672),
            (12.37, 0.689),
            (12.395, 0.697),
            (12.416, 0.683),
            (12.43, 0.662),
        ],
        grey,
        128,
    )
    cap = Mesh()
    cap.lathe(
        [
            (12.427, 0.639),
            (12.459, 0.673),
            (12.49, 0.679),
            (12.52, 0.666),
            (12.535, 0.643),
            (12.76, 0.643),
            (13.18, 0.661),
            (13.49, 0.686),
            (13.725, 0.753),
            (13.81, 0.799),
            (13.827, 0.836),
            (13.856, 0.84),
            (13.881, 0.824),
            (13.916, 0.801),
        ],
        ochre,
    )

    # Two staggered wreaths of acanthus with serrated blades, turned tips,
    # pleated cross sections and ribs following the curvature of the leaf.
    def acanthus(angle, z, height, radius, reach, width):
        out = Vector((cos(angle), sin(angle), 0))
        across = Vector((-sin(angle), cos(angle), 0))
        up = Vector((0, 0, 1))

        def blade(t, s):
            lobe = (0.84 + 0.16 * cos(8 * pi * t)) * (1 - 0.13 * cos(24 * pi * t))
            w = width * (0.32 + 0.56 * sin(pi * t) ** 0.82) * lobe * (1 - 0.72 * t**8)
            d = radius + reach * (0.43 * t + 0.57 * t**4)
            d += 0.027 * cos(3 * pi * s) * sin(pi * t) - 0.045 * s * s
            level = z + height * (t - 0.295 * t**7 + 0.113 * abs(s) * sin(pi * t))
            return out * d + across * (s * w) + up * level

        prev = []
        for i in range(33):
            pts = [blade(i / 32, j / 7) for j in range(-7, 8)]
            row = cap.verts(pts + [p - out * 0.031 for p in reversed(pts)])
            if i:
                cap.join(prev, row, cream, True)
            else:
                cap.face(row[::-1], cream)
            prev = row
        cap.face(prev, cream)
        # The blade fans into a projecting cluster of downward lobes.
        for j in (-2, -1, 0, 1, 2):
            curl = []
            for i in range(10):
                q = i / 9
                p = blade(0.60 + q * 0.394, j * 0.329)
                p += out * (0.029 * sin(q * pi) + 0.048 * q**2 * (1 - 0.064 * j * j))
                p += across * (0.033 * j * q**3) - up * (0.039 * q**2 * (1 - 0.14 * j * j))
                curl.append(p)
            cap.sweep(
                curl,
                [0.017, 0.029, 0.031, 0.035, 0.037, 0.036, 0.031, 0.026, 0.021, 0.009],
                cream if j % 2 else ivory,
            )
        spine = [blade(i / 16, 0) + out * 0.006 for i in range(17)]
        cap.sweep(spine, [0.021 + 0.014 * sin(i * pi / 16) - 0.010 * i / 16 for i in range(17)], ivory)
        for side in (-1, 1):
            for k in range(1, 4):
                mid = k * 0.206
                cap.sweep(
                    [blade(mid - 0.10 + 0.20 * j / 6, side * 0.79 * j / 6) + out * 0.008 for j in range(7)],
                    [0.017 - 0.002 * j for j in range(7)],
                    ivory,
                    6,
                )

    for i in range(8):
        acanthus(i * pi / 4, 12.48, 0.768, 0.618, 0.258, 0.216)
        acanthus(i * pi / 4 + pi / 8, 12.498, 1.238, 0.618, 0.397, 0.226)

    for i in range(4):
        a = i * pi / 2
        n = Vector((cos(a), sin(a), 0))
        u = Vector((-sin(a), cos(a), 0))
        for sign in (-1, 1):
            # Corner volutes and smaller opposing helices on each face.
            for large in (True, False):
                ox, oy, oz = (0.971, 0.777, 13.746) if large else (0.775, 0.151, 13.724)
                size = 0.143 if large else 0.102
                path = [
                    n * (0.57 + (0.353 if large else 0.175) * t**2)
                    + u * sign * (0.302 + (0.321 if large else -0.059) * t**2)
                    + Vector((0, 0, 13.052 + 0.618 * t**0.79))
                    for t in (0, 0.2, 0.4, 0.6, 0.8, 0.95)
                ]
                for j in (-1, 0, 1):
                    vein = []
                    for k, t in enumerate((0, 0.2, 0.4, 0.6, 0.8, 0.95)):
                        vein.append(path[k] + u * sign * j * (0.024 + 0.061 * t) - Vector((0, 0, 0.069 * t)))
                    cap.sweep(vein, [0.03, 0.036, 0.042, 0.045, 0.039, 0.012], ivory)
                for j in range(35):
                    t = j / 34
                    theta = (1.11 if large else -0.11) * pi + (-1 if large else 1) * t * 2.47 * pi
                    r = size * (1 - 0.85 * t)
                    path.append(
                        n * (ox + 0.035 * t)
                        + u * (sign * (oy + r * cos(theta)))
                        + Vector((0, 0, oz + r * sin(theta)))
                    )
                cap.sweep(
                    path,
                    [(0.057 if large else 0.045) * (1 - 0.66 * j / (len(path) - 1)) for j in range(len(path))],
                    cream,
                    10,
                )
                cap.sweep(
                    [
                        p + n * (0.045 if large else 0.03) * (1 - 0.66 * j / (len(path) - 1))
                        for j, p in enumerate(path)
                    ],
                    0.013,
                    ivory,
                    6,
                )
        centre = n * 0.855 + Vector((0, 0, 13.973))
        for j in range(8):
            ray = u * cos(j * pi / 4) + Vector((0, 0, sin(j * pi / 4)))
            cap.sweep(
                [centre + ray * 0.02, centre + ray * 0.081 + n * 0.05, centre + ray * 0.142],
                [0.021, 0.038, 0.013],
                ivory,
            )
        cap.sweep([centre, centre + n * 0.076, centre + n * 0.094], [0.062, 0.058, 0.011], cream, 12)

    # Concave abacus sides meet in short diagonal corner facets.
    last = []
    for j, (z, r) in enumerate(
        [
            (13.883, 1.0),
            (13.905, 1.037),
            (13.932, 1.036),
            (13.946, 1.012),
            (14.039, 1.049),
            (14.057, 1.08),
            (14.08, 1.092),
            (14.113, 1.088),
            (14.14, 1.099),
        ]
    ):
        outline = []
        for i in range(4):
            for k in range(-12, 13):
                t = k / 12
                x, y = r * (0.787 + 0.213 * t * t), r * 0.881 * t
                a = i * pi / 2
                outline.append((x * cos(a) - y * sin(a), x * sin(a) + y * cos(a), z))
        ring = cap.verts(outline)
        if j:
            cap.join(last, ring, ivory, True)
        else:
            cap.face(ring[::-1], ivory)
        last = ring
    cap.face(last, ivory)

    templates = [base.emit("Basi attiche", 0.009), shaft.emit("Fusti"), cap.emit("Capitelli")]
    front = (-16.02, -11.48, -6.96, -2.445, 2.445, 6.96, 11.48, 16.02)
    inner = (-16.02, -6.96, 6.96, 16.02)
    stations = [(x, -47.23) for x in front] + [(x, y) for y in (-42.66, -38.15) for x in inner]
    for j, (x, y) in enumerate(stations):
        for k, template in enumerate(templates):
            obj = template.copy() if j else template
            if j:
                collection.objects.link(obj)
            obj.location = (x, y, 0)
            if k == 1 and j >= 8:
                obj.material_slots[0].link = "OBJECT"
                obj.material_slots[0].material = materials[rose]

    # Three fasciae below the inscription and a projecting cornice. Interior
    # beams receive the same lower mouldings but carry open masonry arcades.
    ent = Mesh()
    fascia = [
        (14.14, 0.624, ochre),
        (14.185, 0.638, ivory),
        (14.22, 0.598, cream),
        (14.405, 0.616, ivory),
        (14.444, 0.646, ochre),
        (14.472, 0.64, cream),
        (14.665, 0.662, ivory),
        (14.69, 0.688, ochre),
        (14.718, 0.676, cream),
        (14.963, 0.714, ivory),
        (15.003, 0.753, cream),
        (15.046, 0.797, ivory),
        (15.102, 0.762, ochre),
    ]
    corona = [
        (15.13, 0.74, cream),
        (16.19, 0.789, ochre),
        (16.231, 0.83, ivory),
        (16.302, 0.866, cream),
        (16.337, 0.901, ivory),
        (16.389, 0.89, ochre),
        (16.535, 1.039, cream),
        (16.588, 1.094, ivory),
        (16.664, 1.05, shade),
        (16.771, 1.058, ochre),
        (17.148, 1.335, cream),
        (17.208, 1.396, ivory),
        (17.267, 1.415, ochre),
        (17.302, 1.453, cream),
        (17.402, 1.48, ivory),
    ]
    end_y = -33.50
    layers = fascia + corona + [(17.48, 0, 0)]
    for idx, (z, w, m) in enumerate(layers[:-1]):
        dz = layers[idx + 1][0] - z
        # Mortar joints are staggered by course. The lettering sits on
        # the 1.06 m high band between z=15.13 and 16.19.
        bounds = [-16.02 - w, *front[1:-1], 16.02 + w]
        for a, b in zip(bounds, bounds[1:]):
            ent.box((a + b) / 2, -47.23, z + dz / 2, b - a - 0.009, 2 * w, dz, m)
        for x in inner if z < 15.13 else (-16.02, 16.02):
            y0 = -47.23 + w
            ent.box(x, (y0 + end_y) / 2, z + dz / 2, 2 * w, end_y - y0, dz, m)
    for a, b in zip(front, front[1:]):
        for y in (-47.61, -46.85):
            ent.box((a + b) / 2, y, 14.117, b - a - 1.44, 0.062, 0.054, ivory)
        for x in (a + 0.76, b - 0.76):
            ent.box(x, -47.23, 14.117, 0.064, 0.776, 0.054, ivory)
    for x in inner:
        for y in (-44.945, -40.405, -35.885):
            for dx in (-0.38, 0.38):
                ent.box(x + dx, y, 14.117, 0.062, 3.09, 0.054, ivory)
            for dy in (-1.52, 1.52):
                ent.box(x, y + dy, 14.117, 0.776, 0.064, 0.054, ivory)
    ent.emit("Fasce e cornicione", 0.007)

    ornament = Mesh()
    # Corbels, dentils and their narrow edge fillets wrap around both flanks.
    for k in (0, -1, 1):

        def course(dist, projection, z, length, depth, height, m):
            if k:
                ornament.box(k * (16.02 + projection), dist, z, depth, length, height, m)
            else:
                ornament.box(dist, -47.23 - projection, z, length, depth, height, m)

        count = 17 if k else 43
        lo, hi = (-47.76, -33.60) if k else (-17.19, 17.19)
        for j in range(count):
            d = lo + (hi - lo) * (j + 0.5) / count
            course(d, 1.208, 16.948, 0.375, 0.466, 0.303, cream)
            course(d, 1.244, 16.805, 0.401, 0.404, 0.069, ochre)
            course(d, 1.228, 17.11, 0.466, 0.495, 0.08, ivory)
            course(d, 1.413, 16.929, 0.269, 0.089, 0.135, ochre)
            for offset in (-0.146, 0.146):
                course(d + offset, 1.428, 16.942, 0.034, 0.081, 0.207, ivory)
        for j in range(count * 4):
            d = lo + (hi - lo) * (j + 0.5) / (4 * count)
            course(d, 0.96, 16.464, 0.124, 0.196, 0.169, cream)
    ornament.emit("Dentelli e modiglioni", 0.009)

    gable = Mesh()
    slope = 0.413
    gable.panel([(-16.468, 17.405), (16.468, 17.405), (0, 24.206)], -47.875, 1.337, ochre)
    # Block courses and the small, now empty fixings across the tympanum.
    for i in range(7):
        za = 17.475 + i * 0.942
        zb = za + 0.933
        lim = (24.206 - za) / slope
        cut = (24.206 - zb) / slope
        steps = (
            [-cut]
            + [
                j * 3.10 + (1.55 if i % 2 else 0)
                for j in range(-6, 7)
                if abs(j * 3.10 + (1.55 if i % 2 else 0)) < cut - 0.45
            ]
            + [cut]
        )
        for idx, (a, b) in enumerate(zip(steps, steps[1:])):
            x0 = -lim if not idx else a
            x1 = lim if idx == len(steps) - 2 else b
            gable.panel(
                [(x0 + 0.006, za), (x1 - 0.006, za), (b - 0.006, zb), (a + 0.006, zb)],
                -47.976,
                0.112,
                rng.choice((cream, cream, cream, ivory)),
            )
    # Documented Hadrianic eagle-within-oak-wreath anchor-hole pattern (Wilson Jones /
    # De Fine Licht reconstruction) replacing random speckle across the tympanum.
    def add_hole(hx, hz, r=0.054):
        r *= 1.22
        if abs(hx) > 15.2 or hz < 17.56 or hz > 23.82 - slope * abs(hx):
            return
        gable.panel(
            [(hx + r * cos(tau * k / 8), hz + r * 1.06 * sin(tau * k / 8)) for k in range(8)],
            -47.982,
            0.011,
            holes,
        )

    wcx, wcz = 0.0, 20.42
    # Central oak wreath (corona civica): paired mounting holes around a ~3.8 m diameter ring.
    for j in range(28):
        ang = j * tau / 28.0
        for rr in (1.78, 2.02):
            jx = rr * cos(ang) + rng.uniform(-0.04, 0.04)
            jz = wcz + rr * sin(ang) + rng.uniform(-0.04, 0.04)
            if j % 2 == 0 or rr > 1.9:
                add_hole(jx, jz, rng.uniform(0.036, 0.052))
    # Flowing ribbon ties (taeniae) sweeping downward & outward beneath the wreath.
    for s in (-1, 1):
        for t in (0.0, 0.2, 0.42, 0.65, 0.88):
            add_hole(s * (0.45 + 2.35 * t), 18.58 - 0.68 * t + 0.16 * sin(t * pi), 0.042)
            add_hole(s * (0.58 + 2.30 * t), 18.38 - 0.62 * t + 0.12 * sin(t * pi), 0.036)
        # Outstretched eagle wings emerging behind the wreath.
        for t in (0.0, 0.18, 0.36, 0.55, 0.74, 0.92, 1.08):
            add_hole(s * (1.85 + 3.85 * t), 20.68 + 0.92 * t - 0.45 * t * t, 0.046)
            add_hole(s * (1.98 + 3.45 * t), 20.12 + 0.45 * t - 0.52 * t * t, 0.038)
            add_hole(s * (1.82 + 2.85 * t), 19.55 - 0.12 * t - 0.22 * t * t, 0.035)
    # Central eagle body, head & clutching talon anchor holes inside the wreath.
    for hx, hz, hr in (
        (0.0, 21.36, 0.048),
        (-0.18, 21.08, 0.040),
        (0.18, 21.08, 0.040),
        (0.0, 20.62, 0.055),
        (-0.42, 20.38, 0.044),
        (0.42, 20.38, 0.044),
        (-0.34, 19.72, 0.042),
        (0.34, 19.72, 0.042),
        (0.0, 19.34, 0.046),
        (-0.62, 19.22, 0.036),
        (0.62, 19.22, 0.036),
    ):
        add_hole(hx, hz, hr)
    # Subtle symmetrical ashlar clamping mortises along horizontal block seams.
    for i in range(1, 6):
        za = 17.475 + i * 0.942
        lim = (23.70 - za) / slope
        for s in (-1, 1):
            for xf in (0.35, 0.68):
                hx = s * lim * xf
                if abs(hx) > 6.4:
                    add_hole(hx, za + 0.02, 0.031)
    gable.emit("Timpano · conci e tracce di fissaggio")

    rake = Mesh()
    # Intersect each rake with the central vertical plane. The projecting
    # geison therefore has a mitred joint rather than overlapping tip blocks.
    for sign in (-1, 1):

        def ribbon(d, h, nose, back, material):
            w1 = min(17.51, (7.41 - d) / slope)
            w2 = min(17.51, (7.41 - d - h) / slope)
            outline = [
                (0, 24.86 - d - h),
                (sign * w2, 24.86 - d - h - w2 * slope),
                (sign * w1, 24.86 - d - w1 * slope),
                (0, 24.86 - d),
            ]
            rake.panel(outline[::sign], nose, back - nose, material)

        for d, h, y, material in [
            (0, 0.102, -48.713, ivory),
            (0.102, 0.073, -48.678, cream),
            (0.175, 0.134, -48.637, ivory),
            (0.309, 0.083, -48.578, ochre),
            (0.392, 0.062, -48.56, cream),
            (0.454, 0.348, -48.167, ochre),
            (0.802, 0.083, -48.269, ivory),
            (0.885, 0.048, -48.212, cream),
            (0.933, 0.151, -48.063, ochre),
            (1.084, 0.093, -48.132, ivory),
            (1.177, 0.062, -48.089, cream),
            (1.239, 0.056, -48.051, ochre),
            (1.295, 0.080, -48.019, ivory),
        ]:
            ribbon(d, h, y, -46.6, material)
        for j in range(22):
            x = 0.328 + 0.735 * j
            z = 24.236 - slope * x
            for dz, w, depth, h, m in [
                (0, 0.365, 0.412, 0.31, cream),
                (0.145, 0.43, 0.485, 0.063, ivory),
                (-0.122, 0.388, 0.404, 0.046, ochre),
            ]:
                rake.bar(
                    (sign * (x - w / 2), -48.308, z + dz + slope * w / 2),
                    (sign * (x + w / 2), -48.308, z + dz - slope * w / 2),
                    depth,
                    h,
                    m,
                )
        for j in range(87):
            x = 0.133 + 0.172 * j
            z = 23.85 - slope * x
            rake.bar(
                (sign * (x - 0.051), -48.119, z + 0.021),
                (sign * (x + 0.051), -48.119, z - 0.021),
                0.158,
                0.151,
                cream,
            )
    rake.emit("Frontone · geison", 0.007)

    # Outline the Agrippa capitals directly in local units. Thin crossbars,
    # triangular apices and flared serifs are geometry, independent of fonts.
    letters = Mesh()
    widths = dict(
        A=1,
        B=0.78,
        C=0.95,
        D=0.98,
        E=0.73,
        F=0.722,
        G=1,
        H=0.94,
        I=0.34,
        L=0.73,
        M=1.19,
        N=0.96,
        O=1.005,
        P=0.78,
        R=0.877,
        S=0.68,
        T=0.91,
        V=0.985,
        X=0.88,
    )
    widths["·"] = 0.144

    def inscribe(line, length, height, z, y, material):
        spacing = 0.103
        step = length / (sum(widths[c] for c in line) + spacing * (len(line) - 1))
        x0 = -length / 2
        for c in line:
            w = widths[c]

            def outline(points):
                pts = [(x0 + x * step, z + t * height) for x, t in points]
                if sum(x * b - a * t for (x, t), (a, b) in zip(pts, pts[1:] + pts[:1])) < 0:
                    pts.reverse()
                letters.panel(pts, y - 0.018 * height, 0.03 * height, material)

            def serif(x, t, width=0.32):
                s = 0.058 if t < 0.5 else -0.058
                outline(
                    [
                        (x - width / 2, t),
                        (x + width / 2, t),
                        (x + width / 2, t + s * 0.37),
                        (x + 0.063, t + s),
                        (x - 0.063, t + s),
                        (x - width / 2, t + s * 0.37),
                    ]
                )

            def stroke(a, b, thick=0.12):
                dx, dy = b[0] - a[0], b[1] - a[1]
                k = thick / (2 * sqrt(dx * dx + dy * dy))
                outline([(x - dy * k * j, t + dx * k * j) for (x, t), j in ((a, 1), (b, 1), (b, -1), (a, -1))])

            def stem(x, thick=0.126):
                stroke((x, 0), (x, 1), thick)
                serif(x, 0)
                serif(x, 1)

            def circle(x, t, rx, ry, cut):
                angles = [cut + (tau - 2 * cut) * i / 40 for i in range(41)]
                outline(
                    [
                        (x + (rx + j * 0.059) * cos(a), t + (ry + j * 0.032) * sin(a))
                        for j in (1, -1)
                        for a in angles[::j]
                    ]
                )

            def arm(t, xend):
                stroke((0.15, t), (xend, t), 0.061)
                s = -0.15 if t > 0.75 else 0.15
                outline([(xend - 0.078, t), (xend, t - 0.027), (xend + 0.012, t + s), (xend - 0.012, t + s)])

            if c == "·":
                outline([(0, 0.54), (w / 2, 0.468), (w, 0.54), (w / 2, 0.612)])
            if c == "A":
                stroke((0.102, 0.014), (0.52, 1.02), 0.068)
                stroke((0.49, 0.985), (0.905, 0.020), 0.128)
                stroke((0.229, 0.355), (0.719, 0.355), 0.061)
                serif(0.116, 0, 0.25)
                serif(0.862, 0, 0.271)
            if c == "V":
                stroke((0.104, 0.98), (0.525, 0.016), 0.132)
                stroke((0.483, -0.01), (0.918, 0.988), 0.069)
                serif(0.131, 1, 0.26)
                serif(0.88, 1, 0.241)
            if c in "CGO":
                circle(0.517, 0.5, 0.423, 0.476, 0 if c == "O" else 0.736)
                if c != "O":
                    outline([(0.725, 0.915), (0.89, 0.988), (0.895, 0.726), (0.86, 0.727)])
                if c == "G":
                    stroke((0.845, 0.118), (0.845, 0.431), 0.125)
                    serif(0.845, 0.431, 0.281)
            if c in "IPRLEFBDHN":
                stem(0.158)
            if c in "BPRD":
                for bottom, top in (
                    [(0, 1)] if c == "D" else [(0, 0.49), (0.49, 1)] if c == "B" else [(0.463, 1)]
                ):
                    centre = (top + bottom) / 2
                    radius = (top - bottom) / 2
                    angles = [-pi / 2 + pi * i / 24 for i in range(25)]
                    outline(
                        [(0.158, bottom)]
                        + [
                            (0.365 + (0.542 if c == "D" else 0.345) * cos(a), centre + radius * sin(a))
                            for a in angles
                        ]
                        + [(0.158, top), (0.158, top - 0.06)]
                        + [
                            (
                                0.365 + (0.415 if c == "D" else 0.219) * cos(a),
                                centre + (radius - 0.06) * sin(a),
                            )
                            for a in reversed(angles)
                        ]
                        + [(0.158, bottom + 0.06)]
                    )
                if c == "R":
                    outline(
                        [
                            (0.313, 0.49),
                            (0.45, 0.494),
                            (0.771, 0.062),
                            (0.881, 0.005),
                            (0.713, -0.004),
                            (0.646, 0.043),
                        ]
                    )
            if c in "EF":
                arm(0.971, w - 0.053)
                stroke((0.16, 0.53), (w - 0.134, 0.53), 0.064)
                stroke((w - 0.14, 0.42), (w - 0.14, 0.64), 0.043)
            if c in "EL":
                arm(0.032, w - 0.022)
            if c == "T":
                stem(w / 2)
                stroke((0.041, 0.965), (w - 0.041, 0.965), 0.07)
                for x, s in ((0.038, 1), (w - 0.038, -1)):
                    outline([(x, 1), (x + s * 0.13, 1), (x, 0.813), (x - 0.024 * s, 0.813)])
            if c == "M":
                stroke((0.144, 0.01), (0.176, 1), 0.066)
                stroke((0.176, 0.978), (0.594, 0.046), 0.132)
                stroke((0.546, 0.015), (w - 0.165, 0.989), 0.063)
                stroke((w - 0.178, 0.986), (w - 0.14, 0.01), 0.13)
                for x in (0.145, w - 0.145):
                    serif(x, 0, 0.29)
            if c == "S":
                # A continuous tapered spine through both lobes.
                path = [
                    (0.575, 0.776),
                    (0.516, 0.901),
                    (0.398, 0.977),
                    (0.246, 0.958),
                    (0.142, 0.878),
                    (0.122, 0.782),
                    (0.168, 0.677),
                    (0.291, 0.586),
                    (0.422, 0.508),
                    (0.544, 0.416),
                    (0.596, 0.289),
                    (0.578, 0.164),
                    (0.489, 0.062),
                    (0.35, 0.024),
                    (0.206, 0.043),
                    (0.099, 0.14),
                    (0.07, 0.23),
                ]
                for i, (p, q) in enumerate(zip(path, path[1:])):
                    stroke(p, q, 0.067 + 0.068 * sin(pi * i / 15) ** 2)
                outline([(0.485, 0.90), (0.586, 0.992), (0.603, 0.784), (0.564, 0.76)])
            if c in "HN":
                stem(w - 0.15, 0.067 if c == "N" else 0.125)
                if c == "N":
                    stroke((0.145, 0.97), (0.807, 0.015))
                else:
                    stroke((0.138, 0.51), (0.835, 0.51), 0.062)
            if c == "X":
                stroke((0.079, 0.99), (0.81, 0.015), 0.125)
                stroke((0.07, 0.015), (0.811, 0.99), 0.062)
            x0 += step * (w + spacing)

    inscribe("M·AGRIPPA·L·F·COS·TERTIVM·FECIT", 21.13, 0.772, 15.26, -47.97, dark)
    # A reading of the damaged restoration text (CIL VI 896), with
    # normalized word separators. It is much fainter than the dedication.
    inscribe(
        "IMP·CAES·L·SEPTIMIVS·SEVERVS·PIVS·PERTINAX·AVG·ARABICVS·ADIABENICVS·"
        "PARTHICVS·MAXIMVS·PONTIF·MAX·TRIB·POTEST·X·IMP·XI·COS·III·P·P·PROCOS·ET",
        27.39,
        0.156,
        14.756,
        -47.906,
        shade,
    )
    inscribe(
        "IMP·CAES·M·AVRELIVS·ANTONINVS·PIVS·FELIX·AVG·TRIB·POTESTAT·V·COS·"
        "PROCOS·PANTHEVM·VETVSTATE·CORRVPTVM·CVM·OMNI·CVLTV·RESTITVERVNT",
        27.24,
        0.151,
        14.491,
        -47.870,
        shade,
    )
    letters.emit("M·AGRIPPA · dediche")

    # Longitudinal arcades support the exposed roof. Both springing faces
    # and intrados are built explicitly so the side aisles remain open.
    arcade = Mesh()
    for x in (-6.96, 6.96):
        for y1, y2 in zip((-47.23, -42.66, -38.15), (-42.66, -38.15, -33.52)):
            centre, r = (y1 + y2) / 2, 1.655
            prev = []
            py, pz = centre - r, 15.852
            for j in range(25):
                t = j * pi / 24
                y = centre - r * cos(t)
                z = 15.852 + r * sin(t)
                pts = [(x - 0.513, y, z), (x + 0.513, y, z), (x + 0.513, y, 20.71), (x - 0.513, y, 20.71)]
                ring = arcade.verts(pts[::-1])
                if j:
                    arcade.join(prev, ring, ochre, False)
                else:
                    arcade.face(ring[::-1], ochre)
                prev = ring
                if j:
                    for side in (-1, 1):
                        arcade.bar(
                            (x + 0.519 * side, py, pz + 0.088),
                            (x + 0.519 * side, y, z + 0.088),
                            0.065,
                            0.196,
                            cream,
                        )
                py, pz = y, z
            arcade.face(prev, ochre)
        for y, dy in [(-46.89, 0.606), (-42.66, 1.26), (-38.15, 1.26), (-33.875, 0.706)]:
            arcade.box(x, y, 17.92, 1.037, dy, 5.597, ochre)
            arcade.box(x, y, 15.784, 1.19, dy + 0.16, 0.161, ivory)
    arcade.emit("Arcate longitudinali")

    frame = Mesh()
    pitch = 0.413

    def roof_z(x):
        return 24.594 - pitch * abs(x)

    for sign in (-1, 1):
        # Deck, transverse rafters and longitudinal purlins.
        frame.bar(
            (0, -40.143, 24.516), (sign * 17.435, -40.143, roof_z(17.435) - 0.078), 13.286, 0.14, terra[0]
        )
        for j in range(30):
            y = -46.64 + j * 0.444
            frame.bar((0, y, 24.359), (sign * 16.74, y, roof_z(16.74) - 0.235), 0.104, 0.182, timber)
        for j in range(11):
            x = sign * (0.603 + j * 1.56)
            frame.box(x, -40.118, roof_z(x) - 0.456, 0.204, 13.23, 0.255, timber)
        # Trusses on the two main lines of columns, with supporting braces.
        for y in (-46.61, -42.66, -38.15, -33.74):
            frame.bar((0, y, 23.83), (sign * 6.96, y, 20.957), 0.382, 0.402, timber)
            frame.bar((sign * 6.96, y, 20.957), (sign * 16.08, y, 17.194), 0.362, 0.401, timber)
            frame.bar((sign * 6.90, y, 20.803), (sign * 16.02, y, 17.048), 0.25, 0.218, timber)
            frame.bar((sign * 1.30, y, 20.815), (sign * 4.45, y, 21.96), 0.24, 0.218, timber)
            frame.box(sign * 6.96, y, 20.766, 0.93, 0.492, 0.328, timber)
    for y in (-46.61, -42.66, -38.15, -33.74):
        frame.box(0, y, 20.684, 14.716, 0.421, 0.373, timber)
        frame.box(0, y, 22.23, 0.376, 0.376, 3.405, timber)
        for x in (-1.81, 0, 1.81):
            frame.box(x, y, 20.694, 0.11, 0.461, 0.442, dark)
    frame.emit("Capriate, arcarecci e travetti", 0.009)

    # Real 3D Roman terracotta tegulae (with upturned side flanges & overlap step lip)
    # beneath bold tapered half-round imbrices cover ridge tiles + marble eaves sima & antefixes.
    tiles = Mesh()
    courses, runs = 36, 38
    stride, width = 17.52 / courses, 13.14 / runs
    for sign in (-1, 1):
        for i in range(courses):
            a, b = i * stride, (i + 1) * stride
            step = 0.028  # authentic tile course lap shadow
            for j in range(runs):
                y = -46.67 + width * j
                tm = rng.choice(terra)
                # Pan tile sloped slightly steeper so each course overlaps the lower course cleanly.
                za = roof_z(a) + 0.024 + step
                zb = roof_z(b) + 0.012
                tiles.bar((sign * a, y + width / 2, za), (sign * b, y + width / 2, zb), width - 0.010, 0.048, tm)
                # Upturned side flanges along both edges of each tegula pan.
                for fy in (y + 0.026, y + width - 0.026):
                    tiles.bar((sign * a, fy, za + 0.036), (sign * b, fy, zb + 0.036), 0.038, 0.068, tm)
                # Bold tapered half-round imbrex cover tile bridging the seam.
                rings = []
                for pos, r, zbase in ((a, 0.095, za + 0.022), (b + 0.032, 0.122, zb + 0.020)):
                    angles = [k * pi / 8 for k in range(9)]
                    curve = [
                        (y + rad * cos(t), zbase + rad * sin(t))
                        for rad, order in ((r, angles), (r - 0.024, angles[::-1]))
                        for t in order
                    ]
                    rings.append(tiles.verts((sign * pos, v, z) for v, z in curve[::sign]))
                cm = rng.choice(terra)
                tiles.join(rings[0], rings[1], cm, True)
                tiles.face(rings[0][::-1], cm)
                tiles.face(rings[1], cm)
        # Crisp marble sima eaves gutter cornice + lion-head spouts + terracotta antefixes.
        eave_x = sign * 17.56
        eave_z = roof_z(17.56)
        tiles.box(eave_x, -40.10, eave_z + 0.02, 0.24, 13.38, 0.24, ivory)
        tiles.box(sign * 17.66, -40.10, eave_z + 0.12, 0.14, 13.42, 0.10, cream)
        for j in range(runs):
            ay = -46.67 + width * j
            tiles.box(sign * 17.46, ay, eave_z + 0.21, 0.09, 0.19, 0.24, ivory)
            if j % 3 == 1:
                tiles.box(sign * 17.74, ay, eave_z + 0.04, 0.14, 0.12, 0.12, ochre)
    # Prominent overlapping sculpted ridge tiles (colmo) along the apex.
    for j in range(28):
        y = -46.74 + 13.28 * j / 28
        tiles.sweep([(0, y, 24.75), (0, y + 0.495, 24.75)], [0.185, 0.228], rng.choice((ivory, cream)), 16)
    tiles.emit("Coppi, tegole e colmo")

    # Paving flush with the vestibule and a shallow rise from the piazza.
    plinth = Mesh()
    plinth.box(0, -38.125, -0.213, 34.12, 20.25, 0.307, ochre)
    for i in range(16):
        x = (i - 7.5) * 2.15
        plinth.box(x, -48.495, -0.265, 2.142, 0.528, 0.17, cream)
    plinth.emit("Gradino", 0.012)
    floor = Mesh()
    gridx = (-17.06, *front, 17.06)
    gridy = (-48.25, -47.23, -42.66, -38.15, -33.62, -29.12, -28.0)
    for i, (x0, x1) in enumerate(zip(gridx, gridx[1:])):
        for j, (y0, y1) in enumerate(zip(gridy, gridy[1:])):
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            if min(x1 - x0, y1 - y0) < 2:
                floor.box(x, y, -0.03, x1 - x0 - 0.006, y1 - y0 - 0.006, 0.062, paving)
                continue
            hx, hy = (x1 - x0) / 2 - 0.003, (y1 - y0) / 2 - 0.003
            for s in (-1, 1):
                floor.box(x + s * (hx + 1.581) / 2, y, -0.03, hx - 1.581, 2 * hy, 0.06, paving)
                floor.box(x, y + s * (hy + 1.581) / 2, -0.03, 3.159, hy - 1.581, 0.06, paving)
            if i == 4:
                loops = []
                for circle in (True, False):
                    pts = []
                    for k in range(72):
                        c, s = cos(k * tau / 72), sin(k * tau / 72)
                        r = 1.541 if circle else 1.58 / max(abs(c), abs(s))
                        pts.append((x + c * r, y + s * r, 0))
                    loops.append(floor.verts(pts))
                floor.face(loops[0], porphyry)
                floor.join(loops[1], loops[0], paving)
            else:
                floor.box(x, y, -0.03, 3.156, 3.156, 0.06, porphyry)
    floor.emit("Intarsi del pronao")


def photography():
    p = Parts()
    # Gradually fade the neutral foreground into a continuous studio horizon.
    # Stepped travertine perimeter podium apron + procedural Roman sampietrini cobblestones
    # gently fading outward into the calm neutral studio horizon.
    paving = finish("Basalto · fondale", (0.148, 0.152, 0.162), 0.72, scale=2.6, variation=0.14)
    nodes, link = paving.node_tree.nodes, paving.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    pos = nodes.new("ShaderNodeNewGeometry")
    radius = nodes.new("ShaderNodeVectorMath")
    radius.operation = "LENGTH"
    link(pos.outputs["Position"], radius.inputs[0])
    # Procedural Roman sampietrini cobblestone grid near the monument.
    cobble_brick = nodes.new("ShaderNodeTexBrick")
    cobble_brick.offset = 0.5
    cobble_brick.inputs["Scale"].default_value = 2.1
    cobble_brick.inputs["Brick Width"].default_value = 0.52
    cobble_brick.inputs["Row Height"].default_value = 0.52
    cobble_brick.inputs["Mortar Size"].default_value = 0.055
    cobble_brick.inputs["Mortar Smooth"].default_value = 0.30
    cobble_brick.inputs["Color1"].default_value = (0.165, 0.170, 0.182, 1)
    cobble_brick.inputs["Color2"].default_value = (0.098, 0.102, 0.114, 1)
    cobble_brick.inputs["Mortar"].default_value = (0.052, 0.055, 0.064, 1)
    link(pos.outputs["Position"], cobble_brick.inputs["Vector"])
    near_fade = nodes.new("ShaderNodeMapRange")
    link(radius.outputs["Value"], near_fade.inputs[0])
    near_fade.inputs[1].default_value, near_fade.inputs[2].default_value = 28, 86
    near_fade.interpolation_type = "SMOOTHERSTEP"
    cobble_mix = nodes.new("ShaderNodeMixRGB")
    link(near_fade.outputs[0], cobble_mix.inputs[0])
    link(cobble_brick.outputs["Color"], cobble_mix.inputs[1])
    link(bs.inputs["Base Color"].links[0].from_socket, cobble_mix.inputs[2])
    fade = nodes.new("ShaderNodeMapRange")
    link(radius.outputs["Value"], fade.inputs[0])
    fade.inputs[1].default_value, fade.inputs[2].default_value = 50, 178
    fade.interpolation_type = "SMOOTHERSTEP"
    mix = nodes.new("ShaderNodeMixRGB")
    link(fade.outputs[0], mix.inputs[0])
    link(cobble_mix.outputs[0], mix.inputs[1])
    mix.inputs[2].default_value = (0.265, 0.334, 0.436, 1)
    link(mix.outputs[0], bs.inputs["Base Color"])
    cbump = nodes.new("ShaderNodeBump")
    cbump.inputs["Strength"].default_value = 0.24
    cbump.inputs["Distance"].default_value = 0.015
    link(cobble_brick.outputs["Fac"], cbump.inputs["Height"])
    cbump.invert = True
    link(cbump.outputs[0], bs.inputs["Normal"])
    for i, n in enumerate([pos, radius, cobble_brick, near_fade, cobble_mix, fade, mix, cbump]):
        n.location = (-1300 + 185 * i, 740)
    p.box(paving, 0, 0, -0.456, 3200, 3200, 0.20)
    # Two-step weathered travertine perimeter podium apron hugging the portico and rotunda base.
    p.lathe(dust, [(E + 0.30, -0.356), (E + 2.05, -0.356), (E + 2.05, -0.275), (E + 0.30, -0.275)], 256, smooth=False)
    p.lathe(ivory, [(E + 0.30, -0.275), (E + 1.15, -0.275), (E + 1.15, -0.205), (E + 0.30, -0.205)], 256, smooth=False)
    p.box(dust, 0, 39.2, -0.315, 38.4, 24.4, 0.085)
    p.box(ivory, 0, 38.9, -0.245, 36.4, 22.0, 0.075)
    p.emit("Piazza · studio", studio)
    world = scene.world = bpy.data.worlds.new("Roma")
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    sky = nodes.get("Background")
    sky.inputs["Strength"].default_value = 0.77
    tex = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    tex.location, split.location, ramp.location = (-930, 270), (-740, 270), (-530, 270)
    link(tex.outputs["Generated"], split.inputs[0])
    link(split.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].color = (0.862, 0.942, 1.062, 1)
    ramp.color_ramp.elements[1].color = (1.82, 2.6, 4.4, 1)
    ramp.color_ramp.elements.new(0.42).color = (0.22, 0.44, 0.84, 1)
    link(ramp.outputs[0], sky.inputs[0])

    def lamp(name, loc, aim, power, color, size, sun=False):
        data = bpy.data.lights.new(name, "SUN" if sun else "AREA")
        data.energy, data.color = power, color
        if sun:
            data.angle = radians(size)
        else:
            data.shape, data.size = "DISK", size
        ob = bpy.data.objects.new(name, data)
        studio.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        if not sun:
            ob.visible_glossy = False

    lamp("Sole", (-18, -30, 63), (0, 0, 14), 6.15, (1, 0.83, 0.638), 1.12, True)
    lamp("Riflesso piazza", (22, -64, 15), (0, -32, 8), 8500, (1, 0.879, 0.704), 27)
    lamp("Cielo", (-3, 37, 52), (0, 4, 22), 11600, (0.75, 0.819, 1), 22)
    lamp("Luce zenitale", (0, 0, 40), (0, 0, 0), 3570, (0.891, 0.936, 1), 8)
    lamp("Rimbalzo pavimento", (10, 8, 3), (0, 1, 34), 1540, (1, 0.823, 0.656), 18)
    lamp("Porta", (-3, -18, 6), (0, 18, 9), 1290, (1, 0.878, 0.759), 11)
    lamp("Ambone", (0, 15, 12), (0, 23, 6), 440, (1, 0.681, 0.364), 6)
    for i, a in enumerate(circle(8)):
        if i % 4:
            lamp(
                "Cappella",
                (21.72 * sin(a), -21.72 * cos(a), 9.42),
                (24 * sin(a), -24 * cos(a), 4),
                117,
                (1, 0.686, 0.358),
                3,
            )

    def camera(name, loc, aim, lens):
        data = bpy.data.cameras.new(name)
        ob = bpy.data.objects.new(name, data)
        studio.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        data.lens, data.sensor_fit, data.clip_end = lens, "HORIZONTAL", 1900
        return ob

    main = camera("Rotonda", (-79, -116, 39), (0, -12.1, 16.54), 46.25)
    camera("Interno", (0, -17.4, 2.19), (0, 11.87, 18.97), 15.64)
    camera("Oculo", (0, 0, 1.7), (0, 0, 43.3), 14.52)
    camera("Abside", (-4, -10.2, 2.16), (0, 19.4, 8.74), 25)
    camera("Pronao", (4.96, -89, 5.84), (0, -46, 12.26), 34)
    camera("Dedica", (-13.8, -66.8, 8.6), (-1.1, -47.42, 14.04), 29)
    camera("Portale", (1.61, -45, 1.83), (0, -32, 7.02), 19.3)
    camera("Calotta", (-73, -80, 84), (0, -13, 14), 43)
    scene.camera = main
    configure_preview(scene, main, (0, -7, 17), distance=88, strength=1.16, rotation=1.04)
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 4
    scene.cycles.use_denoising = True
    scene.cycles.samples = 12 if "--preview" in sys.argv else 64
    scene.cycles.adaptive_threshold = 0.027
    scene.render.resolution_x, scene.render.resolution_y = (
        (1320, 990) if "--preview" in sys.argv else (2800, 2100)
    )


def build():
    cupola()
    drum()
    pavement()
    lower_order()
    aedicules()
    votive_pair()
    apse()
    attic()
    portal()
    portico()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
