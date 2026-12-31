"""西汉 · 满城刘胜墓错金铜博山炉。几何以厘米构造，在入场时换算成米。"""

import sys
from math import cos, sin, pi, tau, hypot, exp, sqrt
from pathlib import Path

ART = Path(__file__).resolve().parent
ROOT = next(p for p in ART.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(ROOT))
try:
    import bpy
except ModuleNotFoundError as err:
    if err.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork
    raise SystemExit(launch_artwork(__file__, sys.argv[1:]))

import bmesh
from mathutils import Vector
from shared.blender.bronze import bronze_material
from shared.blender.exhibit import configure_preview, save_exhibit, studio_lighting


RESTORED = "--restored" in sys.argv
PREVIEW = "--preview" in sys.argv
OUT = ROOT / "output" / ART.relative_to(ROOT)
OUT.mkdir(parents=True, exist_ok=True)
STEM = ART.name + ("-复原版" if RESTORED else "-现存版")
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "CENTIMETERS"
scene["exhibit_title"] = "西汉 · 错金铜博山炉"
scene["visual_variant"] = "推想新铸" if RESTORED else "现存"
scene["source_note"] = "河北博物院藏 | 通高26、腹径15.5、圈足径9.7厘米 | 艺术推想"
objects = bpy.data.collections.new("错金铜博山炉 · 满城汉墓")
scene.collection.children.link(objects)


def group(name):
    ob = bpy.data.objects.new(name, None)
    objects.objects.link(ob)
    ob.empty_display_size = .014
    return ob


foot = group("炉座 · 三龙出水")
body = group("炉盘 · 错金云气")
lid = group("炉盖 · 选此沿 Z 轴提盖")


def spline(points, steps, loop=False):
    """Uniform cubic interpolation in any dimension, including section radii."""
    if steps == 1:
        return list(points)
    out = []
    n = len(points)
    for i in range(n if loop else n - 1):
        a, b, c, d = [points[k % n if loop else min(n-1, max(0, k))]
                      for k in (i-1, i, i+1, i+2)]
        for j in range(steps):
            t = j / steps
            out.append(tuple(y + .5*t*(z-x + t*(2*x-5*y+4*z-w + t*(3*(y-z)+w-x)))
                             for x, y, z, w in zip(a, b, c, d)))
    if not loop:
        out.append(points[-1])
    return out


def circle(n):
    return [(cos(tau*i/n), sin(tau*i/n)) for i in range(n)]


class Casting:
    """Collect small volumes per sculptural element. Work in cm, save in m."""

    def __init__(self, name):
        self.name = name
        self.verts, self.faces = [], []

    def loft(self, rows, loop=False, poles=None):
        """Bridge closed ring sections, optionally looping or ending on poles."""
        n, m = len(rows[0]), len(rows)
        start = len(self.verts)
        for row in rows:
            self.verts.extend(row)
        for j in range(m if loop else m-1):
            a, b = start+j*n, start+((j+1) % m)*n
            for i in range(n):
                k = (i+1) % n
                self.faces.append((a+i, a+k, b+k, b+i))
        if loop:
            return
        for p, a in enumerate((start, start+(m-1)*n)):
            if poles is None:
                self.faces.append(tuple(range(a, a+n)))
            else:
                idx = len(self.verts)
                self.verts.append(poles[p])
                self.faces.extend((a+i, a+(i+1) % n, idx) for i in range(n))

    def ball(self, center, radii, n=24, rings=12):
        x, y, z = center
        rx, ry, rz = radii
        around = circle(n)
        rows = []
        for j in range(1, rings):
            s, c = sin(pi*j/rings), cos(pi*j/rings)
            rows.append([(x+rx*s*u, y+ry*s*v, z+rz*c) for u, v in around])
        self.loft(rows, poles=((x, y, z+rz), (x, y, z-rz)))

    def tube(self, points, radius, n=12, steps=4, axis=None, loop=False):
        """Sweep ellipses along a transported frame, retaining the bend plane."""
        if isinstance(radius, (int, float)):
            radius = [radius]*len(points)
        assert len(points) == len(radius)
        stations = [(*p, *(r if isinstance(r, (tuple, list)) else (r, r)))
                    for p, r in zip(points, radius)]
        samples = spline(stations, steps, loop)
        path = [Vector(s[:3]) for s in samples]
        u = Vector(axis) if axis else None
        rows, around = [], circle(n)
        for i, (point, station) in enumerate(zip(path, samples)):
            prev = path[i-1] if loop or i else point
            post = path[(i+1) % len(path)] if loop or i+1 < len(path) else point
            tangent = (post-prev).normalized()
            if u is None or abs(u.dot(tangent)) > .9999:
                u = tangent.orthogonal()
            u = (u - tangent * tangent.dot(u)).normalized()
            v = tangent.cross(u)
            a, b = max(.003, station[3]), max(.003, station[4])
            rows.append([tuple(point+u*(a*x)+v*(b*y)) for x, y in around])
        self.loft(rows, loop=loop)

    def finish(self, parent, gold=False):
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata([(x*.01, y*.01, z*.01) for x, y, z in self.verts], [], self.faces)
        self.verts.clear()
        self.faces.clear()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.shade_smooth()
        mesh.update()
        ob = bpy.data.objects.new(self.name, mesh)
        objects.objects.link(ob)
        ob.parent = parent
        mesh.materials.append(metals[parent, gold])
        print(self.name, len(mesh.polygons), flush=True)
        return ob


