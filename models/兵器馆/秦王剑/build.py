"""秦王剑 · 复原版。玄漆上的双夔，纹饰取秦宫阙与瓦当之意。"""
# python build.py [--build-only | --preview] [--detail]
import sys
from pathlib import Path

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
from math import cos, pi, sin

g.begin('秦王剑', '《史记·刺客列传》与秦俑坑长剑意象，玄漆双夔为艺术推想。')
body = g.group('一 · 长剑')
handle = g.group('二 · 双夔与玄纑')
case = g.group('三 · 玄漆剑衣')
cord = g.group('四 · 绛绦')

gold = g.finish('赤金 · 细纹', 'a05e21', 'fcd785', .94, .25, detail_scale=79)
pale = g.finish('浅金 · 高光', 'c39653', 'ffe1a0', .97, .21, detail_scale=79)
bronze = g.finish('铜 · 玄地', '271b14', '634226', .85, .34, detail_scale=68)
black = g.finish('玄漆 · 浮云', '090d13', '282426', .26, .35, scale=4, coat=.09)
red = g.finish('朱漆 · 朱线', '631214', 'c22f1d', .24, .29, coat=.25, detail_scale=76)
stone = g.finish('松石 · 青碧', '063635', '61bcab', .19, .28, scale=18, coat=.24, detail_scale=67)
silk = g.finish('绛丝', '520812', 'aa1913', .12, .42, silk=.18)
thread = g.finish('玄纑', '100e0d', '342926', .14, .47, silk=.09)
sun = g.finish('金辉', 'bf9755', 'e8ce8a', .94, .225, detail_scale=33, detail_spread=.036, bump=.05)
shade = g.finish('金影', '876338', 'c6a061', .96, .255, detail_scale=33, detail_spread=.036, bump=.05)


def silhouette(t):
    end = max(0, (t - .82) / .18)
    return -.06 + 7.92 * t, 0, .263 * (1 - .22*t) * max(0, 1 - end**1.3)**.82


g.panel(body, '长剑 · 流金', silhouette, [
    (-1, -.83, pale), (-.83, -.12, shade), (-.12, 0, gold),
    (0, .12, pale), (.12, .83, sun), (.83, 1, pale),
])


def fret(col, name, plane, start, end, count, h, mat, width):
    trim = g.relief(col, name, mat)
    motif = [(0, -1), (.9, -1), (.9, 1), (.2, 1), (.2, -.28), (.61, -.28),
             (.61, .34), (.44, .34)]
    dx = (end - start) / count
    for i in range(count):
        pts = [(start + (u+i) * dx, v*h) for u, v in motif]
        trim.path(plane, soft_path(pts, 2), width, width*.76)
    trim.finish()


def mask(col, x, z, size, name):
    """Paired hook-brows, stone eyes and a split, stepped nose."""
    def plane(u, v, h):
        return x + u * size, v * size, z + h * size

    trim = g.relief(col, name, pale)
    for sign in (-1, 1):
        for path, w in [
            ([(-.16, .07), (-.38, .25), (-.35, .65), (-.1, .91),
              (.04, .80), (-.17, .64), (-.21, .37), (-.10, .28)], .032),
            ([(.02, .11), (.27, .33), (.20, .62), (.04, .72), (-.10, .55),
              (-.11, .38), (.02, .27), (.14, .41), (.07, .52), (.0, .46)], .029),
            ([(.47, .04), (.24, .18), (.16, .12), (.05, .045), (-.19, .045),
              (-.30, .14)], .023),
        ]:
            trim.path(plane, soft_path([(u, sign*v) for u, v in path], 5), w, .026)
        g.bead(col, '夔目', plane(.02, .428*sign, .018),
               (size*.076, size*.095, size*.044), stone)
    trim.finish()


