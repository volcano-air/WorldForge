"""春秋 · 莲鹤方壶 / 河南博物院藏件。程序造型及推想材质，非实物扫描。"""

import sys
from math import cos, sin, pi, tau, hypot, atan2, exp, copysign
from pathlib import Path

ART = Path(__file__).resolve().parent
ROOT = next(p for p in ART.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(ROOT))
try:
    import bpy
except ModuleNotFoundError as err:
    if err.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork
    raise SystemExit(launch_artwork(__file__, sys.argv[1:]))

import bmesh
import numpy as np
from mathutils import Vector
from shared.blender.bronze import bronze_material
from shared.blender.exhibit import configure_preview, save_exhibit, studio_lighting
from shared.blender.relief import soft_path


RESTORED = "--restored" in sys.argv
PREVIEW = "--preview" in sys.argv
OUT = ROOT / "output" / ART.relative_to(ROOT)
OUT.mkdir(parents=True, exist_ok=True)
STEM = ART.name + ("-复原版" if RESTORED else "-现存版")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "CENTIMETERS"
scene["exhibit_title"] = "春秋 · 莲鹤方壶"
scene["visual_variant"] = "推想新铸" if RESTORED else "现存"
scene["source_note"] = "河南博物院藏件 | 通高117、口长30.5、口宽24.9厘米 | 艺术化近似"
objects = bpy.data.collections.new("莲鹤方壶 · 河南博物院藏件")
scene.collection.children.link(objects)


def group(name):
    ob = bpy.data.objects.new(name, None)
    objects.objects.link(ob)
    ob.empty_display_size = .1
    return ob


body = group("器身 · 双龙耳与承兽")
lid = group("壶盖 · 选此提盖")


def finishing_metal():
    """Use the common alloy, with earthy oxidation and burnished high edges."""
    mat = bronze_material(body, RESTORED, scale=1.84)
    nt = mat.node_tree
    nodes, link = nt.nodes, nt.links.new
    bsdf = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    color = bsdf.inputs["Base Color"]
    original = color.links[0].from_socket

    def tones(source, low, high, v0, v1):
        scale = nodes.new("ShaderNodeMapRange")
        scale.clamp = True
        scale.inputs[1].default_value = low
        scale.inputs[2].default_value = high
        scale.inputs[3].default_value = v0
        scale.inputs[4].default_value = v1
        link(source, scale.inputs[0])
        return scale.outputs[0]

    def modulate(src, lightness):
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        link(src, mix.inputs[1])
        link(lightness, mix.inputs[2])
        return mix.outputs[0]

    if not RESTORED:
        earth = [(.034, .019, .01), (.092, .044, .022), (.148, .092, .046),
                 (.066, .076, .047), (.042, .085, .062), (.05, .123, .089),
                 (.132, .194, .131), (.284, .307, .182)]
        ramp = next(n.color_ramp for n in nodes
                    if n.type == "VALTORGB" and len(n.color_ramp.elements) == len(earth))
        for element, shade in zip(ramp.elements, earth):
            element.color = (*shade, 1)
        # Fine discontinuous flecks, using the common pore and grain fields.
        grain = sorted((n for n in nodes if n.type == "TEX_NOISE"),
                       key=lambda n: n.inputs["Scale"].default_value)[-2]
        original = modulate(original, tones(grain.outputs["Fac"], .31, .68, .43, 1.58))
        rough = bsdf.inputs["Roughness"].links[0].from_node
        rough.inputs["To Min"].default_value = .35
        rough.inputs["To Max"].default_value = .635
        metal = bsdf.inputs["Metallic"].links[0].from_node
        metal.inputs["To Min"].default_value = .73
        metal.inputs["To Max"].default_value = .40

    # Pointiness is 0.5 on a flat surface in Cycles. In material preview use
    # a neutral fallback so that view-relative studio lighting remains useful.
    geo = nodes.new("ShaderNodeNewGeometry")
    limits = (.58, 1.2) if RESTORED else (.30, 1.28)
    polish = tones(geo.outputs["Pointiness"], .456, .531, *limits)
    available = nodes.new("ShaderNodeMath")
    available.operation = "GREATER_THAN"
    link(geo.outputs["Pointiness"], available.inputs[0])
    available.inputs[1].default_value = .001
    blend = nodes.new("ShaderNodeMixRGB")
    link(available.outputs[0], blend.inputs[0])
    blend.inputs[1].default_value = (1, 1, 1, 1)
    link(polish, blend.inputs[2])
    link(modulate(original, blend.outputs[0]), color)
    return mat


bronze = finishing_metal()
lid_metal = bronze.copy()
lid_metal.name = bronze.name + " · 随盖"
for node in lid_metal.node_tree.nodes:
    if node.type == "TEX_COORD":
        node.object = lid


def spline(points, steps, loop=False):
    """Uniform cubic interpolation in any dimension, including section radii."""
    if steps == 1:
        return list(points)
    out = []
    n = len(points)
    for i in range(n if loop else n - 1):
        a, b, c, d = [points[k % n if loop else min(n-1, max(0, k))]
                      for k in (i-1, i, i+1, i+2)]
        for j in range(steps):
            t = j / steps
            out.append(tuple(y + .5*t*(z-x + t*(2*x-5*y+4*z-w + t*(3*(y-z)+w-x)))
                             for x, y, z, w in zip(a, b, c, d)))
    if not loop:
        out.append(points[-1])
    return out


def circle(n):
    return [(cos(tau*i/n), sin(tau*i/n)) for i in range(n)]


class Casting:
    """Collect small volumes per sculptural element. Work in cm, save in m."""

    def __init__(self, name):
        self.name = name
        self.verts, self.faces = [], []

    def mesh(self, verts, faces):
        start = len(self.verts)
        self.verts.extend(verts)
        self.faces.extend(tuple(start+i for i in face) for face in faces)

    def loft(self, rows, loop=False, poles=None):
        """Bridge closed ring sections, optionally looping or ending on poles."""
        n, m = len(rows[0]), len(rows)
        start = len(self.verts)
        for row in rows:
            self.verts.extend(row)
        for j in range(m if loop else m-1):
            a, b = start+j*n, start+((j+1) % m)*n
            for i in range(n):
                k = (i+1) % n
                self.faces.append((a+i, a+k, b+k, b+i))
        if loop:
            return
        for p, a in enumerate((start, start+(m-1)*n)):
            if poles is None:
                self.faces.append(tuple(range(a, a+n)))
            else:
                idx = len(self.verts)
                self.verts.append(poles[p])
                self.faces.extend((a+i, a+(i+1) % n, idx) for i in range(n))

    def ball(self, center, radii, n=24, rings=12):
        x, y, z = center
        rx, ry, rz = radii
        around = circle(n)
        rows = []
        for j in range(1, rings):
            s, c = sin(pi*j/rings), cos(pi*j/rings)
            rows.append([(x+rx*s*u, y+ry*s*v, z+rz*c) for u, v in around])
        self.loft(rows, poles=((x, y, z+rz), (x, y, z-rz)))

    def tube(self, points, radius, n=12, steps=4, axis=None, loop=False):
        """Sweep ellipses along a transported frame, retaining the bend plane."""
        if isinstance(radius, (int, float)):
            radius = [radius]*len(points)
        assert len(points) == len(radius)
        stations = [(*p, *(r if isinstance(r, (tuple, list)) else (r, r)))
                    for p, r in zip(points, radius)]
        samples = spline(stations, steps, loop)
        path = [Vector(s[:3]) for s in samples]
        u = Vector(axis) if axis else None
        rows, around = [], circle(n)
        for i, (point, station) in enumerate(zip(path, samples)):
            prev = path[i-1] if loop or i else point
            post = path[(i+1) % len(path)] if loop or i+1 < len(path) else point
            tangent = (post-prev).normalized()
            if u is None or abs(u.dot(tangent)) > .9999:
                u = tangent.orthogonal()
            u = (u - tangent * tangent.dot(u)).normalized()
            v = tangent.cross(u)
            a, b = max(.003, station[3]), max(.003, station[4])
            rows.append([tuple(point+u*(a*x)+v*(b*y)) for x, y in around])
        self.loft(rows, loop=loop)

    def finish(self, parent=body):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(x*.01, y*.01, z*.01) for x, y, z in self.verts], [], self.faces)
        self.verts.clear()
        self.faces.clear()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.shade_smooth()
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        objects.objects.link(ob)
        ob.parent = parent
        mesh.materials.append(lid_metal if parent == lid else bronze)
        print(self.name, len(mesh.polygons), flush=True)
        return ob


