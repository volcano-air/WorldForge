"""Rowan Beck House | An original Arts and Crafts country house, in metres."""
import math
import random
import sys
from math import cos, sin, pi, tau, ceil, sqrt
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

from mathutils import Vector
from shared.blender.exhibit import configure_preview, save_exhibit, studio_world

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene["exhibit_title"] = MODEL_DIR.name
scene["datum"] = "Entrance 0.00 m | landing 3.25 m | ridge 9.50 m"
rng = random.Random(1923)

# Pigments specified as display sRGB. Texture coordinates stay in building metres.
PALETTE = dict(
    oak="925733", dark="482f25", wood="bd8554", cream="f1e4c8", brass="bd873d",
    iron="353737", paper="f8efdb", linen="e1cda8", velvet="617459", blue="285457",
    red="983f35", gold="d8a455", stone="c6b49a", slate="495052", china="ede8d7",
    green="658043", leaf="304b2f", olive="8e9b53", grass="85915a", gravel="c5b18e",
    rose="d05d68", lilac="9581ac", terracotta="aa5539", brick="9f5037", soil="554235",
    glow="ffd196", mirror="bfc9c4", lime="f2e4c8", mortar="b19780", glass="9cbcc2",
    russet="904333", fired="b36342", clinker="713f35", ochre="aa573c", lead="536064",
    clay="8a4938", ember="994e35", plum="734238", tile="804332", reed="63756a",
    sage="a5ad91", mist="bbc8c6", birch="e5cfa3", ground="a1a580")
materials = {}


def material(name):
    if name in materials:
        return materials[name]
    rgb = tuple((int(PALETTE[name][i:i+2], 16) / 255) ** 2.2 for i in (0, 2, 4))
    mat = bpy.data.materials.new("Rowan | " + name)
    materials[name] = mat
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bs = nodes.get("Principled BSDF")
    def setval(key, value):
        bs.inputs[key].default_value = value
    setval("Base Color", (*rgb, 1))
    setval("Roughness", .73)
    if name == "glass":
        setval("Base Color", (.90, .965, .976, 1))
        setval("Roughness", .065)
        setval("Transmission Weight", 1)
        setval("IOR", 1.46)
        # Let daylight through the thin panes without requiring refractive caustics.
        path = nodes.new("ShaderNodeLightPath")
        clear = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        link(path.outputs["Is Shadow Ray"], mix.inputs[0])
        link(bs.outputs[0], mix.inputs[1])
        link(clear.outputs[0], mix.inputs[2])
        link(mix.outputs[0], nodes.get("Material Output").inputs[0])
    elif name == "glow":
        setval("Emission Color", (*rgb, 1))
        setval("Emission Strength", 3.4)
    elif name in ("brass", "iron", "mirror", "lead", "china"):
        setval("Metallic", dict(brass=.87, iron=.64, mirror=1, lead=.54, china=0)[name])
        setval("Roughness", dict(mirror=.08, china=.23, brass=.32).get(name, .51))
    else:
        is_wood = name in ("oak", "dark", "wood", "birch", "cream", "reed")
        fabric = name in ("linen", "velvet", "blue", "red", "gold")
        scale = 3.6 if is_wood else (2.4 if name in ("grass", "ground") else 10)
        tex = nodes.new("ShaderNodeTexCoord")
        tex.location = (-1050, 0)
        v = tex.outputs["Object"]
        if is_wood:
            mapping = nodes.new("ShaderNodeVectorMath")
            mapping.operation = "MULTIPLY"
            mapping.location = (-865, 0)
            mapping.inputs[1].default_value = (.6, 8, 6)
            link(v, mapping.inputs[0])
            v = mapping.outputs[0]
            setval("Roughness", .46)
        if fabric:
            setval("Sheen Weight", .19)
        for coarse in (True, False):
            noise = nodes.new("ShaderNodeTexNoise")
            noise.location = (-630, 230 if coarse else -160)
            noise.inputs["Scale"].default_value = scale if coarse else (390 if fabric else 138)
            noise.inputs["Detail"].default_value = 3.5
            noise.inputs["Roughness"].default_value = .68
            link(v, noise.inputs["Vector"])
            if coarse:
                ramp = nodes.new("ShaderNodeValToRGB")
                ramp.location = (-350, 300)
                span = .20 if name in ("paper", "lime", "cream") else .42
                for el, pos, fac in zip(ramp.color_ramp.elements, (.24, .76), (1-span, 1+span)):
                    el.position = pos
                    el.color = (*(c*fac for c in rgb), 1)
                link(noise.outputs[0], ramp.inputs[0])
                link(ramp.outputs[0], bs.inputs["Base Color"])
            else:
                bump = nodes.new("ShaderNodeBump")
                bump.location = (-265, -140)
                bump.inputs["Strength"].default_value = .22 if is_wood else .39
                bump.inputs["Distance"].default_value = .001 if is_wood or fabric else .0035
                link(noise.outputs[0], bump.inputs["Height"])
                link(bump.outputs[0], bs.inputs["Normal"])
    return mat


# Batch solids by assembly and edge radius, leaving the storeys separately hideable.
batches = {}
collections = {}
section = ""


def group(name):
    global section
    section = name


def solid(mat, pts, faces, bevel=0, smooth=False):
    vs, fs, ids, slots, shading = batches.setdefault((section, bevel), ([], [], [], {}, []))
    offset = len(vs)
    vs.extend(pts)
    slot = slots.setdefault(mat, len(slots))
    for face in faces:
        fs.append(tuple(offset+i for i in face))
        ids.append(slot)
        shading.append(smooth)


FACES = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
         (2, 3, 7, 6), (3, 0, 4, 7)]


def box(mat, center, size, bevel=0, angle=0):
    x, y, z = center
    a, b, c = (t*.5 for t in size)
    co, si = cos(angle), sin(angle)
    solid(mat, [(x+u*co-v*si, y+u*si+v*co, z+w) for w in (-c, c)
                for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))],
          FACES, min(bevel, min(size)*.42))


def rod(mat, a, b, radius, n=10, r2=None):
    axis = Vector(b)-Vector(a)
    if axis.length < 1e-6:
        return
    q = axis.to_track_quat("Z", "Y")
    pts = [Vector(p) + q @ Vector((r*cos(tau*i/n), r*sin(tau*i/n), 0))
           for p, r in ((a, radius), (b, radius if r2 is None else max(.0001, r2))) for i in range(n)]
    fs = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    fs += [(i, (i+1)%n, n+(i+1)%n, i+n) for i in range(n)]
    solid(mat, pts, fs)


def ball(mat, center, radii, n=12):
    x, y, z = center
    a, b, c = radii
    rings = n//2
    pts = [(x, y, z-c)]
    for j in range(1, rings):
        t = pi*j/rings
        pts.extend((x+a*sin(t)*cos(tau*i/n), y+b*sin(t)*sin(tau*i/n), z-c*cos(t)) for i in range(n))
    end = len(pts)
    pts.append((x, y, z+c))
    fs = []
    for i in range(n):
        u, v = 1+i, 1+(i+1)%n
        fs.append((0, v, u))
        for j in range(rings-2):
            fs.append((u, v, v+n, u+n))
            u, v = u+n, v+n
        fs.append((u, v, end))
    solid(mat, pts, fs, smooth=True)


