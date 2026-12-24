"""Compare local luminance fluctuations and strong edges on registered DCC beauty stills. No image output."""
from pathlib import Path
import argparse, json
import cv2
import numpy as np

def read(f):
 a=cv2.imdecode(np.fromfile(f,np.uint8),cv2.IMREAD_COLOR)
 if a is None: raise ValueError(f'Cannot read {f}')
 return a.astype('f')@np.array([.0722,.7152,.2126],dtype='f')

def sample(a,regions):
 def b(sigma):return cv2.GaussianBlur(a,(0,0),sigma)
 residual=b(.65)-b(3.5)
 low=b(1.2)
 gradient=np.hypot(cv2.Sobel(low,cv2.CV_32F,1,0)/8,cv2.Sobel(low,cv2.CV_32F,0,1)/8)
 out={}
 for name,(x,y,u,v) in regions.items():
  if not (0<=x<u<=a.shape[1] and 0<=y<v<=a.shape[0] and min(u-x,v-y)>=16):raise ValueError('Invalid or tiny ROI '+name)
  out[name]={'grain_sd':float(residual[y:v,x:u].std()),'edge_p99':float(np.percentile(gradient[y:v,x:u],99))}
 return out

def compare(before,after,regions,repeat=None):
 a,b=read(before),read(after)
 if a.shape!=b.shape: raise ValueError('Mismatched image dimensions')
 src,ref=sample(a,regions),sample(b,regions)
 out={'regions':regions,'original':src,'candidate':ref,'ratios':{}}
 for n in src:
  out['ratios'][n]={k:(ref[n][k]/v if v>1.e-6 else None) for k,v in src[n].items()}
 if repeat:
  alt=read(repeat)
  if alt.shape!=a.shape:raise ValueError('Mismatched repeat dimensions')
  def residual(q):return q-cv2.GaussianBlur(q,(0,0),3.5)
  r,s=residual(a),residual(alt)
  cor={}
  for name,(x,y,u,v) in regions.items():
   w,t=r[y:v,x:u],s[y:v,x:u]
   cor[name]=float(np.corrcoef(w.ravel(),t.ravel())[0,1]) if min(w.std(),t.std())>1.e-6 else None
  out['repeat_residual_correlation']=cor
 return out

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('source');p.add_argument('candidate');p.add_argument('regions',type=Path,help='JSON mapping each name to [x0,y0,x1,y1]')
 p.add_argument('--seed-repeat',help='Same source scene with an independent seed')
 args=p.parse_args()
 print(json.dumps(compare(args.source,args.candidate,json.loads(args.regions.read_text('utf-8-sig')),args.seed_repeat),indent=2,ensure_ascii=False,allow_nan=False))

