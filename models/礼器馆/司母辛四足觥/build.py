"""WorldForge: 司母辛四足觥, an independently modelled digital museum exhibit.

The overall dimensions follow the Henan Museum catalogue approximately.
The relief motifs are artistic, editable vector geometry inspired by the
ancient design; no photographic texture / downloaded mesh is used.
"""
from pathlib import Path
from math import sin, cos, pi, sqrt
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
sys.path.insert(0, str(PROJECT / "shared"))
from exhibit import configure_preview, save_exhibit, studio_world
from ritual_bronze import Relief, bez, bronze_material, oval, soft_path

OUT.mkdir(parents=True,exist_ok=True)
RESTORED="--restored" in sys.argv
PREVIEW="--preview" in sys.argv
STEM="司母辛四足觥-复原版" if RESTORED else "司母辛四足觥-现存版"
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
scene=bpy.context.scene
scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1
scene["exhibit_title"]="司母辛四足觥"
scene["visual_variant"]="推想复原版" if RESTORED else "现存版"
scene["source_note"]="河南博物院馆藏，艺术化数字展示，非考古精密测绘模型"
col=bpy.data.collections.new("司母辛四足觥 · 数字藏品")
scene.collection.children.link(col)

# Shared spatial coordinates give a consistent patina across body and relief.
origin=bpy.data.objects.new("材质坐标",None)
col.objects.link(origin)
origin.hide_render=True
origin.hide_set(True)

bronze = bronze_material(origin, RESTORED, scale=2.8)

def mesh_object(name,verts,faces,material=bronze,smooth=True):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
    ob=bpy.data.objects.new(name,mesh);col.objects.link(ob);mesh.materials.append(material)
    for p in mesh.polygons:p.use_smooth=smooth
    return ob

# Independent sculptural approximation of the museum's late-Shang four-foot
# gong. Datum is the floor, X the long axis, muzzle toward -X. Only catalogue
# overall dimensions are interpreted as measurements; sections are artistic.
profile=[
 (-.233,.0025,.236,.232,.241),(-.231,.018,.235,.218,.259),(-.225,.031,.236,.217,.271),
 (-.209,.038,.239,.210,.282),(-.185,.044,.242,.208,.291),
 (-.157,.047,.243,.200,.300),(-.126,.050,.239,.177,.308),
 (-.096,.058,.227,.133,.288),(-.066,.067,.213,.101,.266),
 (-.032,.077,.203,.079,.240),(.012,.082,.199,.078,.228),
 (.056,.084,.199,.083,.225),(.100,.081,.202,.088,.228),
 (.140,.071,.207,.102,.234),(.167,.056,.208,.129,.233),
 (.179,.035,.205,.161,.221),(.183,.010,.201,.190,.210)]
def cat(a,b,c,d,t):
    return .5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t)
def section(x):
    i=next((i for i in range(len(profile)-1) if profile[i][0]<=x<=profile[i+1][0]),0 if x<profile[0][0] else len(profile)-2)
    a,b,c,d=[profile[min(len(profile)-1,max(0,j))] for j in (i-1,i,i+1,i+2)]
    t=max(0,min(1,(x-b[0])/(c[0]-b[0])))
    return tuple(cat(a[j],b[j],c[j],d[j],t) for j in range(1,5))
