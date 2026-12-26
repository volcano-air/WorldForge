"""三尖两刃刀 · 复原版。杨戬的神锋，取《西游记》第六回“神锋如舞凤”。"""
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
from shared.blender.relief import bez, oval

g.begin('三尖两刃刀', '杨戬。取《西游记》第六回“神锋如舞凤”的文学意象。造型与色彩为艺术想象。')
blade = g.group('一 · 三尖')
bird = g.group('二 · 舞凤')
eye = g.group('三 · 天眼')
staff = g.group('四 · 月白')
cord = g.group('五 · 鹅黄')

frost = g.finish('雪光', 'c4d7e8', 'ffffff', .97, .185, detail_scale=88, detail_spread=.025, bump=.024)
silver = g.finish('流银', '839bb5', 'e2edf4', .94, .236, detail_scale=64, detail_spread=.038,
                  bump=.039, watered=True)
smoke = g.finish('云影', '365472', '8ca1b6', .94, .26, detail_scale=57, detail_spread=.038, bump=.035)
blue = g.finish('靛青', '071731', '233c6c', .67, .285, coat=.26, scale=13, detail_scale=62)
cyan = g.finish('孔雀蓝', '084872', '2f9cb6', .65, .25, coat=.25, scale=14, detail_scale=48)
black = g.finish('玄青', '040913', '0c1426', .49, .19, coat=.42, detail_scale=86)
gold = g.finish('晴金', 'c08238', 'ffeba3', .93, .239, scale=16, detail_scale=92, bump=.042)
amber = g.finish('日晕', '7a3816', 'e5993f', .89, .28, scale=11, detail_scale=87)
white = g.finish('月白', 'a7bdcf', 'edf6ee', .29, .276, coat=.35, scale=6, detail_scale=48)
night = g.finish('织锦 · 绀', '091637', '213c65', .11, .42, grain=(.91, 2, 2), silk=.09)
flax = g.finish('丝 · 淡鹅黄', 'dc9525', 'fff29e', .14, .405, silk=.14)
honey = g.finish('丝 · 蜜', 'ac6114', 'fac844', .24, .399, silk=.11)


def arc(start, *segments):
    pts = [start]
    for a, b, end in segments:
        pts.extend(bez(pts[-1], a, b, end, n=26)[1:])
    return pts


def stroke(col, name, paths, radius, mat, taper=.82):
    strokes = []
    for path in paths:
        strokes.append([(*p, 1-taper + taper*sin(pi*i/(len(path)-1))**.65)
                        for i, p in enumerate(path)])
    g.lines(col, name, strokes, radius, mat)


def face(wing, t, u, sign=1, side=1):
    """A single drawing, split into three lobes at t=0. The ornament uses it too."""
    if t <= 0:
        v = 1+t
        x = 2.04 + 1.46*v
        fan = v*v*(3-2*v)
        inner = .072 + .267*fan
        outer = .115 + .663*fan + .031*sin(2*pi*v)**2
        seam = .079*(-t)**1.48
        fade = 1-.18*t*t
        y0, y1 = (inner, outer) if wing else (0, inner)
    else:
        x = 3.50 + t*(1.26 if wing else 2.14)
        seam = 0
        # Ease into the fork on both sides to avoid transverse reflection seams.
        spread = sqrt(t)*(1-(1-t)**18)
        if wing:
            y0 = .339 + .357*spread - .038*sin(pi*t)**2
            y1 = .778 + .072*sin(pi*t)**2 - .082*t*t
        else:
            y0, y1 = 0, (.339 - .1*spread + .098*sin(pi*t)**2)*(1-t**2.55)
        fade = (1-t**1.68)**.86
    if wing:
        height = seam*(1-u) + .088*fade*sin(pi*u)**.73
        height *= 1 - .45*max(0, (u-.674)/.326)
    else:
        height = .129*fade*(1-.58*u-.42*max(0, (u-.733)/.267)**1.23) + seam*u
    return x, sign*(y0 + (y1-y0)*u), side*height


