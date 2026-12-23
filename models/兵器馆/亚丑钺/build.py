"""WorldForge / 兵器馆 / 亚丑钺
Nonfunctional artistic digital exhibit of a Shang ritual bronze.
Arbitrary exhibition units; no physical scale, manufacturing or attachment
engineering. All forms, ornament and materials are script-generated.
"""

import sys
from math import pi, sin, cos
from pathlib import Path

# 直接运行时由仓库入口启动 Blender，在 Blender 内继续构建。
MODEL_DIR = Path(__file__).resolve().parent
PROJECT = next((p for p in MODEL_DIR.parents if (p / "shared" / "blender" / "launcher.py").is_file()), None)
if PROJECT is None:
    raise SystemExit("请保留 WorldForge 仓库目录及 shared/blender/launcher.py。")
sys.path.insert(0, str(PROJECT))

try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:]))

import bmesh
import numpy as np
from mathutils import Vector

from shared.blender.exhibit import configure_preview, save_exhibit, studio_lighting

OUT = PROJECT / "output" / MODEL_DIR.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
RESTORED = "--restored" in sys.argv
PREVIEW = "--preview" in sys.argv
STEM = f"{MODEL_DIR.name}-{'复原版' if RESTORED else '现存版'}"

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
for m in list(bpy.data.materials): bpy.data.materials.remove(m)
for im in list(bpy.data.images):
    if im.type != 'RENDER_RESULT': bpy.data.images.remove(im)
scene = bpy.context.scene
scene.unit_settings.system = 'NONE'
scene['visual_variant'] = 'conjectural intact ritual bronze' if RESTORED else 'present-day ritual bronze'

