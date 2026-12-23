"""Encode GLB vertex, UV and image buffers for temporary offline Studio review. Needs zstandard."""
from parts_export import chunks,data,block,verify,item,XML
from pathlib import Path
from PIL import Image
import argparse,io,base64,struct,numpy as np

def generate(actor,destination,pixels=1024):
    import zstandard
    verify(actor)
    src=actor/'Studio'
    d,b=chunks(src/'Pieces.glb')
    doc=XML.parse(src/'StudioKit.rbxmx').getroot()
    folder=doc.find('Item')
    module=item(folder,3,'ModuleScript','Preview')
    XML.SubElement(module.find('Properties'),'ProtectedString',name='Source').text=Path(__file__).with_name('Preview.luau').read_text('utf-8')
    node=item(folder,4,'Folder','Buffers')
    ident=5
    z=zstandard.ZstdCompressor(level=6)
    def add(name,bytes_):
        nonlocal ident
        store=item(node,ident,'Folder',name);ident+=1
        payload=base64.b64encode(z.compress(bytes_)).decode('ascii')
        for i,off in enumerate(range(0,len(payload),130000)):
            part=item(store,ident,'StringValue',str(i+1));ident+=1
            XML.SubElement(part.find('Properties'),'string',name='Value').text=payload[off:off+130000]
    for i,im in enumerate(d.get('images',[])):
        with Image.open(io.BytesIO(block(d,b,im['bufferView']))) as image:
            image.thumbnail((pixels,pixels),Image.Resampling.LANCZOS)
            add('T'+str(i+1),struct.pack('<II',*image.size)+image.convert('RGBA').tobytes())
    for obj in d['nodes']:
        p=d['meshes'][obj['mesh']]['primitives'][0];v,n,uv,f=data(d,b,p)
        tex=d['materials'][p['material']]['pbrMetallicRoughness'].get('baseColorTexture')
        tid=d['textures'][tex['index']]['source']+1 if tex else 0
        add(obj['name'],struct.pack('<III',len(v),len(f),tid)+np.hstack([v,n,uv]).astype('<f4').tobytes()+f.astype('<u2').tobytes())
    if destination.suffix=='.rbxlx':
        doc.remove(folder)
        obj=item(doc,ident,'Workspace','Workspace');obj.append(folder)
    elif destination.suffix!='.rbxmx':raise ValueError('Use .rbxmx or .rbxlx for the preview')
    XML.ElementTree(doc).write(destination,encoding='utf-8',xml_declaration=False)
    print('Session preview',round(destination.stat().st_size/1048576,2),'MiB')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('actor',type=Path);a.add_argument('destination',type=Path)
    a.add_argument('--size',type=int,choices=(256,512,1024),default=1024)
    args=a.parse_args();generate(args.actor,args.destination,args.size)
