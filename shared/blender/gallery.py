"""兵器馆的陈列表面、程序材质与摄影。坐标以画面构图为准。"""

import sys
from math import cos, pi, sin, sqrt
from pathlib import Path
from random import Random

import bpy
from mathutils import Matrix, Vector

from .exhibit import configure_preview, save_exhibit, studio_lighting
from .relief import Relief, bez

TAU = 2 * pi


def series(n):
    return [i / n for i in range(n + 1)]


def rgb(hex_color):
    def linear(c):
        v = int(c, 16) / 255
        return ((v + .055) / 1.055) ** 2.4 if v > .04045 else v / 12.92
    return tuple(linear(hex_color[j:j + 2]) for j in (0, 2, 4)) + (1,)


def finish(name, low, high, metallic, roughness, *, scale=9, detail_scale=None, grain=None,
           detail_spread=.088, bump=.10, coat=0, silk=0, translucence=0,
           texture_density=1, watered=False):
    """Layer fine, non-directional detail on polished surfaces. Reserve grain for cloth."""
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = rgb(high)
    if bpy.app.version < (5, 0, 0) or mat.node_tree is None:
        mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    nodes.clear()

    def node(kind, x, y):
        n = nodes.new('ShaderNode' + kind)
        n.location = (x, y)
        return n

    output = node('OutputMaterial', 640, 300)
    bsdf = node('BsdfPrincipled', 280, 300)
    link(bsdf.outputs[0], output.inputs[0])
    for key, value in [('Metallic', metallic), ('Coat Weight', coat),
                       ('Coat Roughness', .20), ('Sheen Weight', silk),
                       ('Subsurface Weight', translucence), ('Subsurface Scale', .04)]:
        bsdf.inputs[key].default_value = value
    coord = node('TexCoord', -1280, 300).outputs['Object']

    def noise(vector, size, y, depth, warp=0):
        n = node('TexNoise', -880, y)
        link(vector, n.inputs['Vector'])
        n.inputs['Scale'].default_value = size * texture_density
        n.inputs['Detail'].default_value = depth
        n.inputs['Roughness'].default_value = .62
        n.inputs['Distortion'].default_value = warp
        return n.outputs['Fac']

    cloud = noise(coord, scale, 620, 5)
    if detail_scale is not None:
        # Broad colour, irregular wisps and microscopic relief have different
        # footprints. A shared, stretched noise field leaves long parallel streaks.
        wisps = noise(coord, detail_scale, 180, 3.5, warp=.48)
        tint = node('MixRGB', -510, 440)
        tint.inputs[0].default_value = .32
        link(cloud, tint.inputs[1])
        link(wisps, tint.inputs[2])
        cloud = tint.outputs[0]
        if watered:
            # Contours of a drifting field suggest folded steel without a
            # repeating wave or grooves in the reflection.
            bands = node('Math', -540, 950)
            bands.operation = 'MULTIPLY'
            bands.inputs[1].default_value = 9
            link(cloud, bands.inputs[0])
            fold = node('Math', -330, 950)
            fold.operation = 'PINGPONG'
            fold.inputs[1].default_value = 1
            link(bands.outputs[0], fold.inputs[0])
            layers = node('MixRGB', -115, 890)
            layers.inputs[0].default_value = .23
            link(cloud, layers.inputs[1])
            link(fold.outputs[0], layers.inputs[2])
            cloud = layers.outputs[0]
        reflection = noise(coord, 114, -250, 2, warp=.21)
        grain_noise = noise(coord, 226, -680, 1.5)
        spread, distance = detail_spread, .00125
    else:
        mapping = coord
        if grain is not None:
            stretch = node('VectorMath', -1090, -140)
            stretch.operation = 'MULTIPLY'
            stretch.inputs[1].default_value = grain
            link(coord, stretch.inputs[0])
            mapping = stretch.outputs[0]
        reflection = grain_noise = noise(mapping, 135, -100, 2)
        spread, distance = .115, .003

    ramp = node('ValToRGB', -230, 350)
    for stop, value, color in zip(ramp.color_ramp.elements, (.28, .72), (low, high)):
        stop.position, stop.color = value, rgb(color)
    link(cloud, ramp.inputs[0])
    link(ramp.outputs[0], bsdf.inputs['Base Color'])
    gloss = node('MapRange', -200, -60)
    gloss.inputs['To Min'].default_value = roughness - spread
    gloss.inputs['To Max'].default_value = roughness + spread
    link(reflection, gloss.inputs['Value'])
    link(gloss.outputs[0], bsdf.inputs['Roughness'])
    surface = node('Bump', 0, -430)
    surface.inputs['Strength'].default_value = bump
    surface.inputs['Distance'].default_value = distance / texture_density
    link(grain_noise, surface.inputs['Height'])
    link(surface.outputs[0], bsdf.inputs['Normal'])
    return mat


