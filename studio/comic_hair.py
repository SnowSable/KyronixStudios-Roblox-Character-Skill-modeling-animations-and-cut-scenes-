"""Transfer a two-axis comic ramp to a fused crown. No character or palette dependency."""
import argparse,json
from pathlib import Path
import numpy as np


def validate(uv):
    a=np.asarray(uv,float)
    if a.ndim!=2 or a.shape[1]!=2 or not len(a) or not np.isfinite(a).all():
        raise ValueError('Expected finite UV pairs')
    if a.min()<0 or a.max()>1:raise ValueError('Palette will wrap')
    span=np.percentile(a,95,axis=0)-np.percentile(a,5,axis=0)
    if span[0]<.18 or span[1]<.30:raise ValueError('Compressed light or growth axis. Inspect guide registration')
    return span.tolist()

def transfer(guides,mesh,light=(-.55,0,1),overrides=None,transition=.71,shade_bias=0):
    from lock_uv import coords,mix_neighbors
    v=np.asarray(mesh['vertices'],float);f=np.asarray(mesh['faces'],int)
    if np.linalg.norm(light)<1e-6 or not 0<transition<1:raise ValueError('Supply key direction and highlight transition')
    tone,t,c,_=coords(guides,v,f,light,overrides)
    # Broad lit faces with a small ink accent on concave channels. Normalize curvature to head scale.
    c=c*2/max(1.e-6,np.ptp(v[:,0]))
    s=.025+.85*tone+np.clip(c*1.9,-.13,.047)+.09*t+shade_bias
    s=mix_neighbors(f,s,2,.33)-np.minimum(.15,np.maximum(-c,0)*3)
    s+=.105*np.exp(-((s-transition)/.028)**2)-.068*np.exp(-((s-.40)/.028)**2)
    uv=np.stack([np.clip(s,.005,.99),np.clip(t,0,1)],1)
    validate(uv)
    return dict(mesh,uv=uv.tolist())

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['guides','mesh','result']:p.add_argument(key,type=Path)
    p.add_argument('--light',type=float,nargs=3,default=(-.55,0,1))
    a=p.parse_args()
    read=lambda f:json.loads(f.read_text(encoding='utf-8-sig'))
    data=transfer(read(a.guides),read(a.mesh),a.light)
    with a.result.open('x',encoding='utf8') as out:json.dump(data,out)
    print('5-95% palette span',validate(data['uv']))

