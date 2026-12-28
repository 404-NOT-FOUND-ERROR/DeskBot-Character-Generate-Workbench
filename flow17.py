"""One approved concept -> validated angles -> model(s) -> projection gates -> engineering.
No network, printing, browser, or agent. Use --study for the archived 16→17 cases.
"""
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='4')
from pathlib import Path
import sys, argparse, shutil, time, traceback
from studio.common import ROOT,dump,read,digest,atomic,signature,safe_id
from studio.turn_identity import gate,BASE,LIMITS,refs,policy
import run as frozen

def paths(name,study):
    name=safe_id(name)
    if study:
        split=name.split('-')[0]
        lab=ROOT/'drawing/16'; info=read(lab/'adjust.json')
        role=next(t for t in info['roles'] if t['key']==split)
        rules=read(BASE/'marks.json')[split];d=BASE/'cases'/name
        job=ROOT/'runs'/('turn-'+name)
        hero=lab/'art'/(split+'.png')
        oblique=lab/'raw'/f'{split}16b.png'
        source=d/'sheet.png'; dst=d/'audit'
    else:
        d=ROOT/'jobs'/name;job=ROOT/'runs'/(name+'-turn')
        source=d/'sheet.png';dst=d/'turn'
        oblique=d/'oblique.png';hero=None
        role=read(d/'role.json');rules=role.get('accents',[])
    return d,job,dst,source,oblique,hero,role,rules

def check(name,study=False):
    d,job,dst,source,oblique,hero,role,rules=paths(name,study)
    if study:
        req=read(d/'request.json')
        if req['role']!=role['key']:raise ValueError('角色记录不一致')
        logs={}
        for ref in req['refs']:
            p=(ROOT/ref).resolve()
            if not p.is_relative_to(ROOT):raise ValueError('参考文件路径越界')
            logs[ref]=digest(p)
        record=dict(request=digest(d/'request.json'),refs=logs,sheet=digest(source))
        immutable(d/'generation.json',record)
        verdict=gate(source,oblique,dst,rules,hero=hero)
    else:
        from studio.turn_jobs import public_check
        verdict=public_check(d,gate,rules)
    print(name,verdict['route'],verdict['errors'],flush=True)
    return verdict

def immutable(path,record):
    if path.exists():
        if signature(read(path))!=signature(record):raise ValueError('来源变动，创建新稿号以保留历史。'+str(path.name))
    else:dump(path,record)
def copy_same(src,target):
    if target.exists():
        if digest(src)!=digest(target):raise ValueError('与先前版本不一致。'+str(target.name))
    else:atomic(target,src.read_bytes())

def canonical_role(r):
    data={k:r.get(k,'') for k in ['title','wish','voice','expression','phrase','life']}|{'story':r.get('story') or r.get('design','')}
    if r.get('center_folds'):data['center_folds']=True
    if r.get('upper_check')=='paired-v1':data['upper_check']='paired-v1'
    return data

def prepare(name,study):
    if not __debug__:raise ValueError('核验需启用 Python 断言')
    from pipeline_v3 import protocol,LOCK3
    if protocol()!=read(LOCK3)['protocol']:raise ValueError('制壳基准变化')
    d,job,dst,source,oblique,hero,role,rules=paths(name,study)
    rec=check(name,study)
    if not rec['passed'] or rec['route']!='model':raise ValueError('二维拦截，未调用混元。')
    job.mkdir(parents=True,exist_ok=True)
    immutable(job/'input-proof.json',dict(policy=policy,source=rec['source'],oblique=digest(oblique),
        plate=refs(),ready=rec['ready'],intent=rec['hero_sha256'],rules=signature(rules),limits=signature(LIMITS)))
    immutable(job/'role.json',canonical_role(role))
    copy_same(dst/rec['output'],job/'sheet.png')
    copy_same(dst/'intent-proof.png',job/'concept.png')
    if digest(job/'concept.png')!=rec['hero_sha256'] or digest(job/'sheet.png')!=rec['ready']:
        raise ValueError('输入校验失败。')
    frozen.stage(job,'01 原机四视复核',lambda:frozen.prepare(job))
    if read(job/'inputs.json')!=read(dst/'measure/inputs.json'):
        raise ValueError('混元输入与通过预检的画稿不一致。')
    return job

