"""方天画戟 · 复原版。取《三国演义》吕布持戟的文学形象，坐标为画面单位。"""
# python build.py [--build-only | --preview] [--detail]

import sys
from math import cos, pi, sin, sqrt
from pathlib import Path
from random import Random

PROJECT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT))
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != 'bpy':
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:], defaults=[['--build-only']]))

from shared.blender import gallery as g
from shared.blender.relief import bez, soft_path

g.begin('方天画戟', '《三国演义》吕布。双月、兽面与朱缨为艺术想象，未见公认存世的本人原件。')
moon = g.group('一 · 双月')
crest = g.group('二 · 兽面与流云')
pole = g.group('三 · 朱漆')
silk = g.group('四 · 风中缨')

gold = g.finish('金 · 云纹', 'a95d22', 'ffda8f', .93, .26, scale=17, detail_scale=90, bump=.05)
light = g.finish('金 · 毫芒', 'ca8b47', 'ffeab3', .95, .21, scale=19, detail_scale=86, bump=.04)
bronze = g.finish('错金 · 赭地', '442118', 'aa632c', .87, .35, scale=16, detail_scale=79)
ink = g.finish('乌金 · 墨地', '0a0f16', '373a42', .80, .29, scale=12, detail_scale=66)
wine = g.finish('绛漆', '280810', '750e0c', .22, .31, coat=.31, detail_scale=47)
red = g.finish('朱漆', '680b0e', 'c12b12', .25, .28, scale=3, coat=.42, detail_scale=51)
leather = g.finish('乌韦', '100b0d', '392021', .12, .43, scale=13, grain=(.63, 1.4, 1.4))
bright = g.finish('霜色', 'bfcbd7', 'f6f5f2', .96, .20, detail_scale=62, detail_spread=.033, bump=.025)
silver = g.finish('秋水 · 云影', '687b90', 'b8c5d1', .94, .27, detail_scale=57,
                  detail_spread=.045, bump=.042, watered=True)
blue = g.finish('青黛 · 云地', '18212c', '425167', .88, .31, detail_scale=75, bump=.057)
cinnabar = g.finish('绫 · 朱', '900918', 'dc2415', .08, .43, silk=.14, grain=(.20, 3, 2))
madder = g.finish('绫 · 茜', '650618', 'b21b19', .07, .46, silk=.12, grain=(.20, 3, 2))
thread = g.finish('丝 · 杏红', 'b64018', 'f99c40', .39, .38, silk=.10)


def brush(start, *arcs):
    """A continuous pen stroke given successive cubic Bézier handles."""
    pts = [start]
    for a, b, c in arcs:
        pts.extend(bez(pts[-1], a, b, c, n=26)[1:])
    return pts


def trace(col, name, paths, weight, mat, *, taper=.0):
    """Let the line fade towards both ends like a stroke on lacquer."""
    strokes = []
    for path in paths:
        strokes.append([(*p, 1 - taper + taper * sin(pi * i / (len(path) - 1)) ** .58)
                        for i, p in enumerate(path)])
    g.lines(col, name, strokes, weight, mat)


def arc_point(t, u):
    return .347 - .092 * t + 4*t*(1-t) * (.327 + .329 * u - .068 * t)


