"""Build a static-editing rig from GNM v4 Body rest vertices, joint pivots and 64 linear weights."""
import numpy as np
import bpy
from mathutils import Vector

def convert(p):
    return np.asarray(p)[:,[0,2,1]]*[1,-1,1]

def build(data,fit):
    names=data['joint_names'].tolist()
    parents=data['joint_parent_indices']
    weights=data['skinning_weights']
    vertices,joints=convert(fit['v']),convert(fit['j'])
    if len(vertices)!=37105 or len(names)!=64 or weights.shape!=(64,37105):
        raise ValueError('GNM Body V4 rest shape required')
    if not np.all(np.isfinite(vertices)) or not np.all(np.isfinite(joints)) or not np.allclose(weights.sum(0),1,atol=1e-5) or weights.min()<0:
        raise ValueError('invalid bind pose or weights')
    scene=bpy.context.scene
    mesh=bpy.data.meshes.new('GNM Body V4 • quads')
    mesh.from_pydata(vertices.tolist(),[],data['quads'].tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),bool))
    uv=data['quad_uvs'].copy()
    if 'udim' not in fit:raise ValueError('supply official quad_udim_tiles as udim')
    if 'udim' in fit:
        uv[:,:,0]+=(fit['udim'][:,None]-1001)%10
        uv[:,:,1]+=(fit['udim'][:,None]-1001)//10
    mesh.uv_layers.new(name='Body UV').data.foreach_set('uv',uv.astype('f').ravel())
    ob=bpy.data.objects.new('Body • continuous skin',mesh)
    scene.collection.objects.link(ob)
    for name,values in zip(data['vertex_group_names'],data['vertex_groups']):
        ob.vertex_groups.new(name='region.'+str(name)).add(np.flatnonzero(values>.5).tolist(),1.,'REPLACE')
    arm=bpy.data.armatures.new('GNM 64 • LBS')
    rig=bpy.data.objects.new('Body pivots • rest',arm)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bones=[]
    for i,name in enumerate(names):
        b=arm.edit_bones.new(name)
        b.head=Vector(joints[i])
        kids=np.flatnonzero(parents==i)
        if len(kids):b.tail=Vector(joints[kids[0]])
        else:
            d=Vector(joints[i]-joints[parents[i]]).normalized()
            b.tail=b.head+d*(.009 if 'hand' in name else .018)
        if parents[i]>=0:b.parent=bones[parents[i]]
        bones.append(b)
    bpy.ops.object.mode_set(mode='OBJECT')
    for name,row in zip(names,weights):
        vg=ob.vertex_groups.new(name=name)
        for i in np.flatnonzero(row>0):vg.add([int(i)],float(row[i]),'REPLACE')
    mod=ob.modifiers.new('Linear skinning','ARMATURE');mod.object=rig
    rig.hide_render=True;rig.hide_set(True)
    ob['scope']='64 rest joints and linear weights. Bone roll derived in Blender. No procedural 88-bone rig or expression drivers.'
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    return ob,rig
