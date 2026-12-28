"""Create a new drawing revision from verified evidence. Never reuse a failed model.
A software failure is retryable. Only a completed, linked set of negative geometry
reports may request a geometry revision.
"""
from pathlib import Path
from studio.common import read,atomic,digest,dump,signature
from studio import turn_jobs as tj, intent_window

class NoPassingGeometry(ValueError):
    """All evaluated recipes explicitly failed geometry or projection."""

def record_geometry(d,job,model):
    sel=read(job/'selection.json')
    if (not model.get('passed') or sel['passed'] or sel['selected'] is not None or
            not sel['variants'] or any(v.get('passed') for v in sel['variants'].values())):
        raise ValueError('缺少完整的几何退回证据。')
    raw=digest(job/'four/raw.glb')
    if model['submitted']!=raw or not tj.current(d,True):raise ValueError('请重新核对本轮原模。')
    errors=[];evidence={}
    for k,res in sel['variants'].items():
        folder={'plain':job,'contour':job/'contour','surface':job/'surface'}[k]/'four/shell'
        m=read(folder/'manifest.json')
        if m['inputs']['source']!=raw or m['inputs']['fit']!=digest(job/'four/fit.json'):
            raise ValueError('制壳证据与原模不匹配。')
        q=read(folder/'report.json')
        changes=list(q['errors'])
        if res.get('seating'):
            from studio import turn_seating
            test=turn_seating.check(folder.parents[1])
            if (not m['geometry_validated'] or test['passed'] or res['seating']!=digest(folder/'seating.json') or
                    not read(folder/'projection-audit.json')['passed']):
                raise ValueError('缺少合拢检查退回证据。')
            changes+=['合拢、偏移或下沉后余量不足。']
        elif m['geometry_validated']:
            v=read(folder/'projection-audit.json')
            if v.get('passed') or v['route']!='engineering_review' or v.get('submitted')!=raw:
                raise ValueError('缺少装配回投证据。')
            changes+=v['errors']
        if not changes:raise ValueError('缺少退回原因。')
        evidence[k]=dict(reasons=changes,wall_mm=m.get('min_wall_sample_mm'),
                    report=digest(folder/'report.json'),manifest=digest(folder/'manifest.json'))
        tag={'plain':'标准内腔','contour':'贴合内腔','surface':'沿原模贴合'}[k]
        errors.extend(tag+' · '+str(issue) for issue in changes)
    note='原模轮廓已通过，装配阶段未通过。暂停出盘。\n'+'\n'.join(errors)
    if any('壁' in e for e in errors):
        note+='\n先查分型、开口和细节根部的位置。必要时在对应的正侧面同时加厚突出体的根部，保持空窗和转缝，不要整体拉宽。'
    else:
        note+='\n核对分型和安装通道。若开口吃掉造型，在对应视图移动装饰并留出空间。'
    report=dict(passed=False,route='engineering_review',errors=errors,source=raw,recipes=evidence,
        selection=digest(job/'selection.json'),sheet=digest(d/'sheet.png'),sliced=False)
    dump(d/'precheck/engineering-review.json',report)
    atomic(d/'precheck/revision-brief.txt',note)
    dump(d/'model-state.json',dict(report,evidence_sha256=digest(d/'precheck/engineering-review.json'),
                                    note_sha256=digest(d/'precheck/revision-brief.txt')))
    return report

def evidence(d):
    """Read only evidence matching the active approved intent and the current sheet."""
    st=tj.current(d,True)
    if not st or not tj.approved_intent(d):raise ValueError('当前画稿或意向已变更，请先复核。')
    out=d/'precheck'
    if st['passed']:
        m=read(d/'model-state.json')
        if m.get('passed') or m.get('sheet')!=st['sha256']:raise ValueError('本轮没有匹配的退回记录。')
        eng=m['route']=='engineering_review'
        f=out/('engineering-review.json' if eng else 'projection-audit.json')
        r=read(f)
        if (r['passed'] or m['evidence_sha256']!=digest(f) or
            m['source']!=r['source' if eng else 'submitted'] or
            m['note_sha256']!=digest(out/'revision-brief.txt')):
            raise ValueError('回投依据或修改建议已变动。')
        stage='engineering' if eng else 'model'
        ready=read(out/'dispatch.json')['ready']
    else:
        stage='drawing';f=out/'preflight.json';ready=None
        if st.get('note_sha256')!=digest(out/'revision-brief.txt'):raise ValueError('请重新检查画稿以更新建议。')
    data=dict(parent=d.name,stage=stage,proof=digest(f),original=st['sha256'],
              registered=ready,oblique=st['oblique'],role=st['role'],note=digest(out/'revision-brief.txt'))
    if stage=='drawing' and st.get('guide'):
        guide=tj.redraw_input(d)[0]
        data['guide']=digest(guide)
    return data

def lineage(d):
    p=d/'revision.json'
    if not p.is_file():return []
    r=read(p)
    if (not r['trail'] or signature(r['trail'])!=r['history'] or
        (r['trail'][-1].get('guide') and digest(d/'revision/underlay.png')!=r['trail'][-1]['guide']) or
        r['trail'][-1]['note']!=digest(d/'revision/advice.txt')):
        raise ValueError('回退记录有变化。请从原任务重新制作修订稿。')
    return r['trail']

def redraw_hint(d):
    if not lineage(d):return ''
    return ('\n沿用现有的意向图和内核位置，本次请重点解决下列问题。不要把检查数据、箭头或文字画进图片。\n'
            +(d/'revision/advice.txt').read_text(encoding='utf8').strip()+'\n')

def create(d,code):
    """Fork only the role, the approved intent and feedback. No old 3D inputs, GLBs or plates."""
    from produce import draft,brief
    if not tj.enabled(d):raise ValueError('旧版任务请先复制愿望。')
    entry=evidence(d)
    trail=lineage(d)+[entry]
    role=read(d/'role.json')
    new=draft(code,role['title'],role['wish'],role.get('story',''))
    dump(new/'role.json',role)
    for old,target,h in [('precheck/revision-brief.txt','revision/advice.txt',entry['note']),
                         ('oblique.png','oblique.png',entry['oblique']),
                         ('sheet.png','revision/previous.png',entry['original'])]:
        atomic(new/target,(d/old).read_bytes())
        if digest(new/target)!=h:raise ValueError('修订期间输入变化。')
    if entry.get('guide'):
        atomic(new/'revision/underlay.png',tj.redraw_input(d)[0].read_bytes())
    dump(new/'revision.json',dict(schema=1,history=signature(trail),trail=trail))
    brief(new)
    intent_window.review_job(new)
    if (not tj.approved_intent(new) or not tj.approved_intent(d) or
        digest(tj.approved_intent(new))!=digest(tj.approved_intent(d)) or entry!=evidence(d)):
        raise ValueError('原意向复验不一致。请重做意向步骤。')
    tj.invalidate(new)
    if entry.get('guide'):
        atomic(new/'revision/redraw.txt',tj.redraw_input(new)[1])
    return new