# Vessel. The actual catalogue mouth is 30.5 × 24.9. All other stations
# are artistic estimates, including the inward return below the lip.
WALL = [
    (19.5, 15.3, 11.7), (20.6, 16.6, 12.6), (22.4, 19.4, 14.7),
    (24.6, 21.2, 16.4), (27.5, 22.12, 17.15), (31.2, 22.4, 17.4),
    (35, 22.06, 17.14), (39.6, 20.96, 16.3), (44, 19.28, 15.08),
    (49.2, 16.96, 13.5), (54, 15.05, 12.1), (58.5, 13.73, 11.14),
    (63, 13.18, 10.62), (68, 13.27, 10.73), (73, 13.65, 11.12),
    (76.7, 14.14, 11.56), (79.5, 14.76, 12.07), (81.1, 15.25, 12.45),
]


def section(z):
    for i in range(len(WALL)-1):
        if z <= WALL[i+1][0]:
            break
    a, b, c, d = (WALL[max(0, min(len(WALL)-1, j))] for j in (i-1, i, i+1, i+2))
    step = c[0]-b[0]
    t = min(1, max(0, (z-b[0])/step))
    return tuple(b[k]+(c[k]-b[k])*t*t*(3-2*t)
                 + step*t*(1-t)*((1-t)*(c[k]-a[k])/(c[0]-a[0])
                                  - t*(d[k]-b[k])/(d[0]-b[0])) for k in (1, 2))


EXP = 3.9


def shell(name, stations, owner=body, closed=False, *, relief):
    # A radial superellipse gives evenly resolved corners, unlike sampling
    # powers of cos / sin. All transitions round over into the next station.
    large, small = relief
    zs = [r[0] for r in stations]
    i = zs.index(large.z[0])
    if zs[i:i+len(large.z)] == list(large.z):
        return dense_shell(name, stations, large.wrap(small), i, owner, closed)
    j = zs.index(large.z[-1])
    z0, a, b = stations[i]
    z1, c, d = stations[j]
    band = [(z, a+(z-z0)/(z1-z0)*(c-a), b+(z-z0)/(z1-z0)*(d-b))
            for z in large.z]
    field = large.wrap(small)
    if i > j:
        i, j = j, i
        band.reverse()
        field = field[::-1]
    return dense_shell(name, stations[:i]+band+stations[j+1:], field, i, owner, closed)


def vessel():
    main, flank = phoenix_and_dragon(), phoenix_and_dragon(True)
    zs = main.z
    surface = [(z, *section(z)) for z in zs]
    interior = [(z, x-.48, y-.48) for z, x, y in reversed(surface[20::5])]
    shell("椭方壶 · 腔壁与唇口",
          [(19.3, 12, 9.3), (19.35, 14.8, 11.2)] + surface +
          [(81.24, 15.25, 12.45), (81.31, 15.18, 12.38),
           (81.31, 14.83, 12.03), (81.24, 14.77, 11.97)] + interior +
          [(21, 15.85, 12.05), (20.49, 14.9, 11.25), (20.41, 14.1, 10.6), (20.4, 12, 9)], relief=(main, flank))
    shell("圈足 · 内收束腰", [
        (11.45, 18.4, 14.28), (11.49, 18.62, 14.5), (11.61, 18.71, 14.59),
        (14.98, 18.62, 14.5), (15.23, 18.55, 14.43), (15.36, 18.36, 14.24),
        (15.53, 17.28, 13.16), (15.71, 17.08, 12.96), (15.87, 17.02, 12.90),
        (15.98, 16.85, 12.73), (16.18, 16.75, 12.63), (19.41, 16.32, 12.2),
        (20.23, 16.46, 12.34), (20.77, 16.7, 12.58), (20.72, 16, 12),
        (19.48, 15.6, 11.44), (16.01, 16.02, 11.9), (15.2, 16.44, 12.32),
        (14.75, 17.98, 13.86), (11.62, 18.02, 13.9), (11.45, 18.12, 14),
    ], closed=True, relief=(prowling_beasts(),)*2)
    shell("壶盖 · 拱肩与子口", [
        (90.50, 11.9, 9.5), (90.49, 13.9, 11.3), (90.40, 14.44, 11.58),
        (90.08, 15.11, 12.27), (89.39, 15.93, 12.95), (88.91, 16.3, 13.34),
        (88.62, 16.38, 13.41), (88.47, 16.44, 13.47), (88.27, 16.46, 13.49),
        (88.1, 16.38, 13.41), (87.99, 16.26, 13.29), (83.22, 15.58, 12.75),
        (83.04, 15.46, 12.66), (82.91, 15.48, 12.68), (82.77, 15.59, 12.79),
        (82.56, 15.59, 12.79), (82.42, 15.47, 12.67), (82.32, 15.33, 12.53),
        (81.55, 15.35, 12.55), (81.39, 15.28, 12.48), (81.31, 15.13, 12.33),
        (81.31, 14.66, 11.86), (81.2, 14.58, 11.78), (80.5, 14.36, 11.58),
        (80.46, 13.95, 11.17), (81.21, 14.08, 11.31), (82.05, 14.72, 11.91),
        (88.04, 15.56, 12.59), (88.7, 15.38, 12.41), (89.53, 14.58, 11.72),
        (89.82, 13.73, 11.11), (89.88, 12.3, 10.1),
    ], lid, relief=(paired_dragons(),)*2)


# Sculpt shallow relief directly into the outer wall. Each ribbon is a 2D
# signed-distance field. Crest, eased flank, chasing lines and small sockets
# become real vertices. Ridges fuse into a single relief wherever they meet.
class Chasing:
    def __init__(self, z0, z1, steps, width=208):
        self.u = np.linspace(0, 20, width+1)
        self.z = np.linspace(z0, z1, steps+1)
        self.height = np.zeros((steps+1, width+1))
        self.pits = self.height.copy()

    def span(self, path, margin):
        x, y = zip(*path)
        i, j = self.u.searchsorted([min(x)-margin, max(x)+margin])
        a, b = self.z.searchsorted([min(y)-margin, max(y)+margin])
        return slice(a, b), slice(i, j)

    def stroke(self, points, w=1.32, lift=.255, curved=False, ruled=True):
        path = spline(points, 5) if curved else soft_path(points, 4)
        sel = self.span(path, w*1.12)
        z, x = self.z[sel[0], None], self.u[None, sel[1]]
        d2 = np.full(self.height[sel].shape, np.inf)
        for (a, b), (c, d) in zip(path, path[1:]):
            dx, dz = c-a, d-b
            t = np.clip(((x-a)*dx+(z-b)*dz) / max(1e-8, dx*dx+dz*dz), 0, 1)
            d2 = np.minimum(d2, (x-a-t*dx)**2 + (z-b-t*dz)**2)
        d = np.sqrt(d2)/w
        edge = np.clip((1.06-d)*2.4, 0, 1)
        h = lift*(edge*edge*(3-2*edge))*(1-.12*np.minimum(d, 1)**2)
        if ruled:
            h -= lift*.35*np.exp(-((d-.55)/.114)**2)
            if w > 1:
                h -= lift*.17*np.exp(-((d-.34)/.081)**2)
        if lift > 0:
            self.height[sel] = np.maximum(self.height[sel], h)
        else:
            self.pits[sel] += h

    def boss(self, x, z, size=.59):
        sel = self.span([(x, z)], size*1.28)
        d = np.hypot(self.u[None, sel[1]]-x, self.z[sel[0], None]-z)/size
        curl = np.exp(-((d-.61)/.24)**2)
        recess = np.exp(-(d/.315)**4)
        self.pits[sel] += size*(.39*curl + .26*np.exp(-d**4) - .64*recess)

    def wrap(self, side):
        # Join half-faces at diagonals and mirror on the two axial planes.
        def repeat(face):
            h = face.height + face.pits
            if self is not side:
                # Let different front and side patterns meet in a smooth saddle.
                fade = np.clip((20-face.u)/.86, 0, 1)
                h = h*(fade*fade*(3-2*fade))
            return np.concatenate((h[:, :0:-1], h[:, :-1]), axis=1)
        return np.tile(np.column_stack((repeat(self), repeat(side))), (1, 2))