X0,X1=profile[0][0],profile[-1][0]
def shell(name,upper):
    # Curved half-hull, inner curved wall and continuous rim. The lid is
    # independent and can be lifted as an object in Blender.
    m,n=220,80
    vv=[];ff=[]
    for layer in (0,1):
        for i in range(m+1):
            x=X0+(X1-X0)*i/m
            xx = x if not layer else x+(X0+X1-2*x)*.014
            w,z0,b,t = section(xx)
            dep = (t-z0) if upper else (z0-b)
            for j in range(n+1):
                a = pi*j/n
                h = max(.002, dep-.0035*layer)
                y = (w-.003*layer)*cos(a)
                z=z0+(1 if upper else -1)*h*sin(a)**.78
                if upper:z+=.0015
                if not RESTORED:
                    dy=.000055*sin(i*.37+j*.72)*sin(j*pi/n)
                    y+=dy
                vv.append((xx,y,z))
    block=(m+1)*(n+1)
    def idx(layer,i,j):return layer*block+i*(n+1)+j
    for layer in (0,1):
        for i in range(m):
            for j in range(n):
                q=(idx(layer,i,j),idx(layer,i+1,j),idx(layer,i+1,j+1),idx(layer,i,j+1))
                ff.append(q if layer==0 else tuple(reversed(q)))
    for i in range(m):
        for j in (0,n):
            ff.append((idx(0,i,j),idx(0,i+1,j),idx(1,i+1,j),idx(1,i,j)))
    for i in (0,m):
        # Cap the inner and outer arcs separately, then bridge their straight
        # edges. A strip along the arcs as well would put three faces per edge.
        ff.append((idx(0,i,0),idx(0,i,n),idx(1,i,n),idx(1,i,0)))
        ff.append(tuple(idx(0,i,j) for j in range(n+1)))
        ff.append(tuple(idx(1,i,j) for j in reversed(range(n+1))))
    ob=mesh_object(name,vv,ff)
    return ob
body=shell("器身 · 中空",False)
lid=shell("兽首器盖 · 独立几何",True)
lid_bronze = bronze.copy()
lid_bronze.name = bronze.name + " · 随盖"
for node in lid_bronze.node_tree.nodes:
    if node.type == "TEX_COORD":
        node.object = lid
lid.data.materials[0] = lid_bronze


def on_lid(obj):
    obj.parent = lid
    obj.data.materials[0] = lid_bronze
    return obj


def blend_points(points,steps=8):
    p=[Vector(x) for x in points];out=[]
    for i in range(len(p)-1):
        a,b,c,d=p[max(0,i-1)],p[i],p[i+1],p[min(len(p)-1,i+2)]
        for j in range(steps):
            t=j/steps;out.append(tuple(cat(a[k],b[k],c[k],d[k],t) for k in range(len(a))))
    out.append(tuple(p[-1]));return out
def sweep(name,controls,steps=8,n=32,flatten=1):
    # A gently sculpted solid along a centreline, variable oval section.
    data=blend_points(controls,steps);v=[];f=[]
    # Transport the section axis along the curve to avoid a twist at the tip.
    ax = Vector((0,1,0))
    for i,pt in enumerate(data):
        ctr=Vector(pt[:3]);r=max(.0003,pt[3])
        t=Vector(data[min(i+1,len(data)-1)][:3])-Vector(data[max(i-1,0)][:3])
        t.normalize()
        ref=ax if abs(t.dot(ax))<.999 else Vector((1,0,0))
        ax=ref-t*ref.dot(t);ax.normalize();ay=t.cross(ax);ay.normalize()
        for j in range(n):
            a=2*pi*j/n
            v.append(tuple(ctr+r*(ax*cos(a)*flatten+ay*sin(a))))
    for i in range(len(data)-1):
        for j in range(n):
            k=(j+1)%n;f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    f.extend([tuple(reversed(range(n))),tuple(range((len(data)-1)*n,len(data)*n))])
    return mesh_object(name,v,f)
def ellipsoid(name,centre,scales,rot=(0,0,0),segments=48,rings=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=rings,location=centre,rotation=rot)
    ob=bpy.context.object;ob.name=name;ob.scale=scales
    for old in list(ob.users_collection):old.objects.unlink(ob)
    col.objects.link(ob);ob.data.materials.append(bronze)
    for q in ob.data.polygons:q.use_smooth=True
    return ob