def finish_metal(parent, gold):
    # Anchor the texture to its casting, including the removable cover.
    mat = bronze_material(parent, RESTORED or gold, scale=4.6)
    tree = mat.node_tree
    bsdf = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
    ramp = max((n.color_ramp for n in tree.nodes if n.type == 'VALTORGB'),
               key=lambda r: len(r.elements))
    if gold:
        mat.name = "错金 · 研磨金片与金丝"
        tones = [(.38,.17,.035), (.71,.387,.077), (.94,.606,.184),
                 (.99,.732,.307), (1,.82,.44)]
        mat.diffuse_color = (*tones[2], 1)
        roughness = (.22, .36) if RESTORED else (.25, .44)
    elif RESTORED:
        tones = [(.175,.082,.031), (.26,.137,.057), (.354,.208,.095),
                 (.407,.258,.136), (.49,.32,.18)]
        roughness = (.326, .427)
    else:
        tones = [(.026,.013,.009), (.046,.025,.016), (.068,.042,.028),
                 (.051,.046,.039), (.04,.054,.05), (.047,.091,.079),
                 (.071,.168,.143), (.23,.275,.21)]
        roughness = (.377, .654)
        metal = bsdf.inputs["Metallic"].links[0].from_node
        metal.inputs["To Min"].default_value = .78
        metal.inputs["To Max"].default_value = .41
    for element, color in zip(ramp.elements, tones):
        element.color = (*color, 1)
    rough = bsdf.inputs["Roughness"].links[0].from_node
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = roughness
    if not RESTORED and not gold:
        for node in tree.nodes:
            if node.type == "BUMP":
                node.inputs["Distance"].default_value *= 1.68
            if node.type == "TEX_NOISE":
                node.inputs["Detail"].default_value += .9
    return mat


metals = {(root, gold): finish_metal(root, gold)
          for root in (foot, body, lid) for gold in (False, True)}


def polar(a, r, z):
    return r*cos(a), r*sin(a), z


def turn(c, profile, n=224, solid=False):
    rings = [[(r*x, r*y, z) for x, y in circle(n)] for r, z in profile]
    ends = ((0, 0, profile[0][1]), (0, 0, profile[-1][1])) if solid else None
    c.loft(rings, loop=not solid, poles=ends)


def foil(c, surface, knots, steps=5):
    """Sweep a thin, variable-width strip over the local surface in cm."""
    path = spline(knots, steps)
    rows = []
    for i, (x, z, w) in enumerate(path):
        a, b = path[max(i-1, 0)], path[min(i+1, len(path)-1)]
        dx, dz = b[0]-a[0], b[1]-a[1]
        h = max(.006, w) / max(.00001, hypot(dx, dz))
        rows.append([surface(x-dz*h*u, z+dx*h*u, d) for u, d in
                     ((-1,-.016), (-1,.004), (-.90,.009), (0,.011),
                      (.90,.009), (1,.004), (1,-.016))])
    c.loft(rows)


def curl(c, surface, x, z, scale, angle=0, sign=1):
    path = []
    for i in range(30):
        t = i / 29
        a = angle + sign*5.9*t
        r = scale*(1-.87*t)
        path.append((x+r*cos(a), z+r*sin(a), scale*(.052+.147*sin(pi*t)**2)))
    foil(c, surface, path, 1)


