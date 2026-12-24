"""Local jaw and groom checks for registered views. Inputs use unmarked reference coordinates."""
import argparse, json, math
from pathlib import Path
import numpy as np

JAW = ('jaw_ramus', 'jaw_body', 'jaw_chin')
HAIR = ('fringe_left','fringe_right','temple_left','temple_right',
        'rear_left','rear_right','rear_center')

def require(condition,message):
    if not condition:
        raise ValueError(message)

def trace(gray, guide, radius=10, sigma=1.8, step=.25):
    """Find a continuous bright-to-dark transition along the left normal of a 2D path."""
    from scipy.ndimage import gaussian_filter, map_coordinates
    from scipy.interpolate import CubicSpline
    t=np.asarray(guide,float)
    require(t.ndim==2 and t.shape[1]==2 and len(t)>=3 and np.isfinite(t).all(),'invalid guide')
    lengths=np.r_[0,np.linalg.norm(np.diff(t,axis=0),axis=1).cumsum()]
    require(radius>0 and step>0 and sigma>0 and np.all(np.diff(lengths)>0),'bad corridor')
    spline=CubicSpline(lengths,t)
    u=np.linspace(0,lengths[-1],max(15,round(lengths[-1]/2)+1))
    p=spline(u)
    n=spline(u,1)[:,::-1]*[-1,1]
    n/=np.linalg.norm(n,axis=1)[:,None].clip(1e-8)
    offsets=np.arange(-radius,radius+.5*step,step)
    points=p[:,None]+offsets[:,None]*n[:,None]
    g=np.asarray(gray,float)
    require(g.ndim==2 and np.isfinite(g).all() and (points>=0).all() and
            (points < np.array(g.shape[::-1])).all(),'invalid image or out of bounds')
    y=map_coordinates(gaussian_filter(g,sigma),np.moveaxis(points[:,:,::-1],2,0))
    grad=-np.gradient(y,step,axis=1)
    score=4*np.log1p(np.maximum(grad,0)/4)-.021*offsets**2
    cost=-score[0]
    trans=.5*(offsets[:,None]-offsets[None,:])**2
    prev=[]
    for row in score[1:]:
        z=cost[:,None]+trans
        prev.append(z.argmin(0))
        cost=z.min(0)-row
    path=[cost.argmin()]
    for pred in reversed(prev):
        path.append(pred[path[-1]])
    idx=np.array(path[::-1])
    return offsets[idx],grad[np.arange(len(idx)),idx]

def stats(errors,total):
    a=np.asarray(errors,float)
    require(a.ndim==1 and len(a)<=total and total>0 and np.isfinite(a).all() and (a>=0).all(),'bad samples')
    return dict(total=int(total),valid=len(a),coverage=len(a)/total,
                median=float(np.median(a)) if len(a) else None,
                p90=float(np.percentile(a,90)) if len(a) else None)

def flow(reference,candidate,mask,threshold=.31):
    """Complex double-angle tangents with confidence as modulus. Highlights excluded upstream."""
    r,c,m=map(np.asarray,(reference,candidate,mask))
    require(r.shape==c.shape==m.shape and r.ndim==2 and np.isfinite(r).all() and
            np.isfinite(c).all() and threshold>0,'invalid direction fields')
    target=m.astype(bool)&(abs(r)>threshold)
    valid=target&(abs(c)>threshold)
    err=abs(np.angle(r[valid]*np.conj(c[valid])))*90/np.pi
    return stats(err,int(target.sum()))

UPDO = ('profile_fold','profile_crossing','profile_base')

def requirements(hair,updo=False):
    require(not updo or hair,'updo needs hair review')
    return JAW + (HAIR if hair else ()) + (UPDO if updo else ())

def validate_limits(limits,hair,updo=False):
    require(isinstance(limits,dict) and set(limits)==set(requirements(hair,updo)),'missing or unknown jaw/hair region')
    for name,v in limits.items():
        require(isinstance(v,dict) and all(type(v.get(k)) in (float,int) and math.isfinite(v[k]) and v[k]>=0
            for k in ('max_p90','min_coverage','drift')) and 0<v['min_coverage']<=1,'invalid limits '+name)

