"""鸣鸿刀 · 复原版。取《洞冥记》赤鹊飞入云中的一瞬。"""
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
from math import cos, pi, sin, sqrt

g.begin('鸣鸿刀', '《洞冥记》卷三，赤鹊入云。传说主题的观赏性艺术复原。')
body = g.group('一 · 暮霞')
hilt = g.group('二 · 日轮')
bird = g.group('三 · 化鹊')
air = g.group('四 · 离羽')

gold = g.finish('流金', '9d4c15', 'ffd281', .93, .237, detail_scale=82)
bright = g.finish('金芒', 'd27b2c', 'ffeda9', .955, .205, detail_scale=82)
copper = g.finish('赤金', '6a2816', 'd57433', .92, .288, scale=16, detail_scale=71)
night = g.finish('玄羽 · 乌蓝', '101322', '373550', .77, .28, detail_scale=67)
wine = g.finish('飞羽 · 余烬', '340712', '940f26', .59, .29, coat=.16, scale=12, detail_scale=58)
ruby = g.finish('飞羽 · 朱砂', '8f0920', 'fd371e', .58, .27, coat=.18, scale=8, detail_scale=65)
ember = g.finish('飞羽 · 丹霞', 'bc2715', 'ff8433', .73, .255, scale=12, detail_scale=72)
flame = g.finish('日华 · 琥珀', 'cc2c08', 'ffaf22', .39, .17, coat=.42)
black = g.finish('玄玉', '07070c', '2b202a', .25, .30, coat=.28, scale=5)
cord = g.finish('赤丝', '540e21', 'ab201d', .16, .39, silk=.088)
steel = g.finish('暮霞 · 明', 'a29291', 'f1d9c3', .96, .205, detail_scale=38, detail_spread=.036, bump=.05)
plum = g.finish('暮霞 · 紫', '312339', '79617a', .95, .235, detail_scale=38, detail_spread=.036, bump=.05)
dusk = g.finish('暮霞 · 暗', '181931', '38374b', .93, .235, detail_scale=38, detail_spread=.036, bump=.05)


def silhouette(t):
    x = 7.65*t-.15
    end = max(0, (t-.76)/.24)
    y = .12*t+.54*t**3+.32*end**2
    return x, y, (.414-.12*t+.051*sin(2*pi*t)) * max(0, 1-end**1.5)**.82


cloud_surface = g.panel(body,'暮霞',silhouette,[(-1,-.61,steel),(-.61,-.577,gold),
        (-.577,0,plum),(0,.49,dusk),(.49,.52,copper),(.52,.8,plum),
        (.8,.862,bright),(.862,1,night)], gloss=.102, single_edged=True)


def ring(col, x, y, z, radius, thickness, mat, name):
    g.lines(col,name,[[(u,v,z) for u,v in oval(x,y,radius,radius,92)[:-1]]],
            thickness,mat,closed=True,quality=5)


def setting():
    g.profile(hilt,'玄玉 · 弧', [(-2.492,.202),(-2.32,.224),(-2.14,.194),
              (-1.8,.168),(-1.37,.177),(-1.02,.193),(-.67,.244),(-.30,.256),
              (-.27,.252),(-.245,.237),(-.226,.209),(-.213,.15)],black)
    for x, width, r in ((-2.276,.225,.239),(-1.792,.072,.189),(-1.133,.106,.209),(-.79,.206,.255)):
        g.band(hilt,'玄玉 · 套色',x,width,r,r,copper)
        g.band(hilt,'玄玉 · 绛',x,width*.62,r+.006,r+.006,wine)
        for s in (-1,1):
            g.band(hilt,'玄玉 · 金线',x+s*width*.43,.021,r+.016,r+.016,bright)
    for x,span,r,n in [(-2.153,.321,.195,10),(-1.753,.562,.18,17),(-1.068,.178,.212,6)]:
        paths = []
        for j in range(n):
            radius = r+.011*cos(g.TAU*j/n)
            paths.append([(x+(j+.52+.39*sin(5*a))*span/n, radius*cos(a), radius*sin(a))
                          for a in [t*g.TAU for t in g.series(90)[:-1]]])
        g.lines(hilt,'赤丝 · 涟漪',paths,.016,cord,closed=True,quality=2)
        edges = [[(u+.008,1.067*v,1.067*w) for u,v,w in path] for path in paths[1::3]]
        g.lines(hilt,'赤丝 · 暗线',edges,.0038,copper,closed=True,quality=1)

    x = -2.699
    ring(hilt,x,0,.0,.316,.072,copper,'日环')
    ring(hilt,x,0,.044,.337,.027,bright,'金晕')
    ring(hilt,x,0,.056,.286,.018,gold,'内晕')
    g.bead(hilt,'曜心',(x,0,.006),(.159,.159,.106),wine)
    g.bead(hilt,'红日',(x,0,.049),(.112,.112,.08),flame)
    ring(hilt,x,0,.091,.135,.014,bright,'日华')
    for i in range(12):
        a = g.TAU*i/12
        rays = []
        for t in g.series(13):
            r = .126+.159*t
            b = a+.32*t
            rays.append((x+r*cos(b),r*sin(b),.047+.038*sin(pi*t),1.35-.64*t))
        g.lines(hilt,'日轮 · 十二芒',[rays],.016,gold,quality=3)
        g.bead(hilt,'日轮 · 星',(x+.313*cos(a),.313*sin(a),.072),(.022,.022,.019),ruby)

    # Seat the open halo on a bronze backplate spanning the gap beneath the wings.
    g.plate(hilt,'影轮 · 承盘',oval(-.045,0,.507,.507,96)[:-1],.074,.236,copper,.029)
    g.plate(hilt,'影轮 · 内座',oval(-.045,0,.452,.452,96)[:-1],.149,.096,copper,.018)
    ring(hilt,-.045,0,-.162,.459,.012,gold,'影轮 · 背缘')
    ring(hilt,-.045,0,.047,.513,.063,copper,'影轮')
    ring(hilt,-.045,0,.092,.543,.021,gold,'外辉')
    ring(hilt,-.045,0,.105,.487,.018,bright,'内辉')
    for i in range(36):
        a = g.TAU*i/36
        g.bead(hilt,'星芒',(-.045+.516*cos(a),.516*sin(a),.112),
               (.019,.019,.014),bright,sides=16)


