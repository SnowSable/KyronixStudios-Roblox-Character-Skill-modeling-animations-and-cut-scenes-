"""Local source-frame ledger. Scores are image evidence, never joint angles or solved camera motion."""
import argparse, csv, json, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

def probe(video):
    args=['ffprobe','-v','error','-select_streams','v:0','-show_frames','-show_streams',
          '-show_entries','stream=width,height,avg_frame_rate:frame=best_effort_timestamp_time','-of','json',str(video)]
    data=json.loads(subprocess.check_output(args))
    ts=np.array([float(f['best_effort_timestamp_time']) for f in data['frames']])
    if len(ts)<2 or min(np.diff(ts))<=0:raise ValueError('Need ordered presentation times')
    return ts-ts[0],data['streams'][0]

def boundary(rgb):
    """Only for a level, bright flat stage below a dark backdrop. Ignore occluded columns."""
    h,w=rgb.shape[:2]
    bright=(rgb[:,:,0]>159)&(rgb[:,:,1]>150)&(rgb[:,:,2]>160)
    edge=(~bright[::-1]).argmax(0)
    good=(edge>=8)&(edge<h-5)
    x=np.arange(w)-(w-1)/2
    y=h-edge
    bad=(None,None,0.)
    if good.sum()<w*.23:return bad
    cand=np.flatnonzero(good)
    left,right=np.meshgrid(cand[::max(1,len(cand)//26)],cand[::max(1,len(cand)//26)])
    far=right-left>w*.34
    if not np.any(far):return bad
    left,right=left[far],right[far]
    slopes=(y[right]-y[left])/(right-left)
    error=abs((slopes[:,None]*(x-x[left,None])+y[left,None])-y)
    good=good&(error[((error<2*h/180)&good).sum(1).argmax()]<3*h/180)
    for threshold in (3,2):
        if good.sum()<w*.23 or np.ptp(x[good])<w*.51:return bad
        a,b=np.polyfit(x[good],y[good],1)
        good=(edge>=8)&(edge<h-5)&(np.abs(y-a*x-b)<threshold*h/180)
    if good.sum()<w*.23 or np.ptp(x[good])<w*.51:return bad
    return round(float(b/h),4),round(float(-np.degrees(np.arctan(a))),2),round(float(good.mean()),3)

def run(video,out,stage=False):
    out.mkdir(exist_ok=True,parents=True)
    ts,stream=probe(video)
    w=384
    h=int(round(w*stream['height']/stream['width']/2))*2
    proc=subprocess.Popen(['ffmpeg','-v','error','-i',str(video),'-map','0:v:0','-vf',f'scale={w}:{h}',
                           '-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    events=[]
    try:
        prev=None
        for i,t in enumerate(ts):
            block=proc.stdout.read(w*h*3)
            if len(block)!=w*h*3:raise ValueError('Decoded frame count disagrees with timestamps')
            a=np.frombuffer(block,np.uint8).reshape(h,w,3).astype(np.float32)
            delta=np.abs(a-prev).mean(2) if prev is not None else np.zeros((h,w))
            row={'frame':i,'seconds':round(float(t),7),'delta':round(float(delta.mean()),3),
                 'changed':round(float((delta>28).mean()),4),'luma':round(float(a.mean()),2)}
            if stage:row.update(zip(('horizon','roll','inliers'),boundary(a)))
            events.append(row)
            prev=a
        if proc.stdout.read(1) or proc.wait():raise ValueError('Unexpected frame or decoder failure')
    finally:
        proc.stdout.close()
        if proc.poll() is None:proc.kill();proc.wait()
    with (out/'Frames.csv').open('w',newline='',encoding='utf8') as f:
        cw=csv.DictWriter(f,fieldnames=events[0]);cw.writeheader();cw.writerows(events)
    # Group transients into inspection windows, retaining original frame ids and times.
    scores=np.array([r['delta'] for r in events])
    chosen=[]
    for i in np.argsort(-scores):
        if scores[i]<max(2,np.percentile(scores,80)):break
        if all(abs(ts[i]-ts[j])>.18 for j in chosen):chosen.append(int(i))
    sheet={'stream':stream,'frames':len(ts),'last':ts[-1],
           'review':[{'frame':i,'time':ts[i],'range':[max(0,i-3),min(len(ts)-1,i+4)]} for i in sorted(chosen)]}
    (out/'ReviewWindows.json').write_text(json.dumps(sheet,indent=2),encoding='utf8')
    return events

def sheets(video,folder,ranges,step=1,width=320,cols=4,rows=5):
    """Storyboard source frames by presentation index. Preserve variable frame timestamps."""
    ts,stream=probe(video)
    if min(step,width,cols,rows)<1:raise ValueError('Invalid grid')
    indices=sorted(set(i for a,b in ranges for i in range(a,b+1,step)))
    if not indices or indices[0]<0 or indices[-1]>=len(ts):raise ValueError('Frame window outside source')
    folder.mkdir(exist_ok=True,parents=True)
    h=round(width*stream['height']/stream['width'])
    p=subprocess.Popen(['ffmpeg','-v','error','-i',str(video),'-map','0:v:0','-vf',f'scale={width}:{h}',
                        '-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
    count=0
    try:
        for i,t in enumerate(ts):
            raw=p.stdout.read(width*h*3)
            if len(raw)!=width*h*3:raise ValueError('Source ended early')
            if i!=indices[count]:continue
            idx=count%(cols*rows)
            if idx==0:
                grid=Image.new('RGB',((width+2)*cols,(h+16)*rows),'#202333')
                pen=ImageDraw.Draw(grid)
            x,y=idx%cols*(width+2),idx//cols*(h+16)
            grid.paste(Image.frombytes('RGB',(width,h),raw),(x,y))
            pen.text((x+3,y+h),f'{i:04d}    {t:.4f} s',fill='#ffffff')
            count+=1
            if not count%(cols*rows) or count==len(indices):grid.save(folder/f'Board{(count-1)//(cols*rows):03}.jpg',quality=93)
            if count==len(indices):break
    finally:
        if p.poll() is None:p.kill()
        p.stdout.close();p.wait()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('video',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--stage',action='store_true',help='Estimate horizon of a bright floor against dark sky')
    p.add_argument('--frames',type=int,nargs=2,action='append')
    p.add_argument('--every',type=int,default=1);p.add_argument('--width',type=int,default=320)
    a=p.parse_args()
    print(len(run(a.video,a.out,a.stage)),'source frames')
    if a.frames:sheets(a.video,a.out,a.frames,a.every,a.width)
