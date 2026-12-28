"""Select a measured S17 variant, recheck the selected set, make a non-executable trial kit."""
from pathlib import Path
from contextlib import nullcontext, contextmanager
from html import escape
import os, time, zipfile, json, tempfile
import numpy as np
from studio.common import ROOT, TEMP, dump, read, digest, atomic, signature, _printer, safe_id
from studio.turn_shop import inspect_result, engineering, spec, slice_set, validate_plates
from studio.turn_fit import adapt,link_inputs
from studio.turn_evidence import trace_page
from studio.turnaround import ORDER,LIMITS,policy
from studio.turn_jobs import current,IMPORTS
from studio.turn_revision import NoPassingGeometry
from studio.loadcase import summary
from wardrobe import passport
from shop_map import diagram
import kit,run

DEST=ROOT/'release/S17-17'
VIEWS='hero,intent45,clay-intent45,front,side,back,mirror,explode,interior,inside,rear,clay,cover,clay-front,clay-side,clay-back'
WEIGHTS={'oblique':.35,'ortho':.2,'raw':.2,'body':.25}

def stats(job):
    """Inside a fixed central patch, compare coincident rays. No XY or depth fitting."""
    from alignment import PPM,X0,Z0
    s=job/'four/shell'
    m=inspect_result(job,'four')
    a=read(s/'projection-audit.json'); b=read(job/'four/projection-audit.json')
    for r,folder,file in [(a,s,'projection.npz'),(b,job/'four','raw_maps.npz')]:
        if not (r['passed'] and r['from_maps']==digest(folder/file) and r['limits']==signature(LIMITS)
            and r['target']==digest(job/'masks.npz') and r['registered']==digest(job/'four/aligned.npz')
            and r['submitted']==digest(job/'four/raw.glb') and r['input_proof']==digest(job/'input-proof.json')):
            raise ValueError('投影记录与当前模型不匹配。')
    with np.load(s/'projection.npz') as dst,np.load(job/'four/raw_maps.npz') as src:
        y,x=np.indices(dst['front'].shape)
        domain=(abs(x-X0)<25*PPM)&(y>Z0-37*PPM)&(y<Z0-4*PPM)
        mask=domain&dst['front']&src['front']
        if mask.sum()<domain.sum()*.6:raise ValueError('正面局部采样有效面积不足。')
        delta=np.abs(dst['front_d'][mask]-src['front_d'][mask])
        if not np.isfinite(delta).all():raise ValueError('深度观测无效。')
    metrics=dict(oblique=a['holdout']['oblique_iou'],ortho=a['mean'],raw=read(s/'fidelity.json')['raw_to_assembly_avg'],
                 body=round(float(np.mean(delta<=1.)),6))
    return dict(passed=True,metrics=metrics,score=round(sum(WEIGHTS[k]*v for k,v in metrics.items()),6),
        center_median_mm=round(float(np.median(delta)),4),center_p90_mm=round(float(np.percentile(delta,90)),4),
        sample_count=len(delta),min_wall_mm=m['min_wall_sample_mm'],parts=signature(m['sha256']),
        projection=digest(s/'projection-audit.json'),raw=digest(job/'four/raw.glb'))

