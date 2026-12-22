"""GNM-inspired contact regression on remeshed surfaces. Model-specific indices are never assumed."""
import numpy as np
import json, sys
from pathlib import Path


def measure(groups):
    """Each entry contains paired A/B points and a reference unit direction, all world mm."""
    summary={}
    for name,group in groups.items():
        a,b,u,v,n=[np.asarray(group[k],float) for k in ('base_a','base_b','new_a','new_b','normal')]
        if (len(a)==0 or a.ndim!=2 or a.shape[1]!=3 or
            any(q.shape!=a.shape or not np.isfinite(q).all() for q in (a,b,u,v,n))):
            raise ValueError(name+' needs corresponding Nx3 arrays')
        length=np.linalg.norm(n,axis=1)
        if (length<1e-8).any():raise ValueError('degenerate contact normal')
        norm=n/length[:,None]
        signed=lambda x: np.einsum('ij,ij->i',x,norm)
        g0=signed(a-b); g=signed(u-v)
        diff=g-g0
        lateral=np.linalg.norm((u-v)-(a-b)-diff[:,None]*norm,axis=1)
        tol=float(group['tolerance_mm'])
        if tol<=0 or not np.isfinite(tol):raise ValueError('provide positive mm tolerance')
        summary[name]=dict(n=len(a),base_median_mm=float(np.median(g0)),new_median_mm=float(np.median(g)),
            change_p95_mm=float(np.percentile(abs(diff),95)),change_max_mm=float(abs(diff).max()),
            tangential_p95_mm=float(np.percentile(lateral,95)),
            added_gap=int((diff>tol).sum()),added_intrusion=int((diff < -tol).sum()),
            sign_crossings=int(((g*g0<0)&(abs(diff)>tol)).sum()),
            outlier_ids=np.flatnonzero((abs(diff)>tol)|(lateral>tol)).tolist())
    return summary


if __name__=='__main__':
    path,out=map(Path,sys.argv[1:])
    with out.open('x',encoding='utf8') as stream:
        json.dump(measure(json.loads(path.read_text(encoding='utf-8-sig'))),stream,indent=2)