def three_peaks():
    # Share the same vertices along the centre line, the fork, the rim and
    # both faces. Every highlight continues around the turning silhouette.
    paints = [frost, silver, smoke, blue, gold]
    maps = [[(0, 3), (.218, 4), (.24, 2), (.315, 1), (.733, 0), (1, 0)],
            [(0, 0), (.159, 1), (.265, 4), (.288, 3), (.59, 2), (.674, 0), (1, 0)]]
    vertices, faces, slots, ids = [], [], [], {}

    def index(p):
        key = tuple(round(c, 7) for c in p)
        if key not in ids:
            ids[key] = len(vertices)
            vertices.append(p)
        return ids[key]

    def add(points, slot):
        ring = tuple(dict.fromkeys(points))
        if len(ring) > 2:
            faces.append(ring)
            slots.append(slot)

    for wing, bands in enumerate(maps):
        across, colors = [], []
        for (u, color), (v, _) in zip(bands, bands[1:]):
            n = max(2, round(48*(v-u)))
            across += [u+(v-u)*j/n for j in range(n)]
            colors += [color]*n
        across.append(1.)
        ts = [v-1 for v in g.series(80)[:-1]] + [v*v for v in g.series(118)]
        for sign in (-1, 1):
            cap = []
            for side in (-1, 1):
                previous = None
                for t in ts:
                    row = [index(face(wing, t, u, sign, side)) for u in across]
                    if previous:
                        for j, slot in enumerate(colors):
                            quad = (previous[j], row[j], row[j+1], previous[j+1])
                            add(quad if sign == side else reversed(quad), slot)
                    else:
                        cap.append(row)
                    previous = row
            for j in range(len(colors)):
                quad = cap[0][j:j+2]+cap[1][j:j+2][::-1]
                add(quad if sign < 0 else reversed(quad), 2)

    ob = g.mesh(blade, '三尖 · 连云', vertices, faces, paints[0])
    for material in paints[1:]:
        ob.data.materials.append(material)
    ob.data.polygons.foreach_set('material_index', slots)


def feathers():
    # Blue-and-gold eye spots echo the larger eye on the central ridge.
    for wing in (False, True):
        for sign in (-1, 1):
            for side in (-1, 1):
                def at(t, u):
                    return face(wing, t, u, sign, side)
                if wing:
                    curls, shafts = [], []
                    for root, span in ((.023, .379), (.395, .398)):
                        curl = arc((0, .531), ((.255, .507), (.39, .339), (.703, .349)),
                                   ((1, .358), (.854, .539), (.617, .511)),
                                   ((.427, .49), (.633, .388), (.712, .437)))
                        curls.append([at(root+t*span, u) for t, u in curl])
                        shafts.append([at(root+t*span, u) for t, u in
                                       bez((.191, .539), (.355, .508), (.393, .425), (.5, .430))])
                    stroke(bird, '凤翎 · 金睛', curls, .0087, gold)
                    stroke(bird, '凤翎 · 青毫', shafts, .008, cyan)
                    shaft = [at(-.59+1.45*t, .63) for t in g.series(180)]
                    stroke(bird, '凤翎 · 银边', [shaft], .0052, frost)
                else:
                    feathers = []
                    for i in range(7):
                        start = -.29 + i*.144
                        feathers.append([at(start+.186*t, .019+.156*sin(pi*t)**1.15)
                                         for t in g.series(32)])
                    stroke(bird, '凤尾 · 青羽', feathers[1::2], .008, cyan)
                    stroke(bird, '凤尾 · 金羽', feathers[::2], .0047, gold)


three_peaks()
feathers()


