"""Optional GLR v4 LiteRT adapter. Local RGB -> landmarks and repeatability in source pixels."""
import argparse, json, hashlib
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

def stats(points,sigmas,extent):
    pts=np.asarray(points,float)
    sd=np.asarray(sigmas,float).reshape(pts.shape[0],pts.shape[1],-1)
    if not (np.isfinite(pts).all() and np.isfinite(sd).all()) or (sd<0).any():
        raise ValueError("Invalid GLR result")
    center=np.median(pts,axis=0)
    jitter=np.sqrt(np.mean(np.sum((pts-center)**2,axis=2),axis=0))
    noise=np.sqrt(np.median(np.mean(sd**2,axis=-1),axis=0)+jitter**2)
    floor=max(.5,extent*.003)
    return center,noise,jitter,1/(1+(noise/floor)**2)


def probe(model,metadata,image,box):
    from ai_edge_litert.interpreter import Interpreter
    meta=json.loads(Path(metadata).read_text(encoding='utf8'))
    sig=meta['default_signature']
    task=next(s for s in meta['signatures'] if s['signature_name']==sig)
    lm=next(t['landmarks'] for t in task['tasks'] if 'landmarks' in t)
    roi=meta['roi_info']
    w=roi['roi_size']['width']
    if roi['roi_size']['height']!=w or len(lm['landmark_indices'])!=729:
        raise ValueError('Expected square v4 GLR metadata')
    interp=Interpreter(model_content=Path(model).read_bytes())
    interp.allocate_tensors()
    run=interp.get_signature_runner(sig)
    with Image.open(image) as source:
        im=ImageOps.exif_transpose(source).convert('RGB')
    x,y,r,b=map(float,box)
    if not (0<=x<r<=im.width and 0<=y<b<=im.height):raise ValueError('Face box outside image')
    mids=np.array([(x+r)/2,(y+b)/2])
    size=max(r-x,b-y)
    points=[];sigmas=[]
    for m in [1,.96,1.04]:
        side=size*(1+roi['expansion_factor'])*m
        p=mids-side*.5
        sample=im.transform((w,w),Image.Transform.EXTENT,(*p,*(p+side)),Image.Resampling.BILINEAR)
        out=run(**{lm['image_key']:np.asarray(sample,dtype=np.uint8)[None]})
        points.append(out[lm['coordinates_key']][0]*side/w+p)
        sigmas.append(np.sqrt(out[lm['variances_key']][0].clip(0))*side/w)
    xy,sd,jitter,weight=stats(points,sigmas,size)
    inside=((xy>=0)&(xy<im.size)).all(1)
    weight*=inside
    return dict(ids=lm['landmark_indices'],xy=xy.tolist(),sigma_px=sd.tolist(),crop_rms_px=jitter.tolist(),
                weight=weight.tolist(),size=list(im.size),box=list(box),model_sha256=hashlib.sha256(Path(model).read_bytes()).hexdigest(),
                median_sigma_px=float(np.median(sd)),p90_jitter_px=float(np.percentile(jitter,90)),
                note='Check the face and mask hidden or intraoral points. These are GNM indices, not target mesh vertex IDs.')


def compare(a,b):
    if any(a[k]!=b[k] for k in ['model_sha256','size','ids','box']):
        raise ValueError('Same camera, scale, ROI, model and landmark order required')
    dist=np.linalg.norm(np.array(a['xy'])-b['xy'],axis=1)
    w=np.minimum(a['weight'],b['weight'])
    if not np.any(w>0):raise ValueError('No supported points')
    return dict(weighted_px=float(np.average(dist,weights=w)),median_px=float(np.median(dist[w>0])),
                p90_px=float(np.percentile(dist[w>0],90)),effective_count=float(w.sum()**2/(w@w)),
                errors_px=dist.tolist(),weights=w.tolist())


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for arg in ['model','metadata','image','output']:ap.add_argument(arg,type=Path)
    ap.add_argument('--box',nargs=4,type=float,required=True)
    ap.add_argument('--baseline',type=Path)
    args=ap.parse_args()
    data=probe(args.model,args.metadata,args.image,args.box)
    if args.baseline:data['comparison']=compare(json.loads(args.baseline.read_text(encoding='utf8')),data)
    with args.output.open('x',encoding='utf8') as f:json.dump(data,f,allow_nan=False)
    print(len(data['ids']),'points, median sigma and p90 crop jitter',data['median_sigma_px'],data['p90_jitter_px'])
    if args.baseline:print('weighted displacement px',data['comparison']['weighted_px'])
