"""Array-only fits for Blender and host Python. Coordinates in drawing pixels."""
import numpy as np


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-12)


def fair(points, strength=.15, confidence=None, tolerance=3.0):
    """V17 reduced to a rail. Robust least squares with a second difference penalty."""
    p = np.asarray(points, float)
    if not np.isfinite(p).all() or p.ndim != 2 or len(p)<2:
        raise ValueError("need >=2 finite control points")
    w = np.ones(len(p)) if confidence is None else np.array(confidence, float)
    if w.shape!=(len(p),) or (w<0).any() or (w>0).sum()<2:
        raise ValueError("at least two supported points required")
    D = np.diff(np.eye(len(p)), 2, axis=0)
    penalty = strength * D.T @ D
    r = w.copy()
    for _ in range(4):
        q = np.linalg.solve(np.diag(r) + penalty, r[:, None] * p)
        r = w / np.sqrt(1 + np.sum((q-p)**2, axis=1)/tolerance**2)
    return q


def cubic(points, steps=6):
    """Monotone piecewise Hermite interpolation. No overshoot at extrema."""
    p = np.array(points, float)
    if len(p)<2 or steps<1 or not np.isfinite(p).all():
        raise ValueError("invalid curve")
    d = np.diff(p, axis=0)
    m = np.zeros_like(p)
    m[0], m[-1] = d[0], d[-1]
    a,b = d[:-1], d[1:]
    np.divide(2*a*b, a+b, out=m[1:-1], where=a*b>0)
    t = np.arange(steps)[None,:,None]/steps
    q = (p[:-1,None] + (3-2*t)*t*t*d[:,None]
         + t*(1-t)*((1-t)*m[:-1,None]-t*m[1:,None]))
    return np.vstack((q.reshape(-1,p.shape[1]),p[-1]))


def rail(rows, smoothing=.04, steps=5):
    # y, left x, right x, centre depth, half depth
    p = np.array(rows,float)
    if p.ndim!=2 or p.shape[1]!=5 or (np.diff(p[:,0])<=0).any():
        raise ValueError("sort sections top to bottom with distinct y")
    c = np.ones(len(p)); c[[0,-1]]=100
    q = cubic(np.c_[p[:,0],fair(p[:,1:],smoothing,c)],steps)
    if (q[:,2]<=q[:,1]).any() or (q[:,4]<=0).any():
        raise ValueError("invalid section width/depth")
    return q


def triangulate(views, prior, reg=.01):
    """Known 2x4 affine cameras + weighted xy observations. Robust multi-view lift."""
    x=np.asarray(prior,float)
    A=np.array([v[0] for v in views],float)
    y=np.array([v[1] for v in views])-A[:,:,3]
    B=A[:,:,:3]
    weights=np.array([v[2] for v in views],float)
    if np.any(weights<0) or not weights.any(): raise ValueError('weights')
    q=x.copy()
    for _ in range(6):
        distances=np.linalg.norm(B@q-y,axis=1)
        w=np.repeat(weights/np.sqrt(1+(distances/3)**2),2)
        H=B.reshape(-1,3)
        q=np.linalg.solve((H.T*w)@H+reg*np.eye(3),(H.T*w)@y.ravel()+reg*x)
    return q, np.linalg.norm(B@q-y,axis=1)


def loft(rows, smoothing=.04, relief=(), sides=48, pleats=(0,0)):
    r = rail(rows,smoothing)
    y,l,h,d,z = r.T[:,:,None]
    a = (np.arange(sides)/sides-.5)*2*np.pi
    k = 1+pleats[1]*np.cos(pleats[0]*a)
    x = (l+h)/2+(h-l)*.5*np.sin(a)*k
    depth = d+z*np.cos(a)*k
    for cx,cy,sx,sy,amp in relief:
        depth += amp*np.exp(-.5*(((x-cx)/sx)**2+((y-cy)/sy)**2))*np.maximum(0,np.cos(a))**2
    return np.stack((x,np.broadcast_to(y,x.shape),depth),axis=-1)


def frames(g):
    # Transport a normal in the tangent plane as in Courier V30.
    T=unit(np.gradient(g,axis=0))
    if (np.linalg.norm(T,axis=1)<.99).any():raise ValueError("repeated guide points")
    U=np.empty_like(T)
    U[0]=unit(np.cross(np.eye(3)[np.argmin(abs(T[0]))],T[0]))
    for k in range(1,len(T)):
        v=U[k-1]-T[k]*np.dot(T[k],U[k-1])
        if np.linalg.norm(v)<1e-7:raise ValueError("abrupt turn in guide")
        U[k]=unit(v)
    return U,unit(np.cross(T,U))


def groom(points,width,count,seed):
    g=cubic(points,8)
    u,v=frames(g)
    t=np.linspace(0,1,len(g))[:,None]
    rng=np.random.default_rng(seed)
    for _ in range(count):
        a=rng.uniform(0,2*np.pi)
        w=width*np.sqrt(rng.random())*(.64+.45*np.sin(t*np.pi))*(1-.92*t**3)
        yield g+w*(np.cos(a)*u+np.sin(a)*v*.6)