def beam(mat, a, b, w, h=None, bevel=0):
    axis = Vector(b)-Vector(a)
    q = axis.to_track_quat("Z", "Y")
    u, v = w/2, (h or w)/2
    solid(mat, [Vector(p)+q @ Vector((x, y, 0)) for p in (a, b)
                for x, y in ((-u,-v),(u,-v),(u,v),(-u,v))], FACES, bevel)


def prism(mat, polygon, delta):
    # Convex loops, with either winding, extruded along delta.
    v = [Vector(p) for p in polygon]
    if (v[1]-v[0]).cross(v[2]-v[0]).dot(Vector(delta)) < 0:
        v.reverse()
    n = len(v)
    solid(mat, v+[p+Vector(delta) for p in v],
          [tuple(reversed(range(n))), tuple(range(n, 2*n))]
          + [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)])


def assemble():
    for (name, bevel), (vs, fs, ids, slots, shading) in batches.items():
        if name not in collections:
            col = bpy.data.collections.new(name)
            scene.collection.children.link(col)
            collections[name] = col
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vs, [], fs)
        for key in slots:
            mesh.materials.append(material(key))
        mesh.polygons.foreach_set("material_index", ids)
        mesh.polygons.foreach_set("use_smooth", shading)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        collections[name].objects.link(ob)
        if bevel:
            mod = ob.modifiers.new("Hand eased edges", "BEVEL")
            mod.width, mod.segments = bevel, 2
            mod.harden_normals = True
    batches.clear()



class Elevation:
    """Local u follows the facade. Positive depth points into the house."""
    def __init__(self, x, y, angle):
        self.x, self.y, self.a = x, y, angle

    def point(self, u, d, z):
        return (self.x + u*cos(self.a) - d*sin(self.a),
                self.y + u*sin(self.a) + d*cos(self.a), z)

    def block(self, mat, u, d, z, width, depth, height, bevel=0):
        box(mat, self.point(u, d, z), (width, depth, height), bevel, self.a)

    def wall(self, width, base, top, holes, finish, thick=.27, lining="paper"):
        # Sweep each pier separately. The openings go all the way through both skins.
        cuts = [-width/2, width/2]
        for u, w, lo, hi in holes:
            cuts += [u-w/2, u+w/2]
        cuts = sorted(set(cuts))
        for a, b in zip(cuts, cuts[1:]):
            x = (a+b)/2
            spans = [(base, top)]
            for u, w, lo, hi in holes:
                if abs(x-u) < w/2:
                    spans = [(base, lo), (hi, top)]
            for low, high in spans:
                if high <= low+.001:
                    continue
                h, mid = high-low, (high+low)/2
                self.block(finish, x, thick/2, mid, b-a, thick, h)
                if lining:
                    self.block(lining, x, thick+.004, mid, b-a, .008, h)
        if finish != "mortar":
            return
        # Running bond clipped to the jambs. Project the brick faces past the recessed bed.
        for j in range(ceil((top-base)/.081)):
            lo = base+j*.081
            hi = min(lo+.081, top)
            if hi-lo < .014:
                continue
            intervals = [(-width/2, width/2)]
            for u, w, sill, head in holes:
                if lo < head and hi > sill:
                    intervals = [(l, r) for p, q in intervals for l, r in
                                 ((p, min(q,u-w/2)),(max(p,u+w/2),q)) if r-l > .015]
            step = .232
            for a, b in intervals:
                x = a
                while x < b-.009:
                    nxt = min(b, (math.floor(x/step-(j%2)*.5+1e-6)+1+(j%2)*.5)*step)
                    if nxt-x > .015:
                        col = rng.choice(("brick", "brick", "ochre", "russet", "fired", "brick", "clinker"))
                        self.block(col, (x+nxt)/2, -.006, (lo+hi)/2, nxt-x-.009,
                                   rng.uniform(.023, .031), hi-lo-.009)
                    x = nxt

    def window(self, u, w, lo, hi, count, lattice=True):
        h, z = hi-lo, (lo+hi)/2
        B = self.block
        B("stone", u, .061, lo-.041, w+.22, .42, .098, .012)
        B("cream", u, .085, hi-.04, w+.01, .15, .08, .005)
        B("cream", u, .09, lo+.038, w+.01, .145, .075, .005)
        B("dark", u, -.005, hi+.057, w+.20, .19, .114, .006)
        B("oak", u, -.09, hi+.11, w+.26, .052, .044, .005)
        split = hi-min(.45, h*.31)
        B("cream", u, .071, split, w, .155, .066, .004)
        stride = (w-.077)/count
        for j in range(count+1):
            x = u+(j-count/2)*stride
            B("cream", x, .073, z, .076, .155, h, .005)
            if j == count:
                break
            x += stride/2
            for low, high in ((lo+.067,split-.03), (split+.03,hi-.072)):
                B("glass", x, .097, (low+high)/2, stride-.07, .009, high-low)
                for side in (-1, 1):
                    B("reed", x+side*(stride-.096)/2, .066, (low+high)/2,
                      .026, .074, high-low, .003)
            for i in range(1, 3):
                B("cream", x, .061, lo+.07+i*(split-lo-.07)/3, stride-.07, .06, .025, .002)
            B("cream", x, .066, (lo+split)/2, .024, .06, split-lo-.05, .002)
            B("brass", x+(stride-.13)*.48, .164, lo+.46, .026, .043, .112, .004)
            # Leaded diamonds clipped to the opening of each fanlight.
            if lattice:
                a, b = (stride-.11)/2, (hi-split-.104)/2
                for sign in (-1, 1):
                    for k in range(-4, 5):
                        offset = .198*k
                        left, right = max(-a, (-b-offset)/1.32), min(a, (b-offset)/1.32)
                        if right-left > .009:
                            rod("lead", self.point(x+sign*left,.085,hi-.072-b+1.32*left+offset),
                                self.point(x+sign*right,.085,hi-.072-b+1.32*right+offset), .006, 5)

    def doorway(self, u, w, z, exterior=False):
        B = self.block
        for face in ((-.014, .285) if exterior else (-.018, .153)):
            for sign in (-1, 1):
                B("oak", u+sign*(w/2+.014), face, z+1.1, .104, .06, 2.20, .007)
                B("dark", u+sign*(w/2+.058), face-.004, z+1.11, .023, .068, 2.22, .003)
            B("oak", u, face, z+2.215, w+.138, .071, .095, .006)
            B("dark", u, face, z+2.28, w+.23, .098, .045, .005)
        if exterior:
            B("stone", u, .11, z-.01, w+.10, .385, .055, .008)
            B("glass", u, .118, z+2.425, w, .014, .355)
            for i in range(7):
                B("dark", u+w*(i/6-.5), .089, z+2.425, .031, .09, .36)
            B("dark", u, .086, z+2.596, w+.18, .20, .086, .006)
            # Door swung open inside the jamb, complete with applied mouldings and knobs.
            hinge = u-w/2+.058
            B("reed", hinge, .175+w/2, z+1.079, .079, w-.108, 2.15, .009)
            for sign in (-1, 1):
                for j in (-1, 1):
                    for zz in (.55,1.59):
                        B("oak", hinge+sign*.042, .175+w/2+j*w*.208, z+zz,
                          .031, w*.365, .898, .009)
                        B("reed", hinge+sign*.059, .175+w/2+j*w*.208, z+zz,
                          .024, w*.304, .82, .01)
                ball("brass", self.point(hinge+sign*.105,w-.055,z+1.035), (.046,.046,.046))
                rod("brass", self.point(hinge,w-.055,z+1.035),
                    self.point(hinge+sign*.105,w-.055,z+1.035), .022)