def phoenix_and_dragon(narrow=False):
    c = Chasing(19.5, 81.1, 628)
    s, eye = c.stroke, c.boss
    # Neck. Antithetic serpents descend, turn back, then hook into the throat.
    s([(0, 76.45), (20, 76.45)], .30, .118, ruled=False)
    s([(0, 75.76), (20, 75.76)], .18, -.048, ruled=False)
    s([(0, 73.8), (7.1, 73.8), (7.1, 69.5), (2.15, 69.5), (2.15, 71.26)], 1.29)
    s([(4.25, 71.66), (4.88, 71.66)], .57, .197)
    s([(10.06, 70.77), (10.06, 73.8), (17.65, 73.8), (17.65, 70.5),
       (13.35, 70.5), (13.35, 67.0), (18.26, 67.0)], 1.22, .246)
    s([(0, 65.78), (5.37, 65.78), (9.75, 67.6), (9.75, 63.89),
       (4.78, 62.31), (4.78, 59.05), (8.07, 59.05)], 1.49, .291)
    s([(19.9, 63.92), (14.18, 63.92), (10.76, 61.54), (10.51, 57.21),
       (15.06, 57.21), (15.06, 60.29), (17.87, 60.29)], 1.48)
    s([(0, 62.73), (1.54, 62.01), (1.54, 56.06), (7.65, 56.06),
       (7.65, 52.13), (4.76, 52.13)], 1.35, .249)
    s([(18.69, 57.53), (18.69, 53.78), (11.38, 53.78),
       (11.38, 49.9), (16.8, 49.9), (16.8, 46.7)], 1.34, .267)
    for x, z in [(2.14, 71.06), (10.1, 70.94), (17.2, 67.1),
                 (7.66, 59.04), (6.03, 65.95), (1.5, 61.6), (17.39, 60.2),
                 (14.61, 57.52), (12.24, 54.03), (4.91, 52.15)]:
        eye(x, z, .57)
    # The inward-facing forehead, eye, projecting muzzle and folded crest.
    s([(0, 52.37), (2.13, 52.24), (2.07, 48.6), (6.47, 48.6),
       (6.56, 45.39), (3.11, 45.39), (3.11, 41.45), (0, 41.48)], 1.41, .313)
    s([(0, 48.21), (.82, 47.42), (.82, 44.61)], .71, .31)
    eye(2.07, 49.41, .81)
    eye(3.12, 45.0, .68)
    eye(0, 42.04, .66)
    # Shoulder. The side field has a separate bird crest below the ear.
    if narrow:
        s([(12.88, 46.22), (10.29, 46.8), (8.54, 44.34),
           (9.72, 41.64), (13.66, 40.8), (15.06, 38.0),
           (13.78, 36.01), (11.09, 36.02)], 1.54, .308, True)
        s([(12.65, 43.88), (16.66, 43.3), (18.12, 40.74),
           (18.12, 35.69), (15.46, 33.37)], 1.24, .254, True)
        eye(12.79, 46.15, .89)
        eye(14.97, 38.34)
    else:
        s([(9.73, 46.45), (13.02, 46.45), (13.02, 42.46),
           (9.55, 42.46), (9.55, 38.77), (13.42, 38.77),
           (13.42, 35.58), (10.13, 35.58)], 1.35, .312)
        s([(19.5, 45.87), (16.37, 44.02), (16.37, 40.66),
           (18.85, 39.63), (18.85, 35.71), (16.88, 34.75),
           (16.88, 32.05), (19.57, 32.05)], 1.27)
        eye(12.89, 42.43, .69)
        eye(10.12, 35.57, .77)
    # Bird heads above a recurved train. Eyes and tiny socket bosses punctuate
    # the necks. Fine recessed lines are cut after forming the rounded shoulders.
    s([(0, 38.56), (3.29, 38.58), (5.58, 41.77),
       (6.67, 38.64), (6.63, 32.56), (12.96, 32.16),
       (14.96, 30.24), (14.06, 27.49), (10.95, 27.59),
       (10, 29.06)], 1.58, .321, True)
    s([(5.1, 34.12), (2.21, 34.92), (1.39, 32.91),
       (1.39, 30.49), (4.53, 29.15), (7.2, 27.16),
       (6.68, 24.78), (3.62, 24.25), (2.59, 26.62)], 1.37, .265, True)
    s([(19.94, 28.72), (17.9, 28.75), (17.9, 25.53),
       (15.86, 23.96), (9.84, 23.96), (9.84, 22.11)], 1.24, .247)
    s([(0, 21.59), (6.61, 21.59)], .61, .191)
    for x, z, r in [(16.8, 46.7, .68), (5.6, 41.3, .78), (2.74, 38.6, .56),
                    (6.63, 35.27, .55), (11.02, 32.18, .77), (10.49, 28.35, .59),
                    (17.82, 28.23, .47), (3.08, 34.92, .67), (1.43, 30.9, .48),
                    (3.71, 24.29, .68), (14, 24, .64), (15.01, 30.04, .57)]:
        eye(x, z, r)
    for x, z in [(7.19, 72.8), (13.49, 69.1), (4.68, 61.5),
                 (10.43, 60.58), (7.7, 54.9), (10.94, 52.32),
                 (6.57, 39.06), (16.53, 43.5), (6.66, 34.27)]:
        for i in range(3):
            y = z-i*.52
            s([(x-.61, y+.26), (x, y-.04), (x+.61, y+.26)], .15, -.064)
    return c


def dense_shell(name, stations, field, offset, owner, closed):
    """A contiguous vessel wall including the decoration. Bulk-load the rings."""
    m = len(stations)
    n = field.shape[1]
    a = np.arange(n)*tau/n - .75*pi
    x, y = np.cos(a), np.sin(a)
    scale = (abs(x)**EXP+abs(y)**EXP)**(-1/EXP)
    z, A, B = np.asarray(stations).T[:, :, None]
    height = np.zeros((m, n))
    height[offset:offset+len(field)] = field
    xyz = np.empty((m, n, 3), dtype='f')
    xyz[:, :, 0] = (A+height)*x*scale
    xyz[:, :, 1] = (B+height)*y*scale
    xyz[:, :, 2] = z
    xyz *= .01
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(n*m)
    mesh.vertices.foreach_set("co", xyz.ravel())
    grid = np.arange(n*m, dtype=np.int32).reshape(m, n)
    cells = np.stack((grid, np.roll(grid, -1, 1)), axis=2)
    quads = np.concatenate((cells, np.roll(cells, -1, 0)[:, :, ::-1]), axis=2)
    if not closed:
        quads = quads[:-1]
    if stations[1][0] < stations[0][0]:
        quads = quads[:, :, ::-1]
    loops = quads.ravel()
    starts = np.arange(0, len(loops), 4, dtype=np.int32)
    if not closed:
        starts = np.append(starts, np.array([len(loops), len(loops)+n], dtype=np.int32))
        caps = [grid[0, ::-1], grid[-1]] if z[0, 0] < z[-1, 0] else [grid[0], grid[-1, ::-1]]
        loops = np.concatenate([loops]+caps)
    mesh.loops.add(len(loops))
    mesh.polygons.add(len(starts))
    mesh.loops.foreach_set("vertex_index", loops)
    mesh.polygons.foreach_set("loop_start", starts)
    mesh.shade_smooth()
    mesh.update(calc_edges=True)
    ob = bpy.data.objects.new(name, mesh)
    objects.objects.link(ob)
    ob.parent = owner
    mesh.materials.append(lid_metal if owner == lid else bronze)
    print(name, len(mesh.polygons), flush=True)
    return ob


