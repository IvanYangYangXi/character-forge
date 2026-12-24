"""Measure occlusion from paired DCC passes or check calibrated inferred landmarks."""
import argparse,json,re,hashlib
from pathlib import Path
import numpy as np
from PIL import Image

def projected(rows,limit_pct=2.0):
    """Visible common anchors only. Expected xy are locked projections, never fitted here."""
    if not 0<limit_pct<100:raise ValueError('threshold')
    scores={}
    for view,row in rows.items():
        expected=np.asarray(row['expected'],float);xy=np.asarray(row['candidate'],float)
        scale=float(row['scale_px'])
        if (expected.shape!=xy.shape or expected.ndim!=2 or expected.shape[1]!=2 or len(expected)<4
            or not np.isfinite(expected).all() or not np.isfinite(xy).all() or not 0<scale<float('inf')
            or np.linalg.matrix_rank(expected-expected.mean(0))<2):
            raise ValueError('insufficient calibrated anchors')
        d=100*np.linalg.norm(expected-xy,axis=1)/scale
        scores[view]=dict(p90=float(np.percentile(d,90)),peak=float(d.max()),count=len(d))
    return dict(eligible=len(scores)>=3 and all(r['p90']<=limit_pct and r['peak']<=2*limit_pct for r in scores.values()),views=scores)

def inspect(folder):
    folder=Path(folder);data=json.loads((folder/'states.json').read_text('utf-8-sig'));parts={}
    for k,v in data.items():
        match=re.fullmatch(r'([a-z_-]+)(M?[0-9]+)',k)
        if not match or not {'off','on','offmask','onmask'}<=v.keys():raise ValueError('missing paired passes '+k)
        group=match[1];a=v['on']
        if not all(a.get(f) for f in ('surface','uv','topology','camera','scale','dimensions')):raise ValueError('missing state')
        masks=[]
        for phase in v:
            with Image.open(folder/(k+'_'+phase+'.png'))as im:
                if list(im.size)!=a['dimensions']:raise ValueError(k+' crop changed')
                if phase in ('offmask','onmask'):im.load()
            if phase=='offmask' or phase=='onmask':
                with Image.open(folder/(k+'_'+phase+'.png')) as im:masks.append((phase,np.array(im.convert('L'))>127))
        off,on=(dict(masks)[p] for p in ('offmask','onmask'))
        if off.sum()<32:raise ValueError(k+' target missing')
        r=parts.setdefault(group,dict(views={},cameras=set()))
        r['cameras'].add(str(a['camera']))
        r['views'][k]=dict(hidden_pct=round(float((off&~on).sum()*100/off.sum()),2),
            added_pct=round(float((on&~off).sum()*100/off.sum()),2),same_state=all(x==a for x in v.values()))
    for r in parts.values():
        r['distinct_views']=len(r.pop('cameras'))
        r['pass']=r['distinct_views']>=3 and all(v['same_state'] and v['added_pct']<1 for v in r['views'].values())
        r['isolate']=max(x['hidden_pct'] for x in r['views'].values())>=15
    return dict(kind='paired_layers',stable=bool(parts) and all(x['pass'] for x in parts.values()),parts=parts)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('--model',type=Path);p.add_argument('--anchors',type=Path);p.add_argument('--limit',type=float,default=2.)
    a=p.parse_args();r=inspect(a.folder)
    if a.model:
        with a.model.open('rb') as f:r['model_sha256']=hashlib.file_digest(f,'sha256').hexdigest()
    if a.anchors:r['calibration']=projected(json.loads(a.anchors.read_text('utf-8-sig')),a.limit)
    (a.folder/'review.json').write_text(json.dumps(r,indent=2))
    print(json.dumps(r))
    if not r['stable'] or not r.get('calibration',{}).get('eligible',True):raise SystemExit(1)
