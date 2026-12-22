"""Extend the frozen S17 spacing rule with an immutable per-job snapshot of completed sets.
A placement is a machining choice. Identity requires a separate physical reading."""
from studio.common import *
from studio import layout
import math
from contextlib import contextmanager

def norm_pair(a):
    a=np.array(a,dtype=float)
    if a.shape!=(2,2) or not np.all(np.isfinite(a)):raise ValueError('需要两枚磁铁的 XZ 坐标')
    return sorted(a.tolist())

def saved(use_dir=ROOT):
    d=Path(use_dir)
    sources=[d/'runs/dawn-06/four/shell/manifest.json']
    for record in sorted((d/'jobs').glob('*/result.json')):
        meta=read(record)
        f=(d/meta['folder']).resolve()
        if not f.is_relative_to((d/'runs').resolve()):raise ValueError('结果目录无效')
        m=read(f/'manifest.json')
        if m['sha256']!=meta['parts']:raise ValueError('工程版本与制造记录不同')
        sources.append(f/'manifest.json')
    rows={}
    for file in sources:
        if not file.is_file():continue
        m=read(file)
        if m.get('test_control') or not (m.get('geometry_validated') and m.get('projection_validated')):continue
        v=m['identity']['layout']
        if v['count']!=2:continue
        pt=norm_pair(v['points'])
        tag=m['design_id']
        rec={'design':tag,'points':pt}
        rows[signature(rec)]=rec
    return [rows[key] for key in sorted(rows)]

def choose(key,records):
    import interface
    initial=interface.magnet_layout(key)
    # When reproducing an existing artwork, never make its blind holes move.
    old=read(CONF/'history.json')
    previous=[norm_pair(a['points']) for a in old.values()]
    matches=[r['points'] for r in records if r['design']==key[:16]]
    other=[r['points'] for r in records if r['design']!=key[:16]]
    if not matches and not other:return initial
    if matches and all(norm_pair(m)==norm_pair(initial['points']) for m in matches):return initial
    groups=np.array(previous+other)
    def distance(q):
        d=np.array(q['points'])
        return float(min(np.linalg.norm(groups-u,axis=(1,2)).min() for u in [d,d[::-1]]))
    candidates=[layout.plan(['S17',key],2,i) for i in range(64)]
    if matches:
        if any(norm_pair(m)!=norm_pair(matches[0]) for m in matches):raise ValueError('同一正面设计存在多种识别布局，请先选择原工程')
        options=[q for q in candidates if norm_pair(q['points'])==norm_pair(matches[0])]
        if not options:raise ValueError('历史布局与当前算法不一致，保持原收藏')
        result=options[0]
    else:result=max(candidates,key=distance)
    layout.validate(result)
    result['separation_prior_pairs_xz_mm']=round(distance(result),3)
    result['compared_sets']=len(groups)
    return result

@contextmanager
def snapshot(job):
    """One CLI process handles a single job. Always restore the baseline function."""
    import make_shell
    record=job/'placement.json'
    key=digest(job/'precheck/views/front.png')
    rules=digest(Path(__file__))
    previous=make_shell.magnet_layout
    if record.exists():
        rec=read(record)
        if rec['key']!=key or rec['rules']!=rules:raise ValueError('工艺或图稿修改后请建新编号')
        stock=rec['known']
    else:stock=saved()
    agreed=choose(key,stock)
    data={'key':key,'known':stock,'selected':agreed,'rules':rules,'hardware_identity_verified':False}
    if record.exists() and rec!=data:raise ValueError('该套排布已变更，旧版保留')
    dump(record,data)
    def select(actual):
        if key!=actual:raise ValueError('制壳所用的正面图与预检版本不一致')
        return copy.deepcopy(agreed)
    make_shell.magnet_layout=select
    try:yield agreed
    finally:make_shell.magnet_layout=previous
