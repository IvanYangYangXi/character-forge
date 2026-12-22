"""V26 lighting fit and robust fusion. Inputs are co-registered surface samples."""
import numpy as np
from pathlib import Path
from measure import linear


def solve(rgb, weights, normals, positions, neutral):
    rgb=np.asarray(rgb,float)
    w=np.asarray(weights,float)
    n=np.asarray(normals,float)
    xyz=np.asarray(positions,float)
    safe=np.asarray(neutral,float)
    if rgb.shape!=(*w.shape,3) or n.shape!=rgb.shape or xyz.shape!=rgb.shape or safe.shape!=w.shape[1:]:
        raise ValueError('Expected KxNx3 observations and KxN weights plus N neutral mask')
    if not all(np.isfinite(a).all() for a in (rgb,w,n,xyz,safe)) or (w<0).any() or (safe<0).any():
        raise ValueError('Invalid observations')
    pools=[np.median(row[(wt>0)&(safe>.5)],0) for row,wt in zip(rgb,w) if ((wt>0)&(safe>.5)).any()]
    if not pools:raise ValueError('No visible calibration skin samples')
    anchor=linear(np.median(pools,0)).clip(.007)
    scores=np.zeros_like(rgb)
    for i,wt in enumerate(w):
        X,Y,Z=n[i].T
        h,j,_=xyz[i].T
        M=np.stack([np.ones_like(X),X,Y,Z-1,X*Y,X*Z,Y*Z,X*X-Y*Y,3*Z*Z-2,h,j,h*j,h*h,j*j],1)
        vals=np.log(linear(rgb[i]).clip(.007)/anchor)
        cal=safe*wt
        if cal.sum()==0:
            w=w.copy();w[i]=0;continue
        reg=np.diag([4,42,58,42,65,70,76,60,96,90,108,200,195,135])*max(.01,cal.sum()/3000)
        rw=cal
        for _ in range(5):
            A=M.T*rw
            coef=np.linalg.solve(A@M+reg,A@vals)
            diff=vals-M@coef
            l=diff@[.24,.62,.14]
            chrom=np.linalg.norm(diff-l[:,None],axis=1)
            rw=cal/(1+(l/.205)**2+(chrom/.24)**2)
        offset=M@coef
        offset=offset.mean(1,keepdims=True)*.17+offset*.83
        scores[i]=vals-offset.clip(-.82,.92)
    def average(T):
        return np.einsum('ij,ijk->jk',T,scores)/T.sum(0).clip(.0001)[:,None]
    mean=average(w)
    for _ in range(3):
        err=scores-mean
        lum=err@[.23,.62,.15]
        ch=np.linalg.norm(err-lum[:,:,None],axis=2)
        T=w/(1+(lum/.18)**2+(ch/.174)**2)
        mean=average(T)
    return dict(linear_base=(anchor*np.exp(mean)).clip(0,1),confidence=T.sum(0),views=(w>0).sum(0))


if __name__=='__main__':
    import sys
    src,out=map(Path,sys.argv[1:])
    with np.load(src,allow_pickle=False) as f:
        result=solve(**{k:f[k] for k in ['rgb','weights','normals','positions','neutral']})
    with out.open('xb') as f:np.savez_compressed(f,**result)