def shell():
    group("01 | Stone footings")
    box("slate", (0,0,-.315), (12.93,9.12,.39), .016)
    box("stone", (0,0,-.112), (13.03,9.205,.117), .012)
    for s in (-1,1):
        for j in range(3):
            depth = (1.53 if s < 0 else 0) + .30*(3-j)
            box("stone", (0,s*(4.5+depth/2),-.451+.067*(j+1)),
                ((3.1 if s<0 else 2.1)-j*.11,depth,.134*(j+1)), .015)
    for level, z in enumerate((0, 3.25)):
        top = 6.125 if level else 3.25
        group(("02 | Brick ground floor", "05 | Roughcast upper floor")[level])
        for label, face, length, openings in (
            ("front", Elevation(0,-4.5,0),12.8,
             [(-4.02,2.43,4),(0,1.37,2),(3.90,2.46,4)] if level else
             [(-4.02,3.32,-1),(0,1.32,0),(3.90,2.64,4)]),
            ("rear", Elevation(0,4.5,pi),12.8,
             [(-3.98,2.38,4),(0,1.31,2 if level else 0),(4.04,2.20,3)]),
            ("east", Elevation(6.4,0,pi/2),8.46,
             [(-2.25,1.90,3),(.97,1.08,2)]),
            ("west", Elevation(-6.4,0,-pi/2),8.46,
             [(-2.54,1.99,3),(.14,1.06,2)])):
            holes = []
            for x, w, count in openings:
                lo = z+(.85 if count>0 else 0)
                hi = z+(2.60 if not count else (2.34 if level else 2.49))
                holes.append((x,w,lo,hi))
                if count>0:
                    face.window(x,w,lo,hi,count)
                if count==0:
                    face.doorway(x,w,z,True)
            face.wall(length,z if level else -.055,top,holes,"lime" if level else "mortar")
            if level:
                for zz, h, d, mat in ((3.08,.18,.109,"dark"),(3.192,.048,.156,"oak"),
                                      (5.92,.166,.105,"dark")):
                    face.block(mat,0,-.039,zz,length+.12,d,h,.006)
                for x, w, count in openings:
                    for side in (-1,1):
                        face.block("dark",x+side*(w/2+.072),-.019,4.56,.104,.096,2.72,.004)
                for side in (-1,1):
                    face.block("dark",side*(length/2-.085),-.037,4.558,.174,.143,2.722,.005)
                    for jj in range(2):
                        x = side*(length/2-.135-.145*jj)
                        face.block("stone",x,-.028,2.83,.145,.15,.286,.005)
        group(("03 | Parlour and service rooms", "06 | Bedrooms and landing")[level])
        for sign, doors, cross in ((-1,(-2.65,2.2),.65),(1,(-2.85,2.2),-.35)):
            if sign > 0:
                # The stair lies along this wall. The kitchen opens off the dining room.
                doors = (-2.85,3.65) if level else (-2.85,)
            f = Elevation(sign*1.65+.0675,0,pi/2)
            f.wall(8.45,z,z+2.99 if not level else 6.07,
                   [(u,1.05,z,z+2.20) for u in doors], "paper", .135, None)
            for u in doors:
                f.doorway(u,1.05,z)
            for x in (-.027,.162):
                ends = [-4.22] + [u+d for u in doors for d in (-.58, .58)] + [4.22]
                for a,b in zip(ends[::2],ends[1::2]):
                    f.block("oak",(a+b)/2,x,z+.078,b-a,.055,.156,.004)
            wall = Elevation(sign*3.92,cross-.0675,0)
            hole = [(.18,1.05,z,z+2.20)] if sign==1 and not level else []
            wall.wall(4.44,z,6.07 if level else 2.99,hole,
                      "sage" if sign<0 else "mist",.135,None)
            if hole:
                wall.doorway(.18,1.05,z)
        # Slab and oak planks stop at the stairwell, including the ceiling underneath.
        for x1,x2,y1,y2 in ([(-6.125,6.125,-4.225,4.225)] if not level else [
                (-6.125,-.08,-4.225,4.225),(-.08,1.49,-4.225,-.70),
                (-.08,1.49,3.14,4.225),(1.49,6.125,-4.225,4.225)]):
            thick = .22 if level else .07
            box("paper" if level else "dark",((x1+x2)/2,(y1+y2)/2,z-.032-thick/2),
                (x2-x1,y2-y1,thick))
            rows = ceil((y2-y1)/.195)
            gap = (y2-y1)/rows
            for j in range(rows):
                a = x1
                while a < x2-.01:
                    b = min(a+rng.uniform(1.95,3.25),x2)
                    box(rng.choice(("oak","wood","oak","wood")),
                        ((a+b)/2,y1+(j+.5)*gap,z-.016),(b-a-.002,gap-.002,.032),.002)
                    a = b
        if level:
            box("paper",(0,0,6.07),(12.32,8.60,.14))
        for y in (-4.16,4.16):
            box("cream",(0,y,z+(2.96 if not level else 2.70)),(12.27,.134,.085),.007)
        for x in (-6.08,6.08,-1.765,1.765):
            box("cream",(x,0,z+(2.96 if not level else 2.70)),(.116,8.35,.085),.007)
    group("02 | Canted bay")
    box("stone",(-4.02,-4.40,-.037),(3.32,.48,.074))
    # The polygon is also the continuous seat-height plinth and insulated roof.
    corners = [(-5.76,-4.5),(-5.21,-5.45),(-2.83,-5.45),(-2.28,-4.50)]
    for z,h,mat in ((-.46,.435,"slate"),(-.025,.025,"wood"),(2.49,.13,"cream"),(2.62,.094,"lead")):
        prism(mat,[(x,y,z) for x,y in corners],(0,0,h))
    for (x,y),(a,b) in zip(corners,corners[1:]):
        f = Elevation((x+a)/2,(y+b)/2,math.atan2(b-y,a-x))
        w = math.hypot(b-y,a-x)
        f.wall(w,0,.84,[],"mortar",.17)
        f.window(0,w,.84,2.49,4 if w>2 else 2)
        f.block("lead",0,0,2.65,w+.1,.17,.106,.006)
    for j in range(9):
        box("lead",(-5.15+.282*j,-4.97,2.723),(.022,.92,.026),.005)