def crescent(sign):
    # A common drawing for the two faces keeps the outlines and their gilding
    # aligned. Each light band meets its neighbour along one shared curve.
    def surface(t, u, side=1):
        arc = 4 * t * (1 - t)
        x = 2.12 + 2.65 * t
        y = arc_point(t, u)
        shade = .36 + .50 * min(1, u / .414) + .14 * sin(pi * u)
        if u > .73:
            shade *= 1 - .93 * ((u - .73) / .27)**1.24
        return x, sign * y, side * (.061 * arc**.79 * shade)

    # Trace an unbroken circuit from the inside of the crescent, across its
    # face and back under it. Both ends resolve to a single vertex.
    paint = [(0, bright), (.052, ink), (.10, gold), (.126, blue), (.442, light),
             (.462, silver), (.73, bright), (1, bright)]
    front, ids = [], []
    for j, ((u, _), (v, _)) in enumerate(zip(paint, paint[1:])):
        steps = max(2, round(36 * (v - u)))
        front += [u + (v-u) * i / steps for i in range(steps)]
        ids += [j] * steps
    front.append(1.)
    section = [(u, 1) for u in front] + [(u, -1) for u in front[::-1]]
    slots = ids + [ids[-1]] + ids[::-1] + [0]
    n, rows = len(section), 176
    vertices = [surface(0, 0)]
    for i in range(1, rows):
        vertices.extend(surface(i/rows, u, side) for u, side in section)
    end = len(vertices)
    vertices.append(surface(1, 0))
    faces = []
    for i in range(rows):
        for j in range(n):
            a, b = 1 + n*i + j, 1 + n*i + (j+1) % n
            if not i:
                faces.append((0, a, b))
            elif i == rows-1:
                faces.append((a-n, end, b-n))
            else:
                faces.append((a-n, a, b, b-n))
    ob = g.mesh(moon, '月弧', vertices, faces, paint[0][1])
    if sign < 0:
        ob.data.flip_normals()
    for _, mat in paint[1:]:
        ob.data.materials.append(mat)
    ob.data.polygons.foreach_set('material_index', slots * rows)

    curl = brush((.01, .17), ((.21, .17), (.28, .384), (.568, .386)),
                 ((.876, .389), (.89, .195), (.663, .197)),
                 ((.493, .199), (.534, .337), (.674, .299)))
    tail = brush((.24, .172), ((.373, .21), (.444, .296), (.452, .296)),
                 ((.413, .202), (.58, .134), (.756, .174)))
    wisp = bez((.055, .289), (.274, .288), (.333, .409), (.47, .404))
    for side in (-1, 1):
        for pattern, mat, width in ((curl, light, .0057), (tail, gold, .0035), (wisp, gold, .003)):
            paths = []
            for flip in (-1, 1):
                for dist, span in ((0, .137), (.132, .131), (.258, .121), (.373, .077)):
                    paths.append([surface(.5 + flip*(dist + a*span), u, side) for a, u in pattern])
            trace(crest, '卷云 · 月中', paths, width, mat, taper=.89)


def central():
    def drawing(t):
        leaf = (.135 + .129*sin(pi*t)**2 + .21*t) * (1-t)**.90
        return 3.73 + 1.88*t, 0, leaf * (1 - .29*max(0, 1-t/.31)**1.32)

    face = g.panel(moon, '长星', drawing, [
        (-1, -.74, bright), (-.74, -.295, silver), (-.295, -.265, gold),
        (-.265, 0, blue), (0, .265, blue), (.265, .295, gold),
        (.295, .74, silver), (.74, 1, bright)], gloss=.083)
    for side in (-1, 1):
        rays = []
        for i in range(3):
            start = .235 + i*.122
            for sign in (-1, 1):
                ray = []
                for t in g.series(24):
                    x, y, z = face(start + .108*t, sign*(.02 + .17*sin(pi*t)), .0008)
                    ray.append((x, y, z*side))
                rays.append(ray)
        trace(crest, '星芒', rays, .0048, light, taper=.8)


