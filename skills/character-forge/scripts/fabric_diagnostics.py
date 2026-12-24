"""Statistics for registered cloth patches. Inputs are cropped grayscale values."""
import numpy as np

def profile(patch, valid=None, min_gap=4, prominence=4):
    """Column troughs across rows of a pleated panel, in reference pixels."""
    a=np.asarray(patch,dtype=float)
    if a.ndim!=2 or min(a.shape)<3 or not np.isfinite(a).all():
        raise ValueError("invalid patch")
    if min_gap<1 or not np.isfinite(prominence) or prominence<=0:
        raise ValueError("invalid detection parameters")
    m=np.ones_like(a,bool) if valid is None else np.asarray(valid,bool)
    if m.shape!=a.shape or not m.any():
        raise ValueError("bad visibility")
    g=np.median(a,axis=0)
    x=np.arange(-min_gap,min_gap+1)
    weight=np.exp(-.5*(x/(.7*min_gap))**2)
    b=np.convolve(np.pad(g,min_gap,mode="reflect"),weight/weight.sum(),mode="valid")-g
    candidates=np.flatnonzero((b>=prominence)&(b>np.roll(b,1))&(b>=np.roll(b,-1)))
    peaks=[]
    for i in candidates[np.argsort(-b[candidates])]:
        if i<min_gap or i>=len(g)-min_gap or not m[:,i-min_gap:i+min_gap+1].all():
            continue
        if all(abs(i-j)>=min_gap for j in peaks):
            peaks.append(int(i))
    peaks.sort()
    diff=[j-i for i,j in zip(peaks,peaks[1:]) if m[:,i:j].all()]
    return dict(troughs=peaks,spacing=float(np.median(diff)) if diff else None,
                contrast=float(a[m].std()),mean=float(a[m].mean()))

def contact_gaps(distances_mm,limit_mm):
    a=np.asarray(distances_mm,float)
    if not a.size or a.ndim!=1 or not np.isfinite(a).all() or a.min()<0 or not np.isfinite(limit_mm) or limit_mm<0:
        raise ValueError("bad distances")
    return dict(p95=float(np.percentile(a,95)),worst=float(a.max()),index=int(a.argmax()),
                exceeds=int((a>limit_mm).sum()),passed=bool(a.max()<=limit_mm))

def layer_review(solved_mm, reopened_mm, distance_mm, common, intersections, tolerance_mm=.002):
    """Check identical indexing across save/reopen and external nearest-surface samples."""
    p,q=[np.asarray(a,float) for a in (solved_mm,reopened_mm)]
    d=np.asarray(distance_mm,float)
    m=np.asarray(common,bool)
    if p.shape!=q.shape or p.ndim!=2 or p.shape[1]!=3 or not len(p) or d.shape!=(len(p),) or d.shape!=m.shape or not m.any():
        raise ValueError('invalid panel samples')
    if any(not np.isfinite(a).all() for a in (p,q,d)) or np.min(d)<0 or not isinstance(intersections,(int,np.integer)) or intersections<0 or not np.isfinite(tolerance_mm) or tolerance_mm<0:
        raise ValueError('invalid distances or contacts')
    err=float(np.max(np.linalg.norm(q-p,axis=1)))
    return dict(max_reopen_mm=err,reopened=err<=tolerance_mm,pairs=int(intersections),
                common_mm=np.percentile(d[m],[50,95,100]).tolist(),
                other_mm=np.percentile(d[~m],[50,95,100]).tolist() if (~m).any() else None)

def contact_coverage(expected, measured):
    """Count unordered named pairs. Never let a missing check pass as zero."""
    def key(p):
        if not isinstance(p, (list,tuple)) or len(p)!=2 or not all(isinstance(x,str) and x.strip() for x in p):
            raise ValueError("two part names required")
        return tuple(sorted(p))
    wanted={key(p) for p in expected}
    if not wanted:
        raise ValueError("empty contact specification")
    seen={}
    for a,b,count in measured:
        k=key((a,b))
        if k in seen or isinstance(count,bool) or not isinstance(count,(int,np.integer)) or count<0:
            raise ValueError("ambiguous contact count")
        seen[k]=int(count)
    missing=sorted(wanted-seen.keys())
    detected=[(*k,seen[k]) for k in sorted(wanted & seen.keys()) if seen[k]]
    return dict(expected=len(wanted),missing=missing,detected=detected,clear=not missing and not detected)

def floor_review(heights_mm, floor_mm=0., near_mm=4.):
    """Report last-row clearance in the actual geometry's vertical frame."""
    h=np.asarray(heights_mm,float)-float(floor_mm)
    if h.ndim!=1 or len(h)<3 or not np.isfinite(h).all() or not np.isfinite(near_mm) or near_mm<=0:
        raise ValueError("invalid floor sample")
    return dict(n=len(h),below=int((h<0).sum()),near=float(((h>=0)&(h<=near_mm)).mean()),
                clearance_mm=np.percentile(h,[0,25,50,95,100]).tolist())
