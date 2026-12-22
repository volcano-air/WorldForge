"""WorldForge: 司母戊鼎, an independently modelled digital museum exhibit.

The overall dimensions follow the published NMC catalogue approximately.
The relief motifs are artistic, editable vector geometry inspired by the
ancient design; no photographic texture / downloaded mesh is used.
"""
from pathlib import Path
from math import sin, cos, pi, hypot
import sys
try:
    import bpy
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    import runpy
    launcher=next((p/"run.py" for p in Path(__file__).resolve().parents if (p/"run.py").is_file()),None)
    if launcher is None:
        raise SystemExit("请保留 WorldForge 仓库目录，或直接用 Blender 运行。")
    launch_artwork=runpy.run_path(str(launcher))["launch_artwork"]
    raise SystemExit(launch_artwork(__file__,sys.argv[1:],[["--build-only"],["--build-only","--restored"]]))
import bmesh
from mathutils import Vector

ROOT=Path(__file__).resolve().parent
PROJECT=next((p for p in ROOT.parents if (p/"run.py").is_file()),ROOT)
OUT=PROJECT/"output"/ROOT.relative_to(PROJECT)
OUT.mkdir(parents=True,exist_ok=True)
RESTORED="--restored" in sys.argv
PREVIEW="--preview" in sys.argv
STEM="司母戊鼎-复原版" if RESTORED else "司母戊鼎-现存版"
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1
scene["exhibit_title"]="司母戊鼎"
scene["visual_variant"]="推想复原版" if RESTORED else "现存版"
scene["source_note"]="中国国家博物馆馆藏，艺术化数字展示，非考古精密测绘模型"
col=bpy.data.collections.new("司母戊鼎 · 数字藏品")
scene.collection.children.link(col)

# Shared spatial coordinates give a consistent patina across body and relief.
origin=bpy.data.objects.new("材质坐标",None)
col.objects.link(origin)
origin.hide_render=True
origin.hide_set(True)

