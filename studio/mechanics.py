"""Time-based review of a solved take. Measurements are review leads, not verdicts."""
import numpy as np
from scipy.spatial.transform import Rotation
from posing import landmark

TIERS=('basic','standard','advanced','elite','cinematic')

def plan(tier):
    i=TIERS.index(tier)
    return dict(tier=tier,fps=(30,60,60,120,120)[i],
                angles=[[0],[0,90],[0,90,180],[0,90,180,-40],[0,90,180,-40,135]][i],
                speeds=[[1],[1,.5],[1,.5],[1,.5,.25],[1,.5,.25]][i],
                passes=['silhouette and contacts','spacing and root travel','support and grip',
                        'reference comparison and correction','cut continuity and full-speed playback'][:i+1])

def inspect(frames,h,sole,spec,tier='standard'):
    out=plan(tier)
    ts=np.asarray([f[0] for f in frames])
    dt=np.diff(ts)
    if not len(dt) or np.any(dt<=0): raise ValueError('Missing motion interval')
    path=np.asarray([f[2] for f in frames])
    worlds={n:np.asarray([f[1][n] for f in frames]) for n in [*h,'HumanoidRootPart']}
    root=next(iter(h))
    def pos(n,p):return worlds[n][:,:3,:3]@p+worlds[n][:,:3,3]+path
    hip=pos(root,np.asarray(h[root][1]))
    v=np.diff(hip,axis=0)/dt[:,None]
    out['verticalRange']=float(np.ptp(hip[:,1]))
    out['notes']=notes=[]
    peak={};curves=[]
    for n,(par,p) in h.items():
        R=worlds[par][:,:3,:3].transpose(0,2,1)@worlds[n][:,:3,:3]
        speed=np.degrees(Rotation.from_matrix(R[:-1].transpose(0,2,1)@R[1:]).magnitude())/dt
        curves.append(speed)
        if max(speed)>15:
            peak[n]=round(float(ts[1+speed.argmax()]),5)
    out['jointPeaks']=peak
    if len(peak)>=5 and np.ptp(list(peak.values()))<.035:
        notes.append('Peaks coincide. Check whether gaze, torso and hands should finish in sequence.')
    quiet=(np.max(curves,axis=0)<3)&(np.linalg.norm(v,axis=1)<.04)
    changes=np.flatnonzero(np.diff(np.r_[False,quiet,False]))
    out['still']=[[float(ts[i]),float(ts[j])] for i,j in changes.reshape(-1,2) if ts[j]-ts[i]>.14]
    if out['still'] and not spec.get('holds'):notes.append('Inspect still windows for a deliberate hold or lost follow-through.')
    if len(v)>1:
        dv=np.linalg.norm(np.diff(v,axis=0),axis=1)
        out['speedBreak']=dict(seconds=float(ts[1+dv.argmax()]),delta=float(dv.max()))
        if dv.max()>6:notes.append('Check abrupt hip velocity change against impact, takeoff or plant.')
    out['soles']={}
    travel=path[-1,[0,2]]-path[0,[0,2]]
    distance=np.linalg.norm(travel)
    for n,pts in sole.items():
        pts=np.asarray(pts)
        R=worlds[n][:,:3,:3]
        origin=pos(n,np.zeros(3))
        floor=(R[:,1]@pts.T).min(axis=1)+origin[:,1]
        # Follow the same lowest material point over each interval, even as the boot rolls.
        contact=pts[(R[:-1,1]@pts.T).argmin(axis=1)]
        move=np.diff(origin,axis=0)+np.einsum('tij,tj->ti',np.diff(R,axis=0),contact)
        planted=np.maximum(abs(floor[1:]),abs(floor[:-1]))<.03
        slip=np.linalg.norm(move[:,[0,2]],axis=1)*planted
        lateral=0.
        if distance>.5:
            lateral=float(np.ptp((pos(n,landmark(pts,'center'))-hip)[:,[0,2]]@[-travel[1],travel[0]])/distance)
        out['soles'][n]=dict(contactSeconds=float(dt[planted].sum()),drift=float(slip.sum()),
            fastestSlip=float(max(slip/dt)),inspectAt=float(ts[(slip/dt).argmax()]),
            edgeDegrees=float(np.degrees(np.arcsin(np.clip(abs(R[:,1,0])[abs(floor)<.03].max(initial=0),0,1)))),
            acrossTravel=lateral)
        if slip.sum()>.25 and not spec.get('slide'):notes.append(n+' inspect contact slip or intentional pivot.')
        if lateral>.85 and abs(travel[1])>2*abs(travel[0]):notes.append(n+' inspect lateral swing against the travel direction.')
    return out
