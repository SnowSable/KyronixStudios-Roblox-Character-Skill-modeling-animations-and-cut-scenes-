"""Prepare and register a generated character sheet. The agent runs image generation.

This file stays importable in Blender without installing Pillow or numpy there.
"""
import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil

YAW = dict(front=0, right=90, back=180, left=-90, frontRight=45, backRight=135,
           backLeft=-135, frontLeft=-45, top=None, bottom=None)
RIGS = {'R6': 'Use six rigid body regions, a block silhouette and clear shoulder and hip pivots.',
        'R15': 'Show a segmented Roblox silhouette with waist, elbows, wrists, knees and ankles. Keep joint clearances visible.',
        'both': 'Use a shared Roblox silhouette that can split into R15 segments or merge into six R6 regions. Keep all joint lines readable.'}
CHECKS = ('identity', 'orientation', 'continuity', 'inferred')


def require(test, message):
    if not test:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, data):
    payload = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)+'\n'
    with path.open('x', encoding='utf-8', newline='\n') as f:
        f.write(payload)


def prepare(folder, images, rig, traits, link=False):
    require(images and rig in RIGS and traits.strip(), 'Supply art, rig and visible identity traits')
    require(all(p.is_file() for p in images), 'Missing source art')
    folder.mkdir(parents=True, exist_ok=True)
    require(not any(folder.iterdir()), 'Use a fresh sheet directory')
    sources = []
    for i, original in enumerate(images, 1):
        path = original.resolve()
        if not link:
            path = Path(shutil.copyfile(path, folder/f'Original{i}{original.suffix.lower()}'))
        sources.append(dict(image=Path(os.path.relpath(path, folder)).as_posix(), sha256=digest(path)))
    write(folder/'Brief.json', dict(rig=rig, sources=sources, traits=traits.strip()))
    (folder/'Generate.md').write_text(f"""# {rig} modeling turnaround

## Sheet.png

Generate a wide, precise 4 by 2 orthographic character design sheet from the supplied original artwork. Show the same character in every panel. Preserve {traits.strip()}
{RIGS[rig]} Use a relaxed symmetrical rest stance with clear armpits and visible palms, separated boots and a level gaze. Keep full hair tips and soles in frame, equal scale, consistent baselines, generous margins and a flat contrasting background. Match the art's color, ink and shading without casting ground shadows. No type, dividers, props added for staging, camera tilt or effects.
Top row from left to right shows front, anatomical right profile (nose points screen right), back, anatomical left profile. Bottom row shows front-right three-quarter, rear-right three-quarter, rear-left three-quarter, front-left three-quarter. Rotate the same design. Keep features on the correct physical side. Resolve hidden forms conservatively.

## Ends.png

Using the original art AND the checked eight views, generate a second wide sheet with two equal cells showing that exact {rig} character in the same stance. Left shows a true overhead view of the crown and shoulders, nose toward the bottom. Right looks straight up at the soles with toes toward the top. Keep anatomical right on screen left in both. Preserve the same outline, parting, hands, outfit and shoes. Use flat lighting and the same plain background, no labels.
""", encoding='utf-8')


def page(folder, name):
    require(isinstance(name, str) and name and Path(name).name == name and
            not any(c in name for c in '/\\:'), 'Keep each generated page beside the manifest')
    p = folder/name
    require(p.is_file() and p.resolve().parent == folder.resolve(), 'Missing or external page '+name)
    return p


def dimensions(path):
    from PIL import Image
    with Image.open(path) as im:
        require(im.format == 'PNG' and getattr(im,'n_frames',1)==1 and
                im.getexif().get(274, 1)==1, 'Use upright still PNG pages')
        im.load()
        return list(im.size)


