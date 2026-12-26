"""青龙偃月刀 · 复原版。取《三国演义》第一回「冷艳锯」之名，以游龙逐月。"""
# python build.py [--build-only | --preview] [--detail]
import sys
from math import cos, hypot, pi, sin, sqrt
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

g.begin('青龙偃月刀', '关羽 · 《三国演义》第一回。冷光偃月，错金游龙，文学形象的艺术复原。')
moon = g.group('一 · 偃月')
dragon = g.group('二 · 青龙逐珠')
mask = g.group('三 · 吞云')
pole = g.group('四 · 绀碧')
silk = g.group('五 · 丹缨')

gold = g.finish('错金 · 麦黄', 'a6621d', 'ffd992', .91, .248, scale=15, detail_scale=93, bump=.042)
sun = g.finish('错金 · 朝光', 'd89440', 'fff2bb', .93, .207, detail_scale=95, bump=.037)
bronze = g.finish('乌铜 · 雨色', '2b1a0e', 'ab6b30', .91, .303, scale=10, detail_scale=80)
brown = g.finish('乌铜 · 积色', '150f0b', '533820', .82, .349, scale=19, detail_scale=82)
jade = g.finish('青碧', '023733', '13917a', .55, .24, detail_scale=66, coat=.19)
sea = g.finish('石青', '041a20', '0f514f', .76, .28, detail_scale=78, coat=.15)
green = g.finish('髹漆 · 松烟', '07211b', '24604d', .21, .31, scale=5, detail_scale=69, coat=.36)
ink = g.finish('玄漆', '040507', '0e1416', .18, .26, detail_scale=54, coat=.22)
vermilion = g.finish('玛瑙', '811110', 'e34513', .42, .20, scale=13, coat=.38)
white = g.finish('凝脂', 'cbb784', 'fff6da', .29, .29, scale=22, coat=.12)
shine = g.finish('月白', 'bbcbd9', 'fffaf3', .944, .195, scale=3, detail_scale=40, bump=.021)
silver = g.finish('流光', '8299ae', 'abbfd3', .958, .22, scale=6, detail_scale=44,
                  detail_spread=.03, bump=.026, watered=True)
mist = g.finish('水纹 · 青烟', '344c5a', '526d7b', .94, .24, scale=4, detail_scale=26,
                detail_spread=.035, bump=.018, watered=True)
slate = g.finish('水纹 · 远黛', '203540', '475e6d', .91, .278, scale=4, detail_scale=33,
                 detail_spread=.044, bump=.029, watered=True)
black = g.finish('乌铁', '0b151d', '28323b', .87, .258, detail_scale=52)
cord = g.finish('绀丝', '0b1918', '19322e', .18, .465, grain=(1, .23, .23), silk=.105)
red = g.finish('朱绦', '530313', 'b7151d', .035, .385, grain=(.17, 1, 1), silk=.12)
red2 = g.finish('朱绦 · 晴丝', '991021', 'ee4e25', .04, .412, silk=.13)


def path(a, *handles, n=24):
    """Cubic brush paths, with each junction sampled only once."""
    points = [a]
    for i in range(0, len(handles), 3):
        points.extend(bez(points[-1], *handles[i:i + 3], n=n)[1:])
    return points


def silhouette(x):
    # The long recurve reads against a much shorter high arch on the back.
    t = (x + .14) / 4.68
    back = .206 + .245*sin(pi*t) + .882*t**4 + .075*t
    arc = .19 + .442 * sin(pi*t)**.75
    low = back - (arc * 2 + .135*t) * (1 - t**6)**.84
    return x, (low + back)/2, (back - low)/2


def outline(t):
    return silhouette(4.68*t - .14)


surface = g.panel(moon, '冷艳锯 · 月弧', outline,
                  [(-1, -.664, shine), (-.664, -.41, silver), (-.41, .613, mist),
                   (.613, .646, silver), (.646, .828, slate), (.828, .855, gold),
                   (.855, 1, black)], gloss=.128, single_edged=True)


