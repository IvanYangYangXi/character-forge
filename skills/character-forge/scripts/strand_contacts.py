"""Blender. Inspect evaluated CURVES control segments versus mesh surfaces.
blender -b source.blend --python-exit-code 1 -P strand_contacts.py -- config.json report.json
The input specifies hair and cloth object-name prefixes and optional z_mm.
Use realized curves, actual posed meshes and consistent render/viewport levels.
"""
import sys,json
from pathlib import Path
def validate(spec):
    import math
    for k in ('hair','cloth'):
        a=spec.get(k)
        if not isinstance(a,list) or not a or any(not isinstance(t,str) or not t.strip() for t in a):
            raise ValueError('empty prefix list '+k)
        if any(x.startswith(y) for i,x in enumerate(a) for j,y in enumerate(a) if i!=j):
            raise ValueError('overlapping prefixes '+k)
    if 'z_mm' in spec:
        a,b=spec['z_mm']
        if not math.isfinite(a) or not math.isfinite(b) or not a<b:
            raise ValueError('bad height bounds')
def inspect(spec):
    import bpy,numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    validate(spec)
    scene=bpy.context.scene
    dg=bpy.context.evaluated_depsgraph_get()
    mm=scene.unit_settings.scale_length*1000
    zlo,zhi=spec.get('z_mm',[-1e15,1e15])
    objects=[o for o in scene.objects if not o.hide_render]
    verts=[];faces=[];used=[]
    for k in spec['cloth']:
        parts=[o for o in objects if o.type=='MESH' and o.name.startswith(k)]
        if not parts:raise ValueError('missing mesh '+k)
        for o in parts:
            ob=o.evaluated_get(dg)
            mesh=ob.data
            if not mesh.polygons:raise ValueError('empty mesh '+o.name)
            offset=len(verts)
            faces.extend([tuple(k+offset for k in f.vertices) for f in mesh.polygons])
            verts.extend([ob.matrix_world@p.co for p in mesh.vertices])
            used.append(o.name)
    tree=BVHTree.FromPolygons(verts,faces)
    out={}
    for k in spec['hair']:
        num=0;hits=0;where=[];cnt=0;bad=0
        for o in objects:
            if o.type!='CURVES' or not o.name.startswith(k):continue
            ob=o.evaluated_get(dg)
            data=ob.data
            if not len(data.curves):continue
            if 'cyclic' in data.attributes and any(x.value for x in data.attributes['cyclic'].data):
                raise ValueError('open strands required')
            v=np.empty(len(data.points)*3,'f')
            data.attributes['position'].data.foreach_get('vector',v)
            mat=np.asarray(ob.matrix_world)
            p=v.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
            if not np.isfinite(p).all():raise ValueError('invalid coordinates')
            for strand in data.curves:
                num+=1
                line=p[strand.first_point_index:strand.first_point_index+strand.points_length]
                z=line[:,2]*mm
                use=(np.minimum(z[:-1],z[1:])<=zhi)&(np.maximum(z[:-1],z[1:])>=zlo)
                h=0
                for i in np.where(use)[0]:
                    x=Vector(line[i]);e=Vector(line[i+1])-x
                    if e.length<1.e-10:continue
                    pt=tree.ray_cast(x,e.normalized(),e.length)[0];cnt+=1
                    if pt is not None:
                        h+=1;where.append([pt.x*mm,pt.z*mm,-pt.y*mm])
                bad+=int(h>0);hits+=h
        if not num or not cnt:raise ValueError('no tested segments '+k)
        out[k]=dict(fibres=num,segments=cnt,hits=hits,affected=bad,where=np.percentile(where,[0,50,100],axis=0).round(3).tolist() if hits else [])
    return dict(groups=out,meshes=used,spec=spec,frame=scene.frame_current,mm_per_unit=mm,axes='X,Z,-Y',metric='hit control segments, open strands, evaluated viewport, no radius')
if __name__=='__main__':
    src,dst=sys.argv[sys.argv.index('--')+1:]
    report=inspect(json.loads(Path(src).read_text('utf-8-sig')))
    with Path(dst).open('x',encoding='utf8') as f:json.dump(report,f,indent=2,ensure_ascii=False)
    print(report['groups'])
