"""Rebuild the paired study note from exported poses and their controller travel."""
from diagnose import measure,delta

HEADER='<!-- generated paired study -->'

def render(v):
    rows=[]
    for family in ('Practice','Performances','Movement Transitions'):
        root=v/'Animation'/family
        left,right=({p.name for p in (root/kind).glob('*.rbxmx')} - {'StudioKit.rbxmx'} for kind in ('R6','R15'))
        if left!=right:raise ValueError(f'Unpaired exports in {family}: {sorted(left^right)}')
        if not left:continue
        rows.extend(['','## '+family,'',
            '| Study | Seconds | Lowest at (s) | Vertical range | Lowest sole | Largest cue shift (ms) |',
            '| --- | ---: | --- | --- | --- | --- |'])
        for name in sorted(left):
            a,b=(measure(root/k/name) for k in ('R6','R15'))
            diff=delta(a,b)
            if diff['missing'] or diff['extra'] or abs(diff['durationChange'])>1e-5:
                raise ValueError(f'Review paired duration or cue names for {family}/{name}')
            shifts=diff['cueShiftSeconds']
            marker=max(shifts,key=lambda n:abs(shifts[n]),default=None)
            shift=f'{marker} {1000*shifts[marker]:+.2f}' if marker and shifts[marker] else ('0' if shifts else '—')
            def pair(key,precision=3):
                return ' / '.join('—' if item[key] is None else f'{item[key]:.{precision}f}' for item in (a,b))
            stem=name[:-6]
            links=' / '.join(f'[[Animation/{family}/{k}/{name}\\|{k}]]' for k in ('R6','R15'))
            rows.append(f"| **{stem}** {links} | {a['seconds']:.3f} | {pair('lowestRootAt')} | {pair('rootRange')} | {pair('minFlatFloor',5)} | {shift} |")
    if not rows:raise ValueError('No paired studies')
    return '\n'.join([HEADER,'# Compare the same action on R6 and R15','',
        '[[Start Here|Home]] / [[Index/Repair|Repair a pose]] / [[Runtime/Motion lab|Review a new export]]','',
        'Read each pair **R6 / R15**. The first minimum of the driven root and its vertical range in studs describe the body motion. An action that starts low can have its minimum at zero. Compare timing first, then inspect the silhouette on each dressed actor.',
        '',
        'The lowest sole uses bind samples at keys and three points between keys. Negative means below the level floor in studs. A dash skips sloped or stepped surfaces. Times come from the export. Cue shifts are R15 minus R6. A later toe push can follow an ankle roll. Confirm the intended exchange before retiming.',
        '',
        'Try Wince for compression, Knockback for interpolated ground contact and SprintTurn for toe timing. Equal times alone cannot establish a visual match. Run the skill’s library index after intentional export edits to refresh this page.',
        *rows,''])

