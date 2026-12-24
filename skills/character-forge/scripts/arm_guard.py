"""Use paired, ordered section centres rather than hand contours to audit forearms."""
import numpy as np
def arm_axis(elbow,wrist,tip,centers,plane=(2,1)):
    a,b,c=[np.asarray(v,float)for v in [elbow,wrist,tip]]
    p=np.asarray(centers,float)
    if p.ndim!=2 or p.shape[1]!=3 or min(len(p),len(a),len(b),len(c))<3 or not np.isfinite(np.vstack([a,b,c,p])).all():raise ValueError('need at least three finite 3D section centers')
    v=b-a;L=np.linalg.norm(v)
    if L<1e-7:raise ValueError('missing forearm length')
    axis=v/L;u=(p-a)@axis
    if (np.diff(u)<=0).any() or u[0]<0 or u[-1]>L:raise ValueError('sort centers along elbow to wrist')
    err=np.linalg.norm(p-a-u[:,None]*axis,axis=1)
    def tilt(v):
        if np.hypot(*v[list(plane)])<1e-6:raise ValueError('collapsed projection')
        return float(np.rad2deg(np.arctan2(v[plane[0]],-v[plane[1]])))
    diff=(tilt(c-b)-tilt(v)+180)%360-180
    return dict(n=len(p),span=float(L),peak=float(err.max()),p95=float(np.percentile(err,95)),rms=float(np.mean(err**2)**.5),forearm_deg=tilt(v),hand_deg=tilt(c-b),delta_deg=float(diff))
if __name__=='__main__':
    a=[0,4,0];b=[0,0,0];c=[0,-1,0]
    for offset in [0,1]:
        r=arm_axis(a,b,c,[[0,3,0],[0,2,offset],[0,1,0]])
        assert r['peak']==offset and r['delta_deg']==0
    assert abs(arm_axis(a,b,[0,-1,1],[[0,3,0],[0,2,0],[0,1,0]])['hand_deg']-45)<1e-6
    print('arm guard tests passed')
