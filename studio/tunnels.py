"""Locate residual tunnels across a closed hair shell for a guide-level repair."""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import minimum_spanning_tree,dijkstra

def tunnels(V,F,attempts=8):
    V=np.array(V,dtype=float);F=np.asarray(F,dtype=int)
    ff=np.repeat(np.arange(len(F)),3)
    ii=F.ravel();jj=np.roll(F,-1,axis=1).ravel()
    i=np.minimum(ii,jj);j=np.maximum(ii,jj)
    idx=np.lexsort((i,j))
    if not (np.array_equal(i[idx][::2],i[idx][1::2]) and np.array_equal(j[idx][::2],j[idx][1::2])):
        raise ValueError('Use a closed triangle shell')
    a,b=ff[idx][::2],ff[idx][1::2]
    x,y=i[idx][::2],j[idx][::2]
    length=np.linalg.norm(V[x]-V[y],axis=1)
    graph=coo_matrix((length,(x,y)),shape=(len(V),len(V))).tocsr()
    graph=graph+graph.T
    n=len(x)-len(F)-len(V)+2
    if not n:return []
    starts=[int(np.argmin(V[:,2]))];candidates=[]
    for turn in range(attempts):
        dist,parent=dijkstra(graph,indices=starts[-1],return_predecessors=True)
        if not np.isfinite(dist).all():raise ValueError('Detached section')
        keep=(parent[x]!=y)&(parent[y]!=x)
        order=(dist[x]+dist[y]+length)
        dual=coo_matrix((-order[keep],(a[keep],b[keep])),shape=(len(F),len(F))).tocsr()
        mask=minimum_spanning_tree(dual).tocsr()
        rem=np.flatnonzero(keep&(np.array(mask[a,b]).ravel()==0))
        def path(i):
            l=[]
            while i>=0:l.append(i);i=parent[i]
            return l
        local=[]
        for edge in rem:
            u=path(x[edge]);v=path(y[edge])
            while len(u)>1 and len(v)>1 and u[-2]==v[-2]:u.pop();v.pop()
            idx=u+v[-2::-1]
            pts=V[idx]
            le=np.linalg.norm(pts-np.roll(pts,1,axis=0),axis=1).sum()
            local.append((le,idx))
        candidates.extend(local)
        if not local:break
        starts.append(sorted(local)[(turn//2)%len(local)][1][0] if turn%2==0 else int(dist.argmax()))
    found=[]
    for le,idx in sorted(candidates):
        pts=V[idx]
        if any(set(idx).intersection(p['ring']) for p in found):continue
        found.append(dict(center=pts.mean(0).tolist(),diameter=le/np.pi,ring=idx))
    return found
if __name__=='__main__':
    from pathlib import Path
    import json,sys
    mesh=json.loads(Path(sys.argv[1]).read_text())
    for result in tunnels(mesh['vertices'],mesh['faces']):
        print('Tunnel',np.round(result['center'],4),'width',round(result['diameter'],4),'edges',len(result['ring']))