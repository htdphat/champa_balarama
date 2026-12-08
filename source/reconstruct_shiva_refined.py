"""Closed sculptural volume and multi-view color registration from the supplied views."""
from pathlib import Path
import json,base64,gzip,struct,math
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import distance_transform_edt,map_coordinates,gaussian_filter
from skimage.measure import marching_cubes

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'output'/'champa-refined';OUT.mkdir(parents=True,exist_ok=True)
paths={
 'front':ROOT/'reference'/'Ảnh màn hình 2026-12-07 lúc 22.38.24.png',
 'right':ROOT/'reference'/'Ảnh màn hình 2026-12-07 lúc 22.38.29.png',
 'back':ROOT/'reference'/'Ảnh màn hình 2026-12-07 lúc 22.38.34.png',
 'left':ROOT/'reference'/'Ảnh màn hình 2026-12-07 lúc 22.38.38.png'}
# Traced stone outlines: projections of the actual sculpture rather than generic anatomy.
polygons={
 'front':[(133,20),(149,14),(198,12),(222,17),(230,30),(234,49),(245,54),(254,68),(259,94),(261,122),(267,138),(286,149),(305,167),(313,192),(321,215),(312,231),(308,245),(316,267),(320,303),(318,337),(308,366),(320,396),(341,425),(361,461),(375,499),(380,536),(375,553),(363,562),(332,568),(71,570),(41,564),(25,550),(19,530),(20,494),(28,461),(43,434),(63,411),(79,395),(78,376),(77,346),(73,313),(72,282),(75,255),(83,235),(69,222),(61,212),(57,195),(58,178),(65,173),(80,151),(99,136),(109,118),(114,87),(117,65),(126,54),(131,47)],
 'back':[(145,26),(169,23),(222,26),(256,32),(266,44),(269,66),(274,105),(288,129),(299,154),(310,181),(322,211),(315,224),(311,254),(309,287),(313,321),(325,342),(328,377),(329,425),(326,454),(313,468),(283,473),(75,475),(53,471),(48,459),(51,421),(54,381),(53,352),(59,336),(68,329),(72,312),(80,309),(82,290),(82,254),(78,228),(72,215),(73,194),(81,169),(95,146),(110,124),(121,105),(126,77),(130,48),(137,32)],
 'right':[(137,1),(160,0),(190,2),(222,7),(231,20),(242,25),(260,42),(270,69),(279,96),(283,120),(288,137),(295,157),(303,171),(307,199),(308,247),(312,300),(314,352),(316,404),(319,460),(319,484),(308,496),(286,500),(115,507),(89,499),(81,487),(77,458),(72,423),(71,386),(76,350),(89,322),(96,306),(100,287),(94,275),(92,254),(100,236),(115,218),(128,209),(135,195),(131,186),(119,180),(116,164),(114,143),(117,120),(123,98),(128,76),(130,49),(133,25)],
 'left':[(129,30),(152,24),(189,22),(212,27),(221,40),(225,77),(232,100),(239,127),(243,155),(247,181),(253,196),(258,210),(260,243),(258,272),(254,292),(261,320),(269,348),(270,384),(263,422),(256,458),(253,490),(246,516),(233,537),(210,548),(91,552),(49,547),(32,533),(31,507),(33,471),(39,433),(47,393),(50,361),(47,331),(43,306),(43,270),(44,234),(43,194),(50,166),(58,137),(61,106),(64,76),(68,41),(81,32),(101,33),(114,37)]}
images={};masks={};sdfs={}
for key,path in paths.items():
    im=Image.open(path).convert('RGB');mask=Image.new('L',im.size);ImageDraw.Draw(mask).polygon(polygons[key],fill=255);m=np.asarray(mask)>0
    a=np.asarray(im).astype('f4')/255
    # Extend nearest foreground texels to the border to prevent gray-background seams.
    _,nearest=distance_transform_edt(~m,return_indices=True);a[~m]=a[nearest[0][~m],nearest[1][~m]]
    images[key]=a;masks[key]=m;sdfs[key]=distance_transform_edt(~m)-distance_transform_edt(m)