def plumage():
    """A fan of precious white and blue feathers beneath the eye."""
    for sign in (-1, 1):
        for side in (-1, 1):
            for i, material in enumerate((cyan, blue, white)):
                start, end = -.943+i*.029, -.295+.077*i
                def at(t, u):
                    s = start + (end-start)*t
                    width = .118*sin(pi*t)**.78 + .005
                    v = .149+i*.305 + .074*sin(pi*t) + u*width
                    x, y, z = face(True, s, v, sign, side)
                    rise = .032*sin(pi*t)**.86*(1-u*u) + .004
                    return x, y, z + side*rise

                n, m = 64, 10
                verts = [at(t, 2*u-1) for t in g.series(n) for u in g.series(m)]
                faces = []
                for j in range(n):
                    for k in range(m):
                        a = j*(m+1)+k
                        q = (a, a+m+1, a+m+2, a+1)
                        faces.append(q if sign == side else q[::-1])
                ob = g.mesh(bird, '凤肩 · 翼', verts, faces, material)
                border = ob.modifiers.new('卷边', 'SOLIDIFY')
                border.thickness, border.offset = .013, -1
                stroke(bird, '凤肩 · 金翅', [[at(t, u) for t in g.series(n)]
                       for u in (-1, 0, 1)], .0058, gold, .65)
                wisps = [[at(j/10+t*.083, d*.92*t) for t in g.series(11)]
                         for j in range(2, 9) for d in (-1, 1)]
                stroke(bird, '凤肩 · 羽丝', wisps, .0035, smoke if i == 2 else frost)


def third_eye():
    cx = 2.697
    outline = arc((-.526, 0), ((-.326, .018), (-.279, .192), (-.052, .192)),
                  ((.164, .192), (.347, .051), (.568, 0)))
    almond = outline[:-1] + [(x, -y) for x, y in outline[:0:-1]]
    for side in (-1, 1):
        for scale, z, depth, mat in ((1, .148, .113, blue), (.919, .16, .026, gold),
                                      (.842, .173, .024, black), (.748, .182, .021, white)):
            g.plate(eye, '天眼 · 云睑', [(cx+x*scale, y*scale) for x, y in almond],
                    z if side == 1 else depth-z, depth, mat, .008)
        for r, z, mat in ((.142, .18, amber), (.125, .193, gold), (.109, .204, blue),
                          (.093, .222, cyan), (.059, .232, black)):
            g.bead(eye, '天眼 · 瞳', (cx, 0, z*side), (r, r, .034), mat, sides=64)
        rings = [[(x, y, side*z) for x, y in oval(cx, 0, r, r, 80)[:-1]]
                 for r, z in ((.143, .184), (.111, .212), (.059, .247))]
        g.lines(eye, '天眼 · 金晕', rings, .0054, gold, closed=True)
        rays = []
        for j in range(36):
            a = g.TAU*j/36
            rays.append([(cx+.062*cos(a), .062*sin(a), side*.246),
                         (cx+.077*cos(a+.048), .077*sin(a+.048), side*.241),
                         (cx+.089*cos(a+.085), .089*sin(a+.085), side*.231)])
        stroke(eye, '天眼 · 银芒', rays, .0023, frost)
        for sign in (-1, 1):
            marks = [[(cx+sign*(.156+.116*t), .033*sin(pi*t)*d, .182*side)
                      for t in g.series(24)] for d in (-1, 1)]
            stroke(eye, '天眼 · 余晖', marks, .0043, amber)


plumage()
third_eye()


def collar(x, r, span):
    g.band(staff, '银缕 · 云座', x, span, r, r, silver)
    g.band(staff, '银缕 · 靛', x, span*.679, r+.005, r+.005, blue)
    for d in (-1, 1):
        g.band(staff, '银缕 · 金边', x+d*span*.383, .016, r+.011, r+.011, gold)
    edges = []
    for d in (-1, 1):
        path = []
        for t in g.series(144)[:-1]:
            a = g.TAU*t
            path.append((x+d*span*.244*sin(4*a), (r+.006)*cos(a), (r+.006)*sin(a)))
        edges.append(path)
    g.lines(staff, '银缕 · 连环', edges, .0047, frost, closed=True)


