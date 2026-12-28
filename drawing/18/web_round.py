"""S18 controlled replay. This entry point never invokes a 3D generator."""
from __future__ import annotations
import argparse, os, sys, io, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
os.environ.update(S17_CPU_ONLY="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="4")
import flow17, produce, workshop
from studio.common import ROOT, read, dump, digest, atomic
from studio import intent_window, turn_jobs
from web_model import check_file
from PIL import Image

PAGE=Path(__file__).resolve().parent
OLD=ROOT/'drawing/17'
BASELINE=read(PAGE/'baseline.json')
CASES={'ember':'ember-crest','sprig':'sprig-b','dew':'dew-n','dew-wide':'dew-n','ember-solid':'ember-crest'}
LABELS={'01-front.png':'正面','02-right.png':'角色右侧 · 脸朝右','03-back.png':'背面','04-left.png':'角色左侧 · 脸朝左'}

def paths(key):
    code='web18-'+key
    return ROOT/'jobs'/code,ROOT/'runs'/(code+'-turn')

def reference(key):
    old=CASES[key]
    if key=='dew-wide':
        role,p,intent,_,_=reference('dew')
        return role,p,intent,PAGE/'art/dew-wide/sheet.png',None
    if key in ('ember','ember-solid'):
        return BASELINE['role'],BASELINE['persona'],OLD/'volume/calf-b/raw.png',OLD/'reserve/seat-c/sheet.png',ROOT/'runs'/(old+'-turn')
    base=ROOT/'drawing/16'
    t=next(x for x in read(base/'adjust.json')['roles'] if x['key']==key)
    p=read(OLD/'personas.json')[key]
    role=dict(title=t['title'],wish=t['wish'],story=t['design'],accents=read(OLD/'marks.json')[key],
              **{k:p[k] for k in ('voice','phrase','expression')})
    return role,p,base/'raw'/f'{key}16b.png',OLD/'cases'/old/'sheet.png',ROOT/'runs'/('turn-'+old)

def verify_inputs(key):
    d,job=paths(key)
    info=turn_jobs.current(d,True)
    if not info or not info['passed']:raise ValueError('尚无通过检查的有效画稿。')
    r=read(d/'precheck/dispatch.json')
    files=d/'precheck'/r['directory']
    if files.resolve().parent!=(d/'precheck/ready').resolve():raise ValueError('输入目录不匹配。')
    expected={x['name']:x['sha256'] for x in r['views'].values()}
    if set(expected)!=set(LABELS) or set(x.name for x in files.iterdir())!=set(LABELS):
        raise ValueError('仅应包含四张单图。')
    records=[]
    for n,label in LABELS.items():
        path=files/n
        if path.is_symlink() or digest(path)!=expected[n]:raise ValueError('图片已变更。')
        with Image.open(path) as img:
            if img.format!='PNG' or img.width!=img.height:raise ValueError('需要正方形 PNG。')
            size=list(img.size); img.verify()
        records.append(dict(file=n,slot=label,sha256=expected[n],size=size))
    role,persona,intent,sheet,old=reference(key)
    if digest(sheet)!=r['source'] or digest(intent)!=r['oblique']:raise ValueError('意向或原图已变更。')
    locked=read(d/'turn/measure/inputs.json')
    if read(job/'inputs.json')!=locked or digest(job/'four.npz')!=locked['four']:
        raise ValueError('四张单图与通过预检的稿件不一致。')
    if old and (BASELINE['controls'][CASES[key]]['inputs']!=locked or (
            (old/'inputs.json').is_file() and read(old/'inputs.json')!=locked)):
        raise ValueError('与上轮实际模型输入不一致。')
    if not old:
        from studio.turn_revision import lineage
        revision=lineage(d)[-1]
        if (revision['parent']!='web18-dew' or revision['stage']!='drawing' or
            revision['original']!=digest(reference('dew')[3]) or revision['original']==r['source']):
            raise ValueError('重绘记录不一致。')
    if digest(job/'concept.png')!=r['hero'] or digest(job/'sheet.png')!=r['ready']:
        raise ValueError('当前任务的画面与预检记录不一致。')
    if key in ('ember','ember-solid') and r['views']!=BASELINE['views']:
        raise ValueError('单图与上轮不同。')
    return files,records

def pack(key):
    d,job=paths(key)
    files,records=verify_inputs(key)
    out=d/'web'
    out.mkdir(exist_ok=True)
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w') as z:
        for rec in records:
            n=rec['file']
            z.writestr(zipfile.ZipInfo(n,(2026,1,1,0,0,0)),(files/n).read_bytes())
    target=out/(key+'-four.zip')
    atomic(target,data.getvalue())
    with zipfile.ZipFile(target) as z:
        if z.namelist()!=list(LABELS) or z.testzip() or not all(z.read(n)==(files/n).read_bytes() for n in LABELS):
            raise ValueError('交接包文件有误。')
    dump(out/'handoff.json',dict(version=1,job=d.name,baseline=CASES[key],identical_to_baseline=reference(key)[4] is not None,title=read(d/'role.json')['title'],
        source_digest=digest(d/'sheet.png'),orthos=records,excluded_45=digest(job/'concept.png'),
        directory=files.relative_to(ROOT).as_posix(),four_npz=digest(job/'four.npz'),zip_sha256=digest(target),
        purpose='web_input_only',automatic_upload=False,service='https://3d.hunyuan.tencent.com/studio/creation/model/high'))
    print(key,files,target,flush=True)
    return target

def prepare(key):
    d,job=paths(key)
    role,p,intent,sheet,_=reference(key)
    if not d.exists() and key=='dew-wide':
        from studio.turn_revision import create
        parent,_=paths('dew')
        if not parent.exists():
            try:prepare('dew')
            except ValueError:
                if not (parent/'precheck/preflight.json').exists():raise
        create(parent,d.name)
        dump(d/'persona.json',p)
    if not d.exists():
        produce.draft(d.name,role['title'],role['wish'],role['story'],
                      rounded=role.get('body_profile')=='rounded',folds=bool(role.get('center_folds')))
        dump(d/'role.json',read(d/'role.json')|role)
        dump(d/'persona.json',p)
        produce.brief(d)
    if (d/'started.json').exists() or (job/'four/raw.glb').exists():
        return pack(key)
    if any(read(d/'role.json').get(k)!=v for k,v in role.items()):
        raise ValueError('请保留原角色。')
    for stage,source in (('oblique',intent),('sheet',sheet)):
        dst=d/(stage+'.png')
        if not dst.exists():workshop.store_picture(d,stage,source)
        if digest(dst)!=digest(source):raise ValueError('请保留原图。')
        if stage=='oblique':
            if not intent_window.review_job(d)['passed'] or not turn_jobs.approved_intent(d):
                raise ValueError('意向未通过。')
    flow17.prepare(d.name,False)
    return pack(key)

def proof(key):
    d,job=paths(key)
    files,recs=verify_inputs(key)
    handoff=read(d/'web/handoff.json')
    if handoff['orthos']!=recs or handoff['four_npz']!=digest(job/'four.npz'):
        raise ValueError('上传画稿与交接记录不符。')
    return digest(d/'web/handoff.json')

def accept(key,src):
    d,job=paths(key)
    sh=proof(key)
    src=src.resolve(strict=True)
    info=check_file(src)
    # The previous replay used the words "GLB import" for local meshes too.
    # Reject known control outputs even if renamed, copied, or in another folder.
    if (job/'four/raw.inference.json').exists():
        raise ValueError('项目已发生本地推理，不能作网页对照。')
    if any(info['sha256']==v['sha256'] for v in BASELINE['controls'].values()):
        raise ValueError('不接受历史本地模型。')
    if key=='ember-solid':
        from seams import weld
        original=src
        src=d/'web/geometry.glb'
        record=weld(original,src)
        flow17.immutable(d/'web/geometry.weld.json',record)
    for path in (ROOT/'runs').rglob('raw.glb'):
        if job in path.parents or path.stat().st_size!=info['bytes']:continue
        if key=='ember-solid' and path==paths('ember')[1]/'four/raw.glb':continue
        if digest(path)==info['sha256']:raise ValueError('原模已用于另一任务。')
    for path in (ROOT/'runs').rglob('raw.inference.json'):
        if read(path).get('glb_sha256')==info['sha256']:raise ValueError('不接受历史本地模型。')
    if key=='ember-solid':
        # Keep the textured file for UV transfer even if the operator never
        # ran the earlier unmerged diagnostic or moves their Downloads folder.
        destination=d/'web/original.glb'
        if destination.exists() and digest(destination)!=info['sha256']:
            raise ValueError('工作目录已有另一份原模。')
        if not destination.exists():atomic(destination,original.read_bytes())
        if check_file(destination)!=info:raise ValueError('原模在交接期间变化。')
    rec=dict(source=check_file(src),handoff_sha256=sh,operator_import=True,provider_attested=False)
    if key=='ember-solid':rec.update(original=info,weld=record)
    flow17.immutable(d/'web/file.json',rec)
    reviewed=flow17.execute(d.name,action='model',external=src)
    print('模型复核',reviewed['passed'],reviewed['errors'])
    # Render the actual imported mesh in the same five cameras as the control.
    import render_raw
    render_raw.make(job,'four','intent45,front,back,left,right',840)
    return reviewed['passed']

def build(key):
    d,job=paths(key)
    sha=proof(key)
    rec=read(d/'web/file.json')
    if sha!=rec['handoff_sha256'] or flow17.origin(job,'four',False)!='import':
        raise ValueError('仅可使用与交接记录一致的外部原模。')
    from studio.web_geometry import validate
    validate(job/'four',rec['source']['sha256'])
    if not read(d/'model-state.json')['passed']:raise ValueError('原模未通过，暂不制壳。')
    answer=flow17.execute(d.name,action='build')
    print('制壳复核',answer['passed'],answer.get('errors',[]))
    return answer['passed']

def main():
    c=argparse.ArgumentParser(description=__doc__)
    c.add_argument('action',choices=('prepare','pack','accept','build'))
    c.add_argument('case',choices=tuple(CASES))
    c.add_argument('--glb',type=Path)
    a=c.parse_args()
    if (a.action=='accept')!=bool(a.glb):c.error('仅 accept 步骤需要 --glb。')
    if a.action=='accept':return 0 if accept(a.case,a.glb) else 2
    return 0 if {'prepare':prepare,'pack':pack,'build':build}[a.action](a.case) else 2
if __name__=='__main__':sys.exit(main())