def pedestal():
    c = Casting("圈足 · 卷云缘")
    g = Casting("金片 · 云钩与龙鳞")
    turn(c, [(3.6,.14),(4.61,.004),(4.79,0),(4.842,.027),(4.841,.086),
             (4.78,.72),(4.74,.812),(4.62,.875),(4.42,.9),(4.22,.865),
             (3.93,.758),(3.51,.664),(2,.622),(.21,.632),(.21,.39),(2.34,.328)])
    turn(g, [(4.828,.078),(4.85,.084),(4.79,.695),(4.761,.701)])
    turn(g, [(4.764,.724),(4.782,.757),(4.689,.847),(4.63,.841)])
    turn(g, [(4.508,.88),(4.502,.904),(4.315,.907),(4.312,.874)])
    turn(c, [(.02,.39),(.69,.53),(.83,.89),(.285,1.68),(.314,3.9),
             (.83,5.15),(1.52,5.353),(1.526,5.49),(.02,5.5)], solid=True)
    # Bronze reserves within the broad gold band.
    for i in range(22):
        a = i*tau/22

        def band(x, z, d):
            return polar(a+x/4.82, 4.858-.102*z+d, z)

        foil(c, band, [(-.71,.33,.012),(-.47,.54,.024),(-.21,.546,.033),
                       (.13,.263,.028),(.43,.232,.017),(.7,.351,.009)])
        curl(c, band, -.21,.384,.166,1.58,1)
        curl(c, band, .39,.39,.168,-1.56,1)
        for k in (-1, 1):
            c.ball(band(.56*k,.404+.122*k,.004), (.034,)*3, 10, 6)
    for j in range(3):
        a = j*tau/3 - 1.53
        dragon = Casting(f"透雕 · 承盘龙 {j+1}")

        def p(x, r, z):
            return x*-sin(a)+r*cos(a), x*cos(a)+r*sin(a), z

        def branch(knots, metal=dragon, n=14):
            metal.tube([p(x,r,z) for x,r,z,w in knots],
                       [w for x,r,z,w in knots], n=n, steps=6)

        spine = [(-1.93,2.42,.65,.089),(-1.8,2.99,.918,.17),(-.69,3.42,.885,.246),
                 (.36,3.12,.909,.327),(.77,2.44,1.27,.319),(.52,1.72,1.79,.34),
                 (-.22,1.32,2.39,.38),(-.59,1.13,3.16,.39),(-.26,1.073,3.89,.431),
                 (.45,.979,4.354,.47),(.79,1.025,4.76,.4)]
        branch(spine, n=24)
        for sign in (-1,1):
            branch([(-.28,1.173,3.75,.18),(-.33+sign*.53,1.18,3.21,.178),
                    (-.25+sign*1.062,.975,3.1,.146),(-.19+sign*1.27,.82,3.51,.094),
                    (-.21+sign*1.15,.95,3.697,.071)])
            branch([(.09,1.586,2.201,.21),(.29+sign*.66,1.942,2.162,.167),
                    (.31+sign*1.025,2.14,1.554,.174),(.17+sign*1.375,2.46,.88,.122),
                    (.05+sign*1.6,2.68,.77,.068)])
            branch([(.35+.17*sign,.986,4.427,.209),(.22+.41*sign,1.151,4.665,.269),
                    (.03+.37*sign,1.44,4.963,.163),(-.11+.32*sign,1.559,5.268,.174)])
            dragon.ball(p(.27+.374*sign,1.536,4.761), (.124,)*3)
            g.ball(p(.27+.394*sign,1.618,4.775), (.062,)*3, 12, 7)
            branch([(.58+.2*sign,1.134,4.55,.132),(.77+.319*sign,1.31,4.214,.105),
                    (1.00+.52*sign,1.064,4.08,.063),(1.112+.48*sign,.962,4.249,.029)])
            branch([(.65+.14*sign,1.38,4.585,.026),(.34+.4*sign,1.55,4.923,.04),
                    (.02+.34*sign,1.604,5.142,.023)],g,8)
        branch([(.754,1.13,4.29,.302),(.449,1.34,4.556,.418),(.137,1.476,4.816,.394),
                (.018,1.577,5.116,.287),(-.12,1.528,5.381,.349)],n=26)
        branch([(-.06,1.278,5.328,.168),(-.497,1.372,5.097,.133),
                (-.849,1.37,4.958,.153),(-1.009,1.25,5.206,.113)])
        for x, r, z, w in spline(spine, 5)[5:-5]:
            g.ball(p(x,r+w*.979,z),(.039,)*3,10,6)
        branch([(x+.54*w,r+.826*w,z,.025) for x,r,z,w in spine[4:-1]],g,8)
        for sign in (-1,1):
            branch([(.17,1.523,2.324,.035),(.09+sign*.31,1.768,2.287,.043),
                    (.27+sign*.68,2.057,2.217,.031),(.31+sign*1.04,2.294,1.55,.018)],g,8)
            branch([(.21,3.21,.91,.17),(.37+sign*.35,3.39,.986,.137),
                    (.24+sign*.81,3.488,.956,.082),(.15+sign*1.15,3.28,.832,.024)])
        for k in range(4):
            t = .415*k-.579

            def wave(x,z,d):
                return polar(a+t+x/3.51,3.54+z,.702+.295*z+d)

            curl(g,wave,0,.194,.277,.42,-1)
        dragon.finish(foot)
    c.finish(foot)
    g.finish(foot, True)


