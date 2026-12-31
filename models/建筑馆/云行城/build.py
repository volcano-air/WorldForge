"""云行城 | 一座携着春水远行的园子。原创幻想建筑，以米为造型单位。"""
import math
import random
import sys
from math import sin, cos, sqrt, atan2, pi, tau, radians
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parent
PROJECT = next(p for p in MODEL_DIR.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(PROJECT))
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork
    raise SystemExit(launch_artwork(__file__, sys.argv[1:], defaults=[["--build-only"]]))

from mathutils import Matrix, Vector
from shared.blender.exhibit import configure_preview, save_exhibit

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene["作品"] = "云行城 · 春水过千山"
scene["方位"] = "南向 −Y，园坪 8.40 m"

# Display sRGB swatches. All shaders use the same metre scale, including linked details.
COLORS = dict(
    ink="192f43", blue="204c61", tile="266b79", jade="116160", aqua="4a9995",
    gold="f7bc5d", bronze="ae5d37", brass="ce8c45", gem="47d9cb", pearl="ffe1a0",
    red="b63425", wine="6c241e", wood="a4522d", ivory="ffebcd", paper="ffce87",
    stone="e5d7bc", rock="778a88", sand="d4b991", paving="958d7e", path="c6beab", path2="b7b09e", slate="536672",
    bark="603425", pine="176251", leaf="529345", lime="9ac857", pink="fd94a3",
    blush="ffd1cc", rose="d74d62", water="50bdb1", silk="e54c31", mist="b4d5dc")
materials = {}


def material(key):
    if key in materials:
        return materials[key]
    rgb = tuple((int(COLORS[key][i:i+2], 16) / 255)**2.2 for i in (0, 2, 4))
    m = bpy.data.materials.new("云行 · " + key)
    materials[key] = m
    m.diffuse_color = (*rgb, 1)
    if bpy.app.version < (5, 0, 0) or m.node_tree is None:
        m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    metal = dict(gold=.82, bronze=.73, brass=.68).get(key, 0)
    glazed = key in ("jade", "aqua", "blue", "tile", "red", "wine", "gem")
    timber = key in ("wood", "wine", "bark", "red")
    foliage = key in ("pine", "leaf", "lime", "rose", "blush", "pink")
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = (
        .18 if key in ("water", "gem") else .31 if metal else .39 if glazed else .66)
    if glazed or metal:
        bs.inputs["Coat Weight"].default_value = .18 if glazed else .09
        bs.inputs["Coat Roughness"].default_value = .24
    if key in ("paper", "pearl", "gem", "silk"):
        bs.inputs["Emission Color"].default_value = (*rgb, 1)
        bs.inputs["Emission Strength"].default_value = dict(paper=.65, pearl=1.15, gem=.32, silk=.20)[key]
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    if key != "mist":
        coord = nodes.new("ShaderNodeTexCoord")
        coord.location = (-1040, 120)
        source = coord.outputs["Object"]
        if timber:
            scale = nodes.new("ShaderNodeVectorMath")
            scale.operation = "MULTIPLY"
            scale.inputs[1].default_value = (3.4, 3.4, .44)
            scale.location = (-840, 120)
            link(source, scale.inputs[0])
            source = scale.outputs[0]
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-615, 185)
        noise.inputs["Scale"].default_value = (
            2.9 if timber or foliage else 1.7 if key == "water" else 11 if metal else 5)
        noise.inputs["Detail"].default_value = 3.
        noise.inputs["Roughness"].default_value = .61
        link(source, noise.inputs["Vector"])
        tint = nodes.new("ShaderNodeValToRGB")
        tint.location = (-355, 240)
        spread = .34 if foliage or timber or key in ("water", "rock") else .16 if metal else .21
        for stop, t in zip(tint.color_ramp.elements, (-1, 1)):
            stop.position = .5 + t*.28
            stop.color = (*(c*(1+t*spread) for c in rgb), 1)
        link(noise.outputs[0], tint.inputs[0])
        link(tint.outputs[0], bs.inputs["Base Color"])
        if not foliage:
            bump = nodes.new("ShaderNodeBump")
            bump.location = (-280, -95)
            bump.inputs["Strength"].default_value = .15
            bump.inputs["Distance"].default_value = .008 if glazed or metal else .027
            link(noise.outputs[0], bump.inputs["Height"])
            link(bump.outputs[0], bs.inputs["Normal"])
    return m


# Batches follow visible assemblies. Small ornaments cost faces, not Blender objects.
batches = []
parts = None
room = None


def section(name):
    global room
    room = bpy.data.collections.new(name)
    scene.collection.children.link(room)


def group(name):
    global parts
    parts = [name, room, [], [], [], [], {}]
    batches.append(parts)


def mesh(mat, verts, faces, smooth=False):
    _, _, points, polys, ids, shade, slots = parts
    i = len(points)
    points.extend(tuple(v) for v in verts)
    j = slots.setdefault(mat, len(slots))
    for f in faces:
        polys.append(tuple(i + k for k in f))
        ids.append(j)
        shade.append(smooth)


def flush():
    for name, collection, points, polys, ids, shade, slots in batches:
        if not polys:
            continue
        data = bpy.data.meshes.new(name)
        data.from_pydata(points, [], polys)
        for key in slots:
            data.materials.append(material(key))
        data.polygons.foreach_set("material_index", ids)
        data.polygons.foreach_set("use_smooth", shade)
        if data.validate(verbose=False):
            raise ValueError("网格需修复 " + name)
        data.update()
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        if name == "摄影地坪":
            obj.hide_set(True)
        points.clear()
        polys.clear()
        ids.clear()
        shade.clear()
    batches.clear()