def stair():
    group("04 | Oak stair and gallery")
    rise, run = 3.25/18, .27
    start = 3.14-17*run
    for i in range(17):
        y, z = start+run*i, rise*(i+1)
        box("oak",(.723,y+.022,z-rise/2),(1.242,.043,rise))
        box("wood",(.723,y+.124,z-.024),(1.306,.296,.048),.007)
        box("red",(.723,y+.126,z+.003),(.72,.266,.006))
        box("red",(.723,y-.002,z-rise/2),(.72,.009,rise-.01))
        rod("brass",(.32,y+.024,z+.02),(1.13,y+.024,z+.02),.009)
        for x in (.106,1.34):
            for j in range(2):
                offset = j*run/2
                rod("oak",(x,y+offset,z-.052),(x,y+offset,z+.90+j*rise/2),.021,8)
                ball("dark",(x,y+offset,z+.15+j*rise/2),(.032,.032,.058),8)
    for x in (.106,1.34):
        beam("dark",(x,start,.027),(x,3.14,3.25-.15),.108,.194,.008)
        beam("oak",(x,start,1.08),(x,3.14,4.15),.093,.088,.011)
        for y,z in ((start,0),(3.14,3.25)):
            box("oak",(x,y,z+.51),(.136,.136,1.02),.007)
            box("wood",(x,y,z+1.018),(.165,.165,.052),.01)
            ball("dark",(x,y,z+1.105),(.072,.072,.093))
    # Guard the open sides of the first-floor well.
    for a,b in (((-.052,-.68),(-.052,3.14)),((-.052,-.68),(1.47,-.68)),((1.47,-.68),(1.47,3.14))):
        L = math.dist(a,b)
        for z in (3.28,4.17):
            beam("oak",(*a,z),(*b,z),.074,.079,.008)
        for i in range(ceil(L/.132)+1):
            f = i/ceil(L/.132)
            x,y = (a[j]*(1-f)+f*b[j] for j in range(2))
            rod("dark",(x,y,3.30),(x,y,4.16),.019,8)
            rod("oak",(x,y,3.55),(x,y,3.85),.037,8,.024)
    for z in (0,3.25):
        box("blue",(-.835,.17,z+.006),(1.07,6.31,.012))
        for x in (-1.303,-.367):
            box("gold",(x,.17,z+.013),(.031,6.20,.003))
    # Open sliding panels for the upper rooms.
    for side, y, toward in ((1,3.65,-1),(-1,2.2,-1),(1,-2.85,1),(-1,-2.65,1)):
        x = side*1.76
        box("iron",(x,y+.51*toward,5.59),(.08,2.16,.045),.005)
        cy = y+1.077*toward
        box("oak",(x,cy,4.396),(.059,1.06,2.268),.008)
        for j in (-1,1):
            box("brass",(x,cy+j*.375,5.55),(.045,.066,.12))
            for t in (-1,1):
                for h in (3.83,4.94):
                    box("wood",(x+.035*j,cy+t*.225,h),(.019,.395,.946),.009)
            ball("brass",(x+j*.083,cy-toward*.39,4.29),(.046,.046,.046))



GABLES = [(-4.02,2.54,1.14),(3.90,2.27,1.04)]


def roof():
    group("07 | Roof carpentry")
    for s in (-1,1):
        side = 6.4*s
        prism("lime",[(side,-4.5,6.125),(side,4.5,6.125),(side,0,9.50)],(-s*.22,0,0))
        for y in range(-4,5):
            ceiling = 9.47-.75*abs(y)
            box("dark",(side+.015*s,y,(6+ceiling)/2),(.117,.142,ceiling-6))
        for d in (-1,1):
            beam("dark",(side+.025*s,0,6.07),(side+.025*s,d*2.27,7.69),.116,.135)
            beam("dark",(6.79*s,0,9.46),(6.79*s,4.94*d,5.755),.202,.211,.007)
            beam("cream",(6.893*s,0,9.52),(6.893*s,4.94*d,5.815),.043,.068,.004)
    for x,w,pitch in GABLES:
        peak = 6.125+pitch*(w-.24)
        prism("lime",[(x-w+.24,-4.59,6.125),(x+w-.24,-4.59,6.125),(x,-4.59,peak)],(0,.29,0))
        box("dark",(x,-4.609,6.121),(2*w-.38,.146,.176),.005)
        for k in range(-3,4):
            dx = .52*k
            h = peak-6.17-pitch*abs(dx)
            box("dark",(x+dx,-4.62,6.16+h/2),(.126,.121,h))
        for d in (-1,1):
            beam("dark",(x+d*.21,-4.66,6.14),(x+d*1.22,-4.66,peak-1.22*pitch),.11,.125)
            beam("dark",(x,-5.10,peak-.049),(x+d*w,-5.10,peak-w*pitch-.049),.186,.24,.008)
            beam("cream",(x,-5.205,peak+.011),(x+d*w,-5.205,peak-w*pitch+.011),.052,.061,.004)
        rod("dark",(x,-5.10,peak-.457),(x,-5.10,peak+.27),.074,8)
        ball("oak",(x,-5.10,peak+.314),(.086,.086,.113))
        box("oak",(x,-4.711,6.77),(.76,.10,.83),.008)
        box("iron",(x,-4.767,6.77),(.64,.038,.728))
        for k in range(9):
            box("reed",(x,-4.804,6.454+.079*k),(.613,.063,.039),.005)
    group("08 | Rosemary plain tiles")
    def courses(length, bounds, point):
        # At each valley the last tile in a course is cut to the intersecting plane.
        rows = ceil(length/.133)
        for row in range(rows):
            u, v = row*length/rows, (row+1)*length/rows
            for a,b in bounds((u+v)/2):
                if b-a < .012:
                    continue
                prism("dark",[point(u,a,-.11),point(u,b,-.11),
                              point(v,b,-.11),point(v,a,-.11)],(0,0,.118))
                k = a
                while k < b-.012:
                    t = min(b,k+(.113 if k==a and row%2 else .226))
                    if t-k>.009:
                        lift = rng.uniform(.032,.044)
                        pts = [point(u,k,.017),point(u,t-.005,.017),
                               point(v,t-.005,lift),point(v,k,lift)]
                        prism(rng.choice(("clay","clay","tile","tile","ember","plum")),pts,(0,0,-.021))
                    k = t
    def intervals(y):
        spans = []
        start = -6.89
        for x,w,p in GABLES:
            r = min(w,max(0, w-.24+(y-4.5)*.75/p))
            if r:
                spans.append((start,x-r))
                start = x+r
        return spans+[(start,6.89)]
    for s in (-1,1):
        courses(4.93, intervals if s < 0 else lambda t:[(-6.89,6.89)],
                lambda u,v,h:(v,s*u,9.50-.75*u+h))
    for i in range(42):
        x = -6.92+i*.33
        rod("terracotta",(x,0,9.508),(x+.328,0,9.508),.137,12)
    for x,w,p in GABLES:
        peak = 6.125+(w-.24)*p
        end = (peak-9.5)/.75
        for s in (-1,1):
            courses(w,lambda u:[(-5.22,end-u*p/.75)],
                    lambda u,v,h:(x+s*u,v,peak-p*u+h))
            beam("lead",(x,end,peak+.052),(x+s*w,end-w*p/.75,peak-w*p+.052),.158,.074)
        count = ceil((5.24+end)/.33)
        for j in range(count):
            step = (5.24+end)/count
            rod("terracotta",(x,-5.24+step*j,peak),(x,-5.242+step*(j+1),peak),.134,12)


