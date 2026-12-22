"""Local Bambu Studio CLI smoke slicing. Never connects to a printer."""
from .common import *
import zipfile, re, xml.etree.ElementTree as et, tempfile

def configset(directory,profile=None):
    p=profile or cfg()
    db=Path(exe('bambu')).parent/'resources/profiles/BBL'
    if not db.exists():
        path=cfg('local').get('machine_fallback_profiles')
        if not path or not Path(path).is_dir():raise FileNotFoundError('Bambu Studio 的 BBL 配置库未找到，请检查 config/local.json')
        db=Path(path)
    index={path.stem:path for path in db.rglob('*.json')}
    def flat(name,stack=()):
        if name in stack:raise ValueError('循环继承 '+name)
        j=read(index[name]);parent=j.pop('inherits',None);includes=j.pop('include',[])
        z=flat(parent,stack+(name,)) if parent else {}
        for child in includes:z.update(flat(child,stack+(name,)))
        z.update(j)
        return z
    mach,proc,pla=[flat(p[x]) for x in ['machine','process','filament']]
    assert [float(a) for a in mach['nozzle_diameter']]==[p['nozzle_mm']]
    points=np.array([x.split('x') for x in mach['printable_area']],dtype=float)
    if not np.allclose(np.r_[np.ptp(points,axis=0),float(mach['printable_height'])],p['bed_mm']):raise ValueError('机型成形空间与参数不一致')
    proc.update(curr_bed_type=p["bed_type"],sparse_infill_density=str(p['infill_pct'])+'%',wall_loops=str(p['perimeters']),
                layer_height=str(p['layer_mm']),enable_support='1' if p['supports'] else '0',
                support_type='normal(auto)',support_threshold_angle='30',
                support_on_build_plate_only='0',brim_type=profile.get('brim_type','no_brim') if profile else 'no_brim',brim_width='3',skirt_loops='0')
    for prop,obj in [('printer_settings_id',mach),('print_settings_id',proc),('filament_settings_id',pla)]:
        obj[prop]=[obj['name']] if obj==pla else obj['name']
        obj['from']='system'
    pla['filament_colour']=['#EAE3D7']
    if directory is not None:
        for path,obj in [('machine.json',mach),('process.json',proc),('filament.json',pla)]:dump(Path(directory)/path,obj)
    return signature([mach,proc,pla])

def launch(folder,models,arrange='1',timeout=480):
    folder=Path(folder).resolve()
    tmp=TEMP/'slicing'
    for p in [tmp/'roaming',tmp/'local',tmp/'user']:p.mkdir(exist_ok=True,parents=True)
    env={'APPDATA':str(tmp/'roaming'),'LOCALAPPDATA':str(tmp/'local'),'USERPROFILE':str(tmp/'user')}
    args=[exe('bambu'),'--debug','2','--arrange',arrange,
         '--load-settings','machine.json;process.json','--load-filaments','filament.json',
         '--slice','0','--export-3mf','sliced.3mf',*models]
    result=run(args,where=folder,env=env,timeout=timeout,log=folder/'bambu.log')
    return folder/'sliced.3mf'

if __name__=='__main__':
    import trimesh
    folder=TEMP/('slice-pilot-'+uuid.uuid4().hex[:6])
    folder.mkdir(exist_ok=True)
    print(folder)
    configset(folder)
    obj=trimesh.creation.box([10,10,10])
    obj.export(folder/'sample.stl')
    try:print(launch(folder,['sample.stl'],timeout=75))
    finally:print([(f.name,f.stat().st_size) for f in folder.iterdir()])