def assess(limits,report,hair,old=None,updo=False):
    validate_limits(limits,hair,updo)
    failures=[]
    require(set(report.get('regions',{}))==set(requirements(hair,updo)), 'missing or extra measured region')
    for k in requirements(hair,updo):
        a=report['regions'][k]
        if a.get('source') in ('mirrored_diagnostic','inferred','self_render'):
            failures.append(k+'_unverified')
        count=a['valid'];total=a['total']
        require(type(count)==type(total)==int and total>0 and 0<=count<=total,'invalid counts')
        expected='profile' if k in UPDO else 'back' if k.startswith('rear_') else ('front' if k.startswith('fringe_') else 'oblique')
        require(a['view']==expected and a['unit']==('px' if k in JAW else 'deg'),'wrong view or unit '+k)
        require(a['method']==('internal_transition' if k in JAW else 'dark_tangent'),'wrong measurement '+k)
        require(abs(a['coverage']-count/total)<1e-8,'inconsistent coverage')
        if count==0 or count/total<limits[k]['min_coverage']:
            failures.append(k+'_coverage')
            continue
        p=a['p90']
        require(type(p) in (int,float) and math.isfinite(p) and p>=0,'invalid p90')
        if p>limits[k]['max_p90']:
            failures.append(k+'_limit')
        if old is not None and p>old['regions'][k]['p90']+limits[k]['drift']+1e-9:
            failures.append(k+'_regression')
    return failures

def exposure(mask,skin):
    # Measure the number of exposed pixels and the widest occupied scanline in a fixed, part-specific ROI.
    import hashlib
    m,a=np.asarray(mask),np.asarray(skin)
    require(m.ndim==2 and m.shape==a.shape and m.dtype==a.dtype==np.dtype(bool) and m.any(),'invalid aperture mask')
    exposed=m&a
    return dict(area=int(exposed.sum()),width=int(exposed.sum(1).max()),
                roi=hashlib.sha256(str(m.shape).encode()+m.tobytes()).hexdigest())

def check_exposure(limit,sample):
    require(isinstance(sample,dict) and isinstance(limit,dict) and isinstance(limit.get('roi'),str) and
            len(limit['roi'])==64 and sample.get('roi')==limit['roi'],'aperture ROI changed')
    for k in ('area','width'):
        require(all(type(o.get(k)) is int and o[k]>=0 for o in (limit,sample)),'invalid aperture data')
    require(sample['area']>=sample['width'] and bool(sample['area'])==bool(sample['width']),'inconsistent aperture data')
    return sample['area']<=limit['area'] and sample['width']<=limit['width']

def check_locks(limits,report,old=None):
    """Reject a hidden or misdirected local lock even if its surrounding region improved."""
    require(isinstance(limits,dict) and len(limits)>=2,'need multiple lock patches')
    require(isinstance(report,dict) and set(report)==set(limits),'lock patch mismatch')
    failed=[]
    for k,r in limits.items():
        a=report[k]
        require(isinstance(r.get('layer'),str) and r['layer'] and a.get('layer')==r['layer'],'wrong lock layer')
        for data,fields in [(r,['min_coverage','min_visible','max_median','drift']),
                            (a,['coverage','visible'])]:
            require(all(type(data.get(n)) in (float,int) and math.isfinite(data[n]) and data[n]>=0 for n in fields),'invalid lock data')
        require(0<r['min_visible']<=1 and 0<r['min_coverage']<=1 and a['visible']<=1 and a['coverage']<=1,'lock fraction')
        if 'exposure' in r and not check_exposure(r['exposure'],a.get('exposure')):failed.append(k+'_exposure')
        if a['visible']<r['min_visible']:failed.append(k+'_hidden')
        if a['coverage']<r['min_coverage']:
            failed.append(k+'_coverage')
            continue
        m=a['median']
        require(type(m) in (float,int) and math.isfinite(m) and 0<=m<=90,'invalid lock angle')
        if m>r['max_median']:failed.append(k+'_direction')
        if old is not None:
            prev=old[k]
            require(a.get('mask_sha256') and a['mask_sha256']==prev.get('mask_sha256'),'lock patch moved')
            if prev.get('median') is not None and m>prev['median']+r['drift']:failed.append(k+'_regression')
    return failed

