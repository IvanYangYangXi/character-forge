"""Independent optical, geometric and bending tests for a hair groom."""
import numpy as np

def check_cohorts(expected, active):
    """Key to number of fibers in each isolated layer. Fail closed on missing and duplicate groups."""
    if not expected or any(not isinstance(k, str) or not k or not isinstance(v,int) or v<=0 for k,v in expected.items()):
        raise ValueError('positive expected group sizes required')
    entries=list(active)
    if len(dict(entries))!=len(entries) or dict(entries)!=expected:
        raise ValueError('groom layer selection does not match expected names and counts')
    return sum(expected.values())

def progression(rows, offsets, outer=(1.,5.), inner=(-15.,-10.)):
    """Black coverage in [0,1] over a white opaque scalp. Positive normal points into the skin band."""
    a=np.asarray(rows,float)
    x=np.asarray(offsets,float)
    if x.ndim!=1 or a.ndim!=2 or a.shape[1]!=len(x) or len(x)<4 or not len(a):
        raise ValueError('supply transverse optical profiles')
    dx=np.diff(x)
    if not (np.isfinite(a).all() and np.isfinite(x).all() and np.allclose(dx,dx[0]) and dx[0]>0 and a.min()>=0. and a.max()<=1.):
        raise ValueError('need a uniform ascending grid and finite coverage in [0,1]')
    def mean(pair):
        ok=(x>=pair[0])&(x<pair[1])
        if not ok.any():raise ValueError('missing band')
        return float(a[:,ok].mean())
    width=np.sum((a>.1)&(a<.9),axis=1)*dx[0]
    return dict(outer=mean(outer),inner=mean(inner),width=float(width.mean()),
                thin_fraction=float(np.mean(width<2.*dx[0])),
                profile=a.mean(0).tolist())

def roots(xyz,normal):
    """Compare first shaft tangent to evaluated outward scalp normals. Input in common coordinates."""
    a=np.asarray(xyz,float)
    n=np.asarray(normal,float)
    if a.ndim!=3 or a.shape[1]<3 or a.shape[2]!=3 or not len(a) or n.shape!=(len(a),3):
        raise ValueError('expected NxLx3 curves and Nx3 normals')
    def unit(x):
        norm=np.linalg.norm(x,axis=-1,keepdims=True)
        if not np.isfinite(norm).all() or norm.min()<1.e-9:raise ValueError('degenerate tangent or normal')
        return x/norm
    t=unit(np.diff(a,axis=1))
    c=(t[:,0]*unit(n)).sum(1)
    turn=(t[:,1:]*t[:,:-1]).sum(2)
    def quantiles(u):return np.percentile(np.rad2deg(np.arccos(u.clip(-1.,1.))),[50,95,100]).tolist()
    return dict(initial_deg=quantiles(c),turn_deg=quantiles(turn),inward=int((c<0).sum()))

def curvature_energy(xyz):
    """Bending proxy on a single physical polyline, accounting for uneven sampling."""
    a=np.asarray(xyz,float)
    if a.ndim!=2 or a.shape[1]!=3 or len(a)<3 or not np.isfinite(a).all():
        raise ValueError('expected finite 3D path')
    d=np.diff(a,axis=0)
    s=np.linalg.norm(d,axis=1)
    if s.min()<1e-8:raise ValueError('repeated control point')
    t=d/s[:,None]
    return float(((np.diff(t,axis=0)**2).sum(1)/(.5*(s[1:]+s[:-1]))).sum())

def crown_profile(reference_mask, model_mask, start, stop):
    """Measure the upper envelope in a shared pixel frame. Positive excess means too high."""
    a,b=np.asarray(reference_mask),np.asarray(model_mask)
    if a.shape!=b.shape or a.ndim!=2 or a.dtype.kind!='b' or b.dtype.kind!='b':
        raise ValueError('co-registered boolean masks required')
    if not 0<=start<stop<=a.shape[1] or a.shape[0]<2:
        raise ValueError('invalid mask range')
    a,b=a[:,start:stop],b[:,start:stop]
    both=a.any(0)&b.any(0)
    if not both.any():raise ValueError('no common columns')
    ua,ub=a.argmax(0)[both],b.argmax(0)[both]
    delta=ua-ub
    return dict(columns=int(both.sum()),coverage=float(both.mean()),
                touches_top=bool(a[0].any() or b[0].any()),
                excess=float(delta.mean()),mae=float(abs(delta).mean()),
                reference_top=int(ua.min()),model_top=int(ub.min()))

def contour_limit(reference, model, tolerance, height):
    """Bidirectional distances in original pixels on already registered dense contours."""
    a,b=[np.asarray(v,float) for v in (reference,model)]
    if not (np.isfinite(height) and height>0 and np.isfinite(tolerance) and tolerance>=0):
        raise ValueError('bad scale or tolerance')
    for p in (a,b):
        if p.ndim!=2 or p.shape[1]!=2 or not len(p) or not np.isfinite(p).all():
            raise ValueError('expected finite nonempty Nx2 samples')
    def nearest(p,q):
        return np.concatenate([np.sqrt(((u[:,None,0]-q[:,0])**2+(u[:,None,1]-q[:,1])**2).min(1))
                               for u in np.array_split(p,1+len(p)*len(q)//1000000)])
    r=np.r_[nearest(a,b),nearest(b,a)]
    i=int(r.argmax())
    return dict(mean_px=float(r.mean()),p95_px=float(np.percentile(r,95)),max_px=float(r[i]),
                max_percent=float(r[i]*100/height),worst=np.vstack((a,b))[i].tolist(),
                origin='reference' if i<len(a) else 'model',over=int((r>tolerance).sum()),
                count=len(r),passed=bool(r[i]<=tolerance))

def contour_crosscheck(reference, candidates, tolerance, height):
    """Require multiple labelled measurements of the same registered view."""
    if not isinstance(candidates,dict) or len(candidates)<2 or any(not isinstance(k,str) or not k.strip() for k in candidates):
        raise ValueError('at least two named contours required')
    reports={k:contour_limit(reference,p,tolerance,height) for k,p in candidates.items()}
    key=max(reports,key=lambda k:reports[k]['max_px'])
    peaks=[v['max_px'] for v in reports.values()]
    return dict(by_method=reports, worst_method=key, peak_span_px=max(peaks)-min(peaks),
                passed=all(v['passed'] for v in reports.values()))