# Multi-scale patina; no photographs, image maps or baked textures.
def principled_shader(material):
    """Find the shader by its API type, independent of display language."""
    tree = material.node_tree
    if tree is None:
        material.use_nodes = True
        tree = material.node_tree
    nodes = tree.nodes
    shader = next((n for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    if shader is None:
        shader = nodes.new("ShaderNodeBsdfPrincipled")
    output = next((n for n in nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
    if output is None:
        output = nodes.new("ShaderNodeOutputMaterial")
    surface = next(s for s in output.inputs if s.identifier == "Surface")
    if not any(link.from_node == shader for link in surface.links):
        tree.links.new(shader.outputs[0], surface)
    return shader


def bronze_material():
    m=bpy.data.materials.new('Ceremonial bronze / restored' if RESTORED else 'Ancient bronze / layered patina')
    if bpy.app.version < (5,0,0): m.use_nodes=True
    m.diffuse_color=(.29,.19,.10,1) if RESTORED else (.08,.18,.115,1)
    p=principled_shader(m);n=m.node_tree.nodes;l=m.node_tree.links
    coords=n.new('ShaderNodeTexCoord')
    def noise(scale,detail=3,rough=.65):
        a=n.new('ShaderNodeTexNoise');a.inputs['Scale'].default_value=scale;a.inputs['Detail'].default_value=detail;a.inputs['Roughness'].default_value=rough
        l.new(coords.outputs['Object'],a.inputs['Vector']);return a
    def ramp(source,stops):
        r=n.new('ShaderNodeValToRGB');c=r.color_ramp
        c.elements[0].position=stops[0][0];c.elements[0].color=(*stops[0][1],1)
        c.elements[1].position=stops[-1][0];c.elements[1].color=(*stops[-1][1],1)
        for at,col in stops[1:-1]:c.elements.new(at).color=(*col,1)
        l.new(source,r.inputs[0]);return r.outputs[0]
    big=noise(1.65,5.0,.76);medium=noise(13.,4.0,.77);micro=noise(155.,2.8,.69)
    mix=n.new('ShaderNodeMixRGB');mix.blend_type='MIX';mix.inputs[0].default_value=.23
    l.new(big.outputs['Fac'],mix.inputs[1]);l.new(medium.outputs['Fac'],mix.inputs[2])
    if RESTORED:
        # Artistic exposed bronze: muted copper-brown, not painted gold.
        color=ramp(mix.outputs[0],[(.15,(.19,.106,.053)),(.35,(.262,.156,.079)),(.52,(.34,.214,.108)),(.66,(.39,.261,.139)),(.9,(.45,.324,.184))])
        roughlo,roughhi=.29,.42;metlo,methi=.91,.98
    else:
        color=ramp(mix.outputs[0],[(.1,(.012,.017,.013)),(.35,(.035,.034,.021)),(.43,(.045,.058,.041)),(.48,(.046,.082,.063)),(.54,(.039,.095,.079)),(.59,(.074,.129,.097)),(.64,(.085,.073,.043)),(.71,(.20,.124,.06)),(.92,(.21,.13,.052))])
        roughlo,roughhi=.40,.67;metlo,methi=.44,.77
    grain=ramp(micro.outputs['Fac'],[(.18,(.52,.49,.43)),(.50,(.91,.90,.82)),(.82,(1,1,.93))])
    cm=n.new('ShaderNodeMixRGB');cm.blend_type='MULTIPLY';cm.inputs[0].default_value=.25 if RESTORED else .58
    l.new(color,cm.inputs[1]);l.new(grain,cm.inputs[2]);l.new(cm.outputs[0],p.inputs['Base Color'])
    def range_map(source,lo,hi,slot):
        r=n.new('ShaderNodeMapRange');r.inputs['To Min'].default_value=lo;r.inputs['To Max'].default_value=hi
        l.new(source,r.inputs['Value']);l.new(r.outputs['Result'],p.inputs[slot])
    if RESTORED:
        # Vary reflections over the surface without changing the geometry.
        polish=n.new('ShaderNodeMixRGB');polish.blend_type='MIX';polish.inputs[0].default_value=.38
        l.new(big.outputs['Fac'],polish.inputs[1]);l.new(medium.outputs['Fac'],polish.inputs[2])
        texture=n.new('ShaderNodeValToRGB')
        texture.color_ramp.elements[0].position=.25
        texture.color_ramp.elements[1].position=.75
        l.new(polish.outputs[0],texture.inputs[0])
        range_map(texture.outputs[0],roughlo,roughhi,'Roughness')
    else:
        range_map(medium.outputs['Fac'],roughlo,roughhi,'Roughness')
    range_map(big.outputs['Fac'],metlo,methi,'Metallic')
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.042 if RESTORED else .085
    bump.inputs['Distance'].default_value=.0055 if RESTORED else .0105
    l.new(micro.outputs['Fac'],bump.inputs['Height'])
    if RESTORED:
        surface=n.new('ShaderNodeBump');surface.inputs['Strength'].default_value=.050
        surface.inputs['Distance'].default_value=.009
        l.new(medium.outputs['Fac'],surface.inputs['Height'])
        l.new(surface.outputs['Normal'],bump.inputs['Normal'])
    l.new(bump.outputs['Normal'],p.inputs['Normal'])
    return m

bronze=bronze_material()
def simple_metal(name,base,rough,metal):
    m=bpy.data.materials.new(name)
    if bpy.app.version < (5,0,0): m.use_nodes=True
    m.diffuse_color=(*base,1)
    p=principled_shader(m);p.inputs['Base Color'].default_value=(*base,1);p.inputs['Metallic'].default_value=metal;p.inputs['Roughness'].default_value=rough
    return m
incision=simple_metal('Subtle incised emblem',(.052,.028,.011) if RESTORED else (.024,.032,.018),.48 if RESTORED else .70,.56)

# Smooth 2D design paths in imaginary display units; none are measured profiles.
def bez(p0,p1,p2,p3,count=14):
    return [tuple((1-t)**3*np.array(p0)+3*(1-t)**2*t*np.array(p1)+3*(1-t)*t*t*np.array(p2)+t**3*np.array(p3)) for t in np.linspace(0,1,count)]
def stitch(*parts):
    ret=[]
    for part in parts:
        for xy in part:
            if not ret or np.linalg.norm(np.array(xy)-ret[-1])>1e-7:ret.append(tuple(xy))
    if len(ret)>1 and np.linalg.norm(np.array(ret[0])-ret[-1])<1e-7:ret.pop()
    return ret
def oval(cx,cy,rx,ry,n=96):
    return [(cx+rx*cos(2*pi*i/n),cy+ry*sin(2*pi*i/n)) for i in range(n)]
def rounded_box(cx,cy,rx,ry,r=.04):
    pts=[]
    for dx,dy,start in [(rx-r,ry-r,0),(-rx+r,ry-r,90),(-rx+r,-ry+r,180),(rx-r,-ry+r,270)]:
        for a in np.linspace(start,start+90,10):pts.append((cx+dx+r*cos(a*pi/180),cy+dy+r*sin(a*pi/180)))
    return pts
def winding(pts,ccw):
    a=sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts)))
    return pts if (a>0)==ccw else list(reversed(pts))

# Overall recognizable silhouette, side ornaments and curved lower margin.
right=[(.72,1.70),(.735,1.18),(1.24,1.18),(1.27,.84)]
# Repeating small notches are visual ornaments found on the specimen.
for i in range(6):
    y=.82-i*.208
    x=1.27+(1.0-y)*.105
    right.extend([(x,y),(x-.125,y-.018),(x-.129,y-.074),(x+.012,y-.077),(x+.021,y-.17)])
right.extend(bez(right[-1],(1.49,-.91),(1.52,-1.28),(1.88,-1.54),24))
bottom=bez(right[-1],(1.30,-1.82),(-1.28,-1.82),(-1.88,-1.54),44)
left=[(-x,y) for x,y in reversed(right)]
outer=stitch([(-.72,1.70),(.72,1.70)],right,bottom,left)
if not RESTORED:
    outer=[(x+.010*sin(13*y+3*x)+.004*sin(37*y-6*x), y+.009*sin(9*x+5*y)+.004*sin(31*x)) for x,y in outer]

# Through-perforation artwork: each opening is a simplified visual shape.
eye_x=.60;eye_y=.29
eye_holes=[oval(-eye_x,eye_y,.160,.168),oval(eye_x,eye_y,.160,.168)]
tops=[rounded_box(-.86,.98,.154,.065,.042),rounded_box(.86,.98,.154,.065,.042)]
# Brows deliberately sculpted into the relief, not separate discontinuous rods.
brow_right=stitch(bez((.28,.69),(.41,.84),(.91,.82),(1.035,.67)),
                  bez((1.035,.67),(1.09,.59),(1.03,.55),(.985,.53)),
                  bez((.985,.53),(1.01,.65),(.61,.70),(.28,.62)),
                  bez((.28,.62),(.255,.63),(.255,.68),(.28,.69)))
brow_left=[(-x,y) for x,y in brow_right]
# Side ear-like open scrolls.
ear_right=stitch(bez((.997,.35),(1.04,.48),(1.15,.44),(1.18,.32)),
                 bez((1.18,.32),(1.23,.21),(1.19,.095),(1.09,.075)),
                 bez((1.09,.075),(1.00,.06),(1.015,.14),(1.05,.19)),
                 bez((1.05,.19),(1.00,.22),(.987,.26),(.997,.35)))
ear_left=[(-x,y) for x,y in ear_right]
# Grinning negative space with deliberately irregular rounded ornament teeth.
# Coordinates specify the decorative mask silhouette only.
upper=[(-.65,-.30),(-.60,-.40)]
for i in range(7):
    xx=-.54+i*.168
    yy=-.39-.035*(1-(xx/.62)**2)
    upper += [(xx-.05,yy+.015),(xx-.05,yy-.065),(xx+.043,yy-.072),(xx+.05,yy+.005)]
upper += [(.63,-.40),(.66,-.29)]
lower=[(.66,-.29),(.66,-.56)]
for i in range(7):
    xx=.53-i*.176
    yy=-.70+.028*(xx/.62)**2
    lower += [(xx+.061,yy),(xx+.05,yy+.067),(xx-.044,yy+.060),(xx-.055,yy-.006)]
lower += [(-.60,-.65),(-.67,-.54),(-.65,-.30)]
mouth=stitch(upper, lower)

holes=tops+eye_holes+[brow_left,brow_right,ear_left,ear_right,mouth]
def curve_solid(name,outline,holes,material):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='2D';cu.fill_mode='BOTH'
    # Leave room in the tight brow and tooth openings without moving the relief.
    bevel = .007
    cu.resolution_u=2;cu.extrude=.117-bevel;cu.bevel_depth=bevel;cu.bevel_resolution=4
    for i,poly in enumerate([outline]+holes):
        sp=cu.splines.new('POLY');poly=winding(poly,i==0);sp.points.add(len(poly)-1)
        for q,(x,y) in zip(sp.points,poly):q.co=(x,y,0,1)
        sp.use_cyclic_u=True
    ob=bpy.data.objects.new(name,cu);scene.collection.objects.link(ob);ob.data.materials.append(material)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob;bpy.ops.object.convert(target='MESH')
    ob=bpy.context.object
    # Curve conversion creates separate coincident rings along the bevel.
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    # Start the taper below the mask. Follow the curved, weathered outline
    # rather than flattening the corners to a straight line.
    start = -1.20
    bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces],
                           plane_co=(0, start, 0), plane_no=(0, 1, 0), dist=1e-6)
    # The curve fill spans the plate in long triangles. Subdivide them so
    # the middle of the arc can slope independently of the two corners.
    spans = [e for e in bm.edges if max(v.co.y for v in e.verts) <= start + 1e-5
             and abs(e.verts[0].co.x - e.verts[1].co.x) > .24]
    bmesh.ops.subdivide_edges(bm, edges=spans, cuts=31, use_grid_fill=True)
    xs, ys = zip(*sorted((x, y) for x, y in outline if y < -1.52))
    for v in bm.verts:
        if v.co.y < start:
            edge = np.interp(v.co.x, xs, ys) - bevel
            fade = min(1, (start - v.co.y) / (start - edge))
            v.co.z *= 1 - .94 * fade
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    for f in ob.data.polygons:f.use_smooth=f.center.y < start or abs(f.normal.z)<.95
    mod=ob.modifiers.new('Exhibit surface normal weighting','WEIGHTED_NORMAL');mod.keep_sharp=True
    return ob
