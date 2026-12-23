"""明·绣春刀 · 复原版。以绀地织金、缠枝莲和宫廷春仪为题。"""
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
from shared.blender.relief import bez, oval
from math import cos, pi, sin

g.begin('明·绣春刀', '《明史·职官志》与明人《出警图》仪仗设色，刀装为艺术推想。')
body = g.group('一 · 春水')
hilt = g.group('二 · 莲华')
case = g.group('三 · 绀地菱花')
cord = g.group('四 · 秋香结')

gold = g.finish('暖金 · 珠缘', 'ad692a', 'ffde88', .95, .235, detail_scale=87)
gilt = g.finish('浅金 · 枝叶', 'd9a356', 'fff0ad', .94, .263, scale=7, detail_scale=87)
bronze = g.finish('赤金 · 地', '70401b', 'db9843', .91, .32, scale=20, detail_scale=78)
black = g.finish('乌金 · 发蓝', '0c131e', '334054', .82, .32, scale=15, detail_scale=64)
blue = g.finish('绀青 · 锦地', '041536', '1f4969', .13, .50, silk=.095, scale=21,
                grain=(.28,1,1),bump=.26)
navy = g.finish('绀青 · 底纬', '07162b', '163751', .18, .53, silk=.086, scale=31,
                grain=(1,.25,.25),bump=.21)
thread = g.finish('绀青 · 经', '18335a', '4680a3', .32, .40, silk=.09)
cyan = g.finish('靛青 · 纬', '0d2138', '1d4774', .17, .43, silk=.08)
tawny = g.finish('秋香 · 丝', '87501c', 'daa241', .11, .41, silk=.16)
amber = g.finish('杏黄 · 丝', 'c67e35', 'ffc564', .15, .41, silk=.14)
red = g.finish('红宝 · 胭脂', '660611', 'c32729', .31, .195, coat=.39, detail_scale=76)
light = g.finish('春水 · 皓', 'a7b3c1', 'f5f5f3', .965, .20,
                 detail_scale=46, detail_spread=.036, bump=.05)
steel = g.finish('春水 · 澄', '8592a0', 'c9d2da', .96, .25,
                 detail_scale=46, detail_spread=.036, bump=.05)
blueing = g.finish('春水 · 碧', '334054', '707e98', .96, .265,
                   detail_scale=46, detail_spread=.036, bump=.05)


def arc(x):
    return .71 * (x/7.8)**2 - .04*x


def drawing(t):
    x = 7.95*t-.08
    bloom = max(0, (t-.825)/.175)
    w = .291*(1-.09*t)
    return x, arc(x)+.23*bloom**2, w * max(0, 1-bloom**1.8)**.82


g.panel(body, '春水 · 弧光', drawing, [
    (-1,-.667,light), (-.667,.294,steel), (.294,.365,blueing),
    (.365,.438,light), (.438,.671,blueing), (.671,.724,light), (.724,1,steel),
], gloss=.074, single_edged=True)


def lotus(mapper, x, y, radius, border, veins, *, petals=8, turn=0):
    for i in range(petals):
        a = turn + g.TAU*i/petals

        def to_plane(u,v):
            return x+radius*(u*cos(a)-v*sin(a)), y+radius*(u*sin(a)+v*cos(a))

        pts = bez((.17,0),(.40,.17),(.67,.41),(1,0),10)
        pts += bez((1,0),(.67,-.41),(.4,-.17),(.17,0),10)[1:]
        border.path(mapper,[to_plane(u,v) for u,v in pts],radius*.045,radius*.058)
        veins.path(mapper,[to_plane(u,0) for u in (.26,.49,.745)],radius*.052,radius*.047)
    border.path(mapper,oval(x,y,.212*radius,.212*radius),radius*.062,radius*.058)


