"""Spread a thumbnail pass into independent body controls. Retain contact frames across delays."""
import numpy as np
from flow import Curve

def block(rows,travel,*,rate,delays=None,pins=(),flex=None,offsets=None,air=None,support=None,markers=None,ground=True):
    """Columns: frame, torso xyz, neck xyz, then RA LA RL LL as angle/depth pairs."""
    values=np.array(rows,float)
    if values.ndim!=2 or values.shape[1]!=15 or len(values)<2 or values[0,0]!=0 or not np.isfinite(values).all() or np.any(np.diff(values[:,0])<=0):
        raise ValueError('Expected ordered 15-column pose rows from zero')
    stop=float(values[-1,0])
    locks=sorted({0.,stop,*pins,*(markers or {}).values()})
    if locks[0]!=0 or locks[-1]!=stop:raise ValueError('Pins outside action')
    delays=delays or {}
    if set(delays)-{'body','head','RA','LA','RL','LL'} or not 0<rate<=480:raise ValueError('Bad channel delay or rate')
    if set(offsets or {})-{'RA','LA','RL','LL'}:raise ValueError('Expected an R6 limb offset')
    def phase(tag,t):
        # A delay is in source frames. Bound it by adjacent pins so beats never swap order.
        if t in locks:return t
        i=np.searchsorted(locks,t);left,right=locks[i-1:i+1]
        lag=delays.get(tag,0)
        margin=(right-left)*.25
        return t+np.clip(lag,-margin,margin)*np.sin(np.pi*(t-left)/(right-left))**2
    channels={'travel':travel}
    for tag in ('body','head','RA','LA','RL','LL'):
        result=[]
        for row in values:
            t,x,y,z=row[:4]
            if tag=='body':v=[x,y,z]
            elif tag=='head':v=row[4:7]
            else:
                idx=7+2*('RA','LA','RL','LL').index(tag)
                angle,depth=row[idx:idx+2]
                v=[angle,depth,y,0.]
            result.append([round(float(phase(tag,t)),6),*map(float,v)])
        channels[tag]=result
    flow={'rate':rate,'end':stop,'channels':channels,'ground':ground,
          'support':support or [],'air':air or []}
    out={'flow':flow,'markers':{k:v/rate for k,v in (markers or {}).items()},'performance':True}
    if flex:
        import copy
        joint=copy.deepcopy(flow)
        for tag,rows in flex.items():
            if tag not in ('RA','LA','RL','LL'):raise ValueError('Invalid articulated chain')
            # Elbow and knee keys can fall between body thumbnails. Keep them in
            # playback frames so a bend does not vanish during an arm delay.
            bend=Curve(rows,1,stop)
            original=joint['channels'][tag]
            base=Curve(original,4,stop)
            times=sorted({row[0] for row in original}|set(bend.t))
            joint['channels'][tag]=[[float(t),*map(float,base(t)[:3]),float(bend(t)[0])] for t in times]
        out['rigs']={'R15':{'flow':joint}}
    if offsets:channels.update({k+'Offset':v for k,v in offsets.items()})
    return out
