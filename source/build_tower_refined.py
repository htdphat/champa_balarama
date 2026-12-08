import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from detail_geometry import *
from tower_supports import add_supports, validate_support_layout
OUT=Path(__file__).resolve().parent/'output'/'champa-refined';OUT.mkdir(parents=True,exist_ok=True)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
g=Geometry()
def fb(x,y,z,w,h,d,face=0,mat=0):
    part=Geometry();part.box(x,y,z,w,h,d,mat);g.transformed(part,face*math.pi/2)
def leaf(x,y,z,size=.10,face=0,lean=0,angle=0):
    part=Geometry();rings=[]
    for t in np.linspace(0,1,13):
        r=size*.40*(math.sin(math.pi*t)**.72)+.0005
        rings.append((x+lean*t*size,y+t*size*1.65,z+math.sin(t*math.pi)*size*.13,r,r*.30))
    part.loft(rings,16,1);part.tube([(x+lean*t*size,y+t*size*1.65,z+math.sin(t*math.pi)*size*.13+size*.13) for t in np.linspace(.1,.93,15)],size*.025,2,6)
    if angle:
        ca=math.cos(angle);sa=math.sin(angle)
        part.v=[(x+(xx-x)*ca-(yy-y)*sa,y+(xx-x)*sa+(yy-y)*ca,zz) for xx,yy,zz in part.v]
    g.transformed(part,face*math.pi/2)
def scroll(x,y,z,size,face=0,side=1):
    part=Geometry();pts=[]
    for t in np.linspace(0,1,60):
        a=t*math.pi*1.90;r=size*(1-t*.87);pts.append((x+side*(r*math.sin(a)+.32*size*t),y+size*.64-r*math.cos(a),z))
    part.tube(pts,[size*(.14-.085*t) for t in np.linspace(0,1,60)],1,10)
    for j in [9,17,25]:
        xx,yy,zz=pts[j];part.ellipsoid((xx+side*size*.08,yy,zz),(size*.11,size*.18,size*.055),1,16,10,side*.8)
    g.transformed(part,face*math.pi/2)
def archpath(width,spring,rise,base,steps=90):
    half=width/2
    # Pointed horseshoe shoulders, continuously curved rather than straight tapered bands.
    return [(-half,base),(-half,spring)]+[(half*u,spring+rise*max(0,1-abs(u)**1.6)**.73) for u in np.linspace(-1,1,steps)]+[(half,base)]
def arch(width,spring,rise,base,z,depth,thick,face=0,decoration=False):
    pts=archpath(width,spring,rise,base);part=Geometry();v=[]
    for zz in [z,z-depth]:
        for outer in [False,True]:
            for x,y in pts:
                v.append((x+(math.copysign(thick,x) if outer and x else 0),y+(thick if outer and y>=spring-.001 else 0),zz))
    q=len(pts);f=[]
    for i in range(q-1):
        for a,b in [(0,q),(2*q,3*q),(0,2*q),(q,3*q)]:f.append((a+i,a+i+1,b+i+1,b+i))
    f.extend([(0,q,3*q,2*q),(q-1,2*q-1,4*q-1,3*q-1)]);part.add(v,f,0)
    # Raised continuous beads along the carved arch moulding.
    part.tube([(x,y,z+.012) for x,y in pts],thick*.19,1,10)
    g.transformed(part,face*math.pi/2)
    if decoration:
        for i in range(23):
            u=-.96+i*1.92/22;x=width*.5*u;y=spring+rise*(1-abs(u)**1.6)**.73
            slope=-(rise*1.6*.73*math.copysign(abs(u)**.6,u)*max(1-abs(u)**1.6,.001)**(-.27))/(width*.5)
            normal=np.array([-slope,1]);normal=normal/np.linalg.norm(normal)
            leaf(x,y+thick*.4,z+.015,thick*1.85,face,0,-math.atan2(normal[0],normal[1]))
        scroll(-width*.5-thick, spring-.02,z+.025,thick*1.8,face,-1);scroll(width*.5+thick,spring-.02,z+.025,thick*1.8,face,1)
def cornice(y,w,d=None,detail=True):
    d=d or w
    for yy,delta,hh,mat in [(0,-.10,.055,0),(.055,.01,.055,1),(.11,.11,.065,0),(.17,.22,.045,1),(.225,.16,.045,0),(.265,.07,.035,1)]:g.box(0,y+yy,0,w+delta,hh,d+delta,mat)
    if detail:
        for f in range(4):
            for j in range(27):
                xx=(j-13)*w/28;fb(xx,y+.092,d/2+.035,.027,.047,.045,f,2)
            for j in range(19):
                xx=(j-9)*w/20;leaf(xx,y+.172,d/2+.12,.038,f)
            scroll(-w*.5-.055,y+.16,d*.5+.08,.088,f,-1);scroll(w*.5+.055,y+.16,d*.5+.08,.088,f,1)
