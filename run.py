"""One new outfit per folder. No interactive modelling or per-outfit coordinates."""
from pathlib import Path
import argparse,datetime,zipfile,traceback,sys,os,gc
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='4'
from studio.common import *
RULE=cfg('rules'); ENGINE_CFG=RULE['generation']
LOCK=ROOT/'audit/protocol-v1.json'
def timestamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def files():
    names=['run.py','interface.py','measure.py','alignment.py','make_shell.py','qualify.py','sight.py','audit_parts.py','engine/local.py',
        'tools/levelset.py','tools/mesh_audit.py','config/printer.json','config/rules.json','config/history.json','guides/S17.png','guides/anchors.json']
    names+=['studio/'+n+'.py' for n in ('common','solid','core','design','mechanics','layout','ornaments','checks','printing','slicer','plate_fit','loadcase')]
    names+=['assets/'+p.name for p in sorted(ASSETS.iterdir()) if p.suffix in ('.npz','.json')]
    return {n:digest(ROOT/n) for n in names}
def freeze():
    if LOCK.exists():raise ValueError('首轮规则已经冻结，不允许覆盖')
    f=files()
    with zipfile.ZipFile(LOCK.with_suffix('.zip'),'x',compression=zipfile.ZIP_DEFLATED) as z:
        for name in f:z.write(ROOT/name,name)
    dump(LOCK,dict(at_utc=timestamp(),rule=RULE,files=f,snapshot=digest(LOCK.with_suffix('.zip')),id=signature(f)))
    print('protocol',signature(f))
def verify():
    p=read(LOCK); now=files()
    if p['files']!=now or p['id']!=signature(now) or p['snapshot']!=digest(LOCK.with_suffix('.zip')):
        raise ValueError('冻结后规则或程序发生改变 '+str([n for n in now if now[n]!=p['files'].get(n)]))
    return p['id']
def stage(folder,label,fun):
    t=time.monotonic()
    log=folder/'execution.jsonl'
    def record(msg,error=None):
        with log.open('a',encoding='utf8') as f:f.write(json.dumps(dict(at=timestamp(),stage=label,status=msg,seconds=round(time.monotonic()-t,3),error=error),ensure_ascii=False)+'\n')
    record('start');msg(label)
    try:res=fun()
    except Exception as e:
        record('failed',str(e));raise
    record('done')
    return res
def infer(d,arm):
    p=d/arm;p.mkdir(exist_ok=True)
    source=d/f'{arm}.npz';raw=p/'raw.glb';meta=raw.with_suffix('.inference.json')
    ip=read(d/'inputs.json')[arm]
    if digest(source)!=ip or not read(d/'preflight.json')['passed']:raise ValueError('视图包不匹配')
    expected=list(np.load(source).files)
    assert expected==(['front'] if arm=='one' else RULE['views'])
    c=ENGINE_CFG
    def valid():
        if not raw.exists() or not meta.exists():return False
        j=read(meta)
        return j['image_input']==ip and j['glb_sha256']==digest(raw) and j['view_names']==expected and all(c[k]==j[k] for k in ['seed','steps','resolution','guidance'])
    if not valid():
        if raw.exists():raise ValueError('已有原模不匹配，不会覆盖')
        eng=Path(os.getenv('DESKBOT_ENGINE_ROOT',cfg('local')['engine'])).resolve()
        cmd=[eng/'Scripts/python.exe','-u',ROOT/'engine/local.py',source,raw,'--steps',c['steps'],'--resolution',c['resolution'],'--seed',c['seed'],'--scale',c['guidance']]
        run(cmd,env={'DESKBOT_ENGINE_ROOT':str(eng)},log=p/'inference.log',timeout=2700)
        if not valid():raise ValueError('混元原模未验证')
    return read(meta)
def prepare(folder):
    from measure import measure
    p=folder/'sheet.png'
    src=p if p.is_file() else folder/'input'
    h=digest(src) if src.is_file() else signature({k:digest(src/(k+'.png')) for k in RULE['views']})
    tag=folder/'start.json';prot=verify()
    if tag.exists():
        prev=read(tag)
        assert prev['protocol']==prot and prev['inputs']==h,'换图请新建目录，保留上一轮轨迹'
    else:dump(tag,dict(at=timestamp(),protocol=prot,inputs=h))
    r=measure(src,folder)
    if not r['passed']:raise ValueError('本轮预检未通过，退回画图环节 '+str(r['errors']))
def process(root,op='all'):
    d=Path(root).resolve()
    assert d.is_relative_to(ROOT/'runs') and d!=ROOT/'runs'
    if not __debug__:raise RuntimeError('请勿禁用断言')
    assert not set(read(d/'role.json'))-{'title','wish','story','voice','expression','phrase','life','palette_notes'}
    verify()
    stage(d,'01 视图检查',lambda:prepare(d))
    if op=='check':return
    for arm in ENGINE_CFG['arms']:
        stage(d,'02 混元 '+arm,lambda:infer(d,arm))
    from alignment import align
    metrics={}
    for arm in ENGINE_CFG['arms']:
        metrics[arm]=stage(d,'03 原模投影 '+arm,lambda:align(d,arm))
        gc.collect()
    arm=RULE['release']['selection']
    dump(d/'comparison.json',dict(production_arm=arm,constant=ENGINE_CFG,reports=metrics))
    if not metrics[arm]['passed']:raise ValueError('四视图原模未通过比对，停止制造')
    if op=='align':return
    from make_shell import engineering
    from qualify import check,cut_plates
    stage(d,'04 统一制壳',lambda:engineering(d,arm));gc.collect()
    stage(d,'05 制造验证',lambda:check(d,arm));gc.collect()
    if op=='geometry':return
    stage(d,'06 本机试切',lambda:cut_plates(d,arm))
    verify()
    f=d/arm/'shell'
    dump(d/'trace.json',dict(protocol=verify(),at=timestamp(),last_stage='slice',physical=False,manual_geometry=False,
        source=read(d/'start.json'),raw={k:read(d/k/'raw.inference.json')['glb_sha256'] for k in ENGINE_CFG['arms']},
        stl=read(f/'manifest.json')['sha256'],plates={q['project']:q['sha256'] for q in read(f/'slice.json')['projects']}))
    msg('完成数字试切，未发送打印机')
if __name__=='__main__':
    args=argparse.ArgumentParser();args.add_argument('stage',choices=['freeze','verify','check','align','geometry','all']);args.add_argument('folder',nargs='?')
    opt=args.parse_args()
    if opt.stage=='freeze':freeze()
    elif opt.stage=='verify':print(verify())
    else:process(opt.folder,opt.stage)
