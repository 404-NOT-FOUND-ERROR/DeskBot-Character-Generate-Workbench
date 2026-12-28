"""Recheck the assembled print meshes, produce photographs and a standalone interactive mesh."""
from __future__ import annotations
from surface_color import *
from contours import turn_release,turn_shop,snapshot
from studio.common import exe,run,safe_id
import shutil
import carousel,glaze
FINISHED="painted"
GALLERY="stills"

HERE=Path(__file__).resolve().parent
PHOTOS='portrait,rest,matte,angle,goodnight,back,split,detail,bake,front,tilt,grain,port,reverse'
ANGLES=turn_release.VIEWS+',clay-left,clay-right'
def blender(path,file,script,options,log):
    prefix=[exe('blender'),'-b','--disable-autoexec',file,'-t','8','--python-exit-code','1','-P',script]
    return run(prefix+(['--']+list(options) if options else []),log=path/log,timeout=3600)

def digital(job):
    s=job/'four/shell'
    turn_release.stats(job)
    with snapshot(WORK):
        if not (s/'slice.json').exists():turn_shop.slice_set(job)
        sl,proof=turn_release.plate_check(s,turn_shop.spec())
        if len(sl['projects'])!=3:raise ValueError('三盘不齐。')
        td=s/'studio18'
        td.mkdir(exist_ok=True)
        if not (td/'scene_check.json').is_file():
            prepare(job,td,index())
            render(td,ANGLES,True,1056,13,'neutral')
        return turn_release.inspect_scene(s,False,td=td,views=ANGLES)

def original_color():
    # Use the raw, split UV vertices so the print-only weld cannot alter the colour guide.
    output=BASE/'albedo'
    output.mkdir(exist_ok=True)
    f=original()
    sheet=output/'source.json'
    views='intent45,front,left,right,back'
    if sheet.exists():
        record=read(sheet)
        if record['source']!=digest(f) or any(record[k]!=digest(output/(k+'.png')) for k in views.split(',')):
            raise ValueError('原模涂装图已变化。')
        return
    mesh=tm.load_mesh(f,process=False,allow_remote=False)
    pos,colors=texture(f)
    if len(pos)!=len(mesh.vertices):raise ValueError('原始顶点顺序异常。')
    np.savez(output/'model.npz',v=pos.astype('f4'),f=mesh.faces.astype('i4'),color=colors)
    dump(output/'scene.json',dict(title='网页版原模 · 原始色图',id='raw',still=True,objects=[
        dict(id='raw',name='原始网格',kind='head',group='head',npz='model.npz',
             colors=['#C9C9C2'],projection='model.npz')]))
    render(output,views,False,1008,15,'neutral')
    dump(sheet,dict(source=digest(f),recipe='Original vertex positions and per-vertex base-color samples, neutral lighting',
         **{k:digest(output/(k+'.png')) for k in views.split(',')}))

def fine(job):
    s=job/'four/shell'
    d=s/'studio18'
    turn_release.inspect_scene(s,False,td=d,views=ANGLES)
    out=s/FINISHED
    out.mkdir(exist_ok=True)
    if not (out/'assembly.blend').exists():
        glaze.paint(d,out)
        blender(out,d/'assembly.blend',HERE/'atelier.py',[out,'--finish'],'finish.log')
    for f in (d/'objects').glob('*'):
        if not f.name.endswith('-surface.npz') and digest(f)!=digest(out/'objects'/f.name):
            raise ValueError(f.name)
    seal={f.relative_to(out).as_posix():digest(f) for f in [out/'scene.json',out/'color.json',*(out/'objects').glob('*-surface.npz')]}
    seal['program']=digest(HERE/'glaze.py')
    seal['lighting']=digest(HERE/'atelier.py')
    if (out/'palette.json').exists() and read(out/'palette.json')!=seal:raise ValueError('Palette has changed')
    dump(out/'palette.json',seal)
    if not (out/'scene_check.json').exists():
        blender(out,out/'assembly.blend',ROOT/'tools/check_scene.py',[],'check.log')
    record=read(out/'scene_check.json')
    original_check=read(d/'scene_check.json')
    if not all(v==record[k] for k,v in original_check.items() if k!='assembly_sha256'):
        raise ValueError('摄影前后装配改变。')
    if not (out/'mesh.js').exists():
        dump(out/'mesh.json',carousel.write(out,out/'mesh.js'))
    if digest(out/'mesh.js')!=read(out/'mesh.json')['sha256'] or digest(out/'assembly.blend')!=record['assembly_sha256']:
        raise ValueError('装配文件在校验后变化。')
    return out

def photos(job):
    s=job/'four/shell'
    d=fine(job);q=s/GALLERY;q.mkdir(exist_ok=True)
    views=PHOTOS.split(',')
    missing=[k for k in views if not (q/(k+'.png')).exists()]
    if missing:blender(q,d/'assembly.blend',HERE/'atelier.py',[q,'--views',','.join(missing),'--size',1240,'--samples',37],'render.log')
    from PIL import Image
    hashes={}
    for name in views:
        file=q/(name+'.png')
        with Image.open(file) as img:
            assert img.size==(round(1240*1.54) if name in ['worn','split'] else 1240,1240)
            img.verify()
        hashes[name]=digest(file)
    result=dict(photos=hashes,assembly=digest(d/'assembly.blend'),light=digest(HERE/'atelier.py'),
        method='Delivered Blender assembly with temporary lighting, screen shaders and paint. Port illustrations hide the head and add an example plug. Reverse turns the body outfit 180 degrees. Panel geometry is unchanged.')
    if (q/'seal.json').exists() and result!=read(q/'seal.json'):raise ValueError('请为新版本单独生成预演。')
    dump(q/'seal.json',result)
    return result

if __name__=='__main__':
    if not __debug__:raise ValueError('Enable all assertions.')
    job=BASE/safe_id(sys.argv[1])
    for item in sys.argv[2:] or ['digital','fine','original','photos']:
        print(item,flush=True)
        if item=='digital':digital(job)
        elif item=='fine':print(fine(job),flush=True)
        elif item=='original':original_color()
        elif item=='photos':photos(job)
        else:raise ValueError(item)