def attach_glb(job,src):
    """Record import provenance separately. The remote service is never implicitly trusted."""
    from web_model import check_file
    src=Path(src)
    p=job/'four'; p.mkdir(exist_ok=True)
    if (p/'raw.inference.json').exists():raise ValueError('切换来源请新建编号。')
    info=check_file(src)
    immutable(p/'import.json',dict(**info,proof=digest(job/'input-proof.json'),views=digest(job/'four.npz')))
    copy_same(src,p/'raw.glb')

def origin(job,arm,generate):
    """A review cannot start a new inference even with missing or partial cached results."""
    from web_model import check_file
    p=job/arm;raw=p/'raw.glb'
    if arm not in ('one','four'):raise ValueError('未知视图组合。')
    if (p/'import.json').exists():
        if arm!='four' or (p/'raw.inference.json').exists():raise ValueError('原模来源冲突。')
        immutable(p/'import.json',dict(**check_file(raw),proof=digest(job/'input-proof.json'),views=digest(job/'four.npz')))
        return 'import'
    if not raw.exists():
        if not generate:raise ValueError('没有原模，请先执行 model 或导入 GLB。')
        frozen.stage(job,'02 本地混元 '+arm,lambda:frozen.infer(job,arm))
    meta=read(p/'raw.inference.json')
    expected=['front'] if arm=='one' else ['front','left','back','right']
    if not (meta.get('local') and meta.get('view_names')==expected and
            meta['image_input']==read(job/'inputs.json')[arm]==digest(job/(arm+'.npz'))
            and meta['glb_sha256']==digest(raw) and meta.get('model')=='Tencent Hunyuan3D-2mv'
            and meta.get('model_sha256')=='d36f5881bcdc56726b73e517cd444c13c60732431622da7268145355c8d38e9c'
            and meta.get('revision')=='3a761b539b29fe4ff64714813aa9560fd66f5de0'
            and all(meta[k]==frozen.ENGINE_CFG[k] for k in ['seed','steps','resolution','guidance'])):
        raise ValueError('原模、生成设置或实际送入的视图不一致。')
    return 'local'

def confirm_fit(job,arm):
    """Deterministically re-fit from the raw GLB. Never replace the fit under a made shell."""
    from studio.common import TEMP
    from alignment import align
    import tempfile
    p=job/arm
    with tempfile.TemporaryDirectory(dir=TEMP/'tmp') as path:
        fit=Path(path)
        align(job,arm,out=fit,rawfile=p/'raw.glb')
        for f in ['fit.json','aligned.glb','aligned.npz','raw_maps.npz']:
            copy_same(fit/f,p/f)

def model_review(job,arm='four',generate=False):
    from studio.reprojection import review_model
    provider=origin(job,arm,generate)
    frozen.stage(job,'03 对位复算 '+arm,lambda:confirm_fit(job,arm))
    rec=review_model(job,arm)
    if rec['passed']:
        note='原模通过回投，可以开始制壳。' if arm=='four' else '单图仅用于对照。'
    else:
        note='停止制壳。回到 45° 原意向和四面原稿，核对深度、额前造型、标志物与白缝。\n'+'\n'.join(rec['errors'])
        worst=min(rec['orthos'],key=lambda k:rec['orthos'][k]['iou'])
        from studio.turnaround import LABEL
        note+=f"\n最低重合视图为{LABEL[worst]}，重合度 {rec['worst']:.1%}。"
        if rec['holdout']['oblique_iou']<.78:
            note+='\n请优先核对斜侧透视中的额发前伸量、头宽与纵深，再分别检查两个侧面。'
        if provider=='import':note+='\n同时确认下载的 GLB 是否确实对应本次四张参考图。'
    from studio.turn_evidence import trace_page,feedback
    if not rec['passed'] and (advice:=feedback(rec)):note+='\n'+advice
    atomic(job/arm/'revision-brief.txt',note)
    trace_page(job/arm,rec,note)
    return rec