def run_slice(cmd,folder,env,timeout,grace=8.0):
    """Allow a hung CLI to finish only if a *new*, complete slice exists.
    The native_plate reader still has to verify part IDs, settings and G-code.
    No process other than our own command can be ended here.
    """
    fp=folder/'result.json'
    out=folder/'sliced.3mf'
    for p in (fp,out):p.unlink(missing_ok=True)
    log=folder/'slice.log'
    environ={**os.environ,'PYTHONUTF8':'1','TEMP':str(TEMP/'tmp'),'TMP':str(TEMP/'tmp'),**env}
    start=time.monotonic();last=None;changed=start
    recovered=False
    with log.open('wb') as stream,subprocess.Popen(list(map(str,cmd)),cwd=folder,env=environ,
            stdout=stream,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as proc:
        try:
            while proc.poll() is None:
                now=time.monotonic()
                current=None
                try:current=tuple((f.stat().st_mtime_ns,f.stat().st_size) for f in (fp,out))
                except OSError:pass
                if last!=current:last,changed=current,now
                if current and now-changed>=grace:
                    changed=now
                    try:
                        report=read(fp)
                        if report.get('return_code')==0 and report.get('sliced_plates'):
                            with zipfile.ZipFile(out) as z:
                                members=set(z.namelist())
                                complete={'Metadata/project_settings.config','Metadata/slice_info.config'}
                                for row in report['sliced_plates']:
                                    complete.update('Metadata/plate_'+str(row['id'])+ext for ext in ('.gcode','.json'))
                                if complete<=members and not z.testzip() and proc.poll() is None:
                                    proc.terminate();recovered=True
                                    break
                    except (OSError,KeyError,ValueError,zipfile.BadZipFile):pass
                if now-start>=timeout:raise subprocess.TimeoutExpired(cmd,timeout)
                try:proc.wait(timeout=min(.25,max(.02,grace*.3)))
                except subprocess.TimeoutExpired:pass
            if recovered:
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
        finally:
            if proc.poll() is None:proc.kill();proc.wait()
        if proc.returncode and not recovered:
            raise RuntimeError('切片程序未成功退出 '+str(proc.returncode))
    if recovered:msg('切片文件完整，已结束无响应的本次切片进程，继续独立核验')
    return recovered

def native_plate(folder,paths,output,profile=None,timeout=600):
    """Create editable native Bambu project, reopen that project to independently slice it."""
    profile=profile or cfg()
    folder=Path(folder).resolve();folder.mkdir(exist_ok=True,parents=True)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    configset(folder,profile)
    for f in paths:
        shutil.copyfile(f,folder/f.name)
    tmp=TEMP/'slicing'
    env={k:str(tmp/j) for k,j in zip(['APPDATA','LOCALAPPDATA','USERPROFILE'],['roaming','local','user'])}
    for d in env.values():Path(d).mkdir(parents=True,exist_ok=True)
    filenames=[f.name for f in paths]
    cmd=[exe('bambu'),'--debug','2','--curr-bed-type',profile['bed_type'],'--arrange','1',
         '--load-settings','machine.json;process.json','--load-filaments','filament.json',
         '--export-3mf','project.3mf',*filenames]
    for f in ['project.3mf','sliced.3mf','result.json']:(folder/f).unlink(missing_ok=True)
    try:
        run(cmd,where=folder,env=env,timeout=timeout,log=folder/'prepare.log')
        with zipfile.ZipFile(folder/'project.3mf') as project:
            if any(name.endswith('.gcode') for name in project.namelist()):raise ValueError('工程包意外包含可执行的打印代码')
            settings=json.loads(project.read('Metadata/project_settings.config'))
            if settings.get('printer_settings_id')!=profile['machine']:raise ValueError('3MF 机型错误')
        recovered=run_slice([exe('bambu'),'--debug','2','--slice','0','--export-3mf','sliced.3mf','project.3mf'],folder,env,timeout)
    except Exception as e:
        detail=read(folder/'result.json').get('error_string','') if (folder/'result.json').exists() else ''
        raise RuntimeError(str(e)+' '+detail) from e
    report=read(folder/'result.json')
    if report['return_code'] or not report.get('sliced_plates'):raise ValueError(report.get('error_string','没有可打印盘'))
    if len(report['sliced_plates'])!=1:raise ValueError('请为每个工程分配独立打印盘')
    expected=sorted(filenames)
    found=sorted([o['name'] for p in report['sliced_plates'] for o in p['objects']])
    if expected!=found:raise ValueError(f'切片件数或名称有差异。预计 {expected}，实际 {found}')
    records=[]
    with zipfile.ZipFile(folder/'sliced.3mf') as z:
        if z.testzip():raise ValueError('切片结果校验和不匹配')
        settings=json.loads(z.read('Metadata/project_settings.config'))
        if settings.get('printer_settings_id')!=profile['machine'] or float(settings['nozzle_diameter'][0])!=profile['nozzle_mm'] or settings.get('curr_bed_type')!=profile['bed_type']:
            raise ValueError('回读切片的机型、喷嘴或热床不匹配 '+str(settings.get('curr_bed_type')))
        if settings['filament_settings_id'][0]!=profile['filament'] or not np.isclose(float(settings['layer_height']),profile['layer_mm']):
            raise ValueError('材料或层高与设定不一致')
        xml=et.fromstring(z.read('Metadata/slice_info.config'))
        for p in report['sliced_plates']:
            plateid=p['id']
            m=next(a for a in xml.findall('plate') if a.find("metadata[@key='index']").get('value')==str(plateid))
            meta={t.get('key'):t.get('value') for t in m.findall('metadata')}
            warnings=[x.attrib for x in m.findall('warning')]
            if meta.get('outside')!='false' or any(t.get('skipped')=='true' for t in m.findall('object')):raise ValueError('存在未切片或越界物件')
            g=z.read(f'Metadata/plate_{plateid}.gcode').decode('utf8','replace')
            if g.count('; CHANGE_LAYER')<1 or not re.search(r'(?m)^G1 [^;\n]*E[0-9]',g):raise ValueError('未生成有效挤出路径')
            fn=json.loads(z.read(f'Metadata/plate_{plateid}.json'))
            loX,loY,hiX,hiY=fn['bbox_all']
            margins=[loX,loY,profile['bed_mm'][0]-hiX,profile['bed_mm'][1]-hiY]
            if min(margins)<-.01:raise ValueError('首层越界')
            from .plate_fit import bounds,extrusion
            bed=np.asarray(profile['bed_mm'])
            actual=bounds(z,bed)
            lines=extrusion(g,bed)
            assert len(p['objects'])==actual['obj_count']
            margins.extend([actual['margin_mm'],lines['centreline_margin_mm']-.55])
            for o in p['objects']:
                a=o['bbox']
                if a['height']>profile['bed_mm'][2]+.001 or abs(a['z'])>.05:raise ValueError('高度或贴床异常')
            if min(margins)<profile['bed_margin_mm']-.05:raise ValueError('排盘边距需增加 '+str(min(margins)))
            # G-code is examined locally. It never enters the user-facing trial archive.
            w=sum(f['total_used_g'] for f in p['filaments'])
            records.append(dict(id=plateid,objects=p['objects'],seconds=round(p['total_predication']),
                support_seconds=round(sum(v for k,v in p['feature_type_times'].items() if 'Support' in k)),
                grams=round(w,2),layers=g.count('; CHANGE_LAYER'),min_bed_edge_mm=round(min(margins),3),
                warnings=warnings,message=p.get('warning_message',''),printer=settings['printer_settings_id'],bed=settings.get('curr_bed_type'),
                version=g.splitlines()[1].strip('; '),filament=profile['filament'],layer_mm=profile['layer_mm'],
                orientation_verified=True,first_layer=fn['bbox_all'],rigid_xyz=actual,extrusion_bounds=lines))
    shutil.copyfile(folder/'project.3mf',output)
    return dict(project=output.name,sha256=digest(output),sliced_sha256=digest(folder/'sliced.3mf'),exit_recovered=recovered,plates=records,grams=round(sum(x['grams'] for x in records),2),seconds=sum(x['seconds'] for x in records))

def plate_groups(files):
    keys=list(files)
    if any('coupon' in k for k in keys):return {'00-calibration':keys}
    return {'01-head-front':[k for k in keys if k=='head_front'],
            '01-head-back':[k for k in keys if k=='head_back'],
            '02-body':[k for k in keys if k.startswith(('body_','pin_'))]}
def manufacture(folder,files):
    folder=Path(folder)
    profiles=cfg(); records=[]
    preset_hash=configset(None,profiles)
    def plate(name,keys):
        paths=[files[k] for k in keys]
        sig=signature([[(k,digest(files[k])) for k in keys],profiles,preset_hash,digest(ROOT/'studio/slicer.py'),digest(ROOT/'studio/plate_fit.py'),digest(exe('bambu'))])[:18]
        wd=TEMP/'bambu'/sig
        z=wd/'verified.json'
        out=folder/'plates'/(name+'.3mf')
        out.parent.mkdir(exist_ok=True,parents=True)
        try:
            if (z.exists() and (wd/'project.3mf').is_file() and (wd/'sliced.3mf').is_file() and
                digest(wd/'project.3mf')==read(z)['sha256'] and
                digest(wd/'sliced.3mf')==read(z).get('sliced_sha256')):
                record=read(z);shutil.copyfile(wd/'project.3mf',out);record['project']=out.name
            else:
                z.unlink(missing_ok=True)
                record=native_plate(wd,paths,out,{**profiles, "brim_type":"outer_only" if any(k.startswith("pin_") for k in keys) else "no_brim"})
                dump(z,record)
            msg(f'{name} · {record["grams"]:.2f} g · {record["seconds"]/60:.1f} min')
            records.append(record)
        except Exception:
            if len(keys)>1 and name.startswith(('01-','02-')):
                for i,key in enumerate(keys):plate(name+'-'+str(i+1),[key])
            else:raise
    for name,keys in plate_groups(files).items():
        if keys:plate(name,keys)
    report=dict(printer=profiles,preset_sha256=preset_hash,projects=records,plates=sum(len(x['plates']) for x in records),slice_ok=True,
              total_grams=round(sum(x['grams'] for x in records),2),total_seconds=sum(x['seconds'] for x in records),
              note='拓竹切片器估算，含支撑和起始流程。打印件需拆除支撑再称量。3MF 可编辑，未发送到打印机。')
    dump(folder/'slice.json',report)
    return report
