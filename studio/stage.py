"""Real-time review of a compiled take, with optional subframe exposure and a locked witness view."""
import argparse,io,math,json,subprocess,sys,time
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import moderngl as gl
from take import load,cast_files
from direction import projection,apply
from flow import smooth,Curve
from parts_export import collect,block,swatch
from props import weapon
import stage_shader as code

def write(uni,m):uni.write(np.asarray(m.T,dtype='f4').tobytes())

class Stage:
    def __init__(self,folder,actors,width=1280,aa=1,checks=True):
        self.d=load(folder)
        self.ctx=c=gl.create_standalone_context()
        self.dim=(width,round(width/self.d.aspect))
        self.aa=aa
        self.exposure=Curve(self.d.doc.get('exposure',[[0,1.]]),1,self.d.end)
        if any(not 0<=v<=2 for _,v in self.d.doc.get('exposure',[])):raise ValueError('Exposure multiplier must be between 0 and 2')
        size=tuple(aa*n for n in self.dim)
        self.white=c.texture((1,1),4,b'\xff'*4)
        self.duel=self.d.doc.get('treatment',{}).get('duel',False)
        import arena
        bg,fx,shade=arena.setup(code,self.d.doc.get("treatment",{}).get("overdrive")) if self.duel else (code.SKY,code.POST,code.FRAG)
        self.sky=c.program(vertex_shader=code.QUAD,fragment_shader=bg)
        self.mesh=c.program(vertex_shader=code.VERT,fragment_shader=shade)
        self.add=c.program(vertex_shader=code.QUAD,fragment_shader=code.ACCUM)
        self.post=c.program(vertex_shader=code.QUAD,fragment_shader=fx)
        self.background=c.vertex_array(self.sky,[])
        self.accumulate=c.vertex_array(self.add,[])
        self.final=c.vertex_array(self.post,[])
        self.col=c.texture(size,4,dtype='f2')
        self.acc=c.texture(size,4,dtype='f2')
        self.canvas=c.framebuffer([self.col],c.depth_renderbuffer(size))
        self.sum=c.framebuffer([self.acc])
        self.screen=c.framebuffer([c.texture(self.dim,4)])
        for tex in [self.col,self.acc]:tex.repeat_x=False;tex.repeat_y=False
        self.batches={};self.tris=0
        face_spec=self.d.doc.get('treatment',{}).get('face',{})
        self.strain=Curve(face_spec.get('strain',[[0,0]]),1,self.d.end)
        self.mesh['mouth'].value=tuple(face_spec.get('mouth',[.5,.75,.16,.08]))
        self.mesh['facePivot'].value=(0.,0.,0.,1.)
        for name,a in self.d.cast.items():
            doc,buf,links,groups,export=collect(actors[name])
            if checks:
                for n,v in links.items():
                    if not np.allclose(a.links[n]['bind'],v['bind']):raise ValueError('Fitted actor differs from take')
            textures={}
            for (bone,ink,mi),data in groups.items():
                material=doc['materials'][mi]
                tex=self.white
                pbr=material['pbrMetallicRoughness']
                if 'baseColorTexture' in pbr:
                    k=pbr['baseColorTexture']['index']
                    if k not in textures:
                        im=doc['images'][doc['textures'][k]['source']]
                        pixels=Image.open(io.BytesIO(block(doc,buf,im['bufferView']))).convert('RGBA')
                        gpu=c.texture(pixels.size,4,pixels.tobytes())
                        gpu.build_mipmaps()
                        gpu.anisotropy=4
                        textures[k]=gpu
                    tex=textures[k]
                tint=np.array(swatch(material))/255
                face=bone=='Head' and name==face_spec.get('actor') and material['name'] in face_spec.get('materials',[])
                if face:
                    link=a.links[bone]
                    self.mesh['facePivot'].value=(*face_spec.get('center',link['center']),face_spec.get('scale',link['size'][1]/1.2))
                for v,n,uv,idx in data:
                    self.batch((name,bone),v,n,uv,idx,np.tile(tint,(len(v),1)),tex,(float(ink),0,float(face),float(face and material['name']==face_spec.get('lipMaterial'))),ink or not material.get('doubleSided'))
        for name,prop in self.d.doc.get('props',{}).items():
            v,f,t,p=weapon(prop['style'])
            pts=v[f];n=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
            n/=np.maximum(1e-10,np.linalg.norm(n,axis=1,keepdims=True))
            self.batch((None,name),pts.reshape(-1,3),np.repeat(n,3,axis=0),np.zeros((f.size,2)),np.arange(f.size),np.repeat(p[t],3,axis=0),self.white,(0,1,0,0),False)

    def batch(self,k,v,n,uv,idx,col,tex,props,cull):
        ctx=self.ctx
        buf=ctx.buffer(np.ascontiguousarray(np.hstack([v,n,uv,col]),'f4').tobytes())
        faces=ctx.buffer(np.asarray(idx,'u4').tobytes())
        vao=ctx.vertex_array(self.mesh,[(buf,'3f 3f 2f 3f','pos','norm','tc','color')],faces)
        self.batches.setdefault(k,[]).append((vao,tex,props,cull))
        self.tris+=idx.size//3

    def scene(self,f,locked,shot,plain):
        ctx=self.ctx
        world,props,view=self.d.at(f,locked,shot)
        vp=projection(view,self.d.aspect)
        eye=tuple(view[0][:3,3])
        cue={} if plain else self.d.doc.get('treatment',{})
        def interval(key):
            a,b=cue.get(key,(-2,-1));return (f-a)/(b-a) if a<=f<b else -1
        def active(key):return float(interval(key)>=0)
        white=active('light');dark=active('tell')
        finale=active('silhouette')+float(interval('wipe')>.54)
        wipe=interval('wipe')
        flash=0 if wipe<0 else min(1, .57+wipe*6, (1-wipe)*3.4+.28)
        if white:flash=max(flash,.43*math.exp(-interval('light')*32))
        if active('silhouette'):flash=max(flash,.34*(1-smooth(interval('silhouette')*8)))
        ctx.enable_only(0)
        self.canvas.use();self.canvas.clear(0,0,0,0,depth=1)
        sky=self.sky
        write(sky['inv'],np.linalg.inv(vp))
        sky['eye'].value=eye
        sky['clock'].value=f;sky['aspect'].value=self.d.aspect
        sky['slash'].value=(.725-.14*math.sin(4.8*interval('burst')-1.1),.492+.105*math.cos(interval('burst')*4.))
        sky['cue'].value=(smooth(interval('streaks')*2),active('burst'),white,finale-dark)
        feet=[]
        for name,act in self.d.cast.items():
            for n,link in act.links.items():
                if 'sole' not in link and 'handHull' not in link:continue
                M=world[name][n]
                hand='sole' not in link
                points=np.asarray(link['handHull' if hand else 'sole'])
                if not points.size:continue
                h=points@M[1,:3]+M[1,3]
                low=h.min()
                if low>(.86 if hand else 13):continue
                # The origin of a shoe can be high off the ground on a toe pivot.
                weights=np.exp((low-h)*(8.+34.*math.exp(-10.*max(0.,low))))
                touch=apply(M,weights@points/weights.sum())
                touch[1]=low+(.045 if hand else 0.)
                feet.append(tuple(touch))
        feet.sort(key=lambda v:v[1])
        sky['count'].value=min(len(feet),10)
        sky['feet'].value=(feet+[(0.,0.,0.)]*10)[:10]
        self.background.render(vertices=3)
        ctx.enable_only(gl.DEPTH_TEST)
        mesh=self.mesh;write(mesh['vp'],vp)
        mesh['eye'].value=eye;mesh['white'].value=white
        mesh['strain'].value=0 if plain else float(self.strain(f)[0])
        mesh['reveal'].value=dark*smooth(interval('tell')*8+.15)
        mesh['smile'].value=smooth(interval('tell')*3-.11)
        mesh['finale'].value=finale
        for (name,joint),batches in self.batches.items():
            m=props[joint] if name is None else world[name][joint]
            write(mesh['world'],m)
            for vao,tex,values,cull in batches:
                if cull:ctx.enable(gl.CULL_FACE)
                else:ctx.disable(gl.CULL_FACE)
                mesh['props'].value=values
                tex.use();vao.render()
        return flash,finale
    def render(self,f,locked=False,samples=1,shutter=.4,plain=False):
        ctx=self.ctx
        shot=self.d.shot(f)
        start=self.d.shots[shot][0]['start']
        end=self.d.shots[shot+1][0]['start'] if shot+1<len(self.d.shots) else self.d.end
        self.sum.use();self.sum.clear()
        if not locked and not plain:shutter*=float(self.exposure(f)[0])
        if shutter==0:samples=1
        weights=np.sin(np.pi*(np.arange(samples)+.5)/samples)**.7
        weights/=weights.sum()
        flash=finale=0
        for i in range(samples):
            self.add['weight'].value=float(weights[i])
            t=f+shutter*((i+.5)/samples-.5)
            x,y=self.scene(min(end-1e-6,max(start,t)) if not locked else max(0.,t),locked,shot,plain or locked)
            flash+=x*weights[i];finale+=y*weights[i]
            self.sum.use()
            ctx.enable_only(gl.BLEND);ctx.blend_func=(gl.ONE,gl.ONE)
            self.col.use()
            self.accumulate.render(vertices=3)
        self.screen.use();ctx.enable_only(0)
        self.acc.use()
        self.post['flash'].value=flash
        a,b=self.d.doc.get('treatment',{}).get('accent',[-2,-1])
        self.post['accent'].value=math.sin(math.pi*(f-a)/(b-a)) if not (locked or plain) and a<f<b else 0.
        self.post['strength'].value=1+finale*.66
        scale=1/720.
        self.post['pixel'].value=(scale/self.d.aspect,scale)
        if self.duel:
            import arena
            arena.cues(self,f,locked or plain)
        self.final.render(vertices=3)
        return self.screen.read(components=3,alignment=1)