def paired_dragons():
    c = Chasing(83.22, 87.99, 62, width=192)
    # One mirrored pair on each side of the central knot. Broken contours
    # separate an outward-looking snout, recumbent bronze crest and coil.
    for sign in (-1, 1):
        def line(path, width, rise=.297):
            c.stroke([(10+sign*x, z) for x, z in path], width, rise, True)
        line([(0, 84.77), (1.73, 86.7), (3.59, 87.03), (6.28, 86.98),
              (8.29, 86.57), (8.59, 84.92), (7.07, 84.25), (4.81, 84.49),
              (4.39, 85.63)], .712)
        line([(3.98, 85.52), (6.38, 85.53)], .571)
        line([(1.28, 84.63), (2.18, 84.17), (2.8, 84.77)], .516, .22)
        c.boss(10+sign*5.48, 85.58, .60)
    c.stroke([(8.14, 86.67), (10, 84.54), (11.86, 86.67)], .47, .314)
    return c


def prowling_beasts():
    c = Chasing(16.18, 19.41, 44, width=160)
    c.stroke([(2.14, 17.02), (1.84, 18.29), (3.94, 18.8),
              (7.26, 18.42), (11.14, 18.33), (13.59, 18.64),
              (15.01, 17.53), (17.18, 17.22), (18.34, 18.32)], .595, .238, True)
    for x in [3.63, 6.23, 10.55, 12.76]:
        c.stroke([(x, 18.32), (x+.41, 17.14), (x-.68, 16.94)], .443, .21)
    c.boss(3.16, 18.39, .46)
    return c


def place(g, part, offset, yaw=0, size=1, reflect=1):
    """Place an independently drawn detail in the fitting's local frame."""
    c, s = cos(yaw), sin(yaw)
    dx, dy, dz = offset
    g.mesh([(dx+size*(c*x-reflect*s*y), dy+size*(s*x+reflect*c*y), dz+size*z)
            for x, y, z in part.verts], part.faces)


def limb(g, stations, sockets=False, scales=False, flat=.75, y=0):
    """A contoured cast ribbon with recesses and overlapping fish-scale cuts.

    Each station is (radial position, elevation, half-width, half-depth).
    Side profiles are swept in the vertical XZ plane to avoid roll at curls.
    """
    samples = spline(stations, 22 if sockets else 13 if scales else 5)
    count = 112 if sockets else 56 if scales else 24
    ring, rows, distance = circle(count), [], 0
    for i, (x, z, w, h) in enumerate(samples):
        a, b = samples[max(i-1, 0)], samples[min(i+1, len(samples)-1)]
        dx, dz = b[0]-a[0], b[1]-a[1]
        length = max(.00001, hypot(dx, dz))
        if i:
            distance += hypot(x-a[0], z-a[1])
        row = []
        for j, (c, s) in enumerate(ring):
            u, v = copysign(abs(c)**flat, c), copysign(abs(s)**flat, s)
            gain = 0
            if scales:
                arc = (j*14/count) % 1
                band = (distance/.77 + .22*sin(tau*arc)) % 1
                gain += .063*sin(pi*band)**.54-.056
            if sockets:
                k = j*7/count
                d = hypot((k % 1 - .5)*1.68, ((distance/1.67+.47*round(k-.5)) % 1-.5)*1.67)
                gain += .093*exp(-((d-.38)/.135)**2)-.404*exp(-(d/.261)**4)
            row.append((x-u*(w+gain)*dz/length, y+v*(h+gain), z+u*(w+gain)*dx/length))
        rows.append(row)
    g.loft(rows)


def coin(g, x, y, z, radius, side):
    """Raised spiral boss around a central cup; placed on the flank."""
    g.loft([[(x+radius*r*u, y+side*radius*h, z+radius*r*v) for u, v in circle(28)]
            for r, h in ((.82, -.18), (1, .02), (.92, .17), (.69, .26),
                         (.46, .32), (.32, .29), (.23, .17), (.09, .12))])


def head(antlers="branch"):
    """Archaic dragon head, looking along local X."""
    g = Casting("兽面")
    profile = [
        (-1.77, .02, .54, .6), (-1.42, .06, 1.46, 1.37),
        (-.62, .18, 1.92, 1.72), (.02, .23, 2.05, 1.83),
        (.94, .19, 1.82, 1.52), (1.52, .13, 1.46, 1.07),
        (2.19, .18, 1.29, .72), (2.71, .13, 1.47, .8),
        (3.12, .03, 1.54, .79), (3.5, -.07, 1.43, .66),
        (3.71, -.13, 1.19, .47), (3.79, -.13, .97, .29)]
    g.loft([[(x, w*copysign(abs(u)**.72, u), z+h*copysign(abs(v)**.81, v))
             for u, v in circle(36)] for x, z, w, h in spline(profile, 4)])
    limb(g, [(-.47, -.89, .42, 1.5), (.31, -1.21, .58, 1.65),
             (1.09, -1.63, .49, 1.31), (2.08, -1.88, .34, 1.2),
             (2.61, -1.89, .37, 1.24), (2.91, -1.81, .24, 1.03)], flat=.64)
    if antlers == "branch":
        limb(g, [(1.12, -1.31, .19, .56), (2.43, -1.34, .15, .58),
                 (3.31, -1.66, .14, .47), (4.16, -1.95, .126, .39),
                 (4.9, -1.86, .09, .31), (5.35, -1.61, .03, .11)])
    for k in (-1, 1):
        def side(points):
            return [(x, k*y, z) for x, y, z in points]
        g.ball((.57, k*1.89, .56), (.84, .34, .74))
        coin(g, .62, 2.12*k, .58, .63, k)
        g.ball((.63, 2.22*k, .6), (.21, .107, .23), 14, 8)
        g.tube(side([(-1.03, 1.52, .85), (-.47, 1.78, 1.4), (.44, 1.77, 1.54),
                     (1.22, 1.43, 1.23), (1.93, 1.2, .58)]),
               [.06, .27, .281, .19, .052])
        g.tube(side([(-.88, 1.63, .49), (-1.22, 1.77, -.28), (-.54, 1.85, -.82),
                     (.16, 1.79, -.76), (.37, 1.83, -.48), (.03, 1.9, -.24),
                     (-.38, 1.93, -.33)]), [.12, .187, .19, .17, .16, .13, .03])
        g.ball((2.95, k*1.16, .55), (.52, .46, .42))
        coin(g, 3.03, k*1.48, .52, .364, k)
        g.tube(side([(1.48, 1.25, -.48), (2.12, 1.25, -.37), (3.1, 1.45, -.48),
                     (3.63, .97, -.58), (3.71, 0, -.55)]), [.06, .14, .17, .18, .12])
        g.tube(side([(-.99, 1.26, .94), (-1.45, 1.97, 1.2),
                     (-1.38, 2.84, 1.43), (-.94, 3.04, 1.6)]),
               [(.39, .29), (.54, .38), (.43, .21), (.12, .09)], axis=(0, 0, 1))
        # Bifurcated scroll standards rise in the frontal plane. The open
        # spaces between the individual arms are visible from both sides.
        if antlers == "branch":
            def horn(path, size):
                g.tube(side([(-.75-.23*(z-1), y, z) for y, z in path]),
                       size, axis=(1, 0, 0), n=14)
            horn([(.84, 1.12), (1.22, 2.64), (1.64, 4.51), (2.65, 5.66),
                  (3.28, 5.63), (3.62, 5.17), (3.11, 4.92)],
                 [.39, .41, .42, .47, .54, .32, .19])
            horn([(1.47, 3.27), (2.66, 3.31), (3.46, 4.23),
                  (4.65, 4.09), (4.9, 3.39), (4.39, 3.02), (3.98, 3.54)],
                 [.33, .49, .46, .51, .37, .33, .12])
            horn([(3.62, 4.12), (4.52, 5.04), (4.76, 6.52), (5.66, 6.66)],
                 [.4, .42, .5, .28])
        if antlers == "flower":
            g.tube(side([(-.22, .66, 1.21), (-.46, 1.14, 2.72), (-1.47, 1.47, 3.81),
                         (-2.85, 1.49, 3.76), (-3.73, 1.53, 2.74)]),
                   [.38, .44, .42, .36, .23])
            for dx, dy in [(-1, -.61), (1, -.61), (0, .86)]:
                g.tube(side([(-3.69, 1.52, 2.67), (-3.69+dx*.62, 1.52+dy*.71, 3.65),
                             (-3.69+dx, 1.52+dy, 4.22)]),
                       [(.18, .27), (.64, .42), (.19, .07)], axis=(1, 0, 0))
    return g


