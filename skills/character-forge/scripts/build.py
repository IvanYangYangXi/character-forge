"""Blender background generator. Load only via forge.py into a factory scene."""
import sys,json,math
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from geometry import loft,groom,cubic

root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
cfg=json.loads((root/'resolved.json').read_text(encoding='utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
W,H=cfg['size']
cx=cfg['axis']
foot=cfg['floor']
scale=cfg['m_per_pixel']
def world(v):
    x,y,d=v
    return ((x-cx)*scale,-d*scale,(foot-y)*scale)


def material(name,m):
    ma=bpy.data.materials.new(name)
    ma.use_nodes=True
    nodes=ma.node_tree.nodes
    link=ma.node_tree.links.new
    p=nodes.get('Principled BSDF')
    col=(*m['linear'],1)
    ma.diffuse_color=col
    p.inputs['Base Color'].default_value=col
    p.inputs['Roughness'].default_value=m.get('roughness',.46)
    p.inputs['Metallic'].default_value=m.get('metallic',0)
    if m.get('skin'):
        p.inputs['Subsurface Weight'].default_value=.075
        p.inputs['Subsurface Scale'].default_value=.0012
    if m.get('micro'):
        tex=nodes.new('ShaderNodeTexNoise')
        tex.location=(-800,-150)
        tex.inputs['Scale'].default_value=m.get('frequency',750.)
        tex.inputs['Detail'].default_value=2.5
        c=nodes.new('ShaderNodeTexCoord');c.location=(-1020,-150)
        link(c.outputs['Object'],tex.inputs['Vector'])
        bump=nodes.new('ShaderNodeBump');bump.location=(-325,-310)
        bump.inputs['Distance'].default_value=m['micro']
        bump.inputs['Strength'].default_value=.28
        link(tex.outputs['Fac'],bump.inputs['Height'])
        link(bump.outputs['Normal'],p.inputs['Normal'])
        rough=nodes.new('ShaderNodeMapRange');rough.location=(-365,20)
        r=m.get('roughness',.46)
        rough.inputs['To Min'].default_value=max(0,r-.085)
        rough.inputs['To Max'].default_value=min(1,r+.085)
        link(tex.outputs['Fac'],rough.inputs[0])
        link(rough.outputs[0],p.inputs['Roughness'])
    return ma


mats={name:material(name,m) for name,m in cfg['materials'].items()}
groups={}
def group(key):
    if key not in groups:
        c=bpy.data.collections.new(key)
        scene.collection.children.link(c);groups[key]=c
    return groups[key]


def obj(item,data):
    o=bpy.data.objects.new(item['name'],data)
    group(item['group']).objects.link(o)
    data.materials.append(mats[item['mat']])
    return o


def mesh(part):
    r=loft(part['rows'],part.get('smooth',.04),part.get('relief',[]),part.get('sides',48),part.get('pleats',[0,0]))
    h,n=r.shape[:2]
    points=[world(v) for v in r.reshape(-1,3)]
    # Ring index advances to the right at the front and row index down.
    faces=[]
    for i in range(h-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n
            faces.append((a,a+n,b+n,b))
    faces.extend([tuple(range(n)),tuple(reversed(range((h-1)*n,h*n)))])
    m=bpy.data.meshes.new(part['name'])
    m.from_pydata(points,[],faces);m.update()
    if m.validate():raise ValueError('invalid mesh: '+part['name'])
    uv=m.uv_layers.new(name='Surface')
    for f in m.polygons:
        if f.index<(h-1)*n:
            f.use_smooth=True
            i,j=divmod(f.index,n)
            for k,(du,dv) in zip(f.loop_indices,[(0,0),(0,1),(1,1),(1,0)]):
                uv.data[k].uv=((j+du)/n,.12+.88*(1-(i+dv)/(h-1)))
        else:
            x=.11 if f.index==(h-1)*n else .28
            for k,v in zip(f.loop_indices,f.vertices):
                a=2*np.pi*(v%n)/n
                uv.data[k].uv=(x+.05*np.cos(a),.057+.05*np.sin(a))
    o=obj(part,m)
    if part.get('relief'):
        base=loft(part['rows'],part.get('smooth',.04),(),n,part.get('pleats',[0,0]))
        b=o.shape_key_add(name='Basis')
        key=o.shape_key_add(name='Relief',from_mix=False)
        coords=np.array([world(v) for v in base.reshape(-1,3)],dtype='f').ravel()
        b.data.foreach_set('co',coords);m.vertices.foreach_set('co',coords)
        key.value=1
    mod=o.modifiers.new('Surface','SUBSURF')
    mod.levels=mod.render_levels=part.get('subdivision',1)


def curve(item,paths,guide=False):
    d=bpy.data.curves.new(item['name'],'CURVE');d.dimensions='3D'
    d.bevel_depth=scale*item.get('radius',.45)
    d.bevel_resolution=1;d.use_fill_caps=True
    for p in paths:
        spl=d.splines.new('POLY')
        spl.points.add(len(p)-1)
        spl.points.foreach_set('co',np.array([(*world(v),1.) for v in p],'f').ravel())
        if item.get('taper'):
            spl.points.foreach_set('radius',np.float32(1-.98*np.linspace(0,1,len(p))**2.6))
    o=obj(item,d)
    if guide:o.hide_render=True;o.hide_set(True)


for part in cfg['parts']:mesh(part)
for item in cfg.get('lines',[]):curve(item,[cubic(item['points'])])
for i,g in enumerate(cfg.get('hair',[])):
    curve(dict(g,group='Guides',name='Guide '+g['name']),[g['points']],True)
    curve(dict(g,taper=True,group='Hair'),groom(g['points'],g['width'],g['count'],i+572))
world_bg=scene.world=bpy.data.worlds.new('Studio')
world_bg.use_nodes=True
world_bg.node_tree.nodes['Background'].inputs['Strength'].default_value=.45
height=H*scale
center=Vector(world([cx,H/2,0]))
def aim(o,at):
    o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
for name,co,power,sz in [('Softbox',(-.65,-1,.68),35,.7),('Fill',(.75,-.8,.2),18,.85),('Rim',(.25,.55,.72),48,.45)]:
    d=bpy.data.lights.new(name,'AREA')
    d.energy=power*height**2;d.shape='DISK';d.size=sz*height
    l=bpy.data.objects.new(name,d);group('Studio').objects.link(l)
    l.location=center+Vector(co)*height;aim(l,center)
camera=bpy.data.cameras.new('Ortho');camera.type='ORTHO';camera.ortho_scale=max(W,H)*scale
camera.clip_end=max(100,height*10)
cam=scene.camera=bpy.data.objects.new('Ortho',camera)
group('Studio').objects.link(cam)
def view(deg):
    a=math.radians(deg)
    offset=(W/2-cx)*scale
    target=center+Vector([math.cos(a)*offset,math.sin(a)*offset,0])
    cam.location=target+Vector([math.sin(a),-math.cos(a),0])*height*3
    aim(cam,target)
view(0)
scene.render.engine='CYCLES';scene.cycles.samples=cfg.get('samples',6)
scene.cycles.use_denoising=True
scene.render.film_transparent=True
scene.render.resolution_x=W;scene.render.resolution_y=H
scene.render.resolution_percentage=100
scene.render.image_settings.color_mode='RGBA';scene.render.image_settings.file_format='PNG'
scene.render.filepath='//renders/turn_'
scene['Scope']='Editable first pass. Unseen profiles inferred. Inspect before delivery.'
bpy.context.preferences.filepaths.file_preview_type='NONE'
bpy.ops.wm.save_as_mainfile(filepath=str(root/'character.blend'),compress=True)
def render(name):
    scene.render.filepath=str(root/(name+'.png'))
    bpy.ops.render.render(write_still=True)
for i in cfg['angles']:
    view(i);render('view_'+str(i))
if cfg['angles']:
    scene.view_layers[0].material_override=material('Clay',dict(linear=[.52,.47,.44]))
    for name in ('Hair','Costume','Accessories'):
        if name in groups:groups[name].hide_render=True
    view(0);render('clay')