STEP=.010
xs=np.arange(-1.76,1.76+STEP,STEP,dtype='f4');ys=np.arange(-.05,5.08+STEP,STEP,dtype='f4');zs=np.arange(-.52,1.87+STEP,STEP,dtype='f4')
X,Y=np.meshgrid(xs,ys,indexing='ij');scale=5/554
U=197+X/scale;V=568-Y/scale
def sample2(a,u,v):
    return map_coordinates(a,[v.ravel(),u.ravel()],order=1,mode='nearest').reshape(u.shape)
frontSDF=sample2(sdfs['front'],U,V)*scale
bscale=5/450;BU=188-X/bscale;BV=475-Y/bscale
backSDF=sample2(sdfs['back'],BU,BV)*bscale
backSDF=np.maximum(backSDF,frontSDF-.025)

def mound(cx,cy,rx,ry,baseline,depth):
    r=((X-cx)/rx)**2+((Y-cy)/ry)**2
    return np.where(r<1,baseline+depth*np.sqrt(np.maximum(0,1-r)),-.18)
front=np.full_like(X,-.14)
# The lower garment is one continuous truncated stone mass, not separate rounded knees.
lapWidth=np.interp(Y,[0,.20,.55,.90,1.20,1.54],[1.59,1.59,1.48,1.29,1.04,.76])
lap=.79+.90*np.maximum(0,1-(X/(lapWidth+.16))**2)**.38
lap-=.06*np.cos(Y*1.7)
blend=np.clip((Y-1.13)/.47,0,1);blend=blend*blend*(3-2*blend)
lap-=.68*blend
front=np.maximum(front,np.where((Y>.015)&(Y<1.60),lap,-.18))
# Carved torso, shoulders and upper arms remain tied to the backing slab.
front=np.maximum(front,mound(0,2.30,.91,.86,.36,.63))
for side in [-1,1]:
    front=np.maximum(front,mound(side*.83,2.66,.34,.33,.38,.57))
    front=np.maximum(front,mound(side*.94,2.13,.265,.62,.45,.61))
    front=np.maximum(front,mound(side*.87,1.80,.30,.28,.65,.63))
def arm_segment(ax,ay,bx,by,r,base,depth):
    dx=bx-ax;dy=by-ay;t=np.clip(((X-ax)*dx+(Y-ay)*dy)/(dx*dx+dy*dy),0,1);rr=((X-ax-t*dx)**2+(Y-ay-t*dy)**2)/r**2
    return np.where(rr<1,base+depth*np.sqrt(np.maximum(0,1-rr)),-.18)
front=np.maximum(front,arm_segment(-.93,1.73,-.13,1.93,.21,1.03,.31))
front=np.maximum(front,arm_segment(.92,1.88,.07,1.60,.19,1.02,.35))
front=np.maximum(front,mound(-.08,1.99,.23,.41,1.16,.25))
front=np.maximum(front,mound(.08,1.63,.30,.13,1.20,.18))
# Narrow neck and the original broad, open-eyed face.
front=np.maximum(front,mound(-.045,2.98,.31,.27,.49,.38))
r=((X+.07)/.43)**2+((Y-3.47)/.55)**4
head=.46+.59*np.sqrt(np.maximum(0,1-r))
def G(cx,cy,rx,ry):return np.exp(-((X-cx)/rx)**2-((Y-cy)/ry)**2)
head+=.06*G(-.07,3.40,.10,.20)+.06*G(-.07,3.31,.14,.08)
head-=.035*(G(-.27,3.58,.13,.075)+G(.13,3.58,.13,.075))
head+=.03*(G(-.27,3.60,.075,.06)+G(.13,3.60,.075,.06))
head+=.03*G(-.07,3.18,.20,.045)+.02*G(-.07,3.10,.20,.05)
front=np.maximum(front,np.where(r<1,head,-.18))
for side in [-1,1]:front=np.maximum(front,mound(side*.45-.07,3.48,.075,.32,.40,.31))
# The crown is constructed as a round capped cylinder in the solid field below.
crownRadius=np.interp(Y,[3.81,3.92,4.05,4.75,5.02],[.46,.455,.43,.425,.39])
cr=.57+.58*np.sqrt(np.maximum(0,1-((X+.115)/crownRadius)**2))
cr+=.015*G(0,3.99,.55,.035)+.020*G(0,4.13,.55,.035)
# Do not extend the frontal image into a rectangular crown block.
# Front photograph supplies shallow, registered relief at the scale of the carved motifs.
rgb=np.stack([sample2(images['front'][:,:,j],U,V) for j in range(3)],axis=-1);luma=rgb@np.array([.2126,.7152,.0722]);detail=luma-gaussian_filter(luma,1.7)
front+=np.clip(detail,-.18,.18)*.115
front=gaussian_filter(front,.70)