def panel_point(x, y, h, side):
    _, mid, span = silhouette(x)
    t = (x + .14) / 4.68
    a = (y - mid) / (span * (.97 if y > mid else .996))
    return x, y, side * surface(t, a, h)[2]


def line(col, name, points, width, mat, *, loop=False):
    g.lines(col, name, [points], width, mat, closed=loop, quality=3)


def ring(col, name, x, y, z, radius, width, mat):
    line(col, name, [(u, v, z) for u, v in oval(x, y, radius, radius, 96)[:-1]], width, mat, loop=True)


def leaf(col, name, guide, width, height, mat, *, trim=None, ridge=None):
    """A cambered, tapered ornamental leaf following a spatial brush stroke."""
    count = len(guide) - 1

    def point(i, v):
        x, y, z = guide[i]
        p, q = guide[max(0, i-1)], guide[min(count, i+1)]
        dx, dy = q[0]-p[0], q[1]-p[1]
        r = (.014 + sin(i*pi/count)**.70) * (1.25-.50*i/count)
        k = v*width*r/hypot(dx, dy)
        return x-k*dy, y+k*dx, z+height*r*sqrt(max(0, 1-v*v))

    vs, fs = [], []
    for i in range(count+1):
        for j in range(16):
            a = g.TAU*j/16
            x, y, z = point(i, cos(a))
            vs.append((x, y, z if j < 8 else 2*guide[i][2]-z))
            if i:
                p = 16*(i-1)+j
                q = 16*(i-1)+(j+1)%16
                fs.append((p, q, q+16, p+16))
    fs += [tuple(reversed(range(16))), tuple(range(len(vs)-16, len(vs)))]
    ob = g.mesh(col, name, vs, fs, mat)
    if height < 0:
        ob.data.flip_normals()
    for v, metal in ((-.85, trim), (.85, trim), (0, ridge)):
        if metal:
            rows = [(*point(i, v), .08+.92*sin(i*pi/count)**.7) for i in range(count+1)]
            line(col, name + ' · 脉', rows, width*.082, metal)


def lacquer():
    g.profile(pole, '长杆 · 墨绿漆', [(-9.45, .111), (-9.19, .124), (-1.0, .124), (-.50, .139)], green)
    # Silk wraps, separated by expanses of dark lacquer.
    for start, end in ((-8.75, -7.39), (-5.98, -4.46), (-3.16, -1.74)):
        g.band(pole, '绀地', (start+end)/2, end-start, .127, .127, cord)
        weave, picks = [], []
        for i in range(36):
            pts = []
            for u in g.series(96)[:-1]:
                theta = g.TAU*u
                x = start + (end-start)*(i+.5+.56*sin(4*theta))/36
                pts.append((x, .132*cos(theta), .132*sin(theta)))
            weave.append(pts)
            if i % 6 in (0, 1):
                picks.append([(x, y*1.136, z*1.136) for x, y, z in pts])
        g.lines(pole, '山纹合丝', weave, .0194, cord, closed=True)
        g.lines(pole, '间金丝', picks, .0028, bronze, closed=True, quality=1)
        for x in (start, end):
            g.band(pole, '绀绦 · 界', x, .127, .159, .159, bronze)
            g.band(pole, '绀绦 · 压金', x, .071, .162, .162, sea)
            for d in (-.047, .047):
                g.band(pole, '绀绦 · 金线', x+d, .018, .167, .167, gold)
    for x in (-8.07, -5.22, -2.45):
        for k in (-1, 1):
            g.band(pole, '间丝 · 细绳', x+k*.023, .019, .155, .155, jade)

    # Repeat curled wave crests around the lacquer. The gold traces follow the cylinder.
    for x, length in ((-7.27, 1.17), (-4.34, 1.06), (-1.62, .68)):
        gilding = []
        for i in range(4):
            for k in (-1, 1):
                anchor = x+length/2
                pts = path((.0, 0), (.28, .15), (.47, .2), (.48, .98),
                           (.49, 1.65), (.268, 1.74), (.25, 1.08),
                           (.234, .54), (.39, .48), (.39, .86),
                           (.39, 1.19), (.306, 1.19), (.325, .93), n=18)
                curve = []
                for j, (dx, angle) in enumerate(pts):
                    a = i*pi/2+angle*k
                    curve.append((anchor+k*dx*length, .124*cos(a), .124*sin(a),
                                  .24+.76*sin(pi*j/(len(pts)-1))**.64))
                gilding.append(curve)
        g.lines(pole, '漆上描金 · 行云', gilding, .0067, gold)
        for d in (0, length):
            g.band(pole, '行云 · 弦', x+d, .015, .128, .128, gold)

    g.profile(pole, '尾饰 · 悬胆', [(-10.12, .006), (-10.0, .058), (-9.89, .102),
              (-9.74, .157), (-9.66, .165), (-9.59, .156), (-9.5, .122), (-9.37, .12)], black)
    for i in range(10):
        a = i*g.TAU/10
        pts = [(-10.065+.542*t, (.035+.115*sin(t*2.02))*cos(a), (.035+.115*sin(t*2.02))*sin(a),
                .08+sin(t*pi)**.72) for t in g.series(46)]
        line(pole, '尾饰 · 莲瓣', pts, .027, bronze if i % 2 else gold)
    for x, width, r, mat in ((-9.47, .114, .152, bronze), (-9.36, .166, .176, sea),
                              (-9.44, .049, .181, gold), (-9.28, .042, .18, gold),
                              (-9.18, .092, .152, bronze), (-9.09, .032, .142, gold)):
        g.band(pole, '尾饰 · 承露', x, width, r, r, mat)