def shoulder(root, flip, sign):
    """Follow the arc at each point to keep the gilding inside the silhouette."""
    def face(u, v, side):
        x = root + flip*(.107*v + (.077 + .133*(2*v-1)**2)*u)
        y = arc_point((x-2.12)/2.65, .135)
        z = (.057 - .018*u**2) * (1 - .945*v**5)
        return x, sign*(.047 + (y-.047)*v), side*z

    # Rounded side highlights and a narrow inlay follow the same curved frame.
    steps, rows = 26, 40
    section = [(2*u-1, 1) for u in g.series(steps)]
    section += [(u, -1) for u, _ in section[::-1]]
    n = len(section)
    vertices = [face(u, v, s) for v in g.series(rows) for u, s in section]
    faces, slots = [], []
    for i in range(rows):
        for j in range(n):
            a, b = i*n+j, i*n+(j+1) % n
            faces.append((a, b, b+n, a+n))
            mid = abs((section[j][0] + section[(j+1) % n][0]) * .5)
            slots.append(0 if mid < .58 or mid > .95 else 1 if mid > .70 else 2)
    faces += [tuple(reversed(range(n))), tuple(range(n*rows, len(vertices)))]
    ob = g.mesh(crest, '双肩 · 伏云', vertices, faces, bronze)
    if sign * flip < 0:
        ob.data.flip_normals()
    ob.data.materials.append(gold)
    ob.data.materials.append(ink)
    ob.data.polygons.foreach_set('material_index', slots + [0, 0])
    plumes = [brush((-.408, .233), ((.018, .249), (.37, .323), (.194, .483)),
                    ((.054, .61), (-.348, .66), (-.297, .843))),
              bez((-.194, .642), (-.011, .69), (.383, .717), (.403, .834))]
    trace(crest, '双肩 · 掠羽', [[face(u, v, s) for u, v in path] for s in (-1, 1)
          for path in plumes], .012, light, taper=.90)

    for half in (-1, 1):
        # Begin within the shoulder. Lift the last turn clear of the central
        # silhouette, then round its free end on both sides of the display.
        scroll = brush((-.039, .382), ((-.092, .291), (-.242, .321), (-.226, .225)),
                       ((-.212, .164), (-.129, .186), (-.158, .239)))
        offset = .052 if flip > 0 and half < 0 else 0
        path = [(root + flip*.218*v + half*u, sign*(v+offset), 0) for u, v in scroll]
        trace(crest, '双肩 · 回钩', [path], .029, gold, taper=.39)
        g.bead(crest, '双肩 · 钩端', path[-1], (.0185,)*3, gold, sides=16)


def bridges():
    """Golden shoulders recede under the dark border of the two moons."""
    g.profile(crest, '乌金 · 心', [(2.08, .146), (2.38, .145), (2.59, .154),
              (2.94, .135), (3.4, .164), (3.62, .147), (3.86, .149),
              (4.00, .148), (4.065, .107, .047)], ink, power=.88)
    for sign in (-1, 1):
        for root, flip in ((2.62, -1), (3.941, 1)):
            shoulder(root, flip, sign)
    # Pairs of gold lines run over the dark form below the mask.
    for x in (2.392, 2.842, 3.766):
        for dx in (-.011, .011):
            r = .155 if x < 2.5 else .147 if x < 3 else .153
            g.band(crest, '弦纹', x+dx, .009, r, r, gold, power=.88)
    for x, span, r in ((2.325, .084, .165), (2.907, .075, .161),
                       (3.694, .079, .157), (4.023, .105, .171)):
        g.band(crest, '间金', x, span, r, r, bronze)
        g.band(crest, '间金 · 亮', x, span*.48, r+.005, r+.005, gold)


for s in (-1, 1):
    crescent(s)
central()
bridges()


