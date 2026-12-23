"""Original sound design and stereo mix, 48 kHz. Use the presentation clock, not raw animation time."""
from pathlib import Path
import numpy as np,subprocess,sys,wave,imageio_ffmpeg
from scipy.signal import butter,sosfilt
root=Path(sys.argv[1]);sr=48000
dest=np.zeros((sr*11,2));rng=np.random.default_rng(306)
def clock(length):return np.arange(round(length*sr))/sr
def pan(a,start=0,x=0):
 i=int(sr*start);a=a[:len(dest)-i];dest[i:i+len(a)]+=a[:,None]*np.sqrt([1-x,1+x])
def noise(t,lo,hi):
 a=sosfilt(butter(3,[lo,hi],fs=sr,btype='bandpass',output='sos'),rng.normal(size=len(t)))
 return a/np.std(a)
def sin(f,t):return np.sin(2*np.pi*f*t)
t=clock(11)
for x in [-.67,.67]:
 pan(.023*noise(t,100,680)+.005*noise(t,1200,6000),0,x)
 for j,f in enumerate([36.708,55,73.416,109.99,146.83,174.61,220,329.63]):
  pan(sin(f+x*.41,t)*(.044-.003*j)*(.5+.5*sin(.14+j*.06,t))*(1+.4*sin(.6,t)),0,x)
for j,(at,f) in enumerate(zip([.06,.67,1.29,2.14,3.52,4.76,5.65,6.72,7.94,8.98,9.6],[587,880,523,294,440,587,523,880,146.83,440,587])):
 t=clock(2.4)
 pan(.094*(sin(f,t)+.37*sin(f*2.01,t)+.14*sin(f*4.14,t))*np.exp(-t*2.8)*np.minimum(1,t*600),at,.35*(-1)**j)
for i,at in enumerate([1.29,2.14,2.8,3.52,4.76,5.65,6.72,7.94]):
 t=clock(.59);v=(t/.59);x=(-1)**i*.6
 pan((noise(t,160,1090)*.071+noise(t,1300,5100)*.035+sin(146+256*v,t)*.06)*np.sin(v*np.pi)**2,at-.39,x)
 if i==2:continue
 t=clock(2.6);m=.58 if not i else 1.28 if i in [6,7] else 1
 low=np.sin(2*np.pi*(t*(41+i%3*6)+3.5*(1-np.exp(-35*t))))
 s=(low*.59*np.exp(-5*t)+.25*noise(t,72,320)*np.exp(-9*t)+.21*noise(t,760,6600)*np.exp(-27*t)+.056*noise(t,420,2000)*np.exp(-3*t))*m
 pan(s*np.minimum(t*2000,1),at)
 for j in range(9):
  t=clock(.59);pan(.043*sin(rng.uniform(900,3600),t)*np.exp(-t*13),at+rng.uniform(.005,.18),rng.uniform(-.85,.85))
for lag,g in [(.097,.18),(.189,.11),(.298,.08),(.458,.07)]:
 n=int(lag*sr);dest[n:]+=dest[:-n,::-1]*g
dest=np.tanh(dest*1.58)*.71*np.minimum(1,clock(11)[:,None]*4)*np.clip((11-clock(11)[:,None])*1.4,0,1)
with wave.open(str(root/'Soundtrack.wav'),'wb') as f:
 f.setparams((2,2,sr,0,'NONE','none'));f.writeframes((dest*32767).astype('<i2').tobytes())
subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-y','-i',str(root/'Tempest.mp4'),'-i',str(root/'Soundtrack.wav'),'-c:v','copy','-c:a','aac','-b:a','224k','-movflags','+faststart',str(root/'Tempest - Eclipse.mp4')],check=True)
