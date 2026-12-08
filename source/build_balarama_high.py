import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from detail_geometry import *
OUT=Path(__file__).resolve().parent/'output'/'champa-high-detail';OUT.mkdir(parents=True,exist_ok=True)
SOURCE=Path(__file__).resolve().parent/'balarama-input.glb'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(SOURCE));meshes=[o for o in bpy.context.scene.objects if o.type=='MESH'];bpy.ops.object.select_all(action='DESELECT')
for o in meshes:o.select_set(True)
bpy.context.view_layer.objects.active=meshes[0];bpy.ops.object.join();ob=bpy.context.object;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
# Rebuild continuous junctions and remove the pitted seam artifacts in the earlier mesh.
rem=ob.modifiers.new('Continuous carved sandstone','REMESH');rem.mode='VOXEL';rem.voxel_size=.009;rem.use_smooth_shade=True;bpy.ops.object.modifier_apply(modifier=rem.name)
sm=ob.modifiers.new('Conservative sculpt relaxation','SMOOTH');sm.factor=.24;sm.iterations=4;bpy.ops.object.modifier_apply(modifier=sm.name)
ob.data.materials.clear()
colors=[(.36,.28,.19),(.40,.315,.22),(.11,.077,.047)]
for i,col in enumerate(colors):
    m=bpy.data.materials.new('Sandstone_'+str(i));m.diffuse_color=(*col,1);m.use_nodes=True;bs=m.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(*col,1);bs.inputs['Roughness'].default_value=.91;ob.data.materials.append(m)
for f in ob.data.polygons:f.material_index=0;f.use_smooth=True
# A fine displaced surface adds shallow tool traces without large artificial craters.
tex=bpy.data.textures.new('Fine weathered stone',type='CLOUDS');tex.noise_scale=.055;tex.noise_depth=2
dis=ob.modifiers.new('Shallow stone grain','DISPLACE');dis.texture=tex;dis.strength=.0018;dis.mid_level=.5;bpy.ops.object.modifier_apply(modifier=dis.name)
d=Geometry()
# Dense circlet beads and a layered floral crown.
for row,y in enumerate([3.68,3.735,3.80]):
    for j in range(41):
        t=-1+j/20;x=t*.38;z=.325-.13*t*t
        d.ellipsoid((x,y+.018*(1-t*t),z),(.014,.018,.015),1,18,12)
for j in range(7):
    x=(j-3)*.107;y=3.89+.028*(1-(x/.34)**2);z=.29-.12*(x/.40)**2
    for a in np.linspace(0,math.tau,7)[:-1]:d.ellipsoid((x+.025*math.cos(a),y+.029*math.sin(a),z),(.020,.031,.014),1,20,12,-a)
    d.ellipsoid((x,y,z+.022),(.020,.020,.011),1,24,16)
# Flower earrings, preserving the original facial relief.
for side in [-1,1]:
    # Flower earrings with a solid central drop.
    d.ellipsoid((side*.45,3.14,.16),(.068,.145,.045),0,40,28)
    for k in range(9):
        a=math.tau*k/9;d.ellipsoid((side*.45+.054*math.cos(a),3.14+.107*math.sin(a),.197),(.023,.035,.018),1,20,14,-a)
    d.ring((side*.45,3.14,.218),.031,.075,.008,1)
# Necklace with individual pointed pendants and upper-arm engraved bands.
for j in range(45):
    t=j/44;x=(2*t-1)*.48;y=2.77-.27*math.sin(t*math.pi);z=.25+.25*math.sin(t*math.pi)
    d.ellipsoid((x,y,z),(.025,.027,.022),1,20,14)
    if j%2==0:d.ellipsoid((x,y-.054,z-.002),(.027,.050,.018),1,20,16)
for side in [-1,1]:
    for y in [2.44,2.48,2.52]:d.ring((side*.65,y,.16),.155,.177,.010,1,'xz',64)
# Fine curls and leaves along the aureole, retaining the existing outline.
for side in [-1,1]:
    for j in range(10):
        y=2.85+j*.137;x=side*(.79-.027*j);z=-.22
        pts=[]
        for t in np.linspace(0,1,48):
            a=t*math.tau*1.15;r=.061*(1-.83*t);pts.append((x+side*r*math.sin(a),y+r*math.cos(a),z+.011*math.sin(t*math.pi)))
        d.tube(pts,.009,1,10)
orn=d.object('Balarama_carving_details',colors)
bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);orn.select_set(True);bpy.context.view_layer.objects.active=ob;bpy.ops.object.join();ob.name='Balarama_detailed'
export_model(ob,OUT,'balarama')
render_scene(ob,OUT,'balarama',(4.5,-13,6.0),(0,0,2.22),5.8)
