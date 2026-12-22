"""Isolated post-processing of a verified set. Never touches the print meshes."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from accent import *
from studio.show import render
D=ROOT/'runs/rain-01-fit'
F=D/'four/shell'
NEW=TEMP/'pigment-review'
def setup():
    NEW.mkdir(exist_ok=True,parents=True)
    for rel in ['manifest.json','projection.npz','coat-check.json','scene.json','swatches.json','surface-match.json','parts.json','sight.json','audit.json','report.json']:
        shutil.copyfile(F/rel,NEW/rel)
    shutil.copytree(F/'objects',NEW/'objects',dirs_exist_ok=True)
    spec=read(NEW/'scene.json')
    assert identify(ROOT/'runs/dawn-06') is None
    assert transfer(D,NEW,spec)
    dump(NEW/'scene.json',spec)
    print(read(NEW/'coat-check.json')['contrast'],flush=True)
if __name__=='__main__':
    if sys.argv[1]=='test':
        setup()
        render(NEW,'hero,front,quarter,left',False,824,9,'neutral')
    elif sys.argv[1]=='publish':
        import release_look as r
        assert read(NEW/'coat-check.json')['mesh_bytes_unchanged']
        for ob in read(NEW/'scene.json')['objects']:assert digest(F/ob['npz'])==digest(NEW/ob['npz'])
        render(NEW,r.views,True,1344,24,'neutral')
    elif sys.argv[1]=='install':
        from release_look import views
        from kit import pack,examine
        import datetime
        job=ROOT/'jobs/rain-01'
        before=read(job/'result.json')
        assert ROOT/before['folder']==F and before['parts']==examine(F)['parts']
        orig=read(F/'scene_check.json');new=read(NEW/'scene_check.json')
        for k in ('alignment_ok','no_external_slider','socket_count','original_component_alignment','shell_object_match','timeline'):
            assert orig[k]==new[k],k
        assert digest(NEW/'assembly.blend')==new['assembly_sha256'] and new['alignment_ok']
        assert read(F/'surface-match.json')==read(NEW/'surface-match.json')
        for ob in read(NEW/'scene.json')['objects']:assert digest(NEW/ob['npz'])==digest(F/ob['npz'])
        names=[k+'.png' for k in views.split(',')]+['assembly.blend','scene.json','scene_check.json','swatches.json','render.log','scene_check.log','coat-check.json']
        names+=[str(f.relative_to(NEW)) for f in (NEW/'objects').glob('*-paint.npz')]
        names+=[str(f.relative_to(NEW)) for f in (NEW/'objects').glob('*-rgb.npz')]
        assert all((NEW/n).is_file() for n in names)
        old=F.parent/'first-coat'
        if not (old/'snapshot.json').is_file():
            originals={}
            for name in names:
                if not (F/name).is_file():continue
                target=old/name;target.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(F/name,target)
                originals[name]=digest(target)
            dump(old/'snapshot.json',originals)
            for name in ['result.json','package.json','rain-01-A1mini.zip']:
                shutil.copyfile(job/name,old/name)
        for name in names:atomic(F/name,(NEW/name).read_bytes())
        assert all(digest(F/n)==digest(NEW/n) for n in names)
        assert before['parts']==examine(F)['parts']
        for ob in read(NEW/'scene.json')['objects']:assert digest(NEW/ob['npz'])==digest(F/ob['npz'])
        before['appearance_revision']=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),mesh_bytes_unchanged=True,reason='明亮头套上的对比色与高光单独检测')
        before['package']=pack(F,job/'rain-01-A1mini.zip')
        dump(job/'package.json',before['package'])
        dump(job/'result.json',before)
        print('Installed, archive verified',before['package'])
