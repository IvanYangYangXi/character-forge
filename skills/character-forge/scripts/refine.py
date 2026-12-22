"""Add a bounded local shape key to a COPY of an existing Blender head or garment."""
import json,sys
from pathlib import Path
import bpy
import numpy as np

src,out=map(Path,sys.argv[sys.argv.index('--')+1:])
out=out.resolve()
cfg=json.loads(src.read_text(encoding='utf-8-sig'))
if out.suffix.lower()!='.blend' or out.exists() or out.with_suffix('.json').exists():
    raise ValueError('supply new .blend and report paths')
o=bpy.data.objects[cfg['object']]
m=o.data
if o.type!='MESH' or m.users!=1 or m.library or o.library:
    raise ValueError('Choose a single-user local mesh')
if m.shape_keys and (not m.shape_keys.use_relative or cfg['name'] in m.shape_keys.key_blocks):
    raise ValueError('Require a new name and relative shape keys')
def coords(vertices):
    v=np.empty(len(vertices)*3,'f')
    vertices.foreach_get('co',v)
    return v.reshape(-1,3).astype(float)
base=coords(m.vertices)
current=base.copy()
if m.shape_keys:
    for k in list(m.shape_keys.key_blocks)[1:]:
        if k.mute or not k.value:continue
        if k.vertex_group:raise ValueError('Active masked key requires evaluated control cage')
        current+=k.value*(coords(k.data)-coords(k.relative_key.data))
anchors=np.array(cfg['anchors'],float)
if anchors.ndim!=2 or anchors.shape[1]!=7 or not np.isfinite(anchors).all() or (anchors[:,-1]<=0).any():
    raise ValueError('anchors are local [x,y,z,dx,dy,dz,radius]')
def kernel(P):
    r=np.linalg.norm(P[:,None,:]-anchors[None,:,:3],axis=-1)/anchors[None,:,-1]
    return np.maximum(1-r,0)**4*(1+4*r)
K=kernel(anchors[:,:3])
weights=np.linalg.solve(K.T@K+np.eye(len(K))*cfg.get('ridge',.002),K.T@anchors[:,3:6])
d=np.vstack([kernel(current[i:i+2048])@weights for i in range(0,len(current),2048)])
if 'mask' in cfg:
    group=o.vertex_groups[cfg['mask']].index
    d*=np.array([next((g.weight for g in v.groups if g.group==group),0) for v in m.vertices])[:,None]
m.calc_loop_triangles()
T=np.array([t.vertices[:] for t in m.loop_triangles])
def normals(p):
    a,b,c=p[T].transpose(1,0,2)
    return np.cross(b-a,c-a)
before=normals(current)
area=np.linalg.norm(before,axis=1)
valid=area>1e-14
E=np.array([e.vertices[:] for e in m.edges])
def lengths(p):
    return np.linalg.norm(p[E[:,0]]-p[E[:,1]],axis=1)
edge=lengths(current)
cap=float(cfg['max_delta'])
if not np.isfinite(cap) or cap<=0:raise ValueError('positive local displacement limit required')
factor=min(1.,cap/max(np.linalg.norm(d,axis=1).max(),1e-12))
for _ in range(10):
    q=current+factor*d
    n=normals(q)
    dot=(before*n).sum(1)/np.maximum(1e-30,area*np.linalg.norm(n,axis=1))
    ratio=lengths(q)[edge>1e-10]/edge[edge>1e-10]
    if dot[valid].min()>.85 and ratio.min()>.78 and ratio.max()<1.25:break
    factor*=.5
else:raise ValueError('unsafe change, inspect anchors')
if np.linalg.norm(q-current,axis=1).max()<1e-10:raise ValueError('anchors missed mesh or mask')
if not m.shape_keys:o.shape_key_add(name='Basis')
key=o.shape_key_add(name=cfg['name'],from_mix=False)
key.data.foreach_set('co',np.float32(base+factor*d).ravel())
key.value=1
m.update()
bpy.context.preferences.filepaths.file_preview_type='NONE'
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,copy=True)
report=dict(factor=float(factor),min_normal_dot=float(dot[valid].min()),edge_ratio=[float(ratio.min()),float(ratio.max())],
            max_delta=float(np.linalg.norm(q-current,axis=1).max()),note='Local cage only. Check rendered intersections and side views separately.')
out.with_suffix('.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(report)