lacquer()

def damascene(side):
    """Draw a separate dragon on each face, following the changing reflections."""
    def at(x, y, h):
        return panel_point(x, y, h, side)

    def stroke(name, pts, width, material=gold, rise=.0015, *, taper=.8):
        pts = [(*at(x, y, rise), 1-taper+taper*sin(pi*i/(len(pts)-1))**.6)
               for i, (x, y) in enumerate(pts)]
        line(dragon, name, pts, width, material)

    def dot(x, y, r, mat, h=.006):
        g.bead(dragon, '点睛', at(x, y, h), (r, r, r*.47), mat)

    def ribbon(name, guide, widths, mat, accent, lift=.008):
        # Gilded borders and the internal design use one surface parametrisation.
        count = len(guide)-1

        def xy(i, u):
            x, y = guide[i]
            a, b = guide[max(i-1, 0)], guide[min(count, i+1)]
            dx, dy = b[0]-a[0], b[1]-a[1]
            w = u*widths(i/count)/hypot(dx, dy)
            return x-dy*w, y+dx*w

        def relief(i, u):
            return at(*xy(i, u), lift*max(.19, 1-.78*u*u))

        slots = [-1, -.78, -.55, -.18, .28, .62, .90, 1]
        verts, faces = [], []
        for i in range(count+1):
            for j, v in enumerate(slots):
                verts.append(relief(i, v))
                if i and j:
                    k = len(verts)-1
                    faces.append((k-len(slots)-1, k-1, k, k-len(slots)))
        # Return the perimeter into the metal. Even in a grazing view
        # there is no daylight below the edge of the enamel.
        size, row = len(verts), len(slots)
        border = [i*row for i in range(count)] + list(range(size-row, size-1))
        border += [i*row-1 for i in range(count+1, 1, -1)] + list(range(row-1, 0, -1))
        verts.extend(at(*xy(i, v), -.002) for i in range(count+1) for v in slots)
        top = len(faces)
        faces += [tuple(k+size for k in reversed(face)) for face in faces]
        faces += [(b, a, a+size, b+size) for a,b in zip(border, border[1:]+border[:1])]
        ob = g.mesh(dragon, name, verts, faces, mat)
        if side < 0:
            ob.data.flip_normals()
        if accent:
            ob.data.materials.append(accent)
            for i in range(0, top, len(slots)-1):
                ob.data.polygons[i].material_index = 1
        borders = [[(*relief(i, v), min(1, widths(i/count)*63)) for i in range(count+1)]
                   for v in (-1, 1)]
        g.lines(dragon, name+' · 金廓', borders, .0072 if accent else .005, gold)
        return relief

    # One long serpentine brush stroke. The scales and belly marks bend with it.
    body = path((.44, -.168), (.89, .265), (1.018, -.299), (1.334, -.206),
                (1.561, -.14), (1.618, .145), (1.861, .021),
                (2.048, -.075), (2.099, -.30), (2.32, -.187),
                (2.491, -.10), (2.425, .092), (2.698, .115), n=64)
    paint = ribbon('回龙 · 碧甲', body, lambda t: .009+.108*t**.61, sea, gold)
    ribs = []
    for i in range(26, len(body)-10, 6):
        ribs.append([paint(i, -.98+j*.106) for j in range(5)])
    g.lines(dragon, '龙腹 · 弦纹', ribs, .0027, bronze)
    g.lines(dragon, '龙腹 · 轮廓', [[paint(i, -.55) for i in range(12, len(body))]], .004, sun)
    scales = []
    for j in range(4):
        for i in range(42+4*(j%2), len(body)-20, 8):
            scales.append([paint(i-round(4*sin(pi*t)), -.54+.38*(j+t)) for t in g.series(14)])
    g.lines(dragon, '鱼鳞 · 错金', scales, .0029, gold)
    fringe = []
    for i in range(31, len(body)-28, 6):
        fringe.append([(*paint(i-round(7*t), 1+.6*t**1.8), 1-.92*t) for t in g.series(13)])
    g.lines(dragon, '背鬣', fringe, .012, gold)
    for k in (-1, 0, 1):
        stroke('云尾', path((.703, -.02), (.545, .002+k*.045),
                           (.564, -.113+k*.122), (.305, -.11+k*.133)), .017, gold, taper=.97)

    # Sketched paws, each ending in three individual calligraphic flicks.
    hind = path((1.80, .015), (1.735, -.128), (1.854, -.31), (1.61, -.302),
                (1.564, -.299), (1.57, -.271), (1.511, -.279))
    fore = path((2.425, -.097), (2.506, -.143), (2.466, -.363), (2.628, -.266),
                (2.685, -.232), (2.66, -.185), (2.735, -.201))
    for sign, paw in [(-1, hind), (1, fore)]:
        ribbon('行龙 · 腿', paw, lambda t: .012+.022*(1-t), jade, None, .013)
        for i in (-1, 0, 1):
            u, v = paw[-1]
            stroke('探爪', path((u, v), (u+.02*sign, v+.046*i),
                               (u+.10*sign, v+.082*i), (u+(.116-.023*i*i)*sign, v+.035*i-.029)),
                   .0105, sun, .005, taper=.97)

    for i in range(6):
        mane = path((2.654, .096-.037*i), (2.435, .20-.055*i),
                    (2.361+.053*i, .091-.029*i), (2.08+.063*i, .163-.048*i))
        ribbon('飞鬣', mane, lambda t: .001+.018*sin(pi*t)**.65, jade if i%2 else bronze, None)
    stroke('龙角', path((2.696, .164), (2.55, .31), (2.33, .176), (2.142, .243)),
           .018, gold, .007, taper=.92)
    for i in range(2):
        x = 2.333+.17*i
        stroke('龙角 · 枝', path((x+.035, .227), (x, .226), (x-.054, .286), (x-.111, .303)),
               .012, sun, .009)

    # The upper snout turns up towards the pearl. The lower jaw stays open.
    face = path((2.586, .066), (2.775, .189), (2.873, .044), (3.078, .166), n=54)
    ribbon('龙首', face, lambda t: .024+.078*sin(pi*t**.70)**1.6, jade, gold, .017)
    stroke('下颌', path((2.687, .02), (2.772, -.022), (2.869, -.116), (3.009, .007),
                     (3.04, .034), (3.008, .073), (2.99, .044)), .016, gold, .009, taper=.35)
    stroke('舌', path((2.822, .005), (2.907, -.043), (2.972, .082), (3.086, .065)), .008, vermilion)
    for i in range(3):
        u = 2.857+.057*i
        stroke('牙', path((u, .052+.019*i), (u, .019), (u-.007, .046), (u-.017, .015*i)),
               .0085, white, .009)
    dot(2.766, .137, .051, gold, .018)
    dot(2.766, .137, .037, ink, .032)
    dot(2.778, .142, .018, sun, .048)
    dot(3.045, .173, .038, gold, .011)
    dot(3.051, .18, .018, ink, .026)
    stroke('眉', path((2.5, .12), (2.751, .16), (2.668, .276), (2.839, .164),
                     (2.899, .132), (2.917, .182), (2.897, .191)), .018, sun, .016)
    stroke('髯', path((2.824, -.035), (2.894, -.097), (2.752, -.149), (2.73, -.075),
                     (2.688, .039), (2.621, -.195), (2.542, -.138)), .012, gold)
    for i in range(3):
        stroke('鬓云', path((2.765, .061-.015*i), (2.72, .11-.08*i),
                           (2.616, -.026-.049*i), (2.48-.054*i, .033-.049*i)), .008, gold, .011)
        stroke('颔须', path((2.962, -.019), (2.984, -.061-.024*i),
                           (2.864-.012*i, -.094-.012*i), (2.91-.024*i, -.118-.016*i)),
               .009, gold, .003)
    stroke('长须 · 上', path((3.05, .16), (3.193, .268), (3.10, .429), (3.007, .358),
                           (2.895, .284), (2.854, .245), (2.655, .314)), .008, sun)
    stroke('长须 · 下', path((3.06, .147), (3.201, .038), (3.351, .071), (3.369, .238),
                           (3.39, .283), (3.598, .155), (3.771, .483)), .007, gold)
    for i in range(2):
        r = .071+.024*i
        pts = oval(3.421, .358, r, r, 76)
        stroke('宝珠 · 晕', pts, .006, sun if i else bronze, taper=0)
    dot(3.421, .358, .055, vermilion, .002)
    for i in range(3):
        stroke('宝珠 · 云气', path((3.48, .401-.021*i), (3.60, .61-.147*i),
                                      (3.75, .402+.056*i), (3.946-.045*i, .746-.089*i)),
               .007, gold, taper=.93)