def dish():
    # A scalloped disk perpendicular to the hilt. The inner petals face the camera.
    g.band(hilt,'莲台 · 金胎',.008,.12,.544,.544,bronze,sides=112)
    g.band(hilt,'莲台 · 乌地',-.050,.043,.507,.507,black,sides=112)
    for dx, r in [(-.037,.542), (.052,.536), (-.072,.49), (-.074,.275)]:
        g.lines(hilt,'莲台 · 金丝', [[(dx,y,z) for y,z in oval(0,0,r,r,100)[:-1]]],
                .014,gilt,closed=True)
    for i in range(12):
        a = g.TAU*i/12
        y, z = cos(a), sin(a)
        g.bead(hilt,'莲台 · 如意', (.012,.495*y,.495*z),(.076,.102,.102),bronze)
        g.bead(hilt,'莲台 · 金珠', (-.055,.514*y,.514*z),(.029,.039,.039),gilt)

    def face(u,v,h):
        return -.072-h,u,v

    petal = g.relief(hilt,'莲台 · 莲瓣',gilt)
    mid = g.relief(hilt,'莲台 · 蕊',gold)
    for i in range(12):
        theta = g.TAU*i/12
        def turn(r,w):
            return r*cos(theta)-w*sin(theta), r*sin(theta)+w*cos(theta)
        leaf = bez((.278,0),(.34,.02),(.393,.15),(.472,0))
        leaf += bez((.472,0),(.393,-.15),(.34,-.02),(.278,0))[1:]
        petal.path(face,[turn(r,w) for r,w in leaf],.009,.014)
        mid.path(face,[turn(r,0) for r in (.303,.388,.422)],.013,.011)
    petal.finish()
    mid.finish()


dish()


def sweep(x):
    return -.247*(x/2.37)**2


def hilt_brocade():
    g.profile(hilt,'绀青 · 柄',[(x,.207-.018*sin(t*pi),.18-.017*sin(t*pi))
              for t in g.series(52) for x in [-2.309+t*2.12]],blue,power=.79,axis=sweep)
    # A low layer of ribbed fabric catches light between the diagonal plaits.
    ribs = []
    for j in range(154):
        path = []
        t = (j+.5)/154
        for a in [g.TAU*q for q in g.series(52)[:-1]]:
            x = -2.29+2.13*t+.003*sin(14*a+j*pi)
            r = .208-.018*sin(t*pi)
            path.append((x,sweep(x)+r*g.signed(cos(a),.79),
                         (r-.027)*g.signed(sin(a),.79)))
        ribs.append(path)
    g.lines(hilt,'绀青 · 绫纹',ribs,.0068,navy,closed=True,quality=1)
    for sign in (1,-1):
        for thread_id, mat in enumerate((cyan,thread,cyan,thread,cyan,thread,cyan)):
            path = []
            for t in g.series(600):
                x = -2.29 + 2.13*t
                a = sign*(4*g.TAU*t + .108*(thread_id-3))
                r = .219-.019*sin(t*pi)+.008*sign*cos(8*g.TAU*t)+.0018*sin(72*g.TAU*t+thread_id)
                path.append((x,sweep(x)+r*g.signed(cos(a),.79),(r-.024)*g.signed(sin(a),.79)))
            g.lines(hilt,'缠丝 · 菱格',[path],.012,mat)
    for i in range(7):
        x = -2.038+.26625*i
        h = .188-.017*sin(pi*(i+1)/8)
        g.bead(hilt,'菱心 · 金星',(x,sweep(x),h),(.028,.021,.012),gilt)
        petals = []
        for sign in (-1,1):
            pts = bez((-.059,0),(-.022,.057),(.022,.057),(.059,0),16)
            petals.append([(x+u,sweep(x+u)+v*sign,h-.003-1.58*v*v) for u,v in pts])
        g.lines(hilt,'菱心 · 金梭',petals,.0044,bronze)
    for x in (-2.245,-.195):
        g.band(hilt,'柄 · 端饰',x,.224,.248,.218,bronze,axis=sweep,power=.75)
        g.band(hilt,'柄 · 黑带',x,.16,.252,.221,black,axis=sweep,power=.75)
        for dx in (-.092,.092):
            g.band(hilt,'柄 · 细缘',x+dx,.032,.256,.228,gilt,axis=sweep,power=.75)
        for j in range(16):
            t = g.TAU*j/16
            g.bead(hilt,'柄 · 连珠',(x,sweep(x)+.252*g.signed(cos(t),.75),
                   .224*g.signed(sin(t),.75)),(.034,.028,.027),gold)
    g.profile(hilt,'柄首 · 如意云',[(-2.673,.06,.03), (-2.651,.139,.068),
              (-2.586,.213,.135), (-2.522,.266,.174), (-2.41,.281,.203),
              (-2.354,.247,.2), (-2.315,.229,.19)],bronze,axis=sweep)
    x, y = -2.44, sweep(-2.44)
    g.bead(hilt,'柄首 · 金框',(x,y,.164),(.156,.214,.064),gold)
    g.bead(hilt,'柄首 · 乌地',(x,y,.195),(.128,.184,.046),black)
    edge = g.relief(hilt,'柄首 · 花',gilt)
    mid = g.relief(hilt,'柄首 · 蕊',gold)
    lotus(lambda u,v,h:(x+u,y+v*1.25,.244+h-.97*(u*u+v*v)),0,0,.118,edge,mid)
    edge.finish()
    mid.finish()
    g.bead(hilt,'柄首 · 花心',(x,y,.244),(.023,.027,.019),red)
    for x,span,w,h,mat in ((.175,.263,.327,.124,bronze),(.174,.188,.333,.131,black),
                           (.28,.026,.336,.136,gilt),(.081,.032,.335,.135,gold)):
        g.band(body,'刀身 · 花领',x,span,w,h,mat,axis=arc,power=.4)
    for y in (-.204,0,.204):
        g.bead(body,'花领 · 金星',(.168,y,.13),(.041,.041,.017),gold)