def board(R,frames,out,locked=False,samples=1,plain=False,cols=5):
    w,h=R.dim
    grid=Image.new('RGB',((w+2)*cols,(h+16)*math.ceil(len(frames)/cols)),'#202333')
    pen=ImageDraw.Draw(grid)
    for i,f in enumerate(frames):
        b=R.render(f,locked,samples,plain=plain)
        x,y=i%cols*(w+2),i//cols*(h+16)
        grid.paste(Image.frombytes('RGB',R.dim,b).transpose(Image.Transpose.FLIP_TOP_BOTTOM),(x,y))
        pen.text((x+3,y+h),f'{f:g}    {f/R.d.rate:.3f} s',fill='white')
    grid.save(out,quality=96)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--actor',action='append',default=[])
    p.add_argument('--width',type=int,default=1280);p.add_argument('--aa',type=int,choices=[1,2,3],default=1)
    p.add_argument('--fps',type=int,default=60);p.add_argument('--samples',type=int,default=3)
    p.add_argument('--shutter',type=float,default=.4);p.add_argument('--board',nargs='+',type=float)
    p.add_argument('--cols',type=int,default=5);p.add_argument('--locked',action='store_true');p.add_argument('--plain',action='store_true')
    p.add_argument('--start',type=float,default=0);p.add_argument('--end',type=float)
    a=p.parse_args()
    if min(a.width,a.fps,a.samples,a.cols)<1 or a.shutter<0:p.error('Bad rendering options')
    R=Stage(a.folder,cast_files(a.actor),a.width,a.aa)
    print(R.tris,'triangles',R.ctx.info['GL_RENDERER'],flush=True)
    if a.board:
        return board(R,a.board,a.out,a.locked,a.samples,a.plain,a.cols)
    if any(x%2 for x in R.dim):p.error('Use even video dimensions')
    end=R.d.end if a.end is None else a.end
    if not 0<=a.start<end<=R.d.end:p.error('Range must be in source frames')
    cmd=['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','%dx%d'%R.dim,'-r',str(a.fps),'-i','-',
         '-vf','vflip,scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
         '-c:v','libx264','-crf','15','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(a.out)]
    writer=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    start=time.monotonic()
    try:
        for i in range(round((end-a.start)*a.fps/R.d.rate)):
            f=a.start+i*R.d.rate/a.fps
            writer.stdin.write(R.render(f,a.locked,a.samples,a.shutter,a.plain))
            if i%120==0:print(i,'frames in',round(time.monotonic()-start,2),'s',flush=True)
    finally:
        writer.stdin.close()
        if writer.wait():raise RuntimeError('Encoder failed')

if __name__=='__main__':main()
