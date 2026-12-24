"""Mesh-local structural checks. Compares two REST states of the same indexed topology, in metres."""
import numpy as np
def check(base,v,faces,regions):
    if base.shape!=v.shape or not np.isfinite(v).all() or not np.isfinite(base).all():raise ValueError('bad coordinates')
    edges=np.c_[faces.ravel(),np.roll(faces,1,axis=1).ravel()]
    edges,count=np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    def lengths(x):return np.linalg.norm(x[edges[:,0]]-x[edges[:,1]],axis=1)
    a,b=lengths(base),lengths(v)
    def normals(x):
        p=x[faces]
        return np.cross(p[:,2]-p[:,0],p[:,3]-p[:,1])
    n,m=normals(base),normals(v)
    out={}
    for k,sel in regions.items():
        sel=np.asarray(sel,bool)
        if not sel.any():raise ValueError('empty region '+k)
        E=sel[edges].any(1);Q=sel[faces].any(1)
        if not Q.any() or np.any(a[E]<1e-9):raise ValueError('invalid baseline '+k)
        r=b[E]/a[E]
        out[k]=dict(points=int(sel.sum()),boundary_edges=int((count[E]==1).sum()),nonmanifold_edges=int((count[E]>2).sum()),
            edge_ratio_p01_p99=np.percentile(r,[1,99]).tolist(),collapsed_edges=int((r<.25).sum()),
            inverted_or_degenerate_quads=int((np.sum(n[Q]*m[Q],axis=1)<=0).sum()),
            max_motion_mm=float(1000*np.linalg.norm(v[sel]-base[sel],axis=1).max()))
    return out
