"""Return 3D observations to the next four-view prompt, without editing user work.
Only measurements supported by the current job's input are included. No model calls.
"""
from pathlib import Path
from contextlib import contextmanager
from studio.common import read,dump,digest,atomic
import json

def observe(run):
    folder=Path(run)
    where=folder/'four';shell=where/'shell'
    def value(d,name):
        return read(d/name) if (d/name).is_file() else {}
    evidence={}
    if (folder/'execution.jsonl').is_file():
        # Last completed or failed stage. Old failures need not persist after a successful retry.
        finished=[]
        for line in (folder/'execution.jsonl').read_text(encoding='utf8').splitlines():
            row=json.loads(line)
            if row.get('status') in ['done','failed']:finished.append(row)
        if finished and finished[-1]['status']=='failed':
            failure=finished[-1]
            evidence['failed_at']=failure['stage']
            error=str(failure.get('error',''))
            if '断开的连通体' in error or '碎片' in error:
                evidence['disconnect']=next((k for k in ['body_front','head_front','body_back','head_back','body','head'] if k in error),'part')
    fit=value(where,'fit.json')
    if fit and (where/'raw.glb').is_file() and fit['source_sha256']!=digest(where/'raw.glb'):
        raise ValueError('原模来源不一致，不能给出改稿建议')
    if fit:evidence['reprojection']=fit['comparison']['silhouette']
    opt=value(where,'optical-fit.json') or value(where,'optical-preview.json')
    if opt:
        evidence['plane']={k:opt[k] for k in ['tilt_fit_deg','center_y_offset_mm','drive_mm']}
    f=value(shell,'fidelity.json');m=value(shell,'manifest.json')
    if f:
        evidence.update(exterior_iou=f['raw_to_assembly_avg'],target=f['target_to_assembly']['silhouette'],outline_passed=f['passed'])
    if 'min_wall_sample_mm' in m:
        evidence['wall']=m['min_wall_sample_mm']
        evidence['nominal']=m['printer']['minimum_skin_mm']
    if 'geometry_validated' in m:evidence['geometry_passed']=m['geometry_validated']
    s=value(shell,'sight.json')
    if s:evidence['optics_passed']=s['ok']
    r=value(shell,'report.json')
    if r and r.get('errors'):
        evidence['errors']=r['errors']
    return evidence

def explain(e):
    feedback=[]
    key=e.get('disconnect')
    if key:
        label={'body_front':'衣身前片','body_back':'衣身后片','head_front':'头套前片','head_back':'头套后片','body':'衣身','head':'头套','part':'外壳'}[key]
        feedback.append(f'{label}分件后出现脱离主体的部分。把顶饰、翻边或叶片的窄根放宽，与邻近主体自然连成一体。左右侧视同步补足根部，避免只靠一点相接。')
    if e.get('wall',float('inf'))<e.get('nominal',0):
        feedback.append('抽样最小壁厚 %.2f 毫米，低于 %.2f 毫米。将窄边、深槽与薄尖改成宽根圆边。保持开窗不动，向外补充包裹厚度。'%(e['wall'],e['nominal']))
    if e.get('optics_passed') is False:
        feedback.append('视线或功能通道没有通过检查。收回中央帽檐，让开屏幕和框上两处双麦，背面只留连续外形。')
    p=e.get('plane')
    if p:
        if abs(p['tilt_fit_deg']-20)>3.5:
            feedback.append('生成原模的代用屏面后仰约 %.1f°。对齐真实内核两张侧面的直斜线，使前框顶部后倾 20°，避免透视。'%p['tilt_fit_deg'])
        if p['drive_mm']>3:
            feedback.append('生成原模需在屏幕处回收约 %.1f 毫米。先对齐底座中轴与玻璃的相对位置，让侧面额头退到屏幕上沿之后，两颊和后脑保留体积。'%p['drive_mm'])
    if e.get('outline_passed') is False:
        feedback.append('工程开窗和分件后外轮廓有较大变化。保持正面玻璃位置，核对侧面进深、装饰的突出长度与上下转缝。')
    order={'front':'正面','left':'朝右侧面','back':'背面','right':'朝左侧面'}
    group=e.get('target') or e.get('reprojection')
    if group and min(group.values())<.90:
        k=min(group,key=group.get)
        feedback.append('优先核对%s。当前该方向的外轮廓重合约 %.1f%%。以同一角度检查遮挡、前后比例和顶部高度，勿单独拉伸画面。'%(order[k],group[k]*100))
    return feedback

def save(job,base,alternate=None):
    """Supplement the original review, including after a failed manufacturing attempt."""
    job=Path(job);path=job/'precheck';art=digest(job/'sheet.png')
    if not (job/'paper-07.json').is_file() or not (path/'revision-brief.txt').is_file():return
    output=[]
    for r in [base,alternate]:
        if not r or not (Path(r)/'sheet.png').exists():continue
        if digest(Path(r)/'sheet.png')!=art:raise ValueError('修订报告与画稿来源不同')
        state=observe(r)
        if state:output.append(dict(name=Path(r).name,observations=state,suggestions=explain(state)))
    if not output:return
    dump(path/'geometry-review.json',dict(source=art,runs=output))
    notes=output[-1]['suggestions']
    if notes:
        note=path/'revision-brief.txt'
        start=note.read_text(encoding='utf8').split('\n\n三维复核建议')[0].strip()
        atomic(note,start+'\n\n三维复核建议（仅在下一稿采用，不移动设备或手工拉伸原模）\n'+'\n'.join('· '+n for n in notes)+'\n')

@contextmanager
def after_fit(job,base,alternate):
    try:
        yield
    finally:
        try:save(job,base,alternate)
        except Exception as err:
            # A supplementary observation cannot override the actual geometric verdict.
            print('未生成三维修订建议。',str(err),flush=True)

def summarize(d):
    """Verify the art > inference > trial chain before reporting measurements."""
    from PIL import Image
    d=Path(d);i=d/'check'
    if not (i/'four/fit.json').exists():return
    run=d/'test-fit' if (d/'test-fit/four/fit.json').exists() else i
    sheet=digest(d/'sheet.png')
    if run!=i and digest(run/'sheet.png')!=sheet:raise ValueError('画稿与试装不一致')
    with Image.open(d/'sheet.png') as image:
        e=image.width//2
        if e*2!=image.height or e*2!=image.width:raise ValueError('画稿并非标准四宫格')
        for j,k in enumerate(('front','left','back','right')):
            x=j%2*e;y=j//2*e
            with Image.open(i/'views'/(k+'.png')) as v:
                if image.crop((x,y,x+e,y+e)).convert('RGB').tobytes()!=v.convert('RGB').tobytes():
                    raise ValueError('画稿与混元输入不一致 '+d.name)
    raw=read(run/'four/raw.inference.json')
    if (not raw.get('local') or raw['image_input']!=digest(i/'four.npz') or
        raw['glb_sha256']!=digest(run/'four/raw.glb') or raw['glb_sha256']!=digest(i/'four/raw.glb')):
        raise ValueError('来源不一致 '+d.name)
    facts=observe(run)
    rec={'sheet':sheet,'model':raw['glb_sha256'],'source':run.name,'observations':facts,'suggestions':explain(facts)}
    dump(d/'feedback.json',rec)
    return rec

if __name__=='__main__':
    directory=Path(__file__).resolve().parent/'drawing/07'
    for d in sorted((d for d in directory.glob('v*') if d.name[1:].isdigit()),key=lambda d:int(d.name[1:])):
        result=summarize(d)
        if result:print(d.name,result['source'],len(result['suggestions']))
