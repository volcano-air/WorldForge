"""WorldForge / 兵器馆 / 亚丑钺
Nonfunctional artistic digital exhibit of a Shang ritual bronze.
Arbitrary exhibition units; no physical scale, manufacturing or attachment
engineering. All forms, ornament and materials are script-generated.
"""
from pathlib import Path
from math import pi, sin, cos, sqrt
import sys
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    # Allow this visual artwork script to be run directly by standard Python.
    import runpy
    launcher = next((p / "run.py" for p in Path(__file__).resolve().parents
                     if (p / "run.py").is_file()), None)
    if launcher is None:
        raise SystemExit("请保留 WorldForge 仓库目录，或直接使用 Blender 运行。")
    launch_artwork = runpy.run_path(str(launcher))["launch_artwork"]
    raise SystemExit(launch_artwork(__file__, sys.argv[1:],
                                   [["--build-only"], ["--build-only", "--restored"]]))
from mathutils import Vector
import numpy as np

ROOT = Path(__file__).resolve().parent
PROJECT = next((p for p in ROOT.parents if (p / "run.py").is_file()), ROOT)
OUT = PROJECT / "output" / ROOT.relative_to(PROJECT)
OUT.mkdir(parents=True, exist_ok=True)
RESTORED = '--restored' in sys.argv
PREVIEW = '--preview' in sys.argv
STEM = '亚丑钺-复原版' if RESTORED else '亚丑钺-现存版'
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
        color=ramp(mix.outputs[0],[(.15,(.15,.085,.045)),(.35,(.22,.135,.073)),(.52,(.35,.23,.13)),(.66,(.43,.30,.18)),(.9,(.50,.37,.24))])
        roughlo,roughhi=.22,.42;metlo,methi=.98,1.0
    else:
        color=ramp(mix.outputs[0],[(.1,(.012,.017,.013)),(.35,(.019,.024,.018)),(.43,(.028,.039,.028)),(.48,(.035,.058,.042)),(.54,(.027,.063,.046)),(.59,(.060,.101,.077)),(.64,(.085,.073,.043)),(.71,(.20,.124,.06)),(.92,(.21,.13,.052))])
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
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.065 if RESTORED else .12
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
incision=simple_metal('Subtle incised emblem',(.052,.028,.011) if RESTORED else (.034,.075,.044),.48 if RESTORED else .70,.56)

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
lower=[(.66,-.29),(.66,-.56),(.58,-.65)]
for i in range(7):
    xx=.53-i*.176
    yy=-.70+.028*(xx/.62)**2
    lower += [(xx+.061,yy),(xx+.05,yy+.067),(xx-.044,yy+.060),(xx-.055,yy-.006)]
lower += [(-.60,-.65),(-.67,-.54),(-.65,-.30)]
mouth=stitch(upper, lower)

holes=tops+eye_holes+[brow_left,brow_right,ear_left,ear_right,mouth]
def curve_solid(name,outline,holes,material):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='2D';cu.fill_mode='BOTH'
    cu.resolution_u=2;cu.extrude=.095;cu.bevel_depth=.022;cu.bevel_resolution=4
    for i,poly in enumerate([outline]+holes):
        sp=cu.splines.new('POLY');poly=winding(poly,i==0);sp.points.add(len(poly)-1)
        for q,(x,y) in zip(sp.points,poly):q.co=(x,y,0,1)
        sp.use_cyclic_u=True
    ob=bpy.data.objects.new(name,cu);scene.collection.objects.link(ob);ob.data.materials.append(material)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob;bpy.ops.object.convert(target='MESH')
    ob=bpy.context.object
    for f in ob.data.polygons:f.use_smooth=abs(f.normal.z)<.95
    mod=ob.modifiers.new('Exhibit surface normal weighting','WEIGHTED_NORMAL');mod.keep_sharp=True
    return ob
plate=curve_solid('Openwork ceremonial bronze relief',outer,holes,bronze)

# On the surface, sculpted annular relief blended into the plate around the
# eye holes. Simple geometric visual reconstruction, not a mechanical object.
def elliptical_rim(name,cx,cy,rx,ry,outerx,outery,side):
    vertices=[];faces=[];N=96
    steps=[(0,.099),(.15,.151),(.36,.184),(.53,.179),(.76,.132),(1,.093)]
    for u,h in steps:
        for i in range(N):
            a=2*pi*i/N
            x=cx+(rx+(outerx-rx)*u)*cos(a);y=cy+(ry+(outery-ry)*u)*sin(a)
            vertices.append((x,y,side*h))
    for j in range(len(steps)-1):
        for i in range(N):faces.append((j*N+i,j*N+(i+1)%N,(j+1)*N+(i+1)%N,(j+1)*N+i))
    me=bpy.data.meshes.new(name);me.from_pydata(vertices,[],faces if side<0 else [tuple(reversed(f)) for f in faces]);me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob);ob.data.materials.append(bronze)
    for f in me.polygons:f.use_smooth=True
    return ob
