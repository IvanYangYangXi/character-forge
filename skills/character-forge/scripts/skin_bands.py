"""Measure narrow colour bands in unlit linear albedo. Inputs must use matched orthographic framing."""
import argparse,json
from pathlib import Path
import numpy as np
import cv2
def load(path):
 a=cv2.imdecode(np.fromfile(path,np.uint8),cv2.IMREAD_UNCHANGED)
 if a is None or a.ndim!=3 or a.shape[2]<3 or a.dtype!=np.uint16:
  raise ValueError('Expected linear 16-bit RGB PNG')
 return a[:,:,2::-1].astype('f')/65535
def inspect(a,roi,ppmm):
 x,y,x1,y1=roi
 if not(0<=x<x1<=a.shape[1] and 0<=y<y1<=a.shape[0] and ppmm>0):raise ValueError('Bad ROI or scale')
 # Blur full field, evaluate interior. Feature-free neighbourhood required.
 gray=np.log(np.maximum(a @ np.array([.2126,.7152,.0722],dtype='f'),.005))
 def blur(mm):return cv2.GaussianBlur(gray,(0,0),mm*ppmm)[y:y1,x:x1]
 p,b,c=blur(.16),blur(1.15),blur(5.8)
 def report(q):return dict(rms=float(np.sqrt((q*q).mean())),p95=float(np.percentile(abs(q),95)),signed_mean=float(q.mean()))
 return dict(medium=report(b-c),fine=report(p-b))
def compare(src,dst,box,ppmm):
 a,b=load(src),load(dst)
 if a.shape!=b.shape:raise ValueError('Different image size')
 return dict(roi=box,px_mm=ppmm,source=inspect(a,box,ppmm),result=inspect(b,box,ppmm))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('source');p.add_argument('result');p.add_argument('--roi',nargs=4,type=int,required=True)
 p.add_argument('--ppmm',type=float,required=True);opt=p.parse_args()
 print(json.dumps(compare(opt.source,opt.result,opt.roi,opt.ppmm),indent=2))
