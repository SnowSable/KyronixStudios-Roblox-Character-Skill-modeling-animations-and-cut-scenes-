"""Index local notes without executing or following the source packs."""
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import unquote
import json,re,math,posixpath

def read(p):
    return p.read_text(encoding='utf-8-sig')

def words(s):
    return re.findall(r'[^\W_]+',re.sub('([a-z])([A-Z])',r'\1 \2',s).casefold())

def plain(s):
    s=re.sub(r'(?ms)^---\n.*?^---\s*|<!--.*?-->|^\x60{3}.*?^\x60{3}[^\n]*','',s)
    return re.sub(r'\x60[^\x60\n]*\x60','',s)

def check(paths):
    """Resolve vault paths, sibling Markdown, short wiki links and local sections."""
    names=defaultdict(list)
    for p in paths:names[posixpath.basename(p)].append(p)
    headings={}
    issues=[];total=0
    for rel,p in paths.items():
        if not rel.endswith('.md'):continue
        s=plain(read(p))
        links=[(x.split('|')[0].rstrip('\\'),True) for x in re.findall(r'\[\[([^\]\n]+)\]\]',s)]
        links.extend((x.strip('<>'),False) for x in re.findall(r'\]\(([^)\n]+)\)',s))
        for link,wiki in links:
            if re.match(r'^[a-zA-Z][\w+.-]*:',link):continue
            path,sep,frag=link.partition('#')
            path=unquote(path).replace('\\','/')
            if not path:target=rel
            else:
                sibling=posixpath.normpath(posixpath.join(posixpath.dirname(rel),path))
                options=[path,sibling] if wiki else [sibling]
                choices=[x+ext for x in options for ext in ('','.md')]
                target=next((x for x in choices if x in paths),None)
                if not target and wiki and '/' not in path:
                    matches=names.get(path,[])+names.get(path+'.md',[])
                    if len(matches)==1:target=matches[0]
            if not target:
                issues.append((rel,link));continue
            if frag and target.endswith('.md') and not frag.startswith('^'):
                if target not in headings:
                    headings[target]=re.findall(r'(?m)^#{1,6}\s+(.+)$',plain(read(paths[target])))
                key=unquote(frag).strip().casefold()
                if not any(key in (h.strip().casefold(),'-'.join(words(h))) for h in headings[target]):
                    issues.append((rel,link))
            total+=1
    if issues:raise ValueError(f'{len(issues)} missing, ambiguous or invalid note links including {issues[:8]}')
    return total

def records(v):
    rows=[]
    for p in sorted(v.rglob('*.md')):
        rel=p.relative_to(v).as_posix()
        if any(x.startswith('.') for x in Path(rel).parts):continue
        s=plain(read(p))
        heads=re.findall(r'(?m)^#{1,6} +(.+)$',s)
        title=heads[0] if heads else p.stem
        tags=set(words(rel[:-3]+' '+' '.join(heads)))
        body=re.sub(r'\[\[([^\]]*?)\|([^\]]+)\]\]',r'\2',s)
        body=re.sub(r'\]\([^)]+\)',']',body)
        rows.append([rel,title,sorted(tags),sorted(set(words(body))-tags)])
    return rows

ALIASES=['hair scalp crown fringe bangs nape','feet foot boot sole footwork','slip sliding drift skate',
         'injury hurt pain wince injured','sprint sprinting running run','crouch crouching crouched compress',
         'twist rotation roll','smear blur blurry sharp resolution','clothes clothing garment outfit',
         'muscle underarm shoulder anatomy','eyes gaze face expression','transition blend join',
         'punch strike jab','hand palm grip','stiff rigid rhythm overlap','blade sword katana']
GROUPS=[set(s.split()) for s in ALIASES]

def search(v,query,limit=8,live=False):
    file=v/'Index/notes.json'
    data=records(v) if live or not file.exists() else json.loads(read(file))
    terms=set(words(query))
    if not terms or limit<1:raise ValueError('Give a topic and a positive limit')
    routes={
      'Runtime/Hair fitting.md':'crown bald bangs scalp nape roots fringe hair hairline',
      'Studies/Flow/Running.md':'run running sprint sprinting sideways stride',
      'Index/Repair.md':'purple hands sliding feet slip blurry gap clipping stiff rigid broken',
      'Runtime/Weight and contact.md':'crouch crouched crouching injury pain injured contact stance compress drift sliding feet boot',
      'Runtime/Fitted characters.md':'inner arm shoulder muscles clothing proportions',
      'Animation/Movement Transitions/Guide.md':'brake transition transitions join blend',
      'Runtime/Ink and expression.md':'eyes face blurry ink sharp expression',
      'Runtime/Shot direction.md':'framing camera staging cutscene cuts',
    }
    groups={t:next((g for g in GROUPS if t in g),{t}) for t in terms}
    results=[]
    for rel,title,top,body in data:
        h=set(top);related=set(words(routes.get(rel,"")));s=h|set(body)|related
        # Rig terms are strict. Other words can be descriptive.
        if not (terms & {'r6','r15'})<=s:continue
        hits=sum(bool(g&s) for g in groups.values())
        if not hits:continue
        score=10*hits+5*len(terms&h)+3*len(terms&s)+sum(bool(g&h) for g in groups.values())
        score+=9*len(related&terms)
        if Path(rel).stem.casefold()==query.casefold():score+=20
        if rel.startswith(('Runtime/','Studies/','Animation/')):score+=4
        if rel.startswith('Library/'):score-=3
        if query.casefold() in title.casefold():score+=6
        results.append((-score,rel,title))
    for _,rel,title in sorted(results)[:limit]:
        src=(v/rel).resolve()
        if not src.is_relative_to(v.resolve()) or src.suffix.lower()!='.md':
            raise ValueError('Invalid indexed note path')
        source=read(src)
        sections=re.split(r'(?m)^#{1,6} +',plain(source))
        def score(section):
            w=set(words(section))
            return 2*len(terms&w)+sum(bool(w&g) for g in groups.values())
        focus=max(sections,key=score).split('\n')[0].strip()
        yield rel,focus if focus and focus!=title else title

