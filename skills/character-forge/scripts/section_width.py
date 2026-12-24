"""Measure projected section width on an ordered dense pixel contour."""
import numpy as np
def crossings(q,cen,ax):
 uv=(q-cen)@np.stack([ax,[ax[1],-ax[0]]]).T
 v=np.roll(uv,-1,axis=0)
 hit=(np.signbit(uv[:,0])!=np.signbit(v[:,0]))&(np.linalg.norm(v-uv,axis=1)<3)
 p=uv[hit];z=v[hit];t=p[:,0]/(p[:,0]-z[:,0])
 ends=np.sort(p[:,1]*(1-t)+z[:,1]*t)
 w=ends[ends>=0];l=ends[ends<0]
 if not len(w) or not len(l):return None
 return np.array([l[-1],w[0]])

def section_width(contour,center,axis,half_rows=4):
 q=np.asarray(contour,float);c=np.asarray(center,float);a=np.asarray(axis,float)
 if q.ndim!=2 or q.shape[1]!=2 or len(q)<3 or c.shape!=(2,) or a.shape!=(2,) or not all(np.isfinite(x).all() for x in [q,c,a]) or np.linalg.norm(a)<1e-8 or half_rows<0:
  raise ValueError("invalid section")
 a=a/np.linalg.norm(a)
 spans=[crossings(q,c+i*a,a)for i in range(-half_rows,half_rows+1)]
 valid=[s for s in spans if s is not None]
 if len(valid)<=half_rows:raise ValueError("insufficient visible crossings")
 lo,hi=np.median(valid,axis=0)
 return float(hi-lo)