def belly(z):
    return 7.75 * sqrt(1-((z-13.37)/7.35)**2)


def bowl():
    c, g = Casting("炉盘 · 敞腹与承口"), Casting("金丝 · 舒卷云气")
    turn(c, [(1.37,5.28),(2.006,5.28),(2.129,5.324),(2.159,5.406),(2.1,5.55),
             (2.103,6.257),(2.18,6.382),(2.162,6.46),(1.434,6.46)])
    for z in (5.42,6.26):
        turn(g, [(2.075,z),(2.155,z),(2.143,z+.047),(2.075,z+.047)])
    for i in range(6):
        def neck(x, z, d):
            return polar(i*tau/6 + x/2.1, 2.109+d, z)
        foil(g, neck, [(-1.12,5.71,.018),(-.84,5.63,.045),(-.53,5.743,.137),
                       (-.05,6.033,.056),(.34,6.10,.101),(.62,5.94,.131),(1.12,5.71,.013)])
        curl(g, neck, -.41,5.85,.247,-2.85,1)
        curl(g, neck, .45,5.876,.25,.24,1)
    outer = [(belly(6.34+i*.08),6.34+i*.08) for i in range(93)]
    inner = [(belly(13.42-i*.08)-.261,13.42-i*.08) for i in range(84)]
    turn(c, [(.19,6.24),(1.85,6.24)] + outer +
         [(7.721,13.715),(7.65,13.741),(7.054,13.741),(7.016,13.69),
          (7.016,13.511),(7.432,13.489)] + inner + [(2.722,6.706),(2.30,6.64),(.19,6.64)],
         320, solid=True)
    turn(g, [(7.702,13.536),(7.751,13.54),(7.739,13.675),(7.703,13.691)])
    for i in range(6):
        a = i*tau/6-1.24

        def skin(x,z,d):
            return polar(a+x/7.55, belly(z)+d*1.36, z)

        # Continuous S scroll with satellite hooks, split tips and seed-shaped fields.
        foil(g, skin, [(-4.01,9.81,.031),(-3.21,9.604,.043),(-2.26,9.66,.116),
                       (-1.44,10.21,.13),(-1.75,10.647,.106),(-2.16,10.587,.057),
                       (-2.08,10.332,.012)])
        foil(g, skin, [(-1.57,10.494,.063),(-.45,10.04,.037),(.424,9.223,.035),
                       (1.613,9.041,.112),(2.726,9.47,.039),(3.91,9.81,.032)])
        foil(g, skin, [(1.69,9.077,.027),(2.524,9.881,.042),(2.41,10.82,.066),
                       (1.875,11.397,.134),(1.903,12.233,.166),(2.301,12.55,.063)])
        foil(g, skin, [(-3.5,8.423,.009),(-3.14,8.961,.052),(-2.35,9.22,.108),
                       (-.814,9.092,.054),(.2,8.1,.045),(.055,7.467,.145),
                       (-.873,7.195,.059),(-1.81,7.339,.038),(-1.92,7.71,.013)])
        foil(g, skin, [(.316,8.086,.03),(1.488,8.52,.052),(2.798,8.168,.104),
                       (3.113,7.436,.026),(2.695,6.845,.023)])
        for x,z,r,t,s in [(-2.275,10.12,.58,-1.501,-1),(-1.224,10.253,.298,.84,-1),
                          (1.485,9.534,.48,-1.84,1),(1.898,9.52,.292,-2.11,1),
                          (2.82,10.323,.413,-2.84,-1),(-2.52,8.689,.492,1.73,-1),
                          (-.451,7.714,.532,-.8,-1),(2.24,7.787,.606,.695,1)]:
            curl(g,skin,x,z,r,t,s)
        foil(g, skin, [(-3.85,10.513,.021),(-3.52,11.143,.042),(-2.46,11.433,.148),
                       (-1.14,11.254,.087),(-.58,10.952,.036),(.393,10.899,.136),
                       (.935,11.295,.148),(.651,11.578,.026)])
        curl(g,skin,.393,11.423,.534,-1.572,-1)
        curl(g,skin,-2.415,11.06,.392,1.677,1)
        foil(g,skin,[(.735,9.134,.024),(.282,9.681,.037),(.45,10.221,.059),
                     (.827,10.449,.062),(1.31,10.35,.015)])
        for x,z in [(-2.451,9.73),(1.80,8.54),(-.59,9.947),(2.32,10.937)]:
            foil(g,skin,[(x-.452,z+.31,.006),(x-.124,z+.187,.061),
                         (x+.047,z+.153,.098),(x+.221,z+.018,.013)])
    c.finish(body)
    g.finish(body, True)


