"""Compare bending along continuous warp lines in millimetres. NumPy only."""
import numpy as np
def warp_review(points, low, high, height_axis=1):
    """Expects [row, yarn, xyz]. Row pitch must be comparable across variants.
    Excludes contact outside the requested interval. Angles in degrees per row.
    """
    p=np.asarray(points,float)
    if p.ndim!=3 or p.shape[-1]!=3 or min(p.shape[:2])<3 or not np.all(np.isfinite(p)) or low>=high:
        raise ValueError("invalid material grid or height range")
    d=np.diff(p,axis=0)
    r=np.linalg.norm(d,axis=-1)
    if (r<1e-7).any():raise ValueError("zero length warp segment")
    t=d/r[...,None]
    h=p[1:-1,:,height_axis]
    a=np.rad2deg(np.arccos(np.clip(np.sum(t[:-1]*t[1:],axis=-1),-1,1)))
    sel=(h>=low)&(h<=high)
    if not sel.any():raise ValueError("no measured sample")
    i,j=np.unravel_index(np.argmax(np.where(sel,a,-1)),a.shape)
    m=np.median(h,axis=1)
    valid=(m>=low)&(m<=high)
    if not valid.any():raise ValueError("height range outside grid medians")
    s=np.percentile(a,95,axis=1)
    return dict(count=int(sel.sum()),angle_deg=np.percentile(a[sel],[50,95,99,100]).round(4).tolist(),
                worst=[int(i+1),int(j),round(float(h[i,j]),2)],
                profile_mm_deg=np.stack([m[valid],s[valid]],1).round(3).tolist())
if __name__=="__main__":
    import sys,json
    p=np.load(sys.argv[1],allow_pickle=False)[sys.argv[2]]
    print(json.dumps(warp_review(p,float(sys.argv[3]),float(sys.argv[4]))))

