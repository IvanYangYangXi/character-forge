"""Audit an existing, single-turn AI clip with measured yaw. No time-to-angle assumption."""
from pathlib import Path
import argparse, hashlib,json
import numpy as np
def sha(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def assess(rows,closure,max_error=2.,max_gap=35.):
    if not np.isfinite([closure,max_error,max_gap]).all() or closure<0 or not 0<max_error<=10 or not 0<max_gap<=45:raise ValueError('limits')
    if len(rows)<9 or any(type(r['frame'])!=int or r['frame']<0 for r in rows) or any(b['frame']<=a['frame'] for a,b in zip(rows,rows[1:])):raise ValueError('ordered measured frames required')
    yaw=np.array([r['yaw'] for r in rows],float)
    if not np.isfinite(yaw).all():raise ValueError('unknown angle')
    yaw=np.degrees(np.unwrap(np.radians(yaw)))
    sign=1 if yaw[-1]>yaw[0] else -1
    yaw=sign*(yaw-yaw[0]);keep=[];seen=set();rejected=[]
    for i,r in enumerate(rows):
        e=float(r['p90_pct']);p=float(r['max_pct'])
        if not 0<=e<=p<float('inf'):raise ValueError('missing measurements')
        if e>max_error or p>2*max_error or r['reviewed'] is not True or r['pixel_sha256'] in seen:
            rejected.append(r['frame']);continue
        seen.add(r['pixel_sha256']);keep.append(i)
    gaps=np.diff(np.r_[0,yaw[keep],360])
    ok=bool(len(keep)>=9 and abs(yaw[-1]-360)<=8 and min(np.diff(yaw))>=-3 and gaps.max()<=max_gap and closure<=max_error)
    return dict(eligible=ok,span_deg=float(yaw[-1]),max_gap_deg=float(gaps.max()),closure_pct=closure,
                selected=[rows[i]['frame'] for i in keep],rejected=rejected)
def audit(video,spec):
    import cv2
    file_hash=sha(video)
    if spec['video_sha256']!=file_hash or spec['origin']!='ai360' or not spec.get('three_view_sha256'):raise ValueError('missing source evidence')
    rows=spec['frames'];wanted={r['frame']:r for r in rows}
    cap=cv2.VideoCapture(str(video));i=0
    try:
        while True:
            success,p=cap.read()
            if not success:break
            if i in wanted:wanted[i]['pixel_sha256']=hashlib.sha256(p.tobytes()).hexdigest()
            i+=1
    finally:cap.release()
    if not i or not rows or rows[0]['frame']!=0 or rows[-1]['frame']!=i-1:raise ValueError('incomplete clip or endpoints')
    r=assess(rows,spec['closure_pct'])
    return dict(r,kind='ai360',frames=i,video_sha256=file_hash,three_view_sha256=spec['three_view_sha256'])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['video','manifest','out']:p.add_argument(name,type=Path)
    a=p.parse_args();r=audit(a.video,json.loads(a.manifest.read_text('utf-8-sig')))
    a.out.write_text(json.dumps(r,indent=2));print(r)
    if not r['eligible']:raise SystemExit(1)
