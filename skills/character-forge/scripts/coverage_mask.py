"""Nondestructive collar coverage. Model-local XYZ millimetres, Z up, -Y anterior."""
import numpy as np

def evaluate(points_mm, profile):
    p=np.asarray(points_mm,dtype=float)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all():raise ValueError('expected finite Nx3')
    if profile.get('mode')=='continuous':return np.ones(len(p))
    x,y,z=p.T
    margin=float(profile['margin_mm'])
    band=float(profile.get('band_mm',100))
    if not (0<=margin<=band and np.isfinite(band) and band>0):raise ValueError('invalid overlap or band')
    def line(k):
        a=np.asarray(profile[k],float)
        if a.ndim!=2 or a.shape[1]!=2 or len(a)<2 or not np.isfinite(a).all() or np.any(np.diff(a[:,0])<=0):raise ValueError(k)
        return np.interp(np.abs(x) if profile.get('symmetric',False) else x,a[:,0],a[:,1])
    lo,hi=profile['transition_y_mm']
    if not np.isfinite([lo,hi]).all() or hi<=lo:raise ValueError('anterior transition')
    t=np.clip((y-lo)/(hi-lo),0,1)
    t=t*t*(3-2*t)
    limit=(1-t)*line('front')+t*line('back')
    return np.clip(.5+(z-limit+margin)/(2*band),0,1)
def install(obj,profiles,active):
    """Add weight masks to a duplicate or master. Order after bind modifiers, before smoothing."""
    if active not in profiles:raise KeyError(active)
    pts=np.array([v.co[:] for v in obj.data.vertices])*1000
    for name,profile in profiles.items():
        if profile.get('mode')=='continuous':continue
        group='Coverage.'+name
        if obj.vertex_groups.get(group):raise ValueError('duplicate '+group)
        vg=obj.vertex_groups.new(name=group)
        weights=evaluate(pts,profile)
        for j,x in enumerate(weights):
            if x>0:vg.add([j],float(x),'REPLACE')
        mod=obj.modifiers.new(group,'MASK')
        mod.vertex_group=group;mod.use_smooth=True;mod.threshold=.5
        mod.show_viewport=mod.show_render=(name==active)
def select(obj,active):
    mods=[m for m in obj.modifiers if m.type=='MASK' and m.name.startswith('Coverage.')]
    if active!='continuous' and not any(m.name=='Coverage.'+active for m in mods):raise KeyError(active)
    for m in mods:m.show_viewport=m.show_render=(m.name=='Coverage.'+active)

def cover_observed(profile, points_mm, minimum_mm, max_expand_mm=30):
    """Move only violated line samples down; never shrink a prior or clip unseen surface.
    For a simple neck opening only. Caller must exclude jewellery, stray pixels and detached limbs.
    """
    import copy
    updated=copy.deepcopy(profile)
    p=np.asarray(points_mm,dtype=float)
    if not np.isfinite([minimum_mm,max_expand_mm]).all() or not 0<=minimum_mm<max_expand_mm:
        raise ValueError('invalid margin')
    if len(p)<3 or p.ndim!=2 or p.shape[1]!=3:raise ValueError('need Nx3 body-local observed points')
    if updated.get('mode')=='continuous':return updated
    gap=(evaluate(p,updated)-.5)*2*updated.get('band_mm',100)
    need=np.maximum(0,minimum_mm-gap)
    if np.max(need)>max_expand_mm:raise ValueError('review registration, pose, profile or outlier')
    x=np.abs(p[:,0]) if updated.get('symmetric') else p[:,0]
    for k in ('front','back'):
        line=np.array(updated[k],dtype=float)
        right=np.clip(np.searchsorted(line[:,0],x),1,len(line)-1)
        delta=np.zeros(len(line))
        for i in [right,right-1]:np.maximum.at(delta,i,need)
        line[:,1]-=delta
        updated[k]=line.tolist()
    if ((evaluate(p,updated)-.5)*2*updated.get('band_mm',100)).min()<minimum_mm-1e-5:
        raise ValueError('insufficient coverage')
    return updated
