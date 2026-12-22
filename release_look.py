"""Re-evaluate appearance only, stage before installing. Unchanged STL and neutral views."""
from studio.common import *
from studio.show import render
import look
D=ROOT/'runs/dawn-06'
F=D/'four/shell'
TRIAL=TEMP/'coating-final'
NEW=TRIAL/'four/shell'
OLD=D/'four/first-coat'
views='hero,front,left,back,right,explode,inside,interior,quarter,rear,detail,brow'
def stage():
    for rel in ['preflight.json','role.json','masks.npz','four/optical-fit.json']+['views/'+k+'.png' for k in ('front','left','back','right')]:
        path=TRIAL/rel;path.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(D/rel,path)
    NEW.mkdir(exist_ok=True,parents=True)
    for n in ['parts.json','manifest.json','sight.json','audit.json','report.json','projection.npz']:
        shutil.copyfile(F/n,NEW/n)
    shutil.copytree(F/'stl',NEW/'stl',dirs_exist_ok=True)
    d=look.assemble(TRIAL,True)
    assert d==NEW and read(NEW/'surface-match.json')==read(F/'surface-match.json')
    assert read(NEW/'coat-check.json')['mesh_bytes_unchanged']
    for ob in read(NEW/'scene.json')['objects']:
        assert digest(NEW/ob['npz'])==digest(F/ob['npz']),ob['npz']
    print('mesh digests matched',flush=True)
    render(NEW,views,True,1344,24,'neutral')
    print('scene checked',flush=True)
def install():
    orig=read(F/'scene_check.json');new=read(NEW/'scene_check.json')
    for k in ('alignment_ok','no_external_slider','socket_count','original_component_alignment','shell_object_match','timeline'):
        assert orig[k]==new[k],k
    assert digest(NEW/'assembly.blend')==new['assembly_sha256'] and new['alignment_ok']
    for ob in read(NEW/'scene.json')['objects']:assert digest(NEW/ob['npz'])==digest(F/ob['npz'])
    views_new=[k+'.png' for k in views.split(',')]
    names=views_new+['assembly.blend','scene.json','scene_check.json','surface-match.json','swatches.json','render.log','scene_check.log','coat-check.json']
    names+=[str(f.relative_to(NEW)) for f in (NEW/'objects').glob('*-*.npz')]
    assert all((NEW/name).is_file() for name in names)
    if not (OLD/'snapshot.json').is_file():
        originals={}
        for name in names:
            if not (F/name).is_file():continue
            target=OLD/name;target.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(F/name,target)
            originals[name]=digest(target)
        dump(OLD/'snapshot.json',originals)
    for name in names:
        atomic(F/name,(NEW/name).read_bytes())
        if name in views_new and (ROOT/'release/images'/name).is_file():atomic(ROOT/'release/images'/name,(NEW/name).read_bytes())
    assert all(digest(F/n)==digest(NEW/n) for n in names)
    for ob in read(NEW/'scene.json')['objects']:assert digest(NEW/ob['npz'])==digest(F/ob['npz'])
    print('Installed appearance files only',len(names))
if __name__=='__main__':
    if sys.argv[1]=='stage':stage()
    elif sys.argv[1]=='install':install()