plate=curve_solid('Openwork ceremonial bronze relief',outer,holes,bronze)

# On the surface, sculpted annular relief blended into the plate around the
# eye holes. Simple geometric visual reconstruction, not a mechanical object.
def elliptical_rim(name,cx,cy,rx,ry,outerx,outery,side):
    vertices=[];faces=[];N=96
    # Rolled inner lip and a fine outer bead share one continuous profile.
    steps = [(0,.099), (.05,.135), (.12,.153), (.18,.156), (.23,.151),
             (.29,.169), (.39,.183), (.49,.185), (.58,.176), (.71,.147),
             (.78,.133), (.83,.130), (.88,.139), (.93,.135), (1,.102),
             (.97,.084), (.035,.084)]
    for u,h in steps:
        for i in range(N):
            a=2*pi*i/N
            x=cx+(rx+(outerx-rx)*u)*cos(a);y=cy+(ry+(outery-ry)*u)*sin(a)
            vertices.append((x,y,side*h))
    for j in range(len(steps)):
        a, b = j*N, (j+1)%len(steps)*N
        for i in range(N):
            k = (i+1)%N
            faces.append((a+i,a+k,b+k,b+i))
    me=bpy.data.meshes.new(name);me.from_pydata(vertices,[],faces if side<0 else [tuple(reversed(f)) for f in faces]);me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob);ob.data.materials.append(bronze)
    for f in me.polygons:f.use_smooth=True
    return ob