def bronze_material():
    m=bpy.data.materials.new("未老化青铜 · 视觉推想" if RESTORED else "出土青铜 · 细腻锈蚀")
    if bpy.app.version<(5,0,0): m.use_nodes=True
    nt=m.node_tree
    if nt is None:
        m.use_nodes=True
        nt=m.node_tree
    n,l=nt.nodes,nt.links
    n.clear()
    p=n.new("ShaderNodeBsdfPrincipled")
    out=n.new("ShaderNodeOutputMaterial")
    l.new(p.outputs[0],out.inputs["Surface"])
    tc=n.new("ShaderNodeTexCoord")
    tc.object=origin
    def noise(scale,detail,rough=.65):
        o=n.new("ShaderNodeTexNoise");o.inputs["Scale"].default_value=scale
        o.inputs["Detail"].default_value=detail;o.inputs["Roughness"].default_value=rough
        l.new(tc.outputs["Object"],o.inputs["Vector"])
        return o.outputs["Fac"]
    def ramp(source,stops):
        o=n.new("ShaderNodeValToRGB");r=o.color_ramp
        for item,(at,c) in enumerate(stops):
            e=r.elements[0] if item==0 else r.elements[-1] if item==len(stops)-1 else r.elements.new(at)
            e.position=at;e.color=(*c,1)
        l.new(source,o.inputs[0]);return o.outputs[0]
    # Coherent bronze alloy, oxidised patches, casting relief and micro-porosity.
    # All lengths are in metres; no image textures, UV seams or photographic grain.
    big=noise(11,3.6,.64)
    mid=noise(55,4.3,.70)
    grain=noise(185,3.2,.68)
    micro=noise(680,2.2,.62)
    def mix(a,b,f):
        o=n.new("ShaderNodeMixRGB");o.inputs[0].default_value=f
        l.new(a,o.inputs[1]);l.new(b,o.inputs[2])
        return o.outputs[0]
    patina=mix(mix(big,mid,.62),grain,.20)
    vor=n.new("ShaderNodeTexVoronoi")
    vor.distance="EUCLIDEAN";vor.inputs["Scale"].default_value=290
    l.new(tc.outputs["Object"],vor.inputs["Vector"])
    def scalar(source,lo,hi,a,b):
        o=n.new("ShaderNodeMapRange");o.clamp=True
        o.inputs["From Min"].default_value=lo;o.inputs["From Max"].default_value=hi
        o.inputs["To Min"].default_value=a;o.inputs["To Max"].default_value=b
        l.new(source,o.inputs["Value"])
        return o.outputs["Result"]
    pores=scalar(vor.outputs["Distance"],.07,.29,0,1)
    def mul(a,b):
        o=n.new("ShaderNodeMath");o.operation="MULTIPLY"
        l.new(a,o.inputs[0]);l.new(b,o.inputs[1]);return o.outputs[0]
    if RESTORED:
        # Subtle golden-brown alloy, not a mirror-polished gold or plastic surface.
        color=ramp(patina,[(.20,(.145,.087,.043)),(.38,(.245,.165,.085)),(.55,(.36,.255,.139)),(.73,(.44,.332,.190)),(.88,(.49,.380,.232))])
        color=mix(color,ramp(grain,[(.15,(.20,.126,.063)),(.85,(.40,.292,.155))]),.12)
        metallic=scalar(patina,.2,.8,.91,.98)
        roughness=scalar(mix(mid,grain,.60),.13,.87,.29,.43)
        m.diffuse_color=(.33,.23,.12,1)
    else:
        # Ancient surface: subdued earthy cuprite / brown oxide with discontinuous
        # green patina. Corrosion is clustered rather than broad painted blotches.
        color=ramp(patina,[(.18,(.026,.018,.011)),(.31,(.087,.042,.022)),(.42,(.144,.084,.044)),(.49,(.132,.103,.067)),(.55,(.092,.107,.068)),(.64,(.045,.090,.057)),(.72,(.085,.135,.092)),(.88,(.174,.182,.116))])
        pore_color=ramp(pores,[(0,(.018,.013,.009)),(.32,(.053,.038,.023)),(1,(.24,.19,.115))])
        color=mix(color,pore_color,.08)
        dark=n.new("ShaderNodeMixRGB");dark.blend_type="MULTIPLY"
        dark.inputs[0].default_value=1;dark.inputs[2].default_value=(.72,.68,.66,1)
        l.new(color,dark.inputs[1]);color=dark.outputs[0]
        metallic=scalar(patina,.27,.73,.67,.34)
        roughness=scalar(mix(mid,grain,.53),.15,.85,.46,.71)
        m.diffuse_color=(.12,.102,.064,1)
    l.new(color,p.inputs["Base Color"])
    l.new(metallic,p.inputs["Metallic"])
    l.new(roughness,p.inputs["Roughness"])
    def bump_chain(src,strength,distance,previous=None):
        b=n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value=strength
        b.inputs["Distance"].default_value=distance
        l.new(src,b.inputs["Height"])
        if previous is not None:l.new(previous,b.inputs["Normal"])
        return b.outputs["Normal"]
    normal=bump_chain(mid,.13 if RESTORED else .32,.0009 if RESTORED else .0020)
    normal=bump_chain(grain,.20 if RESTORED else .34,.00045 if RESTORED else .00085,normal)
    normal=bump_chain(pores,.12 if RESTORED else .37,.00025 if RESTORED else .00070,normal)
    normal=bump_chain(micro,.15 if RESTORED else .24,.00012 if RESTORED else .00020,normal)
    l.new(normal,p.inputs["Normal"])
    return m
bronze=bronze_material()

def mesh_object(name,verts,faces,material=bronze,smooth=True):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
    ob=bpy.data.objects.new(name,mesh);col.objects.link(ob);mesh.materials.append(material)
    for p in mesh.polygons:p.use_smooth=smooth
    return ob

def bevel(obj,width,segments=3):
    mod=obj.modifiers.new("柔和铸造边缘","BEVEL");mod.width=width;mod.segments=segments
    mod.limit_method="ANGLE"
    return mod

def rounded_rect(hx,hy,r,count=12):
    points=[]
    for sx,sy,start in ((1,1,0),(-1,1,90),(-1,-1,180),(1,-1,270)):
        cx=sx*(hx-r);cy=sy*(hy-r)
        for j in range(count):
            a=(start+j*90/(count-1))*pi/180
            points.append((cx+r*cos(a),cy+r*sin(a)))
    return points

