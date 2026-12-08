from pathlib import Path
import bpy,json,base64,struct,array
from mathutils import Vector

ROOT=Path(__file__).resolve().parent;OUT=ROOT/'output'/'champa-refined'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(OUT/'shiva.glb'))
ob=next(o for o in bpy.context.scene.objects if o.type=='MESH');ob.name='Shiva_Dai_Huu_from_supplied_views'
bpy.context.view_layer.objects.active=ob;bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
# Neutral viewing material, preserving the registered photographic stone colors.
m=ob.data.materials[0];m.use_nodes=True;nodes=m.node_tree.nodes;bs=nodes.get('Principled BSDF');bs.inputs['Roughness'].default_value=1
v=nodes.new('ShaderNodeVertexColor');v.layer_name=ob.data.color_attributes[0].name
em=nodes.new('ShaderNodeEmission');em.inputs['Strength'].default_value=1;m.node_tree.links.new(v.outputs['Color'],em.inputs['Color']);m.node_tree.links.new(em.outputs['Emission'],nodes.get('Material Output').inputs['Surface'])
bpy.ops.object.camera_add(location=(0,-9,2.7));cam=bpy.context.object;cam.rotation_euler=(Vector((0,-.55,2.5))-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.type='ORTHO';cam.data.ortho_scale=6.0;bpy.context.scene.camera=cam
sc=bpy.context.scene;sc.world.color=(.10,.11,.10);sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=False;sc.render.resolution_x=800;sc.render.resolution_y=1000;sc.view_settings.view_transform='Standard'
bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'shiva.blend'))
print('BLENDER_SAVED',flush=True)