def compare(job,mode,existing_only=False):
    # New web handoffs use one physical recipe with an explicit settling
    # test. Archived comparisons retain their recorded baselines.
    if mode=='auto' and (job/'four/download.json').exists():
        from studio import turn_profile,turn_seating
        selected=job/'surface'
        folder=selected/'four/shell'
        if existing_only and not (folder/'manifest.json').exists():
            raise ValueError('请先完成外壳检查。')
        try:
            turn_profile.adapt(job)
            trial=stats(selected)
        except ValueError as exc:
            # Require an actual geometry or reprojection rejection before
            # inviting a redraw. A software interruption must remain retryable.
            if not (folder/'report.json').exists():raise
            m=read(folder/'manifest.json')
            if (m['inputs']['source']!=digest(job/'four/raw.glb') or
                    m['inputs']['fit']!=digest(job/'four/fit.json')):raise
            errors=read(folder/'report.json')['errors']
            if m['geometry_validated']:
                v=read(folder/'projection-audit.json')
                if v['route']!='engineering_review' or v['passed']:raise
                errors+=v['errors']
            if not errors:raise
            trial=dict(passed=False,errors=errors,reason=str(exc))
        if trial['passed']:
            seating=turn_seating.check(selected)
            if not seating['passed']:
                trial=dict(passed=False,errors=['合拢、偏移或下沉后余量不足。'],seating=digest(folder/'seating.json'))
        report=dict(variants={'surface':trial},mode=mode,selected='surface' if trial['passed'] else None,
                    passed=trial['passed'],policy='保留导入表面的起伏，复核装入、磁铁合拢、下沉、接口方向和转动。')
        dump(job/'selection.json',report)
        if not trial['passed']:raise NoPassingGeometry('请检查试装和回投记录。')
        return selected,report
    plans={'plain':job,'contour':job/'contour'}
    trials={}
    def evaluate(key,p,make):
        if existing_only and not (p/'four/shell/manifest.json').exists():
            raise ValueError('缺少已验证的工艺版本，请先执行 build 或指定已完成的工艺。')
        try:
            make(job)
            trials[key]=stats(p)
        except ValueError as exc:
            # An input mismatch, a missing trace or an unrelated software failure
            # is not evidence of a rejected shape. Do not silently switch recipes.
            path=p/'four/shell'
            if not (path/'manifest.json').is_file():raise
            m=read(path/'manifest.json')
            v=read(path/'projection-audit.json') if (path/'projection-audit.json').exists() else {}
            if (m['inputs']['source']!=digest(job/'four/raw.glb') or m['inputs']['fit']!=digest(job/'four/fit.json')
                    or not (path/'report.json').is_file() or (m['geometry_validated'] and v.get('route')!='engineering_review')):
                raise
            trials[key]=dict(passed=False,errors=read(path/'report.json')['errors']+v.get('errors',[]),reason=str(exc))
    for key,p in plans.items():
        if mode in ('auto','archive17',key):evaluate(key,p,engineering if key=='plain' else adapt)
    choices=[k for k in trials if trials[k]['passed']]
    winner=max(choices,key=lambda k:trials[k]['score']) if choices else None
    extra=None
    if mode in ('auto','archive17') and winner=='contour' and read(job/'role.json').get('upper_check')=='paired-v1':
        from studio import turn_crown as crown
        base=crown.inspect(plans['contour'])
        extra=dict(accepted=False,before=base,limits=crown.LIMIT,reason='两侧上方都要有足够的面积和可改善的损失。')
        if crown.useful(base):
            plans['crown']=job/'crown'
            evaluate('crown',plans['crown'],crown.adapt)
            if trials['crown']['passed']:
                crown.compatible(plans['contour'],plans['crown'])
                extra=crown.compare(trials['contour'],trials['crown'],base,crown.inspect(plans['crown']))
                if extra['accepted']:winner='crown'
            else:extra['reason']='附加工艺未通过，不替换已合格的版本。'
    decision=dict(variants=trials,mode=mode,selected=winner,weights=WEIGHTS,passed=bool(winner),
        region='正面重合射线，|X| < 25 mm，4 < Z < 37 mm。统计外表沿 Y 的距离差不超过 1 mm 的占比。',
        policy='工艺检查合格后比较同一输入的两种壳。分数只用于同稿排序。')
    if extra is not None:
        decision.update(upper_check=extra,policy='先比较两种内腔。贴合内腔入选且头顶两侧都有明显损失时，再验证局部接缝。仅在两侧都改善且整体指标保持时采用。')
    dump(job/'selection.json',decision)
    if not winner:raise NoPassingGeometry('所选工艺都未通过。请查看 selection.json，回查画稿、内腔与支撑。')
    return plans[winner],decision

def plate_check(s,profile):
    sl=validate_plates(s,profile)
    proof={}
    for j in sl['projects']:
        proof[j['project']]=kit.verify_plate(s/'plates'/j['project'],j,profile)
    if len(proof)!=len(sl['projects']) or sum(k['grams'] for k in sl['projects'])-sl['total_grams']>.05:
        raise ValueError('盘数或用量异常。')
    return sl,proof

def gauge(profile):
    from studio.printing import test_coupons
    g=DEST/'gauge'
    if not (g/'calibration.json').is_file():
        token=_printer.set(profile)
        try:test_coupons(g)
        finally:_printer.reset(token)
    q=read(g/'calibration.json')
    sl,proof=plate_check(g,profile)
    if not (q['passed'] and q['identity_gauge_only'] and q['slice']==sl and len(proof)==1):
        raise ValueError('试片与当前设置不匹配。')
    return g,sl