# Approximate documented 1.33 m height and 1.10 × .78 m rim.
# Continuous outer wall, lip, inner wall and bottom; no lid or fake black plane.
profile=[
 (.443,.475,.321,.021),(.451,.502,.342,.022),
 (.470,.510,.350,.022),(.485,.513,.351,.023),
 (.940,.519,.357,.022),(.963,.522,.358,.022),
 (.976,.536,.374,.018),(.986,.548,.389,.014),
 (1.016,.550,.390,.013),(1.025,.543,.383,.013),
 (1.025,.491,.332,.020),(1.014,.484,.326,.021),
 (.966,.478,.319,.021),(.552,.466,.307,.026),
 (.516,.455,.296,.032),(.509,.438,.281,.036)]
verts=[];faces=[]
for z,hx,hy,rad in profile:
    for i,(x,y) in enumerate(rounded_rect(hx,hy,rad)):
        # Very slight historical irregularity; geometry stays substantially intact.
        d=(.00035 if RESTORED else (.0017 if z>.960 else .00035))*sin(i*2.17+20*z)*sin(2*pi*i/48+.5)
        verts.append((x+(d if x>=0 else -d),y+(d if y>=0 else -d),z+d*.3))
N=48
for j in range(len(profile)-1):
    for i in range(N):
        k=(i+1)%N;faces.append((j*N+i,j*N+k,(j+1)*N+k,(j+1)*N+i))
faces.append(tuple(reversed(range(N))))
faces.append(tuple(range((len(profile)-1)*N,len(profile)*N)))
body=mesh_object("鼎身 · 连续内外壁",verts,faces)
bevel(body,.0032 if RESTORED else .0025,4)

def lathe_leg(cx,cy,name):
    rings=[(.003,.075),(.014,.080),(.055,.081),(.145,.083),(.22,.084),(.30,.091),(.39,.096),(.452,.102),(.476,.095)]
    vv=[];ff=[];n=80
    for k,(z,r) in enumerate(rings):
        for j in range(n):
            a=2*pi*j/n;d=(.0005 if RESTORED else .0015)*(sin(7*a+z*35)+.35*sin(13*a-z*24))
            vv.append((cx+(r+d)*cos(a),cy+(r+d)*sin(a),z))
    for k in range(len(rings)-1):
        for j in range(n):
            h=(j+1)%n;ff.append((k*n+j,k*n+h,(k+1)*n+h,(k+1)*n+j))
    ff.extend([tuple(reversed(range(n))),tuple(range((len(rings)-1)*n,len(rings)*n))])
    ob=mesh_object(name,vv,ff);bevel(ob,.0022)
    return rings

legs=[]
for sx in (-1,1):
    for sy in (-1,1):
        cx=sx*.411;cy=sy*.252
        rings=lathe_leg(cx,cy,"柱足")
        legs.append((cx,cy,rings))

def ear(x):
    # Thick, round-cornered hollow loop on each short end.
    outer=rounded_rect(.149,.170,.037,16)
    inner=rounded_rect(.071,.102,.028,16)
    vv=[];ff=[];N=len(outer)
    for X,ring in ((x-.038,outer),(x+.038,outer),(x+.038,inner),(x-.038,inner)):
        for u,v in ring:vv.append((X,u,1.16+v))
    for k in range(4):
        kk=(k+1)%4
        for j in range(N):
            jj=(j+1)%N;ff.append((k*N+j,k*N+jj,kk*N+jj,kk*N+j))
    ob=mesh_object("厚立耳 · 真镂空",vv,ff);bevel(ob,.006,5)
for x in (-.516,.516):ear(x)

# Low, flattened relief rather than tubes, decals or flat image textures.
# Each path is swept as a broad rounded ribbon embedded in the vessel surface.
class Relief:
    def __init__(self,name):
        self.name=name;self.v=[];self.f=[]
    def path(self,mapper,pts,width=.003,lift=.002):
        clean=[]
        for p in pts:
            if not clean or hypot(p[0]-clean[-1][0],p[1]-clean[-1][1])>1e-7:clean.append(p)
        if len(clean)<2:return
        base=len(self.v)
        section=[(-1,-.21),(-1,.02),(-.83,.54),(-.49,.95),(.49,.95),(.83,.54),(1,.02),(1,-.21)]
        for i,(u,v) in enumerate(clean):
            a=clean[max(0,i-1)];b=clean[min(len(clean)-1,i+1)]
            dx=b[0]-a[0];dy=b[1]-a[1];ln=max(1e-8,hypot(dx,dy))
            lx=-dy/ln;ly=dx/ln
            taper=.84 if i in (0,len(clean)-1) else 1.
            irregular=1+(.018 if RESTORED else .055)*sin(u*813+v*471)*sin(v*309-u*517)
            for lateral,h in section:
                self.v.append(mapper(u+lx*width*lateral*taper,v+ly*width*lateral*taper,h*lift*taper*irregular))
            if i:
                for j in range(8):
                    k=(j+1)%8;o=base+(i-1)*8;p=base+i*8
                    self.f.append((o+j,o+k,p+k,p+j))
        self.f.append(tuple(reversed(range(base,base+8))))
        end=base+(len(clean)-1)*8;self.f.append(tuple(range(end,end+8)))
    def finish(self):
        return mesh_object(self.name,self.v,self.f) if self.f else None