def raised_stroke(name,pts,width,side,height=.19,mat=None,base=.108):
    # Surface relief ribbon with smooth, low rounded crescent profile.
    # Width and height can vary continuously along the artistic brush stroke.
    pts=np.array(pts);N=12;verts=[];faces=[]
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
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob);ob.data.materials.append(mat or bronze)
    for f in me.polygons:f.use_smooth=True
    return ob
def simple_path(name,pts,mat,side,r=.008,z=.119,closed=False):
    cu=bpy.data.curves.new(name,'CURVE');cu.dimensions='3D';cu.resolution_u=1;cu.bevel_depth=r;cu.bevel_resolution=3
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
            simple_path('Cheek emblem (approximate seal-script motif)',[(mirror*.90-.30*mirror*x,-.33+.38*y) for x,y in path],incision,side,r=.0065,z=.123)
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
def area(name,pos,energy,color,size,ysize=None):
    bpy.ops.object.light_add(type='AREA',location=pos);o=bpy.context.object;o.name=name;o.data.energy=energy;o.data.color=color
    o.data.shape='RECTANGLE' if ysize else 'DISK';o.data.size=size
    if ysize:o.data.size_y=ysize
    aim(o,(0,0,0));return o
area('Large warm studio softbox',(-3.4,3.6,6),780,(1,.94,.85),5.0,3.0)
area('Cool rim strip',(3.5,2.1,3.3),530,(.80,.89,1),4.4,1.6)
area('Soft front fill',(0,-4.0,5.7),290,(1,.96,.90),4.2,2.0)
area('Top reflection',(.3,.8,7.5),190,(1,.98,.94),5.5,1.2)
if bpy.app.version < (5,0,0): scene.world.use_nodes=True
wn=scene.world.node_tree.nodes;wl=scene.world.node_tree.links;wn.clear()
env=wn.new('ShaderNodeBackground');env.inputs['Color'].default_value=(.13,.15,.19,1);env.inputs['Strength'].default_value=.42
bg=wn.new('ShaderNodeBackground');bg.inputs['Color'].default_value=(.29,.285,.275,1);bg.inputs['Strength'].default_value=1.
lp=wn.new('ShaderNodeLightPath');mx=wn.new('ShaderNodeMixShader');out=wn.new('ShaderNodeOutputWorld')
wl.new(lp.outputs['Is Camera Ray'],mx.inputs[0]);wl.new(env.outputs[0],mx.inputs[1]);wl.new(bg.outputs[0],mx.inputs[2]);wl.new(mx.outputs[0],out.inputs['Surface'])
bpy.ops.object.camera_add(location=(.00,-.80,8.5))
cam=bpy.context.object;cam.name='Neutral object overview';cam.data.type='ORTHO';cam.data.ortho_scale=4.45;aim(cam,(0,-.01,0));scene.camera=cam
scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=(100 if RESTORED else 56) if PREVIEW else 128
scene.cycles.use_denoising=not PREVIEW
scene.render.resolution_x=1450 if PREVIEW else 2400;scene.render.resolution_y=1450 if PREVIEW else 2400
scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=.18
scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False;scene.render.filepath=f'//{STEM}.png'
# More temporal samples for clean interactive material preview (when supported).
eevee_settings=getattr(scene, "eevee", None)
if eevee_settings is not None and hasattr(eevee_settings, "taa_samples"):
    eevee_settings.taa_samples=64
# Open directly in a clean, orbitable standard material-preview view.
bpy.ops.object.select_all(action='DESELECT')
for screen in bpy.data.screens:
    for ui_area in screen.areas:
        if ui_area.type != 'VIEW_3D':
            continue
        space=ui_area.spaces.active
        try:
            space.overlay.show_overlays=False
            space.region_3d.view_location=(0,0,0)
            space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            space.region_3d.view_distance=5.4
            space.region_3d.view_perspective='ORTHO'
            space.shading.type='MATERIAL'
            space.shading.use_scene_lights=False
            space.shading.use_scene_world=False
            if any(sl.name=='studio.exr' and sl.type=='WORLD' for sl in bpy.context.preferences.studio_lights):
                space.shading.studio_light='studio.exr'
            space.shading.use_studiolight_view_rotation=False
            space.shading.studiolight_intensity=1.5
            space.shading.studiolight_background_alpha=0.0
        except (AttributeError, TypeError, RuntimeError):
            pass  # Optional viewport preferences vary across Blender releases.
bpy.context.preferences.filepaths.save_version=0
assert not any(i.type!='RENDER_RESULT' for i in bpy.data.images)
assert not any(n.type=='TEX_IMAGE' for m in bpy.data.materials if m.node_tree is not None for n in m.node_tree.nodes)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f'{STEM}.blend'))
if '--build-only' not in sys.argv:
    try:bpy.ops.render.render(write_still=True)
    except RuntimeError as ex:
        if 'denoise' not in str(ex).lower():raise
        scene.cycles.use_denoising=False
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f'{STEM}.blend'))
        bpy.ops.render.render(write_still=True)
print('Saved', STEM, 'in', OUT)
