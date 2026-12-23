"""Measure recurring poses in one steady panel of a local reference, without retiming it."""
import argparse
import json
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from timing import probe

def recurrence(rgb,ts,minimum=4,maximum=120):
    """Return a supported period, or fail instead of turning stills into a walk cycle."""
    ts=np.asarray(ts,float)
    if (len(rgb)!=len(ts) or len(ts)<6 or not np.isfinite(ts).all()
        or not np.all(np.diff(ts)>0) or not 2<=minimum<=maximum):
        raise ValueError('Need one timestamp per frame and a valid search interval')
    cap=min(len(ts)//2,maximum)
    if cap<minimum:raise ValueError('Select at least two whole cycles')
    # Low-pass to ignore encoder grain, then retain only areas that actually move.
    z=np.array([np.asarray(Image.fromarray(img).resize((64,40),Image.Resampling.BOX)) for img in rgb],dtype=np.float32)
    z=z.reshape(len(z),-1)
    keep=np.std(z,axis=0)>6
    if keep.mean()<.009:raise ValueError('No readable motion. Crop closer or choose a different interval.')
    z=z[:,keep]
    def score(d):
        errors=np.abs(z[d:]-z[:-d]).mean(axis=1)
        return float(.68*errors.mean()+.32*np.quantile(errors,.8))
    scores={d:score(d) for d in range(1,min(len(ts)-1,cap+1)+1)}
    baseline=np.median(list(scores.values()))
    if baseline<2:raise ValueError('Too little change across candidate periods')
    dips=[i for i in range(minimum,cap+1) if scores[i]<scores[i-1] and scores[i]<=scores[i+1]]
    if not dips or min(scores[i] for i in dips)>baseline*.55:
        raise ValueError('No stable repetition. Exclude cuts or camera drift, or mark beats manually.')
    best=min(scores[i] for i in dips)
    # A near-perfect second or third repeat is also a good match. Prefer the earliest
    # convincing trough. Inspect both feet to distinguish a step from a full cycle.
    lag=min(i for i in dips if scores[i]<=min(baseline*.55,best+max(.75,baseline*.045)))
    deltas=ts[lag:]-ts[:-lag]
    duration=float(np.median(deltas))
    repeats=len(ts)//lag
    return dict(periodFrames=int(lag),periodSeconds=duration,wholeCycles=repeats,
                periodRange=[float(min(deltas)),float(max(deltas))],
                variableTiming=bool(np.ptp(deltas)>max(.001,np.median(np.diff(ts))*.5)),
                relativeError=float(scores[lag]/baseline),
                candidates=[dict(frames=i,relativeError=float(scores[i]/baseline))
                            for i in sorted(dips,key=scores.get)[:8]],
                note='Visual recurrence in the selected crop. Check which foot leads and inspect occluded passes.')

def phases(data,period):
    n=len(data)//period
    return np.median(data[:n*period].reshape(n,period,*data.shape[1:]),axis=0).astype(np.float32)

def accents(data,period):
    """Mark transient detail. A busy frame is a review cue, not proof of a drawn effect."""
    z=phases(data,period).mean(axis=3)
    detail=sum(np.abs(np.diff(z,axis=d)).mean(axis=(1,2)) for d in (1,2))
    residual=np.abs(z-(np.roll(z,-1,axis=0)+np.roll(z,1,axis=0))*.5).mean((1,2))
    return np.flatnonzero((detail>1.30*np.median(detail)) &
                          (residual>1.35*np.median(residual))).tolist()

def align(a,b):
    """Estimate the phase of a slow replay even if it begins on a different foot."""
    def features(ims):
        return np.array([np.asarray(Image.fromarray(x.astype(np.uint8)).resize((48,32),Image.Resampling.BOX))
                         for x in ims],dtype=np.float32).reshape(len(ims),-1)
    x,y=features(a),features(b)
    fractions=np.arange(len(a))*len(b)/len(a)
    # Compare all circular offsets, never permute individual frames to improve the score.
    err=np.stack([np.abs(z-y).mean(axis=1) for z in x])
    ids=np.floor(fractions+.5).astype(int)
    losses=[np.mean(err[np.arange(len(x)),(ids+shift)%len(y)]) for shift in range(len(y))]
    offset=int(np.argmin(losses))
    return dict(replayPhaseOffset=offset,estimatedReplayPhases=((ids+offset)%len(y)).tolist(),
                relativePhaseError=float(losses[offset]/max(np.median(losses),.001)))

def frames(video,stream,start,stop,crop):
    x,y,w,h=crop or (0,0,stream['width'],stream['height'])
    if min(x,y)<0 or min(w,h)<8 or x+w>stream['width'] or y+h>stream['height']:
        raise ValueError('Crop is x y width height in source pixels')
    if start<0 or not 6<=stop-start<=1800:raise ValueError('Select 6 to 1800 frames of one take')
    s=240/max(w,h)
    W,H=max(2,round(w*s)),max(2,round(h*s))
    # No fps filter. trim counts source frames including duplicates at a slow-motion hold.
    vf=f'trim=start_frame={start}:end_frame={stop},crop={w}:{h}:{x}:{y}:exact=1,scale={W}:{H}:flags=area'
    raw=subprocess.check_output(['ffmpeg','-v','error','-noautorotate','-i',str(video),
        '-map','0:v:0','-an','-vf',vf,'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','-'])
    if len(raw)!=(stop-start)*W*H*3:raise ValueError('Frame count differs from source timestamps')
    return np.frombuffer(raw,np.uint8).reshape(stop-start,H,W,3)

def study(video,out,interval,crop=None,period=(4,120),clock=None):
    ts,stream=clock or probe(video)
    a,b=interval
    if b>len(ts):raise ValueError('Range exceeds source')
    data=frames(video,stream,a,b,crop)
    doc=recurrence(data,ts[a:b],*period)
    lag=doc['periodFrames']
    doc['inspectPhases']=accents(data,lag)
    doc['review']='Inspect transient detail for smears, crossings or cuts. Confirm the underlying motion manually.'
    doc.update(range=[a,b],crop=crop,cycleStarts=list(range(a,b-lag+1,lag)),
               frameTimes=ts[a:b].tolist(),phaseFrames={str(i):list(range(i+a,b,lag)) for i in range(lag)})
    out.mkdir(parents=True,exist_ok=True)
    # Pair matching phases vertically. Page long cycles instead of shrinking them.
    h,w=data.shape[1:3]
    cols=min(lag,6)
    for page in range(0,lag,18):
        n=min(18,lag-page)
        canvas=Image.new('RGB',(cols*(w+5),((n+cols-1)//cols)*(h+24)*2),'#111322')
        pen=ImageDraw.Draw(canvas)
        for index in range(n):
            for cycle in range(2):
                i=page+index+cycle*lag
                x=index%cols*(w+5);y=(2*(index//cols)+cycle)*(h+24)
                pen.text((x+2,y+4),f'{a+i}  {ts[a+i]:.4f}s',fill='#ff8098' if i%lag in doc['inspectPhases'] else '#80dcec' if not cycle else '#fabe78')
                canvas.paste(Image.fromarray(data[i]),(x,y+20))
        canvas.save(out/f'Phases-{page//18+1:02d}.jpg',quality=94)
    (out/'Period.json').write_text(json.dumps(doc,indent=2,allow_nan=False),encoding='utf8')
    return doc,phases(data,lag)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--frames',type=int,nargs=2,required=True,help='inclusive start, exclusive end')
    p.add_argument('--crop',type=int,nargs=4,metavar=('X','Y','WIDTH','HEIGHT'))
    p.add_argument('--period',type=int,nargs=2,default=[4,120])
    p.add_argument('--slow',type=int,nargs=2,help='optional slow replay interval in the same panel')
    a=p.parse_args()
    if not a.video.is_file():p.error('Choose a local reference file')
    clock=probe(a.video)
    normal,base=study(a.video,a.out,a.frames,a.crop,a.period,clock)
    print('Cycle',normal['periodFrames'],'frames',normal['periodSeconds'],'seconds')
    if a.slow:
        slow,replay=study(a.video,a.out/'Replay',a.slow,a.crop,a.period,clock)
        matching=dict(**align(base,replay),normalFrames=normal['periodFrames'],replayFrames=slow['periodFrames'],
                    replayDurationFactor=slow['periodSeconds']/normal['periodSeconds'],
                    note='Compare the same lead on both sheets before applying this factor.')
        (a.out/'Replay.json').write_text(json.dumps(matching,indent=2),encoding='utf8')
        print(matching)