fine=Relief("云雷纹 · 细地纹")
major=Relief("饕餮纹 · 浮雕")
detail=Relief("弦纹、鱼纹及耳部装饰")
glyphs=Relief("内壁铭文 · 古字轮廓近似")

def bez(a,b,c,d,n=16):
    return [((1-t)**3*a[0]+3*(1-t)**2*t*b[0]+3*(1-t)*t*t*c[0]+t**3*d[0],
             (1-t)**3*a[1]+3*(1-t)**2*t*b[1]+3*(1-t)*t*t*c[1]+t**3*d[1]) for t in [k/(n-1) for k in range(n)]]

def soft_path(points,steps=4):
    # Rounded piecewise lines: take a small arc around each internal corner.
    result=[points[0]]
    for i in range(1,len(points)-1):
        a,b,c=points[i-1:i+2]
        d=.18
        p=(b[0]+d*(a[0]-b[0]),b[1]+d*(a[1]-b[1]))
        q=(b[0]+d*(c[0]-b[0]),b[1]+d*(c[1]-b[1]))
        result.append(p)
        for j in range(1,steps+1):
            t=j/steps
            result.append(((1-t)**2*p[0]+2*(1-t)*t*b[0]+t*t*q[0],(1-t)**2*p[1]+2*(1-t)*t*b[1]+t*t*q[1]))
    result.append(points[-1])
    return result

def oval(x,y,rx,ry,n=40):
    return [(x+rx*cos(2*pi*k/n),y+ry*sin(2*pi*k/n)) for k in range(n+1)]

def leiwen(mapper,u,v,size,sign):
    # An independently constructed angular cloud spiral with softened joins.
    p=[(-.45,-.43),(.44,-.43),(.44,.44),(-.44,.44),(-.44,-.23),(.24,-.23),(.24,.23),(-.22,.23),(-.22,-.04),(.05,-.04),(.05,.08)]
    fine.path(mapper,[(u+sign*size*x,v+size*y) for x,y in soft_path(p,2)],size*.039,.00115 if RESTORED else .00135)

def field(mapper,lo,hi,zlo,zhi,spacing=.018):
    nx=max(1,int((hi-lo)/spacing));ny=max(1,int((zhi-zlo)/spacing))
    delta=min((hi-lo)/nx,(zhi-zlo)/ny)
    for i in range(nx):
        for j in range(ny):
            leiwen(mapper,lo+(i+.5)*(hi-lo)/nx,zlo+(j+.5)*(zhi-zlo)/ny,delta*.92,(-1)**(i+j))

def frame(mapper,l,r,b,t,w=.0018):
    detail.path(mapper,[(l,b),(r,b),(r,t),(l,t),(l,b)],w,.0018)

# Motif language from the catalogued taotie and cloud decoration: mirrored
# prominent eyes, hooked brows, angular curl and smaller jaw / wing scrolls.
# Independently hand composed, not a tracing or texture from photographs.
def mask(mapper,cx,cz,hx,hz,small=False):
    def p(points,sign=1):
        return [(cx+sign*hx*x,cz+hz*y) for x,y in points]
    w=min(hx,hz)*(.090 if small else .095)
    lift=.0028 if small else .0040
    for k in (-1,1):
        eye=(cx+k*hx*.29,cz-hz*.03)
        major.path(mapper,oval(*eye,hx*.17,hz*.17),w,lift)
        major.path(mapper,oval(*eye,hx*.060,hz*.069,24),w*.62,lift*1.14)
        horn=soft_path([(.06,.41),(.14,.72),(.45,.80),(.71,.64),(.76,.39),(.58,.28),(.45,.35),(.52,.57),(.62,.54)])
        major.path(mapper,p(horn,k),w*1.17,lift)
        wing=soft_path([(.52,.02),(.82,.04),(.91,-.18),(.87,-.51),(.64,-.60),(.54,-.42),(.65,-.25),(.77,-.33)])
        major.path(mapper,p(wing,k),w*.94,lift*.93)
        jaw=bez((.055,-.55),(.14,-.22),(.37,-.33),(.48,-.57),20)
        major.path(mapper,p(jaw,k),w*1.05,lift)
        # Traces around the ribbons, finer scroll within the ground.
        major.path(mapper,p(soft_path([(.2,.24),(.39,.31),(.48,.14)]),k),w*.50,lift*.67)
        major.path(mapper,p(soft_path([(.16,-.28),(.18,-.17),(.32,-.19)]),k),w*.55,lift*.69)
    major.path(mapper,p([(0,.40),(0,-.36)]),w*.62,lift*1.04)