# One watertight solid: front relief, thick backing, and the separately traced back silhouette.
volume=np.empty((len(xs),len(ys),len(zs)),dtype='f4')
for j,z in enumerate(zs):
    blend=float(np.clip((z+.36)/.45,0,1));sdf=frontSDF*blend+backSDF*(1-blend)
    backPlane=-.405+.013*np.sin(X*1.2)*np.sin(Y*.8)
    main=np.maximum.reduce([np.full_like(X,z)-front,backPlane-z,sdf])
    # A separate flat backing and cylindrical crown, with a rounded top rim.
    # This preserves their distinct top silhouettes in high camera views.
    crownCX=-.105-.025*np.clip((Y-3.85)/1.15,0,1)
    radius=np.interp(Y,[3.83,3.98,4.15,4.70,4.97],[.455,.45,.43,.42,.397])
    radius+=.010*np.exp(-((Y-3.99)/.025)**2)+.010*np.exp(-((Y-4.12)/.020)**2)
    radial=np.sqrt(((X-crownCX)/radius)**2+((z-.55)/.59)**2)
    cylinder=(radial-1)*.43
    cylinder=np.maximum.reduce([cylinder,3.84-Y,Y-4.975])
    # Roll the cap rim instead of leaving a sharp projected-image edge.
    q=np.maximum((radial-1)*.43+.018,0)**2+np.maximum(Y-4.957,0)**2
    cylinder=np.where(Y>4.94,np.sqrt(q)-.018,cylinder)
    main=np.where((Y>3.97)&(z>.07),np.maximum(main,z-.07),main)
    main=np.minimum(main,cylinder)
    volume[:,:,j]=main
print('VOLUME',volume.shape,flush=True)
verts,faces,normals,_=marching_cubes(volume,0,spacing=(STEP,STEP,STEP),allow_degenerate=False)
verts+=np.array([xs[0],ys[0],zs[0]],dtype='f4')
del volume
back=verts[:,2]<-.39
if np.median(normals[back,2])>0:normals=-normals
faceNormals=np.cross(verts[faces[:,1]]-verts[faces[:,0]],verts[faces[:,2]]-verts[faces[:,0]])
if np.median(np.sum(faceNormals*normals[faces[:,0]],axis=1))<0:faces=faces[:,[0,2,1]]

# Multi-view image registration. Frontal relief uses the frontal view; the flat back
# and side thickness use the appropriate supplied views, including the original marks.
x,y,z=verts.T;nx,ny,nz=normals.T
# Color projection uses the broad surface normal, not the tiny chisel/grain slopes.
for _ in range(8):
    av=normals[faces].mean(1)
    count=np.maximum(np.bincount(faces.ravel(),minlength=len(normals)),1)
    new=np.stack([np.bincount(faces.ravel(),weights=np.repeat(av[:,j],3),minlength=len(normals))/count for j in range(3)],axis=1)
    normalsColor=normals*.15+new*.85
    normalsColor/=np.maximum(np.linalg.norm(normalsColor,axis=1)[:,None],1e-9)
    # Keep the exported normal detail; only the texture registration is smoothed.
    if _==0:sourceNormals=normals.copy()
    normals=normalsColor.astype('f4')
nx,ny,nz=normals.T
def color(key,u,v):
    a=images[key];return np.stack([map_coordinates(a[:,:,j],[v,u],order=1,mode='nearest') for j in range(3)],axis=1)
