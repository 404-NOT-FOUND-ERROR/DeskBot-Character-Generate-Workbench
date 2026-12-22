"""Select one full shell at a time. Never merge failed parts into an accepted kit."""
from studio.common import *
def evidence(base,final):
    a=base/'four/shell';b=final/'four/shell'
    m,n=[read(x/'manifest.json') for x in [a,b]]
    rep=read(b/'report.json')
    last=json.loads((final/'execution.jsonl').read_text(encoding='utf8').splitlines()[-1])
    if last.get('stage')!='05 制造验证' or last.get('status')!='failed':return None
    if not (m.get('geometry_validated') and m.get('projection_validated') and m.get('mesh_audit')):return None
    if n.get('geometry_validated') or not (n.get('projection_validated') and n.get('mesh_audit')):return None
    if not (m['inputs']['source']==n['inputs']['source']==digest(final/'four/raw.glb')==digest(base/'four/raw.glb')):return None
    if m['design_id']!=n['design_id'] or m['identity']!=n['identity'] or m['printer']!=n['printer']:return None
    for name in ('role.json','sheet.png'):
        if digest(base/name)!=digest(final/name):return None
    if not (m['inputs']['rules']==n['inputs']['rules']==digest(CONF/'rules.json')):return None
    if m.get('test_control') or n.get('test_control'):return None
    wall=cfg()['minimum_skin_mm']
    if not (0<n['min_wall_sample_mm']<wall<=m['min_wall_sample_mm']):return None
    if any('对壁采样' not in msg or '低于最小壁厚' not in msg for msg in rep['errors']):return None
    if not read(b/'sight.json')['ok'] or n['base_io_extended']['gap_mm']<=.1:return None
    if list((b/'plates').glob('*.3mf')) or list((b/'study/infill-8/plates').glob('*.3mf')):return None
    raw=read(b/'stress.json')
    rows={k:min(v['min_mm'],rep['parts'][k]['wall']['min_mm']) for k,v in raw.items()}
    if abs(min(rows.values())-n['min_wall_sample_mm'])>1.e-6:return None
    return dict(selected='plain',reason='可选浮雕未通过壁厚检查。已整体退回基础造型并重做完整验证。',rejected_folder=final.name,
                rejected_wall_mm=n['min_wall_sample_mm'],threshold_mm=wall,wall_by_part_mm=rows,
                excluded={k:digest(b/k) for k in ('manifest.json','report.json','stress.json')},same_input=True,printed=False)
def optional_relief(base,final,allow_plain):
    import pipeline_v4
    try:
        pipeline_v4.start4(final,base)
        return final,dict(selected='relief',reason='附加浮雕通过了整套检查。',printed=False)
    except ValueError as exc:
        if not allow_plain or '未通过几何或还原检查' not in str(exc):raise
        record=evidence(base,final)
        if record is None:raise
    # This point is reached only after the independently built unembossed set has passed.
    # Recheck the *whole* base from its meshes and confirm original hashes before slicing it.
    from qualify import check,cut_plates
    from run import stage
    src=base/'four/shell'
    initial=read(src/'manifest.json')
    msg('附加浮雕未通过。重新验证同一图稿的完整基础套装。')
    result=stage(base,'07 复查整套基础造型',lambda:check(base,'four'))
    if not (result['geometry_validated'] and result['projection_validated'] and result['sha256']==initial['sha256']):
        raise ValueError('基础造型复验不一致，停止试制。')
    stage(base,'08 整套基础造型试切',lambda:cut_plates(base,'four'))
    record.update(plain_rechecked=True,plain_wall_mm=result['min_wall_sample_mm'])
    return base,record