def col(x,z,y,h,w,face=0):
    fb(x,y+h/2,z,w,h,.15,face)
    for dx in [-.32,-.12,.12,.32]:fb(x+dx*w,y+h/2,z+.079,.009,h*.91,.016,face,2)
    for dy,ww,hh,dd in [(0,w*1.65,.08,.25),(.08,w*1.4,.07,.22),(.16,w*1.14,.035,.18),(h-.08,w*1.18,.06,.19),(h,w*1.55,.07,.24),(h+.08,w*1.8,.065,.27)]:fb(x,y+dy,z,ww,hh,dd,face,1)
    for i in range(5):leaf(x+(i-2)*w*.20,y+h-.18,z+.09,w*.22,face)
def dome(x,y,z,r,h):
    for yy,s,hh in [(0,2.40,.05),(.065,2.23,.05),(.125,2.02,.05),(.175,1.90,.035)]:g.box(x,y+yy,z,r*s,hh,r*s,1)
    # Squared, rounded helmet roof, with a flattened lotus crown like the reference.
    rings=[]
    for t in np.linspace(0,1,45):
        radius=r*(.96+.10*math.sin(t*math.pi)-.75*t**2.70)
        rings.append((x,y+.19+t*h,z,radius,radius))
    g.loft(rings,96,0,3.6,.008,8)
    for a in np.linspace(0,math.tau,9)[:-1]:
        pts=[]
        for t in np.linspace(0,.99,42):
            radius=r*(.96+.10*math.sin(t*math.pi)-.75*t**2.70)
            ca=math.cos(a);sa=math.sin(a);pts.append((x+math.copysign(abs(ca)**(2/3.6),ca)*radius,y+.19+t*h,z+math.copysign(abs(sa)**(2/3.6),sa)*radius))
        g.tube(pts,r*.018,1,9)
    for face in range(4):
        part=Geometry()
        for i in range(7):
            xx=(i-3)*r*.22
            for j in range(1):
                # Raised lotus petals at the helmet's foot.
                p=Geometry();p.loft([(xx,y+.19,z+r*.96,r*.075,.006),(xx,y+.225,z+r*.99,r*.10,.012),(xx,y+.27,z+r*.98,.001,.001)],12,1)
                # Rotation around the individual dome, not the whole tower.
                aa=face*math.pi/2;v=[(x+(vx)*math.cos(aa)+(vz-z)*math.sin(aa),vy,z-(vx)*math.sin(aa)+(vz-z)*math.cos(aa)) for vx,vy,vz in p.v];part.add(v,p.f,1,True)
        g.transformed(part)
    g.box(x,y+.19+h,z,r*.55,.042,r*.55,1)
    for a in [0,math.pi/2,math.pi,math.pi*1.5]:
        g.ellipsoid((x+math.cos(a)*r*.105,y+.245+h,z+math.sin(a)*r*.105),(r*.105,r*.15,r*.105),1,24,16)
def niche_relief(y,w,z,face=0):
    part=Geometry();part.box(0,y+w*.31,z-.025,w*.56,w*.61,.035,2)
    for s in [-1,1]:
        xx=s*w*.23;part.box(xx,y+w*.28,z+.015,w*.09,w*.58,.06,0)
        for off in [-.023,.023]:part.box(xx+off,y+w*.28,z+.05,.008,w*.51,.009,1)
    part.box(0,y+.025,z+.015,w*.61,.055,.095,1)
    part.box(0,y+w*.54,z+.005,w*.57,.045,.085,1)
    g.transformed(part,face*math.pi/2)

def shaped_plinth(y,h,scale):
    # Stepped, indented footprint, shared by all moulding courses.
    outline=[(-1.26,-.94),(-1.04,-.94),(-1.04,-1.23),(-.64,-1.23),(-.64,-1.36),(.64,-1.36),(.64,-1.23),(1.04,-1.23),(1.04,-.94),(1.26,-.94),(1.26,.94),(1.04,.94),(1.04,1.23),(.64,1.23),(.64,1.36),(-.64,1.36),(-.64,1.23),(-1.04,1.23),(-1.04,.94),(-1.26,.94)]
    v=[(x*scale,yy,z*scale) for yy in [y-h/2,y+h/2] for x,z in outline];q=len(outline)
    faces=[tuple(reversed(range(q))),tuple(range(q,2*q))]+[(i,(i+1)%q,(i+1)%q+q,i+q) for i in range(q)]
    g.add(v,faces,0)

