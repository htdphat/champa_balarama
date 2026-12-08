import math,random,json,base64,array,zlib,gzip,struct
from pathlib import Path
import numpy as np
from mathutils import Vector
import bpy,bmesh
from smooth_material import smooth_vertex_occlusion

class Geometry:
    def __init__(self):self.v=[];self.f=[];self.m=[];self.s=[]
    def add(self,vs,fs,mat=0,smooth=False):
        off=len(self.v);self.v.extend(vs);self.f.extend(tuple(off+i for i in face) for face in fs);self.m.extend([mat]*len(fs));self.s.extend([smooth]*len(fs))
    def box(self,x,y,z,w,h,d,mat=0):
        vs=[(x+a*w/2,y+b*h/2,z+c*d/2) for a,b,c in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
        self.add(vs,[(0,3,2,1),(4,5,6,7),(0,4,7,3),(1,2,6,5),(3,7,6,2),(0,1,5,4)],mat)
    def ellipsoid(self,center,scale,mat=0,nu=40,nv=24,rot=0):
        x,y,z=center;rx,ry,rz=scale;vs=[];fs=[]
        for j in range(nv+1):
            v=math.pi*j/nv
            for i in range(nu):
                u=math.tau*i/nu;xx=rx*math.sin(v)*math.cos(u);yy=ry*math.cos(v)
                vs.append((x+xx*math.cos(rot)-yy*math.sin(rot),y+xx*math.sin(rot)+yy*math.cos(rot),z+rz*math.sin(v)*math.sin(u)))
        for j in range(nv):
            for i in range(nu):a=j*nu+i;b=j*nu+(i+1)%nu;fs.append((a,b,b+nu,a+nu))
        self.add(vs,fs,mat,True)
    def tube(self,points,radius,mat=0,sides=12,closed=False):
        pts=[Vector(p) for p in points];vs=[];fs=[]
        for j,p in enumerate(pts):
            tangent=(pts[(j+1)%len(pts)]-pts[j-1]) if closed else (pts[min(j+1,len(pts)-1)]-pts[max(j-1,0)])
            if tangent.length<1e-9:tangent=Vector((0,1,0))
            tangent.normalize();axis=Vector((0,0,1)) if abs(tangent.z)<.93 else Vector((1,0,0));a=tangent.cross(axis).normalized();b=tangent.cross(a).normalized()
            r=float(radius[j] if isinstance(radius,(list,tuple,np.ndarray)) else radius)
            for i in range(sides):
                v=p+r*(a*math.cos(math.tau*i/sides)+b*math.sin(math.tau*i/sides));vs.append(tuple(v))
        for j in range(len(pts) if closed else len(pts)-1):
            for i in range(sides):a=j*sides+i;b=j*sides+(i+1)%sides;c=((j+1)%len(pts))*sides+(i+1)%sides;d=((j+1)%len(pts))*sides+i;fs.append((a,b,c,d))
        if not closed:fs.extend([tuple(reversed(range(sides))),tuple((len(pts)-1)*sides+i for i in range(sides))])
        self.add(vs,fs,mat,True)
    def ring(self,c,rx,ry,r,mat=1,plane='xy',segments=64):
        x,y,z=c;pts=[]
        for i in range(segments):
            a=math.tau*i/segments
            pts.append((x+rx*math.cos(a),y+ry*math.sin(a),z) if plane=='xy' else (x+rx*math.cos(a),y,z+ry*math.sin(a)))
        self.tube(pts,r,mat,12,True)
    def loft(self,rings,segments=80,mat=0,square=2,ripple=0,lobes=8):
        vs=[];fs=[]
        for x,y,z,rx,rz in rings:
            for i in range(segments):
                a=math.tau*i/segments;c=math.cos(a);s=math.sin(a);r=1+ripple*math.cos(a*lobes)
                vs.append((x+math.copysign(abs(c)**(2/square),c)*rx*r,y,z+math.copysign(abs(s)**(2/square),s)*rz*r))
        for j in range(len(rings)-1):
            for i in range(segments):a=j*segments+i;b=j*segments+(i+1)%segments;fs.append((a,a+segments,b+segments,b))
        fs.extend([tuple(range(segments)),tuple(reversed([(len(rings)-1)*segments+i for i in range(segments)]))]);self.add(vs,fs,mat,True)
    def transformed(self,other,angle=0,offset=(0,0,0),scale=1):
        ca=math.cos(angle);sa=math.sin(angle);ox,oy,oz=offset;vs=[(ox+scale*(x*ca+z*sa),oy+scale*y,oz+scale*(-x*sa+z*ca)) for x,y,z in other.v]
        off=len(self.v);self.v.extend(vs);self.f.extend(tuple(off+i for i in f) for f in other.f);self.m.extend(other.m);self.s.extend(other.s)
    def object(self,name,colors):
        me=bpy.data.meshes.new(name);me.from_pydata([(x,-z,y) for x,y,z in self.v],[],self.f);me.update();ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob)
        for i,color in enumerate(colors):
            m=bpy.data.materials.new(name+'_'+str(i));m.diffuse_color=(*color,1);m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*color,1);bs.inputs['Roughness'].default_value=.88
            tex=m.node_tree.nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=135
            bump=m.node_tree.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.17;bump.inputs['Distance'].default_value=.008;m.node_tree.links.new(tex.outputs['Fac'],bump.inputs['Height']);m.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal']);me.materials.append(m)
        for i,f in enumerate(me.polygons):f.material_index=self.m[i];f.use_smooth=self.s[i]
        bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free();me.update()
        return ob