for face_side in (-1, 1):
    damascene(face_side)


def crest():
    # A backward curling cloud in silhouette, emerging from the dark spine.
    curl = path((.776, .989), (1.159, .91), (1.37, .719), (1.517, .726),
                (1.597, .732), (1.634, .75), (1.658, .776),
                (1.661, .70), (1.56, .638), (1.663, .583),
                (1.798, .518), (1.968, .591), (2.041, .642),
                (2.039, .581), (1.967, .557), (2.064, .47),
                (1.796, .419), (1.273, .35), (1.114, .334),
                (1.279, .519), (1.227, .542), (1.149, .57),
                (1.027, .612), (.966, .543), (.883, .545),
                (1.033, .706), (.932, .819), (.776, .989))
    g.plate(moon, '回云 · 玄铁', curl[:-1], .059, .118, black, .011)
    for side in (-1, 1):
        def engraving(name, pts, r, mat, height=.06):
            line(moon, name, [(x, y, side*height, .1+.9*sin(pi*i/(len(pts)-1))**.72)
                              for i, (x, y) in enumerate(pts)], r, mat)
        engraving('回云 · 浮光', curl[:111], .010, silver, .055)
        engraving('回云 · 云首', path((.864, .929), (1.243, .796), (1.441, .57), (1.313, .524),
                                    (1.298, .50), (1.4, .45), (1.476, .533),
                                    (1.58, .639), (1.827, .456), (1.973, .596)), .018, gold)
        engraving('回云 · 玉线', path((1.067, .794), (1.296, .766), (1.337, .589), (1.317, .581)),
                  .009, jade)
        engraving('回云 · 云尖', path((1.205, .83), (1.391, .687), (1.512, .648), (1.581, .738)),
                  .010, gold)
        engraving('回云 · 雨滴', path((1.481, .644), (1.563, .577), (1.659, .562), (1.694, .529)),
                  .019, jade)
        ring(moon, '回云 · 花托', 1.107, .688, .06*side, .095, .015, bronze)
        ring(moon, '回云 · 金线', 1.107, .688, .067*side, .071, .009, gold)
        g.bead(moon, '回云 · 绿松', (1.107, .688, .068*side), (.056, .056, .028), jade)

    # Interlinked hoops, one lying in the picture plane and one edge-on.
    ring(silk, '系绦 · 环', .733, .708, 0, .157, .026, gold)
    pts = [(.923+.092*cos(a), .702, .106*sin(a)) for a in [g.TAU*t for t in g.series(72)[:-1]]]
    line(silk, '系绦 · 耳', pts, .021, bronze, loop=True)
    strands = []
    for j in range(3):
        pts = path((.57, .68), (.48, .7), (.43, .85), (.242, .864))
        strands.append([(x, y+.016*sin(.9*i+g.TAU*j/3), .016*cos(.9*i+g.TAU*j/3)) for i, (x,y) in enumerate(pts)])
    g.lines(silk, '朱绦 · 三股', strands, .018, red)
    g.bead(silk, '绦结', (.572, .699, 0), (.064, .071, .056), red)
    g.bead(silk, '绦珠', (.185, .867, 0), (.104, .092, .092), vermilion)
    for x, r, mat in ((.267, .064, gold), (.117, .082, gold), (.068, .081, sea), (.021, .097, gold)):
        g.band(silk, '绦珠 · 细环', x, .051, r, r, mat, axis=lambda _: .867)

    rng = Random(813)
    fringe = [[], []]
    for j in range(278):
        a = rng.random()*g.TAU
        r = sqrt(rng.random())
        drift = rng.uniform(-.041, .041)
        length = rng.uniform(1.49, 1.763) + .124*cos(a)
        hair = []
        for t in g.series(39):
            spread = r*(.071+.078*(1-(1-t)**4)+.139*t**4)
            hair.append((.01-length*t, .867+.041*sin(2.3*pi*t)-.224*t*t+spread*cos(a)+drift*t,
                         .022*sin(4*t)+spread*.67*sin(a), 1.0-.81*t**2.4))
        fringe[j%12 == 0].append(hair)
    for paths, mat in zip(fringe, (red, red2)):
        g.lines(silk, '绦穗 · 晴丝', paths, .0108, mat, quality=1)


