"""No printer connection. Enforce mesh and projection checks before local trial slicing."""
from audit_parts import *
from alignment import score_projection,iou,RULE,VIEWS
from studio.slicer import manufacture
from studio.loadcase import summary
from scipy import ndimage as ndi
import gc
def compare_shell(folder,arm):
    dest=folder/arm/'shell'
    p=reloaded(dest)
    m=tm.util.concatenate([p[k] for k in PANEL]+[m for k,m in reference().items() if k in ('glass','rear','base','lid','front')])
    with np.load(folder/'masks.npz') as masks:
        measures=score_projection(m,masks,dest/'projection.npz')
    del m
    gc.collect()
    result={}
    with np.load(dest/'projection.npz') as s,np.load(folder/arm/'raw_maps.npz') as before:
        for k in VIEWS:
            a=before[k]; b=s[k]; da=before[k+'_d']; db=s[k+'_d']
            valid=a&b&np.isfinite(da)&np.isfinite(db)
            delta=np.abs(da[valid]-db[valid])
            result[k]=dict(iou=round(iou(ndi.binary_fill_holes(a),ndi.binary_fill_holes(b)),5),
                  added_mm2=(b&~a).sum()/16,removed_mm2=(a&~b).sum()/16,
                  median_depth_change_mm=np.median(delta),p90_depth_change_mm=np.percentile(delta,90),
                  within_1mm=np.mean(delta<1),within_2mm=np.mean(delta<2),pixels_compared=len(delta))
    mean=np.mean([v['iou'] for v in result.values()])
    r=dict(target_to_assembly=measures,raw_to_assembly=result,raw_to_assembly_avg=mean,
           passed=bool(mean>=RULE['engineering']['raw_to_shell_iou'] and measures['mean']>=RULE['engineering']['minimum_iou_after']),
           definition='固定相机、同一物理尺度。剪影填洞。共同可见像素的首交点包含屏幕与真实内核。')
    dump(dest/'fidelity.json',r)
    return r
def check(folder,arm):
    folder=Path(folder);dest=folder/arm/'shell'
    validate_core()
    init=read(dest/'manifest.json')
    init['geometry_validated']=False
    dump(dest/'manifest.json',init)
    pieces={k:manifold(open_np(dest/f'{k}.npz')) for k in PANEL}
    files,actual=write_stl(dest,{**pieces,**sample_inserts()})
    r=check_set({k:actual[k] for k in PANEL},init['title'],init['identity']['layout']['points'],67000)
    dump(dest/'report.json',r)
    msg(['装配',r['geometry_ok'],r['errors']])
    data=read(dest/'parts.json');a=reloaded(dest)
    stress={k:wall_stress(a[k],data[k]['sha256']) for k in PANEL}
    dump(dest/'stress.json',stress)
    low=min(min(s['min_mm'],r['parts'][k]['wall']['min_mm']) for k,s in stress.items())
    msg(['最小对壁',low])
    sight=analyze(a['head_front'],a['head_back'])
    dump(dest/'sight.json',sight)
    port=block([0,-46.5,5.9],[19.5,67.,8.8]);access=clearance(actual['body_back'],port)
    pts=np.vstack([a[k].vertices for k in PANEL])
    init.update(sha256={k:data[k]['sha256'] for k in data},bounds=np.stack([pts.min(0),pts.max(0)]).round(4),
                dimensions_mm=np.ptp(pts,axis=0).round(3),min_wall_sample_mm=low,base_io_extended=access)
    del a,actual,pieces
    gc.collect()
    faithful=compare_shell(folder,arm)
    msg(['视锥',sight['ok'],sight['sight']['guaranteed_cone_half_deg'],'轮廓',faithful['target_to_assembly']['mean'],faithful['raw_to_assembly_avg']])
    dump(dest/'manifest.json',init)
    audit_scene(dest)
    init['mesh_audit']=True
    init['geometry_validated']=bool(r['geometry_ok'] and low>=cfg()['minimum_skin_mm'] and sight['ok'] and access['gap_mm']>.1)
    init['projection_validated']=faithful['passed']
    dump(dest/'manifest.json',init)
    if not (init['geometry_validated'] and init['projection_validated']):raise ValueError('未通过几何或还原检查。保留诊断文件，禁止试切。')
    return init
def cut_plates(folder,arm):
    folder=Path(folder); dest=folder/arm/'shell'
    m=require(dest)
    validate_core()
    if m['test_control'] or not m['projection_validated'] or not read(dest/'fidelity.json')['passed']:raise ValueError('未授权导出该盘')
    if digest(CONF/'rules.json')!=m['inputs']['rules']:raise ValueError('规则变动')
    files={k:dest/s['file'] for k,s in read(dest/'parts.json').items()}
    for k,p in files.items(): assert digest(p)==m['sha256'][k]
    sl=manufacture(dest,files)
    sm=summary(dest)
    msg([sl['total_grams'],sl['total_seconds'],sm['head']['g']])
    return sl
if __name__=='__main__':
    (cut_plates if '--slice' in sys.argv else check)(Path(sys.argv[1]),sys.argv[2])