def hillside(a, z):
    """The conical core is hollow. Modulate the slope between the ridges."""
    t = (z-13.74)/10.7
    dr = (.216*sin(9*a+.7*z) + .146*sin(15*a-.862*z) + .045*sin(26*a+1.8*z))
    return 6.89-4.91*t-1.18*t*t + dr*min(1,max(0,2*t*10))*(1-.34*t)


def openwork():
    c = Casting("炉盖 · 随山镂孔")
    # Both skins use the same grid. Stretch each aperture into an asymmetric
    # arch, leaving a thin bronze reveal around each of the openings.
    n = 216
    low, hi = 13.74, 24.44
    rows = 72
    holes = set()
    for k, (count, start, phase) in enumerate(((9, 13, -4), (8, 30, 14), (6, 49, 6))):
        for j in range(count):
            i = (n*j//count+phase) % n
            depth = 10+int(2.5*sin(5*j+k))
            if k == 0 and any(cos(i*tau/n-b)>.97 for b in (-1.52,-.55,.57,2.66)):
                continue
            for u in range(-4, 5):
                for v in range(depth):
                    if ((u-.64*sin(.47*v))/(3.85-.10*v))**2+((v/depth-.5)*1.86)**2 < 1:
                        holes.add(((i+u)%n, start+v))
    # Relax the stepped rim before sampling either skin.
    border = {}
    for i,j in holes:
        for x,y,u,v in ((i,j,i,j-1),(i+1,j,i+1,j),(i+1,j+1,i,j+1),(i,j+1,i-1,j)):
            if (u%n,v) not in holes:
                border.setdefault((x%n,y), []).append(((x+j-v)%n,y+u-i))
    uv = {key:key for key in border}
    for _ in range(5):
        uv = {k:tuple(.5*v+.25*(uv[border[k][0]][axis]+uv[border[k][-1]][axis])
                      for axis,v in enumerate(pair)) for k,pair in uv.items()}
    index = {}

    def point(i,j,inside):
        key = i%n,j,inside
        if key not in index:
            i,j = uv.get((i%n,j),(i,j))
            t = j/rows
            a = tau*i/n + .073*sin(4*pi*t+tau*3*i/n)*sin(pi*t)
            z = low + (hi-low)*t + .48*sin(8*a+5*t)*sin(pi*t)
            index[key] = len(c.verts)
            c.verts.append(polar(a,hillside(a,z)-inside*.167,z))
        return index[key]

    for i in range(n):
        for j in range(rows):
            if (i,j) in holes:
                continue
            co = [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]
            front, back = [[point(k,l,s) for k,l in co] for s in (0,1)]
            c.faces.extend((front,back[::-1]))
            for k,(u,v) in enumerate(((i,j-1),((i+1)%n,j),(i,j+1),((i-1)%n,j))):
                if v<0 or v>=rows or (u,v) in holes:
                    m = (k+1)%4
                    c.faces.append((front[k],front[m],back[m],back[k]))
    turn(c, [(6.644,13.70),(6.918,13.70),(6.932,13.742),(7.085,13.749),
             (7.094,13.81),(7.069,13.93),(6.931,14.062),(6.591,14.166)])
    c.finish(lid)


def perch(a,x,y,z):
    angle = a+x/5.74
    h = 16.29+z+.079*sin(x*3)
    return polar(angle, hillside(angle,h)+y, h)


def ridges(parent, count, base, phase, rise, high, spread):
    """Nested contours. Each crest folds back into the previous one."""
    c = Casting("叠嶂 · 涡卷山脊")
    g = Casting("错金 · 山尖与云脚")
    step = tau/count

    def outline(u):
        k = int(u+count+.5)
        x = u+count-k
        k %= count
        height = high*(1+.18*cos(5*k+.9*phase)+.09*sin(7*k+1.4))
        s = (.176+.038*cos(k*4.17))*step
        y = x*step - .021*sin(12*x)
        peak = height*exp(-(y/s)**2)
        spur = high*.31*exp(-((x-.235)/.103)**2)
        return base+rise*sin(2*pi*u-.23)+.126*cos(4*pi*u+.8), peak+spur

    def position(u,t,d):
        z0,h = outline(u)
        z = z0+(h+spread)*t
        a = phase+step*u + .064*sin(t*pi*1.75-.8) + .067*t*t*sin(3*step*u)
        if parent == body:
            r = belly(min(13.39,z))-.193
            r -= max(0,z-13.41)*.079
        else:
            r = hillside(a,z)+.039
        r += (.19+.085*cos(2*pi*u+1))*sin(t*pi)+.379*t*t+.061*cos(5*pi*t)
        if parent == lid:
            # Keep the outer crest clear of the bowl's rising peaks.
            r -= .5*((r-7.013)+sqrt((r-7.013)**2+.012))
        # Crest undercut and raised contour lines at the foot of the cliff.
        return polar(a,r + d, z)

    path = list(range(count*64))
    sections = []
    for k in path:
        u = k/64
        front = [position(u,j/24,0) for j in range(25)]
        back = [position(u,t,d) for t,d in ((.996,-.087),(.965,-.216),(.84,-.352),
                                              (.60,-.391),(.3,-.334),(.025,-.111))]
        sections.append(front+back)
    c.loft(sections,loop=True)
    for t,w in ((.128,.073),(.319,.059),(.863,.045)):
        c.tube([position(k/64,t,.009) for k in path],w,n=9,steps=1,loop=True)
    # Gold changes width with the shoulder of each peak.
    for k in range(count):
        def field(x, t, d):
            return position(k+x, t, d)
        width = .099 if (k+count)%3 else .029
        ribbon = []
        for j in range(-31,33):
            x = j/64
            mid = .676+.049*sin(8*x)
            w = width*(.79+.28*cos(18*x))+.012
            ribbon.append([field(x,mid+w*v,d) for v,d in
                           ((-1,-.055),(-1,.009),(-.9,.015),(0,.017),(.9,.015),(1,.01),(1,-.055))])
        g.loft(ribbon)
        g.tube([field(j/64,.436,.003) for j in range(-32,33)], .022,n=7,steps=1)
        for j in (-2,-1,0,1,2):
            # Negative bronze scrolls in the wider gold leaves.
            if width > .05:
                path2 = []
                for l in range(19):
                    r = 1-l/22
                    t = l*.315
                    path2.append(field(.151*j+.046*r*cos(t),.68+.076*r*sin(t),.02))
                c.tube(path2,.017,n=7,steps=1)
    c.finish(parent)
    g.finish(parent,True)


def crags():
    c, g = Casting("巉岩 · 石笋与主峰"), Casting("金丝 · 峰棱")
    for row,(n,z0,reach,phase) in enumerate(((10,15.59,4.94,-1.09),(8,18.08,4.94,.32),
                                             (6,20.47,4.84,-.53),(3,23.24,2.76,.19))):
        for j in range(n):
            a = j*tau/n+phase
            if row == 0 and any(cos(a-b)>.963 for b in (-1.52,-.55,.57,2.66)):
                continue
            seed = j*2.173+row*.76
            h = reach*(1 if row==3 and j==0 else .857+.135*cos(seed))
            r0 = hillside(a,z0)-.38 if row<3 else .889

            def wall(t,b,delta=0):
                width = (.069+.744*(1-t)**.63)*(.946+.177*cos(9*t+seed))
                width *= min(1, .25+4.5*t)
                if row == 3:
                    width *= .716
                w = width*(1+.153*sin(3*b+seed+4*t)+.092*cos(5*b-t)+.055*sin(8*b))+delta
                x = .57*sin(seed+4*t)*sin(pi*t)+.57*t*sin(seed)+w*cos(b)
                r = r0 - t*(.32+.51*sin(seed) if row<3 else .48) + .49*sin(5*t+seed)*sin(pi*t)+.87*w*sin(b)
                return (r*cos(a)-x*sin(a),r*sin(a)+x*cos(a),z0+h*t)

            c.loft([[wall(t/34,tau*b/30) for b in range(30)] for t in range(35)])
            for b in (.45,1.36,2.07):
                points = [wall(t/34,b+.28*sin(t/7+seed),.003) for t in range(2,34)]
                c.tube(points,[.017+.065*sin(pi*i/31) for i in range(32)],n=9,steps=1)
            if j%3 != 1:
                g.tube([wall(t/34,1.69+.19*sin(t/8+seed),.004) for t in range(5,33)],
                       [.013+.019*sin(pi*i/27) for i in range(28)],n=8,steps=1)
            if row < 3:
                # A secondary, split point rises out of one flank.
                c.tube([wall(.31,.06,-.13),wall(.46,.11,.01),wall(.55,.07,.19),
                        wall(.68,.23,.29),wall(.736,.36,.316)],
                       [.19,.26,.186,.129,.026],n=15,steps=5)
    c.finish(lid)
    g.finish(lid, True)


def mountain():
    ridges(body, 7, 10.63, -1.803, .358, 3.43, 1.73)
    openwork()
    ridges(lid, 8, 14.053, -1.092, .15, 2.57, 1.36)
    ridges(lid, 7, 18.21, -.86, .27, 2.28, .92)
    ridges(lid, 5, 21.318, -.09, .28, 2.464, .81)
    crags()


def hunt():
    c = Casting("山间 · 巡猎与群兽")

    def p(x,y,z):
        return perch(a,x,y,z)

    def stroke(*path, y=.045):
        c.tube([p(x,y,z) for x,z,r in path], [r for x,z,r in path], n=10, steps=4)

    def bead(x,z,r,y=.08):
        c.ball(p(x,y,z),(r,r,r),n=12,rings=8)

    a = -1.52
    stroke((-.29,.87,.135),(-.62,.48,.095),(-.97,.13,.056),
           (-1.04,.045,.052),(-.87,.04,.026),y=-.015)
    stroke((-.24,.85,.132),(.14,.62,.114),(.05,.14,.065),(.09,.067,.06),(.29,.041,.023))
    stroke((-.67,.61,.034),(-.4,.76,.185),(-.21,.99,.133),(-.1,1.28,.18),(.01,1.47,.083))
    stroke((-.59,.72,.025),(-.26,.81,.04),(-.05,.78,.018),y=.166)
    stroke((-.26,1.36,.025),(-.08,1.16,.037),(-.18,1,.025),y=.18)
    stroke((-.38,1.02,.026),(-.19,.99,.039),(-.045,1.03,.021),y=.17)
    stroke((.012,1.44,.072),(.04,1.59,.142),(.012,1.687,.11))
    bead(-.052,1.81,.073)
    stroke((.13,1.62,.041),(.211,1.566,.018),(.13,1.51,.039))
    stroke((-.17,1.33,.094),(-.55,1.15,.081),(-.84,1.34,.044))
    stroke((-.025,1.31,.09),(.33,1.135,.078),(.638,1.31,.054),y=.105)
    stroke((.38,.59,.014),(.68,.94,.036),(.65,1.31,.033),
           (.693,1.57,.028),(.39,1.914,.012),y=.104)
    stroke((.38,.59,.012),(.385,1.25,.013),(.39,1.914,.012),y=.101)

    for a in (-.55,.57):
        boar = a < 0
        stroke((-.79,.69,.113),(-.53,.81,.26),(-.13,.82,.235 if boar else .154),
               (.33,.83,.286 if boar else .22),(.64,.876,.166))
        for side in (-1,1):
            depth = .083*side
            stroke((-.47,.79,.166),(-.47+.23*side,.49,.107),(-.86+.24*side,.24,.063),
                   (-1.04+.27*side,.056,.038),(-.934+.27*side,.043,.031),y=depth)
            stroke((.39,.82,.124),(.58+.18*side,.47,.08),
                   (.69+.42*side,.14,.046),(.84+.42*side,.075,.035),y=depth)
        if boar:
            stroke((.49,.87,.19),(.74,.73,.175),(1.08,.56,.084),(1.16,.6,.088))
            stroke((.63,.864,.074),(.54,1.136,.012))
            stroke((.94,.537,.033),(1.046,.611,.027),(1.074,.74,.008),y=.145)
            bead(.826,.79,.032,.2)
            stroke((-.72,.805,.047),(-.96,.92,.03),(-1.09,.8,.025),(-1,.77,.01))
            for i in range(9):
                x = -.47+i*.105
                stroke((x,1.012,.051),(x-.104,1.149+.045*sin(i*.48),.012))
        else:
            stroke((.57,.84,.15),(.723,1.08,.154),(.565,1.25,.18),
                   (.36,1.214,.089),(.29,1.25,.065))
            bead(.687,1.414,.071)
            bead(.473,1.299,.032,.198)
            stroke((-.721,.747,.074),(-1.146,.921,.059),(-1.255,1.397,.046),
                   (-.936,1.571,.037),(-.763,1.373,.029),(-.91,1.28,.015))
            for x in (-.52,-.34,.23,.41):
                stroke((x,1.025,.024),(x-.054,.94,.033),(x+.022,.805,.012),y=.224)
    a = 2.66
    stroke((-.31,.202,.12),(-.29,.457,.21),(-.151,.761,.15),(.045,.903,.091))
    bead(.087,1.045,.152)
    bead(-.031,1.059,.063,.19)
    stroke((.136,1.029,.09),(.277,.982,.064))
    stroke((-.28,.296,.135),(.082,.459,.106),(.176,.121,.059),(.343,.082,.04),y=.119)
    stroke((-.114,.803,.077),(.183,.584,.063),(.401,.832,.046),(.287,.937,.039),y=.128)
    stroke((-.339,.305,.063),(-.717,.154,.047),(-1.062,.235,.03),(-1.196,.442,.013))
    for a in (1.51,-2.52):
        stroke((-.17,0,.11),(-.11,.6,.074),(.055,.91,.057),(.01,1.54,.024))
        for s in (-1,1):
            for i in range(3):
                h = .5+.32*i
                x = s*(.75-.14*i)
                stroke((-.1,h,.052),(x*.88,h+.23,.034),(x,h+.48,.008))
                stroke((x*.59,h+.19,.038),(x*.57,h+.5,.013))
    c.finish(lid)


def camera(name, location, target, span):
    data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name, data)
    scene.collection.objects.link(cam)
    cam.location = location
    cam.rotation_euler = (Vector(target)-Vector(location)).to_track_quat("-Z", "Y").to_euler()
    data.type, data.ortho_scale = "ORTHO", span
    return cam