# Vertical, continuously rounded ring sections make the hoof and bird legs
# part of the body instead of separate protruding cylinders.
leg_profiles={
 "front":[(.001,-.072,.055,.020,.016),(.005,-.068,.056,.023,.018),(.016,-.064,.057,.019,.016),
          (.036,-.059,.058,.016,.014),(.066,-.052,.060,.018,.016),(.096,-.052,.057,.022,.019),
          (.125,-.057,.052,.025,.022),(.149,-.062,.038,.026,.021),(.168,-.064,.024,.024,.018)],
 "rear":[(.001,.134,.054,.017,.016),(.006,.134,.054,.020,.017),(.017,.133,.053,.016,.014),
          (.035,.129,.052,.012,.012),(.065,.126,.051,.016,.014),(.093,.126,.047,.022,.019),
          (.123,.123,.037,.024,.021),(.146,.122,.025,.022,.018)]}
def leg_section(kind,z):
    P=leg_profiles[kind]
    i=next((i for i in range(len(P)-1) if P[i][0]<=z<=P[i+1][0]),0 if z<P[0][0] else len(P)-2)
    a,b,c,d=[P[min(len(P)-1,max(0,j))] for j in (i-1,i,i+1,i+2)]
    t=max(0,min(1,(z-b[0])/(c[0]-b[0])))
    return tuple(cat(a[j],b[j],c[j],d[j],t) for j in range(1,5))
def leg(kind,sg):
    n=56;ns=44;P=leg_profiles[kind]
    vv=[];ff=[]
    for i in range(ns+1):
        z=P[0][0]+(P[-1][0]-P[0][0])*i/ns
        x,cy,rx,ry=leg_section(kind,z)
        for j in range(n):
            a=2*pi*j/n;vv.append((x+rx*cos(a),sg*cy+ry*sin(a),z))
    for i in range(ns):
        for j in range(n):
            t=(j+1)%n;ff.append((i*n+j,i*n+t,(i+1)*n+t,(i+1)*n+j))
    ff.extend([tuple(reversed(range(n))),tuple(range(ns*n,(ns+1)*n))])
    return mesh_object("前足 · 兽蹄" if kind=="front" else "后足 · 禽腿",vv,ff)
for sg in (-1,1):
    leg("front",sg);leg("rear",sg)
    for j in range(3):
        y=sg*.054+(j-1)*.0090
        ellipsoid("鸟爪",(.117,y,.007),(.013,.006,.0065),segments=24,rings=12)
    ellipsoid("后趾",(.149,sg*.059,.006),(.010,.006,.0055),segments=24,rings=12)
# Curled animal horns, distinct spout / lid. Low, sculptural, open curls.
for sg in (-1,1):
    on_lid(ellipsoid("卷角根部",(-.127,sg*.037,.290),(.015,.015,.017),(0,.16,0)))
    on_lid(sweep("卷角",[
        (-.126,sg*.037,.292,.013),(-.128,sg*.055,.314,.0115),
        (-.133,sg*.062,.336,.009),(-.145,sg*.048,.352,.0066),
        (-.154,sg*.040,.344,.0045),(-.151,sg*.039,.334,.0024)],steps=12,n=40,flatten=.58))
    on_lid(ellipsoid("耳",( -.108,sg*.050,.287),(.016,.007,.012),(.35*sg,-.28,.2*sg)))
# Rear loop handle, attached at shoulder and lower body, and beast-head boss.
sweep("尾部兽首鋬",[(.161,0,.202,.012),(.194,0,.198,.010),
  (.217,0,.181,.0095),(.226,0,.156,.009),(.223,0,.129,.009),
  (.202,0,.126,.010),(.158,0,.126,.010),(.143,0,.132,.010)],n=40,flatten=.90)
ellipsoid("兽首鋬首",(.181,0,.211),(.018,.027,.013),(0,-.2,0))
for sg in (-1,1):
    ellipsoid("鋬首眼",(.190,sg*.018,.215),(.0055,.0055,.004))
# Spine crest and cast raised seam ribbons. Keep a real join around cover.
outline=[]
for sg in (1,-1):
    it=range(105) if sg==1 else reversed(range(105))
    for j in it:
        x=X0+(X1-X0)*j/104;w,z,b,t=section(x)
        outline.append((x,sg*w,z+.0007,.00145))