def raised_stroke(name,pts,width,side,height=.19,mat=None,base=.108):
    # Surface relief ribbon with smooth, low rounded crescent profile.
    # Width and height can vary continuously along the artistic brush stroke.
    pts=np.array(pts);N=20;verts=[];faces=[]
    for i,((x,y)) in enumerate(pts):
        t=i/(len(pts)-1);d=pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]
        d=d/(np.linalg.norm(d)+1e-9);nx,ny=-d[1],d[0]
        taper=.28+.72*sin(pi*t)**.38 if len(pts)>5 else 1.
        for j in range(N):
            a=2*pi*j/N
            verts.append((x+nx*width*taper*cos(a),y+ny*width*taper*cos(a),side*(base+.75*(height-base)*taper*sin(a))))
    for i in range(len(pts)-1):
        for j in range(N):faces.append((i*N+j,i*N+(j+1)%N,(i+1)*N+(j+1)%N,(i+1)*N+j))
    faces.extend([tuple(range(N-1,-1,-1)),tuple(range((len(pts)-1)*N,len(pts)*N))])
    # Reflecting the extrusion in Z also reverses its winding.
    if side < 0:
        faces = [tuple(reversed(f)) for f in faces]
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob);ob.data.materials.append(mat or bronze)
    for f in me.polygons:f.use_smooth=True
    return ob
