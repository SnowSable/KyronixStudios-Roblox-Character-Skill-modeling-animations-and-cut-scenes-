"""Source-clock reference media, suggested lead-ins and registered visual checks.

Frame indices start at zero. All positions in a cropped image use [0,1] from
top left, except the crop itself which is in pixels. No time warp is applied.
"""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageOps


_STILLS = {'.png', '.webp', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff'}


def _media(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError('Choose a local media file')
    st = path.stat()
    return _probe(path, st.st_mtime_ns, st.st_size)


@lru_cache(maxsize=8)
def _probe(path, modified, size):
    if path.suffix.lower() in _STILLS:
        with Image.open(path) as image:
            if getattr(image, 'n_frames', 1) != 1:
                raise ValueError('Use a still image or a video with presentation timestamps')
            return path, np.array([0.]), ImageOps.exif_transpose(image).size
    args = ['ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-select_streams', 'v:0',
            '-show_entries', 'stream=width,height:stream_side_data=rotation:frame=best_effort_timestamp_time',
            '-of', 'json', str(path)]
    data = json.loads(subprocess.check_output(args))
    if not data.get('streams') or not data.get('frames'):
        raise ValueError('No decodable video frames')
    v = data['streams'][0]
    w, h = v['width'], v['height']
    for sd in v.get('side_data_list', []):
        if abs(sd.get('rotation', 0)) % 180 == 90:
            w, h = h, w
    ts = np.array([float(row.get('best_effort_timestamp_time', 'nan')) for row in data['frames']])
    if not np.isfinite(ts).all() or (np.diff(ts) <= 0).any():
        raise ValueError('Need strictly increasing presentation timestamps')
    return path, ts - ts[0], (w, h)


def timestamps(path):
    """Ordered seconds relative to the first presented frame. Stills have one frame."""
    return _media(path)[1].copy()


def _bounds(size, crop):
    w, h = size
    if crop is None:
        return 0, 0, w, h
    if len(crop) != 4 or any(isinstance(n, bool) or not isinstance(n, (int, np.integer)) for n in crop):
        raise ValueError('Use integer pixel boundaries')
    x, y, r, b = map(int, crop)
    if not (0 <= x < r <= w and 0 <= y < b <= h):
        raise ValueError('Crop exceeds the displayed image')
    return x, y, r, b


def _movie(path, box, indices=None, width=None):
    x, y, r, b = box
    vf = [f'crop={r-x}:{b-y}:{x}:{y}:exact=1']
    cmd = ['ffmpeg', '-v', 'error', '-nostdin', '-protocol_whitelist', 'file', '-i', str(path),
           '-map', '0:v:0', '-fps_mode', 'passthrough']
    if indices is None:
        vf.append('scale=24:16:flags=area')
        fmt = 'gray'
    else:
        vf.insert(0, "select='" + '+'.join(f'eq(n,{i})' for i in indices) + "'")
        cmd.extend(['-frames:v', str(len(indices))])
        if width is not None:
            vf.append(f'scale={width}:{max(1,round((b-y)*width/(r-x)))}:flags=lanczos')
        fmt = 'rgb24'
    return subprocess.check_output(cmd + ['-vf', ','.join(vf), '-f', 'rawvideo', '-pix_fmt', fmt, 'pipe:1'])


def decode(path, indices, crop=None, width=None):
    """Decode unique native indices to RGB PIL images with optional pixel crop and resize."""
    path, ts, size = _media(path)
    indices = list(indices)
    if not indices or any(isinstance(i, bool) or not isinstance(i, (int, np.integer))
                          or not 0 <= i < len(ts) for i in indices):
        raise ValueError('Use native frame indices inside the clip')
    if width is not None and (type(width) is not int or width < 1):
        raise ValueError('Use a positive integer width')
    ids = sorted(set(map(int, indices)))
    x, y, r, b = box = _bounds(size, crop)
    target = (width, max(1, round((b-y)*width/(r-x)))) if width else (r-x, b-y)
    if path.suffix.lower() in _STILLS:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image).crop(box).convert('RGB')
            return {0: image.resize(target, Image.Resampling.LANCZOS)}
    stride = target[0] * target[1] * 3
    result = {}
    # Limit the select expression length on Windows and avoid huge temporary byte strings.
    step = max(1, min(512, 96 * 1024**2 // stride))
    for start in range(0, len(ids), step):
        batch = ids[start:start+step]
        raw = _movie(path, box, batch, width)
        if len(raw) != stride * len(batch):
            raise ValueError('Decoded frame count or geometry disagrees with the source')
        for i, frame in enumerate(batch):
            result[frame] = Image.frombytes('RGB', target, raw[i*stride:(i+1)*stride])
    return result


def _features(path, crop):
    path, ts, size = _media(path)
    if len(ts) < 4:
        raise ValueError('Choose two videos with at least four frames to estimate a lead-in')
    x, y, r, b = box = _bounds(size, crop)
    raw = _movie(path, box)
    if len(raw) != len(ts)*384:
        raise ValueError('Thumbnail count disagrees with the clock')
    gray = np.frombuffer(raw, np.uint8).reshape(-1, 384).astype(np.float32)
    # Suppress exposure shifts while retaining signed silhouette structure.
    centered = gray - gray.mean(axis=1, keepdims=True)
    shape = centered / np.maximum(16, centered.std(axis=1, keepdims=True))
    return ts, shape, (r-x)/(b-y)


def _nearest(ts, when):
    right = np.clip(np.searchsorted(ts, when), 1, len(ts)-1)
    return np.where(when - ts[right-1] < ts[right] - when, right-1, right)


def _propose(first, second, max_seconds):
    a, x, aspect = first
    b, y, other = second
    if not np.isfinite(max_seconds) or max_seconds <= 0:
        raise ValueError('Use a positive search span in seconds')
    # Compare at observed times. Do not treat inserted frames from retiming as real evidence.
    tick = max(1/240, min(float(np.median(np.diff(t))) for t in (a, b)))
    probes = np.linspace(0, len(a)-1, min(480, len(a)), dtype=int)
    times = a[probes]
    overlap = .6 * min(a[-1], b[-1])
    scores = []
    lo = -min(max_seconds, a[-1]-overlap)
    hi = min(max_seconds, b[-1]-overlap)
    # Coarse offsets use a cadence grid. Refine by the observed median timestamp gap.
    for k in range(int(np.ceil(lo/tick)), int(np.floor(hi/tick))+1):
        q = times + k * tick
        valid = (q >= -.5*tick) & (q <= b[-1]+.5*tick)
        if valid.sum() < 3:
            continue
        u, v = probes[valid], _nearest(b, q[valid])
        offset = float(np.median(b[v]-a[u]))
        if abs(offset) > max_seconds + 1e-6:
            continue
        err = np.abs(x[u]-y[v]).mean(axis=1)
        # A few graphic inserts should not dictate the best timing.
        cost = float(np.minimum(err, .6).mean() + .025*(1-len(u)/len(times)))
        scores.append((cost, offset, len(u)))
    if not scores:
        raise ValueError('Too little common footage. Trim to matching shots')
    best, offset, count = min(scores)
    other_scores = [row for row in scores if abs(row[1]-offset) > 1.5*tick]
    alternate = min(other_scores) if other_scores else None
    review = []
    if not alternate or alternate[0]-best < max(.012, best*.075):
        review.append('No distinct minimum. Check repeated actions or a longer window.')
    if min(z.std(axis=0).mean() for z in (x, y)) < .035:
        review.append('Very little visible change.')
    if abs(offset) >= max_seconds - .6*tick:
        review.append('The best offset is at the search boundary.')
    if best > .35:
        review.append('Weak visual agreement. Mark the shots manually.')
    if abs(aspect/other-1) > .03:
        review.append('Panel aspect ratios differ. Verify framing.')
    return dict(offsetSeconds=round(offset, 7), ambiguous=bool(review), review=review,
                samples=int(count), thumbnailError=round(best, 5), requiresReview=True,
                alternateSeconds=None if not alternate else round(alternate[1], 7))


def sync(reference, candidate, ref_crop=None, trial_crop=None, max_seconds=3.0):
    """Propose candidate time minus reference time in seconds. Never apply automatically."""
    return _propose(_features(reference, ref_crop), _features(candidate, trial_crop), max_seconds)


def _unit(values, n):
    xy = np.asarray(values, dtype=float)
    if xy.shape != (n,) or not np.isfinite(xy).all() or (xy < 0).any() or (xy > 1).any():
        raise ValueError('Use finite normalized coordinates from zero to one')
    return xy


def check_effects(off, on, regions):
    """Check changed pixel coverage on a registered pair. The caller supplies each frame's boxes."""
    if off.size != on.size:
        raise ValueError('Use matched effects-off/on images')
    rows = []
    seen = set()
    for spec in regions:
        name, mode = spec['name'], spec['mode']
        if not name or name in seen or mode not in ('protect', 'emit'):
            raise ValueError('Use unique names and protect or emit')
        seen.add(name)
        threshold, limit = float(spec['threshold']), float(spec['fraction'])
        if not 0 < threshold <= 255 or not 0 <= limit <= 1:
            raise ValueError('Use a positive 8-bit delta and a fraction from zero to one')
        x, y, r, b = np.rint(_unit(spec['box'], 4) * (off.size*2)).astype(int)
        area = int((r-x)*(b-y))
        if x >= r or y >= b or area < 16:
            raise ValueError('Use a region with at least 16 pixels')
        p, q = [np.asarray(im.crop((x,y,r,b)).convert('RGB'), dtype=np.int16) for im in (off,on)]
        change = float((np.max(np.abs(p-q), axis=2) >= threshold).mean())
        flag = change > limit if mode == 'protect' else change < limit
        rows.append(dict(name=name, mode=mode, pixels=area, changedFraction=round(change, 6),
                         fraction=limit, threshold=threshold, review=flag))
    return rows


def paired_sheet(rows, output, width=480):
    """Write reference, candidate and shared landmark offsets. Coordinates normalized after cropping."""
    rows = list(rows)
    if not rows or type(width) is not int or width < 96:
        raise ValueError('Need a pair and a panel width of at least 96')
    heights = [max(round(width*im.height/im.width) for im in row[1:3]) for row in rows]
    grid = Image.new('RGB', (width*3+16, sum(h+34 for h in heights)+30), '#141824')
    pen = ImageDraw.Draw(grid)
    cyan, gold = '#68ffe1', '#ffd26c'
    for col, (title, color) in enumerate([('REFERENCE',cyan),('CANDIDATE',gold),('SHARED MARKS / RGB DIFFERENCE','#eeeeee')]):
        pen.text((8+col*(width+4),8), title, fill=color)
    y = 28
    for (label, ref, trial, rm, tm), height in zip(rows, heights):
        pen.text((8,y+5), str(label), fill='#edf0fa')
        y += 26
        for j, (image, marks, color) in enumerate(((ref,rm,cyan),(trial,tm,gold),(trial,{},gold))):
            h = max(1, round(width*image.height/image.width))
            panel = image.convert('RGB').resize((width,h), Image.Resampling.LANCZOS)
            p = ImageDraw.Draw(panel)
            def point(v):
                return tuple(np.rint(_unit(v,2)*[width-1,h-1]).astype(int))
            def dot(xy, fill):
                p.ellipse((xy[0]-3,xy[1]-3,xy[0]+3,xy[1]+3), fill=fill, outline='#151521')
            for key, value in marks.items():
                if value is None:
                    continue
                xy = point(value)
                dot(xy, color)
                text = str(key)
                dx = min(width-p.textlength(text)-2, xy[0]+5)
                p.text((max(1,dx),max(0,xy[1]-15)), text, fill=color, stroke_width=1, stroke_fill='#101322')
            if j == 2:
                common = [key for key in rm if rm[key] is not None and tm.get(key) is not None]
                if abs((ref.width/ref.height)/(trial.width/trial.height)-1) > .02:
                    p.text((8,8),'Check panel aspect',fill=gold,stroke_width=1,stroke_fill='black')
                elif not common:
                    aligned = ref.convert('RGB').resize(panel.size, Image.Resampling.LANCZOS)
                    panel = ImageChops.difference(aligned,panel)
                    ImageDraw.Draw(panel).text((8,8),'RGB difference',fill=gold,stroke_width=1,stroke_fill='black')
                else:
                    for key in common:
                        a,b = point(rm[key]),point(tm[key])
                        p.line((a,b), fill='white', width=2)
                        dot(a,cyan)
                        dot(b,gold)
            grid.paste(panel,(4+j*(width+4),y+(height-h)//2))
        y += height+8
    with Path(output).open('xb') as handle:
        grid.save(handle, format='PNG')
    return Path(output)


def _boxes(image, regions):
    frame = image.copy()
    pen = ImageDraw.Draw(frame)
    for spec in regions:
        x, y, r, b = np.rint(_unit(spec['box'],4)*(frame.size*2)).astype(int)
        color = '#68ffe1' if spec['mode']=='protect' else '#ffd26c'
        pen.rectangle((x,y,r-1,b-1),outline=color,width=max(1,frame.width//360))
        pen.text((x+1,max(0,y-15)),spec['name'],fill=color,stroke_width=1,stroke_fill='black')
    return frame


def pairs(plan, output, width=480):
    """Build a small sheet for reviewed frame pairs. Relative paths resolve at the plan."""
    plan, output = Path(plan), Path(output)
    spec = json.loads(plan.read_text(encoding='utf-8-sig'))
    records = spec['pairs']
    if not records:
        raise ValueError('Choose one or more frame pairs')
    active = [row for row in records if row.get('regions')]
    def read(key, crop, entries):
        file = plan.parent / spec[key]
        return timestamps(file), decode(file, [r[key] for r in entries], crop)
    rt, ref = read('source', spec.get('sourceCrop'), records)
    ct, trial = read('candidate', spec.get('candidateCrop'), records)
    if active:
        et, effects = read('effects', spec.get('effectsCrop'), active)
    visuals, changes, report = [], [], []
    for row in records:
        a, b = row['source'], row['candidate']
        name = row.get('label', 'Pair')
        label = f'{name}    |    #{a}  {rt[a]:.4f} s    /    #{b}  {ct[b]:.4f} s'
        visuals.append((label, ref[a], trial[b], row.get('sourceMarks',{}), row.get('candidateMarks',{})))
        item = dict(label=name, source=a, candidate=b, sourceSeconds=float(rt[a]),
                    candidateSeconds=float(ct[b]), differenceSeconds=round(float(ct[b]-rt[a]),7))
        regions = row.get('regions',[])
        if regions:
            c = row['effects']
            # Effect checks require an identical clock, unrelated to reference alignment.
            if abs(et[c]-ct[b]) > .001:
                raise ValueError('Effects pair differs by more than 1 ms. Render identical timestamps.')
            off, on = trial[b], effects[c]
            if abs((off.width/off.height)/(on.width/on.height)-1) > .002:
                raise ValueError('Match framing and aspect before checking effects')
            item.update(effects=c, effectsSeconds=float(et[c]), resampled=on.size != off.size)
            if on.size != off.size:
                on = on.resize(off.size, Image.Resampling.LANCZOS)
            item['regions'] = check_effects(off, on, regions)
            changes.append((f'{name}    |    CLEAN / EFFECTS    {ct[b]:.4f} s',
                            _boxes(off,regions), _boxes(on,regions), {}, {}))
        report.append(item)
    output.mkdir(parents=True,exist_ok=False)
    paired_sheet(visuals,output/'Pairs.png',width)
    if changes:
        paired_sheet(changes,output/'Effects.png',width)
    data = dict(pairs=report, requiresReview=True)
    (output/'Media.json').write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf-8')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    clock = commands.add_parser('times',help='List native frame times in seconds')
    clock.add_argument('file')
    lead = commands.add_parser('sync',help='Propose a clip lead-in')
    lead.add_argument('reference')
    lead.add_argument('candidate')
    lead.add_argument('--source-crop','--ref-crop',dest='ref_crop',type=int,nargs=4)
    lead.add_argument('--candidate-crop','--trial-crop',dest='trial_crop',type=int,nargs=4)
    lead.add_argument('--max-seconds',type=float,default=3.)
    sheet = commands.add_parser('pairs',help='Read a visual check plan')
    sheet.add_argument('plan')
    sheet.add_argument('output')
    sheet.add_argument('--width',type=int,default=480)
    args = parser.parse_args()
    if args.command == 'times':
        data = timestamps(args.file).tolist()
    elif args.command == 'sync':
        data = sync(args.reference,args.candidate,args.ref_crop,args.trial_crop,args.max_seconds)
    else:
        data = pairs(args.plan,args.output,args.width)
    print(json.dumps(data,indent=2,allow_nan=False))


if __name__ == '__main__':
    main()

