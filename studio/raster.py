"""Rasterize locally authored SVG texture layers. Optionally supply individual layer names."""
from pathlib import Path
import resvg_py,sys
folder=Path(sys.argv[1]).resolve()
items=[folder/(name+'.svg') for name in sys.argv[2:]] if len(sys.argv)>2 else sorted(folder.glob('*.svg'))
for svg in items:
    if svg.resolve().parent!=folder or svg.with_suffix('.png').is_symlink():raise ValueError(svg.name)
    text=svg.read_text(encoding='utf8')
    if any(x in text.lower() for x in ['href','<!entity','<!doctype','@import']):raise ValueError(svg.name)
    svg.with_suffix('.png').write_bytes(resvg_py.svg_to_bytes(svg_string=text,skip_system_fonts=True))