def bezier(a,b,c,d,steps=36):
    return [tuple((1-t)**3*np.array(a)+3*(1-t)**2*t*np.array(b)+3*(1-t)*t*t*np.array(c)+t**3*np.array(d)) for t in np.linspace(0,1,steps)]

def render_scene(ob,out,key,cam=(8,-12,8),target=(0,0,2.7),ortho=7.6):
    def aim(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.025));floor=bpy.context.object;m=bpy.data.materials.new('Backdrop');m.diffuse_color=(.085,.095,.09,1);floor.data.materials.append(m)
    bpy.ops.object.camera_add(location=cam);camera=bpy.context.object;aim(camera,target);camera.data.type='ORTHO';camera.data.ortho_scale=ortho;bpy.context.scene.camera=camera
    for loc,power,size in [((-5,-8,10),1500,5),((6,-2,6),600,5),((0,6,9),1400,4)]:
        bpy.ops.object.light_add(type='AREA',location=loc);l=bpy.context.object;l.data.energy=power;l.data.size=size;aim(l,target)
    sc=bpy.context.scene;sc.render.engine='CYCLES';sc.cycles.samples=36;sc.cycles.use_denoising=False;sc.world.color=(.18,.18,.18);sc.view_settings.view_transform='AgX';sc.render.resolution_x=1000;sc.render.resolution_y=1100;sc.render.resolution_percentage=100
    sc.render.filepath=str(out/(key+'-preview.png'));bpy.ops.wm.save_as_mainfile(filepath=str(out/(key+'.blend')));bpy.ops.render.render(write_still=True)