def supporters():
    """A pair of low, arched, outward-looking dragons under the ring foot."""
    for mirror in (-1, 1):
        g = Casting("承兽")
        # The spiral tip returns under the raised rear haunch.
        limb(g, [(-18.12, 5.4, .42, 1.04), (-18.13, 6.23, .68, 1.17),
                 (-19.07, 6.87, .91, 1.4), (-20.58, 6.56, 1.13, 1.48),
                 (-21.48, 5.0, 1.21, 1.58), (-21.08, 3.23, 1.29, 1.62),
                 (-19.68, 2.08, 1.33, 1.63), (-17.31, 1.98, 1.38, 1.66),
                 (-14.46, 4.06, 1.48, 1.72), (-11.54, 7.25, 1.87, 2.07),
                 (-9.7, 8.57, 2.6, 2.56), (-7.21, 7.86, 2.64, 2.48),
                 (-3.81, 6.37, 2.34, 2.21), (.06, 5.85, 2.31, 2.24),
                 (4.6, 6.47, 2.4, 2.37), (8.73, 8.29, 2.68, 2.67),
                 (11.57, 8.5, 2.38, 2.44), (14.57, 8.13, 1.94, 2.07),
                 (17.02, 8.8, 1.78, 1.91), (18.22, 10.8, 1.61, 1.71),
                 (18.78, 13.83, 1.51, 1.7), (19.49, 14.7, 1.58, 1.73),
                 (20.33, 14.76, 1.69, 1.79)], sockets=True, scales=True)
        for x in (-9.62, 9.78):
            g.ball((x, 0, 10.31), (2.41, 2.13, 1.73))
            for side in (-1, 1):
                # Two crouching limbs per flank with turned-out, rolled paws.
                limb(g, [(x+.16, 7.98, 1.34, 1.07), (x-.7, 6.68, 1.73, 1.28),
                         (x-1.31, 4.32, 1.38, 1.24), (x-.7, 3.03, .97, 1.09),
                         (x+1.44, 3.02, .94, 1.07), (x+2.74, 2.22, 1.01, 1.06),
                         (x+2.91, 1.41, .87, 1.12)], flat=.68, y=side*1.83)
                coin(g, x-.55, side*2.93, 6.93, 1.41, side)
                for index in (-1, 0, 1):
                    r = 1.15-.10*abs(index)
                    g.ball((x+2.78-.25*abs(index), side*1.83+.74*index, r),
                           (1.04, .49, r), 16, 10)
                coin(g, x+2.57, side*2.84, 1.52, .89, side)
        place(g, head(), (20.51, -.62, 14.61), -1.34, 1.04)
        ob = Casting("承兽 · 回望" if mirror == 1 else "承兽 · 侧顾")
        place(ob, g, (0, -mirror*10.73, 0), reflect=mirror)
        ob.finish()


def ear():
    """Large openwork side handle, in profile. Radial distance is local X."""
    g = Casting("颈侧龙耳")
    limb(g, [(23.8, 43.93, .44, .61), (24.82, 44.19, .81, 1.1),
             (25.53, 43.38, .98, 1.34), (25.32, 42.11, 1.13, 1.46),
             (23.77, 41.49, 1.35, 1.58), (21.92, 42.49, 1.28, 1.56),
             (21.17, 45.46, 1.44, 1.67), (21.92, 49.51, 1.94, 2.11),
             (20.51, 52.99, 1.63, 1.73), (19.53, 56.24, 1.61, 1.68),
             (19.94, 59.13, 1.73, 1.89), (20.53, 62.19, 2.26, 2.29),
             (19.38, 65.15, 1.66, 1.75), (19.12, 68.23, 1.45, 1.61),
             (20.07, 70.51, 1.45, 1.62), (22.4, 71.31, 1.59, 1.77),
             (24.06, 70.68, 1.61, 1.69), (24.97, 68.83, 1.51, 1.6)],
         sockets=True, scales=True)
    # Cast feet clasp the shoulder; the small pendant has its own clear bore.
    for z, root, bridge in [(49.1, 16.16, 21.62), (62.1, 12.26, 20.64)]:
        limb(g, [(root, z+.52, 1.21, 1.94), (root+1.62, z+.4, 1.3, 1.94),
                 (bridge-1.91, z-.41, 1.18, 1.6), (bridge, z, 1.22, 1.51)], flat=.71)
        for k in (-1, 1):
            coin(g, bridge-.36, k*1.97, z, 1.68, k)
            coin(g, root+1.61, k*1.78, z+.29, 1.02, k)
            g.tube([(bridge-.66, k*1.61, z-1.14), (bridge-1.96, k*1.49, z-1.17),
                    (root+1.35, k*1.67, z-.67), (root+.93, k*1.77, z+.27)],
                   [.13, .25, .22, .14])
    g.tube([(14.43, 0, 56.94), (16.14, 0, 57.32), (19.6, 0, 57.74)],
           [(.89, 1.16), (.68, .88), (.66, 1.08)], axis=(0, 0, 1))
    g.tube([(15.82, 2.58*u, 57.23+3.85*v) for u, v in circle(64)],
           .273, n=10, steps=1, loop=True)
    # The dragon looks down at its inward-turned, rolled lip.
    mask = head("comb")
    a = -1.19
    g.mesh([(24.8+.78*(x*cos(a)-z*sin(a)), .87*y, 69.51+.78*(x*sin(a)+z*cos(a)))
            for x, y, z in mask.verts], mask.faces)
    limb(g, [(24.31, 67.23, .42, .83), (24.36, 65.89, .71, 1.11),
             (23.07, 65.12, .77, 1.48), (21.83, 65.61, .66, 1.35),
             (21.78, 66.58, .47, 1.17), (22.47, 66.77, .23, .86)], flat=.67)
    # The branches curl back toward the open centre and split at the tips.
    for k in (-1, 1):
        def crest(poly, r):
            pts = [(24.32-.316*(z-70), k*y, z) for y, z in soft_path(poly, 4)]
            g.tube(pts, [(.52, r*1.22)]*len(pts), n=12, steps=1, axis=(1, 0, .31))
            for q in (-1, 1):
                g.tube([(x+q*.468, y, z+q*.148) for x, y, z in pts], .102, n=8, steps=1)
        crest([(.46, 70), (.69, 73.52), (1.94, 75.23), (1.94, 76.22),
               (4.27, 76.22), (4.27, 78.18), (5.32, 78.18), (5.32, 81.71),
               (6.77, 81.71), (6.77, 80.92)], .439)
        crest([(.28, 73.38), (3.93, 73.38), (3.93, 71.82), (2.13, 71.82),
               (2.13, 72.48)], .408)
        crest([(1.89, 74.77), (4.81, 74.77), (4.81, 75.33)], .38)
        crest([(3.74, 76.22), (3.75, 79.62), (2.38, 79.62), (2.38, 78.15),
               (1.2, 78.15)], .38)
        crest([(4.78, 78.18), (6.55, 78.18), (6.55, 79.37)], .426)
        crest([(3.71, 79.53), (3.71, 80.83), (5.15, 80.83)], .398)
        crest([(.34, 72.53), (.34, 75.01), (1.31, 75.01)], .396)
        g.tube([(24.6, 1.31*k, 71.39), (24.43, 1.66*k, 73.08),
                (24.14, 3.63*k, 73.32)], [.3, .25, .13])
    return g