outline.append(outline[0]);sweep("合盖缘沿",outline,steps=1,n=10)
crest=[]
for j in range(93):
    x=-.110+.276*j/92;w,z,b,t=section(x)
    crest.append((x,0,t+.002,.0019+.0004*sin(j*1.6)))
on_lid(sweep("盖上脊棱",crest,steps=1,n=16))
for j in range(29):
    x=-.105+.265*j/28;w,z,b,t=section(x)
    on_lid(ellipsoid("细脊扉棱",(x,0,t+.0023),(.0023,.0025,.0022),segments=24,rings=12))
keel=[]
for i in range(39):
    x=-.221+.146*i/38;w,z,b,t=section(x)
    keel.append((x,0,b-.00015,.0012))
sweep("流下纵棱",keel,steps=1,n=12)

def ornament_set(parent, label):
    def make(name, verts, faces):
        obj = mesh_object(label + name, verts, faces)
        return on_lid(obj) if parent == lid else obj
    return tuple(Relief(make, RESTORED, name)
                 for name in ("云雷纹 · 细地纹", "卷龙、夔龙及羽翅 · 浮雕", "弦纹及细部装饰"))


body_reliefs = ornament_set(body, "器身 · ")
lid_reliefs = ornament_set(lid, "器盖 · ")

# Surface relief in local coordinates; projected onto the curved hull.
# Motifs are independently composed from described ancient ornament families.
def side_surface(upper,sg):
    def mp(x,z,h):
        w,z0,b,t=section(x)
        dep=(t-z0) if upper else (z0-b)
        direction = 1 if upper else -1
        seam = z0 + (.0015 if upper else 0)
        # Compress outlying strokes smoothly at the seam and belly instead
        # of clamping adjacent vertices to the same point on the hull.
        q = direction*(z-seam)/dep
        if q < .06:
            q = .06 / (2 - q/.06)
        elif q > .90:
            q = 1 - .10 / (1 + (q-.90)/.10)
        z = seam + direction*dep*q
        y=w*sqrt(max(.0,1-q**(2/.78)))
        return (x,sg*(y+h-.00008),z)
    return mp
def brush_path(relief,mp,pts,width,lift):
    relief.path(mp,soft_path(pts,5),width,lift)
def spiral(cx,cz,rx,rz,turns=.92,phase=0):
    return [(cx+rx*(1-.83*j/56)*cos(phase+turns*2*pi*j/56),
             cz+rz*(1-.83*j/56)*sin(phase+turns*2*pi*j/56)) for j in range(57)]
def lei(fine,mp,x,z,step,sg=1):
    pts=[(-.43,-.43),(.43,-.43),(.43,.43),(-.43,.43),(-.43,-.22),(.22,-.22),(.22,.22),(-.20,.22),(-.20,0),(.03,0)]
    fine.path(mp,[(x+sg*u*step,z+v*step) for u,v in soft_path(pts,2)],step*.044,.00034)
def eye(major, mp, x, z, rx, rz):
    major.path(mp,oval(x,z,rx,rz,40),.0011,.00155)
    # Low convex pupil, projected onto the curved cheek like the surrounding rim.
    verts, faces = [], []
    n = 40
    for scale, height in ((1,-.00045), (1,.00032), (.88,.0014), (.56,.00215), (.22,.00238)):
        verts.extend(mp(u, v, height) for u, v in oval(x,z,rx*.42*scale,rz*.64*scale,n)[:-1])
    for i in range(4):
        for j in range(n):
            a, b = i*n+j, i*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    faces.extend([tuple(reversed(range(n))), tuple(range(4*n,5*n))])
    on_lid(mesh_object("兽目 · 眼芯", verts, faces))
    major.path(mp,bez((x-rx*1.4,z),(x-rx*.62,z-rz*1.82),(x+rx*.62,z-rz*1.82),(x+rx*1.4,z),24),.00078,.00115)
    # flowing almond outer eye and upward brow
    major.path(mp,bez((x-rx*1.55,z),(x-rx*.65,z+rz*2.3),(x+rx*.58,z+rz*2.3),(x+rx*1.55,z),24),.0011,.0014)