def started(name,job,external=None):
    d=ROOT/'jobs'/name
    from studio.turn_jobs import current
    status=current(d,True)
    if not status or not status['passed']:raise ValueError('画稿复核已失效。')
    prev=d/'started.json'
    sh=read(prev).get('external_sha256') if prev.exists() else None
    if external:
        from web_model import check_file
        sh=check_file(external)['sha256']
    immutable(prev,dict(code=name,artwork=status['sha256'],oblique=status['oblique'],proof=digest(job/'input-proof.json'),
        role=digest(d/'role.json'),external_sha256=sh,workflow=policy))
    if sh and not external and not (job/'four/import.json').exists():raise ValueError('请继续导入原先选定的 GLB。')
    if not external and sh:
        from studio.web_geometry import validate
        validate(job/'four',sh)
    if not sh and (job/'four/import.json').exists():raise ValueError('原模来源与本次任务不符。')

def execute(name,study=False,action='all',external=None,compare=False,render=True,mode='auto',local=False):
    if action=='check':return check(name,study)
    if action not in ('model','pair','review','build','bundle','all'):raise ValueError('无此步骤。')
    if (study or action in ('pair','review','bundle')) and external:raise ValueError('请新开任务后导入模型。')
    if mode not in ('auto','plain','contour','archive17'):raise ValueError('请选择 auto、plain、contour 或 archive17。')
    d,base,dst,*_=paths(name,study)
    if not study and (d/'result.json').exists():raise ValueError('该版本已归档，请复制愿望另开编号。')
    job=prepare(name,study)
    from studio.reprojection import review_model
    if external and (local or compare):
        raise ValueError('导入文件和本地对照应分别建档。')
    if action in ('model','all') and not (study or external or local or (job/'four/raw.glb').is_file()):
        raise ValueError('请导入与本轮通过的四张图对应的 GLB。上传图在 precheck/ready 下。')
    if external:
        from studio.web_geometry import receive,validate
        from web_model import check_file
        if (d/'started.json').exists() and read(d/'started.json').get('external_sha256')!=check_file(external)['sha256']:
            raise ValueError('已有其他模型，请保留原任务，另开编号。')
        source=receive(job/'four',external)
    if not study and (action in ('model','all','pair') or external or (job/'four/raw.glb').exists()):
        started(name,job,external)
    if external:
        attach_glb(job,source)
        validate(job/'four',read(d/'started.json')['external_sha256'])
    if action=='pair':
        from studio.turn_split import build as segmented
        pair=segmented(job)
        val=review_model(pair)
        from studio.turn_evidence import trace_page
        trace_page(pair/'four',val,'头身分开生成的对照试验。')
        return val
    allow=action in ('model','all') and not external and (study or local)
    rec=model_review(job,'four',generate=allow)
    if compare:model_review(job,'one',generate=allow)
    if not study:
        for f in ['revision-brief.txt','projection-review.html','projection-audit.json']:
            atomic(d/'precheck'/f,(job/'four'/f).read_bytes())
        dump(d/'model-state.json',dict(passed=rec['passed'],route=rec['route'],errors=rec['errors'],source=rec['submitted'],
            sheet=read(job/'input-proof.json')['source'],note_sha256=digest(d/'precheck/revision-brief.txt'),
            evidence_sha256=digest(d/'precheck/projection-audit.json')))
    if action in ('model','review') or not rec['passed']:return rec
    from studio.turn_release import finish
    from studio.turn_revision import NoPassingGeometry,record_geometry
    try:return finish(job,d,name,study,mode,render,existing_only=action=='bundle')
    except NoPassingGeometry:
        if study:raise
        result=record_geometry(d,job,rec)
        print('制壳退回',result['errors'],flush=True)
        return result

def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['check','model','pair','review','build','bundle','all'])
    cli.add_argument('code')
    cli.add_argument('--study',action='store_true')
    cli.add_argument('--compare',action='store_true')
    cli.add_argument('--no-render',action='store_true')
    cli.add_argument('--import-glb',type=Path)
    cli.add_argument('--local',action='store_true',help='明确选择本机 2mv 对照试验')
    cli.add_argument('--mode',default='auto',choices=['plain','contour','auto','archive17'],help='archive17 仅用于复现上一轮的工艺对照')
    opt=cli.parse_args(argv)
    r=execute(opt.code,opt.study,opt.action,opt.import_glb,opt.compare,not opt.no_render,opt.mode,local=opt.local)
    return 0 if r['passed'] else 2

if __name__=='__main__':
    sys.exit(main())