def smaller_ear():
    """Narrower secondary fittings down the front and back of the neck."""
    g = Casting("伏龙")
    limb(g, [(12.19, 53.74, .99, .86), (14.45, 54.34, 1.22, 1.06),
             (15.46, 55.81, 1.03, 1.03), (15.63, 58.04, .92, .91),
             (15.02, 60.18, .94, .97), (14.71, 62.9, 1.17, 1.09),
             (15.67, 65.28, 1.28, 1.1), (15.13, 67.42, 1.18, 1.12),
             (13.07, 68.72, 1.21, 1.34), (10.18, 68.42, 1.03, 1.12)],
         sockets=True, flat=.81)
    place(g, head("comb"), (13.95, 0, 69.91), size=.57)
    for z in (56.08, 65.0):
        limb(g, [(10.71 if z > 60 else 11.42, z, 1.1, 1.13),
                 (13.63, z+.16, .85, .94), (15.57, z, .91, 1.03)], flat=.78)
        for k in (-1, 1):
            coin(g, 15.27, k*.95, z, .84, k)
    for k in (-1, 1):
        g.tube([(11.04, 0, 71.93), (13.64, .5*k, 71.56),
                (13.85, 1.57*k, 71.1), (13.77, 1.68*k, 72.34),
                (13.38, 1.16*k, 72.73)], [.43, .31, .26, .22, .14])
    return g


def handles():
    side, front = ear(), smaller_ear()
    for k in (-1, 1):
        big = Casting("回首龙耳 · " + ("左" if k < 0 else "右"))
        place(big, side, (0, 0, 0), pi if k < 0 else 0)
        big.finish()
        small = Casting("颈部伏龙 · " + ("前" if k < 0 else "后"))
        place(small, front, (0, 0, 0), k*pi/2)
        small.finish()


def climbers():
    """The four corner dragons carry a pair of fluted, downward-pointing wings."""
    g = Casting("翼龙")
    limb(g, [(27.96, 30.11, .11, .25), (28.57, 31.02, .48, .63),
             (28.03, 31.8, .63, .82), (26.46, 31.35, .66, .87),
             (25.24, 32.03, .66, .86), (25.36, 33.44, .72, .94),
             (27.58, 34.76, .79, .98), (27.94, 36.95, 1.11, 1.18),
             (26.81, 39.39, 1.18, 1.2), (25.51, 41.44, 1.25, 1.32),
             (25.24, 43.35, 1.31, 1.38), (24.26, 45.15, .94, 1.07),
             (22.96, 46.89, .83, .86), (23.08, 48.88, .82, .81),
             (24.23, 49.89, .78, .83), (25.81, 49.56, .82, .82),
             (26.24, 48.06, .8, .85)], scales=True)
    mask = head("flower")
    a = -.81
    g.mesh([(26.54+.517*(x*cos(a)-z*sin(a)), .533*y, 48.64+.517*(x*sin(a)+z*cos(a)))
            for x, y, z in mask.verts], mask.faces)
    for z, x, root in [(43.46, 25.42, 20.12), (37.04, 28.18, 22.91)]:
        limb(g, [(root, z-.31, .89, 1.06), (root+1.78, z-.57, .97, 1.09),
                 (x-.3, z, .87, 1.12), (x+1.74, z+.47, .88, .83),
                 (x+2.44, z-1.44, .56, .68), (x+2.81, z-2.08, .56, .69),
                 (x+3.72, z-2.02, .5, .61)], flat=.56)
        for k in (-1, 1):
            coin(g, x, k*1.16, z, .89, k)
            coin(g, root+1.91, k*1, z-.34, .77, k)
            g.tube([(x+.34, 1.16*k, z+.75), (x-.61, 1.2*k, z+.84),
                    (x-1.25, 1.03*k, z-.57), (root+1.58, 1.04*k, z-.91)],
                   [.1, .16, .17, .046], n=9)
    for k in (-1, 1):
        limb(g, [(25.41, 43.07, .61, .42), (25.49, 41.97, .98, .49),
                 (26.97, 40.83, .82, .44), (28.27, 40.52, .81, .39),
                 (29.01, 39.66, .68, .31), (29.94, 39.06, .33, .23),
                 (30.63, 39.04, .068, .12)], y=k*1.08, flat=.55)
        for delta in (-.31, .23):
            g.tube([(25.38+delta, 1.47*k, 42.72), (25.98, 1.54*k, 41.72+delta),
                    (27.97, 1.46*k, 40.65+delta), (29.22, 1.36*k, 39.66+delta),
                    (30.12, 1.26*k, 39.16)], [.075, .124, .13, .11, .024], n=9)
    for i, sign_x in enumerate((-1, 1)):
        for j, sign_y in enumerate((-1, 1)):
            piece = Casting("攀附翼龙 · " + ("左", "右")[i] + ("前", "后")[j])
            place(piece, g, (0, 0, 0), atan2(sign_y*.804, sign_x))
            piece.finish()