def chimneys():
    group("09 | Stacks, flaunching and pots")
    for s,y,h in ((-1,-1.90,9.95),(1,2.60,9.30)):
        x = s*6.36
        box("brick",(x,y,2.40),(.615,1.37,5.70))
        box("stone",(x,y,5.27),(.69,1.46,.17),.01)
        box("brick",(x,y,(h+5.30)/2),(.59,1.18,h-5.30))
        for j in range(int((h+.39)/.094)):
            z = -.39+j*.094
            w = 1.37 if z < 5.25 else 1.18
            for k in range(5):
                box(rng.choice(("brick","russet","ochre")),(x+s*.30,y+(k-2)*w/5,z),
                    (.041,w/5-.009,.085))
        for dz,w in ((-.46,.71),(-.31,.76),(-.17,.80),(-.018,.85)):
            box("russet",(x,y,h+dz),(w,w+.57,.123),.008)
        for k in (-1,0,1):
            pos = x,y+k*.403
            rod("terracotta",(*pos,h),(*pos,h+.64),.162,16,.126)
            for dz,r in ((.14,.17),(.53,.155),(.65,.164)):
                rod("fired",(*pos,h+dz-.044),(*pos,h+dz+.025),r,16)
            rod("iron",(*pos,h+.675),(*pos,h+.679),.115,16)


def porch():
    group("10 | Porch, brackets and rainwater goods")
    for s in (-1,1):
        x = 1.13*s
        box("brick",(x,-5.86,.34),(.45,.45,.78),.012)
        box("stone",(x,-5.86,.77),(.52,.52,.113),.012)
        box("dark",(x,-5.86,1.624),(.194,.194,1.68),.007)
        box("oak",(x,-5.86,2.369),(.291,.291,.127),.007)
        beam("dark",(x,-5.86,1.73),(.51*s,-5.86,2.385),.131,.136,.005)
        beam("dark",(x,-5.86,1.73),(x,-5.16,2.385),.131,.136,.005)
        box("dark",(x,-5.2,2.414),(.187,1.86,.16),.008)
        beam("dark",(0,-6.122,3.57),(s*1.48,-6.122,2.37),.136,.154,.006)
        for i in range(12):
            a,b = 1.49*i/12,1.49*(i+1)/12
            for j in range(9):
                y = -6.224+j*.201
                prism(rng.choice(("tile","clay","ember")),[(s*t,v,3.64-.81*t)
                      for t,v in ((a,y),(a,y+.197),(b,y+.197),(b,y))],(0,0,-.084))
        for y in (-4.39,4.39):
            rod("iron",(s*6.49,y,-.37),(s*6.49,y,5.735),.057,10)
            for z in (.13,2.81,5.27):
                rod("lead",(s*6.49,y,z),(s*6.49,y,z+.068),.072)
            rod("iron",(s*6.49,y,5.59),(s*6.49,math.copysign(4.94,y),5.81),.057,10)
    box("dark",(0,-5.912,2.44),(2.72,.216,.16),.008)
    box("oak",(0,-5.924,2.96),(.128,.182,1.09),.005)
    for s in (-1,1):
        beam("oak",(0,-5.924,2.51),(s*.595,-5.924,3.044),.098,.131)
    rod("terracotta",(0,-6.25,3.64),(0,-4.52,3.64),.096)
    for y,spans in ((4.94,[(-6.88,6.88)]),(-4.94,[(-6.84,-6.55),(-1.48,1.70),(6.15,6.88)])):
        for a,b in spans:
            rod("iron",(a,y,5.76),(b,y,5.76),.081,12)



