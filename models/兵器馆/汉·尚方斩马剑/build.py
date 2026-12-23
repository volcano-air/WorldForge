"""汉·尚方斩马剑 · 复原版。玉色、朱云和白螭。"""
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
from shared.blender.relief import bez
from math import cos, pi, sin

g.begin('汉·尚方斩马剑', '《汉书·朱云传》剑名，结合汉代玉剑饰所作的艺术复原。')
body = g.group('一 · 秋水')
hilt = g.group('二 · 玉具')
case = g.group('三 · 云气漆衣')
clasp = g.group('四 · 蟠螭剑璏')
cord = g.group('五 · 青绶')

jade = g.finish('白玉 · 烟絮', '82a99b', 'fff4cd', .06, .29, scale=5, detail_scale=24,
                translucence=.18, coat=.19, bump=.035)
cream = g.finish('白玉 · 乳光', 'abc9b1', 'fff9de', .04, .26, scale=11, detail_scale=45,
                 translucence=.16, coat=.23, bump=.028)
shadow = g.finish('玉阴 · 浅碧', '243f35', '7d9984', .24, .34, scale=12, detail_scale=57)
brass = g.finish('金 · 茶影', '78502b', 'dfaa58', .95, .28, detail_scale=73)
gold = g.finish('金 · 束光', 'b5823c', 'fee3a7', .96, .225, detail_scale=86)
night = g.finish('乌漆', '090f13', '302528', .18, .34, coat=.12)
red = g.finish('漆 · 朱砂', '6c1814', 'ce371e', .23, .34, coat=.16, scale=3.5)
ink = g.finish('漆 · 黑云', '1d0b09', '421308', .16, .35, coat=.08, detail_scale=66)
silk = g.finish('苍丝', '032528', '1b645f', .12, .42, silk=.14)
thread = g.finish('柳丝', '435f50', '97b993', .16, .40, silk=.12)
steel = g.finish('秋水 · 清光', '9cacbb', 'e0e9ed', .95, .232,
                 detail_scale=42, detail_spread=.036, bump=.05)
blue = g.finish('秋水 · 远山', '485976', '879aa9', .96, .245, detail_scale=42, detail_spread=.036, bump=.05)
silver = g.finish('秋水 · 雪', 'c1cdd2', 'f9ffff', .98, .182, detail_scale=42, detail_spread=.036, bump=.05)


def drawing(t):
    cap = max(0, (t - .87) / .13)
    return -.043 + 8.22*t, 0, .305*(1-.155*t) * max(0, 1-cap**1.18)**.82


g.panel(body, '秋水', drawing, [
    (-1, -.77, silver), (-.77, -.075, blue), (-.075, 0, steel),
    (0, .075, silver), (.075, .77, steel), (.77, 1, silver),
], gloss=.094)


def pommel():
    g.band(hilt, '绶地', -1.44, 2.41, .184, .184, night)
    # Two opposite plaits. Within each plait the fine strands wind around one another.
    g.lines(hilt,'墨地 · 绕丝', [[(-2.53+t*2.23,.184*cos(a),.184*sin(a))
             for t in g.series(4100) for a in [g.TAU*102*t]]], .0108,night)
    for hand in (-1, 1):
        paths = []
        for offset in (0,pi):
            for j in range(6):
                path = []
                for t in g.series(1100):
                    a = hand*(5.25*g.TAU*t+.066*(j-2.5)) + offset
                    r = .203 + .007*hand*cos(10.5*g.TAU*t) + .0014*sin(94*g.TAU*t+j*.88)
                    path.append((-2.54+2.23*t, r*cos(a), r*sin(a)))
                paths.append(path)
        g.lines(hilt, '绶 · 交菱', paths, .0075, silk,quality=1)
    for x in (-2.48, -1.41, -.38):
        g.band(hilt, '一束', x, .151, .22, .22, brass)
        g.band(hilt, '间玉', x, .101, .227, .227, jade)
        for d in (-.067, .067):
            g.band(hilt, '金扣', x+d, .027, .232, .232, gold)

    g.profile(hilt, '承盘', [(-2.75, .361), (-2.72, .366), (-2.66, .346), (-2.63, .29),
              (-2.61, .252), (-2.56, .222), (-2.48, .212)], brass)
    g.band(hilt, '玉剑首', -2.800, .166, .370, .370, jade)
    g.band(hilt, '剑首 · 乳环', -2.879, .045, .316, .316, cream)
    g.band(hilt, '剑首 · 沉晕', -2.9, .026, .235, .235, shadow)
    g.band(hilt, '剑首 · 三旋', -2.914, .017, .204, .204, jade)
    g.band(hilt, '剑首 · 中心', -2.935, .041, .054, .054, gold)
    paths = []
    for i in range(24):
        theta = g.TAU*i/24
        paths.append([(-2.801+.044*cos(a), .370*cos(theta+.085*sin(a)),
                       .370*sin(theta+.085*sin(a))) for a in [g.TAU*t for t in g.series(20)]])
    g.lines(hilt, '剑首 · 谷纹', paths, .009, cream, closed=True)
    for dx, r, mat in ((-.308, .252, brass), (-.265, .255, gold), (-.231, .25, night)):
        g.band(hilt, '玉格承座', dx, .052, r, .189, mat, power=.68)