def layout(folder):
    views = {}
    for start, filename, cols, rows in ((0,'Sheet.png',4,2),(8,'Ends.png',2,1)):
        width, height = dimensions(page(folder, filename))
        for i, name in enumerate(list(YAW)[start:start+cols*rows]):
            x,y = i%cols,i//cols
            box = [x*width//cols,y*height//rows,(x+1)*width//cols,(y+1)*height//rows]
            marks = []
            if name in ('front','right','left'):
                marks = ['crown','chin','shoulders','waist','floor']
                if name == 'front':
                    marks.extend(('shoulderR','shoulderL'))
            elif YAW[name] is not None:
                marks = ['crown','floor']
            views[name] = dict(image=filename, box=box, yaw=YAW[name],
                               landmarks=dict.fromkeys(marks))
    write(folder/'Layout.json', dict(views=views, review=dict.fromkeys(CHECKS,'')))


def number(value):
    return type(value) in (int,float) and math.isfinite(value)


def check(folder, doc):
    require(doc.get('rig') in RIGS and doc.get('sources') and doc.get('traits'),
            'Missing source or rig')
    for item in doc['sources']:
        p = folder/item['image']
        require(p.is_file() and digest(p)==item['sha256'], 'Original changed or missing. Recheck the design')
    for key in CHECKS:
        note = doc['review'].get(key)
        require(isinstance(note,str) and note.strip(), 'Record visual review for '+key)
    require(set(doc['views']) == set(YAW), 'Expected eight turns plus top and bottom')
    pages = doc['pages']
    require(set(pages)=={v['image'] for v in doc['views'].values()}, 'Check page inventory')
    seen = {s['sha256'] for s in doc['sources']}
    for name, meta in pages.items():
        path = page(folder, name)
        require(meta['sha256']==digest(path), 'Regenerated page needs review and registration')
        require(meta['sha256'] not in seen, 'Do not reuse originals or duplicate generated pages')
        seen.add(meta['sha256'])
    boxes = {}
    for name, yaw in YAW.items():
        v = doc['views'][name]
        require(v['yaw']==yaw, 'Check the direction of '+name)
        w,h = pages[v['image']]['size']
        x,y,r,b = v['box']
        require(all(type(n) is int for n in v['box']) and 0<=x<r<=w and 0<=y<b<=h,
                'Crop outside page for '+name)
        previous = boxes.setdefault(v['image'],[])
        require(all(r<=l or x>=rr or b<=t or y>=bb for l,t,rr,bb in previous),
                'Duplicate or overlapping panel for '+name)
        previous.append(v['box'])
        points = v['landmarks']
        for label, pt in points.items():
            require(isinstance(pt,list) and len(pt)==2 and all(map(number,pt))
                    and x<=pt[0]<r and y<=pt[1]<b, 'Mark '+name+' '+label+' inside its panel')
        if yaw is None:
            continue
        levels = ['crown','floor']
        if name in ('front','right','left'):
            levels[1:1] = ['chin','shoulders','waist']
        require(all(k in points for k in levels) and
                all(points[a][1]<points[c][1] for a,c in zip(levels,levels[1:])),
                'Check vertical landmarks for '+name)
        if name=='front':
            require('shoulderR' in points and 'shoulderL' in points and
                    points['shoulderR'][0]<points['shoulderL'][0], 'Mark both front shoulders anatomically')
    return doc


def validate(path):
    path = Path(path)
    return check(path.parent, read(path))


def register(folder):
    from PIL import Image
    doc = read(folder/'Brief.json')
    layout = read(folder/'Layout.json')
    doc.update(views=layout['views'], review=layout['review'], pages={})
    for view in doc['views'].values():
        name = view['image']
        if name not in doc['pages']:
            p = page(folder, name)
            doc['pages'][name] = dict(size=dimensions(p), sha256=digest(p))
    check(folder, doc)
    crops = set()
    for name in doc['pages']:
        with Image.open(folder/name) as image:
            for view in doc['views'].values():
                if view['image']!=name:
                    continue
                crop = image.crop(view['box']).convert('RGBA')
                require(any(lo<hi for lo,hi in crop.getextrema()), 'Blank panel in '+name)
                signature = sha256(crop.tobytes()).hexdigest()
                require(signature not in crops, 'Repeated pixels in '+name)
                crops.add(signature)
    write(folder/'Turnaround.json',doc)


def project(root, art):
    """Pin a measured design to art, piece reviews and export. Leave legacy work alone."""
    folder = Path(root)/'Source'/'Turnaround'
    if not (art.get('turnaround') or folder.exists()):
        return None
    data, _, stamp = checked(folder)
    require(data['rig'] in ('both',art['rig']), 'Sheet targets another rig')
    return stamp


def checked(folder):
    manifest, fit = folder/'Turnaround.json', folder/'FitBrief.json'
    require(manifest.is_file() and fit.is_file(), 'Finish the generated turnaround and measure it before modeling')
    data = validate(manifest)
    doc = read(fit)
    require(doc['rig']==data['rig'], 'Sheet targets another rig')
    signature = digest(manifest)
    require(doc.get('manifestSha256')==signature and set(doc.get('views',{}))==set(YAW)
            and number(doc.get('height')) and doc['height']>0 and doc.get('dimensions'),
            'Stale or incomplete FitBrief. Remeasure the reviewed sheet')
    return data, doc, dict(manifest=signature, brief=digest(fit))


def export_differences(folder, rig, parts):
    """Compare reopened, dressed bounds against measured front landmarks in studs."""
    fit = read(Path(folder)/'FitBrief.json')
    arm = ' Arm' if rig=='R6' else 'UpperArm'
    z = [piece[1][2] for piece in parts.values()]
    floor, crown = min(p[0] for p in z), max(p[1] for p in z)
    head = parts['Head'][1]
    span = parts['Left'+arm][1][0][1] - parts['Right'+arm][1][0][0]
    actual = dict(height=crown-floor, headWithHair=crown-head[2][0],
                  shoulderSpan=span, headWidth=head[0][1]-head[0][0])
    targets = dict(fit['dimensions'],height=fit['height'])
    return {k:dict(target=round(targets[k],4), measured=round(v,4),
                   delta=round(v-targets[k],4)) for k,v in actual.items() if k in targets}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest='action', required=True)
    for name in ('prepare','layout','register','check'):
        sub = commands.add_parser(name)
        sub.add_argument('folder', type=Path)
        if name=='prepare':
            sub.add_argument('images', type=Path, nargs='+')
            sub.add_argument('--rig', choices=RIGS, required=True)
            sub.add_argument('--traits', required=True)
            sub.add_argument('--link', action='store_true', help='Keep relative references to local originals')
    args = cli.parse_args()
    folder = args.folder.resolve()
    if args.action=='prepare':
        prepare(folder,args.images,args.rig,args.traits,args.link)
        print('Read Generate.md and use the image generator with the originals before layout.')
    elif args.action=='layout':
        layout(folder)
        print('Inspect every panel, correct boxes and fill landmarks and review in Layout.json.')
    elif args.action=='register':
        register(folder)
        print('Registered ten views. Measure Turnaround.json with turnaround_fit.py.')
    else:
        doc = validate(folder/'Turnaround.json')
        print(doc['rig'], len(doc['views']), 'registered views. Check visual fidelity separately.')


if __name__=='__main__':
    main()

