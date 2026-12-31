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
scene["方位"] = "南向 −Y，舱坪 8.40 m，园坪 12.30 m"

# Display sRGB swatches. All shaders use the same metre scale, including linked details.
COLORS = dict(
    ink="242729", blue="3e484a", tile="525c5e", roll="646c6b", jade="3a524b", aqua="5c7166",
    gold="bc9255", bronze="81553a", brass="996c40", iron="393b39", rubbed="91745b",
    gem="57766d", pearl="e3bc82", red="82392b", wine="44251c", wood="704330",
    ivory="d6cbb7", paper="e7bb81", stone="b6ad9a", rock="68675e", sand="a59583",
    paving="675d51", path="9e978a", path2="938e84", slate="555857", bark="48382f",
    pine="2d4231", leaf="526738", lime="849051", pink="ca9590", blush="e5c1b0",
    rose="964648", water="345a55", silk="9f3721", mist="b4c4cd",
    linen="c6b492", porcelain="93afac", leather="894729", indigo="34445a",
    walnut="493025", scroll="d3bd91", plank="82553b", wax="ffaf58",
    reed="94a391", sunset="bd532c", sail="e4d1a8", cinnabar="9e3925", deep="272b2f")
materials = {}


def material(key):
    """Layer mineral staining, directional grain and fine tooth in world metres."""
    if key in materials:
        return materials[key]

    def linear(h):
        return tuple((int(h[i:i+2],16)/255)**2.2 for i in (0,2,4))

    rgb = linear(COLORS[key])
    m = bpy.data.materials.new("云行 · " + key)
    materials[key] = m
    m.diffuse_color = (*rgb,1)
    if bpy.app.version < (5,0,0) or m.node_tree is None:
        m.use_nodes = True
    nodes, link = m.node_tree.nodes, m.node_tree.links.new
    bs = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    metal = dict(gold=.84, bronze=.76, brass=.78, iron=.68, rubbed=.81).get(key, 0)
    tile = key in ("tile","roll","blue")
    timber = key in ("red","wine","wood","bark","walnut","plank")
    organic = key in ("leaf","pine","lime","pink","rose","blush")
    water = key == "water"
    rough = (.16 if water else .32 if key in ("gold","rubbed") else .46 if metal else
             .54 if tile or timber else .76)
    bs.inputs["Metallic"].default_value = metal
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Base Color"].default_value = (*rgb,1)
    if key in ("paper","pearl"):
        bs.inputs["Emission Color"].default_value = (*rgb,1)
        bs.inputs["Emission Strength"].default_value = .23 if key=="paper" else .4
    if key in ("wax","silk"):
        bs.inputs["Emission Color"].default_value = (*rgb,1)
        bs.inputs["Emission Strength"].default_value = 3.8 if key=="wax" else .54
    if key in ("porcelain","indigo","sail","scroll"):
        rough = .21 if key=="porcelain" else .73
    if key == "mist":
        return m

    def node(kind,x,y):
        n = nodes.new("ShaderNode"+kind)
        n.location = (x,y)
        return n

    coord = node("TexCoord",-1250,100).outputs["Object"]
    stretch = node("VectorMath",-1000,-120)
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = ((5.6,4.4,.46) if timber else
                                       (1.3,4.2,1) if water else (1,1,1))
    link(coord, stretch.inputs[0])

    def grain(vec,freq,y):
        n = node("TexNoise",-780,y)
        n.inputs["Scale"].default_value = freq
        n.inputs["Detail"].default_value = 4.
        n.inputs["Roughness"].default_value = .65
        link(vec,n.inputs["Vector"])
        return n.outputs["Fac"]

    stain = grain(coord, 2.65 if metal else .92 if tile else 1.74,330)
    fine = grain(stretch.outputs[0], 5.5 if timber or water else 42 if metal else 26,-40)
    layers = node("MixRGB",-540,280)
    layers.inputs[0].default_value = .62 if timber else .35
    link(stain,layers.inputs[1])
    link(fine,layers.inputs[2])
    pigment = node("ValToRGB",-307,245)
    stops = pigment.color_ramp.elements
    for stop, pos, f in zip(stops,(.32,.676),(.43,1.49)):
        stop.position = pos
        stop.color = (*(v*f for v in rgb),1)
    if metal and key not in ("gold","rubbed"):
        stops.new(.389).color = (*linear("405049" if key != "iron" else "34322d"),1)
        stops.new(.471).color = (*(c*.77 for c in rgb),1)
    link(layers.outputs[0],pigment.inputs[0])
    link(pigment.outputs["Color"],bs.inputs["Base Color"])
    if not organic:
        finish = node("MapRange",-275,-78)
        finish.inputs[1].default_value,finish.inputs[2].default_value = .34,.67
        spread = .062 if water else .13
        finish.inputs[3].default_value,finish.inputs[4].default_value = rough+spread,rough-spread
        link(layers.outputs[0],finish.inputs[0])
        link(finish.outputs[0],bs.inputs["Roughness"])
        bump = node("Bump",-218,-349)
        bump.inputs["Strength"].default_value = .29 if not water else .185
        bump.inputs["Distance"].default_value = .006 if metal or timber else .021 if water else .014
        link(fine,bump.inputs["Height"])
        link(bump.outputs[0],bs.inputs["Normal"])
    if water:
        bs.inputs["IOR"].default_value = 1.333
        bs.inputs["Coat Weight"].default_value = .45
        bs.inputs["Coat Roughness"].default_value = .12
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
    section("01  承露盘 · 舱板与斜撑")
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
    # Lapped strakes and exposed seams give the underside depth without a gilded skirt.
    for k,(lo,hi) in enumerate(zip(((6.72,4.16,3),(10.8,8.12,4.61),(12.5,9.82,5.56)),
                                   ((10.87,8.17,4.59),(12.53,9.87,5.53),(13.31,10.43,6.61)))):
        group("分舱铜板 · "+str(k+1))
        for i in range(32):
            def skin(u,t,proud=0):
                a,b,h = (x+(y-x)*t for x,y in zip(lo,hi))
                relief = .18*sin(pi*t)+proud
                return oval(a+relief,b+relief,h,tau*(i+.5*k+u)/32)
            grid(("bronze","iron","jade","bronze")[(i+k)%4],
                 [[skin(u,t) for u in (.006,.25,.5,.75,.994)] for t in (0,.21,.47,.73,1)])
            beam_path = [skin(0,t) for t in (0,.21,.47,.73,1)]
            tube("iron",beam_path,.078,7)
            for t in (.115,.50,.885):
                ball("rubbed",skin(0,t,.065),.05,7,4)
    group("檐下 · 横枋与斜撑")
    belt("wine",[(13,10.1,6.54),(13.3,10.39,6.81),(13.49,10.58,7.73),(14.5,11.54,7.85)])
    for i in range(64):
        t = tau*i/64
        def at(u,h,r=0):
            return oval(13.53+r,10.66+r,h,t+u*tau/64)
        for k in range(4):
            beam("wood" if (i+k)%4 else "wine",at(.006,6.91+k*.247),at(.994,6.91+k*.247),.18,.218)
        for side in (-1,1):
            rod("bronze",at(0,6.72,.025),at(side*.37,7.82,.86),.097,6,.137)
        rod("iron",at(0,6.65,.087),at(0,7.94,.37),.146,8)
        beam("wine",at(0,7.79,.12),at(0,7.79,1.23),.326,.268)
        ball("rubbed",at(0,7.8,1.256),.094,8,4)


def facade(x, y, a):
    """u points along the eave, v towards the visitor, z is absolute."""
    c, s = cos(a), sin(a)

    def at(u,v,z):
        return Vector((x+u*c+v*s, y+u*s-v*c, z))
    return at


def beam(mat, p, q, w, h):
    d = Vector(q)-Vector(p)
    box(mat, (Vector(p)+Vector(q))*.5, (d.length,w,h), atan2(d.y,d.x))


def lantern(x,y,z,s=1,shade="silk"):
    # The hook is the datum. Petal ribs follow a silk shade around a warm core.
    c = (x,y,z)
    def form(mat, profile):
        lathe(mat,c,[(r*s,h*s) for r,h in profile],16)
    form("brass",[(.018,0),(.018,-.18),(.14,-.19),(.16,-.25)])
    form(shade,[(.12,-.78),(.205,-.72),(.254,-.6),(.254,-.427),(.205,-.31),(.13,-.24)])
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
            h = eave + rise*(1-t)**1.37 + .62*lift*u**4*t**2.32
            return at(u*(a+(w-a)*t), b+(d-b)*t, h+offset*s)

        def sheet(mat, h, flip):
            grid(mat, [[pt(j/22,k/14,h) for j in range(-22,23)] for k in range(15)],True,flip)

        sheet("blue",0,True)
        sheet("wine",-.207,False)
        for m, h, radius in (("wine",-.224,.078),("wood",-.118,.105),("tile",-.026,.048)):
            tube(m,[pt(j/28,1,h) for j in range(-28,29)],radius*s,8)
        # Horizontal tile overlaps. Overlapping rolls terminate in capped bosses.
        n = max(4,round((d-b)/(.285*s)))
        for k in range(1,n):
            t = 1-(k/n)**1.32
            tube("blue",[pt(j/22,t,.013) for j in range(-22,23)],.018*s,5)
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
            # Low, lapped barrel tiles; joints stagger from one run to the next.
            shade = ("tile","tile","roll","blue","tile")[(j*13+side*7)%5]
            tube(shade,path,.056*s,8)
            for k in range(1,n):
                t = 1-((k+.15*(j%2))/n)**1.32
                if t <= t0+.02:
                    continue
                joint = pt(w*u/(a+(w-a)*t),t,.028)
                end = pt(w*u/(a+(w-a)*(t+.014)),t+.014,.028)
                rod(shade,joint,end,.057*s,8,.069*s)
            v = Vector((sin(side*pi/2),-cos(side*pi/2),0))
            c = path[-1]
            rod("blue", c-v*.031*s,c+v*.115*s,.077*s,10)
            rod("tile", c+v*.114*s,c+v*.135*s,.058*s,8)
            if j % 2 == 0:
                rod("wood",pt(u,.59,-.26),pt(u,1,-.26),.053*s,8)
                rod("stone",pt(u,1,-.26),pt(u,1,-.26)+v*.026*s,.043*s,8)
        # All four corners carry a sweeping rib; only one side makes the shared hip.
        for m, h, r in (("wine",-.12,.156),("blue",.076,.148),("tile",.205,.041)):
            # Sink the start of each hip under the next balcony instead of through it.
            path = [pt(1,k/22,h-(.215*max(0,1-k/3)**2 if b>.1 else 0)) for k in range(23)]
            tube(m,path,s*r,9)
        diag = Vector((w-a,-(d-b),0)).normalized()
        diag.rotate(Matrix.Rotation(side*pi/2,3,'Z'))
        end = pt(1,1)
        up = Vector((0,0,1))
        tip = [end+s*(diag*v+up*h) for v,h in
               ((-.26,.07),(0,.09),(.176,.137),(.303,.28),(.32,.433))]
        tube("blue",tip,[s*i for i in (.145,.152,.13,.087,.026)],9)
        tube("rubbed",[p+up*r*s for p,r in zip(tip,(.14,.15,.13,.09,.02))],.022*s,6)
        if chimes:
            anchor = pt(.978,.982,-.21)
            rod("iron",anchor,anchor-up*.33*s,.018*s,6)
            lathe("brass",anchor,[(.127*s,-.49*s),(.086*s,-.44*s),
                                  (.073*s,-.32*s),(.016*s,-.29*s)],12)
            rod("bronze",anchor-up*.454*s,anchor-up*.667*s,.016*s,6)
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
        if name=="摘星台" and i==3:
            for low,high in ((-a,-.708),(.708,a)):
                rail(at(low,b,z+.045*s),at(high,b,z+.045*s),2,.93*s)
        elif stairs and i%2==0:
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
                lantern(*at(u+.5*gap,v+.31*s,z+h-.243*s),.765*s)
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
            if name == "二层" and i==3 and j==count//2:
                box("wood",at(0,v,z+2.392),(gap,.162,.502),a)
                for side in (-1,1):
                    box("wine",at(side*(gap*.5-.036),v,z+1.074),(.072,.178,2.148),a)
                continue
            if name == "首层" and i%2 == 0 and j == count//2:
                box("wood",at(0,v,z+2.706),(gap,.24,.74),a)
                for side in (-1,1):
                    box("wine",at(side*(gap*.5-.047),v,z+1.17),(.094,.223,2.34),a)
                continue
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
    ball("gem",(x,y,z+1.055*s),.234*s,24,14)
    torus("gold",(x,y,z+s*1.05),(0,0,1),.24*s,.019*s)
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
    spire(x,y,24.095,.86)
    group("金枋 · 上承屋架")
    for z,w,d,h,s in ((11.89,4.75,2.89,.875,1),(16.78,3.55,2.136,.93,.86),
                      (21.36,1.91,1.49,1.176,.76)):
        box("wine",(x,y,z+h/2),(w*2,d*2,h))
        for offset in (.07,.43,.66):
            box("jade" if offset<.6 else "brass",(x,y,z+offset*s),
                (w*2+.35*s,d*2+.35*s,.12*s))
    for z,w,d,h in ((12.73,3.68,2.16,1.32),(17.65,2.04,1.53,1.28)):
        box("wood",(x,y,z+h*.5),(w*2,d*2,h))