def crown():
    """十组双层镂空莲瓣与立鹤。花瓣展开图和鹤的各截面均为目测设计，单位厘米。"""
    from mathutils.geometry import delaunay_2d_cdt

    lotus = Casting("双层莲瓣 · 镂空卷龙")

    def rounded(points, amount=.24):
        # Preserve the square turns of the scroll whilst rounding the arrises.
        p = [Vector(x) for x in points]
        for _ in range(2):
            p = [a.lerp(b, t) for a, b in zip(p, p[1:] + p[:1]) for t in (amount, 1-amount)]
        return p

    def petal_pattern():
        # Working coordinates: midrib at 0, flanks at ±3, root at 0, tip at 10.
        # Both faces are pierced by the *same* pattern. A bevel runs around
        # each opening, including the hooked returns under the dragon eyes.
        boundary = [(-3, y) for y in (9.8, 9.4, 9, 8, 7, 6, 5, 4, 3, 2, 1, .25, 0)]
        edge = boundary + [(0, 0)] + [(-x, y) for x, y in reversed(boundary)]
        edge += [(2.98, 9.97), (2.73, 10.06), (2.4, 10.05), (1.4, 10.03),
                 (.55, 10.15), (.18, 10.29), (0, 10.46), (-.18, 10.29),
                 (-.55, 10.15), (-1.4, 10.03), (-2.4, 10.05), (-2.73, 10.06), (-2.98, 9.97)]
        cutouts = [
            [(.29, .68), (2.47, .68), (2.47, 2.24), (1.82, 2.24), (1.82, 1.25),
             (.93, 1.25), (.9, 1.88), (.29, 1.88)],
            [(.29, 2.26), (1.34, 2.26), (1.34, 1.64), (1.56, 1.64), (1.56, 2.77),
             (.86, 2.77), (.87, 3.42), (1.51, 3.42), (1.51, 3.96), (.29, 3.96)],
            [(1.88, 2.62), (2.54, 2.62), (2.54, 4.06), (1.88, 4.06)],
            [(.29, 4.37), (1.58, 4.37), (1.58, 5.11), (.88, 5.11), (.88, 5.72), (.29, 5.72)],
            [(1.96, 4.49), (2.56, 4.49), (2.56, 6.12), (1.22, 6.12), (1.22, 5.51), (1.96, 5.51)],
            [(.29, 6.44), (1.29, 6.44), (1.29, 6.97), (.78, 6.97), (.78, 7.73),
             (1.95, 7.73), (1.95, 7.15), (1.68, 7.15), (1.68, 6.49),
             (2.56, 6.49), (2.56, 8.27), (.29, 8.27)],
            [(.29, 8.73), (1.44, 8.73), (1.44, 9.2), (.29, 9.58)],
            [(1.86, 8.73), (2.52, 8.73), (2.52, 9.47), (1.86, 9.47)],
        ]
        paths = [rounded(edge, .19)]
        for shape in cutouts:
            paths += [rounded(shape, .19), rounded([(-x, y) for x, y in reversed(shape)], .19)]
        points, loops = [], []
        for path in paths:
            loops.append(list(range(len(points), len(points)+len(path))))
            points.extend(path)
        # Additional internal points keep the curved faces smooth between cutouts.
        points.extend(Vector((x*.34, .25+y*.33)) for x in range(-8, 9) for y in range(30))
        coords, _, tris, old, _, regions = delaunay_2d_cdt(points, [], loops, 1, 1e-6)
        tris = [tuple(f) for f, ids in zip(tris, regions) if ids == [0]]
        active = sorted({i for tri in tris for i in tri})
        index = {j: i for i, j in enumerate(active)}
        reverse = {k: index[j] for j in active for k in old[j]}
        n = len(active)
        vertices = [(*coords[i], h) for h in (.222, -.222) for i in active]
        faces = [tuple(index[i] for i in tri) for tri in tris]
        faces += [tuple(n+i for i in reversed(tri)) for tri in faces]
        for j, loop in enumerate(loops):
            prev = [reverse[i] for i in loop]
            path = paths[j]
            directions = []
            for a, b, c in zip(path[-1:]+path[:-1], path, path[1:]+path[:1]):
                unit = ((b-a).normalized()+(c-b).normalized()).normalized()
                directions.append(Vector((unit.y, -unit.x)) * (-1 if j else 1))
            for bevel, h in ((.037, .197), (.054, .148), (.054, -.148), (.037, -.197), (0, -.222)):
                if bevel:
                    curr = list(range(len(vertices), len(vertices)+len(loop)))
                    vertices += [(*(p+d*bevel), h) for p, d in zip(path, directions)]
                else:
                    curr = [reverse[i]+n for i in loop]
                for i in range(len(loop)):
                    faces.append((prev[i-1], prev[i], curr[i], curr[i-1]))
                prev = curr
        return vertices, faces

    flat, cut = petal_pattern()
    for idx in range(10):
        a = idx*pi/5
        # Unequal axes of the mouth; side petals reach a little further.
        sx, sy = cos(a), sin(a)
        for inner in (0, 1):
            spring = Vector(((14.15-1.46*inner)*sx, (11.29-1.43*inner)*sy, 90.18))
            angle = a + .105*sin(2*a)
            radial = Vector((cos(angle), sin(angle), 0))
            across = Vector((-sin(angle), cos(angle), 0))
            reach = 13.33 - 1.50*sy*sy - .44*inner
            height = 8.61 + 1.23*inner + .14*cos(3*a)

            def bend(x, y, h):
                # A flared, shallowly channelled leaf with a kicked-up tip.
                t, u = y*.10, x/3
                s = .20*t+.93*t*t-.13*t**3
                z = 1.68*t-.49*t*t-.19*t**3
                z += .042*exp(-((t-.74)/.15)**2) + .053*exp(-((t-1.04)/.098)**2)
                width = (2.23+2.13*t+.66*t*t-.21*inner)*(1+.05*sy*sy)
                slope = atan2(height*(1.68-.98*t-.57*t*t), reach*(.20+1.86*t-.39*t*t))
                lift = h + (.055+.34*t)*u*u
                return (spring + radial*(reach*s-sin(slope)*lift) + across*(width*u)
                        + Vector((0, 0, height*z+cos(slope)*lift)))

            lotus.mesh([bend(*pt) for pt in flat], cut)
            for side in (-1, 1):
                # Central vein and the fine edge of the border on each face.
                for x in (0, -2.82, 2.82):
                    lotus.tube([bend(x, .24+i*.34, side*.20) for i in range(29)],
                               .075 if x == 0 else .056, n=7, steps=1)
    lotus.finish(lid)

    crane = Casting("盖顶 · 振翅立鹤")

    # Low oval seat under the bird; both feet land on the curved platform.
    def seat(scale, z):
        def square_arc(x):
            return copysign(abs(x)**.63, x)
        return [(6.3*scale*square_arc(u), 5.4*scale*square_arc(v), z) for u, v in circle(112)]

    crane.loft([seat(r, z) for r, z in (
        (.95, 90.38), (1, 90.53), (1, 90.63), (.99, 90.69), (.95, 90.72), (.925, 90.75),
        (.917, 90.83), (.90, 90.88), (.83, 90.93), (.63, 91.05), (.38, 91.14), (.2, 91.18),
        (.07, 91.19))])

    # One continuous loft, from the short fan of tail feathers over the back
    # and curved neck to the crown. Each section spans the dorsal & ventral
    # contours in profile; the fifth ordinate is the semi-width across the bird.
    bird = [
        (-5.57, 102.41, -5.48, 102.23, .40),
        (-5.41, 102.52, -5.15, 102.09, .87),
        (-4.92, 102.77, -4.53, 102.00, 1.19),
        (-4.03, 103.52, -3.57, 101.96, 1.46),
        (-3.35, 104.61, -2.58, 102.09, 1.54),
        (-2.66, 105.64, -1.52, 102.30, 1.64),
        (-1.76, 106.23, -.56, 102.32, 1.85),
        (-.61, 106.55, .71, 102.25, 2.17),
        (.87, 106.74, 2.23, 102.28, 2.30),
        (2.18, 106.93, 3.81, 102.83, 2.12),
        (3.15, 107.34, 5.11, 103.86, 1.80),
        (3.75, 107.96, 5.93, 105.24, 1.48),
        (4.04, 108.58, 6.31, 106.88, 1.22),
        (4.19, 109.58, 6.03, 108.98, .912),
        (4.32, 110.92, 5.84, 110.83, .76),
        (4.37, 112.67, 5.75, 112.54, .69),
        (4.60, 114.23, 5.95, 113.83, .674),
        (5.11, 115.39, 6.49, 114.65, .73),
        (5.84, 116.19, 7.02, 115.10, .74),
        (6.68, 116.68, 7.44, 115.12, .82),
        (7.33, 116.91, 7.85, 114.95, .91),
        (7.90, 117.00, 8.22, 114.87, .98),
        (8.34, 116.91, 8.58, 114.88, .91),
        (8.79, 116.64, 8.92, 114.97, .71),
        (9.09, 116.22, 9.18, 115.10, .48),
        (9.32, 115.91, 9.31, 115.24, .30)]
    rows = []
    for x1, z1, x2, z2, width in spline(bird, 6):
        ring = []
        for u, v in circle(72):
            x = .5*((1+u)*x1 + (1-u)*x2)
            z = .5*((1+u)*z1 + (1-u)*z2)
            # The tail feathers are suggested in the casting by shallow flutes.
            z -= .078*max(0, (-x-2.42)/3.18)*u*(.5+.5*cos(v*4.5*pi))
            # Lengthen the narrow upright part of the neck toward the breast.
            z -= .74*max(0, min(1, (114-z)/5))*max(0, min(1, (x-1.8)/3))
            ring.append((x, v*width, z))
        rows.append(ring)
    crane.loft(rows)

    # The short dark line between the two mandibles is a real air gap.
    for upper in (True, False):
        ridge = [(8.88, 115.59, .44, .35), (9.44, 115.60, .38, .268),
                 (10.16, 115.53, .297, .227), (11.8, 115.34, .24, .19),
                 (12.88, 115.16, .212, .181), (13.27, 115.02, .19, .162),
                 (13.47, 114.84, .133, .118), (13.52, 114.63, .047, .043)] if upper else [
                 (8.85, 115.21, .33, .24), (9.35, 115.18, .344, .184),
                 (10.12, 115.12, .26, .131), (11.68, 114.92, .203, .103),
                 (12.87, 114.69, .16, .089), (13.30, 114.53, .051, .043)]
        crane.tube([(x, 0, z) for x, z, _, _ in ridge],
                   [(w, h) for _, _, w, h in ridge], axis=(0, 1, 0), n=24, steps=6)

    for sign in (-1, 1):
        def mirror(x, y, z):
            return (x, sign*y, z)

        # Slightly proud cast eye, recessed margin and a tapered upper eyelid.
        crane.ball(mirror(8.26, .922, 116.03), (.193, .098, .176))
        crane.tube([mirror(8.26+.268*u, .911-.039*u, 116.03+.24*v) for u, v in circle(40)],
                   .052, n=10, steps=1, loop=True)
        crane.tube([mirror(7.79, .886, 116.14), mirror(8.12, .889, 116.33),
                    mirror(8.46, .83, 116.29), mirror(8.77, .724, 116.09),
                    mirror(9.16, .432, 115.82)], [.014, .054, .058, .044, .016], n=10, steps=6)

        # Narrow metatarsus, hock, broadening into the thigh. Staggered stance.
        dx = .36*sign
        leg = [(.51+dx, 1.22, 91.04, .31), (.55+dx, 1.21, 91.47, .269),
               (.49+dx, 1.19, 92.38, .212), (.19+dx, 1.13, 96.03, .198),
               (.015+dx, 1.12, 98.00, .244), (-.01+dx, 1.11, 98.56, .306),
               (.09+dx, 1.08, 99.01, .32), (.66+dx*.8, 1.05, 100.22, .432),
               (1.39+dx*.48, 1.01, 101.68, .63), (1.87, .95, 102.61, .78),
               (2.25, .86, 103.46, .67)]
        crane.tube([mirror(x, y, z) for x, y, z, _ in leg],
                   [r for _, _, _, r in leg], n=26, steps=5)
        crane.ball(mirror(.66+dx, 1.22, 91.18), (.59, .36, .194))
        for spread in (-1, 0, 1):
            length = 2.56-.59*abs(spread)
            claw = [mirror(.63+dx+length*t, 1.22+spread*t*.94, 91.21-.139*t*t)
                    for t in (0, .34, .64, .91, 1)]
            crane.tube(claw, [.144, .126, .108, .081, .033], n=12)
        crane.tube([mirror(.58+dx, 1.22, 91.20), mirror(-.22+dx, 1.31, 91.16),
                    mirror(-.83+dx, 1.47, 91.10)], [.15, .095, .029], n=12)

        # Curved leading edge, angular bend, then a nearly square, slightly
        # upturned wing tip. Quill marks are sculpted into the wing itself.
        wing = [
            (.93, 2.26, 106.34, -1.64, 103.86, .52),
            (1.64, 2.63, 106.53, -1.74, 103.88, .72),
            (2.28, 2.65, 106.72, -1.77, 104.12, .76),
            (3.09, 2.21, 107.31, -1.79, 104.47, .65),
            (3.74, 1.52, 108.17, -1.93, 105.16, .54),
            (4.44, .81, 109.21, -2.08, 106.30, .47),
            (5.01, .17, 109.84, -2.30, 107.06, .40),
            (5.53, -.46, 109.95, -2.62, 107.43, .35),
            (6.19, -1.27, 109.83, -3.01, 107.49, .32),
            (7.42, -2.49, 109.70, -3.55, 107.40, .274),
            (8.22, -3.12, 109.76, -3.81, 107.37, .264),
            (8.58, -3.36, 109.90, -3.95, 107.33, .25),
            (8.68, -3.43, 109.92, -3.99, 107.32, .218),
            (8.78, -3.52, 109.85, -4.02, 107.36, .087)]
        rows = []
        for y, x1, z1, x2, z2, width in spline(wing, 15):
            length = hypot(z1-z2, x1-x2)
            ring = []
            for u, v in circle(72):
                along = .5*(1+u)
                x = x2+(x1-x2)*along
                z = z2+(z1-z2)*along
                arc = y + .59*(1-u*u) - .48*u
                radius = width
                if 1.85 < arc < 5.42:
                    radius += (.082*cos((arc-2.32)*2*pi/.637)-.025)*sin((arc-1.85)*pi/3.57)**.50
                if 5.4 < y < 8.68:
                    radius += .02*sin(pi*(y-5.4)/3.28)*cos(3.5*pi*u)
                offset = copysign(abs(v)**.72, v)*radius
                ring.append(mirror(x+offset*(z1-z2)/length, y, z-offset*(x1-x2)/length))
            rows.append(ring)
        crane.loft(rows)
    crane.finish(lid)



