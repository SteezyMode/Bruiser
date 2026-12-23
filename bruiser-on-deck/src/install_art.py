"""Read Steam shortcut IDs without writing shortcuts.vdf."""
import shutil, struct, tempfile, os
from pathlib import Path
BASE=Path(__file__).resolve().parent
def parse(data):
    pos=0
    def string():
        nonlocal pos
        end=data.index(b'\0',pos)
        text=data[pos:end].decode('utf8','replace')
        pos=end+1
        return text
    def obj(depth):
        nonlocal pos
        if depth>10: raise ValueError()
        fields={}
        while True:
            kind=data[pos];pos+=1
            if kind==8: return fields
            key=string().lower()
            if kind==0: value=obj(depth+1)
            elif kind==1: value=string()
            elif kind in (2,3,4,6,7,10):
                value=struct.unpack_from('<I',data,pos)[0]
                pos+=8 if kind in (7,10) else 4
            else: raise ValueError()
            fields[key]=value
    return obj(0)['shortcuts']
def install(config):
    entries=parse((config/'shortcuts.vdf').read_bytes())
    ids=set()
    for row in entries.values():
        if not isinstance(row,dict): continue
        exe=str(row.get('exe','')).strip('"')
        name=str(row.get('appname','')).casefold()
        if name not in ('bruiser deck','bruiser on deck') and not exe.endswith('/bruiser-deck/Bruiser-Deck'): continue
        if type(row.get('appid'))==int and row['appid']>0: ids.add(row['appid'])
    if not ids: return 0
    grid=config/'grid'
    grid.mkdir(exist_ok=True)
    backup=None
    for app in ids:
        for suffix,key in [('p','portrait'),('','wide'),('_hero','hero'),('_logo','logo'),('_icon','icon')]:
            stem=str(app)+suffix
            src=BASE/'artwork'/(key+'.png')
            dest=grid/(stem+'.png')
            for prev in grid.glob(stem+'.*'):
                if prev.suffix.lower() not in ('.jpg','.png','.jpeg','.webp','.tga') or not prev.is_file(): continue
                if prev==dest and not prev.is_symlink() and src.read_bytes()==prev.read_bytes(): continue
                if backup is None:
                    backup=Path(tempfile.mkdtemp(prefix='bruiser-art-backup-',dir=config))
                    print('Previous art saved in',backup)
                if prev==dest: shutil.copy2(prev,backup/prev.name,follow_symlinks=False)
                else: prev.rename(backup/prev.name)
            with tempfile.NamedTemporaryFile(dir=grid,delete=False) as out:
                out.write(src.read_bytes())
            os.replace(out.name,dest)
        print('Steam artwork installed for',app,'in',grid)
    return len(ids)
if __name__=='__main__':
    count=0
    root=Path.home()/'.local/share/Steam/userdata'
    for f in root.glob('*/config/shortcuts.vdf'):
        try: count+=install(f.parent)
        except Exception as exc: print('Artwork skipped for',f,exc)
    if not count: print('No saved Bruiser shortcut found. After exiting Steam, run python3 ~/.local/share/bruiser-deck/install_art.py')