def polished_steel(name, low, high, roughness, *, aged=False, watered=False):
    """Fine, independent colour, reflection and relief on metre-scale exhibits."""
    return finish(name, low, high, .955 if aged else .985, roughness,
                  texture_density=7.5, scale=5 if watered else 8, detail_scale=35,
                  detail_spread=.044 if aged else .026, bump=.038 if aged else .022,
                  coat=.04 if aged else .08, watered=watered)


def begin(title, note):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = title + ' · 复原版'
    scene['exhibit_title'] = title
    scene['visual_variant'] = '复原版'
    scene['source_note'] = note
    scene.unit_settings.system = 'NONE'


def group(name):
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def mesh(col, name, vertices, faces, material, *, smooth=True, bevel=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    data.update()
    data.materials.append(material)
    ob = bpy.data.objects.new(name, data)
    col.objects.link(ob)
    if smooth:
        data.polygons.foreach_set('use_smooth', [True] * len(data.polygons))
    if bevel:
        mod = ob.modifiers.new('柔光边', 'BEVEL')
        mod.width, mod.segments = bevel, 4
        mod.harden_normals = True
        ob.modifiers.new('平面高光', 'WEIGHTED_NORMAL')
    return ob


def relief(col, name, mat):
    return Relief(lambda n, v, f: mesh(col, n, v, f, mat), restored=True, name=name)


def lines(col, name, paths, width, mat, *, closed=False, quality=2):
    """Group many strokes of the same finish into a single editable curve."""
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth, curve.bevel_resolution = width, quality
    curve.use_fill_caps = True
    curve.materials.append(mat)
    for path in paths:
        path = list(path)
        spline = curve.splines.new('POLY')
        spline.points.add(len(path) - 1)
        for p, point in zip(spline.points, path):
            p.co = (*point[:3], 1)
            if len(point) == 4:
                p.radius = point[3]
        spline.use_cyclic_u = closed
    ob = bpy.data.objects.new(name, curve)
    col.objects.link(ob)
    return ob


def plate(col, name, points, z, height, mat, bevel=.015):
    """Low ornamental plaque with its front at z."""
    n = len(points)
    pts = [(x, y, v) for v in (z - height, z) for x, y in points]
    faces = [tuple(reversed(range(n))), tuple(range(n, n * 2))]
    faces += [(j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n)]
    ob = mesh(col, name, pts, faces, mat, smooth=False, bevel=bevel)
    if ob.data.polygons[1].normal.z < 0:
        ob.data.flip_normals()
    return ob


def signed(v, power):
    return abs(v) ** power * (-1 if v < 0 else 1)


def profile(col, name, rows, mat, *, power=1, axis=lambda x: 0, z=0, sides=64):
    """Sweep rounded display forms along a drawn centre line."""
    verts, faces = [], []
    for i, row in enumerate(rows):
        x, a, *rest = row
        b = rest[0] if rest else a
        for j in range(sides):
            t = TAU * j / sides
            verts.append((x, axis(x) + a * signed(cos(t), power), z + b * signed(sin(t), power)))
            if i:
                p = (i - 1) * sides + j
                q = (i - 1) * sides + (j + 1) % sides
                faces.append((p, q, q + sides, p + sides))
    end = len(verts)
    faces.extend([tuple(reversed(range(sides))), tuple(range(end - sides, end))])
    ob = mesh(col, name, verts, faces, mat)
    for poly in ob.data.polygons[-2:]:
        poly.use_smooth = False
    return ob


def band(col, name, x, span, a, b, mat, **options):
    rounding = min(span * .25, a * .13, b * .15)
    rows = [(x + sign * (span / 2 - rounding * (1 - sin(t))),
             a - rounding * (1 - cos(t)), b - rounding * (1 - cos(t)))
            for sign in (-1, 1)
            for t in ([(4 - i) * pi / 8 for i in range(5)] if sign < 0
                      else [i * pi / 8 for i in range(5)])]
    return profile(col, name, rows, mat, **options)


def bead(col, name, center, radii, mat, sides=32):
    x, y, z = center
    a, b, c = radii
    rows = [(x - a * cos(t), b * sin(t), c * sin(t))
            for t in (.001 + (pi - .002) * u for u in series(20))]
    return profile(col, name, rows, mat, axis=lambda _: y, z=z, sides=sides)


def radial_plate(profile, segments, point):
    """Sweep a disc profile between two shared centres, without collapsed quads."""
    verts = [point(0, *profile[0])]
    for row in profile[1:-1]:
        verts.extend(point(TAU * i / segments, *row) for i in range(segments))
    end = len(verts)
    verts.append(point(0, *profile[-1]))
    faces = []
    for i in range(segments):
        j = (i + 1) % segments
        faces.append((0, 1 + j, 1 + i))
        for base in range(1, end - segments, segments):
            a, b = base + i, base + j
            faces.append((a, b, b + segments, a + segments))
        faces.append((end - segments + i, end - segments + j, end))
    return verts, faces


def tapered_faces(rows, sides):
    """Connect consecutive rings and close the last one at a shared tip vertex."""
    faces = [tuple(range(sides))]
    for i in range(rows - 1):
        for j in range(sides):
            p = i * sides + j
            q = i * sides + (j + 1) % sides
            faces.append((p, p + sides, q + sides, q))
    tip = rows * sides
    start = tip - sides
    faces.extend((start + j, tip, start + (j + 1) % sides) for j in range(sides))
    return faces


def panel(col, name, drawing, bands, *, gloss=.075, single_edged=False):
    """Sweep one closed display surface and return its front relief mapper."""
    # The outer colour band fades to a thin highlight. Sabres keep a rounded
    # spine on the positive side, swords mirror the bevel on both sides.
    def margin(a):
        return .030 if single_edged and a > 0 else .004

    def height(a, s):
        shoulder = -bands[0][1] if a < 0 else bands[-1][0]
        if single_edged and a > 0:
            shoulder = 1
        h = 1 - .56 * min(abs(a), shoulder)
        if abs(a) > shoulder:
            fade = (abs(a) - shoulder) / (1 - shoulder)
            h += (.015 - h) * fade
        return gloss * .80 * (h + .025 * sin(pi * s))

    # Keep the front, narrow rim and reverse face on the same closed mesh.
    steps = 6
    front, slots = [], []
    for index, (lo, hi, _) in enumerate(bands):
        for s in series(steps)[:-1]:
            a = lo + (hi - lo) * s
            front.append((a * (1 - margin(a)), height(a, s)))
            slots.append(index)
    front.append((1 - margin(1), height(1, 1)))

    def rim(side):
        return [(side * (1 - margin(side) * (1 - sin(pi*s))),
                 side * height(side, 0) * cos(pi*s)) for s in series(steps)[1:-1]]

    section = front + rim(1) + [(a, -h) for a, h in reversed(front)] + rim(-1)
    materials = slots + [slots[-1]] * steps + slots[::-1] + [0] * steps

    full_width = drawing(0)[2]

    def frame(t):
        x, y, width = drawing(t)
        r = min(1, width / full_width)
        return x, y, width, r

    # Sample more densely near the curved end. All bands meet at one vertex.
    rows = 220
    verts = []
    for u in series(rows)[:-1]:
        x, y, w, scale = frame(1 - (1 - u)**1.5)
        verts.extend((x, y + a*w, scale*h) for a, h in section)
    x, y, _ = drawing(1)
    verts.append((x, y, 0))
    faces = tapered_faces(rows, len(section))
    ob = mesh(col, name, verts, faces, bands[0][2])
    for _, _, mat in bands[1:]:
        ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index', [0] + materials * rows)
    ob.data.polygons[0].use_smooth = False

    def surface(t, a, lift):
        x, y, w, scale = frame(t)
        lo, hi, _ = next(band for band in bands if band[0] <= a <= band[1])
        return x, y + a * (1 - margin(a)) * w, scale * height(a, (a-lo)/(hi-lo)) + lift

    return surface


def tassel(col, anchor, end, silk, accent, gilt, *, length=1.25, width=.112):
    """A loop falls onto the cloth and fans into individual silk filaments."""
    rng = Random(101)
    x, y, z = anchor
    ex, ey, ez = end
    cords = []
    for k in (-1, 1):
        path = bez((x, y), (x - .60 + k * .10, y - .21), (ex - .40, ey + k * .21), (ex, ey), 70)
        for j in range(3):
            cord = []
            for (u, v), t in zip(path, series(69)):
                a = TAU * (j / 3 + t * 18)
                h = z + (ez - z) * t * t * (3 - 2 * t)
                cord.append((u, v + .012 * cos(a), h + .012 * sin(a)))
            cords.append(cord)
    lines(col, '绦 · 三股合丝', cords, .015, silk)
    bead(col, '绦 · 结', end, (.104, width * .90, width * .86), silk)
    for dx, r, mat in ((.062, .073, gilt), (.11, .068, accent), (.158, .070, gilt)):
        band(col, '绦 · 束珠', ex + dx, .047, r, r, mat, axis=lambda _: ey, z=ez)
    strands = [[], []]
    for j in range(156):
        a = TAU * rng.random()
        f = sqrt(rng.random())
        offset = rng.uniform(-.08, .05)
        curl = rng.uniform(-.028, .028)
        path = []
        for t in series(30):
            r = width * (.41 + (1 - (1 - t) ** 5) * .56 + .27 * t) * f
            path.append((ex + .155 + (length + offset) * t,
                         ey + r * cos(a) - .044 * sin(1.5 * pi * t) + curl * t,
                         ez + r * sin(a) * .52 - .026 * t, 1 - .50 * t**4))
        strands[j % 11 == 0].append(path)
    for paths, mat in zip(strands, (silk, accent)):
        lines(col, '绦 · 流苏', paths, .0105, mat, quality=1)


def photograph(script, *, detail, tilt=.24, eye=(-.38, -.34, 1),
               cloth=('0c1017', '292f38'), floor=-.372, ratio=.48):
    scene = bpy.context.scene
    folder = Path(script).resolve().parent
    project = folder.parents[2]
    out = project / 'output' / folder.relative_to(project)
    out.mkdir(parents=True, exist_ok=True)
    preview = '--preview' in sys.argv
    close = '--detail' in sys.argv
    stem = folder.name + '-复原版' + ('-局部' if close else '')

    # Project the actual display bounds before adding the set.
    bpy.context.view_layer.update()
    normal = Vector(eye).normalized()
    v = normal.cross(Vector((1, 0, 0))).normalized()
    u = v.cross(normal)
    right, up = u * cos(tilt) - v * sin(tilt), u * sin(tilt) + v * cos(tilt)
    rotation = Matrix([right, up, normal])
    points = [rotation @ (o.matrix_world @ Vector(p)) for o in scene.objects
              for p in o.bound_box]
    low, high = (Vector([fn(coords) for coords in zip(*points)]) for fn in (min, max))
    center = rotation.transposed() @ ((low + high) * .5)
    size = max((high - low).x * 1.105, (high - low).y * 1.16 / ratio)
    cam_data = bpy.data.cameras.new('展品相机')
    camera = bpy.data.objects.new('展品相机', cam_data)
    scene.collection.objects.link(camera)
    camera.location = center + normal * 18
    camera.rotation_euler = rotation.transposed().to_euler()
    cam_data.type, cam_data.ortho_scale = 'ORTHO', size
    scene.camera = camera

    # Three soft sources and two strip reflections on the polished surfaces.
    studio_lighting(scene, camera, center, power=4.4)
    for node in scene.world.node_tree.nodes:
        if node.type == 'BACKGROUND':
            node.inputs['Strength'].default_value = .52
    for name, position, strength, width, height, color, roll in (
        ('长窗 · 暖', (1, 4, 4.6), 340, 7, 1.3, (1, .83, .59), -.22),
        ('天光 · 冷', (5, -.28, 4), 165, 1, 5.8, (.73, .85, 1), .48),
    ):
        light = bpy.data.lights.new(name, 'AREA')
        light.energy, light.shape = strength, 'RECTANGLE'
        light.size, light.size_y, light.color = width, height, color
        ob = bpy.data.objects.new(name, light)
        scene.collection.objects.link(ob)
        ob.location = position
        ob.rotation_euler = (ob.location - center).to_track_quat('Z', 'Y').to_euler()
        ob.rotation_euler.rotate_axis('Z', roll)

    textile = finish('展台 · 绒面', *cloth, 0, .88, scale=1.4, bump=.25)
    base = mesh(group('摄影 · 仅渲染'), '衬底', [(x, y, floor) for x, y in
                [(-30, -30), (30, -30), (30, 30), (-30, 30)]], [(0, 1, 2, 3)], textile)
    base.hide_set(True)
    configure_preview(scene, camera, center, distance=size * 1.03, strength=1.18, rotation=.22)
    if close:
        target, cam_data.ortho_scale = detail
        camera.location = Vector(target) + normal * 18
        ratio = .61

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 14 if preview else 112
    scene.cycles.max_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1920 if preview else 3840
    scene.render.resolution_y = round(scene.render.resolution_x * ratio)
    save_exhibit(scene, out / stem, build_only='--build-only' in sys.argv)