def edge_transition(rows, step=1., min_contrast=45.):
    """Subpixel crossing position and 10–90 width of oriented dark-to-light scans.

    Rows start inside hair and end inside skin. Keep a single coordinate system
    across candidates. Reject low contrast or strong multiple boundaries.
    """
    r=np.asarray(rows,dtype=float)
    require(r.ndim==2 and len(r)>0 and r.shape[1]>=15,'need NxM samples, M>=15')
    require(np.isfinite(r).all() and np.isfinite([step,min_contrast]).all() and step>0 and min_contrast>0,'bad transition input')
    n=r.shape[1]
    k=max(2,n//8)
    lo=np.median(r[:,:k],1)
    span=np.median(r[:,-k:],1)-lo
    y=(r-lo[:,None])/np.maximum(span[:,None],1e-8)
    y=(y[:,:-2]+2*y[:,1:-1]+y[:,2:])*.25
    valid=(span>=min_contrast)&(np.max(np.maximum.accumulate(y,axis=1)-y,axis=1)<.48)
    out=[]
    for h in [.1,.5,.9]:
        crossings=(y[:,:-1]<=h)&(y[:,1:]>h)
        valid&=crossings.any(1)
        i=np.argmax(crossings,1)
        j=np.arange(len(r))
        f=np.clip((h-y[j,i])/np.maximum(y[j,i+1]-y[j,i],1e-9),0,1)
        out.append((1+i+f-(n-1)/2)*step)
    valid&=(out[0]<out[1])&(out[1]<out[2])
    return dict(valid=valid,position=np.where(valid,out[1],np.nan),
                width=np.where(valid,out[2]-out[0],np.nan),contrast=span,
                core=np.where(valid,out[0],np.nan),outer=np.where(valid,out[2],np.nan))


def opening_components(skin, seed, area_min=6):
    """Separate seeded openings from isolated candidates, before clipping to the garment."""
    from scipy.ndimage import label
    a,b=np.asarray(skin),np.asarray(seed)
    require(a.ndim==2 and a.shape==b.shape and a.dtype==b.dtype==np.bool_, 'expected two boolean masks')
    require(type(area_min)==int and area_min>0 and np.any(a&b),'missing opening or invalid minimum')
    idx,n=label(a,np.ones((3,3),int))
    seen=np.isin(idx,np.unique(idx[a&b]))
    counts=np.bincount(idx.ravel(),minlength=n+1)
    return seen,a & ~seen & (counts[idx]>=area_min)

def rigid_residual(source, result):
    """Max residual after aligning corresponding 3D points with a proper rotation."""
    a,b=map(lambda x:np.asarray(x,float),(source,result))
    require(a.ndim==2 and a.shape==b.shape and a.shape[1]==3 and len(a)>=4
            and np.isfinite([a,b]).all(), 'invalid 3D correspondence')
    a=a-a.mean(0); b=b-b.mean(0)
    require(np.linalg.matrix_rank(a)==3,'expected a nonplanar shell')
    u,_,vh=np.linalg.svd(a.T@b)
    u[:,-1]*=np.sign(np.linalg.det(u@vh))
    return float(np.linalg.norm(a@u@vh-b,axis=1).max())

def lift_profile(points_mm, signed_mm, stations=(3, 8, 15, 25)):
    """Interpolate premeasured scalp gaps at fixed arclengths. Never extend short hairs."""
    p,h,t=map(lambda a:np.asarray(a,float),(points_mm,signed_mm,stations))
    require(p.ndim==3 and p.shape[-1]==3 and p.shape[:2]==h.shape and len(p)>0 and p.shape[1]>=2, 'bad path or gap shapes')
    require(t.ndim==1 and len(t)>0 and np.isfinite(t).all() and t.min()>=0 and np.all(np.diff(t)>0), 'bad stations')
    require(np.isfinite(p).all() and np.isfinite(h).all(), 'nonfinite input')
    dist=np.cumsum(np.linalg.norm(np.diff(p,axis=1),axis=2),axis=1)
    dist=np.pad(dist,((0,0),(1,0)))
    out=[]
    for a in t:
        mask=dist[:,-1]>=a
        i=np.where(mask)[0]
        j=(dist[mask]<a).sum(1).clip(1,dist.shape[1]-1)
        alpha=(a-dist[i,j-1])/np.maximum(dist[i,j]-dist[i,j-1],1e-12)
        v=h[i,j-1]+alpha*(h[i,j]-h[i,j-1])
        out.append(dict(mm=float(a),n=len(i),q10_50_90=np.percentile(v,[10,50,90]).tolist() if len(i) else []))
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan',type=Path)
    parser.add_argument('report',type=Path)
    parser.add_argument('--baseline',type=Path)
    args=parser.parse_args()
    def load(p):return json.loads(p.read_text('utf-8-sig'))
    plan=load(args.plan)
    errors=assess(plan['head_limits'],load(args.report),plan['review_hair'],load(args.baseline) if args.baseline else None,updo=plan.get('review_updo',False))
    if 'updo_patches' in plan:
        errors.extend(check_locks(plan['updo_patches'],load(args.report)['locks'],load(args.baseline)['locks'] if args.baseline else None))
    print(json.dumps({'failed':errors}))
    raise SystemExit(int(bool(errors)))

