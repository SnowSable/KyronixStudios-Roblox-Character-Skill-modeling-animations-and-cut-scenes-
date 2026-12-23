"""Extract 15 fps study sheets, detect cuts, sample dense numbered windows at selected contacts."""
from pathlib import Path
import sys,json,subprocess,argparse,shutil
from PIL import Image,ImageDraw
def extract(src,out):
 p=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,duration','-of','json',src],capture_output=True,check=True)
 (out/'stream.json').write_bytes(p.stdout)
def sheet(src,out,label,options,first=None):
 proc=subprocess.Popen(['ffmpeg','-loglevel','error','-i',src,*options,'-fps_mode','passthrough','-f','rawvideo','-pix_fmt','rgb24','-'],stdout=subprocess.PIPE)
 j=0
 try:
  while True:
   frame=proc.stdout.read(320*180*3)
   if not frame:break
   if j%20==0:board=Image.new('RGB',(1280,1000),'#111421');draw=ImageDraw.Draw(board)
   im=Image.frombytes('RGB',(320,180),frame);x=j%4*320;y=j%20//4*200
   board.paste(im,(x,y));draw.text((x+6,y+181),f'F{first+j}' if first is not None else f'{j/15:.3f}s' if label=='Survey' else f'{label} + {j} frames',fill='white')
   j+=1
   if j%20==0:board.save(out/f'{label}-{(j-1)//20:03}.jpg',quality=92)
  if j%20:board.save(out/f'{label}-{(j-1)//20:03}.jpg',quality=92)
  if proc.wait() or not j:raise ValueError('empty or invalid window')
 finally:
  if proc.poll() is None:proc.kill()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('out',type=Path);p.add_argument('--hits',nargs='*',type=float,default=[]);p.add_argument('--breakdown',action='store_true');p.add_argument('--crop',nargs=4,type=int,metavar=('W','H','X','Y'))
 p.add_argument('--frames',action='append',nargs=2,type=int,metavar=('FIRST','LAST'),default=[])
 a=p.parse_args()
 a.out.mkdir(parents=True,exist_ok=False);extract(a.video,a.out)
 vf='scale=320:180:force_original_aspect_ratio=decrease,pad=320:180:(ow-iw)/2:(oh-ih)/2'
 if a.crop:
  x,y,l,t=a.crop;stream=json.loads((a.out/'stream.json').read_bytes())['streams'][0]
  if min(x,y)<=0 or min(l,t)<0 or l+x>stream['width'] or t+y>stream['height']:p.error('Invalid panel')
  vf=f'crop={x}:{y}:{l}:{t}:exact=1,'+vf
 for i,j in a.frames:
  if i<0 or j<i:p.error('Expected inclusive source frame range')
  sheet(a.video,a.out,f'F{i}-{j}',['-vf',f'trim=start_frame={i}:end_frame={j+1},'+vf],i)
 sheet(a.video,a.out,'Survey',['-vf','fps=15,'+vf])
 for t in a.hits:
  lo=max(t-.125,0);sheet(a.video,a.out,f'From {lo:.3f}s',['-vf',f'trim=start={lo}:end={t+.125},'+vf])
 if a.breakdown:
  subprocess.run([sys.executable,Path(__file__).resolve().parents[1]/'scripts/ref/clip_breakdown.py','analyze',a.video,a.out/'Timing'],check=True)
