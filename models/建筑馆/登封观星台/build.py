"""登封观星台 · WorldForge 建筑馆。+Y 向北，单位米。尺寸依据见同目录说明。"""

import sys
from array import array
from math import cos, radians, sin, sqrt, pi, tau
from pathlib import Path
from random import Random

MODEL_DIR = Path(__file__).resolve().parent
ROOT = next(p for p in MODEL_DIR.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(ROOT))
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:], defaults=[["--build-only"]]))

from mathutils import Vector
from shared.blender.exhibit import configure_preview, save_exhibit

OUT = ROOT / "output" / MODEL_DIR.relative_to(ROOT)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene["exhibit_title"] = "登封观星台 · 河南告成"
scene["source_note"] = "现存外观艺术概括。台体高 9.46 m，通高 12.62 m，石圭长 31.19 m。"
rng = Random(1276)
DECK, HEIGHT, LENGTH = 9.46, 12.62, 31.19
TOP, BASE = 4.16, 8.18       # 半宽
BACK = 2.04                  # 凹槽南壁
START = BACK + .36           # 石圭南端
END = START + LENGTH


def collection(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


main = collection("一 · 夯土台包砖与凹槽")
steps = collection("二 · 双踏道与石压顶")
rooms = collection("三 · 顶室与横梁")
tiles = collection("四 · 灰瓦与檐饰")
rule = collection("五 · 石圭")
yard = collection("六 · 地坪")
studio = collection("摄影")


def palette(colors):
    return [tuple((v / 255) ** 2.2 for v in bytes.fromhex(c)) for c in colors.split()]


brick = palette("726d65 81776c 666361 797471 736d67 7b746a 7f7c75 726f6b 797670 67645f")
aged = palette("56534e 585553 696764 5a544e 736759 6b6662 67635c 56534d 817465")
room = palette("97826c a18b75 918475 8d7a6a 9a876f 947f6a 867865 a9927c")
pave = palette("928879 877c6d 837d74 918b80 776e62 80796b 968774 706b62")
stone = palette("a3917b 928677 998f81 b6a996 9e907d b3a288")
red = palette("ac8067 bd947f b48770 b28b73 ad8067 a67a66")
slate = palette("504e49 676158 524f4a 5b5851 56544e 69655c 5d5650")
wood = palette("503528 593d30 4e3425 674535")
mortar, dark, patina = palette("746b5d 272722 5c644d")


def shade(c, scale):
    return tuple(v * scale for v in c)


def sample(colors):
    return shade(rng.choice(colors), rng.uniform(.90, 1.12))


def runoff(node, link, position, texture, surface):
    """在两处北向吐水首下做窄长湿痕。衰减随空间位置连续变化，跨越砖缝。"""
    def vector(op, x, source, value=None):
        n = node("VectorMath", x, -915)
        n.operation = op
        link(source, n.inputs[0])
        if value is not None:
            n.inputs[1].default_value = value
        return n.outputs["Value" if op == "LENGTH" else "Vector"]

    def scalar(op, x, y, source, other):
        n = node("Math", x, y)
        n.operation = op
        link(source, n.inputs[0])
        if isinstance(other, float):
            n.inputs[1].default_value = other
        else:
            link(other, n.inputs[1])
        return n.outputs[0]

    folded = vector("ABSOLUTE", -1570, position)
    offset = vector("SUBTRACT", -1360, folded, (6.75, 7.79, 1.72))
    scaled = vector("MULTIPLY", -1150, offset, (6.2, .87, .32))
    dist = vector("LENGTH", -940, scaled)
    uneven = scalar("MULTIPLY", -1120, -675, texture, 1.33)
    edge = scalar("ADD", -710, -645, dist, uneven)
    falloff = node("MapRange", -485, -665)
    falloff.interpolation_type = "SMOOTHERSTEP"
    for socket, value in zip(falloff.inputs[1:5], (.76, 1.87, .93, 0)):
        socket.default_value = value
    link(edge, falloff.inputs[0])
    xyz = node("SeparateXYZ", -1050, -1210)
    link(position, xyz.inputs[0])
    north = scalar("GREATER_THAN", -805, -1160, xyz.outputs["Y"], 7.4)
    below = scalar("LESS_THAN", -805, -1350, xyz.outputs["Z"], 2.003)
    area = scalar("MULTIPLY", -515, -1175, north, below)
    strength = scalar("MULTIPLY", -265, -738, area, falloff.outputs[0])
    damp = node("MixRGB", -128, 486)
    damp.blend_type = "MULTIPLY"
    damp.inputs[2].default_value = (.235, .295, .19, 1)
    link(strength, damp.inputs[0])
    link(surface, damp.inputs[1])
    return damp.outputs[0]


def mineral(drainage=False):
    """以面属性传入砖石原色，纹理按实际尺寸连续跨缝。"""
    mat = bpy.data.materials.new("踏道 · 吐水首下的渍痕" if drainage else "柴烧青砖与石材 · 侵蚀、泛碱和砂眼")
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = .81
    bsdf.inputs["Specular IOR Level"].default_value = .29

    def node(kind, x, y):
        n = nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    base = node("Attribute", -1190, 645)
    base.attribute_name = "原色"
    pos = node("TexCoord", -1600, 175)
    color = base.outputs["Color"]
    previous = weather = None
    for i, (scale, contrast, a, b) in enumerate((
        (.69, .14, (.52, .52, .53), (1.27, 1.24, 1.21)),
        (4.85, .16, (.66, .65, .64), (1.33, 1.33, 1.32)),
        (57, .17, (.41, .40, .37), (1.62, 1.63, 1.65)),
    )):
        y = 370 - i * 360
        noise = node("TexNoise", -1350, y)
        link(pos.outputs["Object"], noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = scale
        noise.inputs["Detail"].default_value = 5.2 - i * 1.6
        noise.inputs["Roughness"].default_value = .72
        ramp = node("ValToRGB", -1110, y)
        lo, hi = ramp.color_ramp.elements
        lo.position, hi.position = .50 - contrast, .50 + contrast
        lo.color, hi.color = (*a, 1), (*b, 1)
        link(noise.outputs[0], ramp.inputs[0])
        mix = node("MixRGB", -790 + i * 200, 620)
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = .83
        link(color, mix.inputs[1])
        link(ramp.outputs[0], mix.inputs[2])
        color = mix.outputs[0]
        if i == 1:
            weather = noise.outputs[0]
        if i:
            bump = node("Bump", -720 + i * 210, -140 * i)
            bump.inputs["Strength"].default_value = .55 if i == 1 else .48
            bump.inputs["Distance"].default_value = .025 if i == 1 else .005
            link(noise.outputs[0], bump.inputs["Height"])
            if previous is not None:
                link(previous, bump.inputs["Normal"])
            previous = bump.outputs[0]
    if drainage:
        color = runoff(node, link, pos.outputs['Object'], weather, color)
        bsdf.location.x += 280
        nodes.get('Material Output').location.x += 280
    link(color, bsdf.inputs["Base Color"])
    link(previous, bsdf.inputs["Normal"])
    return mat


MATERIAL = mineral()
STAIR_MATERIAL = mineral(drainage=True)
BOX_FACES = [(3, 2, 1, 0), (4, 5, 6, 7)] + [
    (i, (i+1) % 4, (i+1) % 4+4, i+4) for i in range(4)]


class Masonry:
    """按构件组批，砖石独立成体，保留砖角微倒棱和原色。"""

    def __init__(self, layer):
        self.layer = layer
        self.vertices, self.faces, self.colors = [], [], array("f")

    def add(self, points, faces, color):
        start = len(self.vertices)
        self.vertices.extend(points)
        for face in faces:
            self.faces.append(tuple(start + i for i in face))
            self.colors.extend(color)

    def finish(self, label, bevel=.0035):
        mesh = bpy.data.meshes.new(label)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.materials.append(STAIR_MATERIAL if self.layer == steps else MATERIAL)
        tint = mesh.attributes.new("原色", "FLOAT_VECTOR", "FACE")
        tint.data.foreach_set("vector", self.colors)
        mesh.update()
        obj = bpy.data.objects.new(label, mesh)
        self.layer.objects.link(obj)
        if bevel:
            edge = obj.modifiers.new("磨损的棱角", "BEVEL")
            edge.width, edge.segments, edge.use_clamp_overlap = bevel, 1, False
        self.__init__(self.layer)
        return obj

    def block(self, points, color):
        # 四角依次绕行，再给出上口四角。允许各砌面带收分、斜度。
        p = list(map(Vector, points))
        if (p[1]-p[0]).cross(p[3]-p[0]).dot(p[4]-p[0]) < 0:
            p = [p[i] for i in (0, 3, 2, 1, 4, 7, 6, 5)]
        self.add(p, BOX_FACES, color)

    def box(self, x0, x1, y0, y1, z0, z1, c):
        self.block([(x, y, z) for z in (z0, z1)
                    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], c)

    def cylinder(self, a, b, r, c, n=16, end=None):
        axis = (Vector(b) - Vector(a)).normalized()
        u = axis.orthogonal().normalized()
        v = axis.cross(u)
        points = [Vector(q) + radius * (u*cos(t*tau/n) + v*sin(t*tau/n))
                  for q, radius in ((a, r), (b, r if end is None else end)) for t in range(n)]
        fs = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
        fs += [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
        self.add(points, fs, c)


def section(batch, point, a, b, front, rear, low, high, color):
    batch.block([point(s, d, z) for z in (low, high)
                 for s, d in ((a, front), (b, front), (b, rear), (a, rear))], color)


def value(limit, z):
    return limit(z) if callable(limit) else limit


def segments(width, pitch, half):
    """半砖错缝，头尾小于三分之一砖宽的段并入相邻块。"""
    cuts = [0]
    edge = pitch * (.52 if half else 1)
    while edge < width - .36 * pitch:
        cuts.append(edge / width)
        edge += pitch * rng.uniform(.86, 1.12)
    cuts.append(1)
    return zip(cuts, cuts[1:])


def wall(batch, point, left, right, bottom, top, colors=brick,
         depth=.115, length=.34, height=.077, rows=None):
    """s 沿墙长，d 向墙心，z 为标高或相对踏道坡面的高度。"""
    rows = rows or max(1, round((top-bottom)/height))
    for i in range(rows):
        z0 = bottom + i * (top-bottom)/rows
        z1 = bottom + (i+1) * (top-bottom)/rows
        mid = (z0+z1)/2
        width = value(right, mid) - value(left, mid)
        if width < .015:
            continue

        def place(t, depth, level):
            start, end = value(left, level), value(right, level)
            return point(start + t * (end-start), depth, level)

        section(batch, place, .008/width, 1-.008/width, .013, depth-.012,
                z0-.001, z1+.001, shade(mortar, .79))
        gap = .0034 / width
        for a, b in segments(width, length, i % 2):
            tint = sample(colors)
            p = place((a+b)*.5, 0, mid)
            if p[2] < .58:
                tint = shade(tint, .61 + .66*p[2])
            if p[1] > 7 and abs(abs(p[0])-6.75) < rng.uniform(.035, .21) and p[2] < 2:
                tint = shade(tint, rng.uniform(.92, .99))
            inset = rng.uniform(-.004, .006)
            if colors is aged and rng.random() < .062:
                inset = .010
                tint = shade(tint, .46)
            section(batch, place, a+gap, b-gap, inset, depth+rng.uniform(-.003, .003),
                    z0+.0024, z1-.0024, tint)


def core(z):
    return TOP + (DECK-z)*.22


def outside(z):
    return BASE - .22*z


def slot(z):
    return .432 + .245*z/DECK


def paving(batch, x0, x1, y0, y1, z, colors, w=.45, h=.435):
    rows = max(1, round((y1-y0)/h))
    for i in range(rows):
        ys = y0+i*(y1-y0)/rows
        ye = y0+(i+1)*(y1-y0)/rows
        for a, b in segments(x1-x0, w, i % 2):
            batch.box(x0+a*(x1-x0)+.005, x0+b*(x1-x0)-.005, ys+.004, ye-.004,
                      z-.103, z-rng.uniform(0, .007), sample(colors))


def platform():
    b = Masonry(main)
    for k, side in ((-1, "西"), (1, "东")):
        # 北面双翼和凹槽内的砖逐层收分，南壁垂直。
        wall(b, lambda s, d, z: (k*s, core(z)-d, z),
             slot, core, 0, DECK-.095, aged)
        wall(b, lambda s, d, z: (k*(slot(z)+d), s, z),
             BACK, lambda z: core(z)-.115, 0, DECK-.095, aged)
        wall(b, lambda s, d, z: (k*(core(z)-d), s, z),
             lambda z: -core(z)+.115, lambda z: core(z)-.115, 0, DECK-.095)
        b.finish(side+"侧台面与槽壁")
    wall(b, lambda s, d, z: (s, BACK-d, z), lambda z: -slot(z)-.115, lambda z: slot(z)+.115,
         0, DECK-.095, aged)
    wall(b, lambda s, d, z: (s, -core(z)+d, z), lambda z: -core(z), core, 0, DECK-.095)
    b.finish("南壁及凹槽直壁")
    for x0, x1, y0, y1 in ((-TOP, TOP, -TOP, BACK), (-TOP, -slot(DECK), BACK, TOP),
                            (slot(DECK), TOP, BACK, TOP)):
        b.box(x0, x1, y0, y1, DECK-.21, DECK-.067, mortar)
        paving(b, x0, x1, y0, y1, DECK, pave)
    for k in (-1, 1):
        for a, c in segments(TOP-slot(DECK), .61, False):
            b.box(k*(slot(DECK)+a*(TOP-slot(DECK))+.003), k*(slot(DECK)+c*(TOP-slot(DECK))-.003),
                  TOP-.11, TOP+.069, DECK-.12, DECK-.018, sample(brick))
        for a, c in segments(2*TOP, .59, False):
            b.box(k*(TOP-.09), k*(TOP+.066), -TOP+2*TOP*a+.004, -TOP+2*TOP*c-.004,
                  DECK-.12, DECK-.018, sample(brick))
    b.finish("露台铺地与叠涩", .005)


def coping(b, frame, a, c, height):
    """红石封顶截面由三层窄条组成，中脊略拱。"""
    for f0, f1 in segments(c-a, .93, False):
        s0, s1 = a+f0*(c-a)+.004, a+f1*(c-a)-.004
        tint = sample(red)
        for z0, z1, lo, hi in (
            (height-.112, height-.061, -.038, .364),
            (height-.061, height-.024, -.014, .34),
            (height-.024, height, .05, .276),
        ):
            section(b, frame, s0, s1, lo, hi, z0, z1, tint)


def parapet(b, frame, a, c, base=0):
    wall(b, frame, a, c, base, base+.945, depth=.326, rows=13)
    for u, v in segments(c-a, .40, False):
        section(b, frame, a+u*(c-a)+.003, a+v*(c-a)-.003,
                -.045, .325, base-.06, base+.046, sample(aged))
    coping(b, frame, a, c, base+1.05)


def spout(b, x, y, z, direction):
    # 石质吐水首。窄口，两颊、眉弓及额脊略凸。
    def face(s, d, h):
        return x+s, y+d*direction, z+h

    section(b, face, -.159, .159, -.19, .191, -.085, .11, sample(stone))
    section(b, face, -.129, .129, .15, .267, -.068, .013, sample(stone))
    section(b, face, -.094, .094, .21, .27, -.037, .002, dark)
    section(b, face, -.136, .136, .165, .283, .002, .055, sample(stone))
    for sign in (-1, 1):
        for dx, dz, radius in ((.108, .064, .052), (.056, .035, .026)):
            p = face(sign*dx, .186, dz)
            b.cylinder(p, face(sign*dx, .251, dz), radius, sample(stone), 10, radius*.67)
        b.cylinder(face(.11*sign, .10, .11), face(.089*sign, .215, .095),
                   .037, sample(stone), 8)
    b.cylinder(face(0, -.05, .11), face(0, .22, .089), .036, sample(stone), 9)


def stairways():
    b = Masonry(steps)
    h1, h2 = 2.04, 7.54
    first, second = core(h1), core(h2)
    entry, gap = 1.97, .976
    for k, side in ((-1, "西"), (1, "东")):
        # 每一段的参数 s 顺上行方向，d 由外向内。弯折处留方形平台。
        north = lambda s, d, z: (k*s, outside(z)-d, z)
        flank = lambda s, d, z: (k*(outside(z)-d), -s, z)
        south = lambda s, d, z: (-k*s, -outside(z)+d, z)
        flights = (
            (north, entry, first, 0, h1, 13, 1.73, outside(h1)),
            (flank, -first, second, h1, h2, 34, -outside(h1)+.326, outside(h2)-.326),
            (south, -second, -gap, h2, DECK, 12, -outside(h2), 0),
        )
        for frame, a, c, z0, z1, count, start, stop in flights:
            def running(z):
                return a+(c-a)*(z-z0)/(z1-z0)

            def pitched(s, d, h):
                return frame(s, d, h+z0+(z1-z0)*(s-a)/(c-a))

            def bottom(s, d, h):
                return frame(s, d, h+z0)

            def top(s, d, h):
                return frame(s, d, h+z1)

            if frame is flank:
                left = lambda z: -outside(z)+.326
                right = lambda z: outside(z)-.326
            elif frame is north:
                left, right = entry, outside
            else:
                left, right = lambda z: -outside(z), 0
            if z0:
                wall(b, frame, left, right, 0, z0, depth=.329)
            wall(b, frame, running, right, z0, z1, depth=.329)
            # 两处平折的端墙也随台身内收。
            for func, s0, s1 in ((bottom, start, a), (pitched, a, c), (top, c, stop)):
                def correct(s, d, h):
                    if func is not pitched:
                        u = (s-s0)/(s1-s0)
                        if func is bottom and frame is not north:
                            s += .22*h*(1-u)
                        if func is top and frame is not south:
                            s -= .22*h*u
                    return func(s, d, h)

                parapet(b, correct, s0, s1)
            for j in range(count):
                t = a+(c-a)*j/count
                e = a+(c-a)*(j+1)/count
                z = z0+(z1-z0)*(j+1)/count
                h = (z1-z0)/count
                section(b, frame, t, e+.002, .311, 1.957, max(-.04, z-h-.06), z, sample(pave))
                section(b, frame, t-.014, t+.058, .318, 1.941, z-.051, z+.003, sample(stone))
        for h, direction in ((h1, 1), (h2, -1)):
            inner, outer = core(h), outside(h)-.313
            b.box(k*inner, k*outer, direction*inner, direction*outer, h-.26, h-.055, mortar)
            paving(b, *sorted([k*inner, k*outer]), *sorted([direction*inner, direction*outer]),
                   h, pave, .39, .39)
        spout(b, k*6.75, outside(h1), h1-.03, 1)
        spout(b, k*5.42, -outside(h2), h2-.03, -1)
        parapet(b, lambda s, d, h: (k*(TOP-d), s, DECK+h), -TOP+.326, 1.88)
        parapet(b, lambda s, d, h: (k*s, -TOP+d, DECK+h), gap, TOP)
        b.finish(side+" · 三折踏道、石吐水与女儿墙", .0038)
    b.box(-gap, gap, -outside(DECK)+.31, -TOP, DECK-.25, DECK-.066, mortar)
    paving(b, -gap, gap, -outside(DECK)+.31, -TOP, DECK, pave)
    b.finish("南面入口")


def arch(b, frame, a, c, center, sill, spring, r):
    """砖券按辐射线砌挑，窗洞内外贯通。"""
    depth = .317
    outer = r+.116
    crown = spring+outer
    wall(b, frame, a, c, DECK, sill-.065, room, depth)
    wall(b, frame, a, center-outer, sill-.065, spring, room, depth)
    wall(b, frame, center+outer, c, sill-.065, spring, room, depth)
    wall(b, frame, a, lambda z: center-sqrt(max(0, outer**2-(z-spring)**2)),
         spring, crown, room, depth)
    wall(b, frame, lambda z: center+sqrt(max(0, outer**2-(z-spring)**2)), c,
         spring, crown, room, depth)
    wall(b, frame, a, c, crown, 11.541, room, depth)
    for k in (-1, 1):
        wall(b, frame, center+k*r if k > 0 else center-outer,
             center+outer if k > 0 else center-r, sill, spring, stone, depth)
    section(b, frame, center-outer, center+outer, -.032, depth+.018, sill-.065, sill, sample(stone))
    for j in range(17):
        lo, hi = pi*j/17+.005, pi*(j+1)/17-.005
        b.block([frame(center+rad*cos(t), d, spring+rad*sin(t))
                 for d in (-.019, depth)
                 for rad, t in ((r, lo), (outer, lo), (outer, hi), (r, hi))], sample(stone))


EAVE, RIDGE = 11.58, 3.01


def roofline(y):
    t = abs(y-RIDGE)/1.36
    return EAVE + .67*(1-t) - .067*sin(pi*t)


def chambers():
    b = Masonry(rooms)
    recess = slot(DECK)
    for k in (-1, 1):
        front = lambda s, d, z: (k*s, TOP-d, z)
        inner = lambda s, d, z: (k*(recess+d), s, z)
        outer = lambda s, d, z: (k*(TOP-d), s, z)
        arch(b, front, recess, TOP, 2.43, 10.366, 10.976, .279)
        arch(b, inner, 1.87, TOP-.317, 2.58, 10.28, 10.954, .247)
        wall(b, outer, 1.87, TOP-.317, DECK, 11.54, room, .316)
        for face in (inner, outer):
            wall(b, face, 1.87, TOP, 11.54, 11.63, room, .31)
            wall(b, face, lambda z: 1.87+1.114*(z-11.63)/.513,
                 lambda z: TOP-1.114*(z-11.63)/.513, 11.63, 12.143, room, .31)
        section(b, front, recess-.02, TOP+.032, -.043, .347, 11.50, 11.588, sample(room))
        for y in (1.94, 3.03, 4.02):
            b.cylinder((k*(recess+.149), y, roofline(y)-.228),
                       (k*(TOP-.156), y, roofline(y)-.228), .096, sample(wood))
        b.box(k*recess, k*TOP, 1.91, 2.079, 11.35, 11.548, sample(wood))
        for j in range(14):
            x = k*(1.05+j*.21)
            b.cylinder((x, 1.681, EAVE-.121), (x, RIDGE, 12.064), .049, sample(wood), 12)
            b.cylinder((x, 4.336, EAVE-.121), (x, RIDGE, 12.064), .049, sample(wood), 12)
        b.box(k*(recess+.09), k*(recess+.31), 2.439, 2.719, 10.289, 10.332, dark)
    b.cylinder((-.942, 2.58, 10.311), (.942, 2.58, 10.311), .039, dark, 24)
    b.finish("明代增建小室 · 券窗与横梁", .0032)


def roof():
    b = Masonry(tiles)
    # 瓦面分垄、分节铺设，板瓦下凹，合瓦起筒。
    span, count = 4.19, 40
    pitch = span*2/count

    def tile(x, center, radius, y0, y1, lift, invert, tint):
        for j in range(8):
            def edge(i, height):
                t = (i/8-.5) * pi
                return x+center+radius*sin(t), lift+height+invert*cos(t)

            a, da = edge(j, 0)
            c, dc = edge(j+1, 0)
            b.block([(u, y, roofline(y)+h+off+(0 if y == y0 else .008))
                     for off in (-.019, 0)
                     for u, y, h in ((a, y0, da), (c, y0, dc), (c, y1, dc), (a, y1, da))], tint)
    for direction in (-1, 1):
        end = RIDGE+1.36*direction
        for j in range(8):
            a, c = RIDGE+direction*j*.17, RIDGE+direction*(j+1)*.17
            b.block([(x, y, roofline(y)+dz) for dz in (-.11, -.023)
                     for x, y in ((-span, a), (span, a), (span, c), (-span, c))], sample(wood))
        for i in range(count+1):
            x = -span+i*pitch
            for j in range(8):
                y0, y1 = RIDGE+direction*j*.17, RIDGE+direction*((j+1)*.17+.006)
                tile(x, 0, .057, y0, y1, .047, .059, sample(slate))
                if i < count:
                    tile(x, pitch*.5, .087, y0, y1, .038, -.042, sample(slate))
            yc = end+direction*.028
            b.cylinder((x, end, EAVE+.02), (x, yc, EAVE+.02), .066, sample(slate))
            b.cylinder((x, yc, EAVE+.02), (x, yc+direction*.01, EAVE+.02), .048, sample(brick))
            for t in range(6):
                u, h = x+.028*cos(t*tau/6), EAVE+.02+.028*sin(t*tau/6)
                b.cylinder((u, yc, h), (u, yc+direction*.018, h), .012, sample(slate), 8, .009)
            if i < count:
                b.block([(u, v, h) for v in (end, yc)
                         for u, h in ((x+.024, EAVE+.019), (x+pitch-.024, EAVE+.019),
                                      (x+pitch*.5+.017, EAVE-.087), (x+pitch*.5-.017, EAVE-.087))],
                        sample(slate))
        b.finish(("南" if direction < 0 else "北")+"坡 · 板瓦筒瓦与檐头", 0)
    for f0, f1 in segments(2*span, .405, False):
        b.cylinder((-span+f0*2*span, RIDGE, 12.34), (-span+f1*2*span, RIDGE, 12.34),
                   .113, sample(slate))
    for k in (-1, 1):
        for direction in (-1, 1):
            # 山面包边，收尾做卷云线和小型脊端饰。
            for j in range(6):
                y0, y1 = RIDGE+direction*j*.22, RIDGE+direction*(j+1)*.22
                b.block([(k*x, y, roofline(y)+h)
                         for h in (-.022, .16)
                         for x, y in ((4.006, y0), (4.236, y0), (4.236, y1), (4.006, y1))],
                        sample(slate))
                b.cylinder((4.121*k, y0, roofline(y0)+.144),
                           (4.121*k, y1, roofline(y1)+.144), .087, sample(slate), 14)
            x = 4.118*k
            y = RIDGE+1.173*direction
            b.cylinder((x, y, 11.762), (x, y, 11.97), .093, sample(slate), 10, .061)
            b.cylinder((x, y, 11.922), (x, y+.14*direction, 11.966), .073, sample(slate), 9, .047)
            b.cylinder((x, y-.045*direction, 11.791), (x, y-.152*direction, 11.935),
                       .042, sample(slate), 9, .017)
        x = 4.112*k
        b.cylinder((x, RIDGE, 12.372), (x, RIDGE, HEIGHT-.015), .11, sample(slate), 14, .055)
        b.cylinder((x-.085, RIDGE, HEIGHT-.053), (x+.085, RIDGE, HEIGHT-.053),
                   .053, sample(slate), 16)
    b.finish("正脊 · 山面封边与脊端饰", .002)


def gnomon():
    b = Masonry(rule)
    for sign in (-1, 1):
        wall(b, lambda s, d, z: (sign*(.253-d), s, z),
             START+.10, END-.10, 0, .342, aged, depth=.155, rows=5)
    for end, sign in ((START, 1), (END, -1)):
        wall(b, lambda s, d, z: (s, end+sign*d, z),
             -.253, .253, 0, .342, aged, depth=.102, rows=5)
    b.finish("砖座")
    for i in range(36):
        a = START + LENGTH*i/36 + (.002 if i else 0)
        c = START + LENGTH*(i+1)/36 - (.002 if i < 35 else 0)
        tint = sample(stone)
        b.box(-.265, .265, a, c, .338, .522, tint)
        lo, hi = a, c
        if i == 0:
            # 起首一块石中留方池，与两条沟直接连通。
            lo = a+.345
            b.box(-.265, .265, a, lo-.201, .522, .56, tint)
            for k in (-1, 1):
                b.box(k*.101, k*.265, lo-.201, lo, .522, .56, tint)
            b.box(-.101, .101, lo-.201, lo, .519, .523, shade(patina, .50))
        if i == 35:
            # 横池两侧留泄水孔，孔顶保留石唇。
            hi = c-.41
            b.box(-.265, .265, hi+.126, c, .522, .56, tint)
            for k in (-1, 1):
                for y0, y1 in ((hi, hi+.041), (hi+.084, hi+.126)):
                    b.box(k*.186, k*.265, y0, y1, .522, .56, tint)
                b.box(k*.186, k*.265, hi+.041, hi+.084, .544, .56, tint)
            b.box(-.186, .186, hi, hi+.126, .519, .523, shade(patina, .5))
        for x0, x1 in ((-.265, -.088), (-.063, .063), (.088, .265)):
            b.box(x0, x1, lo, hi, .522, .56, tint)
        for k in (-1, 1):
            b.box(.063*k, .088*k, lo, hi, .52, .523, shade(patina, .68))
    b.finish("三十六段圭石 · 双水道与首尾池", .0019)
    # 磨损的分度以浅短线示意，只表现读数方式，不复原题记或数字。
    for i in range(1201):
        y = START+.53+i*.024525
        if rng.random() < .18 or min((y-START) % (LENGTH/36), (START-y) % (LENGTH/36)) < .006:
            continue
        mark = .045 if i % 10 == 0 else (.021 if i % 5 == 0 else .012)
        b.box(.060-mark, .06, y, y+.0018, .559, .56025, sample(aged))
    b.finish("分度示意", 0)


def court():
    b = Masonry(yard)
    # 窄边绕台，北面铺装沿石圭延展。石色和草地按展陈节制概括。
    paving(b, -9.22, 9.22, -9.20, 9.20, 0, pave, .493, .44)
    paving(b, -2.87, 2.87, 9.20, 33.46, 0, pave, .455, .429)
    for sign in (-1, 1):
        for j in range(34):
            a = 8.18+j*(33.46-8.18)/34
            c = 8.18+(j+1)*(33.46-8.18)/34
            b.box(sign*.35, sign*.66, a+.004, c-.004, -.011, .009, sample(stone))
    b.finish("绕台铺石与北向甬道", .006)
    grass = palette("636d3e 76804f 828157 737747 828156 626e40 8b8e56 959562")
    patches = [(-10.53, 10.53, -10.5, -9.18), (-10.53, -9.21, -9.18, 9.2),
               (9.21, 10.53, -9.18, 9.2), (-10.53, -2.861, 9.2, 34.5),
               (2.861, 10.53, 9.2, 34.5)]
    for x0, x1, y0, y1 in patches:
        b.box(x0, x1, y0, y1, -.113, -.012, grass[0])
        for _ in range(int((x1-x0)*(y1-y0)*78)):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            for j in range(3):
                if abs(x) > 9.48 or y < -9.15 or y > 33.46 or 12.62 < y < 13.56:
                    break
                size, angle = rng.uniform(.022, .077), rng.random()*tau
                dx, dy = .01*cos(angle), .01*sin(angle)
                b.add([(x-dx, y-dy, -.015), (x+dx, y+dy, -.015),
                       (x+dy*3.1, y-dx*3.1, size-.015)], [(0, 1, 2)], sample(grass))
    b.finish("庭草", 0)
    b.box(-10.565, 10.565, -10.54, 34.54, -.298, -.063, shade(mortar, .97))
    b.box(-10.585, 10.585, -10.56, 34.56, -.307, -.221, shade(mortar, .57))
    b.finish("展陈地台", .019)
    # 依现状航拍加设横向小径和两侧窄路。
    for sign in (-1, 1):
        paving(b, *sorted([sign*2.87, sign*9.48]), 12.62, 13.56, .012, pave, .47, .47)
        paving(b, *sorted([sign*9.48, sign*10.53]), -9.15, 33.46, .012, pave, .5, .49)
    paving(b, -10.53, 10.53, 33.46, 34.50, .012, pave, .49, .5)
    paving(b, -10.53, 10.53, -10.5, -9.15, .012, pave, .49, .45)
    b.finish("庭院边道", .005)


def photography():
    world = scene.world = bpy.data.worlds.new("晴空漫反射")
    world.use_nodes = True
    nodes, link = world.node_tree.nodes, world.node_tree.links.new
    sky = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    tone = nodes.new("ShaderNodeValToRGB")
    sky.location, split.location, tone.location = (-960, 0), (-740, 0), (-510, 0)
    ramp = tone.color_ramp
    ramp.elements[0].color = (.93, .97, 1.014, 1)
    ramp.elements[1].color = (.145, .341, .692, 1)
    ramp.elements.new(.43).color = (.29, .55, .86, 1)
    link(sky.outputs["Generated"], split.inputs[0])
    link(split.outputs["Z"], tone.inputs[0])
    bg = nodes.get("Background")
    bg.inputs["Strength"].default_value = .79
    link(tone.outputs[0], bg.inputs[0])

    mat = bpy.data.materials.new("展陈背景 · 暖灰")
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (.47, .45, .42, 1)
    bsdf.inputs["Roughness"].default_value = .91
    # 展台之外渐入天光，远景不留摄影地坪的截断线。
    pos = nodes.new("ShaderNodeNewGeometry")
    length = nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    falloff = nodes.new("ShaderNodeMapRange")
    falloff.inputs[1].default_value, falloff.inputs[2].default_value = 27, 83
    falloff.interpolation_type = "SMOOTHERSTEP"
    rays = nodes.new("ShaderNodeLightPath")
    factor = nodes.new("ShaderNodeMath")
    factor.operation = "MULTIPLY"
    color = nodes.new("ShaderNodeEmission")
    color.inputs[0].default_value = (.735, .766, .801, 1)
    mix = nodes.new("ShaderNodeMixShader")
    for i, n in enumerate((pos, length, falloff, rays, factor, color, mix)):
        n.location = (-930 + 214*(i % 4), 510 + 470*(i//4))
    link(pos.outputs["Position"], length.inputs[0])
    link(length.outputs["Value"], falloff.inputs[0])
    link(falloff.outputs[0], factor.inputs[0])
    link(rays.outputs["Is Camera Ray"], factor.inputs[1])
    link(factor.outputs[0], mix.inputs[0])
    link(bsdf.outputs[0], mix.inputs[1])
    link(color.outputs[0], mix.inputs[2])
    link(mix.outputs[0], nodes.get("Material Output").inputs[0])
    bpy.ops.mesh.primitive_plane_add(size=1100, location=(0, 10, -.312))
    plane = bpy.context.object
    plane.name = "展陈背景"
    plane.data.materials.append(mat)
    scene.collection.objects.unlink(plane)
    studio.objects.link(plane)
    plane.hide_set(True)

    def light(name, xyz, energy, spread, color, sun=False):
        lamp = bpy.data.lights.new(name, "SUN" if sun else "AREA")
        lamp.color, lamp.energy = color, energy
        if sun:
            lamp.angle = radians(spread)
        else:
            lamp.shape, lamp.size = "DISK", spread
        obj = bpy.data.objects.new(name, lamp)
        studio.objects.link(obj)
        obj.location = xyz
        obj.rotation_euler = (Vector((0, 2, 5))-Vector(xyz)).to_track_quat("-Z", "Y").to_euler()

    light("晨光", (-39, 23, 39), 4.10, 3.25, (1, .849, .692), True)
    light("北侧天光", (14, 18, 15), 1930, 17, (.791, .923, 1))
    light("脊背轮廓", (3, -9, 20), 2390, 13, (1, .926, .82))

    def camera(name, xyz, target, lens):
        cam = bpy.data.cameras.new(name)
        obj = bpy.data.objects.new(name, cam)
        studio.objects.link(obj)
        obj.location = xyz
        obj.rotation_euler = (Vector(target)-Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
        cam.lens, cam.sensor_fit, cam.clip_end = lens, "HORIZONTAL", 600
        return obj

    scene.camera = camera("台与圭", (73, 95, 53), (-1.40, 12.53, 1.95), 84)
    camera("北壁", (-7.5, 31, 8.06), (0, 1, 5.76), 41)
    camera("台顶", (6.57, 19.2, 15.64), (0, 2.12, 10.12), 56)
    camera("券窗", (-2.54, 18.6, 11.82), (0, 2.97, 10.44), 53)
    camera("石圭", (1.66, 35.95, 1.98), (0, 32.80, .43), 47)
    camera("南折", (-16, -22, 19), (0, 0, 5.31), 39)
    configure_preview(scene, scene.camera, (0, 11.3, 2.7), distance=34, strength=1.26, rotation=1.25)
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = 3
    scene.world.cycles.sampling_method = 'MANUAL'
    scene.world.cycles.sample_map_resolution = 512
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 3
    scene.cycles.use_denoising = True
    preview = "--preview" in sys.argv
    scene.cycles.samples = 12 if preview else 48
    scene.cycles.adaptive_threshold = .024
    scene.render.resolution_x, scene.render.resolution_y = (1500, 1000) if preview else (3000, 2000)


def build():
    platform()
    stairways()
    chambers()
    roof()
    gnomon()
    court()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()
