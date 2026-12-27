"""Bounded root repair in world coordinates before all S17 functional cuts.
No role names, coordinates, device edits or changes to baseline thresholds.
"""
from contextlib import contextmanager
from pathlib import Path
import gc, shutil, os, zipfile, json
import numpy as np
from studio.common import ROOT,CONF,cfg,read,dump,atomic,signature,digest,_printer,msg
from studio.reprojection import review_model
import run as engine, pipeline_v3 as v3, qualify
from interface import fasteners, PANEL, smin
from tools.recheck_skin import candidates

def repair_seeds(shell):
    # Only address isolated, measured face pairs; never reinterpret unrelated failures.
    r=read(shell/'report.json')
    m=read(shell/'manifest.json')
    if not (m['mesh_audit'] and m['projection_validated'] and read(shell/'sight.json')['ok']
            and m['base_io_extended']['gap_mm']>.1 and m['min_wall_sample_mm']<cfg()['minimum_skin_mm']
            and read(shell/'audit.json')['passed'] and all('对壁采样' in e for e in r['errors'])):
        raise ValueError('非孤立薄壁。检查分件、内腔或回到画稿。')
    pts=candidates(shell)
    for key,p,t in pts:
        group=key.split('_')[0]
        posts,pins=fasteners(group)
        if not np.isfinite(p).all() or not 0<t<cfg()['minimum_skin_mm']:raise ValueError('薄壁位置无效。')
        if min(np.linalg.norm(p[[0,2]]-np.array(q[:2])) for q in posts+pins)<8:
            raise ValueError('距离磁铁或定位孔过近，停止自动补强。')
        if abs(p[2]-40.405)<6:raise ValueError('接近转动间隙，不作自动补强。')
    return pts

@contextmanager
def roots(pts,radius):
    # For a feature crossing the split, give both rims the same smooth section
    # until at least one minimum wall plus one extrusion. All bores are cut later.
    old=v3.use_offset
    seat=cfg()['minimum_skin_mm']+cfg()['nozzle_mm']+cfg()['joint_gap_mm']*.5
    blend=radius*.88
    def wrapped(field,meta,x,y,z):
        f=old(field,meta,x,y,z)
        for key,p,t in pts:
            if p[2]-radius-blend>z.max() or p[2]+radius+blend<z.min():continue
            if abs(p[1])<seat+radius+blend:
                off=np.maximum(0.,np.abs(y)-max(seat,abs(p[1])))
            else:
                off=y-p[1]
            d=np.sqrt((x-p[0])**2+off*off+(z-p[2])**2)-radius
            f=smin(f,d,blend)
        return f
    v3.use_offset=wrapped
    try:yield
    finally:v3.use_offset=old

def archive(folder,tag):
    shelf=folder/'experiments'/tag
    if shelf.exists():raise ValueError('请保留原有试验版本并新建任务。')
    shelf.parent.mkdir(exist_ok=True)
    origin=folder/'shell'
    if origin.resolve().parent!=folder.resolve() or not origin.resolve().is_relative_to(ROOT/'runs'):
        raise ValueError('制壳目录越界。')
    if (origin/'slice.json').exists():raise ValueError('禁止覆盖已试切版本。')
    origin.rename(shelf)
    return shelf

def inspect_result(job,arm):
    path=job/arm; s=path/'shell'
    m=qualify.require(s)
    key=digest(job/'views/front.png')
    placement=job/'placement.json'
    if placement.exists():
        import collection_plan
        r=read(placement)
        layout=collection_plan.choose(key,r['known'])
        if (r['key']!=key or r['rules']!=digest(collection_plan.__file__)
                or layout!=r['selected'] or r['hardware_identity_verified'] is not False):
            raise ValueError('磁铁布局与收藏记录不匹配。')
    else:layout=qualify.magnet_layout(key)
    if not (m['projection_validated'] and m['mesh_audit'] and not m['test_control']
            and m['inputs']==dict(fit=digest(path/'fit.json'),source=digest(path/'raw.glb'),rules=digest(CONF/'rules.json'))
            and m['design_id']==digest(job/'views/front.png')[:16]
            and m['min_wall_sample_mm']>=cfg()['minimum_skin_mm']
            and m['identity']['layout']==layout):
        raise ValueError('成品与原始数据之间的校验失败。')
    return m

