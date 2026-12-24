"""Regularized fitting to 3D targets and fixed weak-perspective views in a rest-pose basis.
Rows are points in metres. The shape basis is (parameters, vertices, 3).
"""
import numpy as np

def fit_basis(base,basis,anchor_ids,targets,views,prior,initial=None,limit=2.3,iterations=7,robust=1.5):
    base=np.asarray(base,float)
    basis=np.asarray(basis,float)
    n=len(basis)
    ids=np.asarray(anchor_ids)
    targets=np.asarray(targets,float)
    prior=np.asarray(prior,float)
    if base.ndim!=2 or base.shape[1]!=3 or basis.shape!=(n,*base.shape) or prior.shape!=(n,) or np.any(prior<=0):
        raise ValueError('expected metre vertices, compatible basis and positive regularizer per parameter')
    def valid(index):
        return index.ndim==1 and len(index)>0 and index.dtype.kind in 'iu' and index.min()>=0 and index.max()<len(base)
    if not valid(ids) or targets.shape!=(len(ids),3):raise ValueError('invalid 3D anchors')
    X=[basis[:,ids].reshape(n,-1).T*1000]
    y=[(targets-base[ids]).ravel()*1000]
    for v in views:
        if v['role']!='fit':raise ValueError('never pass holdouts to the solver')
        i=np.asarray(v['ids']);P=np.asarray(v['P'],float)
        off=np.asarray(v['offset'],float);xy=np.asarray(v['xy'],float)
        w=np.broadcast_to(np.asarray(v['weight'],float),(len(i),))
        if not valid(i) or P.shape!=(3,2) or off.shape!=(2,) or xy.shape!=(len(i),2) or (w<0).any():
            raise ValueError('invalid view')
        X.append((basis[:,i]@P).reshape(n,-1).T*np.repeat(w,2)[:,None])
        y.append(((xy-base[i]@P-off)*w[:,None]).ravel())
    X=np.vstack(X);y=np.concatenate(y)
    z=np.zeros(n) if initial is None else np.asarray(initial,float)
    if z.shape!=(n,) or not all(np.isfinite(a).all() for a in (z,X,y,prior,limit,robust)) or robust<=0 or iterations<1 or limit<=0:raise ValueError('invalid inputs')
    for _ in range(iterations):
        w=(1+((X@z-y)/robust)**2)**-.25
        WX=X*w[:,None]
        z=np.clip(np.linalg.solve(WX.T@WX+np.diag(prior**2),WX.T@(y*w)),-limit,limit)
    return z,base+np.einsum('i,ijk->jk',z,basis)
