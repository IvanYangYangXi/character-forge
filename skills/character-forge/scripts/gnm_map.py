"""Map matched V4 head and body regions by oriented topology. No sorted-index assumption."""
import numpy as np
def correspondence(head,body):
    groups=[dict(zip(z['vertex_group_names'],z['vertex_groups'])) for z in (head,body)]
    ids=np.flatnonzero(groups[1]['head']>.5)
    n=len(ids)
    inv=np.full(len(groups[1]['head']),-1);inv[ids]=np.arange(n)
    q0=head['quads'].astype(int)
    q1=inv[body['quads']];q1=q1[(q1>=0).all(axis=1)]
    if q0.shape!=q1.shape or n!=len(head['template_vertex_positions']):raise ValueError('unexpected topology')
    keys=sorted(set(groups[0])&set(groups[1]))
    features=np.array([np.r_[groups[0][k],groups[1][k][ids]]>.5 for k in keys]).T
    colors=np.unique(features,axis=0,return_inverse=True)[1].ravel()
    q=np.r_[q0,q1+n]
    edges=np.column_stack((q.ravel(),np.roll(q,1,axis=1).ravel()))
    edges=np.unique(np.r_[edges,edges[:,::-1]],axis=0)
    count=np.bincount(edges[:,0],minlength=2*n)
    slots=np.arange(len(edges))-np.repeat(np.cumsum(count)-count,count)
    for step in range(80):
        table=np.full((n*2,count.max()),-1,dtype=int)
        table[edges[:,0],slots]=colors[edges[:,1]]
        new=np.unique(np.c_[colors,np.sort(table,axis=1)],axis=0,return_inverse=True)[1].ravel()
        if new.max()==colors.max(): break
        colors=new
    a,b=np.split(colors,2)
    if not np.array_equal(np.sort(a),np.sort(b)):raise ValueError('different semantic graphs')
    mapping=np.empty(n,int);mapping[np.argsort(a)]=np.argsort(b)
    # Symmetric internal components have identical UVs in the two files.
    from collections import defaultdict
    def keyset(z):
        d=defaultdict(list)
        for p,uv in zip(z['quads'].flat,z['quad_uvs'].reshape(-1,2)):d[p].append(tuple(uv))
        return {k:tuple(sorted(v)) for k,v in d.items()}
    ambiguous=np.where(np.bincount(a)[a]>1)[0]
    print('ambiguous',len(ambiguous))
    if len(ambiguous):
        x,y=keyset(head),keyset(body)
        for p in ambiguous:
            opts=[i for i in np.flatnonzero(b==a[p]) if len(x[p])==len(y[ids[i]]) and np.allclose(x[p],y[ids[i]],atol=2e-5,rtol=0)]
            if len(opts)!=1:raise ValueError(('unresolved',p,len(opts),len(np.flatnonzero(b==a[p]))))
            mapping[p]=opts[0]
    def faces(q):
        return {tuple(np.roll(f,-np.argmin(f))) for f in q}
    if len(set(mapping))!=n or faces(mapping[q0])!=faces(q1):raise ValueError('unverified topology')
    return ids[mapping]
if __name__=='__main__':
    import sys
    m=correspondence(np.load(sys.argv[1]),np.load(sys.argv[2]))
    print('mapped',len(m))
    with open(sys.argv[3],'xb') as f:np.save(f,m)