def elongated_band(mapper,half,zc,hz):
    # Central mask and long outward scrolls, matching the broad border layout.
    mask(mapper,0,zc,min(.115,half*.34),hz*.92)
    for sign in (-1,1):
        start=min(.110,half*.33);end=half-.013
        length=end-start
        def p(pts):
            return [(sign*(start+length*x),zc+hz*y) for x,y in pts]
        wing=soft_path([(0,.24),(.19,.57),(.38,.57),(.43,.20),(.33,.11),(.33,-.30),(.55,-.62),(.85,-.57),(.92,-.24),(.81,.02),(.65,.04),(.60,-.24),(.74,-.34),(.78,-.19)])
        major.path(mapper,p(wing),.0060,.0037)
        major.path(mapper,p(soft_path([(0,-.12),(.18,-.10),(.26,-.31),(.16,-.54),(.04,-.40)])),.0038,.0030)
        major.path(mapper,p(soft_path([(.40,.65),(.64,.65),(.65,.27),(.56,.21),(.51,.40)])),.0036,.0028)
        major.path(mapper,p(soft_path([(.78,.61),(.91,.55),(.95,.29),(.84,.18),(.78,.36)])),.0036,.0028)
        major.path(mapper,p(soft_path([(.48,.10),(.64,.15),(.73,.05),(.60,-.06)])),.0028,.0023)
        major.path(mapper,p(bez((.03,.70),(.27,.61),(.44,.70),(.59,.73))),.0022,.0021)

def dims(z):
    # Near vertical decorated walls; interpolate the slight taper.
    t=min(1,max(0,(z-.485)/(.940-.485)))
    return .513+.006*t,.351+.006*t

def side_mapper(axis,sign):
    def mapper(u,z,h):
        x,y=dims(z)
        h+=.00020
        return (u,sign*(y+h),z) if axis=="y" else (sign*(x+h),u,z)
    return mapper

for axis,half in (("y",.492),("x",.328)):
    for sign in (-1,1):
        mp=side_mapper(axis,sign)
        lo,hi=-half+.005,half-.005
        # Exquisitely worked perimeter; large central panel remains unornamented.
        for zc in (.536,.892):
            hz=.056
            field(mp,lo,hi,zc-hz,zc+hz,.0175)
            frame(mp,lo,hi,zc-hz,zc+hz,.00175)
            elongated_band(mp,half-.010,zc,hz)
        for x in (-half+.060,half-.060):
            w=.054
            field(mp,x-w,x+w,.595,.833,.0165)
            frame(mp,x-w,x+w,.595,.833,.00155)
            for z in (.652,.773):
                mask(mp,x,z,w*.95,.054,True)

# Leg ornaments follow the curved surface, not four flat cards.
def interp_radius(rings,z):
    for (a,ra),(b,rb) in zip(rings,rings[1:]):
        if a<=z<=b:return ra+(rb-ra)*(z-a)/(b-a)
    return rings[-1][1]
for cx,cy,rings in legs:
    az=pi/4 if cx>0 and cy>0 else 3*pi/4 if cx<0 and cy>0 else -3*pi/4 if cx<0 else -pi/4
    def leg_map(u,z,h,cx=cx,cy=cy,rings=rings,az=az):
        r=interp_radius(rings,z)
        a=az+u/.094
        rr=r+h-.0006
        return (cx+rr*cos(a),cy+rr*sin(a),z)
    for z in (.178,.202,.223):
        detail.path(leg_map,[(-.094*pi+.094*2*pi*i/96,z) for i in range(97)],.0024,.0020)
    field(leg_map,-.122,.122,.252,.439,.017)
    # Two conspicuous halves wrap the exterior toward the visible corner.
    mask(leg_map,0,.347,.111,.087,False)

