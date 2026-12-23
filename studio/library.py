"""Search a local character vault, verify its assets and transfer attack timing."""
from pathlib import Path
from tempfile import NamedTemporaryFile
import argparse, hashlib, json, os, re
from xml.etree.ElementTree import ParseError

VAULT_NAME = 'KyronixStudiosCharacters Vault'
MOVE_ROOT = 'Library/Combat/assets/moves'

def locate(path=None):
    selected = path or os.getenv('R6R15_VAULT')
    if selected:
        candidates = [Path(selected).expanduser()]
    else:
        bases = [Path(__file__).resolve().parents[2], Path.home() / 'Desktop']
        for env in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial'):
            if os.getenv(env):
                bases.append(Path(os.environ[env]) / 'Desktop')
        candidates = [base / name for name in (VAULT_NAME, 'R6R15 Vault')
                      for base in dict.fromkeys(bases)]
    for v in candidates:
        if (v / MOVE_ROOT).is_dir() and next((v / MOVE_ROOT).rglob('*.json'), None):
            return v.resolve()
    detail = f' at {selected}' if selected else ' beside the skill or on the desktop'
    raise FileNotFoundError(f'No populated {VAULT_NAME}{detail}. Use --vault PATH or set R6R15_VAULT.')

def write_changed(path, text):
    """Leave matching notes and timestamps alone, including existing CRLF files."""
    if path.exists() and path.read_text(encoding='utf8') == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile('w', encoding='utf8', dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(text)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

def checksum(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def inventory(v):
    for path in sorted(v.rglob('*')):
        rel = path.relative_to(v).as_posix()
        if (rel.startswith(('.obsidian/', '.trash/', '.git/')) or
                rel == 'Index/inventory.json' or '__pycache__' in path.parts or
                path.name in ('Thumbs.db', '.DS_Store', 'desktop.ini') or path.suffix == '.pyc'):
            continue
        if path.is_file():
            yield rel, path

def search(v, query, live=False):
    words = query.casefold().split()
    index = v / 'Index/motions.json'
    rows = None
    if not live and index.is_file():
        try:
            cached = json.loads(index.read_text(encoding='utf8'))
            if isinstance(cached, list) and cached and all(
                    isinstance(x, dict) and {'name','family','source','frames','hits'} <= x.keys()
                    and isinstance(x['name'],str) and isinstance(x['family'],str) for x in cached):
                rows = cached
        except (ValueError, OSError):
            pass
    if rows is None:
        rows = moves(v)
    for row in rows:
        label = (row['family'] + ' ' + row['name']).casefold()
        if all(word in label for word in words):
            yield row

def moves(v):
    for path in sorted((v/MOVE_ROOT).rglob('*.json')):
        doc=json.loads(path.read_text(encoding='utf-8-sig'));rel=path.relative_to(v)
        yield {'name':path.stem,'family':path.parent.name,'source':rel.as_posix(),'frames':doc['frames'],'fps':doc['fps'],'hits':doc['hits'],'attrs':doc['attrs']}
def refresh(v):
    from PIL import Image, ImageSequence
    index=v/'Index';index.mkdir(exist_ok=True)
    rows=list(moves(v))
    if not rows:raise ValueError('Empty motion library')
    for x in rows:
        src=v/x['source'];image=src.with_suffix('.gif');sheet=src.with_name(src.stem+'_sheet.jpg')
        for f in [image,sheet]:
            with Image.open(f) as im:
                for frame in ImageSequence.Iterator(im):
                    frame.load()
        validate_row(x)
    # Fail before changing generated notes or trusting altered animation kits.
    verify_bundles(v)
    from vault_notes import card,neighbors,family_page
    for x in rows:
        note=index/'Combat'/x['family']/(x['name']+'.md')
        if not note.exists() or note.read_text(encoding='utf-8-sig').startswith('<!-- generated -->'):
            write_changed(note,card(v,x,neighbors(x,rows)))
    write_changed(index/'motions.json',json.dumps(rows,indent=1))
    for category in sorted(set(x['family'] for x in rows)):
        write_changed(index/(category+'.md'),family_page(v,category,rows))
    if (v/'Animation/Reference Library/R15/Records.json').exists():
        from native_library import rebuild
        rebuild(v)
    paired=index/'Beat comparisons.md'
    if paired.exists() and paired.read_text(encoding='utf-8-sig').startswith('<!-- generated paired study -->'):
        from beat_table import render
        write_changed(paired,render(v))
    from vault_notes import records
    write_changed(index/'notes.json',json.dumps(records(v),ensure_ascii=False,separators=(',',':')))
    paths = dict(inventory(v))
    from reference_bank import BASE,process
    if (v/BASE/'studio_dump').is_dir() or (v/BASE/'Bank.json').exists():process(v)
    verify_links(paths)
    files={rel:checksum(path) for rel,path in paths.items()}
    write_changed(index/'inventory.json',json.dumps(files,indent=1))
    print('Indexed',len(rows),'moves and',len(files),'files')

def validate_row(row):
    if not row['fps'] > 0 or not row['frames'] > 0 or any(
            not isinstance(i, int) or not 0 <= i < row['frames'] for i in row['hits']):
        raise ValueError('Invalid timing in ' + row['source'])

STUDIES = {
    'Sprint':'run running sprint low chase lean lead loop forward exchange push',
    'SprintBurst':'run running sprint start push launch accelerate decelerate brake braking stop settle',
    'SprintTurn':'run running sprint curve corner turn bank steering left lead',
    'Drive':'high leg drive takeoff push accent',
    'Wince':'pain injury guard crouch brace chest recoil',
    'Coil':'weight load crouch rise squat compression',
    'VaultStep':'jump hop vault land flight footwork',
    'Signal':'acting gesture head gaze reach wave'
}

def authored(v,query):
    """Find editable moves and paired studies separately from timing-only combat rows."""
    words=query.casefold().split()
    for kind in ('R6','R15'):
        bases = [v/'Moves'/kind, v/'Studies/Flow'/kind]
        for branch in ('Studies','Showcase','Animation'):
            bases.extend(sorted((v/branch).rglob(kind)))
        for base in dict.fromkeys(bases):
            for file in sorted(base.glob('*.motion.json')):
                name=file.name[:-len('.motion.json')]
                label=' '.join([base.relative_to(v).as_posix().replace('/',' '),name,STUDIES.get(name,''),re.sub(r'([a-z])([A-Z])',r'\1 \2',name)]).casefold()
                if all(w in label for w in words):
                    yield kind,name,file.relative_to(v).as_posix()

def verify_flow(v,practice=False):
    folder=v/('Animation/Practice' if practice else 'Studies/Flow')
    if not folder.is_dir():
        if practice and (v/'Animation/Guide.md').is_file():raise ValueError('Missing Animation practice folders')
        return
    required=set(STUDIES)
    if practice:
        from repertoire import studies
        required=studies|set('Idle SprintBurst SprintTurn Rush Tempest Wince Brace TurnKick VaultStep Signal Slash Jab Cross'.split())
    def doc(kind,name):return json.loads((folder/kind/name).read_text(encoding='utf8'))
    for n in (('../Guide.md','../R6 vs R15.mp4') if practice else ('Guide.md','Running.md','Weight and rhythm.mp4','Run accents.mp4')):
        if not (folder/n).is_file():raise ValueError('Missing Flow example '+n)
    from xml.etree import ElementTree as ET
    pair=[]
    for k in ('R6','R15'):
        report=doc(k,'Checks.json')['moves']
        if not required<=set(report):raise ValueError(f'Incomplete paired studies in {folder/k}')
        if practice:
            from rig_profile import profile
            profile(doc(k,'MotionBind.json'),k)
        if any(r['review'] for r in report.values()):raise ValueError('Review the Flow studies for '+k)
        kit=ET.parse(folder/k/'StudioKit.rbxmx')
        modules={x.findtext('Properties/string'):x.findtext('Properties/ProtectedString')
                 for x in kit.findall(".//Item[@class='ModuleScript']")}
        for mod in ('Playback','SprintWind','Rig','Combo'):
            if modules.get(mod)!=(v/'Runtime'/(mod+'.luau')).read_text(encoding='utf8'):
                raise ValueError('Flow and Runtime disagree on '+mod)
        pair.append({n:doc(k,n+'.events.json') for n in report})
    if pair[0].keys()!=pair[1].keys():raise ValueError('Pair the same R6 and R15 studies')
    for n,a in pair[0].items():
        b=pair[1][n]
        if abs(a['duration']-b['duration'])>.000001 or a['loop']!=b['loop']:
            raise ValueError(n+' has mismatched clocks')
        verify_beats(n, a['markers'], b['markers'], a['duration'])

def verify_beats(name, left, right, duration):
    # The R6 and R15 boots roll off at different times. Catches and exchanges stay in sync.
    steps = {'Sprint':6, 'SprintTurn':8, 'SprintBurst':4}.get(name)
    if left.keys() != right.keys():
        raise ValueError(name+' has mismatched marker names')
    if steps:
        for prefix in ('Catch_', 'Push_', 'Exchange_'):
            if sum(key.startswith(prefix) for key in left) != steps:
                raise ValueError(name+' incomplete '+prefix+' markers')
        for track in (left,right):
            catches = sorted((t,k[6:]) for k,t in track.items() if k.startswith('Catch_'))
            ends = [t for t,_ in catches[1:]] + [track.get('Brake',duration)]
            for (start,suffix),end in zip(catches,ends):
                # Articulated toe-off may follow the visual exchange within this step.
                for prefix in ('Push_', 'Exchange_'):
                    if not start < track.get(prefix+suffix,-1) < end:
                        raise ValueError(name+' mistimed '+prefix+suffix)
    for key,t in left.items():
        if steps and key.startswith('Push_'):
            continue
        if abs(t-right[key]) > 1e-6:
            raise ValueError(name+' mismatched '+key)

def verify_links(paths):
    from vault_notes import check
    if 'Index/Timing guide.md' in paths:
        print('Verified',check(paths),'local note links')
    else:
        # Older or minimal vaults lack the navigation pages.
        for rel,path in paths.items():
            if rel.endswith('.md') and not rel.startswith('Library/'):
                for link in re.findall(r'\[\[([^\]\n]+)\]\]',path.read_text(encoding='utf-8-sig')):
                    target=link.replace(r'\|','|').split('|',1)[0].split('#',1)[0]
                    if '/' in target and not any(prefix+target+ext in paths for prefix in ('',str(Path(rel).parent.as_posix())+'/') for ext in ('','.md')):
                        raise ValueError(rel+' has a broken link to '+target)

def verify_bundles(v):
    from motion_check import verify_set
    folders = set()
    if (v/'Moves').is_dir():
        folders.update(v/'Moves'/r for r in ('R6','R15'))
    for branch in ('Showcase','Studies','Animation'):
        for path in (v/branch).rglob('*'):
            if path.parent.name in ('R6','R15') and (path.name in ('StudioKit.rbxmx','Checks.json') or
                    path.name.endswith(('.motion.json','.events.json','.rbxmx'))):
                folders.add(path.parent)
    for folder in sorted(folders):
        for required in ('Checks.json','StudioKit.rbxmx'):
            if not (folder/required).is_file():
                raise ValueError(f'{folder} missing {required}')
        bind=folder/'MotionBind.json'
        if bind.is_file():
            from build import skeleton, measured_soles
            links=json.loads(bind.read_text(encoding='utf-8-sig'))
            try:
                skeleton(folder.name,links)
                measured_soles(folder.name,links)
            except (KeyError, ValueError, TypeError) as exc:
                raise ValueError(f'{bind} invalid measured rig ({exc})') from exc
        elif folder.relative_to(v).parts[:2] in (('Studies','Flow'),('Studies','PoseStudies'),('Animation','Practice')):
            raise ValueError(f'{folder} missing MotionBind.json')
    if folders:
        count = sum(verify_set(folder) for folder in sorted(folders))
        print('Checked',count,'R6 and R15 clips, markers and embedded events')
    verify_flow(v)
    verify_flow(v,practice=True)
    if (v/'Animation/Performance lab.md').is_file():
        from performances import names
        for family,required in [('Performances',names),('Movement Transitions',{'StepOff','Accelerate','Brake'})]:
            base=v/'Animation'/family
            def fetch(k,n):return json.loads((base/k/n).read_text(encoding='utf8'))
            for k in ('R6','R15'):
                checks=fetch(k,'Checks.json')['moves']
                for n in required:
                    row=checks[n]
                    if row['review'] or row['bodyReview']['bendReversals'] or 'mechanics' not in row:
                        raise ValueError(f'Inspect {k} {n} before indexing')
                    if family=='Movement Transitions':
                        link=fetch(k,n+'.motion.json')['transition']
                        if not link['anchor'] or link['peakTargetErrorAfter']>link['peakTargetErrorBefore']+.00001:
                            raise ValueError('Review transition support '+n)
            for n in required:
                a,b=[fetch(k,n+'.events.json') for k in ('R6','R15')]
                if abs(a['duration']-b['duration'])>1e-6:raise ValueError(n+' duration mismatch')
                verify_beats(n,a['markers'],b['markers'],a['duration'])

def verify(v):
    files = json.loads((v/'Index/inventory.json').read_text(encoding='utf8'))
    paths = dict(inventory(v))
    bad = [rel for rel,key in files.items() if rel not in paths or checksum(paths[rel]) != key]
    if bad:
        raise ValueError(f'{len(bad)} missing or changed files including {bad[:10]}')
    extra = sorted(paths.keys() - files.keys())
    if extra:
        print(f'{len(extra)} unindexed files including {extra[:5]}')
    rows = list(moves(v))
    if not rows or rows != json.loads((v/'Index/motions.json').read_text(encoding='utf8')):
        raise ValueError('Motion index differs from sources. Review the changes and run index.')
    for row in rows:
        validate_row(row)
        src = v / row['source']
        for path in (src, src.with_suffix('.gif'), src.with_name(src.stem+'_sheet.jpg')):
            if path.relative_to(v).as_posix() not in files:
                raise ValueError(f'Untracked or absent motion asset {path}')
    from reference_bank import BASE,process
    if (v/BASE/'studio_dump').is_dir() or (v/BASE/'Bank.json').exists():process(v)
    verify_links(paths)
    if 'Index/notes.json' in files:
        from vault_notes import records,read
        if records(v)!=json.loads(read(v/'Index/notes.json')):raise ValueError('Stale note search index')
    if (v/'Animation/Reference Library/R15/Records.json').exists():
        from native_library import rebuild
        rebuild(v,True)
    verify_bundles(v)
    sheet = v/'Studies'/'Turnaround'
    if sheet.is_dir():
        from turnaround import checked
        from turnaround_fit import brief
        _, fit, _ = checked(sheet)
        rebuilt = brief(sheet/'Turnaround.json', fit['height'])
        if rebuilt['dimensions'] != fit['dimensions'] or rebuilt['review'] != fit['review']:
            raise ValueError('Remeasure the vault turnaround study')
        print('Verified the ten-view modeling study')
    print('Verified',len(files),'local file hashes and',len(rows),'motion records')

def match(row, source, out):
    # Transfer timing only. Sample the original curve on both sides of contact.
    spec = json.loads(Path(source).read_text(encoding='utf-8-sig'))
    if 'capture' in spec:raise ValueError('Use the editable motion to retime a retained capture')
    old = spec['flow']['end']/spec['flow']['rate'] if 'flow' in spec else spec['keys'][-1][0]
    dur = (row['frames'] - 1) / row['fps']
    hit = row['attrs'].get('HitTime')
    if hit is None and row['hits']:
        hit = row['hits'][0] / row['fps']
    oldhit = spec['markers'].get('Contact')
    if sum(k.startswith(('Contact','Kick')) for k in spec['markers'])>1:
        raise ValueError('Use posing.warp with one anchor per contact')
    if (hit is None or oldhit is None or not 0 < hit < dur or not 0 < oldhit < old or 'flight' in spec):
        raise ValueError('Choose one attack with a single interior Contact and no flight.')
    from posing import warp as map_times
    spec = map_times(spec,[[0,0],[oldhit,hit],[old,dur]])
    for src,name in [('TrailOn','TrailOn'),('TrailOff','TrailOff'),('CancelTime','Cancel')]:
        t = row['attrs'].get(src)
        if t is not None and 0 <= t <= dur:
            spec['markers'][name] = t
    spec['timingSource'] = row['source']
    write_changed(Path(out),json.dumps(spec,indent=2,allow_nan=False))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['path','find','index','verify','match','model','notes','links'])
    p.add_argument('query', nargs='?', default='')
    p.add_argument('--vault')
    p.add_argument('--source')
    p.add_argument('--out')
    p.add_argument('--limit',type=int,default=8)
    p.add_argument('--live', action='store_true', help='Search original move files without the index')
    a = p.parse_args()
    try:
        v = locate(a.vault)
        if a.action == 'path':
            print(v)
        elif a.action == 'notes':
            from vault_notes import search as find_notes
            for rel,section in find_notes(v,a.query,a.limit,a.live):print(rel+'  /  '+section)
        elif a.action == 'links':
            from vault_notes import check
            print('Verified',check(dict(inventory(v))),'local note links')
        elif a.action == 'model':
            words = a.query.casefold().split()
            for base in ['Library/Modeling','Studies','Showcase']:
                for path in sorted((v/base).rglob('*')):
                    rel = path.relative_to(v).as_posix()
                    if all(w in rel.casefold() for w in words) and path.is_file():
                        print(rel)
        elif a.action == 'index':
            refresh(v)
        elif a.action == 'verify':
            verify(v)
        elif a.action == 'match':
            if not (a.query and a.source and a.out):
                p.error('Use match NAME --source INPUT --out OUTPUT')
            rows = [x for x in search(v,a.query,live=True) if x['name'].casefold() == a.query.casefold()]
            if len(rows) != 1:
                p.error('Choose one exact move with a hit')
            match(rows[0],a.source,a.out)
        else:
            for row in authored(v,a.query):print(*row)
            from reference_bank import rank, BASE
            for r in rank(v,a.query):
                print('R6 study',r['id'],r['category'],r['seconds'],r['missing'],BASE/r['sheet'])
            for m in search(v,a.query,a.live):
                print(m['family'],m['name'],m['frames'],m['hits'],m['source'])
    except (OSError, ValueError, KeyError, ParseError) as exc:
        p.error(str(exc))

if __name__ == '__main__':
    main()