def inspect_scene(s,create,*,td=None,views=VIEWS):
    td=td or s/'display'
    if create and not (td/'scene_check.json').exists():
        if td!=s/'display' or views!=VIEWS:raise ValueError('补充涂装需要单独生成和核验。')
        from studio.turn_preview import show
        show(s.parents[1],VIEWS,True,1080,14,'ink')
    i=read(td/'scene_check.json'); scene=read(td/'scene.json')
    m=read(s/'manifest.json')
    if not (scene['blank_window'] and scene['paint_only'] and i['shell_object_match'] and i['alignment_ok']
            and i['no_external_slider'] and i['socket_count']==len(m['identity']['layout']['points'])
            and len(i['original_component_alignment'])==18 and digest(td/'assembly.blend')==i['assembly_sha256']):
        raise ValueError('装配预演或原件对位校验失败。')
    sha={a['id']:a['stl_sha256'] for a in scene['objects'] if a.get('stl_sha256')}
    if len(sha)!=4 or any(v!=m['sha256'][k] for k,v in sha.items()):
        raise ValueError('预演与当前工程的壳体不一致。')
    proof={f:digest(td/f) for f in ['scene_check.json','color.json','assembly.blend','scene.json']+[k+'.png' for k in views.split(',')]}
    if (td/'release-seal.json').exists() and read(td/'release-seal.json')!=proof:
        raise ValueError('装配预演与封存记录不一致。')
    dump(td/'release-seal.json',proof)
    return proof