def mount():
    g.band(handle, '玄纑 · 地', -1.18, 1.99, .157, .157, thread)
    winding = []
    for phase in (0, pi):
        winding.append([(x, .159*cos(a), .159*sin(a)) for t in g.series(2200)
                        for x, a in [(-2.19+1.97*t, phase + 31*g.TAU*t)]])
    g.lines(handle, '玄纑 · 双旋细索', winding, .018, thread)
    for x in (-2.135, -1.63, -1.08, -.36):
        g.band(handle, '分节 · 玄地', x, .127, .192, .192, bronze)
        for d in (-.048, .048):
            g.band(handle, '分节 · 金缘', x+d, .026, .202, .202, gold)
        g.band(handle, '分节 · 朱', x, .038, .194, .194, red)
    g.profile(handle, '剑首 · 承盘', [(-2.41, .281), (-2.36, .307),
              (-2.29, .303), (-2.26, .231), (-2.23, .196), (-2.15, .170)], bronze)
    for i, r in enumerate((.27, .219, .17, .126, .087, .054)):
        g.band(handle, '剑首 · 叠晕', -2.417 - .007*i, .03, r, r, gold if i%2 == 0 else black)
    g.band(handle, '剑首 · 青环', -2.339, .082, .312, .312, stone)
    for d in (-.055, .055):
        g.band(handle, '剑首 · 金沿', -2.34+d, .028, .318, .318, pale)
    g.band(handle, '格后 · 墨', -.233, .172, .219, .19, black)
    for x in (-.299, -.185):
        g.band(handle, '格后 · 边', x, .038, .23, .20, gold)
    outer = [(-.224, 0), (-.19, .23), (-.187, .447), (-.09, .483), (.12, .382),
             (.15, .284), (.25, .188), (.30, 0)]
    outer += [(x, -y) for x, y in outer[-2:0:-1]]
    for scale, z, depth, mat in [(1, .179, .358, gold), (.918, .196, .038, black),
                                 (.865, .207, .022, bronze)]:
        g.plate(handle, '山形剑格', [(x*scale, y*scale) for x,y in outer],
                z, depth, mat, bevel=.009)
    mask(handle, 0, .207, .418, '剑格 · 双夔')
    g.bead(handle, '剑格 · 眉心', (.176, 0, .21), (.038, .027, .014), stone)


mount()


def lacquer():
    cy = -1.02

    def axis(x):
        return cy - .036*x

    def front(x, y, h):
        return x, axis(x) + y, .167 * (1 - (abs(y)/.323)**4)**.25 + h

    def border(x, span, w, depth, mat):
        g.band(case, '剑衣 · 包边', x, span, w, depth, mat, axis=axis, power=.50)

    border(3.31, 7.75, .323, .167, black)
    for s in (-1, 1):
        for y, mat, size in ((.242, red, .012), (.263, gold, .005), (.216, bronze, .005)):
            g.lines(case, '漆衣 · 弦线', [[front(x, s*y, 0) for x in (-.51, 7.11)]], size, mat)
    for x, length in [(-.46, .31), (1.04, .27), (6.85, .31)]:
        border(x, length, .345, .19, bronze)
        for s in (-1, 1):
            border(x + s * length * .45, .041, .354, .2, pale)
            border(x + s * length * .31, .024, .35, .195, stone)

        def cross(u, v, h):
            return x+v, axis(x+v)+u, .19*(1-(u/.345)**4)**.25+h

        fret(case, '雷纹', cross, -.30, .30, 4, .068, gold, .0085)
    border(7.12, .233, .35, .193, gold)
    border(7.115, .156, .358, .202, bronze)
    border(7.114, .090, .36, .204, stone)
    g.plate(case, '剑衣 · 佩饰', [(x, axis(x) + y) for x,y in
            [(1.09, -.176), (1.45, -.23), (2.39, -.23), (2.44, .23),
             (1.45, .23), (1.09, .176)]], .246, .095, gold, .03)
    g.plate(case, '佩饰 · 玄地', [(x, axis(x) + y) for x,y in
            [(1.18, -.144), (1.47, -.192), (2.36, -.192), (2.4, .192),
             (1.47, .192), (1.18, .144)]], .255, .044, black, .02)
    for s in (-1, 1):
        fret(case, '佩饰 · 双列回纹', lambda u,v,h: (u,axis(u)+s*(.092+v),.255+h),
             1.304, 2.36, 6, .069, gold, .009)
    clouds = g.relief(case, '玄鸟 · 流云', gold)
    feathers = g.relief(case, '玄鸟 · 朱羽', red)
    for a, length in [(-.29, 1.14), (2.52, 1.38), (3.90, 1.38), (5.28, 1.38)]:
        for sign in (-1, 1):
            def bird(u, v, h):
                return front(a + length*(u if sign>0 else 1-u), sign*v, h)

            stroke = bez((.04, .017), (.33, .19), (.81, .232), (.84, .112))
            stroke += bez((.84, .112), (.87, .017), (.63, .018), (.666, .092))[1:]
            stroke += bez((.666, .092), (.72, .161), (.80, .062), (.73, .075))[1:]
            clouds.path(bird, stroke, .0095, .006)
            for j in range(3):
                dx = .076*j
                feathers.path(bird, bez((.15+dx, .017), (.33+dx, .077),
                              (.42+dx, .113), (.48+dx, .095)), .009, .005)
            clouds.path(bird, soft_path([(.86, .12), (.897, .157), (.975, .051), (.904, .078)]),
                        .009, .005)
            g.bead(case, '玄鸟 · 青睛', bird(.894, .111, .002), (.024, .021, .011), stone)
    clouds.finish()
    feathers.finish()


lacquer()
g.tassel(cord, (-2.278, -.149, -.015), (-2.45, -1.22, -.27), silk, red, gold, length=1.36)
g.photograph(__file__, detail=((-0.31, -.525, .04), 4.92),
             tilt=.254, cloth=('0b0e15', '252d34'))