hilt_brocade()


def curve(x):
    return -1.31 + arc(x+.69) + .023*x


def silk_field(x,y,h):
    return x,curve(x)+y,.182*(1-abs(y/.359)**3.5)**(1/3.5)+h


def woven_field():
    rows = [(x,.359,.182) for t in g.series(92) for x in [-.824+7.935*t]]
    g.profile(case,'锦地',rows,blue,power=2/3.5,axis=curve)
    for side,mat in ((-1,cyan),(1,thread)):
        lines = []
        for i in range(54):
            x = -.454+i*.135
            lines.append([silk_field(x+.31*(2*t-1),side*.29*(2*t-1),0)
                          for t in g.series(18)])
        g.lines(case,'菱花 · 织纹',lines,.0039,mat,quality=1)
    for side in (-1,1):
        for y,mat,w in ((.290,gold,.007),(.278,black,.007),(.309,bronze,.005)):
            g.lines(case,'锦地 · 细缘',
                    [[silk_field(-.78+t*7.85,y*side,0) for t in g.series(145)]],w,mat)
    across = []
    for j in range(54):
        for k in (-1,1):
            x = -.454 + (j+.5)*.135
            across.append([silk_field(x+.31*(2*t-1),k*.29*(2*t-1),.0005)
                           for t in g.series(17)])
    g.lines(case,'锦地 · 暗花',across,.0026,navy,quality=1)
    flowers = g.relief(case,'宝相花 · 轮廓',gold)
    stems = g.relief(case,'宝相花 · 金叶',bronze)
    for x in (.45,2.28,3.98,5.66):
        lotus(silk_field,x,0,.15,flowers,stems)
        for sign in (-1,1):
            path = bez((.0,.188),(.226,.197),(.218,-.198),(.421,-.118))
            path += bez((.421,-.118),(.574,-.043),(.363,.105),(.351,-.038))[1:]
            stems.path(silk_field, [(x+sign*u,sign*v) for u,v in path],.01,.006)
            tip = bez((.173,.051),(.252,.151),(.354,.158),(.492,.156))
            tip += bez((.492,.156),(.418,.102),(.31,.181),(.173,.051))[1:]
            flowers.path(silk_field,[(x+sign*u,sign*v) for u,v in tip],.006,.005)
        g.bead(case,'锦地 · 团花心',silk_field(x,0,.006),(.022,.022,.01),gilt)
    flowers.finish()
    stems.finish()


