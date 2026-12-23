"""Fit R6 rotation centers to the visible shoulder caps and hips without moving or breaking a Motor6D."""
import numpy as np

TAGS={'RA':'Right Arm','LA':'Left Arm','RL':'Right Leg','LL':'Left Leg'}

def measure(links):
    """Estimate an internal shoulder joint from the fitted upper arm, or accept explicit points in bind space."""
    fitted={}
    for label,n in TAGS.items():
        q=links[n];p=np.asarray(q['bind'][:3],float);size=np.array(q['size'])
        center=np.asarray(q['center'],float)
        if label.endswith('A'):
            # The motor can be at the side of the chest, half an arm width from the local shaft.
            # Rotate near the middle of the cap. Do not add that lever to an outward accent.
            p[0]=p[0]*.16+center[0]*.84
            p[1]=center[1]+size[1]*.5-min(size[0]*.405,size[1]*.21)
            p[2]=p[2]*.2+center[2]*.8
        else:
            p[0]=.65*p[0]+.35*center[0]
        fitted[label]=p.tolist()
    return fitted

def pivots(spec,kind,h):
    fit=spec['flow'].get('sockets',{})
    if not fit:return {}
    if kind!='R6':raise ValueError('Anatomical socket compensation is R6 only')
    if fit=='auto':fit=spec.get('sockets',{})
    if fit=='fitted':
        if 'sockets' not in spec:raise ValueError('Use a measured bind or explicit R6 socket points')
        fit=spec['sockets']
    if not isinstance(fit,dict) or set(fit)-TAGS.keys():raise ValueError('Use a joint map or fitted sockets')
    result={}
    for tag,pos in fit.items():
        n=TAGS[tag];point=np.asarray(pos,float)
        side=abs(h[n][1][0]-h['Torso'][1][0])
        if point.shape!=(3,) or not np.isfinite(point).all() or np.linalg.norm(point-h[n][1])>max(.9*side,.1):
            raise ValueError('Check bind-space socket for '+tag)
        result[n]=point
    return result