setting()


def feather(col, name, path, z, width, lift, mat, *, tilt=0, trim=gold):
    """A cambered vane over a curved shaft. Fine side strokes follow its bend."""
    n = len(path)-1

    def point(i,v):
        t = i/n
        x,y = path[i]
        p,q = path[max(0,i-1)], path[min(n,i+1)]
        dx,dy = q[0]-p[0],q[1]-p[1]
        fan = .012+sin(t*pi)**.74*(1.11-.49*t)
        if col == air:
            notch = max(0, cos(i*1.58+v*.34))**6
            fan *= 1-.16*notch*abs(v)**4
        shift = v*width*fan/sqrt(dx*dx+dy*dy)
        height = z+lift*t+width*fan*(.375*(1-v*v)+tilt*v)
        return x-dy*shift, y+dx*shift, height

    verts, faces = [], []
    for i in range(n+1):
        for j in range(9):
            verts.append(point(i,j/4-1))
            if i and j:
                k = len(verts)-1
                faces.append((k-10,k-1,k,k-9))
    g.mesh(col,name,verts,faces,mat)
    outline = [[(*point(i,v),.17+.83*sin(pi*i/n)**.48)
                for i in range(n+1)] for v in (-1,0,1)]
    g.lines(col,name+' · 金翎',outline,width*.068,trim,quality=2)
    ribs = []
    for i in range(4,n-5,4):
        for s in (-1,1):
            ribs.append([(*point(i+j,s*.184*j),1-j*.157) for j in range(6)])
    g.lines(col,name+' · 羽丝',ribs,width*.030,copper,quality=1)


def wing(side):
    # A fan of primaries, a second overlapping row, then the small covert feathers.
    def stroke(points, i, z, width, rise, material, label):
        swept = [(x-.12*y if side<0 else x, y*side*(.92 if side<0 else 1)) for x,y in points]
        path = bez(*swept,n=45)
        feather(bird,label,path,z+i*.011,width,rise,material,tilt=.145*side,
                trim=bright if i%3==0 else gold)

    for i in range(9):
        t = i/8
        tip = (-1.32+1.51*t, .375+.887*sin(.5*pi*t)-.115*t)
        path = [(.214-.38*(1-t),.089),(-.496+.802*t,.305),
                (-.966+1.453*t,.317+.76*t),tip]
        stroke(path,i,.163,.137-.018*t,.064+.055*t,
               (wine,ruby,wine,ruby,ruby,ember,wine,ruby,ember)[i],'初列 · 长翎')
    for i in range(8):
        t = i/7
        tip = (-.884+1.15*t,.212+.596*sin(.5*pi*t))
        path = [(.173,.051),(-.252+.52*t,.171),(-.565+.93*t,.218+.47*t),tip]
        stroke(path,i,.286,.113,.051,night if i<4 else wine,'次列 · 乌羽')
    for i in range(6):
        t = i/5
        tip = (-.606+.811*t,.132+.393*sin(.5*pi*t))
        path = [(.143,.042),(-.202+.36*t,.102),(-.374+.535*t,.14+.225*t),tip]
        stroke(path,i,.364,.091,.064,ember if i%2 else ruby,'内列 · 绛羽')


for sign in (-1,1):
    wing(sign)