def mask():
    """A paired beast mask, drawn with its brow towards the long star."""
    center = 3.297
    outline = soft_path([(-.343, 0), (-.235, .134), (-.207, .174), (-.12, .225),
                         (.011, .193), (.196, .223), (.173, .154), (.245, .094), (.358, 0)])
    border = outline[:-1] + [(u, -v) for u, v in reversed(outline[1:])]
    # Sweep the back of the mask inward. The little gold rim follows the
    # silhouette all the way around, including the side seen in low light.
    rim = [(.167, .963), (.164, .99), (.158, 1), (.148, 1), (.142, .99),
           (.135, .976), (.131, .957), (.074, .779), (.042, .746)]
    rows = [(-z, scale) for z, scale in rim] + rim[::-1]
    n = len(border)
    vertices = [(center+x*scale, y*scale, z) for z, scale in rows for x, y in border]
    faces, slots = [], []
    for i, (z, _) in enumerate(rows[:-1]):
        for j in range(n):
            a, b = i*n+j, i*n+(j+1)%n
            faces.append((a, a+n, b+n, b))
            height = abs((z + rows[i+1][0]) * .5)
            slots.append(1 if .13 < height < .143 else 0)
    faces += [tuple(range(n)), tuple(reversed(range(n*(len(rows)-1), len(vertices))))]
    ob = g.mesh(crest, '兽面 · 轮廓', vertices, faces, bronze)
    ob.data.materials.append(gold)
    ob.data.polygons.foreach_set('material_index', slots + [0, 0])
    for poly in ob.data.polygons[-2:]:
        poly.use_smooth = False
    brow = brush((.012, .022), ((.043, .082), (.134, .106), (.132, .177)),
                 ((.103, .161), (.076, .17), (.048, .172)))
    cheek = brush((.035, .158), ((-.013, .211), (-.147, .11), (-.114, .071)),
                  ((-.086, .03), (-.049, .096), (-.09, .103)))
    whisker = brush((-.055, .173), ((-.141, .145), (-.114, .205), (-.207, .120)),
                    ((-.244, .082), (-.189, .047), (-.178, .087)))
    horn = brush((.099, .083), ((.172, .109), (.202, .038), (.289, .027)))
    eye = brush((.003, .044), ((.017, .076), (.069, .11), (.065, .139)),
                ((-.031, .158), (-.055, .074), (.003, .044)))[:-1]
    for side in (-1, 1):
        def plaque(name, shape, z, h, mat, rounding=.006):
            g.plate(crest, '兽面 · ' + name, [(center+u, v) for u, v in shape],
                    z if side == 1 else h-z, h, mat, rounding)

        def crest_lines(name, strokes, z, width, mat):
            trace(crest, '兽面 · ' + name,
                  [[(center+u, half*v, side*z) for u, v in pts]
                   for pts in strokes for half in (-1, 1)], width, mat, taper=.61)

        plaque('漆地', [(u*.941, v*.914) for u, v in border], .18, .024, ink)
        for z, width, mat in [(.022, .032, gold), (.045, .009, light)]:
            strokes = [[(center+u, v*half, side*(.179 + z*(.4 + .6*sin(pi*i/(len(brow)-1)))))
                        for i, (u, v) in enumerate(brow)] for half in (-1, 1)]
            trace(crest, '兽面 · 眉', strokes, width, mat, taper=.61)
        crest_lines('双角', [horn], .184, .020, gold)
        crest_lines('髭', [cheek, whisker], .183, .016, gold)
        for half in (-1, 1):
            plaque('金目', [(u, v*half) for u, v in eye], .196, .021, light)
            g.bead(crest, '兽面 · 睛', (center+.011, .099*half, .197*side), (.024, .023, .014), wine)
            g.bead(crest, '兽面 · 瞳', (center+.009, .097*half, .206*side), (.015, .012, .008), ink)
        plaque('额纹', [(.295, 0), (.108, .047), (.035, 0), (.108, -.047)], .207, .034, gold)
        plaque('绛纹', [(.209, 0), (.115, .021), (.081, 0), (.115, -.021)], .218, .019, red)
        plaque('鼻梁', [(.083, 0), (-.052, .031), (-.126, .022), (-.126, -.022),
                       (-.052, -.031)], .214, .04, gold)
        g.bead(crest, '兽面 · 鼻', (center-.124, 0, .196*side), (.038, .064, .036), bronze)
        for half in (-1, 1):
            g.bead(crest, '兽面 · 鼻窍', (center-.128, .032*half, .221*side), (.015, .014, .009), ink)
        crest_lines('颌', [bez((-.142, .0), (-.213, .022), (-.202, .076), (-.14, .071))],
                    .189, .019, gold)
        crest_lines('颏', [bez((-.294, .0), (-.248, .023), (-.253, .05), (-.211, .078))],
                    .179, .013, gold)


