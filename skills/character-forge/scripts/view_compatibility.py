"""Conservative compatibility test for locked affine cameras. Optional numpy + scipy."""
import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np


def allowed(n, percentile):
    # For linear quantile interpolation the lower bracketing order statistic
    # must be <= target. The upper one can be larger. Use the generous count.
    return n - 1 - math.floor((n - 1) * percentile / 100)


def assess(data, heights, target_pct=.1, percentile=90):
    from scipy.optimize import linprog
    if not 2 <= len(heights) <= 10 or not 0 < target_pct < 100 or not 0 < percentile <= 100:
        raise ValueError("need 2 to 10 cameras and valid target and percentile")
    cameras = {}
    budgets = {}
    count = None
    for name, height in heights.items():
        if not math.isfinite(height) or height <= 0:
            raise ValueError("head height must be positive")
        m, d, xy, vis = [np.asarray(data[name + '_' + k]) for k in ('M','d','xy','vis')]
        if count is None:
            count = len(xy)
        if m.shape != (3,2) or d.shape != (2,) or xy.shape != (count,2) or vis.shape != (count,):
            raise ValueError("inconsistent camera or landmark shape")
        if not np.isin(vis, [0,1]).all() or not vis.any():
            raise ValueError("visibility must be binary with at least one measurement")
        vis = vis.astype(bool)
        if not all(np.isfinite(z).all() for z in (m,d,xy[vis])) or np.linalg.matrix_rank(m) != 2:
            raise ValueError("invalid affine camera or measurements")
        cameras[name] = (m.T * (100/height), (xy-d)*(100/height), vis)
        budgets[name] = allowed(int(vis.sum()), percentile)
    joint, missing = [], []
    for i in range(count):
        keys = [k for k in cameras if cameras[k][2][i]]
        if len(keys)<2:
            continue
        a = np.vstack([cameras[k][0] for k in keys])
        b = np.concatenate([cameras[k][1][i] for k in keys])
        ab = np.vstack((a,-a))
        res = linprog([0,0,0,1], A_ub=np.c_[ab,-np.ones(len(ab))], b_ub=np.r_[b,-b],
                      bounds=[(None,None)]*3+[(0,None)],method="highs")
        if not res.success:
            missing.append(i)
            continue
        joint.append(dict(index=i,views=keys,lower_pct=float(res.fun)))
    conflicts = [r for r in joint if r['lower_pct'] > target_pct+1e-6]
    subsets = []
    for n in range(2,len(cameras)+1):
        for keys in itertools.combinations(cameras,n):
            # Count a guaranteed miss only when all its views lie in this subset.
            bad = sum(set(r['views']).issubset(keys) for r in conflicts)
            budget = sum(budgets[k] for k in keys)
            if bad>budget:
                subsets.append(dict(views=keys,conflicts=bad,allowance=budget))
    verdict = 'incompatible' if subsets else ('inconclusive' if missing or not joint else 'not_ruled_out')
    return dict(verdict=verdict,scope='locked affine camera matrices, fixed correspondence and visibility, linear percentile',
        target_pct=target_pct,percentile=percentile,heights=heights,max_outliers=budgets,
        tested=len(joint),above_target=len(conflicts),incompatible_subsets=subsets,unsolved=missing,landmarks=joint)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cameras',type=Path)
    p.add_argument('protocol',type=Path)
    p.add_argument('output',type=Path)
    args=p.parse_args()
    plan=json.loads(args.protocol.read_text('utf-8-sig'))
    names=plan['fit']
    if len(set(names))!=len(names):
        raise ValueError("duplicate view")
    with np.load(args.cameras,allow_pickle=False) as data:
        result=assess(data,{k:float(plan['normalization_px'][k]) for k in names},
                      float(plan['target_pct']),float(plan.get('percentile',90)))
    with args.output.open('x',encoding='utf8') as f:
        json.dump(result,f,indent=2,ensure_ascii=False,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!='landmarks'}))


if __name__=='__main__':
    main()
