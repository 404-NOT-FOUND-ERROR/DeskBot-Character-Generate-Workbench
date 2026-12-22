"""Check depth-cached workflows against an empty slicer directory. Does not open the printer."""
from studio.common import *
from studio import slicer, loadcase
from studio.common import _printer
from web_data import paths
import zipfile,tempfile
def recheck():
    a=ROOT/'runs/dawn-06/four/shell/study/infill-8'
    b=ROOT/'runs/independent-final/four/shell/study/infill-8'
    initial=read(a/'slice.json'); rpt=read(b/'parts.json')
    old=loadcase.cache_index()
    original={entry['project']:entry for entry in initial['projects']}
    files={k:b/t['file'] for k,t in rpt.items()}
    for k,src in files.items():assert digest(src)==digest(a/'stl'/(k+'.stl'))
    output=Path(tempfile.mkdtemp(dir=ROOT/'.cache',prefix='cold-plate-'))
    for path in ['tmp','slicing','bambu']:(output/path).mkdir()
    print(output)
    for f in ['parts.json','manifest.json']:shutil.copyfile(b/f,output/f)
    assert not list((output/'bambu').iterdir())
    slicer.TEMP=loadcase.TEMP=output
    ctx=_printer.set(initial['printer'])
    try:
        stats=slicer.manufacture(output,files)
        wt=loadcase.summary(output)
        new=loadcase.cache_index()
    finally:
        _printer.reset(ctx)
    def project(path):
        with zipfile.ZipFile(path) as z:
            d=paths(z.read('Metadata/plate_1.gcode').decode())
            return dict(layers=len(d['z']),segments=d['extrusions'],path_sha256=signature(d))
    results=[]
    for row in stats['projects']:
        ref=original[row['project']]
        s1=old[ref['sha256']];s2=new[row['sha256']]
        assert digest(s1)==ref['sliced_sha256'] and digest(s2)==row['sliced_sha256'] and s1!=s2
        path1=project(s1);path2=project(s2)
        results.append(dict(project=row['project'],path1=path1,path2=path2,extracted_paths_equal=path1==path2,
                        grams=[ref['grams'],row['grams']],seconds=[ref['seconds'],row['seconds']],
                        archive_equal=ref['sha256']==row['sha256']))
        print(results[-1])
    rec=dict(empty_cache=True,parts_match=len(files),projects=results,verified=all(t['extracted_paths_equal'] for t in results),
             mass_g=stats['total_grams'],moving_g=wt['head']['g'],seconds=stats['total_seconds'],folder=output.relative_to(ROOT),
             scope='空缓存重新试切。比较逐层挤出段的类型、顺序、0.01 mm 量化端点与弧线预览。原工程压缩包中的时间与路径元数据可不同。')
    dump(ROOT/'audit/reslice.json',rec)
if __name__=='__main__':recheck()