cf=color('front',197+x/scale,568-y/scale)
cb=color('back',188-x/bscale,475-y/bscale)
csR=color('right',244-z/.00994,503-y/.00994)
u0=np.interp(y,[0,1,2,3.5,5.02],[80,80,91,108,108])
csL=color('left',u0+z/.00955,552-y/.00955)
# Normalize broad exposure differences while preserving real color and surface wear.
csL=np.clip(csL*1.21+.012,0,1);cb=np.clip(cb*1.12,0,1)
sideR=np.maximum(nx,0)**5;sideL=np.maximum(-nx,0)**5
backW=np.maximum(-nz,0)**3*np.clip((-.22-z)/.17,0,1)
frontW=(.03+np.maximum(nz,0)**5)*(1-backW)
faceCore=np.clip((z-.73)/.28,0,1)*np.clip((.48-abs(x+.07))/.12,0,1)*np.clip((y-2.94)/.10,0,1)*np.clip((3.94-y)/.10,0,1)
frontW+=faceCore*8
weights=frontW+backW+sideR+sideL+1e-9
colors=(cf*frontW[:,None]+cb*backW[:,None]+csR*sideR[:,None]+csL*sideL[:,None])/weights[:,None]
# Top cap and horizontal shoulders use high-angle source views instead of
# stretched border rows from the frontal photograph.
from scipy.optimize import least_squares
def high_camera(kind):
    if kind=='positive':
        filename='Ảnh màn hình 2026-12-07 lúc 22.56.30.png'
        world=np.array([[-.13,4.975,.55],[-.10,3.92,1.12],[-.07,3.30,1.10],[-.83,2.68,.81],[.83,2.68,.81],[0,1.94,1.38],[0,.16,1.61],[-1.38,.25,1.06],[1.38,.25,1.06],[0,4.96,-.38]],dtype='f4')
        pixels=np.array([[601,282],[606,436],[603,528],[548,512],[744,552],[598,660],[658,855],[497,738],[787,780],[653,249]],dtype='f4')
        guess=[.57,.52,139,651,547]
    else:
        filename='Ảnh màn hình 2026-12-07 lúc 22.56.53.png'
        world=np.array([[-.13,4.975,.55],[-.1,3.92,1.12],[-.07,3.3,1.1],[-.83,2.68,.81],[.83,2.68,.81],[0,1.94,1.38],[0,.16,1.61],[-1.38,.25,1.06],[1.38,.25,1.06],[0,4.96,-.38]],dtype='f4')
        pixels=np.array([[764,291],[776,410],[795,494],[661,481],[827,528],[789,621],[768,735],[654,751],[863,674],[707,274]],dtype='f4')
        guess=[-.59,.50,103,748,522]
    image=np.asarray(Image.open(ROOT/'reference'/filename).convert('RGB'),dtype='f4')/255
    def project(points,params):
        yaw,pitch,scale,tx,ty=params
        right=np.array([np.cos(yaw),0,-np.sin(yaw)])
        up=np.array([-np.sin(yaw)*np.sin(pitch),np.cos(pitch),-np.cos(yaw)*np.sin(pitch)])
        rel=points-np.array([0,2.5,.4]);return np.c_[rel@right*scale+tx,-rel@up*scale+ty]
    fit=least_squares(lambda a:(project(world,a)-pixels).ravel(),guess,loss='soft_l1',f_scale=10,max_nfev=300)
    uv=project(verts,fit.x);values=np.stack([map_coordinates(image[:,:,j],[uv[:,1],uv[:,0]],order=1,mode='nearest') for j in range(3)],axis=1)
    return values,fit.x
highR,fitR=high_camera('positive');highL,fitL=high_camera('negative')
print('High-view projection fits',fitR.tolist(),fitL.tolist(),flush=True)
from register_stone_views import registered_colors
confidenceR=np.ones(len(verts),dtype='f4');confidenceL=confidenceR.copy()
for stamp,label in [('22.56.30','right'),('22.56.53','left')]:
    try:
        values,confidence,direction=registered_colors(ROOT,stamp,verts,normals,images['front'],masks['front'],front,xs,ys,scale)
        if label=='right':highR=values;confidenceR=confidence
        else:highL=values;confidenceL=confidence
    except (ValueError,RuntimeError) as exception:print('Registration fallback',stamp,str(exception),flush=True)