pommel()


def guard():
    points = [(-.25, 0), (-.23, .256), (-.155, .410), (-.122, .512),
              (.045, .566), (.127, .543), (.117, .392), (.168, .264), (.33, .085), (.37, 0)]
    points += [(x, -y) for x, y in points[-2:0:-1]]
    g.plate(hilt, '玉格 · 兽面', points, .231, .462, jade, .038)
    for side in (-1, 1):
        def surface(x, y, h):
            return x, side*y, .231+h

        eyebrow = bez((-.155, .103), (-.032, .034), (.105, .178), (.056, .298))
        eyebrow += bez((.056, .298), (-.008, .418), (-.091, .37), (-.075, .49))[1:]
        g.lines(hilt, '玉格 · 眉', [[surface(x,y,0) for x,y in eyebrow]], .024, cream)
        g.lines(hilt, '玉格 · 伏线',
                [[surface(x-.028,y+.021,-.002) for x,y in eyebrow]], .007, shadow)
        g.bead(hilt, '玉格 · 目', surface(-.073, .223, 0), (.076,.097,.021), shadow)
        g.bead(hilt, '玉格 · 瞳', surface(-.077,.223,.015), (.061,.079,.025), cream)
        g.bead(hilt, '神采', surface(-.060,.223,.039), (.018,.019,.009), brass)
        lip = bez((-.174,.036), (-.011,.01), (.109,.045), (.149,.108))
        lip += bez((.149,.108), (.172,.18), (.242,.082), (.232,.03))[1:]
        g.lines(hilt, '玉格 · 颊', [[surface(x,y,0) for x,y in lip]], .016, cream)
        for j in range(3):
            path = bez((-.143+.061*j,.301+.061*j), (-.165+.06*j,.366+.057*j),
                       (-.109+.06*j,.425+.042*j), (-.085+.06*j,.443+.028*j))
            g.lines(hilt, '玉格 · 鬣', [[surface(x,y,0) for x,y in path]], .008, cream)
    g.bead(hilt, '玉格 · 鼻', (.204, 0, .228), (.067, .049, .038), cream)


guard()


def axis(x):
    return -1.18 + .037*x


def field(x, y, h):
    return x, axis(x)+y, .198*(1-abs(y/.36)**4)**.25+h


def clouds():
    def wrap(x, span, w, z, mat):
        g.band(case, '剑衣 · 端饰', x, span, w, z, mat, axis=axis, power=.5)

    wrap(3.265, 8.12, .36, .198, red)
    for x in (-.694, 6.914):
        wrap(x, .219, .38, .225, night)
        for d in (-.097,.097):
            wrap(x+d, .032, .386, .234, gold)
        wrap(x, .055, .384, .227, brass)
    g.profile(case, '玉珌 · 舒云', [(7.01,.370,.21), (7.07,.375,.214),
              (7.21,.383,.222), (7.39,.422,.235), (7.46,.418,.237),
              (7.49,.391,.224)], jade, power=.5, axis=axis)
    for side in (-1,1):
        for y,r,mat in ((.319,.016, ink),(.288,.009,gold),(.26,.016,ink)):
            g.lines(case, '漆 · 边线', [[field(x,side*y,0) for x in (-.61,6.82)]],r,mat)
        for j in range(3):
            y = side*(.075+j*.098)
            pts = bez((7.08,y), (7.2,y+.146*side), (7.33,y-.112*side), (7.42,y))
            g.lines(case,'珌 · 云尾', [[(x,axis(x)+v,
                (.214+.064*(x-7.07))*(1-(v/.39)**4)**.25) for x,v in pts]], .013, cream)

    cloud = g.relief(case, '朱地 · 大云', ink)
    tracer = g.relief(case, '朱地 · 金丝', gold)
    for x0, span in [(-.58,1.15), (2.59,1.54), (4.11,1.42), (5.51,1.29)]:
        for side in (-1,1):
            def ground(t, y, h):
                return field(x0 + (t if side == 1 else 1-t)*span, side*y, h)

            wave = bez((.031,.008),(.34,-.23),(.48,.307),(.829,.18),32)
            wave += bez((.829,.18),(1,.12),(.819,-.076),(.713,.038),22)[1:]
            wave += bez((.713,.038),(.642,.126),(.812,.147),(.793,.075))[1:]
            cloud.path(ground, wave, .033,.006)
            tracer.path(ground, [(x,y+.012) for x,y in wave], .005,.010)
            plume = bez((.043,.062),(.22,-.068),(.388,.116),(.347,.175))
            plume += bez((.347,.175),(.29,.25),(.166,.176),(.227,.123))[1:]
            cloud.path(ground,plume,.016,.006)
            tracer.path(ground, bez((.373,.154),(.48,.24),(.56,.248),(.635,.219)), .009,.006)
            g.bead(case,'星点', ground(.137,.157,0), (.021,.021,.006),gold)
    cloud.finish()
    tracer.finish()