def magpie():
    # Long paired tail and short overlapping breast plumage.
    for i in range(5):
        s = i-2
        y = s*.112
        path = bez((.19,0),(-.282,y*.05),(-.51,y*.55),(-1.462+.232*abs(s),y),n=46)
        feather(bird,'长尾 · 流光',path,.411-.02*abs(s),.089,-.156,
                (wine,ruby,night,ruby,wine)[i],trim=bright)
    g.bead(bird,'赤鹊 · 腹',(.055,0,.228),(.313,.148,.132),wine)
    g.bead(bird,'赤鹊 · 身',(.055,0,.386),(.406,.196,.109),wine)
    for j in (-1,1):
        for i in range(4):
            path = bez((.269,j*(.011+.018*i)),(.091,j*(.037+i*.043)),
                       (-.095,j*(.053+i*.037)),(-.424+i*.089,j*(.054+.041*i)),n=34)
            feather(bird,'赤鹊 · 胸',path,.535-i*.007,.054,-.056,
                    (ember,ruby,wine,ruby)[i],trim=gold)
    g.bead(bird,'赤鹊 · 首',(.358,.035,.416),(.213,.157,.122),ruby)
    beak = [(.469,.102),(.599,.079),(.848,.036),(.61,-.041),(.479,-.064)]
    g.plate(bird,'赤鹊 · 喙影',beak,.47,.086,night,.013)
    g.plate(bird,'赤鹊 · 金喙',[(x*.94+.033,y*.84+.005) for x,y in beak],
            .48,.031,bright,.006)
    g.lines(bird,'赤鹊 · 喙线',[[(.507,.021,.48),(.658,.022,.48),(.809,.034,.48)]],.005,wine)
    ring(bird,.418,.067,.532,.047,.011,bright,'赤鹊 · 金目')
    g.bead(bird,'赤鹊 · 瞳',(.418,.067,.525),(.039,.039,.032),black)
    g.bead(bird,'赤鹊 · 流盼',(.433,.077,.553),(.009,.009,.008),bright)
    for i in range(3):
        path = bez((.486,.103+i*.01),(.391,.21),(.231,.14+i*.035),
                   (.073-.059*i,.218+i*.059),n=34)
        feather(bird,'赤鹊 · 冠',path,.504-i*.014,.044,-.028,
                (night,ruby,ember)[i],trim=bright)


magpie()


def cloud_trail():
    # Painted cloud curls echo the outstretched feathers.
    def mark(x,v,h):
        return cloud_surface((x+.15)/7.65, v, h)

    curls = g.relief(body,'云 · 金丝',gold)
    sparks = g.relief(body,'云 · 赤霞',ruby)
    for i in range(3):
        for s in (-1,1):
            x = .819+i*(.951 if s>0 else 1.043)
            points = bez((x,.051),(x+.21,.39),(x+.64,.516),(x+.805,.258))
            points += bez((x+.805,.258),(x+.899,.087),(x+.612,.019),(x+.586,.172))[1:]
            points += bez((x+.586,.172),(x+.58,.289),(x+.738,.262),(x+.689,.176))[1:]
            curls.path(mark,[(u,v*s) for u,v in points],.012-.001*i,.007)
            wisps = bez((x+.11,.047),(x+.218,.172),(x+.455,.302),(x+.553,.167))
            sparks.path(mark,[(u,v*s) for u,v in wisps],.011-.001*i,.007)
    for i in range(7):
        x = 3.905+.345*i
        w = .092-i*.007
        yc = -.13 if i%2 else .13
        pts = [(x-w,yc),(x,yc+.092),(x+w,yc),(x,yc-.092),(x-w,yc)]
        curls.path(mark,pts,.009,.005)
    curls.finish()
    sparks.finish()


cloud_trail()
for x,y,length,dy,width,z,mat in [
    (.973,1.012,1.175,.345,.127,-.109,ruby),
    (2.32,1.481,.593,.32,.059,-.233,ember),
    (2.95,.939,.88,.297,.089,-.184,wine),
    (1.529,-.975,1.124,-.199,.128,-.22,wine),
    (3.141,-1.209,.627,.177,.069,-.18,ember),
    (4.202,-.773,1.293,-.134,.106,-.029,ruby),
    (5.938,-.743,.609,.197,.067,-.124,wine),
]:
    path = bez((x,y),(x+.28*length,y+dy*.66-.19*length),
               (x+.55*length,y+dy*.49+.086*length),(x+length,y+dy),n=54)
    feather(air,'离羽',path,z,width,.093,mat,tilt=.20,trim=bright)

g.photograph(__file__,detail=((.02,0,.213),5.08),tilt=.152,eye=(-.207,-.323,1),
             cloth=('100f1a','3d1b25'),floor=-.464,ratio=.48)