for y,h,sc in [(.055,.11,1.06),(.145,.07,1.09),(.235,.11,1.00),(.34,.10,.94),(.43,.08,.98),(.49,.045,.94),(.535,.045,.90)]:shaped_plinth(y,h,sc)
# Long raised forecourt, with moulded edges and recessed fascia panels.
g.box(0,.13,2.13,1.45,.25,2.39)
g.box(0,.30,2.13,1.57,.085,2.47,1)
g.box(0,.365,2.13,1.51,.045,2.43,1)
g.box(0,.035,2.13,1.51,.07,2.43)
for side in [-1,1]:
    for j in range(7):
        z=1.15+j*.31;g.box(side*.735,.165,z,.018,.14,.20,2)
        g.box(side*.749,.165,z,.012,.085,.145,0)
for j in range(5):
    x=(j-2)*.27;g.box(x,.165,3.335,.18,.14,.015,2);g.box(x,.165,3.346,.13,.085,.012,0)
g.box(0,.54,0,1.86,.05,1.86,2)
g.box(0,1.56,-.91,1.86,2.04,.18)
for x in [-.91,.91]:g.box(x,1.56,0,.18,2.04,1.86)
for x in [-.70,.70]:g.box(x,1.56,.91,.46,2.04,.18)
g.box(0,2.30,.91,.98,.52,.18)
for f in range(4):
    for x in [-.90,-.69,.69,.90]:col(x,.99,.53,1.89,.135,f)
    if f:
        fb(0,1.28,1.016,.83,1.46,.025,f,2)
        for j in range(4):arch(.60+j*.11,1.70,.42+j*.019,.57,1.07+j*.035,.07,.026,f,j==3)
        fb(0,1.14,1.038,.53,1.05,.025,f,0)
        for xx in [-.25,.25]:fb(xx,1.14,1.056,.018,1.05,.018,f,1)
    for j in range(16):leaf((j-7.5)*.11,2.42,1.05,.048,f)
for x in [-.49,.49]:g.box(x,1.10,1.46,.20,1.11,1.13)
for j in range(5):arch(.77+j*.055,1.62,.55+j*.032,.54,2.0-j*.006,1.12,.027)
for j in range(5):arch(.66+j*.10,1.56,.51+j*.025,.47,2.11-j*.035,.08,.030,0,j==4)
for x in [-.48,.61,-.61,.48]:col(x,2.06,.48,1.02,.10)
g.box(0,.48,2.05,1.32,.10,.32,1)
cornice(2.57,2.20)
for level,(y,w,r,h) in enumerate([(2.94,1.93,.285,.52),(3.87,1.23,.195,.40),(4.57,.73,.119,.28)]):
    core=w*.64;hh=[.77,.60,.40][level];g.box(0,y+hh/2,0,core,hh,core)
    for f in range(4):
        for xx in [-core*.43,core*.43]:col(xx,core/2+.01,y+.03,hh*.83,.09 if level==0 else .055,f)
        fb(0,y+hh*.29,core/2+.02,core*.44,hh*.56,.025,f,2)
        for j in range(3):arch(core*.45+j*core*.08,y+hh*.45,hh*.38,y+.015,core/2+.08+j*.022,.065,.018 if level else .024,f,j==2)
        niche_relief(y+.035,core*.54,core/2+.045,f)
    for x in [-1,1]:
        for z in [-1,1]:dome(x*w*.42,y+.02,z*w*.42,r,h)
    cornice(y+hh,w*.73,detail=level<2)
    for f in range(4):
        for j in range(9):
            xx=(j-4)*w*.083
            # Small upright decorative roof stones, with rounded tops.
            part=Geometry();part.loft([(xx,y+.025,w*.50,w*.039,w*.025),(xx,y+.07,w*.50,w*.042,w*.027),(xx,y+.14,w*.50,.001,.001)],16,1,2.6);g.transformed(part,f*math.pi/2)
for y,w,h in [(5.20,.56,.075),(5.28,.44,.09),(5.36,.53,.045),(5.44,.34,.09)]:g.box(0,y,0,w,h,w,1)
g.loft([(0,5.48+t*.38,0,.14*(math.sin(math.pi*t)**.7)+.001,.14*(math.sin(math.pi*t)**.7)+.001) for t in np.linspace(0,1,30)],64,0,2,.055,6)
validate_support_layout()
add_supports(g)
print('TOWER RAW',len(g.v),len(g.f),flush=True)
ob=g.object('Cham_tower_refined',[(.16,.18,.18),(.19,.205,.20),(.11,.125,.12)])
bpy.context.view_layer.objects.active=ob;ob.select_set(True)
bevel=ob.modifiers.new('Stone edge micro bevel','BEVEL');bevel.width=.0035;bevel.segments=2;bevel.limit_method='ANGLE';bevel.angle_limit=.65
bpy.ops.object.modifier_apply(modifier=bevel.name)
export_model(ob,OUT,'tower')
render_scene(ob,OUT,'tower',(8,-12,9),(0,-.55,2.8),8.0)