def instructions(role,m,sl,load,decision,gsl,render,replay=False,paired=False):
    n=decision['selected']; st=decision['variants'][n]
    txt={'plain':'标准包络','contour':'贴合内腔','crown':'贴合内腔 · 保留头顶两侧层次','surface':'沿原模曲面贴合内腔'}[n]
    variant=''
    if n=='crown':
        w=decision['upper_check']
        a,b=(w[q]['combined'] for q in ('before','after'))
        variant=f'<p>前视两侧高处在 1 mm 内保留原模深度的比例由 {a["within_one"]:.1%} 升至 {b["within_one"]:.1%}。两侧取离桌 100 至 116 mm、离中线 12 至 25 mm 的区域。漏掉的射线按未保留计。</p>'
    if replay:
        variant+='<p><strong>同稿工艺对照</strong>　此版和参照套装使用相同的衣身及识别磁铁，选一套登记即可。两版的制造编号不同，磁场无法识别头套差异。<a href="review/controlled-replay.json">核对生成来源和对比记录</a></p>'
    parts=''.join('<tr><td><a href="plates/'+p['project']+'">'+p['project']+'</a></td><td>%.2f g</td><td>%.0f 分钟</td></tr>'%(p['grams'],p['seconds']/60.) for p in sl['projects'])
    pockets='、'.join(f'({x:+.2f}, {z:.2f})' for x,z in m['identity']['layout']['points'])
    art=('''<section><figure><img src="images/clay-intent45.png"><figcaption>整套几何 · 单色试制</figcaption></figure><figure><img src="images/intent45.png"><figcaption>涂装预演 · 仅作上色参考</figcaption></figure></section>
<p><a href="assembly.blend">Blender 装配工程</a>　<a href="images/explode.png">拆装顺序</a>　<a href="images/interior.png">内侧</a>　<a href="images/rear.png">接口</a></p>''' if render else '')
    coupon=('<p>短试条模拟头套，长试条模拟衣身。保留原排盘。从缺口起，依次试 Ø4 × 2 闭合磁铁、Ø2.6 细销和 Ø3.0 粗销。长条末端另试 Ø3 × 1 识别磁铁，先取出识别磁铁，再把同长两条沿长边翻合，缺口对齐。</p>' if paired else '')
    return f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(role['title'])} · 数字试制</title><style>body{{max-width:990px;margin:auto;padding:4vw;font:16px/1.8 system-ui;color:#153d3a;background:#f8f6ef}}
figure{{margin:0;background:white;border-radius:20px;padding:14px}}img{{width:100%}}a{{color:#166858}}
aside{{padding:18px;background:#fff0d8;border-radius:14px}}section{{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(min(270px,100%),1fr))}}
small{{letter-spacing:2px}}h1{{line-height:1.25;font-size:clamp(30px,5vw,54px)}}td{{padding:6px 12px;border-bottom:1px solid #cdd9cb}}
table{{width:100%}}</style><small>DESKBOT　 /　 S17　 /　{txt}</small><h1>{escape(role['title'])}</h1>
<p>{escape(role['wish'])}</p>{art}{variant}
<aside>数字检查已完成。尚未用实机验证装配、音量、触控、磁场区分度和电机余量。试制前检查本机喷嘴、实际耗材与支撑。请保持出盘比例。</aside>
<h2>01　先试配</h2>{coupon}
<p><a href="trial/00-calibration.3mf">打印材料试片</a>　约 {gsl['total_grams']:.2f} g，{gsl['total_seconds']/60:.0f} 分钟，单独计算。先用相同耗材检查定位销和磁铁的配合。过紧、松脱或开裂时先处理尺寸偏差。</p>
<p>主件按 A1 mini、0.4 mm 喷嘴、Bambu PLA Matte、0.12 mm 层高、3 圈墙、12% 填充试切。共 {sl['total_grams']:.2f} g，约 {round(sl['total_seconds']/60)} 分钟。使用 Bambu Studio 逐盘核对与重新切片。</p>
<table>{parts}</table><p>三份是单色可编辑工程。STL 是同一套替代输入，含四片外壳与四枚销，不要重复打印。</p>
<h2>02　分清闭合和识别磁铁</h2>
<a href="images/map.svg"><img src="images/map.svg" alt="从内侧查看前后片、闭合磁铁与定位销"></a>
<p>先在远离内核处试合。头套与衣身各用四对 Ø4 × 2 mm 闭合磁铁，共 16 枚，同编号成对，异极相向。两处接缝分别用 Ø2.6、Ø3.0 mm 定位销各一枚，销长 4.8 mm。干配后只在后片固定定位销，露出约 2.3 mm。前片销孔保持干净，前后片分开等胶固化。</p>
<p>衣身前片内侧另有两枚 Ø3 × 1 mm 识别磁铁，沿 +Y 装入盲孔。按图记录极性与顺序。以转轴和桌面交点为原点，+Y 朝屏幕，+Z 向上。两孔 X、Z 坐标为 {pockets} mm。安装前清点并可靠固定所有小件，避免松脱。</p>
<h2>03　套装与复装</h2><p>断电后取下原外置滑块（如有），保留内核原有磁铁。搬动时托住内核。衣身反过来也可能吸合，先将后片 U 形缺口对准底座 USB 和开关，再合上前片。最后装头套。确认转缝和线缆空间后再通电检查双麦、左右滑动、扬声器、卡槽、两处 USB 和低速转动。</p>
<p>壳体最薄对壁采样 {m['min_wall_sample_mm']:.2f} mm，头部附加载荷估算 {load['head']['g']:.1f} g。先在同一台设备相同姿态上采集裸机基线，整套至少三次独立复装并确认读数稳定后，再在收藏页使用 <a href="set.json">set.json</a> 登记。两孔坐标仅供制造。磁场相近时不得自动切换。确认头套成对后恢复角色和共同经历。</p>
<h2>04　对照依据</h2><p>装配与意向的 45° 外轮廓重合 {st['metrics']['oblique']:.1%}，胸前与原模深度差在 1 mm 内的区域占 {st['metrics']['body']:.1%}。局部雕纹请另看单色件。</p>
<a href="review/raw/projection-review.html">原模回投</a>　<a href="review/assembly/projection-review.html">装配回投</a>　<a href="review/selection.json">工艺比较</a>　<a href="SHA256SUMS.txt">文件校验</a></html>'''.encode('utf8')

def pack(job,selected,report,d,code,study,out,render,existing_only):
    sh=selected/'four/shell'
    m=inspect_result(selected,'four')
    if not (sh/'slice.json').exists():
        if existing_only:raise ValueError('未试切。')
        slice_set(selected)
    printer=spec()
    sl,checks=plate_check(sh,printer)
    if len(checks)!=3:raise ValueError('需要整套三盘。')
    if abs(sum(j['grams'] for j in sl['projects'])-sl['total_grams'])>.05:raise ValueError('核对耗材总量。')
    paired=(job/'four/import.json').is_file() and not study
    if paired:
        from studio.fit_coupon import gauge as fit_pairs
        gauge_dir,gsl=fit_pairs(printer)
        for k,o in read(gauge_dir/'parts.json').items():
            if k.startswith('pin_') and o['sha256']!=m['sha256'][k]:raise ValueError('试片与成品销不一致。')
    else:gauge_dir,gsl=gauge(printer)
    load=summary(sh)
    if not load['estimated_only'] or load['hardware_tested']:raise ValueError('负载报告状态错误。')
    role=read(job/'role.json')
    if study:
        profile_cards=read(ROOT/'drawing/17/personas.json')
        role={**role,**profile_cards[code.split('-')[0]],'life':'沿用同一个伙伴的经历和记忆',
              'profile_status':'角色提案，尚未连接设备音色和表情资源'}
    else:
        # Printing and shape are already frozen. Only the biography can differ from
        # a visual direction sheet. Never let this overwrite the set or device ID.
        path=d/'persona.json'
        if path.exists():
            bio=read(path)
            if (not isinstance(bio,dict) or set(bio)-{'story','personality'} or
                    any(not isinstance(v,str) or len(v)>800 for v in bio.values())):
                raise ValueError('角色小传仅支持 story 和 personality 两段文字。')
            role.update(bio)
        role['profile_status']='角色提案，尚未连接设备音色和表情资源'
    profile=passport(sh,role)
    audit=d/('audit' if study else 'turn')
    req=read(job/'input-proof.json')
    rec=read(audit/'gate.json')
    if not study and (not current(d,True) or not current(d,True)['passed']):raise ValueError('原稿已改变。')
    ob=ROOT/'drawing/16/raw'/(code.split('-')[0]+'16b.png') if study else d/'oblique.png'
    if not (rec['passed'] and rec['source']==req['source']==digest(d/'sheet.png') and
            rec['hero_sha256']==req['intent']==digest(job/'concept.png') and
            digest(ob)==req['oblique'] and rec['ready']==req['ready']==digest(job/'sheet.png')
            and digest(job/'input-proof.json')==digest(selected/'input-proof.json')):
        raise ValueError('当前输入和试切结果不一致。')
    title='整套试制件通过数字检查，实机待验证。'
    for p in [job/'four',sh]:
        trace_page(p,read(p/'projection-audit.json'),title if p==sh else '原模经独立位姿复算。')
    if render:
        import render_raw
        if not (job/'four/intent45.png').exists():render_raw.make(job,'four','intent45,front,back,left,right',840)
        inspect_scene(sh,not existing_only)
    out.mkdir(exist_ok=True,parents=True)
    dump(out/'set.json',profile)
    dump(out/'plate-audit.json',checks)
    diagram(sh,out/'map.svg')
    replay=d/'controlled-replay.json'
    if replay.exists():
        witness=read(replay)
        original=ROOT/'jobs'/safe_id(witness['source'])
        source=read(original/'result.json')
        if not (witness['source_glb']==digest(job/'four/raw.glb')==witness['inference']['glb_sha256']
                and all(digest(original/k)==digest(d/k) for k in ('sheet.png','oblique.png'))
                and witness['reference_zip']==source['package']['sha256']
                and witness['baseline']==source['parts'] and signature(witness['variants'])==signature(report)
                and all(h==m['sha256'][k] for k,h in source['parts'].items() if not k.startswith('head_'))):
            raise ValueError('同稿试验记录与当前任务不一致。')
    atlas={
        'index.html':instructions(role,m,sl,load,report,gsl,render,replay.is_file(),paired),
        'trial/00-calibration.3mf':gauge_dir/'plates'/gsl['projects'][0]['project'],
        'trial/calibration.json':gauge_dir/'calibration.json',
        'set.json':out/'set.json','images/map.svg':out/'map.svg',
        'review/2D.json':audit/'gate.json','review/selection.json':job/'selection.json',
        'review/input-proof.json':job/'input-proof.json','review/inputs.json':job/'inputs.json',
        'review/plate-audit.json':out/'plate-audit.json','review/intent45.png':job/'concept.png',
        'review/raw/fit.json':job/'four/fit.json'}
    if replay.exists():atlas['review/controlled-replay.json']=replay
    if render:
        td=sh/'display'
        atlas['assembly.blend']=td/'assembly.blend'
        atlas['review/scene-check.json']=td/'scene_check.json'
        atlas['review/raw/intent45.png']=job/'four/intent45.png'
        for k in VIEWS.split(','):atlas['images/'+k+'.png']=td/(k+'.png')
    for k,name in IMPORTS.items():
        f=job/'views'/(k+'.png')
        if digest(f)!=digest(audit/'measure/views'/(k+'.png')):raise ValueError('画稿校验异常。')
        atlas['review/angles/'+name]=f
    for k in ('projection-review.html','projection-audit.json'):
        atlas['review/raw/'+k]=job/'four'/k
        atlas['review/assembly/'+k]=sh/k
    for f in ('raw.inference.json','import.json','download.json'):
        if (job/'four'/f).is_file():atlas['review/raw/'+f]=job/'four'/f
    for f in ('recipe.json','placement.json'):
        if (selected/f).exists():atlas['review/'+f]=selected/f
    # The frozen geometry engine holds an independent default printer in its
    # record. Publish the printer actually embedded in the verified projects.
    archive_meta=dict(m,printer=printer,geometry_template_sha256=digest(sh/'manifest.json'),
        source_of_process='slice.json 与三份 3MF 中的实际预设',source_of_geometry='geometry-input.json')
    atlas['review/assembly/geometry-input.json']=sh/'manifest.json'
    atlas['review/assembly/manifest.json']=json.dumps(archive_meta,ensure_ascii=False,indent=2).encode()
    for f in ('audit','sight','load','slice','report','parts','stress','fidelity','repair','delta','native-retry','seating'):
        if (sh/(f+'.json')).exists():atlas['review/assembly/'+f+'.json']=sh/(f+'.json')
    for k,h in m['sha256'].items():
        a='stl/'+k+'.stl'
        if digest(sh/a)!=h:raise ValueError('STL 已变更。')
        atlas[a]=sh/a
    for j in sl['projects']:
        a='plates/'+j['project']
        atlas[a]=sh/a
    if stats(selected)!=report['variants'][report['selected']]:raise ValueError('试切与筛选版本不一致。')
    pkg=kit.archive(out/(code+'-A1mini.zip'),atlas)
    tag=dict(job=code,passed=True,route='physical_trial',artwork=req['source'],finish_utc=run.timestamp(),
        workflow=policy,folder=sh.relative_to(ROOT),selection=report,parts=m['sha256'],grams=sl['total_grams'],
        seconds=sl['total_seconds'],files={p['project']:p['sha256'] for p in sl['projects']},
        physical_verified=False,magnet_measured=False,rendered=render,package=pkg,approved_for_production=False,
        head_added_g=load['head']['g'],head_motor_verified=False,appearance_review_required=True)
    dump(out/'package.json',pkg)
    dump(out/'result.json',tag)
    print('数字试制完成',out,round(sl['total_grams'],2),load['head']['g'],flush=True)
    return tag

@contextmanager
def plan(d,job,study):
    if study:
        yield
        return
    import collection_plan
    from collection_plan import snapshot
    if not current(d,True):raise ValueError('过期任务。')
    # Reproduce a previously printed study exactly. Fresh designs consider
    # both the completed workstation jobs and the rows from this laboratory.
    if not (d/'placement.json').exists():
        rows=collection_plan.saved()
        for f in sorted(DEST.glob('*/result.json')):
            r=read(f)
            if not r.get('passed'):continue
            origin=(ROOT/r['folder']).resolve()
            if not origin.is_relative_to((ROOT/'runs').resolve()):raise ValueError('样件目录越界。')
            if not (origin/'manifest.json').exists():continue
            m=read(origin/'manifest.json')
            if r['parts']!=m['sha256']:raise ValueError('样件记录不符。')
            record=dict(design=m['design_id'],points=collection_plan.norm_pair(m['identity']['layout']['points']))
            if record not in rows:rows.append(record)
        key=digest(d/'precheck/views/front.png')
        dump(d/'placement.json',dict(key=key,known=rows,selected=collection_plan.choose(key,rows),
              rules=digest(collection_plan.__file__),hardware_identity_verified=False))
    with snapshot(d):
        data=read(d/'placement.json')
        if (job/'placement.json').exists() and read(job/'placement.json')!=data:raise ValueError('已确认的定位孔不符。')
        dump(job/'placement.json',data)
        yield

def finish(job,d,code,study,mode,render,existing_only=False):
    if not __debug__:raise ValueError('启用 Python 校验后再开始。')
    out=DEST/code if study else d
    with plan(d,job,study):
        selected,report=compare(job,mode,existing_only)
        return pack(job,selected,report,d,code,study,out,render,existing_only)
