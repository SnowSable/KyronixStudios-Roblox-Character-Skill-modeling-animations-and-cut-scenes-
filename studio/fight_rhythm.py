"""Read image cadence separately from actor travel and contact spacing. Input times in seconds."""
import argparse, json, subprocess, math
from pathlib import Path
import numpy as np

def numbers(values):
    if not len(values):return {}
    low,mid,high,peak=np.percentile(values,[10,50,90,100])
    return dict(p10=round(float(low),4),median=round(float(mid),4),p90=round(float(high),4),peak=round(float(peak),4))

def rhythm(seconds,hits,shots):
    if not math.isfinite(seconds) or seconds<=0:raise ValueError('Use a positive duration')
    if not shots or shots[0]!=0:raise ValueError('Include opening shot')
    if any(not 0<=v<seconds for v in shots) or any(not 0<=v<=seconds for v in hits):raise ValueError('Time outside take')
    if any(np.any(np.diff(s)<0) for s in (hits,shots)):raise ValueError('Sort times before comparison')
    # Multiple simultaneous contacts count as one beat.
    beats=np.unique(hits);gaps=np.diff(beats)
    longest=max(np.diff(np.r_[0,beats,seconds]))
    return dict(seconds=seconds,firstContact=float(beats[0]) if len(beats) else None,contactBeats=len(beats),
        gapSeconds=numbers(gaps),longestWithoutContact=round(float(longest),4),
        peakBeatsInOneSecond=max((int(np.sum((beats>=b)&(beats<b+1-1e-8))) for b in beats),default=0),
        shots=len(shots),shotSeconds=numbers(np.diff([*shots,seconds])))

def performance(folder):
    from take import load
    d=load(folder)
    info=rhythm(d.end/d.rate,sorted(c['frame']/d.rate for c in d.doc['contacts']),[s[0]['start']/d.rate for s in d.shots])
    info['cameraSpan']=numbers([float(c(f)[4]) for f in np.arange(0,d.end,.5) for _,c,_ in [d.shots[d.shot(f)]]])
    info['actors']={}
    for label,actor in d.cast.items():
        times=np.linspace(0,d.end/d.rate,round(60*d.end/d.rate)+1)
        pos=np.array([actor.sample(t)['HumanoidRootPart'][:3,3] for t in times])
        dist=np.linalg.norm(np.diff(pos,axis=0),axis=1)
        info['actors'][label]=dict(studsPerSecond=numbers(dist/np.diff(times)),travelStuds=round(float(sum(dist)),3))
    return info

def video(path,crop=None):
    # Fixed output rate for comparison. No interpolation or automatic camera-motion attribution.
    args=['ffmpeg','-nostdin','-v','error','-i',str(path),'-vf']
    filters=['fps=60','scale=160:90:flags=area','format=gray']
    if crop:
        if len(crop)!=4 or min(crop[:2])<1 or min(crop[2:])<0:raise ValueError('Crop requires width height x y')
        filters.insert(0,'crop='+':'.join(map(str,crop)))
    raw=subprocess.check_output(args+[','.join(filters),'-an','-f','rawvideo','-'])
    y=np.frombuffer(raw,'u1').reshape(-1,90,160)
    if len(y)<2:raise ValueError('Need two frames')
    change=np.abs(np.diff(y.astype('i2'),axis=0))
    area=(change>=20).mean(axis=(1,2))
    quiet=(area<.002)&(change.mean(axis=(1,2))<.55)
    edges=np.flatnonzero(np.diff(np.r_[0,quiet.astype(int),0]))
    holds=[[round(a/60,3),round(b/60,3)] for a,b in edges.reshape(-1,2) if b-a>=9]
    return dict(sampledFrames=len(y),crop=crop,changeFraction=numbers(area),holds=holds,
        peakChanges=[round((int(k)+1)/60,3) for k in np.argsort(-area)[:12]],
        interpretation='Screen change includes cuts, background, effects and camera motion. Review top events and holds by eye.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('--crop',type=int,nargs=4)
    a=p.parse_args()
    print(json.dumps(performance(a.source) if a.source.is_dir() else video(a.source,a.crop),indent=1))