crest()


def cloud_mask():
    """A double-sided animal mask with a rolled brow and paired scrolling horns."""
    g.profile(mask, '云座', [(-.982, .116), (-.963, .157), (-.91, .188), (-.887, .212),
              (-.846, .219), (-.783, .204), (-.766, .169), (-.661, .167),
              (-.6, .217), (-.431, .254, .222), (-.232, .322, .255), (-.091, .361, .237),
              (.076, .366, .195), (.152, .32, .144), (.173, .259, .114)], bronze)
    for x, r, w, mat in [(-.956, .171, .034, gold), (-.887, .222, .029, gold),
                         (-.84, .223, .064, sea), (-.8, .226, .026, sun),
                         (-.709, .184, .13, black), (-.748, .196, .03, gold),
                         (-.658, .201, .034, gold), (-.591, .231, .065, brown),
                         (-.567, .238, .022, sun)]:
        g.band(mask, '云座 · 轮金', x, w, r, r, mat)

    for j in range(18):
        angle = g.TAU*j/18
        g.bead(mask, '云座 · 粟珠', (-.704, .182*cos(angle), .182*sin(angle)),
               (.021, .024, .024), gold, sides=16)

    for face in (-1, 1):
        def boss(name, x, y, z, dims, material):
            g.bead(mask, name, (x, y, z*face), dims, material)

        def brush(name, points, low, high, w, relief, mat, edge=None, vein=None):
            guide = [(x, y, face*(low+(high-low)*t)) for (x,y), t in zip(points, g.series(len(points)-1))]
            leaf(mask, name, guide, w, face*relief, mat, trim=edge, ridge=vein)

        for k in (-1, 1):
            # Crest tips sweep back, leaving a sliver of dark between the volutes.
            brush('双角', bez((-.028, .238*k), (-.386, .409*k), (-.68, .255*k),
                            (-.893, .466*k), 62), .105, .032, .065, .064, bronze, gold, gold)
            brush('角枝', bez((-.356, .346*k), (-.413, .363*k), (-.532, .399*k),
                            (-.562, .48*k), 38), .104, .046, .032, .033, gold)
            for i in range(4):
                pts = bez((.13-.12*i, k*(.209-.028*i)), (.026-.105*i, k*(.313-.012*i)),
                          (-.102-.139*i, k*(.272-.025*i)), (-.278-.151*i, k*(.413-.058*i)), 44)
                brush('鬓鬣', pts, .153+.021*i, .065+.018*i, .079-.009*i,
                      .063, (gold, sea, bronze, sea)[i], gold, sun)
            # Rolled mustachios turn in towards the cheeks.
            whisker = path((.249, .072*k), (.249, .208*k), (.226, .383*k), (.071, .386*k),
                           (-.058, .385*k), (-.031, .222*k), (.07, .24*k),
                           (.166, .257*k), (.122, .338*k), (.069, .301*k))
            line(mask, '如意髭', [(x,y, face*(.171+.013*cos(t*pi)), .213+.865*sin(pi*t)**.62)
                                for (x,y), t in zip(whisker, g.series(len(whisker)-1))], .034, gold)
            for i in range(2):
                brush('目下云', bez((.144-.014*i, k*(.097+.055*i)), (.111, k*(.158+.075*i)),
                                 (-.12, k*(.19+.064*i)), (-.241-.15*i, k*(.285+.014*i)), 36),
                      .204, .149, .041, .047, bronze, gold, sun)
            boss('目窠', -.132, k*.14, .201, (.127, .078, .078), brown)
            boss('目缘', -.097, k*.145, .248, (.089, .059, .043), gold)
            boss('龙睛', -.075, k*.144, .267, (.057, .048, .047), jade)
            boss('瞳', -.061, k*.136, .297, (.033, .031, .024), ink)
            boss('目光', -.05, k*.13, .315, (.013, .012, .009), sun)
            brush('卷眉', bez((-.008, k*.054), (-.264, k*.062), (-.257, k*.307),
                            (-.507, k*.237), 50), .292, .155, .057, .062, bronze, gold, sun)
            brush('额云', bez((-.105, .011*k), (-.295, .042*k), (-.373, .136*k),
                            (-.605, .079*k), 46), .271, .206, .049, .05, sea, gold)
            boss('鼻翼', .166, .088*k, .195, (.106, .091, .072), bronze)
            boss('鼻端', .196, .085*k, .244, (.058, .049, .029), gold)
            boss('鼻孔', .206, .085*k, .26, (.044, .032, .017), brown)
            brush('玉牙', bez((.137, .169*k), (.218, .193*k), (.313, .189*k),
                            (.355, .26*k), 39), .183, .119, .038, .027, white)

        brush('眉心', bez((-.574, 0), (-.41, 0), (-.315, 0), (-.106, 0), 41),
              .218, .273, .067, .055, gold, bronze, sun)
        brush('鼻梁', bez((-.225, 0), (-.055, 0), (.12, 0), (.298, 0), 42),
              .254, .212, .087, .078, bronze, gold, gold)
        ring(mask, '眉心 · 金边', -.378, 0, .278*face, .052, .015, gold)
        boss('眉心 · 朱砂', -.378, 0, .276, (.049, .049, .041), vermilion)


cloud_mask()


g.photograph(__file__, detail=((1.345, .225, .05), 6.71), tilt=.243, eye=(.31, -.415, 1),
             cloth=('09131a', '293734'), floor=-.393, ratio=.426)
