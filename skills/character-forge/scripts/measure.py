"""Measure source and renders, never change the input image. Uses Pillow and NumPy."""
import numpy as np
from PIL import Image, ImageOps


def load(path):
    with Image.open(path) as im:
        return np.asarray(ImageOps.exif_transpose(im).convert('RGBA'))


def linear(x):
    c=np.asarray(x,float)/255
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def luminance(rgb):
    y=linear(rgb) @ [.2126,.7152,.0722]
    return np.where(y>.008856,116*np.cbrt(y)-16,903.3*y)


def bounds(image):
    h,w=image.shape[:2]
    if image[:,:,3].min()<50:
        m=image[:,:,3]>127
        method='alpha'
    else:
        z=image[:,:,:3].astype(float)
        bg=(np.median(z[:,:max(1,w//25)],axis=1)+np.median(z[:,-max(1,w//25):],axis=1))*.5
        m=np.linalg.norm(z-bg[:,None,:],axis=-1)>32
        method='border-color estimate, verify background'
    ys,xs=np.nonzero(m)
    if len(xs)==0:raise ValueError("no silhouette, supply transparent or higher contrast input")
    rows=np.flatnonzero(m.any(1))
    return dict(size=[w,h],method=method,box=[int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)],
                rows=np.column_stack((rows,m[rows].argmax(1),w-1-m[rows,::-1].argmax(1))).tolist())


def crop(img,rect):
    x,y,u,v=rect
    if not(0<=x<u<=img.shape[1] and 0<=y<v<=img.shape[0]):raise ValueError(rect)
    return img[y:v,x:u,:3]


def zones(img,boxes):
    out={}
    for name,rect in boxes.items():
        m=luminance(crop(img,rect))
        # V40: brightness, threshold sensitivity and independent trough spacing
        k=m.shape[1]//2
        entry={'L_percentiles':np.percentile(m,[10,50,90]).tolist(),
               'bright_width_px':{str(t):float((m>t).sum(1).mean()) for t in [65,72,79]}}
        if k>1:
            entry['trough_gap_px']=float(np.median(m[:,k:].argmin(1)+k-m[:,:k].argmin(1)))
            for t in [24,32,40,48]:
                weight=np.maximum(t-m,0)
                def center(w):
                    return float(w.sum(0)@np.arange(w.shape[1])/w.sum()) if w.sum()>0 else None
                a,b=center(weight[:,:k]),center(weight[:,k:])
                entry['dark_centers_'+str(t)]=None if a is None or b is None else b+k-a
        out[name]=entry
    return out


def pigment(rgb):
    """V26 reduced single-patch estimate. Fit log irradiance, reject outliers."""
    h,w=rgb.shape[:2]
    y,x=np.mgrid[-1:1:complex(h),-1:1:complex(w)]
    A=np.stack((np.ones_like(x),x,y,x*y,x*x,y*y),axis=2).reshape(-1,6)
    v=np.log(linear(rgb.reshape(-1,3)).clip(.003))
    wt=np.ones(len(v))
    for _ in range(5):
        H=A.T*wt
        c=np.linalg.solve(H@A+np.diag([.01,1,1,3,3,3]),H@v)
        delta=v-A@c
        wt=1/(1+np.sum(delta**2,axis=1)/.09)
    return np.exp(c[0]).clip(.002,1).tolist()


def compare(ref,render):
    rows={y:(a,b) for y,a,b in render['rows']}
    both=[[y,rows[y][0]-a,rows[y][1]-b] for y,a,b in ref['rows'] if y in rows]
    if not both:return {'overlap_rows':0}
    d=np.array(both)[:,1:]
    return dict(overlap_rows=len(d),source_rows=len(ref['rows']),render_rows=len(rows),
                median_abs_px=np.median(abs(d),axis=0).tolist(),
                signed_mean_px=d.mean(0).tolist(),p90_abs_px=np.percentile(abs(d),90,axis=0).tolist(),
                rows=both)