mask()


def rings(x, width, r):
    g.band(pole, '乌金 · 边', x, width, r, r, ink)
    g.band(pole, '朱文 · 地', x, width*.57, r+.003, r+.003, wine)
    for sign in (-1, 1):
        g.band(pole, '金绦', x + sign*width*.354, width*.136, r+.008, r+.008, gold)


def lozenge(x, width, r, n):
    """Small gold rhombs on lacquer, following the curvature all around."""
    paths = []
    for i in range(n):
        a = g.TAU * i / n
        pts = soft_path([(0, 0), (-1, .5), (0, 1), (1, .5), (0, 0)])
        path = []
        for (u, v), (p, q) in zip(pts, pts[1:]):
            for t in g.series(6)[:-1]:
                b = a + (v + (q-v)*t)*g.TAU/n
                path.append((x + width*(u+(p-u)*t), r*cos(b), r*sin(b)))
        paths.append(path)
    g.lines(pole, '金绦 · 菱', paths, .0034, light, closed=True, quality=1)


def shaft():
    g.profile(pole, '朱漆 · 长杆', [(-5.043, .084), (-4.922, .087), (-.04, .093),
              (1.74, .097), (2.16, .112)], red)
    for x in (-3.69, -.453):
        g.band(pole, '乌韦 · 地', x, 1.142, .100, .100, leather)
        cords = []
        for i in range(32):
            path = []
            for t in g.series(64)[:-1]:
                a = t * g.TAU
                path.append((x+.034*(i-15.5+.49*cos(4*a)), .1*cos(a), .1*sin(a)))
            cords.append(path)
        g.lines(pole, '乌韦 · 斜织', cords, .010, leather, closed=True)
        g.lines(pole, '乌韦 · 绛线', [[(u-.012, v*1.049, w*1.049) for u, v, w in path]
                for path in cords[1::4]], .0042, wine, closed=True)
        for sign in (-1, 1):
            rings(x + sign*.583, .138, .117)
            lozenge(x + sign*.583, .029, .12, 7)

    # Quiet expanses of red, with a single painted band between them.
    rings(-2.06, .221, .105)
    lozenge(-2.06, .049, .108, 8)
    for x in (-4.515, -2.882, -1.265, .37, 1.355):
        for dx, width, mat in [(0, .037, wine), (-.022, .008, gold), (.022, .008, gold)]:
            g.band(pole, '漆 · 弦纹', x+dx, width, .098, .098, mat)

    g.profile(pole, '垂露 · 玄色', [(-5.53, .009), (-5.47, .051), (-5.32, .112),
              (-5.26, .125), (-5.03, .114), (-4.934, .094)], ink)
    rings(-4.98, .158, .124)
    lozenge(-4.98, .033, .127, 7)
    g.band(pole, '垂露 · 金带', -5.272, .061, .13, .13, bronze)
    g.band(pole, '垂露 · 明珠', -5.272, .028, .135, .135, gold)
    petals = []
    for i in range(10):
        path = []
        for t in g.series(32):
            a = (i+.83*t)*g.TAU/10
            r = .029 + .096*t**.73
            path.append((-5.502+.204*t, r*cos(a), r*sin(a)))
        petals.append(path)
    trace(pole, '垂露 · 金瓣', petals, .011, gold, taper=.84)

    g.profile(pole, '绦下 · 乌金', [(1.49, .096), (1.55, .12), (1.86, .124),
              (1.983, .145), (2.143, .158)], ink)
    rings(1.573, .126, .127)
    rings(1.895, .119, .149)
    rings(2.127, .211, .173)
    lozenge(2.127, .045, .176, 9)
    plumes = []
    for i in range(10):
        for sign in (-1, 1):
            path = []
            for t in g.series(24):
                a = g.TAU * (i+.5*sign*sin(pi*t)**.80)/10
                r = .121+.003*t
                path.append((1.634+.215*t, r*cos(a), r*sin(a)))
            plumes.append(path)
    trace(pole, '金线 · 合瓣', plumes, .0075, gold, taper=.8)


