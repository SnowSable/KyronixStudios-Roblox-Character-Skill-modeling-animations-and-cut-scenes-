"""Run the actual playback and wind modules in a small Luau CLI fixture, without Studio."""
import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

def run(luau):
    root=Path(__file__).parent
    src=lambda n:(root/(n+'.luau')).read_text(encoding='utf8')
    test=src('TestPlayback')
    for module in ('SprintWind','Playback'):
        test=test.replace('-- INSERT '+module,src(module))
    with TemporaryDirectory() as temp:
        file=Path(temp)/'test.luau'
        file.write_text(test,encoding='utf8')
        subprocess.run([luau,str(file)],check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--luau',default='luau')
    run(p.parse_args().luau)