def export_model(ob,out,key,ao=True):
    out.mkdir(exist_ok=True,parents=True);bpy.context.view_layer.objects.active=ob
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True)
    me=ob.data;me.calc_loop_triangles();normals=me.corner_normals
    vs=[];ns=[];cs=[];ids=[];lookup={};base=[]
    for tri in me.loop_triangles:
        material=me.materials[me.polygons[tri.polygon_index].material_index];color=material.diffuse_color[:3]
        for li in tri.loops:
            vi=me.loops[li].vertex_index;v=me.vertices[vi].co;n=normals[li].vector
            k=(vi,tuple(round(float(a),4) for a in n),tuple(color))
            if k not in lookup:
                lookup[k]=len(vs);vs.append((v.x,v.z,-v.y));ns.append((n.x,n.z,-n.y));cs.append(color);base.append((vi,tuple(n)))
            ids.append(lookup[k])
    p=np.array(vs,dtype='<f4');n=np.array(ns,dtype='<f4');c=np.array(cs,dtype='<f4');indices=np.array(ids,dtype='<u4')
    if ao:
        from mathutils.bvhtree import BVHTree
        bvh=BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get());cache={}
        # Cache spatial samples: details share nearby ambient light, geometry is retained at full resolution.
        for i,(pos,nor) in enumerate(zip(p,n)):
            k=(*np.round(pos/.035).astype(int),*np.round(nor*4).astype(int))
            if k not in cache:
                P=Vector((float(pos[0]),float(-pos[2]),float(pos[1])));N=Vector((float(nor[0]),float(-nor[2]),float(nor[1]))).normalized();t=N.cross(Vector((0,0,1)) if abs(N.z)<.9 else Vector((0,1,0))).normalized();b=N.cross(t);occ=0
                for j in range(6):
                    a=j*math.tau/6;direction=(N*.5+(t*math.cos(a)+b*math.sin(a))*.866).normalized();hit,_,_,dist=bvh.ray_cast(P+N*.005,direction,.45)
                    if hit is not None:occ+=1-.3*dist/.45
                cache[k]=max(.22,1-occ/6*.88)
            # Very restrained color variation, stone texture is also evaluated in the viewer shader.
            weather=.97+.025*math.sin(pos[0]*23+pos[1]*16+pos[2]*31)
            c[i]*=cache[k]*weather
        print(key,'AO samples',len(cache),flush=True)
    if ao:c=smooth_vertex_occlusion(c,np.array(cs,dtype='<f4'),indices)
    # Store accurate float normals and positions for the editable master.
    np.savez_compressed(out/(key+'-mesh.npz'),p=p,n=n,c=c,i=indices)
    # Portable GLB, with baked vertex ambient shading and full real geometry.
    attrs=[p,n,c,indices];blob=b'';views=[];access=[]
    for ar,typ in zip(attrs,['VEC3','VEC3','VEC3','SCALAR']):
        views.append({'buffer':0,'byteOffset':len(blob),'byteLength':ar.nbytes});blob+=ar.tobytes();a={'bufferView':len(views)-1,'componentType':5125 if typ=='SCALAR' else 5126,'count':len(ar),'type':typ}
        if len(views)==1:a.update(min=p.min(0).tolist(),max=p.max(0).tolist())
        access.append(a)
    doc={'asset':{'version':'2.0','generator':'Champa Heritage detailed geometry'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0,'name':key}],'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'COLOR_0':2},'indices':3,'material':0}]}],'materials':[{'doubleSided':True,'pbrMetallicRoughness':{'baseColorFactor':[1,1,1,1],'metallicFactor':0,'roughnessFactor':.88}}],'buffers':[{'byteLength':len(blob)}],'bufferViews':views,'accessors':access}
    j=json.dumps(doc).encode();j+=b' '*((-len(j))%4);blob+=b'\0'*((-len(blob))%4)
    (out/(key+'.glb')).write_bytes(struct.pack('<III',0x46546c67,2,28+len(j)+len(blob))+struct.pack('<II',len(j),0x4e4f534a)+j+struct.pack('<II',len(blob),0x004e4942)+blob)
    # Quantized web payload. Decode once when the visitor selects the model.
    lo=p.min(0);span=np.maximum(p.max(0)-lo,1e-8);q=np.rint((p-lo)/span*65535).astype('<u2');nn=np.rint(np.clip(n,-1,1)*32767).astype('<i2');cc=np.rint(np.clip(c,0,1)*255).astype('u1')
    b=q.tobytes()+nn.tobytes()+cc.tobytes();b+=b'\0'*((-len(b))%4);b+=indices.tobytes()
    meta={'key':key,'vertices':len(p),'triangles':len(indices)//3,'min':lo.tolist(),'span':span.tolist(),'count':len(indices),'bytes':len(b),'payload':base64.b64encode(gzip.compress(b,compresslevel=7)).decode()}
    (out/(key+'.js')).write_text('window.registerModel('+json.dumps(meta,separators=(',',':'))+');')
    (out/(key+'-stats.json')).write_text(json.dumps({k:v for k,v in meta.items() if k!='payload'},indent=2))
    print('EXPORTED',key,len(p),'vertices',len(indices)//3,'triangles',flush=True)