shaft()


def streamer(sign):
    """Gathered silk with a turning hem and a split, wind-lifted end."""
    length = 1.762 - .42*sign

    def cloth(t, u):
        fan = 1-(1-t)**4
        twist = (.93 - .07*sign)*sin(g.TAU*t + .58)
        wave = sin(g.TAU*t - .28) * sin(pi*t)
        w = .021 + (.135 - .011*sign)*fan
        x = 2.003 - length*t - (.109*abs(u) + .018*sign*u)*t**7
        y = .123 + .16*(1-(1-t)**17) + (.354-.049*sign)*t + .135*wave
        y += w*u*(.975-.259*twist**2)
        z = .041 + .09*fan*cos(g.TAU*t + .57*sign) + w*u*.85*twist
        z += (.008+.014*fan)*sin(3.24*pi*u+.78*twist) * (1.13-.84*t)
        z += .013*fan*sin(4.7*pi*(u+.38*t)+.6)*sin(pi*t)
        return x, sign*y, z

    m, n = 104, 56
    vertices = [cloth(t, 2*v-1) for t in g.series(m) for v in g.series(n)]
    faces = []
    for i in range(m):
        for j in range(n):
            k = (n+1)*i+j
            faces.append((k, k+1, k+n+2, k+n+1))
    ob = g.mesh(silk, '绫 · 风褶', vertices, faces, cinnabar if sign < 0 else madder)
    hem = ob.modifiers.new('绫 · 柔边', 'SOLIDIFY')
    hem.thickness, hem.offset = .003, 0
    for border, weight, mat in ((1, .0039, madder), (.912, .0024, thread)):
        paths = [[cloth(t, u*border) for t in g.series(m)] for u in (-1, 1)]
        g.lines(silk, '绫 · 镶边', paths, weight, mat)
    paths = [[cloth(1-t, u*2-1) for u in g.series(n)] for t in (.028, .017)]
    g.lines(silk, '绫 · 经纬', paths, .0027, thread)

    # Short, loose strands catch the light below the two broad pieces of silk.
    rng = Random(sign + 7)
    strands = [[], [], []]
    for j in range(91):
        radius = sqrt(rng.random())
        angle = g.TAU*rng.random()
        drift = radius*cos(angle)
        height = radius*sin(angle)
        path = []
        extent = length * rng.uniform(.52, .773)
        for t in g.series(40):
            y = .126 + .053*(1-(1-t)**18) + .143*t + .039*sin(g.TAU*t)
            y += (.023 + .092*t)*drift
            z = -.042 + (.045 + .023*t)*height - .055*sin(pi*t) - .066*t
            path.append((2.014 - extent*t, sign*y, z, 1 - .90*t**4))
        strands[2 if j % 24 == 0 else j % 2].append(path)
    for paths, mat in zip(strands, (madder, cinnabar, thread)):
        g.lines(silk, '散缨', paths, .0067, mat, quality=1)


g.band(silk, '束缨', 1.990, .097, .164, .164, madder)
for i in range(6):
    g.band(silk, '束缨 · 缠丝', 1.951 + .015*i, .0146, .17, .17, cinnabar)
for s in (-1, 1):
    streamer(s)

g.photograph(__file__, detail=((3.58, 0, .04), 4.66), tilt=.279, eye=(-.25, -.34, 1),
             cloth=('0b0f14', '262532'), floor=-.345, ratio=.42)