def studio():
    center = (0, 0, .1295)
    main = camera("全器 · 正面", (.14, -1.2, .317), center, .311)
    camera("炉盖 · 巡猎", (.055, -.78, .255), (0, -.047, .181), .147)
    camera("炉座 · 三龙", (-.41, -.94, .093), (0, 0, .035), .143)
    camera("炉盘 · 错金", (.48, -.85, -.022), (0, -.048, .103), .133)
    camera("后侧 · 孔隙", (-.72, .61, .524), (0, 0, .148), .306)
    scene.camera = main
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 18 if PREVIEW else 72
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.render.resolution_x = 1050 if PREVIEW else 1800
    scene.render.resolution_y = 1400 if PREVIEW else 2400
    studio_lighting(scene, main, center, power=24)
    # A narrower key and grazing rim pick up the ribs of the openwork.
    for name, width, height, energy in (("侧窗主光", .43, .63, 1.08),
                                         ("墙面反光", .72, .85, .54),
                                         ("背侧轮廓光", .51, .63, 2.56)):
        light = bpy.data.lights[name]
        light.size *= width
        light.size_y *= height
        light.energy *= energy
    for node in scene.world.node_tree.nodes:
        if node.type == "BACKGROUND" and node.inputs["Strength"].default_value > 1:
            node.inputs["Strength"].default_value = 1.19
    bpy.ops.mesh.primitive_plane_add(size=25, location=(0, 0, -.0001))
    floor = bpy.context.object
    floor.name = "展台 · 暖灰"
    mat = bpy.data.materials.new("素面 · 哑光")
    mat.diffuse_color = (.55, .524, .48, 1)
    mat.roughness = .95
    floor.data.materials.append(mat)
    configure_preview(scene, main, center, distance=.38, strength=1.25, rotation=1.22)
    save_exhibit(scene, OUT / STEM, build_only="--build-only" in sys.argv)


pedestal()
bowl()
mountain()
hunt()
studio()