def dragon(major,mp,cx,cz,hx,hz,sign=1):
    def p(points):return [(cx+sign*hx*x,cz+hz*y) for x,y in points]
    brush_path(major,mp,p([(-.42,-.58),(-.67,-.26),(-.53,.12),(-.28,.36),(.08,.66),(.57,.72),(.82,.54),(.77,.24),(.49,.09),(.30,.23),(.48,.39),(.59,.31)]),.0016,.0017)
    brush_path(major,mp,p([(-.42,-.58),(-.20,-.58),(-.07,-.30),(-.22,-.12),(-.42,-.22)]),.00125,.0013)
    major.path(mp,p(oval(-.33,-.15,.12,.10,24)),.0010,.0014)
    brush_path(major,mp,p([(-.08,-.06),(.17,.17),(.05,.39),(-.10,.33)]),.00115,.0012)
    brush_path(major,mp,p([(-.04,-.33),(.21,-.42),(.39,-.56),(.23,-.69),(.08,-.56)]),.0012,.0012)
for sg in (-1,1):
    low=side_surface(False,sg);up=side_surface(True,sg)
    fine, major, detail = body_reliefs
    top_fine, top_major, top_detail = lid_reliefs
    # Fine relief lies across substantial visible faces; preserve irregular
    # casting variation and do not cover the entire artefact in uniform pixels.
    for i in range(53):
        x=-.222+.00745*i
        w,z,b,t=section(x)
        for j in range(1,16):
            zz=b+j*.0077
            if b+.006<zz<z-.008 and -0.218<x<.168:
                # Reserve the broad carved eye, dragon and wing cells.
                if not(-.080<x<.155 and .106<zz<.174 and (i+j)%3!=0):
                    lei(fine,low,x,zz,.0068,(-1)**(i+j))
        for j in range(1,8):
            zz=z+j*.0070
            if z+.006<zz<t-.006 and -.218<x<.169 and not (-.207<x<-.161 and .250<zz<.281):
                lei(top_fine,up,x,zz,.0065,(-1)**(i+j))
    # The long muzzle/horse eye; brow and nostrils independent geometry.
    eye(top_major,up,-.184,.264,.012,.007)
    top_detail.path(up,oval(-.218,.251,.0042,.0037,30),.00105,.0015)
    top_major.path(up,bez((-.203,.250),(-.185,.251),(-.164,.247),(-.147,.257),24),.0013,.0014)
    top_major.path(up,spiral(-.128,.272,.010,.012,.84,.2),.00115,.00135)
    # Lid dragon running back from the shoulder.
    for x,z,hx,hz in [(-.105,.247,.031,.012),(-.042,.222,.033,.009),(.044,.214,.039,.008),(.115,.217,.036,.009)]:
        dragon(top_major,up,x,z,hx,hz,1)
    # Body forepart: two stylised kui dragon reliefs, downturned heads.
    dragon(major,low,-.072,.160,.026,.042,1)
    dragon(major,low,-.113,.198,.020,.018,-1)
    dragon(major,low,-.015,.146,.029,.042,1)
    # Folded bird wing is long and arcing; distinct large feathers with curl.
    boundary=[(.000,.152),(.025,.180),(.082,.184),(.128,.163),(.146,.141),(.130,.113),(.079,.104),(.024,.112),(.001,.127),(.000,.152)]
    brush_path(major,low,boundary,.0021,.0015)
    for j in range(5):
        z=.116+j*.0101
        pts=bez((.008,z+.026),(.020,z-.007),(.079,z-.014),(.131,z+.002),32)
        major.path(low,pts,.00162,.00175)
        for i in range(6):
            x, zz = pts[12+3*i]
            zz += .0042
            detail.path(low,[(x-.003,zz+.003),(x,zz),(x+.003,zz+.002)],.00055,.0007)
    major.path(low,spiral(.121,.143,.019,.023,1.10,.3),.00145,.0018)
    major.path(low,spiral(.009,.133,.009,.014,.77,0),.0012,.0013)
    # Lower contour and the seam echo the rim curve.
    for upper,mp in ((False,low),(True,up)):
        for offset in (.005,.0095):
            pts=[]
            for j in range(90):
                x=-.218+.386*j/89;w,z,b,t=section(x)
                zz=z+(offset if upper else -offset)
                if ((t-z) if upper else (z-b))>offset+.002:pts.append((x,zz))
            (top_detail if upper else detail).path(mp,pts,.00075,.0008)
    # The relief follows each elliptic leg cross-section; no floating strips.
    def limbmap(kind):
        def mp(x,z,h):
            cx,cy,rx,ry=leg_section(kind,z)
            q=max(-.985,min(.985,(x-cx)/rx))
            return (x,sg*(cy+ry*sqrt(1-q*q)+h-.00015),z)
        return mp
    lm=limbmap("front")
    dragon(major,lm,-.057,.071,.012,.036)
    for i in range(8):
        z=.025+i*.010
        cx,cy,rx,ry=leg_section("front",z)
        for j in (-1,1):lei(fine,lm,cx+j*.006,z,.0057,j)
    lm=limbmap("rear")
    for k in range(8):
        z=.023+.0085*k
        cx,cy,rx,ry=leg_section("rear",z)
        for j in range(-1,2):
            x=cx+.006*j
            detail.path(lm,[(x-.0025,z+.004),(x,z),(x+.0025,z+.004)],.00043,.00063)