def number(n):
    return f'{n:.4f}'.rstrip('0').rstrip('.') if isinstance(n,(int,float)) else str(n)

def facts(v,row):
    raw=json.loads(read(v/row['source']))
    info={}
    for key in ('hipY','chestYaw','tipSpeed','torsoZ'):
        if key not in raw:continue
        values=raw[key]
        if len(values)!=row['frames'] or not all(math.isfinite(x) for x in values):
            raise ValueError(row['source']+' malformed '+key)
        if key=='chestYaw':
            # Follow the nearest equivalent across +/-180.
            a=[values[0]]
            for x in values[1:]:a.append(a[-1]+(x-a[-1]+180)%360-180)
            values=a
        low=min(values);high=max(values)
        info[key]=(low,high,values.index(low),values.index(high))
    return info

def card(v,row,related):
    family,name=row['family'],row['name']
    fps=row['fps'];end=row['frames']-1
    base=row['source'][:-5]
    def frame(i):return f'F{i} ({i/fps:.3f} s)'
    notes=['<!-- generated -->','# '+name,'',f'[[Index/{family}|{family.title()}]] / [[Index/Timing guide|Reading the measurements]] / [[Start Here|Home]]','',
           f'**{end/fps:.3f} s** at {fps} fps, frames 0 through {end}.','',
           f'![[{base}.gif]]','',f'[[{base}_sheet.jpg|Numbered poses]] / [[{base}.json|Source curves]]','','## Inspect these frames','']
    hits=row['hits']
    notes+=['- Tagged contact at '+', '.join(map(frame,hits))+'.' if hits else '- No tagged contact. Check the numbered poses before assigning a cue.']
    info=facts(v,row)
    for key,label in [('hipY','Hip height'),('chestYaw','Chest turn'),('torsoZ','Torso depth')]:
        if key not in info:continue
        lo,hi,i,j=info[key]
        unit=' degrees' if key=='chestYaw' else ''
        if hi-lo<.001:notes.append(f'- {label} stays at {number(lo)}{unit}.')
        else:notes.append(f'- {label} spans {number(hi-lo)}{unit}. Low at {frame(i)}, high at {frame(j)}.')
    if 'tipSpeed' in info and info['tipSpeed'][1]>0:
        peak=info['tipSpeed'][3]
        notes.append('- Tip speed peaks at '+frame(peak)+'.')
        if hits:
            offset=peak-min(hits,key=lambda n:abs(n-peak))
            notes.append(f'- Check the {abs(offset)}-frame gap between peak speed and the nearest hit.' if offset else '- Peak speed coincides with a tagged hit.')
    if row['attrs']:
        notes+=['','## Source cues','','| Field | Value |','| --- | ---: |']
        for key,val in sorted(row['attrs'].items()):
            notes.append(f'| {key} | {number(val)} |')
    notes+=['','## Compare','']
    if related:notes+=[' / '.join(f'[[Index/Combat/{family}/{n}|{n}]]' for n in related),'']
    guide='Weapons' if family not in ('parkour','locomotion','unarmed') else {'parkour':'Environmental','locomotion':'Body Mechanics','unarmed':'Combat'}[family]
    notes+=[f'[[Animation/{guide}/Guide|Paired R6 and R15 studies]]']
    if not (v/'Index/Timing guide.md').exists():
        notes[3]=family.title()
        notes=notes[:-1]
    return '\n'.join(notes)+'\n'

def neighbors(row,rows):
    def distance(x):
        return (abs(len(x['hits'])-len(row['hits'])),abs((x['frames']-1)/x['fps']-(row['frames']-1)/row['fps']),x['name'])
    return [x['name'] for x in sorted((x for x in rows if x['family']==row['family'] and x['name']!=row['name']),key=distance)[:2]]

def family_page(v,category,rows):
    lines=['# '+category.title(),'','[[Start Here|Home]] / [[Index/Timing guide|Timing families]]','',
           'Choose a duration and inspect the tagged frames. A dash means no tagged contact.','',
           '| Move | Seconds | Hit frames |','| --- | ---: | --- |']
    if not (v/'Index/Timing guide.md').exists():lines[2]=''
    for x in sorted((x for x in rows if x['family']==category),key=lambda x:(x['frames']/x['fps'],x['name'])):
        n=x['name'];hits=', '.join(map(str,x['hits'])) or '-'
        lines.append(f"| [[Index/Combat/{category}/{n}\\|{n}]] | {(x['frames']-1)/x['fps']:.3f} | {hits} |")
    return '\n'.join(lines)+'\n'