def pole():
    g.profile(staff, '月白 · 长身', [(-5.056, .082), (-4.76, .087), (.55, .094),
              (1.463, .10), (1.899, .123)], white)
    for x, width in ((-4.02, 1.05), (-1.692, .34), (.111, 1.15)):
        g.band(staff, '绀青 · 织锦', x, width, .105, .105, night)
        cords = []
        for i in range(round(width*28)):
            path = []
            for t in g.series(72)[:-1]:
                a = g.TAU*t
                path.append((x-width*.5+(i+.48+.7*cos(2*a))*.035, .104*cos(a), .104*sin(a)))
            cords.append(path)
        g.lines(staff, '绀青 · 束丝', cords, .0128, blue, closed=True)
        for d in (-1, 1):
            collar(x+d*width/2, .125, .143)
    for x in (-3.219, -2.191, -1.181, -.75, 1.005):
        g.band(staff, '月白 · 云影', x, .058, .099, .099, smoke)
        g.band(staff, '月白 · 金缕', x, .016, .103, .103, gold)
    g.profile(staff, '凤尾 · 垂露', [(-5.476, .015), (-5.391, .086), (-5.253, .139),
              (-5.15, .13), (-4.967, .109), (-4.89, .085)], silver)
    collar(-5.172, .144, .158)
    collar(-4.919, .11, .126)
    g.profile(staff, '云首', [(1.39, .098), (1.578, .128), (1.76, .153),
              (1.93, .138), (2.132, .162), (2.253, .146), (2.322, .109, .084)], blue)
    for x, r, w in ((1.451, .126, .147), (1.777, .171, .137), (2.064, .18, .163)):
        collar(x, r, w)
    petals = []
    for j in range(12):
        a = g.TAU*j/12
        path = []
        for t in g.series(32):
            r = .119 + .032*t
            path.append((1.507+.211*t, r*cos(a+.297*t), r*sin(a+.297*t)))
        petals.append(path)
    stroke(staff, '云首 · 银瓣', petals, .013, frost, .7)


pole()


def tassel():
    """A pair of citron silk tassels trailing from a twisted blue loop."""
    rng = Random(627)
    g.band(cord, '环绦', 1.921, .098, .157, .157, gold)
    g.band(cord, '环绦 · 靛', 1.921, .058, .164, .164, night)
    for i, (ex, ey, length) in enumerate(((1.49, -.423, 1.38), (1.274, -.663, 1.136))):
        paths = []
        for j in range(3):
            strand = []
            for t in g.series(80):
                a = g.TAU*(j/3 + 9*t)
                x = 1.919+(ex-1.919)*t**1.52+.013*cos(a)
                y = -.119+(ey+.119)*sin(pi*t/2)+.013*sin(a)*t
                strand.append((x, y, .071-i*.122+.013*sin(a)))
            paths.append(strand)
        z = .071-i*.122
        g.lines(cord, '三股绦', paths, .015, blue)
        g.bead(cord, '玉珠', (ex, ey, z), (.074, .069, .069), cyan)
        for x, r, w, material in ((.045, .065, .036, gold), (.092, .061, .057, blue),
                                  (.126, .07, .023, gold)):
            g.band(cord, '束丝', ex-x, w, r, r, material, axis=lambda _: ey, z=z)
        strands = [[], []]
        for j in range(133):
            a = g.TAU*rng.random()
            amount = sqrt(rng.random())
            span = length*rng.uniform(.88, 1.029)
            path = []
            for t in g.series(36):
                r = amount*(.052+.086*sin(t*1.87))
                path.append((ex-.123-span*t, ey+r*cos(a)+.091*sin(g.TAU*t*.861),
                             z+r*sin(a)*.70-.062*t, 1-.65*t**4))
            strands[j%6 == 0].append(path)
        for paths, material in zip(strands, (flax, honey)):
            g.lines(cord, '淡鹅黄 · 流苏', paths, .0084, material, quality=1)


tassel()

g.photograph(__file__, detail=((3.51, 0, .03), 4.731), tilt=.268, eye=(-.262, -.398, 1),
             cloth=('11121f', '292e41'), floor=-.365, ratio=.423)
