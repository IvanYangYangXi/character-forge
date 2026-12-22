"""Run with Blender in background, after loading the .blend. Never saves the scene."""
import bpy, json, hashlib, sys
from array import array
from pathlib import Path

out=Path(sys.argv[sys.argv.index('--')+1])
if out.suffix.lower()!='.json' or out.exists(): raise ValueError('Use a new .json output path.')
def fingerprint(*sources):
    h=hashlib.sha256()
    for collection,attr,width,typ in sources:
        a=array(typ,[0])*(len(collection)*width)
        collection.foreach_get(attr,a)
        h.update(str(len(a)).encode()+b'|')
        h.update(a.tobytes())
    return h.hexdigest()
scene=bpy.context.scene
info=dict(file=Path(bpy.data.filepath).name,blender=bpy.app.version_string,scene=scene.name,
          unit=scene.unit_settings.system,scale=scene.unit_settings.scale_length,
          frame=[scene.frame_start,scene.frame_end],camera=getattr(scene.camera,'name',None),
          objects=[],meshes={},images=[],missing=[],check_external_tiles=[])
for obj in sorted(scene.objects,key=lambda o:o.name):
    entry=dict(name=obj.name,type=obj.type,render=not obj.hide_render)
    if obj.data:entry['data']=obj.data.name
    if obj.type=='CAMERA':entry.update(lens=obj.data.lens,projection=obj.data.type)
    if obj.type=='MESH':
        m=obj.data
        entry['modifiers']=[v.type for v in obj.modifiers]
        if m.name not in info['meshes']:
            info['meshes'][m.name]=dict(vertices=len(m.vertices),faces=len(m.polygons),
              topology=fingerprint((m.edges,'vertices',2,'i'),(m.polygons,'loop_total',1,'i'),(m.loops,'vertex_index',1,'i')),
              basis=fingerprint((m.vertices,'co',3,'f')),
              uv={u.name:fingerprint((u.data,'uv',2,'f')) for u in m.uv_layers},
              keys={k.name:k.value for k in m.shape_keys.key_blocks} if m.shape_keys else {})
    info['objects'].append(entry)
for im in bpy.data.images:
    if im.source not in ('FILE','TILED','MOVIE','SEQUENCE'):continue
    packed=len(im.packed_files)
    info['images'].append(dict(name=im.name,source=im.source,packed=packed,colorspace=im.colorspace_settings.name))
    if im.source in ('SEQUENCE','TILED'):
        if not packed or im.source=='SEQUENCE' or packed<len(im.tiles):info['check_external_tiles'].append(im.name)
    elif not packed and not Path(bpy.path.abspath(im.filepath,library=im.library)).is_file():info['missing'].append(im.name)
with out.open('x',encoding='utf-8') as f:json.dump(info,f,ensure_ascii=False,indent=2)
print('Saved',out,len(info['objects']),'objects',len(info['meshes']),'meshes',len(info['missing']),'missing')
