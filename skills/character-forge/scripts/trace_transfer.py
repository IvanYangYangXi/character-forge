"""Audit an ordered visible 2D fragment against its own 3D carrier after reprojection.
No nearest-strand matching: check the ID and measured interval before calling.
"""
import numpy as np

def _points(a):
    p=np.asarray(a,float)
    if p.ndim!=2 or p.shape[0]<3 or p.shape[1]!=2 or not np.isfinite(p).all():
        raise ValueError('expected >=3 finite XY samples')
    d=np.linalg.norm(np.diff(p,axis=0),axis=1)
    if d.min()<1e-7:
        raise ValueError('zero length projected step')
    return p

def transfer(observation,carrier):
    a,b=_points(observation),_points(carrier)
    if a.shape!=b.shape:
        raise ValueError('compare matching observed samples only')
    def vec(p):
        d=p[1:]-p[:-1]
        return np.arctan2(d[:,1],d[:,0])
    def wrap(d):
        return np.arctan2(np.sin(d),np.cos(d))
    u,v=vec(a),vec(b)
    err=np.linalg.norm(a-b,axis=1)
    rot=np.rad2deg(np.abs(wrap(v-u)))
    mag=lambda q:float(np.degrees(np.abs(wrap(np.diff(q))).sum()))
    return dict(mean_px=float(err.mean()),start_px=float(err[0]),end_px=float(err[-1]),
                directed_deg=float(rot.mean()),axis_deg=float(np.minimum(rot,180.-rot).mean()),
                observed_turn_deg=mag(u),built_turn_deg=mag(v),
                reversed_fraction=float((rot>90).mean()))

def ledger(accepted,observed):
    """Count unique carrier IDs, never count mirrored or generated children as evidence."""
    labels=list(accepted)
    if not labels or len(set(labels))!=len(labels):
        raise ValueError('source IDs must be nonempty and unique')
    actual=list(observed)
    if len(set(actual))!=len(actual) or set(actual)-set(labels):
        raise ValueError('ambiguous or unknown carrier ID')
    return dict(count=len(actual),coverage=len(actual)/len(labels),missing=sorted(set(labels)-set(actual)))

def thin_ridges(rgb):
    """Multiscale low-contrast dark ridge evidence including translucent hairs on skin.
    Provide the original native RGB crop as 0..255. Returns axial orientation (complex double angle),
    confidence, relative thin-line response and luminance. No absolute darkness gate.
    """
    import cv2
    a=np.asarray(rgb,dtype='f')
    if a.ndim!=3 or a.shape[2]!=3 or min(a.shape[:2])<8 or not np.isfinite(a).all() or a.min()<0 or a.max()>255:
        raise ValueError('expected finite 8-bit scale RGB')
    g=a.mean(2)
    ink=g+.34*(a[:,:,0]-a[:,:,2])
    def blur(v,s):return cv2.GaussianBlur(v,(0,0),s)
    high=blur(ink,1.85)-ink
    v=ink-.82*blur(ink,3.1)
    A,W=0j,0.
    for s in (.52,.86,1.27):
        f=blur(v,s)
        derivative=lambda i,j:cv2.Sobel(f,cv2.CV_32F,i,j,ksize=3)/4
        xx,xy,yy=derivative(2,0),derivative(1,1),derivative(0,2)
        h=np.hypot(xx-yy,2*xy)+.0001
        z=-((xx-yy)+2j*xy)/h
        w=np.maximum(0,(xx+yy+h-1.12*np.abs(xx+yy-h))*.5)*s**1.48
        w*=np.clip(.4+blur(high,s)*.52,0,1)
        A+=w*z
        W+=w
    smooth=lambda v:.54*v+.46*blur(v,.85)
    A=smooth(A.real)+1j*smooth(A.imag)
    W=smooth(W)
    c=np.abs(A)/(W+.01)
    return A/(np.abs(A)+1.e-7),c*c*(1.-np.exp(-W/1.28)),high,g


def dark_edge_jump(rows):
    '''Consecutive perpendicular hair-to-skin scans, 0..255 linear pixel values or RGB means.
    Sample every quarter of a source pixel from dark hair into exposed skin.
    Caller supplies contiguous segments in boundary order, avoiding occluded endpoints.
    Returns the local jump series, total gradient peak series and normalized profiles.
    This is an optical measure. It does not directly estimate follicle count.
    '''
    from scipy.ndimage import gaussian_filter1d
    v=np.asarray(rows,float)
    if v.ndim!=2 or len(v)<3 or v.shape[1]<9 or not np.isfinite(v).all():
        raise ValueError('supply >=3 ordered finite profiles with >=9 samples each')
    low,high=np.percentile(v,[6,96],axis=1)
    vec=(v-low[:,None])/np.maximum(75.,high-low)[:,None]
    smooth=gaussian_filter1d(vec,1.28,axis=1)
    delta=smooth[:,4:]-smooth[:,:-4]
    dark=(smooth[:,4:]+smooth[:,:-4])*.5
    hard=np.max(delta*np.clip((.66-dark)/.34,0.,1.),axis=1)
    return gaussian_filter1d(hard,1.3),gaussian_filter1d(np.max(delta,axis=1),1.25),vec

