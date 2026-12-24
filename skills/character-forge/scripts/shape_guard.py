"""Diagnostics for locked-shape posing and ordered garment profiles. Units follow input."""
import numpy as np
def rigid_transform(a,b):
 """Best proper row-vector rotation and translation for paired landmarks."""
 a,b=np.asarray(a,float),np.asarray(b,float)
 if a.shape!=b.shape or a.ndim!=2 or a.shape[1]!=3 or len(a)<4 or not (np.isfinite(a).all() and np.isfinite(b).all()):raise ValueError('need paired 3D points')
 x=a-a.mean(0);y=b-b.mean(0)
 u,s,v=np.linalg.svd(x.T@y)
 if s[1]<1.e-10:raise ValueError('degenerate point set')
 m=u@np.diag([1.,1.,np.sign(np.linalg.det(u@v))])@v
 return m,b.mean(0)-a.mean(0)@m
def rigid(a,b):
 m,t=rigid_transform(a,b)
 d=np.linalg.norm(np.asarray(a,float)@m+t-b,axis=1)
 return dict(n=len(d),median=float(np.median(d)),p95=float(np.percentile(d,95)),peak=float(d.max()),rms=float(np.mean(d*d)**.5))
def profile(xy,step=1):
 p=np.asarray(xy,float)
 if p.ndim!=2 or p.shape[1]!=2 or len(p)<4 or np.any(np.diff(p[:,0])<=0) or not np.isfinite(p).all() or step<=0:raise ValueError('expected increasing path coordinates')
 x=np.arange(p[0,0],p[-1,0]+1.e-7,step)
 if len(x)<4:raise ValueError('undersampled')
 h=np.interp(x,*p.T)
 bend=np.diff(np.degrees(np.arctan(np.diff(h)/step)))
 return dict(n=len(h),variation=float(abs(np.diff(h)).sum()-abs(h[-1]-h[0])),turn_deg=float(np.max(abs(bend))),turn_at=float(x[1:-1][abs(bend).argmax()]),span=float(h.max()-h.min()))
if __name__=='__main__':
 a=np.random.default_rng(0).normal(size=(40,3))
 b=a[:,[1,2,0]]+2
 assert rigid(a,b)['peak']<1.e-8
 b[5]+=1
 assert rigid(a,b)['peak']>.5 and rigid(a,-a)['peak']>.5
 assert profile([[0,0],[1,1],[2,0],[3,1]])['variation']==2
 assert profile([[0,0],[1,1],[2,2],[3,3]])['turn_deg']==0
 print('shape_guard passed')