def engineering(job,arm='four'):
    if arm!='four':raise ValueError('对照组不可制壳。')
    p=job/arm;s=p/'shell'
    raw=review_model(job,arm)
    if not raw['passed']:raise ValueError('先回到二维输入修正。')
    if not __debug__ or v3.protocol()!=read(v3.LOCK3)['protocol']:raise ValueError('核验基准不一致。')
    def execute():
        engine.stage(job,'04 制壳',lambda:v3.adapt(job,arm));gc.collect()
        try:
            engine.stage(job,'05 制造验证',lambda:qualify.check(job,arm));gc.collect()
        except ValueError:
            if not (s/'manifest.json').exists() or not read(s/'manifest.json').get('mesh_audit'):raise
    if not s.exists():execute()
    before=read(s/'manifest.json')
    if before['inputs']['source']!=raw['submitted'] or before['inputs']['fit']!=digest(p/'fit.json'):
        raise ValueError('来源变更，禁止沿用旧壳。')
    if not before['geometry_validated']:
        first=p/'experiments/baseline'
        pts=repair_seeds(first if first.exists() else s)
        original=read((first if first.exists() else s)/'manifest.json')
        if original['inputs']!=before['inputs']:raise ValueError('补强来源不一致。')
        for order,radius in enumerate((1.85,2.35)):
            tag=('baseline','root-1')[order]
            if (p/'experiments'/tag).exists():continue
            if order:repair_seeds(s)
            archive(p,tag)
            data=dict(method='isolated_opposed_faces',radius_mm=radius,points=pts,role_specific=False,
                    original=original['sha256'],source=digest(Path(__file__)),same_cut=True)
            dump(p/('repair-'+str(order+1)+'.json'),data)
            msg(['补强',pts,radius])
            with roots(pts,radius):execute()
            dump(s/'repair.json',data)
            if read(s/'manifest.json')['geometry_validated']:break
        if not read(s/'manifest.json')['geometry_validated']:raise ValueError('补强后未通过，重新检查造型与分型。')
    first=p/'experiments/baseline'
    if first.exists():
        original=read(first/'manifest.json')
        if read(s/'repair.json')['original']!=original['sha256']:raise ValueError('补强来源异常。')
        # Small root repairs must not remodel the surface.
        if not original['identity']==read(s/'manifest.json')['identity']:raise ValueError('磁铁位不一致。')
        with np.load(first/'projection.npz') as a,np.load(s/'projection.npz') as b:
            changed={k:np.count_nonzero(a[k]^b[k])/16. for k in qualify.VIEWS}
        dump(s/'delta.json',dict(max_allowed_mm2=55,changed_mm2=changed))
        if max(changed.values())>55:raise ValueError('补强引发明显外轮廓改变。')
    inspect_result(job,arm)
    final=review_model(job,arm,True)
    if not final['passed']:raise ValueError('装配投影偏差超限，回到工程检查。')
    return final


def spec():
    import tempfile
    from studio.slicer import configset,TEMP
    p=read(CONF/'printer.json')
    p={**p,'process':'0.12mm High Quality @BBL A1M','layer_mm':.12,'filament':'Bambu PLA Matte @BBL A1M',
       'source':{**p['source'],'material':'0.4 mm 喷嘴及哑光 PLA 为打样假设。以本机 BBL 预设试切，3 圈墙和 12% 填充。'}}
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as tmp:
        configset(tmp,p)
        p['density_g_cm3']=float(read(Path(tmp)/'filament.json')['filament_density'][0])
    return p

def validate_plates(s,profile):
    sl=read(s/'slice.json')
    if not sl['slice_ok'] or sl['printer']!=profile:raise ValueError('试切配置不符。')
    keys=[]
    for j in sl['projects']:
        path=s/'plates'/j['project']
        if path.resolve().parent!=(s/'plates').resolve() or digest(path)!=j['sha256']:raise ValueError('工程文件不匹配。')
        with zipfile.ZipFile(path) as lib:
            if any(t.lower().endswith(('.gcode','.gcode.3mf')) for t in lib.namelist()) or lib.testzip():
                raise ValueError('试制包不可含执行指令或破损文件。')
            info=json.loads(lib.read('Metadata/project_settings.config'))
            if (info['printer_settings_id']!=profile['machine'] or float(info['layer_height'])!=profile['layer_mm']
               or float(info['nozzle_diameter'][0])!=profile['nozzle_mm'] or int(info['wall_loops'])!=profile['perimeters']
               or profile['filament']!=info['filament_settings_id'][0] or info['sparse_infill_density']!=str(profile['infill_pct'])+'%'
               or float(info['filament_density'][0])!=profile['density_g_cm3']):
                raise ValueError('工程参数与试制配置不符。')
        for plate in j['plates']:
            if not plate['orientation_verified'] or plate['min_bed_edge_mm']<profile['bed_margin_mm']-.05:
                raise ValueError('排盘异常。')
            keys.extend(Path(obj['name']).stem for obj in plate['objects'])
    if sorted(keys)!=sorted(read(s/'parts.json')):raise ValueError('工程文件与整套零件不一致。')
    return sl

@contextmanager
def retry_native_plate(log):
    """Retry a Windows native process crash before the engine splits a multi-object plate.
    The desktop runs this in its own process. No changed settings or output acceptance rules.
    """
    from studio import slicer
    native=slicer.native_plate
    def one(folder,paths,output,profile=None,timeout=600):
        for attempt in range(1,6):
            try:
                result=native(folder,paths,output,profile,timeout)
                if attempt>1:
                    log.append(dict(plate=Path(output).name,attempt=attempt,ok=True,
                                    project=result['sha256'],sliced=result['sliced_sha256']))
                return result
            except RuntimeError as e:
                if '3221225477' not in str(e) and '-1073741819' not in str(e):raise
                log.append(dict(plate=Path(output).name,attempt=attempt,ok=False,exit='0xC0000005'))
                if attempt==5:raise
                msg('拓竹切片进程异常退出。忽略本次中间文件，按原设置重试当前盘。')
    try:
        slicer.native_plate=one
        yield
    finally:slicer.native_plate=native

def slice_set(job):
    s=job/'four/shell'
    inspect_result(job,'four')
    for part in (job/'four',s):
        r=read(part/'projection-audit.json')
        if not r['passed'] or r['input_proof']!=digest(job/'input-proof.json') or r['submitted']!=digest(job/'four/raw.glb'):
            raise ValueError('切片前须通过原模及实体独立回投检查。')
    p=spec()
    token=_printer.set(p);log=[]
    try:
        with retry_native_plate(log):
            engine.stage(job,'06 A1 mini 本地试切',lambda:qualify.cut_plates(job,'four'))
    finally:
        _printer.reset(token)
        if log:
            history=s/'native-retry.json'
            dump(history,(read(history) if history.exists() else [])+log)
    sl=validate_plates(s,p)
    return sl
