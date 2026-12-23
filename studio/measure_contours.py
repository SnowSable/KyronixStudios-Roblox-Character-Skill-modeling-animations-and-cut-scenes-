"""Read silhouette measurements only. No reference pixels are used as paint."""
import argparse,json
from pathlib import Path
from PIL import Image
import numpy as np
from scipy.ndimage import binary_closing,binary_fill_holes
def collect(image,view):
    cx,cy=view['center']
    radius=int(view['radius'])
    # Registration relative to the unaffected head, independent of the hair width.
    x0,y0,x1,y1=view['limits']
    a=image[y0:y1,x0:x1,:]
    if a.size==0 or a.shape[:2]!=(y1-y0,x1-x0) or not 4<=radius<image.shape[0]:
        raise ValueError('Check the crop and skull radius')
    if 'background' in view:
        fg=np.max(abs(a[:,:,:3].astype(float)-np.asarray(view['background'])),2)>view.get('contrast',32)
    else:fg=a[:,:,3]>view.get('alpha',127)
    fg=binary_fill_holes(binary_closing(np.pad(fg,3),iterations=2)[3:-3,3:-3])
    if fg.mean()<.025 or fg.mean()>.89:raise ValueError('Isolate one head per crop')
    if fg[:,0].any() or fg[:,-1].any() or fg[0].any():raise ValueError('Cut silhouette, expand the limits')
    rows=[]
    for row in fg:
        t=np.flatnonzero(np.diff(np.r_[0,row,0])).tolist()
        rows.append(t)
    return {k:view[k] for k in ('id','angle','minIoU')}|dict(frame=view.get('frame','height'),required=view.get('required',True),center=[cx-x0,cy-y0],size=[x1-x0,y1-y0],radius=radius,rows=rows)
def capture(path,spec):
    with Image.open(path) as src:
        arr=np.asarray(src.convert('RGBA'))
    return [collect(arr,v) for v in spec]
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('reference',type=Path)
    p.add_argument('layout',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    a.output.write_text(json.dumps(capture(a.reference,json.loads(a.layout.read_text(encoding='utf8')))),encoding='utf8')