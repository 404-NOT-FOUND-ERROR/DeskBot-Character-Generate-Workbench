"""Manufacturing outputs. Rigid transforms are saved so assembly can be reconstructed from STL."""
from .checks import *
from .slicer import manufacture
from .common import *

def print_transform(k,a):
    angle=0
    if k.startswith('head_'):angle=90 if k.endswith('front') else -90
    tr=tm.transformations.rotation_matrix(np.radians(angle),[1,0,0])
    tmp=a.copy();tmp.apply_transform(tr)
    tr[:2,3]=-tmp.bounds.mean(0)[:2]
    tr[2,3]=-tmp.bounds[0,2]
    return tr

def write_stl(folder,models):
    files={};actual={};detail={}
    folder=Path(folder)
    (folder/'stl').mkdir(exist_ok=True,parents=True)
    for k,m in models.items():
        a=tri(m).copy()
        tr=print_transform(k,a)
        a.apply_transform(tr)
        path=folder/'stl'/(k+'.stl')
        atomic(path,a.export(file_type='stl'))
        check=tm.load_mesh(path,process=True)
        if not check.is_volume or not check.is_watertight or check.body_count!=1:
            raise ValueError(k+' STL 回读后不封闭或存在孤立件')
        if abs(check.volume-a.volume)>.003*abs(a.volume):raise ValueError(k+' 体积回读误差')
        if (check.extents>cfg()['bed_mm']).any():raise ValueError(k+' 超出机型空间')
        files[k]=path
        detail[k]={'file':path.relative_to(folder).as_posix(),'sha256':digest(path),
              'to_print':tr.round(10),'to_design':np.linalg.inv(tr).round(10),'bbox_mm':check.bounds.round(5),
              'volume_mm3':round(check.volume,4),'triangles':len(check.faces),'watertight':True,'oriented':bool(check.is_winding_consistent)}
        check.apply_transform(np.linalg.inv(tr))
        actual[k]=manifold(check)
    dump(folder/'parts.json',detail)
    return files,actual

def test_coupons(folder=None):
    dest=Path(folder or BUILD/'calibration')
    files,objs=write_stl(dest,{**calibration_pieces(),**sample_inserts()})
    r=manufacture(dest,files)
    result={'sample_count':len(files),'slice':r,'passed':all(len(m.decompose())==1 for m in objs.values()),
            'gauge_mm':[.15,.25,.35],'pin_slack_mm':[.26,.36,.46],
            'identity_gauge_only':True,'firmware_validation':False,'calibrated':False}
    dump(dest/'calibration.json',result)
    return result
if __name__=='__main__':test_coupons()