def camera(name, location, target, span):
    data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, data)
    scene.collection.objects.link(cam)
    cam.location = location
    cam.rotation_euler = (Vector(target)-Vector(location)).to_track_quat("-Z", "Y").to_euler()
    data.type, data.ortho_scale = "ORTHO", span
    return cam


def studio():
    center = (0, 0, .581)
    main = camera("全器 · 主视角", (1.53, -3.78, 1.16), center, 1.373)
    camera("双层莲瓣 · 鹤", (1.97, -2.52, 1.446), (0, 0, .996), .658)
    camera("龙耳 · 蟠龙纹", (-2.4, -2.05, 1.09), (-.1, 0, .586), .61)
    camera("翼龙 · 卷尾兽", (1.34, -2.92, .697), (0, 0, .257), .715)
    camera("斜望 · 双足", (2.46, -3.15, 1.14), center, 1.373)
    scene.camera = main
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 18 if PREVIEW else 72
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.resolution_x = 1050 if PREVIEW else 1800
    scene.render.resolution_y = 1400 if PREVIEW else 2400
    studio_lighting(scene, main, center, power=28)
    # A narrower key and grazing rim pick up the ribs of the openwork.
    for name, width, height, energy in (("侧窗主光", .43, .63, 1.08),
                                         ("墙面反光", .72, .85, .54),
                                         ("背侧轮廓光", .51, .63, 2.56)):
        light = bpy.data.lights[name]
        light.size *= width
        light.size_y *= height
        light.energy *= energy
    for node in scene.world.node_tree.nodes:
        if node.type == "BACKGROUND" and node.inputs["Strength"].default_value > 1:
            node.inputs["Strength"].default_value = 1.19
    bpy.ops.mesh.primitive_plane_add(size=180, location=(0, 0, -.0001))
    floor = bpy.context.object
    floor.name = "展台 · 暖灰"
    mat = bpy.data.materials.new("素面 · 哑光")
    mat.diffuse_color = (.73, .72, .665, 1)
    mat.roughness = .95
    floor.data.materials.append(mat)
    configure_preview(scene, main, center, distance=1.63, strength=1.25, rotation=1.22)
    save_exhibit(scene, OUT / STEM, build_only="--build-only" in sys.argv)


vessel()
supporters()
handles()
climbers()
crown()
studio()