def simple_path(name,pts,mat,side,r=.008,z=.119,closed=False):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=1;cu.bevel_depth=r;cu.bevel_resolution=3
    if pts[0] == pts[-1]:
        pts, closed = pts[:-1], True
    cu.use_fill_caps = True
    sp=cu.splines.new('POLY');sp.points.add(len(pts)-1)
    for q,(x,y) in zip(sp.points,pts):q.co=(x,y,z*side,1)
    sp.use_cyclic_u=closed
    o=bpy.data.objects.new(name,cu);scene.collection.objects.link(o);o.data.materials.append(mat)
    return o
# Visual approximation of the pictographic clan emblem in the published
# rubbing, drawn as code curves. It is intentionally not a modern-font label.
emblem_paths=[
    [(-.5,.47),(.5,.47),(.5,.30),(.42,.25),(.5,.20),(.5,-.47),(-.5,-.47),(-.5,-.30),(-.41,-.25),(-.5,-.20),(-.5,.47)],
    [(-.30,.18),(-.05,.18),(-.01,.06),(-.10,-.09),(-.25,-.07),(-.32,.10),(-.30,.18)],
    [(-.23,.24),(-.20,.33),(-.13,.34),(-.11,.21),(-.23,.24)],
    [(-.20,.18),(-.18,-.07)], [(-.31,.065),(-.035,.065)],
    [(-.31,-.17),(-.065,-.17),(-.028,-.23),(-.14,-.38),(-.25,-.34),(-.31,-.17)],
    [(-.18,-.17),(-.18,-.34)],[(-.29,-.25),(-.07,-.25)],
    [(.17,.30),(.27,.29),(.30,.24),(.25,.20),(.14,.21),(.12,.28),(.17,.30)],
    [(.20,.20),(.21,.09),(.25,-.02),(.2,-.13),(.25,-.24),(.19,-.39)],
    [(.21,.14),(.04,.27),(.025,.36)],[ (.21,.13),(.40,.25),(.40,.35)],
    [(.21,-.02),(.07,-.18),(.04,-.22)]
]
for side in (1,-1):
    for mirror in (-1,1):
        cx=mirror*eye_x
        elliptical_rim('Eye scroll relief',cx,eye_y,.159,.167,.288,.303,side)
        def mir(pts):return [(mirror*x,y) for x,y in pts]
        raised_stroke('Raised arch above eye',mir(bez((.285,.74),(.55,.96),(1.14,.85),(1.08,.57),42)),.064,side,.183)
        raised_stroke('Inner brow rim',mir(bez((.315,.635),(.55,.765),(.9,.72),(1.017,.565),38)),.027,side,.13)
        raised_stroke('Ear outer curl',mir(stitch(bez((1.065,.44),(1.21,.49),(1.29,.28),(1.18,.135)),
                    bez((1.18,.135),(1.13,.045),(1.01,.035),(1.02,.17)))),.054,side,.164)
        # The nose uses the specimen's paired scrolls rather than a generic face.
        raised_stroke('Nose flared bridge',mir(bez((0,.72),(.035,.54),(.035,.13),(.07,-.06),38)),.023,side,.171)
        raised_stroke('Nose upper curl',mir(stitch(bez((.04,.64),(.10,.78),(.18,.79),(.23,.73)),
                         bez((.23,.73),(.20,.72),(.12,.68),(.10,.54)))),.029,side,.162)
        raised_stroke('Coiled nose ornament',mir(stitch(bez((.05,.46),(.29,.46),(.26,.26),(.10,.27)),
                         bez((.10,.27),(.06,.32),(.18,.37),(.18,.30)))),.032,side,.155)
        raised_stroke('Rounded nostril curl',mir(stitch(bez((.03,.085),(.31,.21),(.36,-.16),(.16,-.17)),
                         bez((.16,-.17),(.08,-.14),(.12,-.04),(.18,-.09)))),.052,side,.171)
        # The two cheek emblems have opposite orientation on each displayed face.
        for path in emblem_paths:
            simple_path('Cheek emblem (approximate seal-script motif)',[(mirror*.90-.30*mirror*x,-.33+.38*y) for x,y in path],incision,side,r=.0065,z=.1185)
    # Grin outer relief framing the openwork teeth.
    raised_stroke('Upper mouth border',stitch(bez((-.68,-.28),(-.69,-.36),(-.30,-.42),(0,-.42),30),
              bez((0,-.42),(.30,-.42),(.69,-.36),(.68,-.28),30)),.043,side,.173)
    raised_stroke('Lower mouth border',stitch(bez((-.69,-.28),(-.72,-.59),(-.59,-.77),(0,-.79),38),
              bez((0,-.79),(.59,-.77),(.72,-.59),(.69,-.28),38)),.060,side,.193)
    # Very low general surface irregularity around the nose, like the original.
    raised_stroke('Nose base',bez((-.23,-.18),(-.14,-.26),(.14,-.26),(.23,-.18),32),.037,side,.165)