def furnish():
    floor = 0
    bindings = ('red', 'gold', 'dark', 'velvet', 'blue', 'oak')

    def B(m, x, y, h, a, b, c, edge=0):
        box(m, (x, y, floor+h), (a, b, c), edge)

    def V(m, x, y, lo, hi, r, top=None):
        rod(m, (x, y, floor+lo), (x, y, floor+hi), r, 16, top)

    def E(m, x, y, h, a, b, c):
        ball(m, (x, y, floor+h), (a, b, c), 16)

    def table(x, y, w, d, h, mat='oak'):
        B(mat, x,y,h-.027, w,d,.054,.012)
        B('dark', x,y,h-.098,w-.114,d-.114,.09,.006)
        for u in (x-w/2+.08,x+w/2-.08):
            for v in (y-d/2+.08,y+d/2-.08):
                V(mat,u,v,0,h-.07,.023,.04)
                for z in (.07,h-.17):
                    E(mat,u,v,z,.044,.044,.036)

    def chair(x,y,s):
        table(x,y,.46,.45,.428)
        B('velvet',x,y,.456,.435,.419,.06,.026)
        for a in (-.2,.2):
            V('oak',x+a,y+s*.202,.42,.96,.021)
        for i in range(-2,3):
            B('oak',x+i*.068,y+s*.202,.68,.036,.023,.415,.007)
        B('oak',x,y+s*.202,.911,.445,.04,.09,.01)

    def flowers(x,y,h):
        V('china',x,y,h,h+.16,.066,.04)
        E('blue',x,y,h+.08,.082,.082,.074)
        V('brass',x,y,h+.15,h+.17,.047)
        for i in range(9):
            u,v = x+.125*math.cos(2.4*i),y+.125*math.sin(2.4*i)
            z = floor+h+.32+.036*(i%4)
            rod('green',(x,y,floor+h+.152),(u,v,z),.004,6)
            ball(('red','paper','gold')[i%3],(u,v,z),(.045,.041,.041),8)

    def lamp(x,y,h):
        V('brass',x,y,h,h+.025,.105,.082)
        V('brass',x,y,h+.02,h+.41,.014)
        E('blue',x,y,h+.138,.091,.091,.122)
        V('glow',x,y,h+.302,h+.507,.182,.102)
        for a,b in ((.30,.184),(.504,.105)):
            V('gold',x,y,h+a,h+a+.012,b)

    def rug(x,y,w,d,m):
        for i,(mat,k) in enumerate(((m,0),('gold',.05),('blue',.085),('gold',.23),(m,.26))):
            B(mat,x,y,.002+i*.0017,w-k,d-k,.004)
        for s in (-1,1):
            for j in range(12):
                u = (j-5.5)*(w-.27)/12 + x
                box('linen',(u,y+s*(d/2-.08),floor+.009),(.046,.046,.004),0,.7854)

    def cabinet(x,y,w,h,side,mat='oak',d=.43,count=2):
        B(mat,x,y,h/2,w,d,h,.013)
        B('dark',x,y,h-.02,w+.05,d+.032,.04,.009)
        for i in range(count):
            u = x+w*((i+.5)/count-.5)
            v = y+side*d/2
            B(mat,u,v+side*.012,h/2,w/count-.021,.026,h-.12,.008)
            B(mat,u,v+side*.028,h/2,w/count-.112,.012,h-.226,.004)
            E('brass',u+.11,v+side*.06,h*.61,.022,.027,.022)

    group('Drawing room and tiled inglenook')
    B('slate',-5.718,-1.9,.034,.785,2.03,.068,.012)
    B('iron',-6.04,-1.9,.47,.147,1.23,.82)
    B('oak',-5.924,-1.9,1.04,.38,1.91,.32,.015)
    B('dark',-5.866,-1.9,1.239,.514,2.04,.083,.016)
    for i in range(-5,6):
        B('blue' if i%2 else 'velvet',-5.747,-1.9+i*.125,.885,.04,.119,.117,.006)
    for s in (-1,1):
        y = -1.9+s*.803
        B('oak',-5.91,y,.51,.41,.314,.88,.01)
        for z in (.148,.911):
            B('dark',-5.876,y,z,.48,.35,.146,.012)
        for j in range(4):
            V('oak',-5.696,y+(j-1.5)*.064,.204,.85,.024)
        for j in range(6):
            B('blue' if j%2 else 'velvet',-5.752,y-s*.211,.13+j*.126,.085,.116,.12,.006)
        V('brass',-5.86,y,1.28,1.314,.072,.044)
        V('brass',-5.86,y,1.313,1.505,.023)
        V('paper',-5.86,y,1.505,1.682,.028)
        E('glow',-5.86,y,1.708,.013,.013,.033)
    B('dark',-6.053,-1.9,1.899,.092,1.283,1.02,.012)
    B('brass',-6,-1.9,1.899,.019,1.176,.93)
    B('mirror',-5.983,-1.9,1.899,.018,1.128,.882)
    for j in range(3):
        rod('dark',(-5.84+j*.074,-2.32,.169),(-5.84+j*.074,-1.48,.169),.056)
        E('glow',-5.805,-2.15+j*.249,.305,.064,.083,.117+.032*j)
    for j in range(-6,7):
        V('iron',-5.584,-1.9+j*.078,.07,.31,.012)
    for z in (.101,.293):
        B('iron',-5.584,-1.9,z,.03,1.018,.031)
    rug(-3.99,-1.84,2.48,3.33,'red')
    table(-4.04,-1.763,1.362,.692,.421)
    flowers(-4.39,-1.821,.421)
    for i in range(3):
        B(bindings[i],-3.733,-1.726,.441+i*.04,.25,.322,.04,.004)
    B('dark',-3.94,-.116,.16,2.396,.832,.32,.035)
    B('velvet',-3.94,.236,.631,2.36,.236,.77,.082)
    for j in range(-1,2):
        x = -3.94+j*.688
        B('velvet',x,-.222,.397,.68,.694,.19,.072)
        B('velvet',x,.051,.742,.68,.243,.531,.084)
        E('gold',x,-.071,.762,.015,.01,.015)
        if j:
            B('gold' if j<0 else 'red',x,-.169,.685,.397,.175,.38,.073)
            B('oak',-3.94+j*1.13,-.131,.501,.188,.915,.397,.05)
            B('dark',-3.94+j*1.13,-.131,.703,.198,.945,.061,.022)
    table(-2.32,-.116,.562,.581,.618)
    lamp(-2.32,-.116,.618)
    table(-4.46,-3.865,1.53,.381,.768)
    flowers(-4.78,-3.865,.768)

    group('Library')
    B('oak',-4.09,.937,1.12,3.434,.34,2.24,.012)
    for i in range(6):
        h = .152+i*.333
        B('dark',-4.09,1.11,h,3.521,.133,.043,.008)
        for j in range(42):
            x = -5.63+j*.075
            t = .198+((j*3+i*7)%11)*.008
            B(bindings[(i+j*j+j//4)%6],x,1.118,h+.022+t/2,.071,.096,t,.004)
            B('gold',x,1.168,h+.067,.064,.006,.013)
    table(-4,3.65,1.874,.78,.76)
    chair(-4,2.994,-1)
    lamp(-4.65,3.7,.76)
    B('paper',-4,3.564,.767,.37,.253,.014)
    rug(-4,2.441,2.52,1.586,'blue')

    group('Refectory')
    table(4.063,-2.438,2.153,.968,.763)
    for s in (-1,1):
        for i in (-1,0,1):
            x = 4.063+i*.721
            chair(x,-2.438+s*.768,s)
            V('china',x,-2.438+s*.319,.763,.784,.094,.133)
            V('china',x+.224,-2.438+s*.218,.763,.867,.037,.046)
    B('red',4.063,-2.438,.766,2.154,.262,.006)
    flowers(4.063,-2.438,.769)
    cabinet(2.52,-.744,1.32,.85,-1)
    E('china',2.52,-.744,.92,.22,.156,.094)

    group('Kitchen and range')
    cabinet(4.024,3.867,3.846,.849,-1,'velvet',.608,7)
    cabinet(2.578,.18,1.431,2.317,1,'cream',.59)
    B('stone',4.024,3.867,.874,3.953,.674,.05,.008)
    B('china',3.965,3.827,.911,.758,.48,.06,.024)
    B('slate',3.965,3.827,.941,.657,.367,.015,.007)
    V('brass',3.965,4.091,.899,1.217,.016)
    B('brass',3.965,3.981,1.207,.033,.22,.035)
    flowers(2.416,3.893,.899)
    B('iron',5.737,1.55,.459,.693,1.43,.918,.044)
    for s in (-1,1):
        y = 1.55+s*.347
        V('slate',5.721,y,.918,.946,.254)
        B('blue',5.382,y,.414,.032,.637,.536,.014)
        B('brass',5.342,y,.61,.056,.43,.037,.013)
    table(3.937,1.88,1.297,.832,.91)
    B('wood',3.937,1.88,.926,.472,.322,.032,.011)

    group('Bedrooms')
    floor = 3.25

    def bed(x,y,w,m):
        B('dark',x,y,.181,w+.05,2.083,.362,.022)
        B('oak',x,y+1.041,.627,w+.08,.089,1.25,.014)
        B('dark',x,y+1.041,1.262,w+.166,.13,.046,.016)
        for side in (-1,1):
            u=x+side*w/2
            for j,h in ((1,1.34),(-1,.651)):
                V('oak',u,y+j*1.041,0,h,.043)
                E('brass',u,y+j*1.041,h,.061,.061,.061)
            if w > 1.2:
                table(x+side*(w/2+.352),y+.696,.47,.48,.587)
                lamp(x+side*(w/2+.352),y+.696,.587)
        B('linen',x,y,.46,w,1.997,.217,.076)
        B(m,x,y-.241,.57,w+.014,1.528,.122,.049)
        B('linen',x,y+.449,.623,w+.021,.181,.056,.022)
        B('gold',x,y-.775,.634,w+.024,.295,.029,.012)
        for i in ((0,) if w < 1.2 else (-1,1)):
            B('paper',x+i*w/4,y+.749,.636,.714,.397,.162,.074)
        for i in range(-2,3):
            B('wood',x+i*w/5,y+.989,.991,.148,.022,.343,.007)

    bed(-4.609,-.622,1.68,'blue')
    cabinet(-2.54,.2,1.195,2.137,-1,'oak',.548)
    rug(-4.17,-2.768,2.665,1.575,'red')
    bed(4.532,-1.618,1.592,'velvet')
    cabinet(2.547,-.799,1.114,2.146,-1,'cream',.565)
    rug(4.176,-3.172,2.953,1.268,'blue')
    group('Nursery')
    bed(-5.309,2.803,1.0,'red')
    table(-3.497,3.734,1.54,.692,.715)
    chair(-3.451,3.071,-1)
    lamp(-2.992,3.744,.715)
    cabinet(-3.229,1.089,2.22,.74,1,'cream',.52,3)
    for i in range(5):
        B(bindings[i],-3.517+i*.096,1.08,.786,.089,.089,.092,.009)
    rug(-3.51,2.285,1.934,1.197,'blue')

    group('Bath and WC')
    cabinet(3.411,.151,1.93,.822,1,'velvet',.579,3)
    B('stone',3.411,.151,.851,1.99,.62,.058,.012)
    E('china',3.411,.18,.911,.336,.223,.114)
    E('slate',3.411,.18,1.003,.201,.135,.026)
    V('brass',3.411,-.082,.88,1.17,.014)
    B('brass',3.411,-.004,1.157,.036,.172,.03)
    B('oak',3.411,-.206,1.701,.942,.091,.949,.022)
    B('mirror',3.411,-.153,1.701,.861,.022,.877,.01)
    B('china',5.887,1.28,.466,.281,.51,.903,.036)
    E('china',5.531,1.28,.258,.297,.211,.232)
    V('china',5.536,1.28,.015,.244,.173)
    B('oak',5.509,1.28,.489,.491,.393,.046,.022)
    for dx in (-.659,.659):
        for dy in (-.266,.266):
            V('brass',4.41+dx,3.52+dy,0,.212,.037,.064)
    B('china',4.41,3.52,.219,1.81,.817,.181,.063)
    for s in (-1,1):
        B('china',4.41+s*.882,3.52,.444,.117,.842,.462,.051)
        B('china',4.41,3.52+s*.39,.444,1.767,.114,.462,.049)
    V('brass',5.469,3.52,0,.841,.027)
    B('brass',5.291,3.52,.827,.386,.071,.058,.018)
    rug(4.18,2.441,1.552,.718,'velvet')

def garden():
    rng = random.Random(1908)
    pick, rand = rng.choice, rng.uniform
    tau = math.tau

    def radial(p, angle, length, rise):
        return (p[0]+math.cos(angle)*length, p[1]+math.sin(angle)*length, p[2]+rise)

    group('Grounds | Yorkstone and gravel')
    box('soil', (0, -.25, -.69), (23.6, 21.5, .36), .06)
    box('grass', (0, -.25, -.465), (23.58, 21.48, .09), .02)
    box('gravel', (0, -8.965, -.416), (2.28, 4.07, .036))
    for i in range(8):
        split = pick([-.3, -.1, .16, .35])
        for lo, hi in ((-.91, split), (split, .91)):
            box(pick(['stone', 'stone', 'gravel']), ((lo+hi)/2, -10.745+i*.507, -.39),
                (hi-lo-.018, .49, .054), .011)
    for x in (-1.07, 1.07):
        for i in range(12):
            box('brick', (x, -10.83+.338*i, -.385), (.11, .328, .077), .009)

    group('Grounds | Terrace and oak settle')
    box('gravel', (2.1, 6.15, -.411), (7.5, 3.3, .042))
    for j in range(6):
        for i in range(10):
            x = -1.275 + i*.75
            if j < 2 and abs(x) < 1.38:
                continue
            box(pick(['stone', 'gravel']), (x, 4.775+j*.55, -.386), (.73, .534, .055), .012)
    for i in range(4):
        box('stone', (-1.275+i*.75, 5.5, -.386), (.73, .19, .055), .01)
    for x in (2.24, 3.92):
        for y in (7.03, 7.51):
            box('oak', (x, y, -.125), (.078, .078, .48), .008)
        rod('oak', (x, 7.51, .09), (x, 7.60, .62), .05, 8)
        box('oak', (x, 7.27, .082), (.095, .64, .067), .01)
    for i in range(5):
        box('wood', (3.08, 7.032+.106*i, .13), (1.94, .095, .04), .009)
    for i in range(13):
        rod('oak', (2.36+.12*i, 7.51, .18), (2.36+.12*i, 7.589, .576), .027, 8)
    box('oak', (3.08, 7.595, .595), (1.95, .088, .115), .016)

    group('Grounds | Open wicket and coping')
    for s in (-1, 1):
        for i in range(3):
            x = s*(1.31+5.05*i)
            box('brick', (x, -10.28, .155), (.45, .45, 1.15), .012)
            box('stone', (x, -10.28, .74), (.52, .52, .094), .015)
            box('stone', (x, -10.28, .83), (.41, .41, .09), .012)
            if not i:
                rod('stone', (x, -10.28, .86), (x, -10.28, .963), .115, 12, .075)
                ball('stone', (x, -10.28, 1.045), (.123, .123, .123), 10)
        for i in range(2):
            x = s*(3.835+5.05*i)
            box('brick', (x, -10.28, -.133), (4.60, .254, .574))
            for j in range(10):
                box('stone', (x+s*(j-4.5)*.46, -10.28, .191), (.451, .322, .083), .01)
        # Fold each leaf inwards against its own border.
        for i in range(8):
            y = -10.23+i*.135
            h = .843 + .082*math.cos(i*math.pi/7)
            box('oak', (s*1.01, y, -.295+h/2), (.044, .09, h), .007)
            rod('oak', (s*1.01, y, h-.297), (s*1.01, y, h-.225), .05, 4, .008)
        for z in (-.195, .325):
            box('dark', (.96*s, -9.755, z), (.061, 1.055, .087), .008)
            box('iron', (.92*s, -10.06, z), (.025, .51, .055), .006)
        rod('oak', (.961*s, -10.218, -.154), (.961*s, -9.3, .286), .037, 6)
        for j in range(30):
            y = -9.64 + j*.668
            z = .225 + .22*math.sin(j*.12)
            box('leaf', (11.39*s, y, z-.316), (.63, .69, z+.775), .085)
            for k in range(3):
                ball(pick(['leaf', 'green']), (11.30*s, y+.185*(k-1), 1.5*z+.02),
                     (rand(.32, .415), .256, rand(.16, .27)), 8)
    box('leaf', (0, 10.084, .246), (22.7, .654, 1.332), .08)
    for i in range(56):
        ball(pick(['leaf', 'green']), (-11+i*.40, 10, .91), (.46, .36, rand(.16, .29)), 8)

    group('Grounds | Borders of lavender and roses')

    def border(x, y, h, flower):
        for i in range(6):
            a = tau*i/6 + rand(-.28, .28)
            base = radial((x, y, -.416), a, rand(.025, .174), 0)
            ball(pick(['leaf', 'green', 'olive']), radial(base, a, .04, h*.285),
                 (rand(.09, .144), rand(.095, .151), h*.31), 8)
            bud = radial(base, a, rand(.01, .10), h*rand(.64, 1.17))
            rod('green', base, bud, .009, 5, .004)
            if flower == 'lilac':
                ball(flower, bud, (.027, .027, rand(.055, .108)), 6)
            else:
                for j in range(3):
                    ball(flower, radial(bud, 2.0944*j, .032, 0), (.046, .047, .04), 6)
                ball('gold', radial(bud, 0, 0, .033), (.024, .024, .02), 6)

    for s in (-1, 1):
        for i in range(7):
            border(s*rand(1.52, 1.695), -8.93+i*.436, rand(.34, .56), 'lilac')
        for i in range(14):
            x = s*(1.96+.39*i)
            y = -5.38 if s == 1 else -6.02
            border(x, y+rand(-.18, .18), rand(.5, .98), pick(['rose', 'paper', 'rose']))
            if i%2:
                border(x, y-.55, rand(.26, .415), 'lilac')
        for i in range(18):
            border(s*rand(7.11, 7.43), -4.97+i*.558, rand(.54, 1.15),
                   pick(['rose', 'lilac', 'paper']))
        for i in range(12):
            border(s*(2.02+i*.74), -9.688, rand(.345, .62), pick(['paper','lilac']))

    group('Grounds | Orchard')
    for x, y, height in ((-8.88, 5.6, 5.9), (8.75, 7, 6.63), (-9.14, -2.26, 4.93)):
        p = (x, y, -.43)
        for i in range(5):
            a = i*2.4
            q = radial(p, a, .113, height*.15)
            rod('dark', p, q, .197-.026*i, 9, .159-.024*i)
            for k in range(3):
                b = a + k*2.07
                r = radial(q, b, rand(.41, .89), height*rand(.072, .157))
                rod('dark', q, r, .088-.012*i, 8, .041)
                for j in range(4):
                    c = b + j*.72 - 1.08
                    end = radial(r, c, rand(.28, .74), height*rand(.063, .146))
                    rod('oak', r, end, .036, 6, .011)
                    for t in range(7):
                        leaf = radial(end, t*2.4, rand(.04, .405), rand(-.17, .28))
                        ball(pick(['olive', 'green', 'leaf'] if i < 3 else ['olive', 'green']),
                             leaf, (rand(.25,.49), rand(.23,.47), rand(.25,.47)), 8)
            p = q

def photography():
    group("11 | Pendants")
    lights = []
    for i,z in enumerate((0,3.25)):
        for x, y in ((-4,-1.81),(-4,2.54),(4,-2.32),(4,1.83),(-.48,-2.24),(-.72,2.01)):
            ceiling = 6.00 if i else 2.998
            h = ceiling-.448
            rod("brass",(x,y,ceiling-.036),(x,y,ceiling),.098,16)
            rod("dark",(x,y,h),(x,y,ceiling),.015)
            rod("brass",(x,y,h),(x,y,h+.122),.089,12,.044)
            ball("glow",(x,y,h-.117),(.165,.165,.16),16)
            rod("brass",(x,y,h-.166),(x,y,h-.15),.163,16)
            lights.append(((x,y,h-.351), 84 if abs(x)>1 else 46))
    group("Backdrop | Meadow")
    box("ground",(0,0,-.564),(500,500,.21))
    assemble()
    studio_world(scene,strength=2.15)
    for node in scene.world.node_tree.nodes:
        if node.type=="BACKGROUND":
            node.inputs[0].default_value = (.48,.64,.81,1) if node.location.y==0 else (.63,.79,.93,1)
            node.inputs[1].default_value = .71 if node.location.y==0 else 1.85
    studio = bpy.data.collections.new("12 | Light and viewpoints")
    scene.collection.children.link(studio)

    def light(name, typ, pos, energy, rgb, size):
        lamp = bpy.data.lights.new(name,typ)
        lamp.energy, lamp.color = energy, rgb
        if typ=="POINT":
            lamp.shadow_soft_size = .41
        if typ=="SUN":
            lamp.angle = math.radians(6.2)
        if typ=="AREA":
            lamp.shape, lamp.size = "DISK", size
        ob = bpy.data.objects.new(name,lamp)
        studio.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector((0,0,2))-ob.location).to_track_quat("-Z","Y").to_euler()
    light("Afternoon", "SUN", (8,-16,18),3.92,(1,.825,.62),0)
    light("West sky", "AREA",(-13,-8,12),2650,(.78,.86,1),14)
    light("Garden light","AREA",(0,13,13),2800,(1,.89,.72),11)
    for pos, watts in lights:
        light("Opaline", "POINT",pos,watts,(1,.778,.535),0)

    def camera(name, pos, target, lens):
        data = bpy.data.cameras.new(name)
        data.lens, data.sensor_fit = lens, "HORIZONTAL"
        data.clip_start, data.clip_end = .035, 550
        ob = bpy.data.objects.new(name,data)
        studio.objects.link(ob)
        ob.location = pos
        ob.rotation_euler = (Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
        return ob

    scene.camera = camera("01 | Gate", (12.60,-29.20,8.96),(0,-.72,3.69),45)
    camera("02 | Drawing room", (-1.98,-3.94,1.48),(-4.68,-1.62,1.17),22)
    camera("03 | Stair", (-.43,-3.83,1.59),(.26,1,1.83),19)
    camera("04 | Landing", (-1.08,3.85,4.82),(.25,-1.3,4.44),18)
    camera("05 | Bedroom", (-1.92,-3.86,4.76),(-4.48,-.52,4.23),22)
    camera("06 | Terrace", (-16,24,9),(0,0,3.18),39)
    camera("07 | Porch", (-4.58,-13.72,2.2),(-.85,-4.51,2.46),39)
    camera("08 | Kitchen", (2.07,.86,1.6),(4.51,2.32,1.23),18)
    configure_preview(scene, scene.camera, (0,0,3.7), distance=28, strength=1.19, rotation=.95)
    scene.render.engine = "CYCLES"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 3
    scene.cycles.transmission_bounces = 6
    scene.cycles.caustics_reflective = scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 5
    scene.cycles.use_denoising = True
    preview = "--preview" in sys.argv
    scene.cycles.samples = 8 if preview else 48
    scene.render.resolution_x, scene.render.resolution_y = (960,640) if preview else (2400,1600)


def build():
    shell()
    stair()
    roof()
    chimneys()
    porch()
    furnish()
    garden()
    photography()
    save_exhibit(scene, OUT / MODEL_DIR.name, build_only="--build-only" in sys.argv)


if __name__ == "__main__":
    build()