# Raised crest of a dragon and repeated abstract cloud scrolls across the lid.
def lid_top(x,y,h):
    w,z,b,t=section(x)
    zt=z+(t-z)*max(0,1-(y/w)**2)**(.78/2)+.0015
    return (x,y,zt+h)
for sg in (-1,1):
    top_fine, top_major, top_detail = lid_reliefs
    for i in range(33):
        x=-.208+.011*i;w,z,b,t=section(x)
        for k in range(1,4):
            y=sg*k*.010
            if abs(y)<w-.006:
                lei(top_fine,lid_top,x,y,.007,(-1)**(i+k))
    for i in range(4):
        x=-.084+.062*i
        top_major.path(lid_top,spiral(x,sg*.022,.022,.013,1.04,0),.0011,.0014)

for feature in (*body_reliefs, *lid_reliefs):
    feature.finish()
# Conventional fixed studio photography; no per-version lighting tricks.
def aim(ob,target):
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat("-Z","Y").to_euler()
def area(name,pos,energy,color,size,size_y):
    data=bpy.data.lights.new(name,"AREA");data.energy=energy;data.shape="RECTANGLE";data.size=size;data.size_y=size_y;data.color=color
    ob=bpy.data.objects.new(name,data);scene.collection.objects.link(ob);ob.location=pos;aim(ob,(0,0,.17))
area("主柔光",(-.8,-1.12,1.24),38,(1,.95,.89),1.04,.80)
area("补柔光",(.94,-.48,.74),36,(.90,.95,1),.96,.92)
area("背侧轮廓光",(.40,.96,1.06),32,(1,.97,.92),1.0,.72)
area("顶部柔光",(-.12,.04,1.4),7,(1,.98,.95),.92,.56)
area("视线柔和补光",(-.43,-1.05,.42),12,(1,.98,.95),1.02,.74)
studio_world(scene, strength=.85)
data=bpy.data.cameras.new("展品相机");cam=bpy.data.objects.new("展品相机",data);scene.collection.objects.link(cam)
cam.location=(-.46,-1.20,.46);aim(cam,(0,0,.175));cam.data.type="ORTHO";cam.data.ortho_scale=.56;scene.camera=cam
scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=56 if PREVIEW else 160;scene.cycles.use_denoising=not PREVIEW
scene.render.resolution_x=1450 if PREVIEW else 2400;scene.render.resolution_y=1450 if PREVIEW else 2400
configure_preview(scene, cam, (0, 0, .175), distance=.54, strength=3.55, rotation=1.22)
save_exhibit(scene, OUT / STEM, build_only="--build-only" in sys.argv)
