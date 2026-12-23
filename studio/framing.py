"""Correct a blocked lens against sparse, manually marked screen positions. No image or model dependencies."""
import math
import numpy as np
from flow import Curve

def fit_lens(view,xyz,uv,aspect=16/9,limit=.15,strength=1.,weights=None):
    """Find lateral, vertical and depth travel in camera units. Keep orientation and focal length."""
    M,angle=view
    local=(np.asarray(xyz)-M[:3,3])@M[:3,:3]
    depth=-local[:,2]
    end=np.asarray(uv,float)
    if end.shape!=(len(local),2) or not np.isfinite(end).all() or np.any(depth<=.05):
        raise ValueError('Frame markers must be finite and in front of the starting lens')
    if not 0<=strength<=1 or not 0<=limit<.9:raise ValueError('Invalid framing bounds')
    slope=(2*end-1)*np.array([aspect,-1])*math.tan(math.radians(angle)/2)
    error=local[:,:2]-depth[:,None]*slope
    wt=np.ones(len(local)) if weights is None else np.asarray(weights,float)
    if not np.isfinite(wt).all() or min(wt)<=0:raise ValueError('Use positive framing weights')
    wt=wt/depth**2
    def mean(v):return np.average(v,weights=wt,axis=0)
    residual=slope-mean(slope)
    # Remove the common shift before estimating a dolly. A single mark only pans.
    length=mean((residual**2).sum(axis=1))
    push=mean(((error-mean(error))*residual).sum(axis=1))/length if length>.003 else 0.
    z=np.clip(push,-limit*depth.min(),limit*depth.min())
    return np.r_[mean(error-slope*z),z]*strength

def setup(d):
    for i,(shot,lens,_) in enumerate(d.shots):
        if 'framing' not in shot:continue
        spec=shot['framing']
        corrections=[]
        states=[]
        for row in spec['marks']:
            f=row[0]
            if d.shot(f)!=i or f>=d.end:raise ValueError('Framing marks must stay in one shot')
            W,P,view=d.at(f)
            points=[];desired=[];weights=[]
            for anchor in row[1:]:
                name=anchor[0];descriptor=spec['subjects'][name]
                pt=d.locate(W,P,descriptor)
                points.append(pt);desired.append(anchor[1:3]);weights.append(anchor[3] if len(anchor)==4 else 1.)
            delta=fit_lens(view,points,desired,d.aspect,spec.get('dolly',.15),spec.get('strength',1),weights)
            corrections.append([f,*delta/lens(f)[4]])
            states.append((f,points,desired,view))
        d.corrections[i]=Curve(corrections,3,d.end)
        from direction import screen
        for f,points,desired,base in states:
            adjusted=d.at(f)[2]
            errors=[]
            for v in (base,adjusted):
                xy=screen(v,points,d.aspect)[:,:2]
                errors.append(np.abs(xy-desired).mean(axis=0).round(5).tolist())
            d.match.append(dict(shot=shot['name'],frame=f,initial=errors[0],adjusted=errors[1]))

def correct(view,track,span,f):
    m,angle=view
    m[:3,3]+=m[:3,:3]@(track(f)*span)
    return m,angle