def west_house():
    section("07  西亭 · 听松")
    x, y = -11.23,2.09
    group("听松亭 · 绣墩与小几")
    box("stone",(x,y,8.52),(4.33,3.73,.24))
    box("red",(x,y,8.636),(4.04,3.42,.057))
    lathe("wood",(x,y-.328,8.66),[(.41,0),(.41,.083),(.205,.22),(.201,.66),(.43,.79),(.73,.80),(.73,.89),(0,.89)])
    for i in (0,2):
        a = i*pi/2
        p = (x+1.055*cos(a),y-.548,8.66)
        lathe("jade",p,[(.255,0),(.31,.14),(.31,.286),(.263,.42),(.275,.46),(0,.46)])
        torus("gold",Vector(p)+Vector((0,0,.396)),(0,0,1),.278,.021,16,6)
    for i in range(4):
        a = pi/2*i+.74
        p = (x+.47*cos(a),y-.328+.47*sin(a),9.55)
        lathe("ivory",p,[(.062,0),(.093,.115),(.075,.115),(.055,.046),(0,.046)],12)
    gallery("听松亭",x,y,8.66,1.805,1.50,3,3,2.53,.77,True)
    box("wine",(x,y,11.526),(3.71,3.14,.842))
    roof("听松亭",x,y,(2.79,2.46),(.892,.055),11.52,1.81,.835,.79)
    spire(x,y,13.41,.41)


def tree(x, y, z, height, seed, blossom=False):
    """Wind-trained pine or a flowering tree. All growth below is in tree heights."""
    group(("绯樱 · " if blossom else "偃松 · ") + str(seed))
    rng = random.Random(seed)
    uniform = rng.uniform
    angle = uniform(0, tau)
    side = -1 if rng.random()<.5 else 1

    def point(p):
        u, v, w = p
        radius = math.hypot(u,v)
        fit = height if radius < .39 else height*(.39+.063*math.tanh((radius-.39)/.063))/radius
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
    limb(trunk,[.047,.034,.028,.024,.022,.017,.013,.009,.004],11)

    def tuft(center, width, level):
        # 深层是贴枝的暗叶，外侧分布疏密不一的折叶，边缘留透光的缝。
        phase = uniform(0,tau)
        flowering = blossom and level and rng.random()<.42
        for i in range(24):
            a = phase + 2.4*i + uniform(-.32,.32)
            t = sqrt(i/24)
            reach = t*width*uniform(.52,.9)
            dz = width*(.45-.7*t*t+uniform(-.25,.24))
            if blossom:
                dz *= 1.46
            p = step(center,a,reach,dz)
            verts = [point(center),point(step(p,a+1.43,.13*width,.04*width)),point(p)]
            faces = [(0,2,1)]
            for j in range(4):
                b = a + uniform(-.82,.82) + j*.6 - .9
                size = width*uniform(.28,.69)
                h = size*uniform(-.59,1.09)
                mid = step(p,b,size*.47,h*.55+.114*size)
                n = len(verts)
                verts.extend((point(step(mid,b-1.51,size*.223,-.12*size)),
                              point(mid),point(step(mid,b+1.51,size*.223,-.08*size)),
                              point(step(p,b,size,h))))
                faces.extend(((2,n,n+1),(2,n+1,n+2),(n,n+3,n+1),(n+1,n+3,n+2)))
            color = rng.choice(("pine","leaf","leaf","lime") if level and dz>0
                               else ("pine","pine","leaf"))
            mesh(color,verts,faces)
            if flowering and i%3==1:
                r = uniform(.005,.011)
                flower = [point(p)]
                for j in range(10):
                    b = a+tau*j/10
                    v = r if j%2 else .54*r
                    flower.append(point(step(p,b,v,v*(.45-.8*cos(b-a)))))
                mesh(rng.choice(("pink","blush","blush")),flower,
                     [(0,j+1,(j+1)%10+1) for j in range(10)])

    # The crown is a sequence of shelves. Higher branches turn towards the light.
    for i in range(2,9):
        a = angle + side*(2.4*i+uniform(-.24,.24))
        p = trunk[i]
        reach = (.271 if blossom else .293) - .0037*(i-2)**2
        tilt = (.078 if blossom else -.022) if i<8 else .018
        reach *= uniform(.77,1.15)
        q = step(p,a+.24,reach*.35,tilt*.5)
        end = step(q,a-.18,reach*.33,tilt*.5+.017)
        thick = .016-(i-2)*.0019
        limb([p,q,end], [thick,.69*thick,.46*thick], 7)
        for j in (-1,0,1):
            b = a + j*1.09
            fork = q if j==side else end
            reach2 = reach*uniform(.24,.42)
            rise = uniform(.065,.109) if blossom and i<8 else uniform(.004,.025)
            elbow = step(fork,b-.34,reach2*.60,rise*.55)
            tip = step(elbow,b,reach2*.40,rise*.45+.015)
            limb([fork,elbow,tip], [.009,.006,.0035], 6)
            size = uniform(.057,.081)
            tuft(tip, size*1.33, 0)
            for k in range(5):
                c = b + k*tau/5 + uniform(-.4,.4)
                lift = uniform(.009,.054) if blossom and i<8 else uniform(.004,.027)
                twig = step(tip,c,size*uniform(.6,1.21),lift)
                limb([tip,twig], [.0037,.0016], 5)
                tuft(twig,size*(1 if blossom else .94),1 if k!=2 else 2)