# Model as separate display collection. No mount, stand or realistic weapon
# attachment, and no physical measurements/technical manufacturing model.
artifact=list(scene.objects)
col=bpy.data.collections.new("ARTIFACT — bronze display artwork");scene.collection.children.link(col)
for ob in artifact:
    for old in list(ob.users_collection):old.objects.unlink(ob)
    col.objects.link(ob)
root=bpy.data.objects.new('Exhibit orientation',None);col.objects.link(root)
for o in artifact:o.parent=root
root.rotation_euler[2]=-.018
root.rotation_euler[1]=-.10
root.rotation_euler[0]=.025

# Fixed lights and neutral background shared exactly by both appearances.
def aim(ob,point):ob.rotation_euler=(Vector(point)-ob.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(.00,-.80,8.5))
cam=bpy.context.object;cam.name='Neutral object overview';cam.data.type='ORTHO';cam.data.ortho_scale=4.45;aim(cam,(0,-.01,0));scene.camera=cam
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=(100 if RESTORED else 56) if PREVIEW else 128
scene.cycles.use_denoising=not PREVIEW
scene.render.resolution_x=1450 if PREVIEW else 2400;scene.render.resolution_y=1450 if PREVIEW else 2400

center = (0, -.01, 0)
studio_lighting(scene, cam, center, power=14)
configure_preview(scene, cam, center, distance=5.35, strength=1.5, rotation=1.12)
save_exhibit(scene, OUT / STEM, build_only="--build-only" in sys.argv)