woven_field()


def plaques():
    def wrap(x,span,w,h,mat):
        g.band(case,'端饰 · 金地',x,span,w,h,mat,axis=curve,power=.54)
    for x,dx in [(-.491,1),(6.763,-1)]:
        wrap(x,.72,.388,.211,bronze)
        wrap(x,.63,.391,.221,black)
        for u in (-.327,.327):
            wrap(x+u,.048,.398,.229,gold)
            wrap(x+u*.87,.015,.394,.226,gilt)

        def surface(u,v,h):
            return x+u,curve(x+u)+v,.221*(1-abs(v/.391)**(2/.54))**.27+h

        frieze = g.relief(case,'金地 · 缠枝',gilt)
        details = g.relief(case,'金地 · 花瓣',gold)
        lotus(surface,0,0,.173,frieze,details,petals=10,turn=.1)
        for s in (-1,1):
            for sign in (-1,1):
                stem = bez((0,.299),(.125,.176),(.208,.341),(.243,.179))
                stem += bez((.243,.179),(.274,.039),(.103,.131),(.197,.183))[1:]
                frieze.path(surface,[(sign*u,s*v) for u,v in stem],.010,.011)
                details.path(surface,[(sign*u,s*v) for u,v in
                        bez((.255,.048),(.169,.068),(.172,-.047),(.212,-.045))],.009,.012)
        frieze.finish()
        details.finish()
        g.bead(case,'花心 · 胭脂',surface(0,0,.01),(.048,.048,.021),red)
        # Taper the dark plaque into the brocade with a cloud-shaped outline.
        edge = [(0,.267),(.082,.236),(.134,.129),(.217,.097),(.269,0)]
        edge += [(u,-v) for u,v in edge[-2::-1]]
        for size,mat,h in ((1,gold,.215),(.84,black,.22)):
            g.plate(case,'如意云肩',[(x+dx*(.31+u*size),curve(x+dx*(.31+u*size))+v*size)
                    for u,v in edge],h,.06,mat,.011)
        g.bead(case,'云肩 · 金珠',(x+dx*.442,curve(x+dx*.442),.224),(.032,.032,.018),gilt)

    for x in (1.36,3.11):
        wrap(x,.333,.382,.223,bronze)
        wrap(x,.242,.389,.23,black)
        for side in (-1,1):
            wrap(x+side*.136,.034,.393,.239,gold)
        def surface(u,v,h):
            return x+u,curve(x+u)+v,.23*(1-abs(v/.389)**(2/.54))**.27+h
        border = g.relief(case,'小团花 · 蕊',gold)
        details = g.relief(case,'小团花 · 瓣',gilt)
        for dy in (-.198,0,.198):
            lotus(surface,0,dy,.094,border,details,petals=6)
        border.finish()
        details.finish()
        # Circular pendants on the face of the textile.
        y = curve(x)+.339
        g.bead(case,'佩环 · 座',(x,y,.075),(.098,.094,.099),bronze)
        g.bead(case,'佩环 · 花钉',(x,y,.164),(.05,.053,.026),gold)
        g.lines(case,'佩环 · 月', [[(u,v,.102) for u,v in oval(x,y+.153,.122,.134,54)[:-1]]],
                .024,gold,closed=True,quality=4)


plaques()
g.tassel(cord,(-2.527,-.413,-.003),(-2.576,-1.411,-.493),tawny,amber,gold,length=1.14)
g.photograph(__file__,detail=((-0.35,-.617,.06),5.31),tilt=.171,
             eye=(-.57,-.35,1),cloth=('121620','312d32'),floor=-.61)