def box(mat, c, size, angle=0):
    x, y, z = c
    w, d, h = (s/2 for s in size)
    u, v = cos(angle), sin(angle)
    mesh(mat, [(x+u*i-v*j, y+v*i+u*j, z+k) for k in (-h, h)
               for i, j in ((-w,-d),(w,-d),(w,d),(-w,d))],
         [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def basis(axis):
    w = Vector(axis).normalized()
    ref = Vector((0, 0, 1) if abs(w.z) < .87 else (1, 0, 0))
    u = ref.cross(w).normalized()
    return u, w.cross(u)


def strips(n, rows, closed=False):
    for k in range(rows if closed else rows-1):
        a, b = k*n, ((k+1) % rows)*n
        for i in range(n):
            j = (i+1) % n
            yield a+i, a+j, b+j, b+i


def rod(mat, a, b, r, n=10, r2=None):
    a, b = Vector(a), Vector(b)
    if (b-a).length < 1e-6:
        return
    u, v = basis(b-a)
    dirs = [u*cos(tau*j/n)+v*sin(tau*j/n) for j in range(n)]
    r2 = r if r2 is None else r2
    p = [a+d*r for d in dirs] + [b+d*r2 for d in dirs]
    mesh(mat, p, [*strips(n, 2), tuple(reversed(range(n))), tuple(range(n, 2*n))], True)
    parts[5][-2:] = [False, False]


def tube(mat, points, r, n=8, closed=False):
    path = [Vector(v) for v in points]
    radii = [r]*len(path) if isinstance(r, (int, float)) else list(r)
    if closed and (path[0]-path[-1]).length < 1e-6:
        path.pop()
        radii.pop()
    rings = []
    for i, p in enumerate(path):
        before = path[i-1] if i or closed else p
        after = path[(i+1) % len(path)] if i+1 < len(path) or closed else p
        tangent = (after-before).normalized()
        if not i:
            u, v = basis(tangent)
        else:
            u = (u-tangent*u.dot(tangent)).normalized()
            if u.length < .01:
                u, v = basis(tangent)
            v = tangent.cross(u)
        rings.extend(p + (u*cos(tau*j/n)+v*sin(tau*j/n))*radii[i] for j in range(n))
    mesh(mat, rings, strips(n, len(path), closed), True)


def torus(mat, c, axis, R, r, n=40, m=8):
    u, v = basis(axis)
    c = Vector(c)
    tube(mat, [c+(u*cos(tau*j/n)+v*sin(tau*j/n))*R for j in range(n)], r, m, True)


def lathe(mat, c, profile, n=32):
    x, y, z = c
    rows, points, faces = [], [], []
    for radius, h in profile:
        if abs(radius) < 1e-7:
            rows.append([len(points)])
            points.append((x,y,z+h))
        else:
            rows.append(list(range(len(points), len(points)+n)))
            points.extend((x+radius*cos(tau*j/n),y+radius*sin(tau*j/n),z+h) for j in range(n))
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i+1) % n
            if len(a) == 1 and len(b) > 1:
                faces.append((a[0],b[j],b[i]))
            elif len(b) == 1 and len(a) > 1:
                faces.append((a[i],a[j],b[0]))
            elif len(a) == len(b) == n:
                faces.append((a[i],a[j],b[j],b[i]))
    mesh(mat, points, faces, True)


def ball(mat, c, size, n=12, rings=7, angle=0):
    a, b, h = (size,)*3 if isinstance(size, (int, float)) else size
    x, y, z = c
    u, v = cos(angle), sin(angle)
    p = [(x,y,z-h)]
    for k in range(1, rings):
        t = pi*(k/rings-.5)
        for j in range(n):
            i, l = a*cos(t)*cos(tau*j/n), b*cos(t)*sin(tau*j/n)
            p.append((x+u*i-v*l,y+v*i+u*l,z+h*sin(t)))
    p.append((x,y,z+h))
    f = [(0,1+(i+1)%n,1+i) for i in range(n)]
    f.extend(tuple(j+1 for j in q) for q in strips(n,rings-1))
    f.extend((len(p)-1-n+i,len(p)-1-n+(i+1)%n,len(p)-1) for i in range(n))
    mesh(mat, p, f, True)


def grid(mat, rows, smooth=True, flip=False):
    n = len(rows[0])
    faces = [(k,k+1,k+1+n,k+n) for j in range(len(rows)-1) for k in range(j*n,(j+1)*n-1)]
    mesh(mat, [p for row in rows for p in row], [f[::-1] for f in faces] if flip else faces, smooth)


def oval(a, b, z, t):
    return Vector((a*cos(t), b*sin(t), z))


def belt(mat, rows, n=144):
    """Concentric turned elliptical profiles, bottom to top."""
    mesh(mat, [oval(*p, tau*i/n) for p in rows for i in range(n)], strips(n, len(rows)), True)


def rim(mat, a, b, z, r, n=144):
    tube(mat, [oval(a,b,z,tau*i/n) for i in range(n)], r, 8, True)


def hull():
    section("01  承露盘 · 铜胎与莲萼")
    group("旋盘 · 累丝腰线")
    belt("ink", [(1.0, .8, 2.43), (4.7,3.2,2.67), (6.6,4,3), (10.7,8,4.6),
                 (12.4,9.7,5.55), (13.15,10.24,6.62), (14.58,11.58,7.82)])
    ball("brass", (0,0,2.42), (1.55,1.25,.48), 40)
    for a,b,z,th in ((4.5,3.11,2.66,.13),(6.6,4,3,.21),(10.75,8,4.6,.14),
                     (12.4,9.7,5.55,.19),(13.13,10.27,6.59,.22),(14.55,11.55,7.82,.18)):
        rim("bronze",a,b,z,th)
        rim("gold",a+.045,b+.045,z+.8*th,th*.37)
    for i in range(36):
        t = tau*i/36
        tube("brass", [oval(a,b,z,t+.26*(1-j/4)) for j,(a,b,z) in enumerate(
            ((1.3,1.1,2.37),(4.7,3.25,2.59),(6.6,4,2.93),(8.6,6.05,3.70),(10.7,8,4.59)))], .073)
    # Two alternating courses of cantilevered petals. Raised midrib and rolled hem.
    for tier in range(2):
        group(("垂莲 · 内层铜叶", "垂莲 · 外层翡翠釉")[tier])
        count = 30 if tier else 24
        for j in range(count):
            a = tau*(j+.5*tier)/count
            def leaf(u, v):
                w = (.05+.97*sin(v*pi*.665)**.68)*pi/count
                z = (4.21 if tier else 3.12)+v*(2.47 if tier else 2.46)
                radius = (10.06+v*3.12 if tier else 6.95+v*5.49)
                bulge = (.26+.65*sin(v*pi))*(1-u*u)*(.12+.88*sqrt(v))
                return oval(radius+bulge, radius-2.74+bulge, z+.14*u*u*sin(v*pi), a+w*u)
            rows = [[leaf(i/4,k/9) for i in range(-4,5)] for k in range(10)]
            grid(("jade" if j%3 else "blue") if tier else "bronze", rows)
            for i in (0,4,8):
                tube("gold" if i == 4 else "brass", [r[i] for r in rows], .038 if i==4 else .055, 6)
            ball("gem" if not tier else "gold", leaf(0,.31), (.10,.11,.16), 8,5,a)
    group("回纹腰鼓 · 铆钉与悬鱼")
    belt("red", [(13,10.1,6.54),(13.49,10.63,6.78),(14.1,11.13,7.6),(14.52,11.56,7.79)])
    for a,b,z in ((13.5,10.64,6.79),(14.1,11.14,7.61)):
        rim("gold",a,b,z,.06)
    for j in range(60):
        t = j*tau/60
        def at(u, v):
            return oval(13.56+.59*v,10.70+.50*v,6.79+v*.82,t+u*tau/60)
        tube("brass", [at(-.5,0),at(-.5,1)], .065)
        tube("gold",[at(u,v) for u,v in ((-.42,.18),(.37,.18),(.37,.82),(-.37,.82),
                                        (-.37,.47),(.12,.47))],.036,6)
        ball("gold",at(-.5,.5),.095,8,5)
    group("须弥边枋与庭坪")
    belt("jade",[(14.38,11.39,7.72),(14.79,11.79,7.96),(14.78,11.78,8.18),
                 (14.6,11.6,8.31)])
    rim("gold",14.78,11.78,8.10,.061)
    rim("wood",14.64,11.64,8.27,.092)
    belt("stone",[(14.64,11.64,8.31),(14.64,11.64,8.37),(14.59,11.59,8.40)])
    mesh("paving", [oval(14.59,11.59,8.4,tau*i/144) for i in range(144)], [tuple(range(144))])
    for j in range(84):
        t = tau*j/84
        for k in range(2):
            a,b = 12.83+.88*k,9.83+.88*k
            grid("stone" if (j+k)%4 else "sand", [
                [oval(a+s,b+s,8.414,t+(i+.5*k)*tau/84) for i in (.004,.5,.996)]
                for s in (.012,.873)], False, True)
    for a in (12.83,14.56):
        rim("brass",a,a-3,8.411,.029)


def facade(x, y, a):
    """u points along the eave, v towards the visitor, z is absolute."""
    c, s = cos(a), sin(a)

    def at(u,v,z):
        return Vector((x+u*c+v*s, y+u*s-v*c, z))
    return at


def beam(mat, p, q, w, h):
    d = Vector(q)-Vector(p)
    box(mat, (Vector(p)+Vector(q))*.5, (d.length,w,h), atan2(d.y,d.x))


def lantern(x,y,z,s=1):
    # The hook is the datum. Petal ribs follow a silk shade around a warm core.
    c = (x,y,z)
    def form(mat, profile):
        lathe(mat,c,[(r*s,h*s) for r,h in profile],16)
    form("brass",[(.018,0),(.018,-.18),(.14,-.19),(.16,-.25)])
    form("silk",[(.12,-.78),(.205,-.72),(.254,-.6),(.254,-.427),(.205,-.31),(.13,-.24)])
    form("gold",[(.03,-.86),(.145,-.83),(.15,-.761),(.12,-.753)])
    for i in range(8):
        a = tau*i/8
        tube("brass",[(x+s*r*cos(a),y+s*r*sin(a),z+s*h) for r,h in
                      ((.14,-.25),(.212,-.32),(.26,-.436),(.26,-.6),(.21,-.727),(.125,-.78))],s*.01,5)
    form("pearl",[(.252,-.546),(.26,-.539),(.26,-.505),(.252,-.5)])
    form("red",[(0,-1.29),(.063,-1.26),(.047,-1.04),(.022,-.95),(.018,-.84)])
    ball("gold",(x,y,z-.94*s),.046*s,8,5)


def rail(p, q, count, s=1, stone=False):
    """Continuous rail with pierced lozenges between posts."""
    p, q = Vector(p), Vector(q)
    lift = Vector((0,0,s))
    paint = "ivory" if stone else "red"
    for z,w,h,m in ((.115,.16,.13,"stone"),(.28,.088,.084,paint),(.72,.09,.093,paint),(.86,.116,.096,"wine")):
        beam(m,p+lift*z,q+lift*z,w*s,h*s)
    for i in range(count):
        a = p.lerp(q,i/count)
        b = p.lerp(q,(i+1)/count)
        rod(paint,a,a+lift*.96,.076*s,8)
        rod("gold",a+lift*.90,a+lift*.96,.102*s,8)
        ball("gold",a+lift*1.008,(.076*s,.076*s,.093*s),8,5)
        mid = (a+b)*.5
        tube("brass", [mid+lift*.289,b.lerp(a,.22)+lift*.5,mid+lift*.71,
                       a.lerp(b,.22)+lift*.5],.032*s,5,True)
        for u in (.17,.83):
            v = a.lerp(b,u)
            rod(paint,v+lift*.28,v+lift*.72,.025*s,6)


def terrace():
    section("05  廊岸 · 雁翅灯栏")
    group("四向凭栏 · 连环菱花")
    for i in range(64):
        t = tau*i/64
        p, q = [oval(14.31,11.31,8.411,a) for a in (t,t+tau/64)]
        rail(p,q,1,.97)
        if i % 4 == 2:
            rod("brass",p,p+Vector((0,0,1.23)),.094,10)
            lathe("jade",p,[(.16,1.09),(.20,1.18),(.16,1.22)],12)
            lathe("paper",p,[(.13,1.22),(.165,1.29),(.165,1.54),(.12,1.60)],8)
            lathe("gold",p,[(.21,1.58),(.205,1.61),(.09,1.68),(.032,1.8),(0,1.815)],8)
    group("庭心 · 八方缀石与铺路")
    for i in range(6):
        for j in range(4):
            box("sand" if (i+j)%2 else "stone", ((i-2.5)*.47,-8.69-j*.455,8.406),
                (.463,.447,.034))
    for band in range(3):
        a,b = 11.54+.425*band,8.54+.425*band
        for j in range(112):
            t = tau*(j+.5*(band%2))/112
            grid("sand" if (j+band)%3 else "stone", [
                [oval(a+r,b+r,8.415,t+tau*u/112) for u in (.018,.5,.982)]
                for r in (.012,.412)],False,True)
    rim("slate",11.54,8.54,8.404,.037)
    # The small fans are laid into the main courtyard, under the planted islands.
    for k in range(1,15):
        r = k/15
        n = 8*k
        for j in range(n):
            grid("path" if (k*j+j)%5 else "path2",[
                [oval(11.54*v,8.54*v,8.405,(j+u+k*.38)*tau/n) for u in (.019,.5,.981)]
                for v in (r+.001,r+.0657)],False,True)


def column(p, h, r):
    lathe("stone",p,[(1.66*r,0),(1.66*r,.089),(1.34*r,.13),(1.53*r,.17),
                     (1.44*r,.25),(1.13*r,.29),(0,.30)],12)
    lathe("red",p,[(r,.27),(.985*r,h*.53),(.935*r,h)],16)
    for z in (.32,.424,h-.48,h-.315):
        lathe("gold",p,[(1.03*r,z),(1.096*r,z+.016),(1.096*r,z+.051),(1.03*r,z+.065)],16)


def bracket(at, angle, u, d, z, scale):
    # Successive arms project out and sideways. One bracket supports one purlin.
    s = scale
    for i in range(3):
        h = z+i*.155*s
        w = (.44+.28*i)*s
        p = d+s*(.12+i*.185)
        box("jade",at(u,p,h),(w,.165*s,.135*s),angle)
        box("wine",at(u,p-.14*s,h-.056*s),(.18*s,(.61+i*.21)*s,.13*s),angle)
        for j in (-1,1):
            x = u+j*(w*.5-.065*s)
            box("red",at(x,p,h+.095*s),(.161*s,.186*s,.115*s),angle)
            box("gold",at(x,p+.101*s,h+.069*s),(.134*s,.035*s,.041*s),angle)
    box("brass",at(u,d+.6*s,z+.332*s),(.162*s,.22*s,.151*s),angle)


def screen(at, angle, u, v, z, width, height, door):
    """A recessed opening with stepped jambs, lattice, skirts and bronze pulls."""
    h, w = height,width
    def bar(m,x,d,t,b,depth,f):
        box(m,at(u+x,v+d,z+t),(b,depth,f),angle)
    bar("ivory",0,-.083,h*.5,w,.16,h)
    for sign in (-1,1):
        bar("red",sign*w*.474,.042,h*.5,w*.071,.158,h)
    bar("wine",0,.033,h*.51,w*.875,.103,h*.955)
    for sign in (-1,1):
        x0 = sign*.209*w
        base, top = h*(.367 if door else .325), h*.83
        mid = (top+base)*.5
        bar("paper" if door else "ivory",x0,.09,mid,.37*w,.04,top-base)
        for t in (base, top):
            bar("wood",x0,.137,t,.399*w,.07,.069)
            bar("gold",x0,.181,t+.016,.367*w,.015,.015)
        for k in (-1,0,1):
            bar("red",x0+k*w*.089,.124,mid,.027,.044,top-base)
        for k in (-1,0,1):
            bar("wine",x0,.145,mid+k*.252*(top-base),.38*w,.034,.029)
        # A smaller nested diamond catches the light above each field.
        tube("brass",[at(u+x0+dx*w,v+.166,z+mid+dy*(top-base)) for dx,dy in
                      ((-.151,0),(0,.32),(.151,0),(0,-.32))],.016,5,True)
        bar("red",x0,.101,base*.51,.368*w,.065,.73*base)
        bar("wood",x0,.14,base*.51,.291*w,.03,.54*base)
        bar("wine",x0,.164,base*.51,.222*w,.023,.43*base)
        for s in (-1,1):
            bar("red",x0+s*w*.194,.161,h*.464,.056,.067,h*.826)
        if door:
            p = at(u+sign*.079*w,v+.215,z+base-.111)
            ball("gold",p,.052,8,5)
            torus("brass",p-Vector((0,0,.067)),(sin(angle),-cos(angle),0),.073,.015,14,5)
    bar("jade",0,.108,h*.913,w*.837,.072,h*.116)
    for i in range(-3,4):
        x = w*i*.112
        tube("brass", [at(u+x+dx*w,v+.161,z+h*(.913+dy)) for dx,dy in
                       ((-.051,0),(0,.044),(.051,0),(0,-.044))],.017,5,True)


def cartouche():
    """Hand-laid raised lettering. Coordinates are brush centres on a ten-unit grid."""
    group("南额 · 雲行城")
    # The three graphs read from the viewer's right.
    cloud = [
        [(2,9.6),(8.15,9.6)], [(1.2,7.94),(.94,6.46)],
        [(1.18,7.86),(9.12,7.86),(8.67,6.74)], [(5,9.6),(5,5.19)],
        [(2.3,6.78),(3.76,6.78)], [(2.27,5.53),(3.76,5.53)],
        [(6.26,6.78),(7.62,6.78)], [(6.26,5.53),(7.62,5.53)],
        [(2.37,4.14),(7.76,4.14)], [(.84,2.92),(9.15,2.92)],
        [(4.22,2.97),(2.03,.64),(7.87,1.02)], [(6.61,2),(8.56,.24)]]
    travel = [
        [(3.91,9.52),(2.57,8.22),(.74,7.14)],
        [(4,7.03),(2.58,5.25),(.50,3.98)], [(2.73,5.38),(2.73,.36)],
        [(5.31,8.78),(9.07,8.78)], [(4.4,5.86),(9.7,5.86)],
        [(7.47,5.82),(7.47,1.06),(7.21,.59),(5.79,.92)]]
    city = [
        [(.49,6.32),(3.62,6.32)], [(2.11,8.67),(2.11,2.67)], [(.32,2.08),(3.62,3.39)],
        [(4.16,7.61),(4.07,3.79),(3.67,1.97),(2.75,.29)], [(4.11,7.53),(9.68,7.53)],
        [(4.2,5.14),(5.88,5.14),(5.67,2.94),(5.22,2.72),(4.7,2.91)],
        [(6.61,9.81),(6.94,5.31),(7.54,2.59),(8.48,.95),(9.27,.5),(9.73,2.03)],
        [(9.1,5.97),(8.56,4.37),(7.05,2.16),(5.39,.6)], [(8.17,9.47),(9.08,8.51)]]
    h,y = 16.139,-.536
    for m,d,w,v in (("wine",.0,3.18,1.113),("brass",.088,3.099,1.043),
                    ("jade",.14,2.995,.956),("ink",.175,2.823,.854)):
        box(m,(0,y-d,h),(w,.107,v))
    for s in (-1,1):
        rod("brass",(s*1.26,y,h+.3),(s*1.26,y+.19,h+.877),.053,8)
        for k in (-1,1):
            ball("pearl",(s*1.446,y-.212,h+k*.407),.038,8,5)
    for ix,glyph in enumerate((cloud,travel,city)):
        for stroke in glyph:
            pts = [((1-ix)*.936+(u-5)*.078,y-.242,h+(v-5)*.076) for u,v in stroke]
            tube("gold",pts,[.024 if k==0 else .03 for k in range(len(pts))],8)
            for p in (pts[0],pts[-1]):
                ball("gold",p,(.036,.028,.031),8,4)


def roof(name, x, y, outer, inner, eave, rise, lift, s=1, chimes=True):
    """Four swept trapezoids. Each parallel roll starts where it meets the hip."""
    group(name + " · 青瓦与滴水")
    for side in range(4):
        at = facade(x,y,side*pi/2)
        w, d = outer[side%2], outer[1-side%2]
        a, b = inner[side%2], inner[1-side%2]

        def pt(u, t, offset=0):
            h = eave + rise*(1-t)**1.63 + lift*u**4*t**2.43
            return at(u*(a+(w-a)*t), b+(d-b)*t, h+offset*s)

        def sheet(mat, h, flip):
            grid(mat, [[pt(j/22,k/14,h) for j in range(-22,23)] for k in range(15)],True,flip)

        sheet("blue",0,True)
        sheet("wine",-.207,False)
        for m, h, radius in (("red",-.235,.085),("jade",-.115,.128),("gold",-.025,.031)):
            tube(m,[pt(j/28,1,h) for j in range(-28,29)],radius*s,8)
        # Horizontal tile overlaps. Overlapping rolls terminate in capped bosses.
        n = max(4,round((d-b)/(.285*s)))
        for k in range(1,n):
            t = 1-(k/n)**1.32
            tube("tile",[pt(j/22,t,.012) for j in range(-22,23)],.021*s,5)
        count = round(2*w/(.231*s))
        for j in range(count):
            u = ((j+.5)/count*2-1)
            run = abs(w*u)
            t0 = max(0,(run-a)/(w-a))
            steps = max(3,round((1-t0)*14))
            path = []
            for k in range(steps+1):
                t = t0+(1-t0)*k/steps
                path.append(pt(u*w/(a+(w-a)*t),t,.026))
            tube("tile" if j%4 else "aqua",path,.066*s,8)
            v = Vector((sin(side*pi/2),-cos(side*pi/2),0))
            c = path[-1]
            rod("blue", c-v*.031*s,c+v*.115*s,.077*s,10)
            rod("brass", c+v*.114*s,c+v*.135*s,.052*s,8)
            if j % 2 == 0:
                rod("wood",pt(u,.59,-.26),pt(u,1,-.26),.053*s,8)
                ball("pearl",pt(u,1,-.26),.048*s,7,4)
        # All four corners carry a sweeping rib; only one side makes the shared hip.
        for m, h, r in (("wine",-.12,.183),("jade",.076,.164),("gold",.218,.049)):
            # Sink the start of each hip under the next balcony instead of through it.
            path = [pt(1,k/22,h-(.215*max(0,1-k/3)**2 if b>.1 else 0)) for k in range(23)]
            tube(m,path,s*r,9)
        diag = Vector((w-a,-(d-b),0)).normalized()
        diag.rotate(Matrix.Rotation(side*pi/2,3,'Z'))
        end = pt(1,1)
        up = Vector((0,0,1))
        tip = [end+s*(diag*v+up*h) for v,h in ((-.23,-.078),(0,.081),(.26,.31),
                                                (.45,.66),(.55,.98),(.59,1.10))]
        tube("gold",tip,[s*i for i in (.112,.139,.131,.093,.047,.013)],10)
        for j in range(3):
            origin = tip[1]+s*(diag*(-.122*j)+up*(.036*j))
            path = [origin + s*(diag*(t*.22-.24*j*t) + up*t*(.39+.09*j))
                    for t in (0,.26,.55,.78,1)]
            tube("brass",path,[s*r for r in (.022,.075,.077,.05,.007)],7)
        if chimes:
            lantern(*pt(1,1,-.17),.92*s)
    if inner[1] <= .10:
        group(name+" · 吻脊与卷云")
        for z,r,m in ((.06,.166,"jade"),(.21,.069,"brass")):
            rod(m,(x-inner[0],y,eave+rise+z*s),(x+inner[0],y,eave+rise+z*s),r*s,12)
        for sign in (-1,1):
            def crest(v,h):
                return (x+sign*(inner[0]+s*v),y,eave+rise+s*h)
            tube("blue",[crest(v,h) for v,h in ((-.56,.084),(-.17,.15),(.12,.24),(.31,.65),
                                                    (.21,.91),(.07,1.025))],
                 [s*i for i in (.135,.216,.21,.147,.072,.014)],12)
            tube("gold",[crest(v,h) for v,h in ((-.48,.225),(-.19,.33),(.07,.45),(.17,.69),(.16,.91))],
                 .055*s,8)
            for yy in (-1,1):
                tube("gold",[(p[0],p[1]+yy*.195*s,p[2]) for p in
                             (crest(-.27,.155),crest(.08,.24),crest(.22,.41),crest(.16,.6))],.034*s,6)
            ball("brass",crest(-.05,.386),.091*s,10,5)


def floor_ring(name, x, y, z, w, d, s, stairs=False):
    group(name + " · 月台")
    for m,j,b,h in (("ink",-.16,.07,.21),("red",-.105,.12,.105),("gold",-.053,.155,.054),
                    ("stone",.007,.10,.09)):
        box(m,(x,y,z+j*s),(2*w+b*s,2*d+b*s,h*s))
    for i in range(4):
        at = facade(x,y,i*pi/2)
        a,b = (w,d) if i%2==0 else (d,w)
        a,b = a-.105*s,b-.105*s
        if stairs and i%2==0:
            for low,high in ((-a,-1.24),(1.24,a)):
                rail(at(low,b,z+.045*s), at(high,b,z+.045*s),4,.93*s)
            rod("gold",at(-1.24,b,z),at(-1.24,b,z+.96*s),.073*s)
        else:
            rail(at(-a,b,z+.045*s),at(a,b,z+.045*s),round(2*a/(1.24*s)),.915*s)


def gallery(name, x, y, z, w, d, nx, ny, h, s=1, open_sides=False):
    group(name + " · 楠木朱柱与斗拱")
    for i in range(4):
        a = i*pi/2
        at = facade(x,y,a)
        b, v, count = (w,d,nx) if i%2==0 else (d,w,ny)
        gap = b*2/count
        for j in range(count):
            u = -b+j*gap
            column(at(u,v,z),h,.139*s)
            bracket(at,a,u,v,z+h-.094*s,s)
            bracket(at,a,u+.5*gap,v,z+h-.094*s,.91*s)
            if j in (0,count-1) and count >= 3:
                lantern(*at(u+.5*gap,v+.31*s,z+h-.243*s),.99*s)
        for m,r,l,t in (("red",-.30,.19,.18),("jade",-.19,.22,.168),("gold",-.108,.245,.038),
                        ("wood",.06,.23,.10),("wine",.36,.266,.11)):
            box(m,at(0,v+(.38*s if r>.3 else 0),z+h+r*s),(2*b+.26*s,l*s,t*s),a)
        for j in range(count):
            u = -b+gap*(j+.5)
            tube("brass", [at(u+gap*k,v+.123*s,z+h+t*s) for k,t in
                           ((-.416,-.15),(-.35,-.243),(-.23,-.196),(0,-.143),
                            (.23,-.196),(.35,-.243),(.416,-.15))],.018*s,5)
            ball("gold",at(u,v+.143*s,z+h-.193*s),(.071*s,.036*s,.059*s),8,5,a)
    if open_sides:
        return
    group(name + " · 烛色小窗与花格")
    for i in range(4):
        a = i*pi/2
        at = facade(x,y,a)
        b, v, count = (w,d,nx) if i%2==0 else (d,w,ny)
        b, v = b-.68*s,v-.68*s
        gap = 2*b/count
        for j in range(count):
            screen(at,a,(j+.5)*gap-b,v,z,gap,h+.36*s, i%2==0 and j==count//2)
        box("red",at(b,v,z+h*.5),(.245*s,.245*s,h),a)


def spire(x,y,z,s):
    group("凌霄 · 金莲承珠")
    for m, p in (
        ("jade",[(0,-.29),(.56,-.11),(.52,.096),(.39,.18),(.35,.37)]),
        ("gold",[(.45,.08),(.44,.209),(.28,.34),(.28,.47),(.39,.59),(.19,.77),
                 (.138,1.32),(.27,1.48),(.16,1.61),(.078,1.85),(.023,2.43),(0,2.45)])):
        lathe(m,(x,y,z),[(r*s,v*s) for r,v in p],32)
    for i in range(10):
        a = tau*i/10
        tube("brass",[(x+s*r*cos(a),y+s*r*sin(a),z+s*h) for r,h in
                      ((.21,.36),(.41,.48),(.51,.65),(.55,.88))],
             [s*r for r in (.06,.125,.108,.013)],8)
    ball("gem",(x,y,z+1.055*s),.39*s,24,14)
    torus("gold",(x,y,z+s*1.05),(0,0,1),.39*s,.028*s)
    ball("pearl",(x,y,z+1.974*s),.092*s)


def palace():
    section("06  栖云楼 · 三层观景阁")
    x, y = 0, 2.09
    group("殿前 · 叠石阶")
    box("rock",(x,y,8.60),(10.65,6.76,.41))
    for sign in (-1,1):
        for j in range(4):
            h = .14*(j+1)
            box("stone",(x,y+sign*(4.858-j*.404),8.40+h/2),(2.48,.411,h))
            box("ivory",(x,y+sign*(4.858-j*.404),8.382+h),(2.56,.417,.053))
        for k in (-1,1):
            p,q = [(x+k*1.188,y+sign*r,z) for r,z in ((5.068,8.55),(3.38,9.03))]
            rod("stone",p,q,.122,8)
            for f in (0,.5,1):
                c = Vector(p).lerp(Vector(q),f)
                column(c,.72,.076)
                ball("gold",c+Vector((0,0,.78)),.105)
            rod("red",Vector(p)+Vector((0,0,.72)),Vector(q)+Vector((0,0,.72)),.066)
    floor_ring("栖云楼",x,y,8.905,5.36,3.425,1,True)
    gallery("首层",x,y,8.956,4.75,2.89,5,3,2.93)
    roof("首层",x,y,(6.13,4.51),(3.62,2.11),12.28,1.87,.86)
    floor_ring("摘星台",x,y,14.255,4.09,2.62,.88)
    gallery("二层",x,y,14.30,3.55,2.136,5,3,2.48,.86)
    cartouche()
    roof("二层",x,y,(5.14,3.77),(1.91,1.40),17.15,1.87,.84,.91)
    floor_ring("凌霄阁",x,y,19.09,2.28,1.83,.76)
    gallery("凌霄阁",x,y,19.132,1.91,1.49,3,2,2.23,.76,True)
    roof("凌霄阁",x,y,(3.46,2.95),(.90,.055),21.65,2.355,.927,.88)
    spire(x,y,24.095,1.09)
    group("金枋 · 上承屋架")
    for z,w,d,h,s in ((11.89,4.75,2.89,.875,1),(16.78,3.55,2.136,.93,.86),
                      (21.36,1.91,1.49,1.01,.76)):
        box("wine",(x,y,z+h/2),(w*2,d*2,h))
        for offset in (.07,.43,.66):
            box("jade" if offset<.6 else "brass",(x,y,z+offset*s),
                (w*2+.35*s,d*2+.35*s,.12*s))
    for z,w,d,h in ((12.73,3.68,2.16,1.32),(17.65,2.04,1.53,1.28)):
        box("wood",(x,y,z+h*.5),(w*2,d*2,h))
    section("07  西亭 · 听松")
    x, y = -9.44,.65
    group("听松亭 · 绣墩与小几")
    box("stone",(x,y,8.52),(4.33,3.73,.24))
    box("red",(x,y,8.636),(4.04,3.42,.057))
    box("stone",(x,y-2.09,8.465),(1.85,.53,.13))
    lathe("wood",(x,y,8.66),[(.41,0),(.41,.083),(.205,.22),(.201,.66),(.43,.79),(.73,.80),(.73,.89),(0,.89)])
    for i in range(4):
        a = i*pi/2
        p = (x+1.055*cos(a),y+1.055*sin(a),8.66)
        lathe("jade",p,[(.255,0),(.31,.14),(.31,.286),(.263,.42),(.275,.46),(0,.46)])
        torus("gold",Vector(p)+Vector((0,0,.396)),(0,0,1),.278,.021,16,6)
    for i in range(4):
        a = pi/2*i+.74
        p = (x+.47*cos(a),y+.47*sin(a),9.55)
        lathe("ivory",p,[(.062,0),(.093,.115),(.075,.115),(.055,.046),(0,.046)],12)
    gallery("听松亭",x,y,8.66,1.805,1.50,2,2,2.53,.77,True)
    box("wine",(x,y,11.415),(3.71,3.14,.61))
    roof("听松亭",x,y,(2.79,2.46),(.892,.055),11.52,1.81,.835,.79)
    spire(x,y,13.41,.635)


def orchard():
    """Four banks of garden stone, moss, flowering shrubs and crooked specimen trees."""
    for x,y,h,seed,bloom in ((-7.85,-5.01,4.98,73,True),(7.78,-5.01,4.50,234,False),
                             (-8.51,5.62,4.67,85,False),(6.91,7.36,2.88,172,True)):
        rng = random.Random(seed+17)
        group("叠石花坞 · " + str(seed))
        bearing = atan2(y,x)+pi/2
        def at(a,b,l):
            return (x+a*cos(bearing)-b*sin(bearing), y+a*sin(bearing)+b*cos(bearing),8.4+l)
        ball("rock",at(0,0,.046),(2.18,1.041,.204),24,8,bearing)
        ball("pine",at(0,0,.096),(2.074,1.005,.195),28,8,bearing)
        for i in range(19):
            a = tau*i/19
            k = rng.uniform(.75,1.24)
            ball("slate" if i%3 else "rock",at(2.06*cos(a),sin(a)*.987,.092),
                 (k*.361,k*.199,k*.215),7,4,bearing+atan2(.98*cos(a),-2.06*sin(a)))
        for i in range(4):
            a = rng.uniform(-.41,.41)
            r = rng.uniform(.31,.58)
            ball("rock" if i%2 else "slate",at(1.25-.215*i,a,.196),(.39,r,.33+.22*i),7,5,a)
        for i in range(17):
            a = i*2.41
            u,v = 1.46*cos(a),.63*sin(a)
            size = rng.uniform(.199,.411)
            top = rng.uniform(.30,.42)
            ball("pine",at(u,v,top-.10),(size*1.4,size,size),8,5,a)
            for j in range(11):
                b = tau*j/11+i
                t = rng.uniform(.29,1.13)
                p,q = u+t*size*cos(b),v+t*size*sin(b)
                z = top+size*(1.06-t*.53)
                ball("leaf" if j%5 else "lime",at(p,q,z),(.18,.153,.146),7,4,a)
                if (i+j)%3==0:
                    for f in range(5):
                        bb = tau*f/5
                        pt = at(p+.059*cos(bb),q+.059*sin(bb),z+.132)
                        ball(("rose" if bloom else "ivory") if j%2 else "pink",pt,
                             (.068,.041,.041),6,3,bb+bearing)
                    ball("gold",at(p,q,z+.15),.033,6,3)
        tree(x,y,8.648,h,seed,bloom)


def moon_court():
    section("08  北园 · 待月")
    group("门墙 · 圆洞与金丝漏窗")
    # Cut a circle through the wall with its foot slightly below court level.
    y = 8.54
    center = 9.51
    radius = 1.35
    top = 11.32
    start = -math.asin((center-8.401)/radius)
    for sign in (-1,1):
        edge = [Vector((sign*radius*cos(a),y,center+radius*sin(a)))
                for a in [start+(pi/2-start)*k/38 for k in range(39)]]
        for shift in (-.158,.158):
            near = [p+Vector((0,shift,0)) for p in edge]
            grid("ivory", [[p,(sign*1.72,p.y,p.z)] for p in near],False,sign*shift>0)
            tube("slate",near,.126,10)
            tube("brass",[p+Vector((0,shift*.72,0)) for p in near],.035,7)
        grid("stone",[[p-Vector((0,.16,0)),p+Vector((0,.16,0))] for p in edge],True,sign>0)
        # The two side walls have real openings with slim ceramic bars.
        x = sign*2.939
        for z,h in ((8.897,.994),(10.904,.832)):
            box("ivory",(x,y,z),(2.445,.32,h))
        for side in (-1,1):
            box("ivory",(x+.88*side,y,9.94),(.693,.32,1.105))
        box("slate",(sign*2.47,y,8.56),(3.32,.41,.318))
        for k in (-1,1):
            box("jade",(x+.567*k,y,9.939),(.097,.373,1.17))
            box("jade",(x,y,9.939+.57*k),(1.152,.374,.097))
            for j in (-1,1):
                tube("brass",[(x+.551*k,y,9.939+j*.32),(x+.309*k,y,9.939+j*.32),
                              (x+.309*k,y,9.939+j*.551)],.038,6)
            rod("red",(x+.119*k,y,9.392),(x+.119*k,y,9.688),.031)
            rod("red",(x+.119*k,y,10.19),(x+.119*k,y,10.49),.031)
            rod("red",(x+.251*k,y,9.939),(x+.568*k,y,9.939),.041)
        torus("jade",(x,y,9.939),(0,1,0),.267,.044,32)
        for u in (1.718,4.086):
            box("wine",(u*sign,y,9.858),(.149,.415,2.952))
        for direction in (-1,1):
            lantern(1.728*sign,y+.442*direction,11.36,.855)
    box("ivory",(0,y,11.087),(3.441,.32,.461))
    box("jade",(0,y,11.305),(8.54,.469,.196))
    box("gold",(0,y,11.24),(8.57,.49,.045))
    roof("北园门墙",0,y,(4.577,.684),(3.85,.045),11.425,.555,.365,.52,False)
    group("门前 · 海棠石径")
    for j in range(7):
        box("stone",(0,7.362+.435*j,8.424),(1.368,.42,.038))
        for sign in (-1,1):
            box("brass",(sign*.708,7.362+.435*j,8.423),(.045,.425,.04))
    # Stalks are tilted independently. Pairs of lance-shaped leaves follow each node.
    group("风篁 · 竹影")
    rng = random.Random(1701)
    for sign in (-1,1):
        for j in range(14):
            x,y = sign*rng.uniform(2.12,4.32),rng.choice((7.57,9.48))+rng.uniform(-.091,.091)
            start = Vector((x,y,8.404))
            height = rng.uniform(1.23,2.294)
            drift = Vector((rng.uniform(-.444,.444),rng.uniform(-.139,.139),height))
            rod("leaf",start,start+drift,.036,6,.018)
            for k in range(3,8):
                t = k/7
                p = start+drift*t
                rod("lime",p-drift*.025,p,.043,6)
                a = k*2.4+j
                branch = Vector((.286*cos(a),.21*sin(a),.201))
                rod("pine",p,p+branch,.019,6,.011)
                for i in range(7):
                    b = a+(i-3)*.384
                    root = p+branch*(.37+.09*i)
                    tip = Vector((cos(b),sin(b),rng.uniform(-.31,.62)))*rng.uniform(.19,.453)
                    mid = root+tip*.46+Vector((0,0,.047))
                    width = Vector((-.039*sin(b),.039*cos(b),.016))
                    mesh("leaf" if i%3 else "lime",[root,mid+width,mid-width,root+tip],[(0,2,1),(1,2,3)])


def cloud_silk():
    section("09  风物 · 流云与鸣钟")
    group("檐上 · 双燕尾绫")
    # Fold the hem and its embroidery on the very same wind field.
    def silk(x,y,z,length,drop,scale,phase):
        def cloth(t,u):
            t *= 1-.12*(1-abs(u))*t**3
            wave = sin(t*7.4+phase)*sin(t*2.12)
            h = z + scale*(.37*u*(1-.36*t)+wave*.31+.095*sin(t*18+u)*t)-drop*t
            return Vector((x-length*t,y+t*.31*length+.41*scale*wave+.135*u*t,h))
        grid("silk",[[cloth(i/48,j/5) for i in range(49)] for j in range(-5,6)])
        for k in (-1,1):
            tube("gold",[cloth(i/48,k*.918) for i in range(49)],.022*scale,5)
        for i in range(4):
            for side in (-1,1):
                tube("brass",[cloth(.112+.181*i+.046*cos(t),.426*sin(t))+Vector((0,side*.012,0))
                              for t in (tau*k/22 for k in range(22))],.017*scale,5,True)
    silk(0,2.09,25.96,6.32,.99,1.13,.02)
    silk(0,2.09,25.49,4.86,1.42,.53,1.7)

    group("凌霄阁 · 铜钟与缨络")
    y = 2.09
    lathe("bronze",(0,y,0),[(.579,19.79),(.615,19.87),(.51,20.027),(.465,20.86),
                            (.373,20.99),(.23,21.064),(.07,21.064),(.07,21.40)],36)
    for z,r in ((19.824,.61),(19.914,.59),(20.125,.516),(20.708,.48),(20.81,.47)):
        torus("gold",(0,y,z),(0,0,1),r,.032)
    for i in range(12):
        a = tau*i/12
        for h in (20.36,20.57):
            ball("brass",(.49*cos(a),y+.49*sin(a),h),.051,8,5)
    rod("gold",(0,y,20.96),(0,y,19.69),.04)
    ball("brass",(0,y,19.69),.117)
    for z in (19.58,19.43):
        ball("red",(0,y,z),(.065,.065,.115),8,5)

    group("四方行云 · 铜翼与流苏")
    # Scrolls stand clear of the knee hubs and echo the arch of the garden bridge.
    for j in range(4):
        a = j*pi/2
        at = facade(0,0,a)
        d = 11.5 if not j%2 else 14.5
        def place(u,h,v=0):
            return at(u,d+v-.04*u*u,h)
        axis = Vector((sin(a),-cos(a),0))
        c = place(0,7.15,.05)
        rod("brass",c-axis*.51,c+axis*.18,.75,36,.71)
        rod("jade",c+axis*.16,c+axis*.22,.665,36)
        torus("gold",c+axis*.23,axis,.586,.054)
        for k in range(8):
            t = tau*k/8
            def petal(r,s):
                return place(r*cos(t+s),7.15+r*sin(t+s),.32)
            tube("gold",[petal(r,u) for r,u in ((.18,0),(.347,-.294),(.54,0),(.347,.294),(.18,0))],
                 .031,6,True)
        ball("gem",place(0,7.15,.33),.209,14,7)
        for s in (-1,1):
            ctrl = [(.57,7.13),(.97,7.39),(1.47,7.35),(1.83,7.06),(2.49,6.62),
                    (3.22,6.63),(3.46,6.98),(3.41,7.31),(3.10,7.53),(2.78,7.51),
                    (2.51,7.32),(2.53,7.077),(2.691,6.978),(2.84,7.107)]
            path=[]
            pts = [place(s*u,z,.042) for u,z in ctrl]
            for i in range(len(pts)-1):
                p,q,r,b = pts[max(i-1,0)],pts[i],pts[i+1],pts[min(len(pts)-1,i+2)]
                for k in range(4):
                    t = k/4
                    path.append(q+.5*t*((r-p)+t*((2*p-5*q+4*r-b)+t*(3*(q-r)+b-p))))
            path.append(pts[-1])
            tube("jade",path,.156,10)
            tube("gold",[p+axis*.145 for p in path],.046,6)
            for i in range(3):
                for u in (1.01,3.31):
                    q = place(s*(u+.146*i),7.33-.14*i,.029)
                    rod("bronze",q-axis*.79,q,.082)
            ball("gold",path[-1]+axis*.124,.126)
            p = place(2.52*s,6.62,.04)
            for i in range(7):
                q = p-Vector((0,0,.093*i))
                ball("gold",q,.059,7,4)
            q = p-Vector((0,0,.684))
            ball("gem",q,(.128,.128,.153),10,6)
            lathe("red",q,[(.128,-.667),(.098,-.33),(.04,-.19),(.071,-.12)],12)


def leg_boot(point, x, z):
    """Eight outer petals carry eight smaller ones, staggered like a lotus calyx."""
    def at(r, a, h):
        return point(x + 1.51*r*cos(a), 1.31*r*sin(a), z+h)

    n = 64
    for material, lo, hi, rl, rh in (
        ("ink", 0, .12, .84, .92), ("bronze", .12, .32, .92, 1.00),
        ("gold", .22, .27, .98, 1.00), ("brass", .32, .40, 1.00, .93),
    ):
        # A gently lobed sole, with the same eight-fold rhythm as the petals.
        verts = [at(r*(1 + .036*cos(8*a)), a, h)
                 for r, h in ((rl, lo), (rh, hi)) for a in (tau*i/n for i in range(n))]
        faces = [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)]
        faces += [tuple(reversed(range(n))), tuple(range(n, 2*n))]
        mesh(material, verts, faces)

    rod("bronze", point(x, 0, z+.35), point(x, 0, z+1.10), .74, 32, .51)
    for row, coat in enumerate(("jade", "aqua")):
        for i in range(8):
            a0 = (i + row*.5)*tau/8

            def petal(t, v, underside=0):
                a = a0 + v*(.32 + .091*sin(pi*t) - .285*t**3)
                r = .27 + (.81 - .37*row)*sin(1.49*t)
                h = .87 + .22*row - (.47-.17*row)*sin(2.21*t) + (.25-.16*row)*t**3
                return at(r, a, h + .096*(1-v*v)*sin(pi*t) - .085*underside)

            nt, nv = 9, 5
            verts = [petal(i/(nt-1), j/(nv-1)*2-1, k)
                     for k in range(2) for i in range(nt) for j in range(nv)]
            faces = [(u, u+nv, u+nv+1, u+1) for u in range((nt-1)*nv) if u%nv < nv-1]
            count = nt*nv
            faces += [tuple(u+count for u in reversed(f)) for f in faces]
            edge = (list(range(0, count-nv, nv)) + list(range(count-nv, count-1)) +
                    list(range(count-1, nv-1, -nv)) + list(range(nv-1, 0, -1)))
            faces += [(u, u+count, v+count, v) for u, v in zip(edge, edge[1:]+edge[:1])]
            mesh(coat, verts, faces, True)
            tube("gold", [verts[j] for j in edge], .027 if not row else .020, 6, True)
            tube("brass", [petal(t/8, 0) for t in range(1, 9)], .022, 5)
            if not row:
                ball("pearl", petal(.82, 0), .053, 8, 5)
    for h, r, wire in ((.96, .61, .066), (1.07, .543, .035)):
        torus("gold", point(x, 0, z+h), (0, 0, 1), r, wire, 28, 6)


def leg_dial(point, x, z, phase):
    """Two open, pierced gilt rims on either side of a knee."""
    axis = point(0, 1, 0) - point(0, 0, 0)
    rod("bronze", point(x, -1.03, z), point(x, 1.03, z), .43, 24)
    rod("jade", point(x, -.57, z), point(x, .57, z), .537, 30)
    for y in (-.56, -.39, .39, .56):
        torus("gold", point(x, y, z), axis, .53, .041, 32, 6)
    # A red enamel cabochon is visible looking straight into the fold of the knee.
    outward = point(1, 0, 0) - point(0, 0, 0)
    rod("brass", point(x+.44, 0, z), point(x+.562, 0, z), .318, 12, .292)
    torus("gold", point(x+.566, 0, z), outward, .251, .040, 24, 6)
    ball("red", point(x+.542, 0, z), .216, 16, 9)
    for sign in (-1, 1):
        def at(r, a, y):
            return point(x+r*cos(a), sign*y, z+r*sin(a))

        teeth = 20
        verts, faces = [], []
        for i in range(4*teeth):
            a = phase + tau*i/(4*teeth)
            outer = .98 if i%4 in (1, 2) else .875
            verts.extend(at(r, a, y) for r, y in ((.69, .865), (outer, .865),
                                                   (outer, 1.02), (.69, 1.02)))
            j, k = i*4, ((i+1)%(4*teeth))*4
            for l in range(4):
                e = (l+1)%4
                face = (j+l, j+e, k+e, k+l)
                faces.append(face if sign == 1 else face[::-1])
        mesh("brass", verts, faces)
        torus("gold", at(0, 0, 1.016), axis, .79, .046, 40, 6)
        torus("bronze", at(0, 0, 1.02), axis, .688, .029, 36, 6)
        for i in range(8):
            a = phase + i*tau/8
            curve = [at(.32+.39*u, a+.19*sin(pi*u), .94) for u in (0, .25, .5, .75, 1)]
            tube("gold", curve, [.088, .068, .053, .055, .083], 8)
            ball("wine", at(.793, a, 1.057), .045, 8, 5)
        rod("jade", at(0, 0, .986), at(0, 0, 1.11), .47, 28, .39)
        torus("gold", at(0, 0, 1.106), axis, .39, .038, 32, 6)
        rod("brass", at(0, 0, 1.10), at(0, 0, 1.16), .25, 8, .21)
        ball("gem", at(0, 0, 1.158), .152, 14, 8)
        for i in range(8):
            ball("gold", at(.318, phase+i*tau/8, 1.115), .033, 8, 4)


def leg_pivot(point, x, z, r, span):
    axis = point(0, 1, 0) - point(0, 0, 0)
    def at(y):
        return point(x, y, z)

    rod("wine", at(-span), at(span), r, 40)
    for s in (-1, 1):
        rod("bronze", at(s*.51*span), at(s*span), 1.015*r, 36)
        for y, radius in ((.60, 1.01), (.78, 1.018), (1, .95)):
            torus("brass" if y < .7 else "gold", at(s*y*span), axis, radius*r, .053*r, 36, 7)
        rod("jade", at(s*span), at(s*(span+.13*r)), .90*r, 36, .81*r)
        torus("gold", at(s*(span+.13*r)), axis, .602*r, .044*r, 32, 6)
        rod("brass", at(s*(span+.13*r)), at(s*(span+.21*r)), .48*r, 12, .38*r)
        rod("gem", at(s*(span+.21*r)), at(s*(span+.25*r)), .29*r, 16, .24*r)
        for i in range(12):
            a = i*tau/12
            ball("gold", point(x+.717*r*cos(a), s*(span+.136*r), z+.717*r*sin(a)), .049*r, 8, 5)


def leg_arm(point, start, end, arch, width, height, coat):
    """An elliptical, bowed arm with a raised leaf and gold veins on its back."""
    x0, z0 = start
    dx, dz = end[0]-x0, end[1]-z0
    length = math.hypot(dx, dz)
    tx, tz = dx/length, dz/length

    def at(t, a, extra=0):
        lift = arch*sin(pi*t)
        slope = pi*arch*cos(pi*t)/length
        w = width*(.64 + .36*sin(pi*t)**2) + extra
        h = height*(.60 + .40*sin(pi*t)**2) + extra
        off = h*sin(a)/sqrt(1+slope*slope)
        return point(x0 + t*dx - lift*tz - off*(tz+slope*tx), w*cos(a),
                     z0 + t*dz + lift*tx + off*(tx-slope*tz))

    n, m = 20, 18
    verts = [at(.035+.93*i/m, tau*j/n) for i in range(m+1) for j in range(n)]
    faces = [(u, v, v+n, u+n) for i in range(m) for j in range(n)
             for u, v in [(i*n+j, i*n+(j+1)%n)]]
    faces += [tuple(reversed(range(n))), tuple(range(m*n, (m+1)*n))]
    mesh(coat, verts, faces, True)
    for t in (.23, .265, .77, .802):
        tube("gold" if t in (.265, .77) else "bronze",
             [at(t, tau*j/n) for j in range(n)], .042, 7, True)

    # Taper the enamel inlay towards both cuffs. A leaf vein curls away to either side.
    def leaf(t, v, inner=False):
        thickness = -.024 if inner else .061 + .077*(1-v*v)
        return at(.195+.66*t, pi/2 + v*(.08+.81*sin(pi*t)), thickness)

    verts = [leaf(i/m, j/4-1, inner) for inner in (False, True) for i in range(m+1) for j in range(9)]
    faces = [(u, u+1, u+10, u+9) for u in range(9*m) if u%9 < 8]
    count = (m+1)*9
    faces += [tuple(u+count for u in reversed(f)) for f in faces]
    edge = list(range(8)) + list(range(8, count-1, 9)) + list(range(count-1, count-9, -1)) + list(range(count-9, 0, -9))
    faces += [(u, u+count, v+count, v) for u, v in zip(edge, edge[1:]+edge[:1])]
    mesh("aqua", verts, faces, True)
    tube("gold", [leaf(i/m, 0) for i in range(m+1)], .032, 7)
    for s in (-1, 1):
        tube("gold", [leaf(i/m, s) for i in range(m+1)], .041, 7)
        for t in (.18, .34, .50):
            tube("brass", [leaf(t+.21*j/8, .88*s*sin(j*pi/16)) for j in range(9)],
                 [.026-.014*j/8 for j in range(9)], 6)
        angle = pi if s < 0 else 0
        tube("bronze", [at(.12+.78*i/m, angle, .01) for i in range(m+1)], .103, 9)
        tube("gold", [at(.12+.78*i/m, angle, .104) for i in range(m+1)], .025, 6)
        for i in range(6):
            ball("gold", at(.33+i*.07, angle+.34*s, .01), .051, 8, 5)

    # Narrow, flanking arcs break up the heavier silhouette of the solid casing.
    for a in (pi+.64, tau-.64):
        tube("brass", [at(i/m, a, .036+.21*sin(pi*i/m)) for i in range(m+1)], .084, 9)
        for t in (.27, .72):
            rod("bronze", at(t, a), at(t, a, .33), .088, 8)


def legs():
    # Each gesture is composed separately. Two shoes hover clear of the floor.
    for i, (direction, yaw, reach, height, step, raised) in enumerate((
        (-140, -9, 4.49, 4.49, 3.14, 0),
        (-90, -18, 3.13, 5.03, 1.83, .64),
        (-40, 23, 4.73, 4.57, 3.61, 0),
        (40, -11, 4.49, 4.65, 3.14, 0),
        (90, 18, 3.30, 4.78, 2.41, 0),
        (140, -19, 4.34, 5.12, 2.52, .49),
    )):
        group("云足 · " + ("西南", "正南", "东南", "东北", "正北", "西北")[i])
        a = radians(direction)
        origin = Vector((12.35*cos(a), 9.67*sin(a), 0))
        heading = radians(direction+yaw)
        u, v = cos(heading), sin(heading)

        def point(x, y, z):
            return origin + Vector((x*u-y*v, x*v+y*u, z))

        hip, knee, ankle = (0, 5.45), (reach, height), (step, raised+1.15)
        leg_boot(point, step, raised)
        leg_pivot(point, *hip, .95, 1.17)
        leg_pivot(point, *ankle, .46, .77)
        leg_arm(point, hip, knee, .41, .96, .65, "jade")
        leg_arm(point, knee, ankle, .28, .79, .53, "jade")
        leg_dial(point, *knee, radians(i*17))


def orrery():
    """东台 · 日轮以一轴穿心，三圈依次收进。仅为静态天象雕塑。"""
    group("东台 · 承露座与璇玑日轮")
    x, y, z = 9.49, 1.78, 13.12
    c = Vector((x, y, z))
    up = Vector((0, 0, 1))
    u = Vector((.882, .471, 0)).normalized()
    front = u.cross(up)

    def sky_p(a, h, d=0):
        return c + u * a + up * (h - z) + front * d

    def sky_band(mat, center, a, b, radius, width, depth, n=96):
        # 内外缘收斜边，保留圈面上的长条高光。
        axis = a.cross(b)
        w, d = width / 2, depth / 2
        k = min(w, d) * .29
        profile = ((w-k, -d), (w, -d+k), (w, d-k), (w-k, d),
                   (-w+k, d), (-w, d-k), (-w, -d+k), (-w+k, -d))
        verts, faces = [], []
        for i in range(n):
            t = tau * i / n
            ray = a * cos(t) + b * sin(t)
            for j, (r, h) in enumerate(profile):
                verts.append(center + ray * (radius + r) + axis * h)
                l, m = 8 * i, 8 * ((i + 1) % n)
                jj = (j + 1) % 8
                faces.append((l+j, m+j, m+jj, l+jj))
        mesh(mat, verts, faces)

    def sky_bead(p, axis, size, mat):
        rod("gold", p-axis*size*.26, p+axis*size*.26, size, 16)
        for side in (-1, 1):
            ball(mat, p + axis * (.29 * size * side), size * .78, 12, 6)

    # 十二边石阶、一匝青玉和浮起的莲瓣。
    lathe("stone", (x, y, 0), [(0, 8.4), (2.12, 8.4), (2.19, 8.45),
                               (2.19, 8.58), (2.13, 8.63), (1.92, 8.63),
                               (1.92, 8.73), (1.85, 8.78), (0, 8.78)], 12)
    lathe("brass", (x, y, 0), [(1.94, 8.66), (1.95, 8.70), (1.90, 8.75)], 12)
    lathe("jade", (x, y, 0), [(1.77, 8.77), (1.78, 8.84), (1.68, 8.98),
                              (1.50, 9.04), (.66, 9.04), (.47, 9.17),
                              (.30, 9.65), (.35, 9.87), (.56, 10.08),
                              (.63, 10.23), (.48, 10.39), (0, 10.39)], 64)
    for h, r, t in ((8.82, 1.77, .043), (9.02, 1.56, .039), (9.07, .63, .046),
                    (9.22, .47, .043), (9.68, .31, .036), (9.82, .35, .048),
                    (10.22, .62, .048), (10.36, .51, .045)):
        torus("gold", (x, y, h), up, r, t, 56, 7)
    for j in range(12):
        theta = tau * (j + .5) / 12
        ray = Vector((cos(theta), sin(theta), 0))
        tangent = up.cross(ray)
        sky_bead(Vector((x, y, 8.92)) + ray * 1.715, ray, .072, "pearl")
        verts, faces, spine = [], [], []
        for i in range(10):
            t = i / 9
            p = Vector((x, y, 9.78 + .56*t)) + ray * (.31 + .60*t - .22*t*t)
            w = .012 + .137 * sin(pi*t)**.8
            spine.append(p + ray * (.47*w))
            for side, bow in ((-1, 0), (0, .40), (1, 0), (0, -.22)):
                verts.append(p + tangent * (side*w) + ray * (bow*w))
            if i:
                for k in range(4):
                    a, b = (i-1)*4+k, (i-1)*4+(k+1)%4
                    faces.append((a, b, b+4, a+4))
        faces += [(3, 2, 1, 0), (36, 37, 38, 39)]
        mesh("aqua" if j % 2 else "brass", verts, faces)
        tube("gold", spine, .013, 5)

    # 两片透空云肩，正反两面各有一条起伏的金筋。
    for sign in (-1, 1):
        def sky_curve(ctrl, depth=0, n=16):
            a, b, d, e = [sky_p(sign*i, j, depth) for i, j in ctrl]
            return [a*(1-t)**3 + 3*b*t*(1-t)**2 + 3*d*t*t*(1-t) + e*t**3
                    for t in (i/n for i in range(n+1))]

        bow = ((.93, 8.93), (1.88, 9.11), (1.43, 10.66), (1.88, 11.24))
        curl = ((1.50, 9.78), (1.52, 10.31), (.59, 10.41), (.87, 9.90))
        turn = ((.87, 9.90), (1.00, 9.69), (1.22, 9.87), (1.09, 9.99))
        tube("jade", sky_curve(bow), [.19 - .059*sin(pi*i/16) - .07*i/16 for i in range(17)], 12)
        tube("bronze", sky_curve(curl) + sky_curve(turn)[1:], .079, 10)
        for depth in (-1, 1):
            tube("gold", [p + front * depth * (.185 - .059*sin(pi*i/16) - .07*i/16)
                          for i, p in enumerate(sky_curve(bow))], .022, 7)
            tube("gold", sky_curve(curl, .078*depth) + sky_curve(turn, .078*depth)[1:], .016, 6)
        sky_bead(sky_p(sign*1.09, 9.99), front, .095, "red")

    # 外圈刻度与八枚嵌珠。两侧都能读到金属嵌线。
    sky_band("brass", c, u, up, 2.66, .224, .166)
    for side in (-1, 1):
        face = c + front * (.085 * side)
        for r in (2.568, 2.752):
            torus("gold", face, front, r, .021, 96, 6)
        for j in range(96):
            if j % 12 == 0:
                continue
            angle = j * tau / 96
            ray = u * cos(angle) + up * sin(angle)
            major = j % 3 == 0
            rod("jade", face + ray * 2.595, face + ray * (2.716 if major else 2.659),
                .018 if major else .011, 6)
    for j in range(8):
        a = j * tau / 8
        sky_bead(c + (u*cos(a) + up*sin(a))*2.66, front, .142, "gem" if j % 2 else "red")

    # 璇玑圈与倾斜的星带只在两根短轴处相接。
    meridian = (u*.49 + front*.87).normalized()
    normal = meridian.cross(up)
    sky_band("jade", c, meridian, up, 2.362, .136, .117)
    for side in (-1, 1):
        for radius in (2.311, 2.413):
            torus("gold", c + normal * (.056*side), normal, radius, .014, 88, 6)
        rod("bronze", c + up*(2.30*side), c + up*(2.64*side), .085, 16)
        rod("gold", c + up*(2.46*side), c + up*(2.51*side), .124, 16)
    for j in range(12):
        a = (j+.5) * tau/12
        sky_bead(c + (meridian*cos(a) + up*sin(a))*2.362, normal, .066, "pearl")

    angle = radians(23)
    equator = u*cos(angle) + up*sin(angle)
    pole = equator.cross(-front)
    hinge = normal.cross(pole).normalized()
    sky_band("bronze", c, equator, -front, 2.039, .113, .153)
    for side in (-1, 1):
        torus("gold", c + pole*(.069*side), pole, 2.078, .021, 88, 7)
        rod("brass", c + hinge*(2.014*side), c + hinge*(2.37*side), .069, 14)
        rod("red", c + hinge*(2.138*side), c + hinge*(2.232*side), .098, 14)
        rod("gold", c + equator*(.55*side), c + equator*(2.04*side), .035, 12)
        for radius, depth, width in ((.61, .114, .088), (1.01, .14, .067), (1.94, .083, .075)):
            p = c + equator * (radius*side)
            rod("jade", p - equator*depth/2, p + equator*depth/2, width, 12)
            torus("gold", p, equator, width, .016, 14, 6)
    for j in range(16):
        a = tau*j/16
        ray = equator*cos(a) - front*sin(a)
        sky_bead(c + ray*2.039, pole, .106 if j % 4 == 0 else .063,
                 "red" if j % 4 == 0 else "pearl")

    # 日芯外的十二锋有长短之分，剪影留白不填满。
    ball("gold", c, .613, 40, 24)
    torus("brass", c, front, .615, .033, 64, 8)
    torus("gold", c, front, .831, .028, 72, 7)
    for j in range(12):
        a = tau*j/12 + angle
        ray = u*cos(a) + up*sin(a)
        tangent = up*cos(a) - u*sin(a)
        mid = c + ray*.748
        points = [c + ray*.571, c + ray*(1.024 if j % 2 else .888),
                  mid + tangent*.082, mid + front*.059,
                  mid - tangent*.082, mid - front*.059]
        faces = []
        for k in range(4):
            i, l = 2+k, 2+(k+1)%4
            faces.extend(((0, l, i), (1, i, l)))
        mesh("gold" if j % 2 else "brass", points, faces)

    lathe("brass", (x, y, 0), [(.119, 15.863), (.143, 15.909),
                               (.099, 15.947), (.065, 15.975)], 20)
    ball("pearl", (x, y, 16.006), .092, 16, 8)


def pond_bridge():
    """A bowed crossing 5.2 m long, with a continuous clear path between the rails."""
    group("步月桥 · 镂空圆光与金丝压栏")

    def deck(x, t, dz=0):
        return x, -5.85 + 2.6*t, 8.4 + .82*(1-t*t) + dz

    def strip(mat, left, right, z0, z1, start=-1, end=1, n=48):
        v, f = [], [(0,1,2,3)]
        for i in range(n+1):
            t = start + (end-start)*i/n
            for x, h in ((left,z0),(right,z0),(right,z1),(left,z1)):
                v.append(deck(x,t,h*min(1, .015 + 2.85*(1-t*t)) if h<0 else h))
            if i<n:
                for j in range(4):
                    p, q = i*4+j, i*4+(j+1)%4
                    f.append((p,p+4,q+4,q))
        f.append(tuple(reversed(range(4*n,4*n+4))))
        mesh(mat,v,f)

    strip("rock",-1.031,1.031,-.264,-.036)
    for i in range(21):
        lo = -1+(i+.016)*2/21
        hi = -1+(i+.984)*2/21
        strip("stone",-.814,.814,-.043,.002,lo,hi,3)
    for sign in (-1,1):
        x = sign*.927
        strip("stone",x-.111,x+.111,-.068,.055)
        strip("jade",x-.048,x+.048,.142,.214)
        strip("wine",x-.049,x+.049,.663,.73)
        for material, dx, dz, radius in (("brass",.095,.027,.013),("gold",.046,.184,.009),
                                          ("red",0,.747,.061),("gold",.056,.728,.011)):
            tube(material,[deck(x+dx*sign,k/36,dz) for k in range(-36,37)],radius,10)
        # The pale voussoirs sit just outside the darker stone barrel.
        edge = sign*1.055
        for j in range(-9,10):
            lo, hi = (j-.47)/10,(j+.47)/10
            strip("ivory" if j else "brass",edge-.035,edge+.035,-.245,-.027,lo,hi,3)
        for j in range(-3,4):
            t = j/3
            box("stone",deck(x,t,.113),(.193,.181,.226))
            box("red",deck(x,t,.499),(.132,.132,.67))
            for h,r in ((.242,.095),(.281,.082),(.797,.096),(.863,.088)):
                rod("brass" if h!=.797 else "jade",deck(x,t,h-.019),deck(x,t,h+.019),r,8)
            ball("gold",deck(x,t,.917),(.073,.073,.096),10,6)
            ball("jade",deck(x,t,1.012),.035,8,5)
        for j in range(-3,3):
            t = (j+.5)/3
            mid = deck(x,t,.438)
            torus("red",mid,(1,0,0),.193,.031,28,7)
            torus("brass",mid,(1,0,0),.159,.010,28,5)
            for side in (-1,1):
                u = t+side*.115
                rod("red",deck(x,u,.211),deck(x,u,.677),.021,7)
                # Carved hooked spandrels echo the round opening on either side.
                for z, d in ((.214,1),(.662,-1)):
                    path = [(0,0),(.063,.092),(.091,.117),(.127,.107),(.136,.078),(.116,.06)]
                    tube("brass",[deck(x,u-side*a/2.6,z+d*b) for a,b in path],.016,6)


def garden():
    """Stone-lined water court, with lotus flowers above a few furrows of reflected light."""
    group("雨歇池 · 太湖石、菖蒲和临风荷叶")
    rng = random.Random(2047)
    uniform = rng.uniform
    water = 8.484

    def shore(a):
        k = .964 + .027*sin(5*a+.4) + .016*cos(9*a)
        return 5.12*k*cos(a), -5.85+2.015*k*sin(a)

    def rock(x, y, rx, ry, h, angle, mat="rock"):
        n = 9
        v, f = [], []
        bias = [uniform(.75,1.12) for _ in range(n)]
        drift = uniform(-.31,.31)
        for k, (level,scale) in enumerate(((0,.85),(.42,1),(.79,.81),(1,.52))):
            for i in range(n):
                a = tau*i/n
                r = bias[i]*scale*uniform(.84,1.08)
                u, w = rx*(r*cos(a)+level*drift), ry*r*sin(a)
                v.append((x+cos(angle)*u-sin(angle)*w, y+sin(angle)*u+cos(angle)*w,
                          8.397+h*level*uniform(.91,1.06)))
                if k:
                    p, q = k*n+i, k*n+(i+1)%n
                    f.append((p-n,q-n,q,p))
        f.extend([tuple(reversed(range(n))),tuple(range(3*n,4*n))])
        mesh(mat,v,f)

    def reeds(x, y, height):
        for j in range(21):
            a = j*2.4
            length = height*uniform(.48,1)
            spread = length*uniform(.15,.74)
            v, f = [], []
            for i in range(5):
                u = i/4
                w = length*(.046*sin(.25+2.8*u)+.006)
                for side in (-1,0,1):
                    r = spread*(.18+.82*u*u) + (.54*w if side==0 else 0)
                    v.append((x+r*cos(a)-side*w*sin(a), y+r*sin(a)+side*w*cos(a),
                              8.41 + length*u - .68*spread*u**3))
                for p in range(3*i,3*i+2):
                    if i:
                        f.append((p-3,p-2,p+1,p))
            mesh(("pine","lime","leaf","leaf")[j%4],v,f,True)

    n = 160
    rim = [(*shore(tau*i/n),water) for i in range(n)]
    skin = rim + [(x,y,8.401) for x,y,h in rim] + [(0,-5.85,water)]
    mesh("water",skin,[(2*n,i,(i+1)%n) for i in range(n)] +
         [(n+i,n+(i+1)%n,(i+1)%n,i) for i in range(n)] + [tuple(reversed(range(n,2*n)))])
    for i in range(58):
        a = tau*i/58
        x, y = shore(a)
        if abs(x)<1.17:
            continue
        p, q = shore(a-.5*tau/58), shore(a+.5*tau/58)
        theta = atan2(q[1]-p[1],q[0]-p[0])
        rock(x,y,.78*math.dist(p,q),uniform(.137,.228),uniform(.16,.30),theta,
             "rock" if i%6 else "stone")
        if i%3:
            rock(.957*x,-5.85+.919*(y+5.85),.16,.103,uniform(.09,.17),theta)
        if i in (1,4,9,19,24,28,33,38,47,53,55):
            reeds(.943*x,-5.85+.938*(y+5.85),uniform(.34,.69))
    for x, y, s in ((3.29,-4.59,1.02),(-4.02,-6.76,.81),(-2.25,-4.16,.51)):
        for u,v,rx,ry,h in ((0,0,.34,.24,.97), (-.28,-.11,.25,.22,.57),
                            (.24,.03,.23,.19,.72),(.23,-.19,.21,.15,.27)):
            rock(x+s*u,y+s*v,s*rx,s*ry,h*s,uniform(0,pi))
        reeds(x-.33*s,y-.16*s,.82*s)

    def leaf(x, y, h, r, angle):
        tube("pine",[(x-.065,y,water-.014),(x,y,water+h)],.009,5)
        v, f = [(x,y,water+h)], []
        for i in range(19):
            a = angle+5.98*i/18
            outer = r*(1+.046*sin(6*a+.1))
            for k in (.53,1):
                level = r*(.16*k*k+.103*k*cos(a)+.053*k*k*sin(4*a))
                v.append((x+k*outer*cos(a),y+k*outer*sin(a),water+h+level))
            if i:
                p = i*2+1
                f.extend([(0,p-2,p),(p-2,p-1,p+1,p)])
        mesh(rng.choice(("leaf","pine","leaf","lime")),v,f,True)
        for i in range(1,19,3):
            tube("lime",[v[0],v[2*i+1],v[2*i+2]],.0029,4)

    def lotus(x, y, h, r):
        tube("leaf",[(x+.065,y+.036,water-.015),(x+.051,y,water+h*.62),
                     (x,y,water+h)], [.015,.012,.009], 7)
        for k, (count,size,rise) in enumerate(((10,1,.39),(8,.77,.66),(6,.5,.86))):
            for j in range(count):
                a = tau*j/count + k*.39
                v, f = [], []
                lift = rise*uniform(.89,1.09)
                for i in range(6):
                    t = i/5
                    w = (.054+.301*sin(pi*t)**.74)*r
                    for side in (-1,-.5,0,.5,1):
                        u = r*(.069 + size*t**1.32)
                        v.append((x+u*cos(a)-w*side*sin(a), y+u*sin(a)+w*side*cos(a),
                                  water+h + r*(t*lift+.135*sin(pi*t)*side*side)))
                    for p in range(i*5,i*5+4):
                        if i:
                            f.append((p-5,p,p+1,p-4))
                mesh(("pink","blush","ivory")[k],v,f,True)
        ball("pearl",(x,y,water+h+r*.24),(r*.24,r*.24,r*.29),10,5)
        for j in range(11):
            a = tau*j/11
            ball("gold",(x+.2*r*cos(a),y+.2*r*sin(a),water+h+.46*r),r*.054,5,3)

    for j,(x,y,s) in enumerate(((2.28,-6.68,1), (3.79,-5.66,.91), (1.66,-4.43,.61),
                                (-1.88,-5.32,.83),(-3.57,-5.89,.97),(-2.65,-7.1,.55))):
        for i in range(6):
            a = tau*i/6+j
            d = s*uniform(.27,.48)
            leaf(x+d*cos(a),y+d*sin(a),s*uniform(.045,.146),s*uniform(.188,.32),a)
        if j in (0,1,3,4):
            lotus(x,y,uniform(.39,.61),s*uniform(.188,.233))
        if j%2==0:
            for r in (.53,.63):
                path = [(x+s*r*cos(a),y+s*r*sin(a),water+.006)
                        for a in [j+.072*i for i in range(22)]]
                tube("aqua",path,.006,5)
    pond_bridge()


def tree(x, y, z, height, seed, blossom=False):
    """Wind-trained pine or a flowering tree. All growth below is in tree heights."""
    group(("绯樱 · " if blossom else "偃松 · ") + str(seed))
    rng = random.Random(seed)
    uniform = rng.uniform
    angle = uniform(0, tau)
    side = -1 if rng.random()<.5 else 1

    def point(p):
        u, v, w = p
        fit = height*min(1, .455 / max(.001, math.hypot(u, v)))
        top = w if w < .953 else .953 + .046*math.tanh((w-.953)/.046)
        return x + fit*u, y + fit*v, z + height*top

    def step(p, a, length, rise):
        return p[0] + cos(a)*length, p[1] + sin(a)*length, p[2] + rise

    def limb(path, radii, n):
        tube("bark", [point(p) for p in path], [height*r for r in radii], n)

    root = (0, 0, 0)
    for i in range(7):
        a = angle + i*tau/7
        elbow = step(root, a, .059, .027)
        toe = step(elbow, a+uniform(-.46,.46), uniform(.034,.076), -.024)
        limb([(0,0,.065), elbow, toe], [.032,.018,.003], 7)
    offsets = ((0,0,0), (.017,.012,.10), (.088,-.012,.26), (.07,.004,.36),
               (-.033,.022,.47), (-.056,.021,.58), (.027,-.01,.71),
               (.035,-.029,.78), (-.016,0,.855))
    trunk = [step(step(root,angle,t,w),angle+pi/2,side*s,0) for t,s,w in offsets]
    limb(trunk,[.059,.044,.039,.033,.028,.023,.019,.011,.006],11)

    def tuft(center, width, level):
        # Broad, uneven fans, with accents along the sunward rim.
        rows = []
        phase = uniform(0, tau)
        n = 11
        for radius, rise in ((.28,-.23),(.91,0),(.62,.28),(.2,.42)):
            for i in range(n):
                a = phase + tau*i/n
                off = step(center, a, radius*width*uniform(.76,1.19),
                           width*(rise+uniform(-.11,.11)))
                rows.append(point(off))
        faces = [(i,i+1 if i%n<n-1 else i-n+1,
                  i+n+1 if i%n<n-1 else i+1,i+n) for i in range(3*n)]
        faces.extend([tuple(reversed(range(n))),tuple(range(3*n,4*n))])
        base = ("rose","pink","blush") if blossom else ("pine","leaf","lime")
        mesh(base[level],rows,faces,True)
        count = 11 if blossom else 14
        for i in range(count):
            a = phase + 2.4*i
            rad = width*math.sqrt((i+.4)/count)
            p = step(center,a,rad*.82,.416*width-.256*rad)
            # A tiny bract joins each floret or needle cluster to its bough.
            mesh(base[level],[point(center),point(p),point(step(p,a+.88,.061*width,0))],[(0,1,2)])
            palette = [1,2,2] if blossom and level else ([0,1,1,1,2] if level else [0,0,1])
            color = base[rng.choice(palette)]
            if blossom:
                # Cupped five-lobed flowers seen from above and from the side.
                r = width*uniform(.22,.43)
                ring = [point(p)]
                for j in range(15):
                    b = a + j*tau/15
                    f = .52 if j%3==0 else 1
                    ring.append(point(step(p,b,f*r,f*r*(.23-.76*cos(b-a)))))
                mesh(color,ring,[(0,j+1,(j+1)%15+1) for j in range(15)])
            else:
                tips = [point(p)]
                for j in range(4):
                    b = a + j*.98
                    length = width*uniform(.18,.58)
                    tips.extend((point(step(p,b+.8,width*.108,width*.068)),
                                 point(step(p,b,length,length*uniform(.28,1.02)))))
                mesh(color,tips,[(0,j+2,j+1) for j in range(0,8,2)])

    # The crown is a sequence of shelves. Higher branches turn towards the light.
    for i in range(2,9):
        a = angle + side*(2.4*i+uniform(-.24,.24))
        p = trunk[i]
        reach = (.247 if blossom else .265) - .0037*(i-2)**2
        tilt = (.078 if blossom else -.022) if i<8 else .018
        q = step(p,a+.24,reach*.35,tilt*.5)
        end = step(q,a-.18,reach*.33,tilt*.5+.017)
        thick = .023-(i-2)*.0026
        limb([p,q,end], [thick,.69*thick,.46*thick], 7)
        for j in (-1,0,1):
            b = a + j*1.09
            fork = q if j==side else end
            reach2 = reach*uniform(.24,.42)
            rise = uniform(.065,.109) if blossom and i<8 else uniform(.004,.025)
            elbow = step(fork,b-.34,reach2*.60,rise*.55)
            tip = step(elbow,b,reach2*.40,rise*.45+.015)
            limb([fork,elbow,tip], [.009,.006,.0035], 6)
            size = uniform(.051,.068)
            tuft(tip, size*1.33, 0)
            for k in range(5):
                c = b + k*tau/5
                lift = uniform(.009,.054) if blossom and i<8 else uniform(.004,.027)
                twig = step(tip,c,size*uniform(.86,1.4),lift)
                limb([tip,twig], [.0037,.0016], 5)
                tuft(twig,size*(1 if blossom else .94),1 if k!=2 else 2)


def photography():
    section("10  晨光 · 镜头与摄影地坪")
    group("摄影地坪")
    box("mist", (0,0,-.14), (2200,2200,.265))
    flush()
    world = scene.world = bpy.data.worlds.new("薄云天光")
    if bpy.app.version < (5, 0, 0) or world.node_tree is None:
        world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.68,.81,1,1)
    bg.inputs[1].default_value = .78

    def light(name, p, color, energy, size, sun=False):
        data = bpy.data.lights.new(name, "SUN" if sun else "AREA")
        data.energy, data.color = energy, color
        if sun:
            data.angle = radians(size)
        else:
            data.shape, data.size = "DISK", size
        ob = bpy.data.objects.new(name,data)
        room.objects.link(ob)
        ob.location = p
        ob.rotation_euler = (Vector((0,0,10))-Vector(p)).to_track_quat("-Z","Y").to_euler()

    light("朝阳", (-28,-45,58), (1,.82,.62), 4.1, 6, True)
    light("南窗", (25,-28,32), (.84,.94,1), 8100, 20)
    light("金边", (8,24,38), (1,.88,.66), 18300, 16)
    light("水面反照", (-5,-19,7), (1,.83,.64), 1650, 12)

    def camera(name, p, focus, lens):
        data = bpy.data.cameras.new(name)
        data.lens, data.sensor_fit, data.clip_end = lens, "HORIZONTAL", 3000
        ob = bpy.data.objects.new(name,data)
        room.objects.link(ob)
        ob.location = p
        ob.rotation_euler = (Vector(focus)-Vector(p)).to_track_quat("-Z","Y").to_euler()
        return ob

    main = camera("携春远行", (31,-69,32.5), (0,0,11.55), 61.5)
    camera("北面 · 回望", (-42,61,32), (0,0,11.55), 60)
    camera("飞鸟 · 满庭春", (14,-29,57), (0,0,9.12), 45)
    camera("南池 · 花桥", (6,-20.5,17), (0,-5.8,9.23), 41)
    camera("东台 · 天仪", (19,-11,16), (9.49,1.78,12.3), 55)
    camera("北园 · 待月", (3.8,21,12), (0,8.3,10.36), 40)
    camera("步足 · 莲萼", (13,-24,6), (4,-10,5), 47)
    camera("重楼 · 飞檐", (-15,-23,21), (0,2,17), 51)
    scene.camera = main
    configure_preview(scene, main, (0,0,12), distance=46, strength=1.16, rotation=.45)
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = 3
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.sample_clamp_indirect = 3.0
    scene.cycles.sample_clamp_direct = 8.0
    scene.cycles.blur_glossy = .8
    scene.cycles.use_denoising = True
    scene.cycles.use_adaptive_sampling = True
    preview = "--preview" in sys.argv
    scene.cycles.samples = 10 if preview else 64
    scene.render.resolution_x, scene.render.resolution_y = (1080,900) if preview else (3240,2700)
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


def build():
    hull()
    section("02  行云 · 莲足与铜枢")
    legs()
    section("03  东台 · 候日")
    orrery()
    section("04  南苑 · 花桥春水")
    garden()
    orchard()
    terrace()
    palace()
    moon_court()
    cloud_silk()
    photography()


if __name__ == "__main__":
    build()
