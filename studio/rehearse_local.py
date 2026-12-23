"""Prepare a disposable, unpublished Studio place with two or more fitted actor kits."""
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as E
import argparse
from local_preview import generate
from parts_export import item
from take import cast_files,read
def rehearsal(folder,actors,destination,size=512):
    if destination.exists() or destination.suffix!='.rbxlx':raise ValueError('Choose an unused .rbxlx')
    cast=read(folder/'Direction.json')['cast']
    if set(actors)!=set(cast):raise ValueError('Supply exactly the cast')
    top=E.Element('roblox',version='4')
    ws=item(top,0,'Workspace','Workspace')
    def insert(path,name):
        node=E.parse(path).getroot().find('Item')
        node.find('./Properties/string[@name="Name"]').text=name
        if any(t.get('class') in ('Script','LocalScript') for t in node.iter('Item')):raise ValueError('Unexpected script')
        ws.append(node)
    with TemporaryDirectory() as tmp:
        for role,actor in actors.items():
            path=Path(tmp)/(role+'.rbxmx')
            generate(actor,path,size)
            insert(path,role+'Kit')
            insert(folder/role/cast[role]/(role+'.rbxmx'),role+'Motion')
    insert(folder/'CharacterTake.rbxmx','CharacterTake')
    for i,obj in enumerate(top.iter('Item')):obj.set('referent','RBX'+str(i))
    E.ElementTree(top).write(destination,encoding='utf-8')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('take',type=Path);p.add_argument('place',type=Path)
    p.add_argument('--actor',action='append');p.add_argument('--size',type=int,choices=[256,512,1024],default=512)
    a=p.parse_args();rehearsal(a.take,cast_files(a.actor),a.place,a.size)

