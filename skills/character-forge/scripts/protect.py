"""Restore a rest-shape prior with a smooth geodesic collar. Input aligned, same topology, in meters."""
import numpy as np
def protect(base, candidate, edges, selection, falloff=.018):
    import heapq
    if candidate.shape!=base.shape or not np.isfinite(candidate).all() or not np.isfinite(base).all():raise ValueError('bad geometry')
    graph=[[]for _ in base]
    if not np.isfinite(falloff) or falloff<=0 or not np.any(selection):raise ValueError('mask or collar')
    for (i,j),length in zip(edges,np.linalg.norm(base[edges[:,0]]-base[edges[:,1]],axis=1)):
        graph[i].append((j,length));graph[j].append((i,length))
    d=np.full(len(base),np.inf);d[selection]=0.
    queue=[(0.,i) for i in np.flatnonzero(selection)]
    while queue:
        x,i=heapq.heappop(queue)
        if x>d[i]:continue
        for j,w in graph[i]:
            if x+w<min(falloff,d[j]):
                d[j]=x+w;heapq.heappush(queue,(x+w,j))
    t=np.minimum(1,d/falloff)
    alpha=(t*t*(3-2*t))[:,None]
    return base+alpha*(candidate-base)