# Ears are sculptural. The front of each is embellished with paired volutes,
# stylised animal forms and a small central figure; middle opening is real.
for x in (-.516,.516):
    sx=1 if x>0 else -1
    def ear_map(u,z,h,x=x,sx=sx):return (x+sx*(.038+h-.0006),u,z)
    for sign in (-1,1):
        u=sign*.111
        field(ear_map,u-.025,u+.025,1.038,1.255,.0135)
        for z in (1.075,1.165,1.232):
            mask(ear_map,u,z,.025,.035,True)
        # Small continuous scroll ornaments.
        detail.path(ear_map,[(u+sign*.016*sin(i*pi/18),1.09+i*.0046) for i in range(33)],.0022,.0019)
    field(ear_map,-.095,.095,1.266,1.308,.014)
    mask(ear_map,0,1.284,.092,.022,True)
    def inner_ear_map(u,z,h,x=x,sx=sx):return (x-sx*(.038+h-.0006),u,z)
    for sign in (-1,1):
        u=sign*.11
        for z in (1.066,1.125,1.185,1.242):
            detail.path(inner_ear_map,oval(u,z,.016,.022),.00165,.0017)
            detail.path(inner_ear_map,[(u-.012,z),(u,z+.012),(u+.012,z)],.0015,.0015)
    def ear_base(u,z,h,sx=sx):return (sx*(.556+h-.0003),u,z)
    for u in (-.11,.11):mask(ear_base,u,.979,.024,.029,True)
    # Side-facing fish-inspired abstract ribbon, not an invented inscription.
    for sign in (-1,1):
        def cheek_map(u,z,h,x=x,sign=sign):return (x+u,sign*(.139+h-.0005),z)
        for z in (1.062,1.128,1.195,1.252):
            detail.path(cheek_map,oval(0,z,.018,.024),.0018,.0019)
            detail.path(cheek_map,[(-.014,z),(0,z+.009),(.014,z)],.0015,.0014)

# Decorative projecting flanges: staggered sections read as the characteristic
# bronze corner relief, with small present-day asymmetries.
def rounded_box(name,location,scale,angle=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=location)
    o=bpy.context.object
    for old in list(o.users_collection):old.objects.unlink(o)
    col.objects.link(o);o.name=name;o.scale=scale
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.rotation_euler.z=angle;o.data.materials.append(bronze);bevel(o,.0028,3)
    return o
for sx in (-1,1):
    for sy in (-1,1):
        rounded_box("立耳下端浮饰",(sx*.538,sy*.110,.981),(.036,.057,.089),0)
for sx in (-1,1):
    for sy in (-1,1):
        for k in range(9):
            z=.496+k*.052
            x,y=dims(z)
            rounded_box("转角扉棱",(sx*(x-.007),sy*(y-.007),z),(.031,.026,.046),sx*sy*pi/4)
for axis in ("x","y"):
    for sign in (-1,1):
        for z in (.535,.892):
            x,y=dims(z)
            pos=(sign*(x+.003),0,z) if axis=="x" else (0,sign*(y+.003),z)
            rounded_box("中部扉棱",pos,(.021,.019,.106),0)

# Three archaic glyphs, reconstructed independently from the 1949 rubbing
# held by Shanghai Museum; exact original placement is not claimed.
def interior(u,z,h):return (u,.314-h,z)
# "后/司" upper, "母" and "戊" below; approximate historic shape, not a font.
def glyph_path(pts):
    glyphs.path(interior,[(.041*x,.746+.041*y) for x,y in soft_path(pts)],.0015,.0014)
glyph_path([(-.58,1.12),(.08,1.12),(.56,.94),(.62,.12)])
glyph_path([(-.55,.91),(.43,.88)])
glyph_path([(-.47,.72),(-.43,.39),(.21,.40),(.26,.73),(-.47,.72)])
glyph_path([(-.55,-.12),(-.14,-.25),(.12,-.16),(.42,-.01)])
glyph_path([(-.12,-.24),(-.12,-1.36),(-.28,-1.44),(.02,-1.44)])
glyph_path([(.35,-.04),(.12,-.38),(.51,-.32),(.66,-.53),(.46,-.76),(.67,-.83),(.56,-1.09),(.20,-1.45),(.73,-1.50),(.91,-1.31)])
glyph_path([(.79,-.22),(.35,-.58),(.80,-.46)])
for feature in (fine,major,detail,glyphs):feature.finish()