clouds()


def dragon():
    """A curling chi on the jade slide. Width changes along each brush stroke."""
    def place(x, y, h):
        return .60+x, axis(.60+x)+y, .319+h

    outline = [(.014,.194), (.102,.254), (1.875,.254), (1.979,.192)]
    outline += [(x,-y) for x,y in reversed(outline)]
    for mat, scale, z, deep in [(brass,1,.24,.08),(jade,1,.32,.105),(shadow,.93,.322,.03)]:
        g.plate(clasp,'剑璏 · 伏枕', [place(x,y*scale,0)[:2] for x,y in outline],
                z,deep,mat,.018)
    g.plate(clasp,'璏 · 白玉地', [place(.055+x*.946,y*.86,0)[:2] for x,y in outline],
            .329,.046,jade,.018)

    def stroke(name, pts, r, lift, mat=cream, ends=(.7,.15)):
        path = []
        for (u,v),t in zip(pts,g.series(len(pts)-1)):
            fade = 1 - (1-ends[0])*(1-t)**5 - (1-ends[1])*t**4
            path.append((*place(u,v,lift*fade+.009),fade))
        g.lines(clasp,name,[path],r,mat,quality=4)

    spine = bez((.41,.091),(.59,-.232),(.76,-.093),(.94,.064),28)
    spine += bez((.94,.064),(1.32,.374),(1.31,-.296),(1.63,-.109),30)[1:]
    spine += bez((1.63,-.109),(1.88,.054),(1.69,.234),(1.518,.104),24)[1:]
    spine += bez((1.518,.104),(1.435,.043),(1.578,-.073),(1.612,.031))[1:]
    stroke('螭 · 腾身',spine,.074,.015,ends=(.93,.14))
    stroke('螭 · 脊线',spine,.007,.088,shadow,ends=(.93,.14))
    for start,c1,c2,end,tip in [
        ((.572,-.081),(.425,-.154),(.373,-.007),(.291,-.111),(.139,-.125)),
        ((.654,-.08),(.813,.04),(.613,.216),(.575,.132),(.483,.163)),
        ((1.062,.125),(.957,.172),(.946,-.085),(.844,-.11),(.743,-.14)),
        ((1.253,.044),(1.427,-.004),(1.243,.177),(1.409,.147),(1.53,.17)),
    ]:
        limb = bez(start,c1,c2,end)
        limb += bez(end,(end[0]-.024,end[1]-.042),(tip[0]+.04,tip[1]-.024),tip)[1:]
        stroke('螭 · 勾爪',limb,.031,.022,ends=(1,.37))
    for x,y,a,b in ((.365,.076,.118,.076),(.251,.035,.102,.053),(.186,.051,.05,.045)):
        g.bead(clasp,'螭 · 回首',place(x,y,.034),(a,b,.052),cream)
    g.bead(clasp,'螭 · 眼窝',place(.333,.075,.086),(.025,.022,.01),shadow)
    g.bead(clasp,'螭 · 眼',place(.331,.076,.093),(.013,.015,.01),gold)
    stroke('螭 · 长角',bez((.361,.095),(.421,.202),(.507,.189),(.548,.083)),.026,.065)
    stroke('螭 · 吟',bez((.188,.042),(.133,-.001),(.207,-.065),(.254,-.03)),.013,.043)


dragon()
g.tassel(cord, (-2.673,-.189,-.025), (-2.705,-1.257,-.261),
         silk,thread,brass,length=1.46,width=.134)
g.photograph(__file__, detail=((.254,-.54,.036),5.34), eye=(-.44,-.34,1),
             tilt=.209, cloth=('101519','333735'), floor=-.396)