top=np.clip((ny-.25)/.55,0,1)
cap=(y>4.92)&(((x+.13)/.46)**2+((z-.55)/.62)**2<1.05)
# Uniform, sampled cap stone with a restrained mineral pattern avoids seams
# between the cylinder lid and the higher flat backing.
sumConfidence=np.maximum(confidenceR+confidenceL,1e-6)
capColor=(highR*confidenceR[:,None]+highL*confidenceL[:,None])/sumConfidence[:,None]
amount=top*np.clip(sumConfidence,0,1)*.92
colors=colors*(1-amount[:,None])+capColor*amount[:,None]
# Direct disk-to-ellipse registration of the visible crown top; unlike the old
# frontal projection this supplies a genuine cap surface in high views.
photo=np.asarray(Image.open(ROOT/'reference'/'Ảnh màn hình 2026-12-07 lúc 22.56.30.png').convert('RGB'),dtype='f4')/255
ca=np.cos(.52);sa=np.sin(.52);dx=x+.13;dz=z-.55
cu=601+(dx*ca-dz*sa)*145;cv=283+(dx*sa+dz*ca)*45
topColors=np.stack([map_coordinates(photo[:,:,j],[cv,cu],order=1,mode='nearest') for j in range(3)],axis=1)
blendCap=np.clip((y-4.93)/.04,0,1)*np.clip((ny-.4)/.5,0,1)*cap
colors=colors*(1-blendCap[:,None])+topColors*blendCap[:,None]
# Register the narrow top face of the backing slab independently. Its pixels
# cannot be recovered by extending the vertical front or side projections.
s=np.clip((x+.52)/1.04,0,1);t=np.clip((z+.42)/.49,0,1)
bu=(619+125*s)*(1-t)+(581+154*s)*t
bv=(238+18*s)*(1-t)+(263+16*s)*t
backTopColors=np.stack([map_coordinates(photo[:,:,j],[bv,bu],order=1,mode='nearest') for j in range(3)],axis=1)
backTop=np.clip((y-4.84)/.13,0,1)*np.clip((ny-.30)/.55,0,1)*np.clip((.12-z)/.08,0,1)
colors=colors*(1-backTop[:,None])+backTopColors*backTop[:,None]
# Clean non-projectable tiny edge slivers with nearby registered stone colors.
grain=np.sin(x*113+y*87+z*133)*.008
colors=np.clip(colors+grain[:,None],0,1)
colors=np.where(colors<=.04045,colors/12.92,((colors+.055)/1.055)**2.4).astype('<f4')
p=verts.astype('<f4');n=sourceNormals.astype('<f4');indices=faces.astype('<u4').ravel();c=colors
np.savez_compressed(OUT/'shiva-mesh.npz',p=p,n=n,c=c,i=indices)
# GLB with actual solid geometry and per-vertex colors in linear space.
blob=b'';views=[];access=[]
for ar,typ in zip([p,n,c,indices],['VEC3','VEC3','VEC3','SCALAR']):
    views.append({'buffer':0,'byteOffset':len(blob),'byteLength':ar.nbytes});blob+=ar.tobytes();a={'bufferView':len(views)-1,'componentType':5125 if typ=='SCALAR' else 5126,'count':len(ar),'type':typ}
    if len(views)==1:a.update(min=p.min(0).tolist(),max=p.max(0).tolist())
    access.append(a)
doc={'asset':{'version':'2.0','generator':'Shiva multiview reconstruction'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':'Shiva_Dai_Huu_multiview'}],'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'COLOR_0':2},'indices':3,'material':0}]}],'materials':[{'doubleSided':True,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0,'roughnessFactor':1}}],'buffers':[{'byteLength':len(blob)}],'bufferViews':views,'accessors':access}
j=json.dumps(doc).encode();j+=b' '*((-len(j))%4);blob+=b'\0'*((-len(blob))%4)
(OUT/'shiva.glb').write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(blob),0x004e4942)+blob)
lo=p.min(0);span=np.maximum(p.max(0)-lo,1e-8);q=np.rint((p-lo)/span*65535).astype('<u2');nn=np.rint(np.clip(n,-1,1)*32767).astype('<i2');cc=np.rint(np.clip(c,0,1)*255).astype('u1')
b=q.tobytes()+nn.tobytes()+cc.tobytes();b+=b'\0'*((-len(b))%4);b+=indices.tobytes()
meta={'key':'shiva','vertices':len(p),'triangles':len(indices)//3,'min':lo.tolist(),'span':span.tolist(),'count':len(indices),'bytes':len(b),'payload':base64.b64encode(gzip.compress(b,compresslevel=7)).decode()}
(OUT/'shiva.js').write_text('window.registerModel('+json.dumps(meta,separators=(',',':'))+');')
(OUT/'shiva-stats.json').write_text(json.dumps({k:v for k,v in meta.items() if k!='payload'},indent=2))
print('RECONSTRUCTED',len(p),'vertices',len(indices)//3,'triangles',flush=True)