# Conventional fixed studio photography; no per-version lighting tricks.
def aim(ob,target):
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
def area(name,pos,energy,color,size,size_y):
    data=bpy.data.lights.new(name,"AREA");data.energy=energy;data.shape="RECTANGLE";data.size=size;data.size_y=size_y;data.color=color
    ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);ob.location=pos;aim(ob,(0,0,.68))
area("主柔光",(-2.0,-2.8,3.1),410,(1,.95,.89),2.6,2.0)
area("补柔光",(2.35,-1.2,1.85),230,(.90,.95,1),2.4,2.3)
area("背侧轮廓光",(1.0,2.4,2.65),320,(1,.97,.92),2.5,1.8)
area("顶部柔光",(-.3,.1,3.5),105,(1,.98,.95),2.3,1.4)
if scene.world is None:scene.world=bpy.data.worlds.new("展厅环境")
if bpy.app.version<(5,0,0):scene.world.use_nodes=True
nt=scene.world.node_tree
if nt is None:scene.world.use_nodes=True;nt=scene.world.node_tree
wn,wl=nt.nodes,nt.links;wn.clear()
env=wn.new("ShaderNodeBackground");env.inputs["Color"].default_value=(.15,.17,.20,1);env.inputs["Strength"].default_value=.48
bg=wn.new("ShaderNodeBackground");bg.inputs["Color"].default_value=(.29,.285,.275,1);bg.inputs["Strength"].default_value=1.
lp=wn.new("ShaderNodeLightPath");mx=wn.new("ShaderNodeMixShader");o=wn.new("ShaderNodeOutputWorld")
wl.new(lp.outputs["Is Camera Ray"],mx.inputs[0]);wl.new(env.outputs[0],mx.inputs[1]);wl.new(bg.outputs[0],mx.inputs[2]);wl.new(mx.outputs[0],o.inputs["Surface"])
data=bpy.data.cameras.new("展品相机");cam=bpy.data.objects.new("展品相机",data);scene.collection.objects.link(cam)
cam.location=(2.25,-3.25,2.02);aim(cam,(0,0,.675));cam.data.type="ORTHO";cam.data.ortho_scale=1.76;scene.camera=cam
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=56 if PREVIEW else 160;scene.cycles.use_denoising=not PREVIEW
scene.render.resolution_x=1450 if PREVIEW else 2400;scene.render.resolution_y=1450 if PREVIEW else 2400;scene.render.resolution_percentage=100
scene.view_settings.view_transform="AgX";scene.view_settings.look="AgX - Medium High Contrast";scene.view_settings.exposure=.18
scene.render.image_settings.file_format="PNG";scene.render.film_transparent=False;scene.render.filepath=f"//{STEM}.png"
eevee=getattr(scene,"eevee",None)
if eevee is not None and hasattr(eevee,"taa_samples"):eevee.taa_samples=64
for screen in bpy.data.screens:
    for ar in screen.areas:
        if ar.type!="VIEW_3D":continue
        sp=ar.spaces.active
        try:
            sp.overlay.show_overlays=False
            sp.region_3d.view_location=(0,0,.675);sp.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            sp.region_3d.view_distance=2.1;sp.region_3d.view_perspective="ORTHO"
            sp.shading.type="MATERIAL";sp.shading.use_scene_lights=False;sp.shading.use_scene_world=False
            if any(sl.name=="studio.exr" and sl.type=="WORLD" for sl in bpy.context.preferences.studio_lights):sp.shading.studio_light="studio.exr"
            sp.shading.use_studiolight_view_rotation=False;sp.shading.studiolight_intensity=1.5;sp.shading.studiolight_background_alpha=0.
        except (AttributeError,TypeError,RuntimeError):pass
bpy.ops.object.select_all(action="DESELECT")
bpy.context.preferences.filepaths.save_version=0
assert not any(n.type=="TEX_IMAGE" for m in bpy.data.materials if m.node_tree is not None for n in m.node_tree.nodes)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f"{STEM}.blend"))
if "--build-only" not in sys.argv:
    try:bpy.ops.render.render(write_still=True)
    except RuntimeError as ex:
        if "denoise" not in str(ex).lower():raise
        scene.cycles.use_denoising=False
        bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f"{STEM}.blend"))
        bpy.ops.render.render(write_still=True)
print("Saved",STEM,"in",OUT)