def orchard():
    """Four banks of garden stone, moss, flowering shrubs and crooked specimen trees."""
    for x,y,h_tree,seed,bloom in ((-7.33,-5.86,5.35,73,True),(8.21,-5.75,4.87,234,False),
                             (-8.04,6.02,4.67,85,False),(6.91,7.36,2.88,172,True)):
        rng = random.Random(seed+17)
        group("叠石花坞 · " + str(seed))
        bearing = atan2(y,x)+pi/2
        def at(a,b,l):
            return (x+a*cos(bearing)-b*sin(bearing), y+a*sin(bearing)+b*cos(bearing),8.4+l)
        u = rng.uniform

        def crag(a,b,w,d,h,mat):
            verts = []
            n = 9
            phase = u(-.3,.3)
            shape = [u(.74,1.11) for _ in range(n)]
            for level,r in ((-.11,.94),(.45,1),(.88,.79),(1,.39)):
                for j in range(n):
                    t = tau*j/n+phase
                    k = shape[j]*r*u(.85,1.1)
                    verts.append(at(a+w*k*cos(t)-.18*level*h,b+d*k*sin(t),
                                    h*(level+u(-.065,.065))))
            faces = [(i,i//n*n+(i+1)%n,i//n*n+(i+1)%n+n,i+n) for i in range(3*n)]
            faces.extend((tuple(reversed(range(n))),tuple(range(3*n,4*n))))
            mesh(mat,verts,faces)

        crag(0,0,2.09,1.01,.29,"pine")
        for i in range(15):
            t = i*tau/15+u(-.13,.13)
            crag(1.83*cos(t),.82*sin(t),u(.28,.58),u(.16,.33),
                 u(.18,.43),rng.choice(("rock","slate")))
        for i in range(5):
            crag(u(.85,1.57),u(-.43,.43),u(.18,.42),u(.2,.45),
                 u(.49,1.23),"rock" if i%2 else "slate")

        # 水边细长的弓形叶，内层挺立，外层自然披垂。
        for i in range(24):
            a = i*2.4
            r = u(.52,1.01)
            p,q = 1.7*r*cos(a),.82*r*sin(a)
            h = u(.24,.6)
            for j in range(15):
                t = 2.4*j+u(-.35,.35)
                k = j/15
                length = h*(.25+.83*k)
                verts = []
                for f in (0,.36,.74,1):
                    d = f*length
                    rise = h*f*(1.58-.29*k-f*(.36+.77*k))
                    for width in (-1,1):
                        w = width*h*(.004+.077*sin(pi*f))
                        verts.append(at(p+d*cos(t)-w*sin(t),q+d*sin(t)+w*cos(t),.09+rise))
                mesh(rng.choice(("pine","leaf","leaf","lime")),verts,
                     [(m,m+2,m+3,m+1) for m in (0,2,4)],True)
        tree(x,y,8.648,h_tree,seed,bloom)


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
    group("檐上 · 燕尾绫")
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
    silk(0,2.09,25.702,4.71,1.015,.58,.02)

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

def leg_boot(point, x, z):
    """Staggered soles and blunt overlapping toes, posed as a sculpture."""
    def shoe(cx,cy,w,d,profiles,mat):
        outline = [(-1,-.63),(-.74,-1),(.63,-1),(1,-.48),(1,.48),(.63,1),(-.74,1),(-1,.63)]
        pts = [point(x+cx+a*w*s, cy+b*d*s,z+h) for s,h in profiles for a,b in outline]
        caps = [tuple(reversed(range(8))),tuple(range(len(pts)-8,len(pts)))]
        mesh(mat,pts,list(strips(8,len(profiles)))+caps)

    for i in (-1,0,1):
        shoe(.76-.18*abs(i),i*.689,1.014,.332,[(.89,0),(1,.098),(1,.28),(.88,.362)],"iron")
        shoe(.76-.18*abs(i),i*.689,.98,.348,[(1,.275),(.98,.402),(.81,.51)],"bronze")
        shoe(1.27-.18*abs(i),i*.689,.485,.315,[(1,.406),(.75,.519),(.69,.554)],"rubbed")
    shoe(-.84,0,.66,.885,[(.92,0),(1,.12),(1,.383),(.86,.55)],"iron")
    shoe(-.077,0,1.17,.939,[(1,.368),(.96,.614),(.8,.782)],"jade")
    for side in (-1,1):
        shoe(-.08,side*.614,.59,.125,[(1,.59),(.85,1.10),(.57,1.42)],"bronze")
        for j in range(5):
            a = point(x-.873+.396*j,.837*side,z+.51)
            rod("rubbed",a,a+Vector((0,0,.086)),.068,6)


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

    n, m = 8, 14
    verts = [at(.035+.93*i/m, tau*j/n) for i in range(m+1) for j in range(n)]
    faces = [(u, v, v+n, u+n) for i in range(m) for j in range(n)
             for u, v in [(i*n+j, i*n+(j+1)%n)]]
    faces += [tuple(reversed(range(n))), tuple(range(m*n, (m+1)*n))]
    mesh(coat, verts, faces)
    for i in (0,2,4,6):
        a = tau*i/n
        tube("rubbed",[at(.13+.74*j/12,a,.02) for j in range(13)],.049,6)
    for i in range(1,8,2):
        for t in (.33,.67):
            ball("iron",at(t,tau*i/n,.023),.064,6,4)
    for t in (.245,.78):
        tube("iron",[at(t,tau*j/n) for j in range(n)],.055,6,True)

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
        leg_arm(point, hip, knee, .25, 1.04, .75, "bronze")
        leg_arm(point, knee, ankle, .15, .845, .613, "iron")
        leg_dial(point, *knee, radians(i*17))


def orrery():
    """东台 · 日轮以一轴穿心，三圈依次收进。仅为静态天象雕塑。"""
    group("东台 · 承露座与璇玑日轮")
    x, y, z = 15.42, .0, 13.12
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
                tube("water",path,.004,5)
    pond_bridge()


# Both decks follow one sheer line. The upper deck is cut into strips at
# the stair stringers, so the openings pass through every skin of the floor.
CABIN = 8.40
GARDEN = 12.30
RISE = GARDEN - CABIN
BAYS = 40
ORIELS = (10,27,33)
SLOTS = ((-7.13,-5.59),(5.59,7.13))
BOTTOM, LANDING = -3.48, 2.68


def shift(first, delta):
    dx,dy,dz = delta
    for entry in batches[first:]:
        entry[2] = [(x+dx,y+dy,z+dz) for x,y,z in entry[2]]


def upper(fn, height=0):
    first = len(batches)
    fn()
    shift(first,(0,0,RISE+height))


def shore(t, z, inset=0):
    c,s = cos(t),sin(t)
    # The east bow carries a raised instrument deck; the stern is shorter and fuller.
    x = (14.82-inset)*c + (4.84 if c>0 else 3.43)*c**5
    y = (11.82-inset)*s*(1-.046*c*c)
    return Vector((x,y,z))


def panel(mat,outline,depth):
    n = len(outline)
    pts = [Vector(v)-Vector((0,0,depth)) for v in outline]+list(outline)
    mesh(mat,pts,[*strips(n,2),tuple(reversed(range(n))),tuple(range(n,2*n))])


def deck(z, garden=False):
    group("庭台 · 留出东西梯井" if garden else "楼船 · 船板与夹层")
    border = [shore(tau*j/160,z) for j in range(81)]
    def breadth(x):
        for p,q in zip(border,border[1:]):
            if q.x-1e-5 <= x <= p.x+1e-5:
                return max(.003,p.y+(q.y-p.y)*(p.x-x)/(p.x-q.x))
        raise ValueError(x)
    pitch = .576 if garden else .258
    # Align side faces with the rim at each change of slope.
    xs = {0. if abs(p.x)<1e-6 else float(p.x) for p in border}
    xs.update(i*pitch for i in range(-80,80) if border[-1].x<i*pitch<border[0].x)
    if garden:
        xs.update(x for pair in SLOTS for x in pair)
    xs = sorted(xs)
    for j,(a,b) in enumerate(zip(xs,xs[1:])):
        x = (a+b)*.5
        ya,yb = breadth(a),breadth(b)
        bounds = [(-ya,-yb,ya,yb)]
        if garden and any(lo<x<hi for lo,hi in SLOTS):
            bounds = [(-ya,-yb,BOTTOM,BOTTOM),(LANDING,LANDING,ya,yb)]
        for la,lb,ha,hb in bounds:
            panel("paving" if garden else "walnut",[(a,la,z-.028),(b,lb,z-.028),
                  (b,hb,z-.028),(a,ha,z-.028)],.186)
            # Staggered joints, with the top courses stopped against the coamings.
            k = 0
            u,v = la,lb
            while min(ha-u,hb-v)>.001:
                length = (1.046 if garden else 3.24)*(.48 if k==0 and j%2 else 1)
                if min(ha-u,hb-v)<length+.25:
                    end_a,end_b = ha,hb
                else:
                    end_a,end_b = u+length,v+length
                margin = min(.007,(b-a)*.1,(end_a-u)*.1,(end_b-v)*.1)
                m = ("path","path2","path","sand") if garden else ("plank","plank","wood","plank")
                panel(m[(j+3*k)%4],[(a+margin,u+margin,z),(b-margin,v+margin,z),
                      (b-margin,end_b-margin,z),(a+margin,end_a-margin,z)],.031)
                u,v = end_a,end_b
                k += 1
    group("庭台 · 舷边" if garden else "楼船 · 艏艉斜肋")
    for i in range(BAYS):
        t0,t1 = tau*i/BAYS,tau*(i+1)/BAYS
        for k in range(4):
            a,b = t0+(t1-t0)*k/4,t0+(t1-t0)*(k+1)/4
            for mat,h,r,d in (("wine",-.196,.332,.139),("brass",-.333,.046,.176),
                              ("wood",-.414,.112,.145),("rubbed",-.032,.057,.169)):
                beam(mat,shore(a,z+h),shore(b,z+h),d,r)
        if not garden:
            for j in range(2):
                t = (t0,t0*.5+t1*.5)[j]
                p = oval(13.15,10.24,6.62,t)
                q = shore(t,7.96)
                rod("iron",p,q,.218,8,.164)
                rod("bronze",p.lerp(q,.84),q,.241,8,.215)
                rod("wood",oval(13.25,10.42,7.62,t),q,.156,8)
    if not garden:
        # Splayed boards between the old copper keel and the extended overhang.
        for i in range(80):
            a,b = tau*i/80,tau*(i+1)/80
            grid("walnut" if i%3 else "wood",[
                [oval(13.5,10.61,7.31,t).lerp(shore(t,8.18,.25),v) for t in (a,b)]
                for v in (0,.5,1)],False,True)


def climb(origin, end, n, width, timber=True):
    """Open stringer stair, ascending strictly along one horizontal axis."""
    p,q = Vector(origin),Vector(end)
    forward = Vector((q.x-p.x,q.y-p.y,0))
    run = forward.length/n
    forward.normalize()
    side = Vector((-forward.y,forward.x,0))
    rise = (q.z-p.z)/n
    angle = atan2(forward.y,forward.x)
    for i in range(n):
        c = p.lerp(q,(i+.5)/n)
        c.z += rise*.5
        box("walnut" if timber else "rock",c-Vector((0,0,rise*.5+.023)),
            (run+.006,width,rise-.005),angle)
        box("plank" if timber else "stone",c-Vector((0,0,.023)),
            (run+.037,width+.042,.046),angle)
        beam("brass",c-forward*(run*.5+.008)-side*(width*.48),
             c-forward*(run*.5+.008)+side*(width*.48),.019,.012)
    for sign in (-1,1):
        a,b = [v+side*(width/2-.058)*sign for v in (p,q)]
        rod("wine",a-Vector((0,0,.045)),b-Vector((0,0,.045)),.112,8)
        for h,r in ((.34,.033),(.87,.059),(.941,.017)):
            dz = Vector((0,0,h))
            rod("brass" if h>.9 else "wood",a+dz,b+dz,r,10)
        for i in range(n+1):
            c = a.lerp(b,i/n)
            rod("red" if i%4==0 else "walnut",c,c+Vector((0,0,.89)),.054 if i%4==0 else .026,8)
            if i%4==0:
                ball("brass",c+Vector((0,0,.942)),.073,8,5)


def stairs():
    for left,right in SLOTS:
        group(("东" if left>0 else "西")+"梯 · 通往水园")
        center = (left+right)*.5
        climb((center,BOTTOM,CABIN),(center,LANDING,GARDEN),22,1.38)
        for x in (left,right):
            rail((x,BOTTOM,GARDEN),(x,LANDING,GARDEN),6,.97)
            beam("wood",(x,BOTTOM,12.16),(x,LANDING,12.16),.126,.30)
        rail((left,BOTTOM,GARDEN),(right,BOTTOM,GARDEN),2,.97)
        # Leave the cross-hall open under the tall end of the flight.
        for x in (left+.13,right-.13):
            column((x,LANDING-.13,CABIN),3.51,.092)
            rod("wood",(x,LANDING-.13,10.57),(x,1.54,11.35),.068,8)


def arcade():
    group("环船长廊 · 雁翅与半拱")
    for j in range(BAYS):
        a,b = j*tau/BAYS,(j+1)*tau/BAYS
        p,q = shore(a,CABIN,1.02),shore(b,CABIN,1.02)
        span = (p-q).length
        bay = j in ORIELS or j+1 in ORIELS
        if not bay:
            rail(shore(a,CABIN,.22),shore(b,CABIN,.22),2,.952)
        # A doubled arch frames the through-view from the day rooms.
        if j not in (*ORIELS,30):
            column(p,3.58,.126)
        for h,d,w,m in ((3.33,.195,.21,"red"),(3.48,.11,.25,"jade"),(3.583,.068,.296,"brass")):
            up = Vector((0,0,h))
            beam(m,p+up,q+up,w,d)
        for k,start,finish in ((j,p,q),(j+1,q,p)):
            if k in (*ORIELS,30):
                continue
            span_end = .91 if (2*j+1-k) in (*ORIELS,30) else .44
            path = [start.lerp(finish,span_end*(1-cos(t)))+
                    Vector((0,0,2.33+.91*sin(t))) for t in (k*pi/24 for k in range(13))]
            tube("wood",path,.085,8)
            for i in range(2,12,2):
                v = path[i]
                rod("red",v,(v.x,v.y,11.729),.037,6)
        beam("wine",p+Vector((0,0,3.142)),shore(a,11.54,.255),.204,.157)
        if (j%3 == 1 or j in (29,31)) and not bay:
            lantern(*shore(a,11.54,.341),.853,"wax")
        if j%10 in (2,3,7,8) and not bay:
            # A continuous sill and flanking lattice leave the middle open to the view.
            for u in (.14,.86):
                c = p.lerp(q,u)
                for k in range(-2,3):
                    t = c+(q-p).normalized()*(k*.064)
                    rod("wood",t,t+Vector((0,0,3.29)),.021,6)
            for h in (.72,.913,2.88):
                up = Vector((0,0,h))
                beam("wine",p+up,q+up,.121,.102)
        # Low raking rafter tails and a slate drip course outside the deck.
        def tip(t,u):
            return shore(t,11.94-.59*u+.25*u*u,.23-1.16*u)
        grid("blue",[[tip(a+(b-a)*k/16,u) for k in range(17)]
                     for u in (0,.25,.5,.75,1)],True,True)
        for k in range(round(span/.179)):
            t = a+(b-a)*k/round(span/.179)
            tube("tile",[tip(t,v) for v in (0,.25,.5,.75,1)],.048,7)
            rod("wood",tip(t,0)-Vector((0,0,.141)),tip(t,.97)-Vector((0,0,.114)),.044,7)
        path = [tip(a+(b-a)*k/6,1) for k in range(7)]
        tube("wine",[v-Vector((0,0,.098)) for v in path],.086,7)
        tube("brass",path,.028,6)


def moon_seats():
    """Open a pair of balustrade spans for each walk-in bay."""
    for k in ORIELS:
        group("揽月 · 舷外美人靠 " + str(k))
        a = k*tau/BAYS
        p = shore(a,CABIN)
        edge = shore(a+tau/BAYS,CABIN,.22)-shore(a-tau/BAYS,CABIN,.22)
        angle,w = atan2(edge.y,edge.x),edge.length*.5
        at = facade(p.x,p.y,angle)
        v = 2.43
        plan = [(-w,-.74),(-w,1.38),(-1.44,v),(1.44,v),(w,1.38),(w,-.74)]
        for z,m,d,scale in ((8.428,"plank",.211,1),(8.234,"brass",.068,1.022),
                            (8.173,"wine",.232,.985),(7.947,"bronze",.112,.964)):
            panel(m,[at(x*scale,y*scale,z) for x,y in plan],d)
        for j,((x,y),(r,t)) in enumerate(zip(plan,plan[1:])):
            if j!=2:
                rail(at(x,y,8.427),at(r,t,8.427),2,.917)
            if j:
                column(at(x,y,8.428),2.66,.093)
                rod("wood",at(x*.8,-.89,6.92),at(x,y,7.98),.159,8,.103)
                rod("gold",at(x*.8,-.89,6.92),at(x*.83,-.68,7.067),.166,8)
            beam("jade",at(x,y,11.035),at(r,t,11.035),.172,.182)
        for h,r,d,m in ((8.632,2.81,.424,"walnut"),(8.869,2.86,.074,"wood"),
                        (8.956,2.6,.098,"indigo")):
            box(m,at(0,v-.324,h),(r,.59,d),angle)
        for s in (-1,1):
            ball("leather",at(s*.932,v-.34,9.093),(.312,.244,.117),12,7,angle)
            lantern(*at(s*1.51,1.58,11.11),.78,"wax")
            # Vertical lattice terminates at the opening rather than crossing it.
            for i in range(13):
                t = 1.365-i*.093
                dz = sqrt(max(0,1.12**2-t*t))
                for z,h in ((8.48,9.84-dz),(9.84+dz,11.054)):
                    rod("wood",at(t*s,v,z),at(t*s,v,h),.023,7)
        for m,r,t in (("wine",1.164,.078),("brass",1.09,.023)):
            torus(m,at(0,v,9.84),(-sin(angle),cos(angle),0),r,t,64,8)
        for z in (9.21,9.52):
            beam("red",at(-1.47,v,z),at(1.47,v,z),.078,.081)
        for i in range(-6,7):
            rod("wood",at(.206*i,v,8.88),at(.206*i,v,9.54),.021,7)
        # A hipped canopy folds over the corners and tucks under the main drip course.
        def canopy(x,y,t):
            return at(x*(1.096-.39*t),y*(1.116-.62*t),11.17+.314*t+.196*t*t
                      +.076*(abs(x)/w)**3*(1-t))
        for (x,y),(r,h) in zip(plan,plan[1:]):
            n = round(6*sqrt((x-r)**2+(y-h)**2))
            paths = [[canopy(x+(r-x)*u/n,y+(h-y)*u/n,i/6) for u in range(n+1)] for i in range(7)]
            grid("tile",paths,True,True)
            tube("red",[q-Vector((0,0,.059)) for q in paths[0]],.069,7)
            for j in range(n):
                tube("roll",[row[j] for row in paths],.046,7)
        panel("blue",[canopy(x,y,1) for x,y in plan],.108)


def salons():
    # Four sets of partitions around a cross passage. v increases towards the open gallery.
    for i,(title,w,back,front) in enumerate((("南茶",4.75,1.1,7),("东图",3.60,8.18,12.04),
                                            ("北琴",4.75,1.1,7),("西酿",3.60,8.18,12.04))):
        group(title+" · 通廊与支摘窗")
        a = i*pi/2
        at = facade(0,0,a)
        d,mid = front-back,(back+front)*.5
        for side in (-1,1):
            u = side*(w+1)*.5
            box("ivory",at(u,back,10.206),(w-1,.12,3.61),a)
            box("ivory",at(w*side,mid,10.206),(.12,d,3.61),a)
            for z,h,m,t in ((8.78,.76,"plank",.147),(9.20,.093,"walnut",.166),
                            (8.49,.168,"jade",.179),(11.44,.29,"wood",.147),
                            (11.58,.052,"brass",.158)):
                box(m,at(w*side,mid,z),(t,d,h),a)
                box(m,at(u,back,z),(w-1,t,h),a)
            for v in (back,mid,front):
                column(at(w*side,v,CABIN),3.57,.103)
            column(at(side,back,CABIN),3.40,.09)
            for r,m in ((.61,"walnut"),(.56,"gold")):
                tube(m,[at(side*(.32+r*sin(k*pi/24)),back,10.35+r*cos(k*pi/24))
                        for k in range(13)],.043 if m=="walnut" else .017,7)
            # A propped-up panel with a narrow fixed pier, above an open window.
            u = side*(w-.64)
            box("walnut",at(u,front,8.78),(1.12,.111,.76),a)
            box("jade",at(u,front,9.17),(1.24,.256,.096),a)
            for j in range(3):
                box("plank",at(u+side*(j-1)*.343,front,8.795),(.312,.151,.52),a)
            column(at(side*(w-1.25),front,CABIN),3.31,.071)
            for k in range(-6,7):
                m = "wine" if k in (-6,6) else "wood"
                x = u+k*.086
                rod(m,at(x,front,11.35),at(x,front+.86,10.72),.032 if abs(k)==6 else .014,7)
            for t in (0,.182,.84,1):
                v,h = front+.86*t,11.35-.63*t
                beam("red",at(u-.55,v,h),at(u+.55,v,h),.068,.054)
            for k in (-1,1):
                rod("brass",at(u+k*.504,front,9.97),at(u+k*.504,front+.86,10.72),.021,8)
            lantern(*at(side*(w-1.62),front+.056,11.53),.81,"wax")
        box("walnut",at(0,back,11.42),(2.15,.187,.92),a)
        box("jade",at(0,back,11.17),(1.95,.208,.28),a)
        for v in (back,mid,front):
            box("wood",at(0,v,11.827),(2*w+.3,.238,.365),a)
            box("gold",at(0,v,11.662),(2*w+.139,.25,.031),a)
        for k in range(-7,8):
            box("walnut",at(k*w/7,mid,11.974),(.094,d,.184),a)
        box("wine",at(0,front,11.52),(2*w,.192,.24),a)
        for k in range(-12,13):
            t = (w-.24)/12
            for side in (-1,1):
                p = at(k*t,front,11.406)
                rod("plank",p,at(k*t+side*t*.5,front,11.21),.025,6)
        box("red",at(0,front,11.206),(2*w,.126,.085),a)


def vintages():
    group("西舱 · 酒瓮与封泥")
    rng = random.Random(403)
    for side in (-1,1):
        for j in range(3):
            x = -8.81-1.19*j
            for k in range(2):
                y = side*(1.61+k*1.229)
                s = rng.uniform(.79,1.1)
                c = (x,y,CABIN)
                lathe("jade" if (j+k)%2 else "leather",c,
                      [(r*s,h*s) for r,h in ((.265,0),(.29,.14),(.447,.51),(.46,.77),
                       (.415,.88),(.244,1.013),(.229,1.14),(.256,1.165),(.252,1.19),(0,1.19))],24)
                for z,r in ((.26,.353),(.79,.464),(.84,.449)):
                    torus("scroll",(x,y,CABIN+z*s),(0,0,1),r*s,.013,24,5)
                grid("cinnabar", [[(x+s*r*cos(t),y+s*r*sin(t),CABIN+s*(h+b*sin(6*t+j)))
                      for t in (tau*a/32 for a in range(33))]
                      for r,h,b in ((.302,1.003,.038),(.247,1.086,0),(.28,1.203,.007),(.007,1.21,0))])
                torus("gold",(x,y,CABIN+1.082*s),(0,0,1),.254*s,.018,24,6)


def salon():
    group("南舱 · 曲背圈椅与晚茶")
    rng = random.Random(286)
    up = (0, 0, 1)

    def chair(x, y, a, z):
        def p(u, v, h):
            return x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a), z+h

        for i in (-1, 1):
            for j in (-1, 1):
                foot = p(.28*i,.24*j,0)
                rod("walnut",foot,p(.257*i,.213*j,.45),.024,10,.03)
                rod("brass",foot,p(.278*i,.238*j,.036),.025)
            rod("wood",p(.27*i,-.23,.19),p(.27*i,.23,.19),.019)
            rod("walnut",p(-.27,.23*i,.14),p(.27,.23*i,.14),.018)
            tube("walnut",[p(i*u,v,h) for u,v,h in
                           ((.256,.21,.4),(.25,.222,.69),(.229,.18,.901))],.022)
            rod("walnut",p(.25*i,-.21,.445),p(.273*i,-.167,.787),.021)
        for h,w,d,b,m in ((.409,.577,.48,.05,"walnut"),(.44,.626,.545,.02,"wood"),
                          (.456,.585,.512,.016,"walnut"),(.486,.452,.377,.05,"leather")):
            box(m,p(0,0,h),(w,d,b),a)
        tube("wood",[p(.317*sin(t),.295*cos(t)-.016,.855+.095*cos(t)+.039*min(0,cos(t)))
                     for t in ((i-20)*.117 for i in range(41))],.028,12)
        for i in (-1,1):
            ball("walnut",p(.228*i,-.222,.762),.034)
            tube("wood",[p(.079*i,v,h) for v,h in
                         ((.075,.456),(.137,.571),(.152,.696),(.218,.88),(.27,.95))],.014)
        grid("walnut",[[p(u,v,h) for u in (-.075,.075)] for v,h in
                        ((.075,.456),(.137,.571),(.152,.696),(.218,.88),(.27,.95))])
        torus("brass",p(0,.173,.791),(sin(a),-cos(a),.35),.047,.004,20,6)

    def table(x,y,z,w,d):
        for i in (-1,1):
            for j in (-1,1):
                u,v = x+i*(w/2-.081),y+j*(d/2-.081)
                box("walnut",(u,v,z+.366),(.072,.072,.716))
                box("wood",(u,v,z+.043),(.083,.083,.086))
                box("brass",(u,v,z+.087),(.082,.082,.008))
                for a,b in ((-i,0),(0,-j)):
                    tube("wood",[(u+a*k,v+b*k,z+h) for k,h in
                                 ((0,.464),(.058,.474),(.078,.557),(.156,.588),(.197,.65))],.016)
            box("wood",(x,y+i*(d/2-.082),z+.658),(w-.15,.058,.098))
            box("walnut",(x+i*(w/2-.082),y,z+.658),(.058,d-.15,.098))
            box("walnut",(x+i*(w/2-.082),y,z+.215),(.036,d-.16,.037))
        for h,delta,b,m in ((.713,.067,.032,"walnut"),(.735,.012,.013,"brass"),(.757,.0,.032,"wood")):
            box(m,(x,y,z+h),(w-delta,d-delta,b))
        return z+.773

    box("indigo",(-2.76,-4.995,8.408),(3.36,3.12,.016))
    for i in (-1,1):
        for d,m,r in ((0,"linen",.016),(.08,"leather",.078),(.17,"scroll",.012)):
            box(m,(-2.76+i*(1.64-d),-4.995,8.417),(r,3.04-2*d,.002))
            box(m,(-2.76,-4.995+i*(1.52-d),8.417),(3.28-2*d,r,.002))
        chair(-2.76+i*1.14,-4.785,-i*1.22,8.416)
        for k in range(17):
            box("linen",(-2.76+.16*(k-8),-4.995+i*1.245,8.418),(.05,.05,.003),pi/4)
    h = table(-2.76,-5.082,8.416,1.36,.855)
    box("linen",(-2.76,-5.082,h+.003),(.445,.866,.006))
    box("walnut",(-2.76,-5.082,h+.023),(.625,.405,.036))
    for i in range(15):
        box("wood",(-3.04+.04*i,-5.082,h+.046),(.031,.377,.01))
    for i in (-1,1):
        x = -2.76+i*.442
        lathe("porcelain",(x,-5.142,h),[(0,0),(.042,0),(.082,.014),(.079,.019),(0,.01)])
        lathe("porcelain",(x,-5.142,h+.01),[(0,0),(.027,0),(.028,.008),(.043,.022),
              (.054,.064),(.05,.065),(.045,.05),(0,.05)])
        rod("bronze",(x,-5.142,h+.059),(x,-5.142,h+.063),.046,24)
    x,y,z = -2.76,-5.082,h+.051
    lathe("red",(x,y,z),[(0,0),(.071,0),(.101,.047),(.102,.093),(.081,.127),(.055,.13),
                         (.056,.14),(.069,.146),(.054,.155),(.014,.163),(.021,.177),(0,.187)])
    tube("red",[(x+a,y,z+b) for a,b in ((.071,.037),(.126,.057),(.15,.126),(.193,.142))],
         [.034,.029,.016,.018],14)
    tube("red",[(x-.078-.087*sin(pi*j/16),y,z+.081+.049*cos(pi*j/16)) for j in range(17)],.013,10)

    group("南舱 · 四折山屏与辛夷瓶")
    for j in range(4):
        a = (-1)**j*.317
        x = -2.76+(j-1.5)*.76*cos(a)
        for u in (-.36,.36):
            box("walnut",(x+u*cos(a),-2.58+u*sin(a),9.52),(.04,.057,2.24),a)
        for h in (8.55,8.955,10.605):
            box("wood",(x,-2.58,h),(.71,.065,.067),a)
        box("walnut",(x,-2.58,8.755),(.698,.03,.38),a)
        box("linen",(x,-2.58,9.78),(.687,.022,1.59),a)
        # One continuous folded landscape in three shallow relief planes.
        for k,m in enumerate(("sand","aqua","jade")):
            rows = [[],[]]
            for i in range(25):
                u = (i/24-.5)*.684
                t = j+i/24
                f = .015+.004*k
                peak = 9.91-.316*k+.136*cos(4*t+2*k)+.1*sin(7*t+k)+rng.uniform(-.041,.041)
                for row,height in zip(rows,(8.981,peak)):
                    row.append((x+u*cos(a)+f*sin(a),-2.58+u*sin(a)-f*cos(a),height))
            grid(m,rows)
    x,y = -4.071,-3.145
    h = table(x,y,8.4,.575,.537)
    lathe("porcelain",(x,y,h),[(0,0),(.098,0),(.116,.065),(.168,.245),(.151,.329),
          (.078,.412),(.062,.48),(.069,.548),(.091,.569),(.084,.578),(.054,.545),(.048,.431),(0,.364)])
    for k in range(4):
        branch = []
        for j in range(8):
            t = j/7
            p = (x+.56*t*t*(k-1.2)/2+.05*t*sin(j),y-.221*t*t*(k%3),h+.436+t*(.659+.217*(k%3)))
            branch.append(p)
            if j >= 4:
                q = (p[0]+.135*(-1)**(j+k),p[1]-.061,p[2]+.133)
                rod("bark",p,q,.007,7,.003)
                for i in range(6):
                    a = i*tau/6
                    ball("blush" if i%2 else "pink",(q[0]+.024*cos(a),q[1]+.024*sin(a),q[2]+.025),
                         (.026,.016,.036+.009*(i%2)),8,5,a)
                ball("leaf",(q[0]-.034,q[1],q[2]-.041),(.069,.024,.013),8,5,.43)
        tube("bark",branch,[.018-.002*i for i in range(8)])

    group("南舱 · 博古架与摊开的画卷")
    def volumes(x,y,z,n):
        for i in range(n):
            u = x+rng.uniform(-.018,.018)
            v = y+rng.uniform(-.015,.015)
            box("scroll",(u,v,z+.018),(.351,.241,.032))
            for b in (.002,.036):
                box("indigo" if i%3 else "jade",(u,v,z+b),(.36,.25,.004))
            for s in (-1,1):
                box("leather",(u+s*.114,v,z+.019),(.012,.255,.038))
            z += .038

    for i in range(4):
        box("walnut",(1.227+i,-2.62,9.58),(.073,.553,2.36))
    for i in range(3):
        x = 1.727+i
        box("wood",(x,-2.38,9.58),(.99,.05,2.26))
        for s in (-1,1):
            box("wood",(x+s*.231,-2.84,8.742),(.452,.052,.517))
            box("walnut",(x+s*.231,-2.87,8.742),(.37,.024,.439))
            torus("gold",(x+s*.079,-2.907,8.78),(0,1,0),.037,.008,16,6)
            ball("brass",(x+s*.079,-2.89,8.814),.022)
        for j in range(3):
            z = 9.055+j*.547
            volumes(x-.218,-2.651,z,3+(i+j*2)%6)
            if (i+j)%2:
                volumes(x+.214,-2.691,z,7-i)
            else:
                lathe("porcelain" if i!=1 else "bronze",(x+.213,-2.655,z),[(0,0),(.07,0),
                      (.111,.124),(.097,.189),(.052,.237),(.048,.299),(.071,.32),(.061,.324),(.04,.29)])
    for z in (8.45,9.03,9.577,10.124,10.671,10.76):
        box("wood",(2.727,-2.62,z),(3.164,.592,.05))
        box("walnut",(2.727,-2.916,z),(3.195,.032,.033))
    chair(2.818,-4.338,.166,8.4)
    h = table(2.76,-5.303,8.4,2.395,.981)
    volumes(1.941,-5.174,h,4)
    box("scroll",(2.77,-5.39,h+.004),(.917,.468,.008))
    for s in (-1,1):
        for m,d,r in (("walnut",.287,.017),("scroll",.235,.034)):
            rod(m,(2.77+s*.469,-5.39-d,h+.033),(2.77+s*.469,-5.39+d,h+.033),r,20)
    box("silk",(3.119,-5.232,h+.009),(.039,.038,.002))
    lathe("walnut",(3.573,-5.13,h),[(0,0),(.081,0),(.086,.181),(.076,.181),(.069,.029),(0,.026)])
    for i in range(9):
        a = tau*i/9
        b = Vector((3.573+.114*cos(a),-5.13+.114*sin(a),h+rng.uniform(.287,.41)))
        rod("wood",(3.573,-5.13,h+.03),b,.008)
        rod("ink",b,b+Vector((.021*cos(a),.021*sin(a),.058)),.011,9,.001)
    ball("ink",(3.538,-5.563,h+.021),(.131,.086,.027),20)


def cabin():
    group("北舱 · 结绶罗帐与拔步榻")

    # Wooden rails sit proud of a recessed apron. The stool and footboard echo it.
    def frame(x,y,w,d,h):
        z = 8.4+h
        for sign in (-1,1):
            for side in (-1,1):
                a,b = x+sign*(w/2-.078),y+side*(d/2-.074)
                box("walnut",(a,b,z-h/2),(.066,.066,h))
                box("brass",(a,b,8.423),(.069,.069,.04))
                box("wood",(a,b,z-.14),(.081,.081,.045))
            box("wine",(x,y+sign*(d/2-.078),z-.091),(w-.16,.046,.082))
            box("wine",(x+sign*(w/2-.078),y,z-.091),(.046,d-.16,.082))
            box("wood",(x,y+sign*(d/2-.056),z-.123),(w-.18,.022,.017))
        box("walnut",(x,y,z-.035),(w,d,.07))
        box("wood",(x,y,z-.052),(w+.014,d+.014,.014))

    x,y = 3.02,3.36
    frame(x,y,2.68,1.92,.55)
    frame(x,4.58,1.3,.38,.19)
    for s in (-1,1):
        a = x+1.245*s
        for b in (2.51,4.21):
            rod("wood",(a,b,8.94),(a,b,11.08),.046,16)
            for z in (9.29,10.73,11):
                rod("brass",(a,b,z),(a,b,z+.036),.049,16)
        box("wine",(a,y,9.14),(.05,1.7,.33))
        box("wood",(a,y,9.325),(.082,1.76,.051))
        box("walnut",(a,y,10.96),(.078,1.74,.17))
        for k in range(5):
            b = y+.31*(k-2)
            box("wood",(a,b,9.14),(.065,.27,.246))
            box("red",(a,b,9.14),(.069,.22,.205))
    box("wine",(x,2.49,9.2),(2.49,.08,.48))
    box("wood",(x,y,11.067),(2.69,1.91,.06))
    box("brass",(x,y,11.04),(2.7,1.92,.009))
    for b in (2.51,4.21):
        for z in (10.78,11):
            box("wine",(x,b,z),(2.57,.075,.067))
        for k in range(-6,7):
            a = x+.183*k
            for s in (-1,1):
                rod("wood",(a,b,10.8),(a+s*.09,b,10.89),.012,6)
                rod("wood",(a,b,10.98),(a+s*.09,b,10.89),.012,6)
            ball("gold",(a+.091,b,10.89),.019,8,5)
    # Pleated silk. The inner selvage billows out again below the cord.
    grid("indigo",[[(x+1.21*(j/40-1),2.574+.025*sin(j*1.7),z)
                    for j in range(81)] for z in (9.34,10.99)])
    for s in (-1,1):
        def fold(u,t):
            width = .105+.46*(abs(t-.37)*1.58)**1.4
            return (x+s*(1.255-u*width),4.288+(.024+.047*abs(t-.37))*sin(26*u+1.5*t),
                    8.94+2.073*t+.02*cos(26*u)*(1-t))
        rows = [[fold(j/36,k/24) for j in range(37)] for k in range(25)]
        grid("linen",rows,flip=s<0)
        tube("rose",[row[-1] for row in rows],.012)
        for t in (.353,.378):
            tube("gold",[(a,b+.011,z) for a,b,z in (fold(i/20,t) for i in range(21))],.012)
        a,b,z = fold(1,.365)
        tube("gold",[(a,b,z),(a-s*.048,b+.046,z-.058),(a-s*.05,b+.06,z-.13)],.007)
        ball("gem",(a-s*.05,b+.06,z-.14),.026)
        rod("silk",(a-s*.05,b+.06,z-.16),(a-s*.05,b+.06,z-.31),.014,10,.037)

    box("linen",(x,y,9.017),(2.36,1.58,.132))
    def quilt(u,v):
        return (x+.245+.91*u,y+.83*v,9.087+.108*(1-v**8)*(1-u**12)
                -.135*max(v,0)**24+.012*sin(17*u+v*3)*cos(8*v-u))
    rows = [[quilt(j/24-1,k/32-1) for j in range(49)] for k in range(65)]
    grid("rose",rows)
    for j in (0,-1):
        hem = [r[j] for r in rows]
        grid("rose",[hem,[(a,b,9.062) for a,b,z in hem]],flip=j==0)
    tube("leather",rows[-1],.012)
    for k in (3,5,55,56,60):
        tube("paper",rows[k],.006,6)
    for i in range(7):
        for j in range(4):
            u,v = -.8+i*.26,-.61+j*.35
            tube("blush",[quilt(u+.081*cos(t*pi/2),v+.131*sin(t*pi/2))
                          for t in range(4)],.0045,5,True)
    rod("indigo",(2.105,2.93,9.206),(2.105,3.79,9.206),.128,32)
    for b in (2.945,3.73):
        rod("leather",(2.105,b,9.206),(2.105,b+.036,9.206),.13,32)
    torus("gold",(2.105,3.793,9.206),(0,1,0),.093,.005)

    group("北舱 · 衣箱与月影折屏")
    for h,w,height,key in ((.08,.564,.08,"walnut"),(.385,.54,.305,"leather"),
                           (.504,.56,.119,"wine"),(.536,.58,.032,"wood")):
        box(key,(4.22,5.73,8.4+h-height/2),(w,1.17,height))
    for b in (5.245,6.215):
        box("brass",(4.22,b,8.686),(.585,.042,.507))
    rod("gold",(3.92,5.73,8.755),(3.961,5.73,8.755),.078,20)
    torus("brass",(3.914,5.73,8.72),(1,0,0),.053,.008,18)
    for k,key in enumerate(("indigo","linen","aqua")):
        box(key,(4.215,5.9,8.963+.054*k),(.44,.55-.04*k,.054),.047*k)

    # Lacquer-framed folding screen with a moon and a single spreading plum branch.
    for k in range(-2,3):
        a,b = -2.86+.553*k,2.61
        angle = .32 if k%2 else -.32
        box("walnut",(a,b,9.545),(.582,.058,2.15),angle)
        for z,h,key in ((9.04,.28,"wood"),(9.972,1.452,"linen"),(9.214,.03,"brass")):
            box(key,(a,b,z),(.493,.067,h),angle)
        for s in (-1,1):
            box("wood",(a+s*.254*cos(angle),b+s*.254*sin(angle),9.53),(.039,.085,2.26),angle)
        if k==1:
            rod("gold",(a,b,10.36),(a-.014,b+.044,10.36),.181,36)
        def panel(u,z):
            return (a+u*cos(angle)-.047*sin(angle),b+u*sin(angle)+.047*cos(angle),z)
        base = 9.65+.118*k
        tube("bark",[panel(-.244,base-.059),panel(-.04,base+.02),
                     panel(.146,base-.012),panel(.244,base+.059)],.017-.004*k,7)
        for s in (-1,1):
            p = [panel(-.04,base+.02),panel(.15*s,base+.23),
                 panel(.09*s,base+.28),panel(.18*s,base+.42-.06*s)]
            tube("bark",p,[.011,.009,.006,.002],6)
            for i,pt in enumerate(p[1:]):
                ball("pink" if i else "rose",pt,.031-i*.004,8,5)
                ball("blush",(pt[0]+.031,pt[1],pt[2]-.02),.016,8,5)

    group("北舱 · 临风七弦")
    frame(-2.89,5.88,2.48,.742,.764)
    frame(-2.81,5.038,.65,.43,.432)
    box("indigo",(-2.81,5.038,8.861),(.59,.4,.058))
    for a in (-3.42,-2.37):
        box("leather",(a,5.86,9.176),(.098,.174,.024))
    # Tail, waists and shoulders of the zither, with thin raised strings and thirteen studs.
    radii = [(-.65,.081),(-.598,.083),(-.55,.072),(-.48,.076),(-.424,.093),
             (-.32,.095),(-.268,.084),(-.205,.082),(-.13,.099),(.29,.119),
             (.355,.131),(.405,.132),(.46,.122),(.485,.097),(.626,.103)]
    mesh("ink",[(a-2.91,5.86+r*cos(tau*j/24),9.234+.05*sin(tau*j/24))
                for a,r in radii for j in range(24)],
         [*strips(24,len(radii)),tuple(reversed(range(24))),tuple(range(24*(len(radii)-1),24*len(radii)))],True)
    for a in (-3.513,-2.368):
        box("wood",(a,5.86,9.285),(.014,.133,.032))
    for j in range(-3,4):
        rod("ivory",(-3.518,5.86+j*.009,9.302),(-2.362,5.86+j*.017,9.302),.0015,5)
    for frac in (1/8,1/6,1/5,1/4,1/3,2/5,1/2,3/5,2/3,3/4,4/5,5/6,7/8):
        a = -3.513+frac*1.145
        ball("ivory",(a,5.923,9.274 if frac>.44 else 9.266),.007,8,5)
    lathe("porcelain",(-3.877,6.022,9.164),
          [(0,0),(.079,0),(.065,.04),(.107,.114),(.096,.164),(.049,.233),
           (.045,.31),(.059,.327),(.044,.327),(.037,.28),(0,.205)],24)
    for k in range(3):
        box("indigo",(-1.986,5.916,9.18+k*.032),(.307,.406,.032),k*.078)
        box("scroll",(-1.985,5.916,9.18+k*.032),(.308,.408,.022),k*.078)
    box("scroll",(-2.075,6.017,9.261),(.046,.151,.002),.156)


def chart():
    group("东舱 · 行山绘水案")
    rng = random.Random(782)

    def stand(x,y,w,d):
        box("walnut",(x,y,9.14),(w,d,.08))
        box("brass",(x,y,9.115),(w+.004,d+.004,.009))
        for a in (-1,1):
            xx, yy = x+a*(w/2-.1), y+a*(d/2-.1)
            box("wood",(xx,y,9.035),(.05,d-.21,.13))
            box("wood",(x,yy,9.035),(w-.21,.05,.13))
            box("walnut",(x,yy,8.56),(w-.2,.04,.06))
            for b in (-1,1):
                cx = x+b*(w/2-.1)
                box("walnut",(cx,yy,8.75),(.082,.082,.7))
                box("brass",(cx,yy,8.436),(.088,.088,.072))
                tube("wood",[(cx-b*t*t*.26,yy,8.76+.23*(2*t-t*t))
                             for t in [j/10 for j in range(11)]],.022)

    stand(10.22,-2.21,1.26,2.32)
    box("indigo",(10.22,-2.21,9.187),(1.12,2.18,.014))
    box("scroll",(10.22,-2.21,9.197),(.94,1.78,.006))
    for x in (9.78,10.66):
        box("brass",(x,-2.21,9.201),(.009,1.7,.002))
    for y in (-3.1,-1.32):
        rod("wood",(9.66,y,9.247),(10.78,y,9.247),.026,16)
        rod("scroll",(9.75,y,9.247),(10.69,y,9.247),.053,32)
        for x in (9.71,10.73):
            torus("gold",(x,y,9.247),(1,0,0),.026,.006,16)

    # 叠色小山片绕开中线河湾
    def bend(t):
        return 10.22+.104*sin(7*t+.4)+.032*sin(15*t)

    for s in (-1,1):
        for j in range(6):
            t = (j-2.5)*.252
            x = bend(t)+s*.212
            h = rng.uniform(.072,.245)
            for k,mat in enumerate(("jade","gem","aqua","porcelain","ivory")):
                profile = []
                for i in range(28):
                    u = tau*i/28
                    f = (1-k*.18)*(1+.14*sin(5*u+j)+.095*cos(3*u+k*.21))
                    profile.append((x+.098*f*cos(u)+.005*k,t-2.21+.123*f*sin(u)))
                z = 9.2+k*h/5
                points = [(a,b,c) for c in (z,z+h/5) for a,b in profile]
                mesh(mat,points,[*strips(28,2),tuple(reversed(range(28))),tuple(range(28,56))])
    for dx in (-.025,0,.025):
        tube("indigo",[(bend(i*.01)+dx,i*.01-2.21,9.202) for i in range(-79,80)],
             .009 if not dx else .003,5)
    for t in (-.69,-.21,.18,.57):
        x,y = bend(t),t-2.21
        rod("brass",(x,y,9.2),(x,y,9.334),.005)
        ball("silk",(x,y,9.334),.021)
        box("silk",(x+.033,y,9.291),(.066,.006,.037))
    lathe("ink",(10.43,-3.246,9.18),[(0,0),(.08,0),(.081,.031),(.067,.037),(.058,.019),(0,.019)])
    for x in (9.97,10.04):
        rod("wood",(x,-3.28,9.196),(x+.23,-3.237,9.196),.008)
        rod("ink",(x+.23,-3.237,9.196),(x+.284,-3.227,9.196),.011,10,.001)

    group("东舱 · 星经架与藏卷")
    stand(10.31,2.27,1.29,1.58)
    x,y = 10.31,2.27
    lathe("bronze",(x,y,9.18),[(0,0),(.42,0),(.43,.046),(.36,.094),(.2,.114),
                                (.12,.23),(.16,.31),(.105,.39),(.105,.399),(0,.399)],48)
    for h,r in ((.061,.405),(.305,.154),(.413,.109)):
        torus("gold",(x,y,9.18+h),(0,0,1),r,.01)
    c = Vector((x,y,10.04))
    ball("indigo",c,.472,48,28)
    axis = Vector((.14,.441,.886)).normalized()
    u,v = basis(axis)
    for j in range(6):
        t = j*pi/6
        torus("brass",c,u*cos(t)+v*sin(t),.472,.004,64,5)
    for j in range(-3,4):
        t = j*pi/8
        torus("gold",c+axis*(.472*sin(t)),axis,.472*cos(t),.005,64,5)
    for j in range(145):
        d = Vector((rng.gauss(0,1),rng.gauss(0,1),rng.gauss(0,1))).normalized()
        ball("pearl",c+d*.472,rng.uniform(.005,.015),7,4)
    torus("brass",c,(1,0,0),.663,.03,80)
    torus("gold",c,(0,0,1),.601,.016,80)
    torus("bronze",c,axis,.528,.018,80)
    for s in (-1,1):
        rod("gold",c+axis*(s*.47),c+axis*(s*.69),.021)
        ball("gold",c+axis*(s*.688),.042)
    for j in range(72):
        d = Vector((0,cos(tau*j/72),sin(tau*j/72)))
        rod("gold",c+d*.679,c+d*(.734 if j%6==0 else .701),.009,6)

    for y in (-2.26,2.26):
        box("walnut",(8.365,y,9.612),(.041,2.12,2.424))
        for j in range(6):
            z = 8.425+.471*j
            box("wood",(8.589,y,z),(.48,2.18,.05))
            if j==5:
                break
            for k in range(5):
                yy = y-1.052+k*.526
                box("walnut",(8.59,yy,z+.2355),(.46,.04,.421))
                if k==4:
                    continue
                yy += .263
                if j<2:
                    box("wood",(8.6,yy,z+.232),(.45,.466,.386))
                    box("walnut",(8.832,yy,z+.232),(.02,.408,.32))
                    box("linen",(8.845,yy,z+.312),(.009,.158,.058))
                    torus("gold",(8.873,yy,z+.193),(1,0,0),.051,.009,20)
                    rod("brass",(8.837,yy,z+.244),(8.88,yy,z+.244),.017)
                elif (j+k)%3:
                    for i in range(6):
                        cy = yy-.145+(i%3)*.145
                        cz = z+.095+(i//3)*.14
                        r = rng.uniform(.057,.069)
                        rod(rng.choice(("scroll","linen","leather")),(8.4,cy,cz),(8.79,cy,cz),r,14)
                        rod("walnut",(8.79,cy,cz),(8.845,cy,cz),.021)
                else:
                    lathe("porcelain",(8.595,yy,z+.025),[(0,0),(.094,0),(.115,.045),(.134,.173),
                          (.119,.216),(.07,.268),(.064,.32),(.077,.344),(.054,.344),(.053,.26),(0,.055)])
                    torus("indigo",(8.595,yy,z+.345),(0,0,1),.064,.005)


def terraces():
    group("园墙 · 回纹栏")
    for k in range(BAYS):
        rail(shore(k*tau/BAYS,GARDEN,.32),shore((k+1)*tau/BAYS,GARDEN,.32),2,.972,True)
    group("东台 · 登临长阶")
    h = GARDEN+1.44
    outline = [(11.9,-2.68,h),(16.98,-2.68,h),(18.44,-1.46,h),(18.44,1.46,h),
               (16.98,2.68,h),(11.9,2.68,h)]
    for z,d,m,f in ((h-.142,1.298,"rock",.973),(h,.142,"stone",1),
                    (h-.215,.073,"brass",.993),(h-1.25,.19,"stone",1)):
        panel(m,[(15.17+(x-15.17)*f,y*f,z) for x,y,_ in outline],d)
    for p,q in zip(outline,outline[1:]):
        rail(p,q,max(2,round((Vector(q)-Vector(p)).length/1.26)),1,True)
        for k in range(4):
            c = Vector(p).lerp(Vector(q),k/4)
            column((c.x,c.y,GARDEN),1.36,.093)
    for s in (-1,1):
        rail((11.9,1.22*s,h),(11.9,2.68*s,h),2,.98,True)
    climb((9.03,0,GARDEN),(11.9,0,h),9,2.42,False)

    group("西台 · 折梯与听雨廊")
    x,y = -11.23,2.09
    # A double landing: the visitor turns left, passes the sail and comes in
    # behind the teahouse. Full-size clearances are preserved under each beam.
    low,high = 14.46,17.04
    for z,w,d,c,b in ((low,5.71,5.06,-11.99,1.37),(high,4.32,1.19,-12.68,4.505)):
        box("wood",(c,b,z-.134),(w,d,.264))
        box("plank",(c,b,z-.021),(w+.015,d+.015,.042))
        box("brass",(c,b,z-.173),(w+.029,d+.029,.034))
    for dx in (-1.788,1.788):
        for dy in (-1.49,1.49):
            column((x+dx,y+dy,GARDEN),4.40,.141)
            rod("wood",(x+dx,y+dy,13.25),(x+dx*.681,y+dy,14.21),.106)
            rod("wine",(x+dx,y+dy,15.94),(x+dx*.672,y+dy,16.67),.098)
    for j in (-14.61,-13,-10.81):
        column((j,4.46,GARDEN),4.49,.112)
    for j in (-14.63,-9.38):
        column((j,-.96,GARDEN),1.93,.114)
    box("wine",(x,y,16.678),(4.32,3.71,.206))
    box("brass",(x,y,16.731),(4.37,3.74,.044))
    climb((x,-4.62,GARDEN),(x,-1.16,low),12,1.88)
    climb((-14.13,0,low),(-14.13,3.91,high),14,1.32)
    for u,v in ((-14.82,-12.18),(-10.29,-9.2)):
        rail((u,-1.092,low),(v,-1.092,low),2,.942)
    rail((-14.786,-1.13,low),(-14.786,0,low),1)
    rail((-9.213,-1.13,low),(-9.213,3.81,low),4)
    rail((-9.213,3.81,low),(-13.41,3.81,low),4)
    rail((-14.78,5.02,high),(-10.61,5.02,high),4)
    rail((-14.78,3.91,high),(-14.78,5.02,high),1)
    rail((-10.61,3.91,high),(-10.61,5.02,high),1)
    for dx in (-2.041,2.041):
        for a,b in ((.311,3.88),) if dx<0 else ((.311,1.395),(2.785,3.88)):
            rail((x+dx,a,high),(x+dx,b,high),round(b-a),.87)
    rail((x-2.041,.32,high),(x+2.041,.32,high),4,.87)
    rail((-10.61,3.865,high),(-9.21,3.865,high),2,.87)
    # Open fretwork partition between the stair and the shady lower loggia.
    for j in range(17):
        rod("walnut",(-13.28,.69+j*.173,low),(-13.28,.69+j*.173,16.595),.031,8)
    for k in range(3):
        lantern(x+.87*k,3.045,16.559,.56)
    group("枕云桥 · 过屋面入摘星台")
    climb((-8.46,y,high),(-5.17,y,18.20),7,1.37)
    for a,b,z in ((-9.065,-8.46,high),(-5.17,-4.13,18.20)):
        box("plank",((a+b)*.5,y,z-.093),(b-a,1.42,.186))
        for side in (-1,1):
            rail((a,y+.644*side,z),(b,y+.644*side,z),1,.963)
    for side in (-1,1):
        dy = y+side*.598
        rod("wood",(-9.213,dy,15.496),(-6.61,dy,17.38),.107,9)
        rod("jade",(-9.216,dy,16.692),(-5.09,dy,18.02),.131,8)
        rod("brass",(-9.216,dy,16.584),(-5.09,dy,17.91),.035)
        for j in range(8):
            f = j/8
            u = -9.18+2.35*f
            rod("red",(u,dy,15.559+1.694*f),(u,dy,16.723+.75*f),.048,8)
        lantern(-7.28,dy,17.311,.713)


def wind_scroll():
    """A continuous landscape woven into a billowing fan. The ink and the silk
    meet edge to edge. No picture plane or image file is used on either side."""
    section("10  云岫 · 千山帆")
    group("风帆 · 曲骨与螺钿")
    foot = Vector((-16.053,.786,13.64))
    lathe("jade",foot,[(.84,-1.34),(.84,-1.15),(.64,-1.06),(.44,-.38),(.47,0),(.36,.19),(0,.24)],24)
    for h,r in ((-1.16,.85),(-1.01,.64),(-.42,.46)):
        torus("brass",foot+Vector((0,0,h)),(0,0,1),r,.053)
    def fabric(u,v):
        angle = .05+1.346*u
        radius = 1.70+(10.59-3.11*u+.67*sin(pi*u)-.18*sin(10*pi*u)**2)*v
        drift = sin(pi*u)*sin(v*2.46)
        fold = sin(10*pi*u)**2
        return foot+Vector((-radius*sin(angle), .148*radius*sin(angle)-1.77*drift-
                            (.076+.218*v)*fold+.094*sin(pi*v), radius*cos(angle)))
    for j in range(11):
        u = j/10
        r = .098 if j in (0,10) else .042
        start,end = fabric(u,0),fabric(u,1)
        rod("wood",foot,start,.077,10,r)
        tube("plank",[fabric(u,k/32) for k in range(33)],r,9)
        ray = (end-fabric(u,.95)).normalized()
        rod("brass",end-ray*.33,end+.34*ray,r*1.37,10,r*.65)
        ball("gold",end+ray*.35,r*1.18)
        for v in (.014,.923,.956):
            rod("gold",fabric(u,v-.006),fabric(u,v+.006),r*1.26,9)
    for j,side in enumerate((-1,1)):
        axis = Vector((0,side,0))
        pos = foot+axis*.239
        rod("bronze",foot,pos,.68,36)
        torus("gold",pos,axis,.6,.041,42,7)
        ball("gem",pos,(.36,.24,.36),24,13)
        for k in range(12):
            a = tau*k/12
            ball("pearl",pos+Vector((.471*sin(a),0,.471*cos(a))),.051,9,5)
    group("风帆 · 金乌与青绿群山")
    # The silk selvage, the contour of each mountain and the sun share each
    # warp line. Where the disk ends, the two sides collapse into one point.
    def bands(u):
        ridge = .034*sin(u*42)+.012*sin(u*166+.3)+.018*cos(u*85)
        lo = .144+.043*sin(11*u)+ridge*.31
        mid = .283+.067*sin(14*u+.43)+ridge*.51
        far = .473+.074*sin(17*u)+.053*cos(23*u+.24)+ridge
        peak = max(far+.012,.544+.097*sin(17*u+.79)+ridge*.77)
        h = .097*sqrt(max(0,1-((u-.329)/.091)**2))
        return [0,.045,.058,lo,mid,far,peak,.777-h,.777+h,.954,.968,1]
    paint = ("cinnabar","gold","deep","jade","aqua","reed","sail","sunset","sail","gold","cinnabar")
    warp = sorted(set([k/240 for k in range(241)]+[.238,.42]))
    for i,m in enumerate(paint):
        base = [(u,*bands(u)[i:i+2]) for u in warp]
        if m=="sunset":
            base = [b for b in base if .238<=b[0]<=.42]
        steps = 5 if i in (3,4,5,6,7,8) else 1
        rows = [[fabric(u,a+(b-a)*j/steps) for u,a,b in base] for j in range(steps+1)]
        if m=="sunset":
            for r in rows:
                r.pop()
                r.pop(0)
            for x,t in ((0,.238),(-1,.42)):
                edge = [fabric(t,.777)]+[r[x] for r in rows]
                mesh(m,edge,[(0,k,k+1) if x==0 else (0,k+1,k) for k in range(1,steps+1)],True)
        grid(m,rows)
    for v in (.0,.999):
        tube("gold",[fabric(j/180,v) for j in range(181)],.038,7)
    # Two trailing swallow-tails carry the red of the bell tower to the stern.
    for j in range(2):
        p = fabric(.0 if not j else .9,1)
        def tip(t,h):
            s = t-.11*t**3*(1-abs(h))
            return p+Vector((-3.72*s,.49*sin(4.3*t)+1.76*s,
                             -.94*t+.273*sin(8*t)+.114*h*(1+.46*sin(7*t))))
        grid("silk",[[tip(t/36,h) for t in range(37)] for h in (-1,0,1)])
        tube("gold",[tip(k/36,.92) for k in range(37)],.012,5)

    # Two sagging stays pick up the curve of the prow, with small pendant chimes.
    group("风帆 · 流苏与听风铃")
    for sign in (-1,1):
        tip = fabric(.04 if sign>0 else .3,.978)
        heel = shore(pi-sign*.484,GARDEN,.48)
        column(heel,1.36,.12)
        anchor = heel+Vector((0,0,1.35))
        ball("brass",anchor,.145)
        def stay(t):
            return anchor.lerp(tip,t)-Vector((0,0,3.71*t*(1-t)))
        tube("wood",[stay(j/48) for j in range(49)],.031,7)
        for j in range(5):
            q = stay(.203+.075*j)
            rod("gold",q,q-Vector((0,0,.33)),.013,6)
            lathe("bronze",q,[(.116,-.481),(.093,-.466),(.071,-.361),(.058,-.323),(.008,-.295)],12)
            ball("brass",q-Vector((0,0,.497)),.029)
            rod("silk",q-Vector((0,0,.51)),q-Vector((.056,0,.673+.12*sin(j))),.016,6)


def prow():
    """Two sweeping lacquered cheeks curl up to a suspended glass lamp."""
    group("引灯 · 双曲舷与卷云")
    for sign in (-1,1):
        def stem(t,w=0,h=0):
            x = 13.53+10.07*(1-(1-t)**1.48)
            y = 6.327*(1-t**1.48)+.239
            z = 7.811+1.42*t+5.62*t**3
            # Broad coloured fascia narrows near the tip. All trims follow its sweep.
            scale = .76+.49*sin(pi*t)-.29*t
            return Vector((x+scale*(.25*w*t-.46*h*t**3),
                           sign*(y+scale*(w-.14*h*t)),z+scale*h))
        profile = [(-.184,-.32),(.118,-.32),(.193,-.248),(.222,.286),
                   (.131,.382),(-.144,.382),(-.224,.26),(-.224,-.26)]
        n = 58
        path = [j/n for j in range(n+1)]
        faces = [*strips(8,n+1),tuple(reversed(range(8))),tuple(range(n*8,n*8+8))]
        mesh("jade",[stem(t,w,h) for t in path for w,h in profile],
             faces if sign>0 else [f[::-1] for f in faces])
        for w,h,r,m in ((0,.36,.127,"wine"),(.158,.344,.046,"gold"),(.195,-.254,.056,"brass"),
                        (.236,.214,.02,"gold"),(.227,-.175,.023,"rubbed")):
            tube(m,[stem(t,w,h) for t in path],r,8)
        for j in range(28):
            t = .03+j*.034
            rod("gold",stem(t,.212,.03),stem(t,.259,.03),.072,10)
            ball("gem",stem(t,.269,.03),.053,8,6)
            tube("brass",[stem(t+k*.0039,.238,h) for k,h in ((1,0),(4,.131),(8,0),(4,-.114))],.014,6,True)
        for lift in (.0,.665):
            def flourish(t):
                return stem(.607+.325*t)+Vector((-.29,sign*.17,.932+lift))*sin(pi*t)
            tube("brass" if lift else "wood",[flourish(t/32) for t in range(33)],.053 if lift else .114)
            for t in (.22,.44,.66,.88):
                c = flourish(t)
                if not lift:
                    rod("bronze",c,c+Vector((0,0,.665*sin(pi*t))),.045,7)
        for j in range(3):
            a = .599+.092*j
            q = stem(a)
            # Chased bronze braces under the cheek where it leaves the hull.
            rod("bronze",shore(sign*(.313-.079*j),8.025),q,.149,10,.072)
        tube("wood",[stem(.886+.114*t/16) for t in range(17)],.255,10)
        tube("gold",[stem(.95),Vector((23.57,sign*.18,14.76)),Vector((23.641,0,14.83))],.096)
    lathe("brass",(23.6,0,14.71),[(.38,0),(.38,.14),(.237,.265),(.167,.51),(.027,.739)],18)
    ball("pearl",(23.6,0,15.32),.167,16,8)
    rod("bronze",(23.38,-.962,13.67),(23.38,.962,13.67),.074)
    for j in range(4):
        torus("gold",(23.38,0,13.531-.16*j),(1,0,0) if j%2 else (0,1,0),.117,.029,14,6)
    lathe("wax",(23.38,0,12.41),[(.184,-.42),(.349,-.326),(.409,-.128),(.409,.17),
          (.324,.315),(.195,.393)],12)
    for j in range(12):
        a = tau*j/12
        tube("brass",[(23.38+r*cos(a),r*sin(a),12.41+h) for h,r in
                      ((-.46,.215),(-.326,.364),(-.13,.42),(.176,.42),(.324,.344),(.44,.196))],.024,6)
    for s in (-1,1):
        lathe("bronze",(23.38,0,12.41),[(r,h*s) for r,h in ((.268,.359),(.337,.449),(.14,.504),(0,.57))],16)
    for j in range(7):
        a = tau*j/7
        tube("cinnabar",[(23.38+r*cos(a)-d,r*sin(a),z) for z,r,d in
                           ((11.89,.015,0),(11.514,.057,.072),(11.106,.131,.306))],.029,6)


def keepsake():
    """On the upper landing a miniature of the entire house sits inside it."""
    group("摘星台 · 掌中城")
    a,b = 1.19,2.09
    def pos(x,y,z):
        return Vector((a+y*.039,b-x*.039,18.865+z*.039))
    box("walnut",(a,b,18.804),(1.35,2.22,.121))
    box("gold",(a,b,18.772),(1.36,2.23,.014))
    for side in (-1,1):
        for j in (-1,1):
            box("wood",(a+.547*j,b+.981*side,18.477),(.108,.108,.56))
            box("brass",(a+.547*j,b+.981*side,18.252),(.116,.116,.105))
        box("wine",(a+.542*side,b,18.48),(.057,1.97,.069))
    box("indigo",(a,b,18.862),(1.31,2.181,.012))
    for w,h in ((.635,1.067),(.612,1.042)):
        for s in (-1,1):
            box("gold",(a+s*w,b,18.868),(.007,2*h,.004))
            box("gold",(a,b+s*h,18.868),(2*w-.007,.007,.004))
    ball("bronze",pos(0,0,6.21),(.391,.55,.132),32,11)
    for j in range(6):
        t = j*pi/3+.52
        tube("gold",[pos(r*cos(t),.86*r*sin(t),h) for r,h in ((11,5.82),(16.8,5),(15.3,.9))],.033,8)
        ball("jade",pos(15.3*cos(t),13.158*sin(t),.577),(.053,.075,.03),12,6)
    for z,m in ((8.27,"gold"),(12.1,"plank")):
        panel(m,[pos(18*cos(t),11*sin(t),z) for t in (j*tau/40 for j in range(40))],.038)
    for j in range(20):
        t = tau*j/20
        rod("gold",pos(16.1*cos(t),10*sin(t),8.2),pos(16.1*cos(t),10*sin(t),11.32),.008,7)
    for x,z,w,d in ((0,12.1,5.8,4.11),(0,17.07,4.61,3.52),(0,22.04,2.48,2.07),(-11,12.1,2.61,2.18)):
        eave = z+(7.11 if x else 3.45)
        box("red",pos(x,1.33,(z+eave)*.5),(d*.057,w*.057,.039*(eave-z)))
        for side in (-1,1):
            for j in range(-2,3):
                box("paper",pos(x+w*j*.24,1.33+side*.746*d,eave-1.56),
                    (.004,.006*w,.077))
            for z0 in (eave-.459,eave-2.635):
                box("gold",pos(x,1.33+side*.742*d,z0),(.007,.058*w,.009))
        for u in (-.66,.66):
            for v in (-.66,.66):
                rod("gold",pos(x+w*u,1.33+d*v,z),pos(x+w*u,1.33+d*v,eave),.008,6)
        for j in range(4):
            corners = ((-w,-d),(w,-d),(w,d),(-w,d),(-w,-d))
            p,q = corners[j:j+2]
            def tile(t,f):
                return pos(x+(p[0]*(1-t)+q[0]*t)*(1-.673*f),
                           1.33+(p[1]*(1-t)+q[1]*t)*(1-.946*f),
                           eave+1.69*f**1.7+.63*(2*t-1)**4*(1-f))
            grid("gem",[[tile(i/12,v/4) for i in range(13)] for v in range(5)])
            tube("gold",[tile(i/12,0) for i in range(13)],.006,6)
    box("gold",pos(0,1.33,17.19),(.193,.331,.02))
    box("gold",pos(0,1.33,22.16),(.13,.181,.02))
    rod("walnut",pos(-11,1,16.79),pos(-4.14,1,18.21),.029,8)
    for side in (-1,1):
        tube("gold",[pos(13.3+10.24*(1-(1-t)**1.48),side*6.3*(1-t**1.48),8.38+6.48*t**3)
                     for t in (j/21 for j in range(22))],.012,7)
        for j in (-1,1):
            torus("gold",pos(7*j,11*side,10.31),(1,0,0),.042,.009,16,6)
    box("gold",pos(0,1.33,27.14),(.02,.128,.022))
    rod("gold",pos(0,1.33,27.15),pos(0,1.33,29.8),.009,7)
    ball("wax",pos(0,1.33,29.6),.022)
    rod("gold",pos(14,0,12.1),pos(14,0,16.7),.018,9)
    torus("gold",pos(14,0,16.7),(1,0,0),.123,.009,36,6)
    ball("wax",pos(14,0,16.7),.04)
    for j in range(9):
        def fan(u,r):
            return pos(-15-r*sin(u),0,12.4+r*cos(u))
        p,q = .045+j*.159,.204+j*.159
        grid("sail",[[fan(u,r) for u in (p,q)] for r in (1.32,10.4)])
        rod("brass",fan(p,0),fan(p,10.69),.006,6)
        rod("cinnabar",fan(p,10.2),fan(q,10.2),.009,6)

    # Circular embroidered sky on the far wall, visible through the door.
    c = Vector((2.751,b,19.458))
    rod("indigo",c,c-Vector((.031,0,0)),1.026,72)
    for r,t in ((1.043,.036),(.976,.014),(.855,.003),(.587,.002)):
        torus("gold",c-Vector((.032,0,0)),(1,0,0),r,t,88,6)
    for j in range(84):
        t = j*2.399
        r = sqrt((j+1)/84)*.92
        ball("pearl",c+Vector((-.034,r*cos(t),r*sin(t))),.008+.012*(j%6==0),7,4)
    for side in (-1,1):
        for j in range(8):
            box("walnut",(2.69,b+side*(1.04+.059*j),19.43),(.088,.031,2.46))
        for j in range(10):
            box("red",(-2.574+.577*j,b+side*1.348,19.434),(.068,.071,2.468))
        for z in (18.42,18.916,20.41):
            box("wine",(0,b+side*1.305,z),(5.52,.089,.074))
    group("栖云楼 · 迎客小景")
    for s in (-1,1):
        x = 2.784*s
        box("wood",(x,b,13.701),(1.31,2.41,.098))
        box("brass",(x,b,13.691),(1.322,2.424,.011))
        for j in (-1,1):
            for k in (-1,1):
                box("walnut",(x+.492*j,b+k,13.264),(.109,.112,.811))
            box("wood",(x+.492*j,b,13.18),(.062,2.01,.067))
        lathe("porcelain",(x,b,13.75),[(.29,0),(.31,.06),(.39,.27),(.396,.382),
                                      (.34,.382),(.325,.29),(0,.282)])
        torus("indigo",(x,b,14.093),(0,0,1),.4,.017)
        for j in range(15):
            t = 2.4*j
            height = .85+.39*sin(2.06*j)
            grid("leaf" if j%3 else "pine",
                 [[(x+r*cos(t)+w*sin(t),b+r*sin(t)-w*cos(t),14.054+height*h+abs(w)*.2)
                   for w in (-width,0,width)]
                  for r,h,width in ((.126,0,.031),(.202,.56,.072),(.39,.89,.103),(.591,.99,.056),(.641,.879,.005))])
        for j in (-1,1):
            lantern(x,b+1.28*j,15.79,.69)
    box("indigo",(0,b,12.869),(1.44,4.03,.022))
    for s in (-1,1):
        for dx in (.606,.637):
            box("scroll",(s*dx,b,12.881),(.012,3.94,.004))


def photography():
    section("11  晨光 · 镜头与摄影地坪")
    group("摄影地坪")
    # Continuous cove so a low interior camera sees sky instead of the edge of a rectangle.
    ring = [(r,-.0075) for r in (.4,48,90)]
    ring.extend((90+38*sin(t),-.0075+38*(1-cos(t))) for t in (pi*j/48 for j in range(1,25)))
    ring.append((128,55))
    grid("mist", [[(r*cos(t),r*sin(t),z) for t in (tau*j/128 for j in range(129))]
                  for r,z in ring],True,True)
    box("mist",(0,0,-.023),(.84,.84,.027))
    flush()
    room.objects['摄影地坪'].visible_shadow = False
    world = scene.world = bpy.data.worlds.new("薄云天光")
    if bpy.app.version < (5, 0, 0) or world.node_tree is None:
        world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.63,.78,1,1)
    bg.inputs[1].default_value = .57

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

    light("朝阳", (-41,-38,52), (1,.831,.66), 4.05, 4.2, True)
    light("南窗", (25,-28,32), (.84,.94,1), 6000, 20)
    light("金边", (8,24,38), (1,.88,.66), 18300, 16)
    light("水面反照", (-5,-19,7), (1,.83,.64), 960, 12)

    for j,(x,y,z,power) in enumerate(((-2.63,-4.37,11.48,254),(2.8,-4.2,11.49,218),
                                        (2.17,4.48,11.48,254),(-2.64,4.2,11.48,218),
                                        (10.32,-.43,11.46,313),(-10.2,0,11.46,235),
                                        (7.76,-6.74,11.486,170),(-7.76,-6.74,11.486,170),
                                        (0,0,11.41,114),(0,2.09,15.39,200),(-.27,2.09,20.39,85))):
        data = bpy.data.lights.new("舱灯", "AREA")
        data.energy, data.color = power,(1,.705,.456)
        data.shape, data.size = "DISK",1.68
        ob = bpy.data.objects.new("舱灯 %02d" % (j+1),data)
        room.objects.link(ob)
        ob.location = (x,y,z)

    def camera(name, p, focus, lens):
        data = bpy.data.cameras.new(name)
        data.lens, data.sensor_fit, data.clip_end = lens, "HORIZONTAL", 3000
        ob = bpy.data.objects.new(name,data)
        room.objects.link(ob)
        ob.location = p
        ob.rotation_euler = (Vector(focus)-Vector(p)).to_track_quat("-Z","Y").to_euler()
        return ob

    main = camera("携春远行", (32,-81,34), (1.32,0,13.67), 59)
    camera("北面 · 回望", (-44,73,35), (-3.1,0,13.42), 53)
    camera("飞鸟 · 满庭春", (11,-28,65), (.23,0,12.99), 37.7)
    camera("南池 · 花桥", (6,-20.5,20.9), (0,-5.8,13.13), 41)
    camera("东台 · 天仪", (24,-12,20), (15.42,0,17.74), 49)
    camera("北园 · 待月", (3.8,21,15.9), (0,8.3,14.26), 40)
    camera("步足 · 莲萼", (13,-24,6), (4,-10,5), 47)
    camera("重楼 · 飞檐", (-15,-23,24.9), (0,2,20.9), 51)
    camera("船廊 · 雁翅窗", (1.51,-20.91,10.38), (-.41,-6.7,10.01), 26)
    camera("南舱 · 过堂风", (-.16,-10.27,9.91), (0,-3.67,9.83), 18.35)
    camera("茶席 · 辛夷开", (-1.08,-6.66,9.99), (-2.79,-4.43,9.37), 24)
    camera("北舱 · 琴与榻", (.18,10.28,10.01), (0,4,9.89), 17.7)
    camera("东舱 · 星图", (14.63,.28,10.37), (9.69,0,9.74), 20.9)
    camera("阶梯 · 借景", (6.28,-6.20,9.91), (6.36,.69,11.58), 22)
    camera("千山 · 帆影", (-27,-19,20), (-12.37,1,18.75), 39)
    camera("揽月 · 美人靠", (-9,-22,10.43), (-5.99,-11.72,9.87), 45)
    camera("枕云桥 · 上楼", (-10.34,2.127,18.61), (-3.66,2.09,19.19), 26)
    camera("掌中城 · 城中有城", (-1.64,1.39,19.84), (1.19,2.09,19.423), 31)
    camera("舱图 · 江河入卷", (12.1,-1.47,10.467), (10.17,-2.21,9.41), 34)
    scene.camera = main
    configure_preview(scene, main, (0,0,13), distance=51, strength=1.16, rotation=.45)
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
    section("02  行云 · 步足与铜枢")
    legs()
    section("03  楼船 · 重舷与双梯")
    deck(CABIN)
    deck(GARDEN,True)
    stairs()
    arcade()
    moon_seats()
    prow()
    terraces()
    section("04  舱居 · 茶琴图酒")
    salons()
    salon()
    cabin()
    chart()
    vintages()
    section("05  南苑 · 花桥与东台")
    upper(orrery,1.44)
    upper(garden)
    upper(orchard)
    upper(palace)
    keepsake()
    upper(west_house,4.48)
    upper(moon_court)
    upper(cloud_silk)
    wind_scroll()
    photography()


if __name__ == "__main__":
    build()
