"""Sensitivity study only. Print paths for the exact same validated STL geometry."""
from qualify import *
from studio.common import _printer
import zipfile
def recipe(dest,density=6):
    src=Path(dest);init=require(src)
    out=src/'study'/f'infill-{density}'
    stamp=cfg()
    stamp['infill_pct']=density
    assert init['projection_validated'] and init['geometry_validated'] and stamp['perimeters']==3
    out.mkdir(exist_ok=True,parents=True)
    (out/'stl').mkdir(exist_ok=True)
    files={}
    for name,m in read(src/'parts.json').items():
        path=out/m['file'];shutil.copyfile(src/m['file'],path)
        assert digest(path)==init['sha256'][name]
        files[name]=path
    shutil.copyfile(src/'parts.json',out/'parts.json')
    dump(out/'manifest.json',{**init,'printer':stamp,'use':'infill study only'})
    ctx=_printer.set(stamp)
    try:stats=manufacture(out,files)
    finally:_printer.reset(ctx)
    for item in stats['projects']:
        with zipfile.ZipFile(out/'plates'/item['project']) as z:
            info=json.loads(z.read('Metadata/project_settings.config'))
            assert float(info['sparse_infill_density'].rstrip('%'))==density and int(info['wall_loops'])==3
    weight=summary(out)
    msg([density,stats['total_grams'],stats['total_seconds'],weight['head']['g'],weight['head']['izz_g_mm2']])
if __name__=='__main__':recipe(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 6)
